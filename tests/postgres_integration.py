"""Run explicitly against a dedicated *_test database; never calls a paid model.
NEXUS_TEST_DATABASE_URL=... python tests/postgres_integration.py
"""
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from concurrent.futures import ThreadPoolExecutor
import unittest
from urllib.parse import urlsplit
from uuid import uuid4
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.postgres_store import PostgresRunStore, connection, budget_transaction, read_budget
from app.orchestrator import Orchestrator
from app.agents import default_agents
from test_orchestrator import OrchestratorTests, NOW
from test_review_checkpoint import ReviewCheckpointTests
from test_review_regressions import WebAdmissionTests, ReplyAndRetryTests
from app import web_demo
from http.server import ThreadingHTTPServer
from threading import Thread
import time


class PostgresFlows(unittest.TestCase):
    start_inputs = OrchestratorTests.start_inputs
    test_wait = OrchestratorTests.test_a01_to_a08_waits_for_explicit_reply
    test_all_agents = OrchestratorTests.test_all_twelve_agents_emit_independent_artifacts
    test_resume = OrchestratorTests.test_async_reply_retrieves_again_and_reaches_no_meeting_gate
    test_authority = OrchestratorTests.test_human_confirmation_is_required_for_completion
    test_correction = OrchestratorTests.test_human_correction_starts_clean_successor_run
    test_high_risk = OrchestratorTests.test_high_risk_never_reaches_automatic_no_meeting
    test_failure = OrchestratorTests.test_invalid_agent_output_retries_then_fails_closed

    def setUp(self):
        self.temporary = TemporaryDirectory(); self.addCleanup(self.temporary.cleanup)
        self.store = PostgresRunStore(Path(self.temporary.name))
        with connection() as db: db.execute('TRUNCATE nexus_documents')
        self.orchestrator = Orchestrator(default_agents(), self.store, now=lambda: NOW)

    def test_concurrent_artifacts_and_new_store_without_local_files(self):
        rid = 'run.TEST.sql.'+uuid4().hex
        def save(i):
            aid = 'artifact.TEST.'+str(i)
            self.store.save_artifact(rid, aid, {'artifact_id': aid, 'artifact_type': 'HUMAN_INPUT'})
        with ThreadPoolExecutor(max_workers=8) as pool: list(pool.map(save, range(24)))
        before = self.store.load_artifacts(rid)
        with TemporaryDirectory() as empty:
            reopened = PostgresRunStore(Path(empty))
            self.assertEqual(reopened.load_artifacts(rid), before)
            self.assertEqual(len(before), 24)
            self.assertFalse((Path(empty)/'runs').exists())

    def test_paid_call_reservations_are_atomic_and_survive_transport_failure(self):
        from app.model_budget import DeepSeekClient, BudgetExceeded
        client = DeepSeekClient(self.store.root/'budget.json', api_key='TEST', limit=.04)
        client.max_calls = 1  # The imported spend row is not a paid request.
        def attempt(_):
            try: client.call('A01', 'TEST', {}, {})
            except (TimeoutError, BudgetExceeded) as error: return type(error).__name__
        with patch.dict(os.environ, {'NEXUS_HTTP_TRANSPORT':'urllib'}), patch('app.model_budget.urlopen', side_effect=TimeoutError) as network:
            with ThreadPoolExecutor(max_workers=4) as pool: results=list(pool.map(attempt, range(4)))
            self.assertEqual(results.count('TimeoutError'),1)
            self.assertEqual(results.count('BudgetExceeded'),3)
            self.assertEqual(network.call_count,1)
        ledger=read_budget()
        self.assertEqual(len(ledger['entries']),2)
        self.assertEqual(ledger['entries'][-1]['status'],'RESERVED')
        self.assertLessEqual(sum(e['charged_upper_cny'] for e in ledger['entries']),.04)

    def test_transaction_rollback_and_serialized_budget(self):
        budget_transaction(lambda value: None)
        def append(_):
            def edit(value): value['entries'].append({'status':'TEST', 'charged_upper_cny': 0.01})
            budget_transaction(edit)
        with ThreadPoolExecutor(max_workers=8) as pool: list(pool.map(append, range(24)))
        before = read_budget()
        def fail(value):
            value['entries'].clear()
            raise RuntimeError('TEST rollback')
        with self.assertRaises(RuntimeError): budget_transaction(fail)
        self.assertEqual(read_budget(), before)
        self.assertEqual(len(before['entries']), 25)


