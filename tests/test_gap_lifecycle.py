"""Conditional gaps follow current feasibility, never role names or stale conflicts."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from app.demo import DEFAULT_PACKAGE, load_demo_inputs, human_input
from app.orchestrator import Orchestrator, OrchestratorConfig
from app.semantic_agents import semantic_agents
from app.store import JsonRunStore
from tests.test_semantic_agents import ReplayClient, FIXTURE, START, FEEDBACK


class GapLifecycleTests(unittest.TestCase):
    def run_scenario(self, check, owner, response_data, feedback=False, correction=None):
        candidate = deepcopy(FIXTURE['A02'])
        candidate['missing_evidence'] = [{'question': 'Conditional resource priority decision',
                                          'blocking': True, 'owner_role_id': owner, 'check': check}]
        with TemporaryDirectory() as directory, patch.dict(FIXTURE, {'A02': candidate}):
            store = JsonRunStore(Path(directory))
            handlers = semantic_agents(ReplayClient())
            for handler in handlers.values():
                handler.mode = 'MOCK'
            orchestrator = Orchestrator(handlers, store, OrchestratorConfig(max_attempts=1, max_clarification_rounds=8))
            decision, artifacts = load_demo_inputs(DEFAULT_PACKAGE, True)
            answer = human_input('TEST-gap', answers={'request.orbit.asset-approval': {
                'response': 'Explicit test response.', 'response_data': response_data}})
            if feedback:
                first = orchestrator.start(decision, artifacts, plan=START)
                result = orchestrator.resume(first['run_record']['run_id'], [answer], FEEDBACK)
            else:
                result = orchestrator.start(decision, artifacts+[answer])
            if correction is not None:
                update = human_input('TEST-corrected-gap', answers={'request.orbit.asset-approval': {
                    'response': 'Explicit correction.', 'response_data': correction}})
                result = orchestrator.recompute(result['run_record']['run_id'], [update])
            return result

    def test_current_feasibility_clears_only_typed_tradeoff_in_both_orders(self):
        for feedback in (False, True):
            with self.subTest(feedback=feedback):
                result = self.run_scenario('RESOURCE_PRIORITY_TRADEOFF', 'role.portfolio-director',
                    {'kind': 'ASSET_APPROVAL', 'status': 'CONFIRMED', 'approved_on': '2026-09-16'}, feedback)
                self.assertNotEqual(result['run_record']['status'], 'FAILED')
                self.assertFalse(result['decision']['evidence_gaps'][0]['blocking'])
                self.assertEqual(result['decision']['meeting_gate']['recommendation'], 'NO_MEETING')

    def test_unknown_gap_is_not_cleared_for_either_formerly_privileged_owner(self):
        for owner in ('role.portfolio-director', 'role.design-resource-owner'):
            with self.subTest(owner=owner):
                result = self.run_scenario('OTHER', owner,
                    {'kind': 'ASSET_APPROVAL', 'status': 'CONFIRMED', 'approved_on': '2026-09-16'}, True)
                self.assertTrue(result['decision']['evidence_gaps'][0]['blocking'])
                self.assertNotEqual(result['decision']['meeting_gate']['recommendation'], 'NO_MEETING')

    def test_withdrawn_approval_reactivates_the_conditional_blocker(self):
        result = self.run_scenario('RESOURCE_PRIORITY_TRADEOFF', 'role.portfolio-director',
            {'kind': 'ASSET_APPROVAL', 'status': 'CONFIRMED', 'approved_on': '2026-09-16'},
            correction={'kind': 'ASSET_APPROVAL', 'status': 'REJECTED'})
        self.assertTrue(result['decision']['evidence_gaps'][0]['blocking'])
        self.assertNotEqual(result['decision']['meeting_gate']['recommendation'], 'NO_MEETING')

    def test_late_rejected_or_unknown_approval_keeps_tradeoff_blocking(self):
        for status, day in (('CONFIRMED', '2026-09-18'), ('REJECTED', None), ('UNKNOWN', None)):
            with self.subTest(status=status):
                response = {'kind': 'ASSET_APPROVAL', 'status': status}
                if day:
                    response['approved_on'] = day
                result = self.run_scenario('RESOURCE_PRIORITY_TRADEOFF', 'role.portfolio-director', response)
                self.assertNotEqual(result['run_record']['status'], 'FAILED')
                self.assertTrue(result['decision']['evidence_gaps'][0]['blocking'])
                self.assertNotEqual(result['decision']['meeting_gate']['recommendation'], 'NO_MEETING')


if __name__ == '__main__':
    unittest.main()
