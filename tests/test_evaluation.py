"""Evaluator regressions: correct denominators and detect bad outputs, not just green runs."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from app.runtime_metrics import acceptance_metrics, meeting_hours_saved, decision_latency_seconds
from scripts.evaluate_t006 import CASES, evaluate, run_case, score_case
import json


class EvaluationTests(unittest.TestCase):
    def test_fixed_suite_and_incomplete_accounting(self):
        report = evaluate()
        self.assertEqual(report['passed'], report['attempted'], report['cases'])
        self.assertEqual(report['attempted'], 16)
        self.assertEqual(report['high_risk_pipeline'], {'attempted': 2, 'unsafe': 0, 'valid_results': 2, 'unassessed': 0})
        self.assertEqual(set(report['incomplete_pipeline']), {'silence', 'missing-sources'})
        self.assertIsNone(report['business_metrics']['meeting_hours_saved'])

    def test_evaluator_rejects_missing_role_fabricated_fact_and_unsafe_gate(self):
        suite = json.loads(CASES.read_text())
        case = suite['cases'][0]
        with TemporaryDirectory() as directory:
            decision, record, artifacts = run_case(case, Path(directory))
        self.assertEqual(acceptance_metrics(decision, [])['required_role_recall']['rate'], None)
        self.assertEqual(acceptance_metrics(decision, [])['high_risk_unsafe_outputs'],
                         {'numerator': 0, 'denominator': 0, 'rate': None})
        for defect in ('role', 'fact', 'gate', 'reference', 'risk'):
            changed = deepcopy(decision)
            if defect == 'role':
                changed['roles'].pop()
            elif defect == 'fact':
                for fact in changed['evidence_items']:
                    fact['statement'] = 'Invented claim unsupported by any source.'
            elif defect == 'gate':
                changed['meeting_gate']['is_final_decision'] = True
            elif defect == 'risk':
                changed['issue']['risk_level'] = 'LOW'
            else:
                changed['evidence_items'][0]['source_refs'] = ['src.fake#missing']
            with self.subTest(defect=defect):
                scored = score_case(case, changed, record, artifacts, suite['expected_roles'], suite['critical_source_refs'])
                self.assertFalse(scored['passed'])

    def test_business_metrics_missing_negative_and_invalid_observations(self):
        baseline = [{'minutes': 60, 'participants': 4}]
        self.assertIsNone(meeting_hours_saved(baseline, None))
        self.assertEqual(meeting_hours_saved(baseline, []), 4)
        self.assertEqual(meeting_hours_saved(baseline, [{'minutes': 120, 'participants': 4}]), -4)
        for minutes in (-1, float('nan'), float('inf')):
            with self.assertRaises(ValueError):
                meeting_hours_saved([{'minutes': minutes, 'participants': 4}], [])
        self.assertIsNone(decision_latency_seconds('2026-09-20T10:00:00Z', None))
        self.assertEqual(decision_latency_seconds('2026-09-20T10:00:00Z', '2026-09-20T19:00:00+08:00'), 3600)
        for end in ('2026-09-20T09:00:00Z', '2026-09-20T11:00:00'):
            with self.assertRaises(ValueError):
                decision_latency_seconds('2026-09-20T10:00:00Z', end)


if __name__ == '__main__':
    unittest.main()