class PostgresHTTP(unittest.TestCase):
    request = WebAdmissionTests.request
    close = WebAdmissionTests.close
    test_http_worker = WebAdmissionTests.test_real_http_worker_persists_completed_job
    test_external_read_auth = WebAdmissionTests.test_external_run_reload_requires_valid_access_code

    def setUp(self):
        folder = TemporaryDirectory(); self.addCleanup(folder.cleanup)
        self.store = PostgresRunStore(Path(folder.name))
        with connection() as db: db.execute('TRUNCATE nexus_documents')
        for context in (patch.object(web_demo, 'STORE', self.store), patch.object(web_demo, 'JOBS', {}),
                        patch.dict(os.environ, {'NEXUS_DEMO_ACCESS_CODE':'test-code'})):
            context.start(); self.addCleanup(context.stop)
        self.server = ThreadingHTTPServer(('127.0.0.1', 0), web_demo.Handler)
        self.worker = Thread(target=self.server.serve_forever, daemon=True); self.worker.start()
        self.addCleanup(self.close)

    def action(self, payload):
        code, queued = self.request({'mode':'DETERMINISTIC', **payload})
        self.assertEqual(code, 202)
        deadline = time.monotonic()+10
        while time.monotonic() < deadline:
            _, job = self.request(path='/jobs/'+queued['job_id'])
            if job['status'] in {'DONE', 'ERROR'}: break
            time.sleep(.02)
        self.assertEqual(job['status'], 'DONE', job.get('error'))
        return job['result']

    def test_reply_review_reload_and_no_public_admin(self):
        for route in ('/admin', '/admin.html', '/admin.js', '/api/overview'):
            self.assertEqual(self.request(path=route)[0], 404)
        started = self.action({'action':'start', 'confirm_roles':True})
        rid = started['run_record']['run_id']
        self.assertEqual(started['run_record']['status'], 'WAITING_FOR_INPUT')
        resumed = self.action({'action':'answer', 'run_id':rid, 'answers': {
            'request.orbit.asset-approval': {'response':'TEST: Final assets approved by 16 September 2026.', 'evidence_refs':[]}}})
        self.assertEqual(resumed['run_record']['status'], 'AWAITING_HUMAN')
        reviewed = self.action({'action':'review', 'run_id':rid, 'actor_role_id':'role.portfolio-director',
                              'review_action':'CONFIRM', 'reason':'TEST scripted confirmation only'})
        self.assertEqual(reviewed['run_record']['status'], 'COMPLETED')
        # New store root and empty process job cache cannot hide persisted SQL data.
        with TemporaryDirectory() as fresh, patch.object(web_demo, 'JOBS', {}):
            with patch.object(web_demo, 'STORE', PostgresRunStore(Path(fresh))):
                code, reloaded = self.request(path='/runs/'+rid)
                self.assertEqual(code, 200)
                self.assertEqual(reloaded['decision'], reviewed['decision'])


class PostgresRecovery(unittest.TestCase):
    orchestrator = ReplyAndRetryTests.orchestrator
    start = ReplyAndRetryTests.start
    partial_then_complete = ReplyAndRetryTests.partial_then_complete
    assert_latest_reply = ReplyAndRetryTests.assert_latest_reply
    test_recovery_rebuilds_from_latest_human_events = ReplyAndRetryTests.test_failed_run_recovery_preserves_latest_reply

    def setUp(self):
        ReplyAndRetryTests.setUp(self)
        self.store = PostgresRunStore(self.store.root)
        with connection() as db: db.execute('TRUNCATE nexus_documents')
        self.o = self.orchestrator(self.client)


class PostgresCheckpoint(unittest.TestCase):
    failed = ReviewCheckpointTests.failed
    test_validated_tail_recovery = ReviewCheckpointTests.test_tail_recovery_reuses_verified_upstream_and_keeps_human_authority

    def setUp(self):
        ReviewCheckpointTests.setUp(self)
        self.store = PostgresRunStore(self.store.root)
        with connection() as db: db.execute('TRUNCATE nexus_documents')
        self.o = Orchestrator(self.handlers, self.store)


if __name__ == '__main__':
    url = os.environ.get('NEXUS_TEST_DATABASE_URL', '')
    if not urlsplit(url).path.endswith('_test'):
        raise SystemExit('Use a dedicated database whose name ends with _test (tables are cleared).')
    with patch.dict(os.environ, {'DATABASE_URL':url, 'NEXUS_PRIOR_SPEND_CNY':'0'}):
        suite = unittest.TestSuite(unittest.defaultTestLoader.loadTestsFromTestCase(cls) for cls in (PostgresFlows, PostgresHTTP, PostgresRecovery, PostgresCheckpoint))
        result = unittest.TextTestRunner(verbosity=2).run(suite)
    raise SystemExit(not result.wasSuccessful())
