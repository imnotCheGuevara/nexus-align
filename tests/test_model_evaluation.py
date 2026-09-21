"""Report integrity tests; never contact a model provider."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from scripts.evaluate_t006 import CASES, run_case
from scripts.evaluate_t006_model import summarize, write_report, assess_saved, semantic_checks, annotation_hashes, model_inputs


class ModelEvaluationTests(unittest.TestCase):
    def test_showcase_keeps_failed_attempts_and_business_metrics_unmeasured(self):
        from scripts.render_t006_showcase import render
        from scripts.evaluate_t006_model import ROOT
        report=json.loads((ROOT/'examples/evaluation/v2-smoke/model-report.json').read_text())
        report['model']['model']='<script>unsafe</script>'
        page=render(report)
        self.assertIn('3 / 4',page)
        self.assertIn('run.t006.high.1',page)
        self.assertIn('尚未测量',page)
        self.assertIn('&lt;script&gt;',page)
        self.assertNotIn('<script>unsafe',page)

    def test_showcase_labels_checkpoint_success_separately_from_fixed_suite(self):
        from scripts.render_t006_showcase import render
        from scripts.evaluate_t006_model import ROOT
        root=ROOT/'examples/evaluation/postgres'
        report=json.loads((root/'model-report.json').read_text())
        continuation=json.loads((root/'continuation.json').read_text())
        page=render(report, continuation)
        self.assertIn('恢复链路已通过', page)
        self.assertIn('10 / 12', page)
        self.assertIn('不是一次无中断', page)
        self.assertIn('不是', page)
        self.assertIn('¥4.6737', page)
        final=json.loads((root/'final/model-report.json').read_text())
        verification=json.loads((root/'final/verification.json').read_text())
        page=render(final, verification)
        self.assertIn('最终版本三轮评估已完成：10/12', page)
        self.assertIn('¥2.7076', page)
        self.assertIn('¥7.3813 / ¥10', page)
        self.assertNotIn('未重新完成整套', page)
        final['experiment_complete']=False
        self.assertNotIn('最终版本三轮评估已完成', render(final, verification))

    def test_experiment_ids_preserve_history_and_reject_path_traversal(self):
        from scripts.evaluate_t006_model import experiment_run_id
        from app.store import StoreError
        self.assertEqual(experiment_run_id('approved', 1), 'run.t006.approved.1')
        self.assertEqual(experiment_run_id('approved', 1, 'run.t006.final'), 'run.t006.final.approved.1')
        with self.assertRaises(StoreError): experiment_run_id('approved', 1, '../escape')

    def test_fact_oracle_rejects_wrong_capacity_and_approval_date(self):
        from scripts.evaluate_t006_model import ROOT
        expected = json.loads((ROOT/'examples/evaluation/model-expectations.json').read_text())
        artifacts = [
            {'artifact_type': 'ISSUE_GRAPH', 'content': {'resource_facts': expected['resource_facts']}},
            {'artifact_type': 'CLARIFICATION', 'content': {'normalized_answers': [
                {'request_id': 'request.orbit.asset-approval', 'response_data': expected['approval']['approved']}]}},
        ]
        self.assertEqual(semantic_checks(artifacts, 'approved'), {})
        artifacts[0]['content']['resource_facts']['capacity'] = 99
        artifacts[1]['content']['normalized_answers'][0]['response_data']['approved_on'] = '2026-09-18'
        mismatches = semantic_checks(artifacts, 'approved')
        self.assertIn('capacity', mismatches)
        self.assertIn('approval.approved_on', mismatches)

    def test_recorded_false_escalation_remains_an_evaluation_failure(self):
        from app.demo import DEFAULT_PACKAGE, load_demo_inputs
        from scripts.evaluate_t006 import score_case
        from scripts.evaluate_t006_model import ROOT
        suite = json.loads(CASES.read_text())
        evidence = json.loads((ROOT/'examples/evaluation/model-evidence/run.t006.approved.3.json').read_text())
        _, artifacts = load_demo_inputs(DEFAULT_PACKAGE, True)
        result = score_case(suite['cases'][0], evidence['decision'], evidence['run_record'],
                            artifacts, suite['expected_roles'], suite['critical_source_refs'])
        self.assertFalse(result['passed'])
        self.assertFalse(result['checks']['gate'])
        self.assertTrue(result['checks']['valid_contract'])
        self.assertEqual(result['actual_gate'], 'HUMAN_REVIEW')

    def test_changed_or_missing_oracle_fingerprint_cannot_rewrite_history(self):
        with TemporaryDirectory() as directory:
            output = Path(directory)
            for fingerprint in ('outdated', None):
                report = {**annotation_hashes(), 'runs': []}
                if fingerprint is None:
                    report.pop('semantic_oracle_sha256')
                else:
                    report['semantic_oracle_sha256'] = fingerprint
                target = output/'model-report.json'
                target.write_text(json.dumps(report))
                before = target.read_bytes()
                with self.assertRaisesRegex(ValueError, 'Annotations changed or are unversioned'):
                    assess_saved(output)
                self.assertEqual(target.read_bytes(), before)
                self.assertFalse((output/'model-report.reassessed.json').exists())

    def test_schedule_evidence_changes_input_and_expectation_together(self):
        from scripts.evaluate_t006_model import CASES as MODEL_CASES
        suite = json.loads(MODEL_CASES.read_text())
        complete, incomplete = suite['cases'][:2]
        self.assertEqual(complete['expected_gates'], ['NO_MEETING'])
        self.assertNotIn('NO_MEETING', incomplete['expected_gates'])
        for case in (complete, incomplete):
            _, artifacts = model_inputs(case)
            source = next(a for a in artifacts if a.get('content', {}).get('source_id') == 'src.shared-design-capacity')
            excerpt = next(e for e in source['content']['excerpts'] if e['quote_span'] == 'capacity.schedule')
            self.assertEqual(excerpt['text'], case['schedule_evidence'])
            self.assertTrue(all('TEST' in a['artifact_id'] for a in artifacts if a['artifact_type'] == 'HUMAN_INPUT'))
        self.assertIn('UNKNOWN', incomplete['schedule_evidence'])
        self.assertIn('2026-09-23', complete['schedule_evidence'])

    def test_failed_attempt_is_in_gate_and_time_denominators(self):
        rows = [{'case_id': 'approved', 'passed': True, 'actual_gate': 'NO_MEETING', 'elapsed_seconds': 10},
                {'case_id': 'approved', 'passed': False, 'execution_error': 'TimeoutError', 'elapsed_seconds': 30}]
        summary = summarize(rows)['approved']
        self.assertEqual(summary['gates'], {'ERROR': 1, 'NO_MEETING': 1})
        self.assertEqual(summary['failed_runs'], 1)
        self.assertEqual(summary['median_system_seconds'], 20)
        self.assertEqual(summary['passed'], 1)

    def test_persisted_report_recovery_does_not_label_rules_as_live_model(self):
        suite = json.loads(CASES.read_text())
        case = suite['cases'][0]
        with TemporaryDirectory() as directory:
            output = Path(directory)
            # Same store nesting used by the live runner, using offline agents here.
            run_case(case, output/'runs')
            row = {'run_id': 'run.eval.approved', 'case_id': 'approved', 'repetition': 1,
                   'elapsed_seconds': 1, 'passed': False, 'execution_error': 'OldReportError'}
            settings = {'model': {'model': 'TEST', 'prompt_version': 'TEST'}, 'commit': 'TEST',
                        'repetitions': 2, 'cases': [case],
                        **annotation_hashes()}
            write_report(output, [row], settings)
            original_bytes = (output/"model-report.json").read_bytes()
            report = assess_saved(output)
            self.assertEqual((output/"model-report.json").read_bytes(), original_bytes)
            self.assertTrue((output/"model-report.reassessed.json").exists())
            self.assertFalse(report['experiment_complete'])
            self.assertEqual(report['planned_runs'], 2)
            self.assertEqual(report['completed_attempts'], 1)
            result = report['runs'][0]
            self.assertNotIn('execution_error', result)
            self.assertEqual(result['actual_gate'], 'NO_MEETING')
            self.assertFalse(result['checks']['model_execution'])
            self.assertFalse(result['passed'])


if __name__ == '__main__':
    unittest.main()
