"""Report integrity tests; never contact a model provider."""
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from scripts.evaluate_t006 import CASES, run_case
from scripts.evaluate_t006_model import summarize, write_report, assess_saved, semantic_checks


class ModelEvaluationTests(unittest.TestCase):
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
                        'suite_sha256': hashlib.sha256(CASES.read_bytes()).hexdigest()}
            write_report(output, [row], settings)
            report = assess_saved(output)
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
