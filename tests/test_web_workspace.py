"""Synthetic workspace regression checks; no model calls or human approvals."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from app import web_demo
from app.demo import DEFAULT_PACKAGE, human_input, load_demo_inputs
from app.store import JsonRunStore
from app.orchestrator import Orchestrator, OrchestratorConfig
from app.agents import default_agents


class ReplyReceiptTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.store = JsonRunStore(Path(folder.name))
        self.o = Orchestrator(default_agents(), self.store, OrchestratorConfig(max_clarification_rounds=8))
        decision, artifacts = load_demo_inputs(DEFAULT_PACKAGE, True)
        self.initial = self.o.start(decision, artifacts, plan=web_demo.START_PLAN)
        self.run_id = self.initial['run_record']['run_id']
        self.reply = human_input('workspace-test', answers={'request.orbit.asset-approval': {
            'response': '测试输入：无法确认审批。', 'evidence_refs': [],
            'response_data': {'kind': 'ASSET_APPROVAL', 'status': 'UNKNOWN'}}})

    def test_receipt_observes_persisted_input_before_analysis(self):
        events = []
        def saved():
            self.assertIn(self.reply, self.store.load_artifacts(self.run_id))
            self.assertEqual(self.store.load_run(self.run_id)['status'], 'ACTIVE')
            events.append('saved')
        def execute(*args):
            self.assertEqual(events, ['saved'])
            raise RuntimeError('Synthetic interruption after persistence')
        with patch.object(self.o, '_execute', side_effect=execute):
            with self.assertRaises(RuntimeError):
                self.o.resume(self.run_id, [self.reply], web_demo.FEEDBACK_PLAN, on_saved=saved)
        self.assertIn(self.reply, self.store.load_artifacts(self.run_id))

    def test_no_receipt_when_storage_fails(self):
        events = []
        with patch.object(self.store, 'save_artifact', side_effect=OSError('synthetic disk failure')):
            with self.assertRaises(OSError):
                self.o.resume(self.run_id, [self.reply], web_demo.FEEDBACK_PLAN, on_saved=lambda: events.append('saved'))
        self.assertEqual(events, [])

    def test_worker_returns_saved_reply_and_before_after_snapshots(self):
        job = {'job_id': 'b' * 32, 'status': 'QUEUED'}
        with patch.object(web_demo, 'STORE', self.store), patch.object(web_demo, 'orchestrator', return_value=self.o):
            web_demo.execute(job, {'action': 'answer', 'mode': 'DETERMINISTIC', 'run_id': self.run_id,
                                   'answers': self.reply['content']['answers']})
            self.assertEqual(job['status'], 'DONE')
            self.assertEqual(job['saved_reply']['answers'], self.reply['content']['answers'])
            persisted = self.store._read(self.store.root / 'jobs' / (job['job_id'] + '.json'))
            self.assertEqual(persisted['saved_reply'], job['saved_reply'])
            result = job['result']
            self.assertEqual(result['previous_decision'], self.initial['decision'])
            self.assertTrue(any(a['artifact_type'] == 'HUMAN_INPUT' for a in result['artifacts']))
            self.assertNotEqual(result['decision']['meeting_gate']['recommendation'], 'NO_MEETING')

    def test_chinese_approval_uses_structured_date_without_guessing(self):
        reply = human_input('chinese-approval', answers={'request.orbit.asset-approval': {
            'response': '测试输入：资产已获批准，依据为本次合成审批记录。', 'evidence_refs': [],
            'response_data': {'kind': 'ASSET_APPROVAL', 'status': 'CONFIRMED', 'approved_on': '2026-09-16'}}})
        result = self.o.resume(self.run_id, [reply], web_demo.FEEDBACK_PLAN)
        followup = human_input('allocation-test', answers={'request.conflict.allocation': {
            'response': '测试输入：请依据已确认的提前时段重新核对。', 'evidence_refs': [],
            'response_data': {'kind': 'ALLOCATION', 'status': 'UNKNOWN'}}})
        result = self.o.resume(self.run_id, [followup], web_demo.FEEDBACK_PLAN)
        resource = next(c for c in result['decision']['conflicts'] if c['type'] == 'RESOURCE')
        self.assertEqual(resource['status'], 'RESOLVED')
        self.assertNotEqual(result['run_record']['status'], 'COMPLETED')

    def test_additional_facts_are_attributed_and_preserve_original_run(self):
        job = {'job_id': 'd' * 32, 'status': 'QUEUED'}
        with patch.object(web_demo, 'STORE', self.store), patch.object(web_demo, 'orchestrator', return_value=self.o):
            web_demo.execute(job, {'action': 'correct', 'mode': 'DETERMINISTIC', 'run_id': self.run_id,
                                   'reason': 'Reassess new assertion', 'role_confirmations': {},
                                   'additional_facts': 'Orbit priority is P0',
                                   'actor_role_id': 'role.portfolio-director'})
        self.assertEqual(job['status'], 'DONE')
        successor = job['result']['run_record']
        self.assertEqual(successor['supersedes_run_id'], self.run_id)
        self.assertEqual(self.store.load_run(self.run_id), self.initial['run_record'])
        assertions = [a['content']['additional_facts'] for a in self.store.load_artifacts(successor['run_id'])
                      if 'additional_facts' in a['content']]
        self.assertEqual(assertions, [{'statement': 'Orbit priority is P0',
                                      'provided_by_role_id': 'role.portfolio-director', 'classification': 'TO_CONFIRM'}])
        self.assertNotEqual(successor['status'], 'COMPLETED')

    def test_reply_correction_creates_successor_and_keeps_old_record(self):
        job = {'job_id': 'c' * 32, 'status': 'QUEUED'}
        with patch.object(web_demo, 'STORE', self.store), patch.object(web_demo, 'orchestrator', return_value=self.o):
            web_demo.execute(job, {'action': 'correct', 'mode': 'DETERMINISTIC', 'run_id': self.run_id,
                                   'reason': 'Synthetic correction test', 'role_confirmations': {},
                                   'answers': self.reply['content']['answers']})
        self.assertEqual(job['status'], 'DONE')
        successor = job['result']['run_record']
        self.assertNotEqual(successor['run_id'], self.run_id)
        self.assertEqual(successor['supersedes_run_id'], self.run_id)
        self.assertEqual(job['saved_reply']['run_id'], successor['run_id'])
        self.assertEqual(self.store.load_run(self.run_id), self.initial['run_record'])
        self.assertNotEqual(successor['status'], 'COMPLETED')


class HumanReviewSubmissionTests(unittest.TestCase):
    def setUp(self):
        from tests.test_semantic_agents import ReplayClient
        from app.semantic_agents import semantic_agents
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.store = JsonRunStore(Path(folder.name))
        agents = semantic_agents(ReplayClient())
        for agent in agents.values():
            agent.mode = 'MOCK'
        self.o = Orchestrator(agents, self.store)
        decision, artifacts = load_demo_inputs(DEFAULT_PACKAGE, True)
        initial = self.o.start(decision, artifacts, plan=web_demo.START_PLAN)
        self.run_id = initial['run_record']['run_id']
        reply = human_input('TEST-review-input', answers={'request.orbit.asset-approval': {
            'response': 'TEST Approved on 16 September 2026.'}})
        self.awaiting = self.o.resume(self.run_id, [reply], web_demo.FEEDBACK_PLAN)
        self.assertEqual(self.awaiting['run_record']['status'], 'AWAITING_HUMAN')
        self.assertEqual(self.awaiting['decision']['meeting_gate']['recommendation'], 'NO_MEETING')

    def submit(self, action, outcome):
        job = {'job_id': 'e' * 32, 'status': 'QUEUED'}
        with patch.object(web_demo, 'STORE', self.store), patch.object(web_demo, 'orchestrator', return_value=self.o):
            web_demo.execute(job, {'action': 'review', 'mode': 'DETERMINISTIC', 'run_id': self.run_id,
                                  'actor_role_id': 'role.portfolio-director', 'review_action': action,
                                  'selected_outcome': outcome, 'reason': 'TEST automatic regression; not human acceptance'})
        return job

    def test_legacy_human_review_choice_maps_to_contract_defer(self):
        job = self.submit('OVERRIDE', 'HUMAN_REVIEW')
        self.assertEqual(job['status'], 'DONE')
        decision = job['result']['decision']
        self.assertEqual(decision['human_review']['action']['selected_outcome'], 'DEFER')
        self.assertEqual(decision['meeting_gate']['recommendation'], 'HUMAN_REVIEW')
        self.assertEqual(job['result']['run_record']['status'], 'COMPLETED')

    def test_confirmation_cannot_silently_ignore_different_choice(self):
        job = self.submit('CONFIRM', 'HUMAN_REVIEW')
        self.assertEqual(job['status'], 'ERROR')
        self.assertIn('不一致', job['error'])
        self.assertEqual(self.store.load_run(self.run_id), self.awaiting['run_record'])
        self.assertNotIn('action', self.awaiting['decision']['human_review'])

    def test_defer_is_saved_without_model_reanalysis(self):
        job = self.submit('OVERRIDE', 'DEFER')
        self.assertEqual(job['status'], 'DONE')
        self.assertEqual(job['result']['run_record']['calls'], self.awaiting['run_record']['calls'])
        self.assertEqual(job['result']['decision']['human_review']['action']['selected_outcome'], 'DEFER')

    def test_repeated_review_reports_stale_state_without_overwriting(self):
        first = self.submit('OVERRIDE', 'DEFER')
        second = self.submit('CONFIRM', 'NO_MEETING')
        self.assertEqual(second['status'], 'ERROR')
        self.assertIn('不等待审核', second['error'])
        self.assertEqual(self.store.load_run(self.run_id), first['result']['run_record'])


if __name__ == '__main__':
    unittest.main()

class BrowserMaterialTests(unittest.TestCase):
    def test_original_template_keeps_offline_compatibility(self):
        from app.web_inputs import template, browser_inputs
        expected = load_demo_inputs(DEFAULT_PACKAGE, False)
        decision, artifacts = browser_inputs(template(), False, 'DETERMINISTIC')
        self.assertEqual(artifacts[1:], expected[1][1:])
        self.assertEqual(decision['meta']['title'], template()['title'])

    def test_changed_sources_are_preserved_as_citable_input(self):
        from app.web_inputs import template, browser_inputs
        data = template()
        data['title'] = '测试议题：新的容量'
        data['sources'][2]['text'] = '共享设计团队在 2026-09-21 至 2026-09-25 有 30 小时。\n\n提前容量尚未确认。'
        decision, artifacts = browser_inputs(data, True, 'MODEL')
        self.assertEqual(decision['meta']['title'], data['title'])
        source = next(a for a in artifacts if a['artifact_type']=='SOURCE_MATERIAL' and a['content']['source_id']==data['sources'][2]['source_id'])
        self.assertEqual(source['content']['excerpts'][0]['text'], data['sources'][2]['text'].split('\n\n')[0])
        self.assertEqual(source['evidence_refs'][0]['quote_span'], 'input.p1')
        self.assertEqual(len(source['content']['excerpts']), 2)

    def test_edited_materials_cannot_silently_use_fixed_offline_rules(self):
        from app.web_inputs import template, browser_inputs
        data = template(); data['sources'][0]['text'] = '替换材料'
        with self.assertRaisesRegex(ValueError, 'DeepSeek'):
            browser_inputs(data, False, 'DETERMINISTIC')

    def test_invalid_materials_rejected_before_model_call(self):
        from app.web_inputs import template, browser_inputs
        for field, value in [('sources', []), ('title', ''), ('desired_by', '2026-09-20')]:
            data = template(); data[field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                browser_inputs(data, False, 'MODEL')


class RiskInputRegressionTests(unittest.TestCase):
    def test_unknown_and_high_risk_force_human_review(self):
        from app.web_inputs import template, browser_inputs
        for risk in ('HIGH', 'UNKNOWN'):
            with self.subTest(risk=risk), TemporaryDirectory() as folder:
                data = template(); data['risk_level'] = risk
                decision, artifacts = browser_inputs(data, True, 'MODEL')
                self.assertEqual(decision['issue']['risk_level'], 'HIGH')
                # Rules run here only as a safety test, not model acceptance.
                o = Orchestrator(default_agents(), JsonRunStore(Path(folder)))
                result = o.start(decision, artifacts, plan=('A11','A12'))
                self.assertNotEqual(result['decision']['meeting_gate']['recommendation'], 'NO_MEETING')
                self.assertIn('HIGH_RISK', result['decision']['workflow']['flags'])

    def test_missing_risk_in_edited_input_does_not_inherit_medium(self):
        from app.web_inputs import template, browser_inputs
        data = template(); data.pop('risk_level'); data['summary'] = '合成高风险测试'
        decision, _ = browser_inputs(data, True, 'MODEL')
        self.assertEqual(decision['issue']['risk_level'], 'HIGH')
