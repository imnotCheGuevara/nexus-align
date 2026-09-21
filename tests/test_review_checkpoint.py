"""Verified late-stage recovery must not replay costly upstream agents or alter history."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from app.demo import DEFAULT_PACKAGE, load_demo_inputs, human_input
from app.model_budget import BudgetExceeded
from app.orchestrator import Orchestrator, OrchestratorConfig, OrchestrationError
from app.semantic_agents import semantic_agents
from app.store import JsonRunStore
from tests.test_semantic_agents import ReplayClient


class ReviewCheckpointTests(unittest.TestCase):
    def setUp(self):
        self.folder = TemporaryDirectory(); self.addCleanup(self.folder.cleanup)
        self.store = JsonRunStore(Path(self.folder.name))
        self.client = ReplayClient()
        self.handlers = semantic_agents(self.client)
        for handler in self.handlers.values(): handler.mode = 'MOCK'
        self.o = Orchestrator(self.handlers, self.store, OrchestratorConfig(max_attempts=1))

    def failed(self, agent='A11', error=None):
        decision, artifacts = load_demo_inputs(DEFAULT_PACKAGE, True)
        artifacts.append(human_input('TEST-approved', answers={'request.orbit.asset-approval':{
            'response':'Approved on 2026-09-16.', 'evidence_refs':[]}}))
        original = self.client.call
        def call(aid, *args, **kwargs):
            if aid == agent: raise error or BudgetExceeded('TEST')
            return original(aid, *args, **kwargs)
        with patch.object(self.client, 'call', side_effect=call):
            result = self.o.start(decision, artifacts)
        self.assertEqual(result['run_record']['status'], 'FAILED')
        return result

    def test_tail_recovery_reuses_verified_upstream_and_keeps_human_authority(self):
        failed = self.failed()
        rid = failed['run_record']['run_id']
        prior = self.store.load_run(rid)
        offset = len(self.client.calls)
        recovered = self.o.recover_review_checkpoint(rid)
        self.assertEqual(self.client.calls[offset:], ['A11', 'A12'])
        self.assertEqual(recovered['run_record']['supersedes_run_id'], rid)
        self.assertEqual(recovered['run_record']['status'], 'AWAITING_HUMAN')
        self.assertEqual(recovered['decision']['meeting_gate']['recommendation'], 'NO_MEETING')
        self.assertFalse(recovered['decision']['meeting_gate']['is_final_decision'])
        self.assertEqual(self.store.load_run(rid), prior)
        with self.assertRaises(OrchestrationError):
            self.o.human_action(recovered['run_record']['run_id'], 'role.lantern-risk-owner', 'CONFIRM', 'TEST')

    def test_wrong_snapshot_or_extra_artifact_is_rejected_before_calls(self):
        for mismatch in ('snapshot', 'artifact'):
            with self.subTest(mismatch=mismatch):
                failed = self.failed(); record = failed['run_record']; rid=record['run_id']
                if mismatch == 'snapshot':
                    path=self.store._run_dir(rid)/'messages'/(record['calls'][-1]['request_message_id']+'.json')
                    request=self.store._read(path)
                    request['decision_ref']['snapshot_id']=record['decision_snapshot_ids'][0]
                    self.store._write(path, request)
                else:
                    extra=human_input('TEST-new-after-failure', answers={})
                    self.store.save_artifact(rid, extra['artifact_id'], extra)
                count=len(self.client.calls)
                with self.assertRaises(OrchestrationError): self.o.recover_review_checkpoint(rid)
                self.assertEqual(len(self.client.calls), count)

    def test_early_failure_changed_model_and_invalid_output_cannot_use_tail(self):
        early=self.failed('A06')
        self.assertIsNone(self.o.recover_review_checkpoint(early['run_record']['run_id']))
        invalid=self.failed(error=ValueError('TEST invalid candidate'))
        self.assertIsNone(self.o.recover_review_checkpoint(invalid['run_record']['run_id']))
        late=self.failed()
        self.handlers['A01'].mode='MODEL'
        self.assertIsNone(self.o.recover_review_checkpoint(late['run_record']['run_id']))

    def test_changed_implementation_cannot_use_tail_checkpoint(self):
        failed = self.failed()
        count = len(self.client.calls)
        self.o.implementation_fingerprint = 'sha256:' + '0' * 64
        self.assertIsNone(self.o.recover_review_checkpoint(failed['run_record']['run_id']))
        self.assertEqual(len(self.client.calls), count)

    def test_a12_failure_only_retries_gate(self):
        failed=self.failed('A12')
        offset=len(self.client.calls)
        result=self.o.recover_review_checkpoint(failed['run_record']['run_id'])
        self.assertEqual(self.client.calls[offset:], ['A12'])
        self.assertEqual(result['run_record']['status'], 'AWAITING_HUMAN')
