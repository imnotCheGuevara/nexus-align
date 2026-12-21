"""PR #16 regressions: chronological replies, bounded retries and HTTP admission.

All human replies here are synthetic test inputs, never actual approvals.
"""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
import io
import os
import json
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import time
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from jsonschema import Draft202012Validator

from app import web_demo
from app.agents import default_agents
from app.demo import DEFAULT_PACKAGE, ROLE_IDS, human_input, load_demo_inputs
from app.model_budget import BudgetExceeded, DeepSeekClient, ModelTransportError, ModelOutputError
from app.orchestrator import Orchestrator, OrchestratorConfig
from app.postgres_store import PostgresRunStore
from app.semantic_agents import semantic_agents, SCHEMAS
from app.store import JsonRunStore, StoreError
from test_semantic_agents import ReplayClient, START, FEEDBACK, FIXTURE


class ReplyAndRetryTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.store = JsonRunStore(Path(folder.name))
        self.client = ReplayClient()
        self.o = self.orchestrator(self.client)

    def orchestrator(self, client):
        handlers = semantic_agents(client)
        for handler in handlers.values():
            handler.mode = "MOCK"
        return Orchestrator(handlers, self.store,
                            OrchestratorConfig(max_attempts=2, max_clarification_rounds=8))

    def start(self, plan=START):
        decision, artifacts = load_demo_inputs(DEFAULT_PACKAGE, True)
        return self.o.start(decision, artifacts, plan=plan)

    def partial_then_complete(self, fail=False):
        result = self.start()
        run_id = result["run_record"]["run_id"]
        partial = human_input("zzz-partial", answers={"request.orbit.asset-approval": {"response": "批准"}})
        result = self.o.resume(run_id, [partial], FEEDBACK)
        self.assertEqual(result["run_record"]["status"], "WAITING_FOR_INPUT")
        complete = human_input("aaa-complete", answers={"request.orbit.asset-approval": {
            "response": "Approved on 16 September 2026."}})
        original = self.client.call

        def call(aid, *args, **kwargs):
            if fail and aid == "A09":
                raise ValueError("Synthetic deterministic validation failure")
            return original(aid, *args, **kwargs)

        with patch.object(self.client, "call", side_effect=call):
            return self.o.resume(run_id, [complete], FEEDBACK)

    def assert_latest_reply(self, result):
        request = next(r for r in result["decision"]["requests"] if r["request_id"] == "request.orbit.asset-approval")
        self.assertEqual(request["response"], "Approved on 16 September 2026.")
        self.assertEqual(request["status"], "ANSWERED")
        self.assertEqual(result["run_record"]["status"], "AWAITING_HUMAN")
        self.assertEqual(next(c for c in result['decision']['conflicts'] if c['type']=='RESOURCE')['status'], 'RESOLVED')

    def test_partial_complete_recompute_preserves_latest_reply_and_legacy_history(self):
        result = self.partial_then_complete()
        self.assert_latest_reply(result)
        run_id = result["run_record"]["run_id"]
        for legacy in (False, True):
            with self.subTest(legacy=legacy):
                if legacy:
                    (self.store.root / "runs" / run_id / "artifact-order.json").unlink()
                correction = human_input("test-role-correction", role_confirmations={rid: True for rid in ROLE_IDS})
                self.assert_latest_reply(self.o.recompute(run_id, [correction], plan=web_demo.CORRECTION_PLAN))

    def test_failed_run_recovery_preserves_latest_reply(self):
        result = self.partial_then_complete(fail=True)
        self.assertEqual(result["run_record"]["status"], "FAILED")
        job = {"job_id": "a" * 32, "status": "QUEUED"}
        with patch.object(web_demo, "STORE", self.store), patch.object(web_demo, "orchestrator", return_value=self.o):
            with patch.object(self.o, "start", wraps=self.o.start) as restart:
                web_demo.execute(job, {"action": "recover", "mode": "DETERMINISTIC", "run_id": result["run_record"]["run_id"]})
            self.assertTrue(all(a["artifact_type"] in {"ISSUE_INPUT", "SOURCE_MATERIAL", "HUMAN_INPUT"}
                                for a in restart.call_args.args[1]))
        self.assertEqual(self.store.load_run(result["run_record"]["run_id"]), result["run_record"])
        self.assertEqual(job["status"], "DONE")
        self.assert_latest_reply(job["result"])

    def test_model_receives_only_latest_reply_but_audit_retains_history(self):
        original = self.client.call
        seen = []
        def call(aid, task, data, schema, **kwargs):
            if aid == "A08":
                replies = [human['answers']['request.orbit.asset-approval']['response']
                           for human in data['inputs']['HUMAN_INPUT'] if 'request.orbit.asset-approval' in human.get('answers', {})]
                self.assertLessEqual(len(replies), 1)
                seen.extend(replies)
            return original(aid, task, data, schema, **kwargs)
        with patch.object(self.client, "call", side_effect=call):
            result = self.partial_then_complete()
        self.assertEqual(seen[-1], "Approved on 16 September 2026.")
        humans = [item for item in self.store.load_artifacts(result['run_record']['run_id']) if item['artifact_type']=='HUMAN_INPUT']
        self.assertTrue(any(item['content'].get('answers', {}).get('request.orbit.asset-approval', {}).get('response') == '批准' for item in humans))

    def test_unknown_approval_keeps_original_question_open(self):
        result = self.start()
        candidate = {'answers': [{'request_id': 'request.orbit.asset-approval', 'interpretation': 'Date unknown',
                      'stance': 'UNKNOWN', 'approved_on': None, 'allocation': None}], 'next_questions': []}
        reply = human_input('TEST-unknown', answers={'request.orbit.asset-approval': {'response': 'Approval date unknown.'}})
        with patch.object(self.client, 'call', return_value=(candidate, {})):
            result = self.o.resume(result['run_record']['run_id'], [reply], FEEDBACK)
        self.assertEqual(result['run_record']['status'], 'WAITING_FOR_INPUT')
        question = next(r for r in result['decision']['requests'] if r['request_id']=='request.orbit.asset-approval')
        self.assertEqual(question['status'], 'OPEN')

    def test_transient_model_errors_retry_and_exhaustion_stops(self):
        errors = [TimeoutError(), HTTPError("https://test.invalid", 503, "test", {}, None),
                  HTTPError("https://test.invalid", 429, "test", {}, None),
                  json.JSONDecodeError("test", "", 0), ModelOutputError("incomplete")]
        for error in errors:
            with self.subTest(error=type(error).__name__):
                with patch.object(self.client, "call", side_effect=[error, (deepcopy(FIXTURE["A01"]), {})]) as call:
                    result = self.start(["A01"])
                self.assertEqual(call.call_count, 2)
                self.assertEqual([c["status"] for c in result["run_record"]["calls"]], ["FAILED", "SUCCEEDED"])
                self.assertTrue(result["run_record"]["calls"][0]["error"]["retryable"])
        with patch.object(self.client, "call", side_effect=TimeoutError) as call:
            result = self.start(["A01"])
        self.assertEqual(call.call_count, 2)
        self.assertEqual(result["run_record"]["status"], "FAILED")
        self.assertIn("PROCESSING_FAILURE", result["decision"]["workflow"]["flags"])

    def test_provider_unavailable_is_explicit_and_keeps_bounded_retries(self):
        for error in (ModelTransportError(True, 503),
                      HTTPError("https://test.invalid", 503, "test", {}, None)):
            with self.subTest(transport=type(error).__name__), patch.object(self.client, "call", side_effect=error) as call:
                result = self.start(["A01"])
            self.assertEqual(call.call_count, 2)
            self.assertEqual(result["run_record"]["status"], "FAILED")
            self.assertEqual(result["run_record"]["calls"][-1]["error"]["code"], "agent.model-unavailable")
            self.assertEqual(result["decision"]["meeting_gate"]["recommendation"], "HUMAN_REVIEW")

    def test_portfolio_whole_package_route_is_blocked_without_retry(self):
        original = self.client.call
        captured = {}
        all_refs = [item["ref"] for item in FIXTURE["A02"]["selections"]]
        def broad_route(agent_id, task, data, schema, **kwargs):
            candidate, receipt = original(agent_id, task, data, schema, **kwargs)
            if agent_id == "A06":
                captured.update(data)
                for route in candidate["routes"]:
                    if route["role_id"] == "role.portfolio-director":
                        route["evidence_refs"] = all_refs
            return candidate, receipt
        with patch.object(self.client, "call", side_effect=broad_route):
            result = self.start()
        record = result["run_record"]
        self.assertEqual(record["status"], "FAILED")
        self.assertEqual(record["calls"][-1]["agent_id"], "A06")
        self.assertEqual(record["calls"][-1]["error"]["code"], "agent.routing-disclosure")
        self.assertFalse(record["calls"][-1]["error"]["retryable"])
        self.assertEqual(sum(c["agent_id"] == "A06" for c in record["calls"]), 1)
        self.assertEqual(captured["max_evidence_refs_per_role"], len(set(all_refs)) - 1)
        self.assertFalse(any(a["artifact_type"] == "ROUTING_PLAN"
                             for a in self.store.load_artifacts(record["run_id"])))

    def test_initial_failure_recovers_from_original_inputs_without_partial_outputs(self):
        for failed_agent in ("A01", "A04"):
            with self.subTest(failed_agent=failed_agent):
                original_call = self.client.call
                def unavailable(agent_id, *args, **kwargs):
                    if agent_id == failed_agent:
                        raise ModelTransportError(True, 503)
                    return original_call(agent_id, *args, **kwargs)
                with patch.object(self.client, "call", side_effect=unavailable):
                    failed = self.start()
                old = failed["run_record"]
                self.assertEqual(old["status"], "FAILED")
                job = {"job_id": "recovery-" + failed_agent, "status": "QUEUED"}
                with patch.object(web_demo, "STORE", self.store), patch.object(web_demo, "orchestrator", return_value=self.o):
                    with patch.object(self.o, "start", wraps=self.o.start) as restart:
                        web_demo.execute(job, {"action": "recover", "mode": "MODEL", "run_id": old["run_id"]})
                    seeded_artifacts = restart.call_args.args[1]
                self.assertEqual(job["status"], "DONE")
                new = job["result"]["run_record"]
                self.assertEqual(new["supersedes_run_id"], old["run_id"])
                self.assertNotEqual(new["run_id"], old["run_id"])
                self.assertEqual(new["status"], "WAITING_FOR_INPUT")
                self.assertEqual(self.store.load_run(old["run_id"]), old)
                self.assertTrue(all(a["artifact_type"] in {"ISSUE_INPUT", "SOURCE_MATERIAL", "HUMAN_INPUT"}
                                    for a in seeded_artifacts))
                self.assertEqual(sum(a["artifact_type"] == "SOURCE_MATERIAL" for a in seeded_artifacts), 4)

    def test_schema_failure_retries_but_budget_auth_and_safety_failures_do_not(self):
        with patch.object(self.client, "call", side_effect=[({}, {}), (deepcopy(FIXTURE["A01"]), {})]) as call:
            result = self.start(["A01"])
        self.assertEqual(call.call_count, 2)
        self.assertEqual(result["run_record"]["calls"][-1]["status"], "SUCCEEDED")
        for error in [BudgetExceeded(), ValueError("Invalid evidence"), HTTPError("https://test.invalid", 401, "test", {}, None)]:
            with self.subTest(error=type(error).__name__):
                with patch.object(self.client, "call", side_effect=error) as call:
                    result = self.start(["A01"])
                self.assertEqual(call.call_count, 1)
                self.assertEqual(result["run_record"]["status"], "FAILED")

    def test_retry_reserves_again_and_cannot_exceed_budget(self):
        for exhaust in (False, True):
            with self.subTest(exhaust=exhaust):
                client = DeepSeekClient(self.store.root / (str(exhaust) + ".json"), "test-key")
                self.o = self.orchestrator(client)
                calls = []

                def network(*args, **kwargs):
                    calls.append(1)
                    if len(calls) == 1:
                        if exhaust:
                            client.limit = sum(e["charged_upper_cny"] for e in json.loads(client.ledger.read_text())["entries"])
                        raise TimeoutError()
                    return io.BytesIO(json.dumps({"usage": {"prompt_tokens": 100, "completion_tokens": 100},
                        "choices": [{"finish_reason": "stop", "message": {"content": json.dumps(FIXTURE["A01"])}}]}).encode())

                with patch.dict("os.environ", {"NEXUS_HTTP_TRANSPORT": "urllib"}), patch("app.model_budget.urlopen", side_effect=network):
                    result = self.start(["A01"])
                entries = json.loads(client.ledger.read_text())["entries"]
                self.assertEqual(len(calls), 1 if exhaust else 2)
                self.assertEqual(len(entries), 1 if exhaust else 2)
                self.assertEqual(entries[0]["status"], "RESERVED")
                self.assertLessEqual(sum(e["charged_upper_cny"] for e in entries), client.limit)
                self.assertEqual(result["run_record"]["calls"][-1]["status"], "FAILED" if exhaust else "SUCCEEDED")

    def test_schema_valid_candidate_errors_retry_without_applying_bad_candidate(self):
        cases = []
        bad = deepcopy(FIXTURE['A01']); bad['source_ids'].pop()
        cases.append(('A01', bad))
        bad = deepcopy(FIXTURE['A02']); bad['selections'][0]['ref'] = 'src.absent#unknown'
        cases.append(('A02', bad))
        bad = deepcopy(FIXTURE['A04']); bad['roles'].pop()
        cases.append(('A04', bad))
        bad = deepcopy(FIXTURE['A05']); bad['profiles'].append(deepcopy(bad['profiles'][0]))
        cases.append(('A05', bad))
        bad = deepcopy(FIXTURE['A03']); bad['delivery_start'] = '2026-02-30'
        cases.append(('A03', bad))
        for aid, candidate in cases:
            with self.subTest(agent=aid):
                Draft202012Validator(SCHEMAS[aid]).validate(candidate)
                original = self.client.call
                attempts = []
                def call(agent, *args, **kwargs):
                    if agent == aid:
                        attempts.append(1)
                        if len(attempts) == 1:
                            return candidate, {}
                    return original(agent, *args, **kwargs)
                with patch.object(self.client, 'call', side_effect=call):
                    result = self.start(list(START[:START.index(aid)+1]))
                self.assertEqual(len(attempts), 2)
                calls = [c for c in result['run_record']['calls'] if c['agent_id'] == aid]
                self.assertEqual([c['status'] for c in calls], ['FAILED', 'SUCCEEDED'])
                self.assertTrue(calls[0]['error']['retryable'])
                self.assertEqual(calls[0]['output_artifact_ids'], [])
                run = result['run_record']['run_id']
                response = self.store._read(self.store.root / 'runs' / run / 'messages' / (calls[0]['response_message_id']+'.json'))
                self.assertEqual(response['candidate_updates'], [])

    def test_repeated_semantic_candidate_error_exhausts_and_keeps_human_path(self):
        bad = deepcopy(FIXTURE['A01']); bad['source_ids'].pop()
        with patch.object(self.client, 'call', return_value=(bad, {})) as call:
            result = self.start(['A01'])
        self.assertEqual(call.call_count, 2)
        self.assertEqual(result['run_record']['status'], 'FAILED')
        self.assertIn('PROCESSING_FAILURE', result['decision']['workflow']['flags'])
        self.assertEqual(result['decision']['errors'][0]['code'], 'agent.retry-exhausted')

    def test_model_authority_violation_remains_nonretryable(self):
        bad = deepcopy(FIXTURE['A04'])
        bad['roles'][0]['responsibilities'] = ['DECISION_AUTHORITY']
        original = self.client.call
        attempts = []
        def call(aid, *args, **kwargs):
            if aid == 'A04':
                attempts.append(1)
                return bad, {}
            return original(aid, *args, **kwargs)
        with patch.object(self.client, 'call', side_effect=call):
            result = self.start(['A01', 'A02', 'A03', 'A04'])
        self.assertEqual(len(attempts), 1)
        self.assertFalse(result['run_record']['calls'][-1]['error']['retryable'])

    def test_provider_structure_errors_retry_and_preserve_budget(self):
        valid = {'usage': {'prompt_tokens': 100, 'completion_tokens': 100},
                 'choices': [{'finish_reason': 'stop', 'message': {'content': json.dumps(FIXTURE['A01'])}}]}
        invalid = [{}, {'choices': []}, {'choices': None}, {'choices': [None]}, [],
                   {'choices': [{'finish_reason': 'stop'}]},
                   {'choices': [{'finish_reason': 'stop', 'message': {'content': None}}]},
                   {'choices': [{'message': {'content': '{}'}}]}, {'usage': None}]
        for index, bad in enumerate(invalid):
            with self.subTest(response=bad):
                client = DeepSeekClient(self.store.root / f'provider-{index}.json', 'test-key')
                self.o = self.orchestrator(client)
                replies = [io.BytesIO(json.dumps(value).encode()) for value in (bad, valid)]
                with patch.dict('os.environ', {'NEXUS_HTTP_TRANSPORT': 'urllib'}), patch('app.model_budget.urlopen', side_effect=replies) as network:
                    result = self.start(['A01'])
                self.assertEqual(network.call_count, 2)
                self.assertEqual([c['status'] for c in result['run_record']['calls']], ['FAILED', 'SUCCEEDED'])
                entries = json.loads(client.ledger.read_text())['entries']
                self.assertEqual(len(entries), 2)
                self.assertGreater(entries[0]['charged_upper_cny'], 0)

    def test_semantic_retry_cannot_send_when_budget_is_exhausted(self):
        client = DeepSeekClient(self.store.root / 'candidate-budget.json', 'test-key')
        self.o = self.orchestrator(client)
        bad = deepcopy(FIXTURE['A01']); bad['source_ids'].pop()
        def network(*args, **kwargs):
            client.limit = sum(e['charged_upper_cny'] for e in json.loads(client.ledger.read_text())['entries'])
            # Missing usage retains the full reservation; the next attempt must stop.
            return io.BytesIO(json.dumps({'choices': [{'finish_reason': 'stop', 'message': {'content': json.dumps(bad)}}]}).encode())
        with patch.dict('os.environ', {'NEXUS_HTTP_TRANSPORT': 'urllib'}), patch('app.model_budget.urlopen', side_effect=network) as network:
            result = self.start(['A01'])
        self.assertEqual(network.call_count, 1)
        self.assertEqual(result['run_record']['status'], 'FAILED')
        self.assertEqual(result['run_record']['calls'][-1]['error']['code'], 'agent.model-budget')


class MemoryDatabase:
    """SQL boundary fake; no claim of an online PostgreSQL acceptance test."""
    def __init__(self):
        self.documents = {}
        self.rows = []
    def __enter__(self): return self
    def __exit__(self, *args): pass
    def execute(self, sql, params=()):
        self.rows = []
        if sql.startswith("INSERT"):
            self.documents[params[0]] = json.loads(params[1])
        elif "WHERE left(key" in sql:
            self.rows = [(deepcopy(value),) for key, value in sorted(self.documents.items()) if key.startswith(params[1])]
        elif "WHERE key=" in sql:
            self.rows = [(deepcopy(self.documents[params[0]]),)] if params[0] in self.documents else []
        return self
    def fetchone(self): return self.rows[0] if self.rows else None
    def fetchall(self): return self.rows


class StoreOrderTests(unittest.TestCase):
    def test_both_stores_preserve_submission_order_and_idempotent_resaves(self):
        for cls in (JsonRunStore, PostgresRunStore):
            with self.subTest(store=cls.__name__), TemporaryDirectory() as folder, patch("app.postgres_store.connection", return_value=MemoryDatabase()):
                store = cls(Path(folder))
                old = human_input("zzz", answers={"request.test": {"response": "old"}})
                new = human_input("aaa", answers={"request.test": {"response": "new"}})
                for item in (old, new, old):
                    store.save_artifact("run.test", item["artifact_id"], item)
                self.assertEqual(store.load_artifacts("run.test"), [old, new])

    def test_legacy_call_history_orders_both_stores(self):
        for cls in (JsonRunStore, PostgresRunStore):
            with self.subTest(store=cls.__name__), TemporaryDirectory() as folder, patch("app.postgres_store.connection", return_value=MemoryDatabase()):
                store = cls(Path(folder))
                old, new = human_input("zzz"), human_input("aaa")
                for item in (old, new):
                    store._write(store.root / "runs/run.test/artifacts" / (item["artifact_id"] + ".json"), item)
                store.save_run("run.test", {"calls": [
                    {"input_artifact_ids": [old["artifact_id"]], "output_artifact_ids": []},
                    {"input_artifact_ids": [old["artifact_id"], new["artifact_id"]], "output_artifact_ids": []}]})
                self.assertEqual(store.load_artifacts("run.test"), [old, new])
                next_reply = human_input("000-next")
                store.save_artifact("run.test", next_reply["artifact_id"], next_reply)
                self.assertEqual(store.load_artifacts("run.test"), [old, new, next_reply])

    def test_legacy_unknown_order_is_not_guessed(self):
        with TemporaryDirectory() as folder:
            store = JsonRunStore(Path(folder))
            for name in ("aaa", "zzz"):
                item = human_input(name, answers={"request.test": {"response": name}})
                store._write(store.root / "runs/run.test/artifacts" / (item["artifact_id"] + ".json"), item)
            with self.assertRaisesRegex(StoreError, "Legacy reply order"):
                store.load_artifacts("run.test")

    def test_interrupted_write_fails_closed_instead_of_returning_old_reply(self):
        with TemporaryDirectory() as folder:
            store = JsonRunStore(Path(folder))
            old, new = human_input('zzz'), human_input('aaa')
            store.save_artifact('run.test', old['artifact_id'], old)
            original = store._write
            def interrupted(path, document):
                if path.name == 'artifact-order.json':
                    raise StoreError('Synthetic index write failure')
                original(path, document)
            with patch.object(store, '_write', side_effect=interrupted), self.assertRaises(StoreError):
                store.save_artifact('run.test', new['artifact_id'], new)
            with self.assertRaisesRegex(StoreError, 'inconsistent'):
                store.load_artifacts('run.test')


class CurlTransportTests(unittest.TestCase):
    def test_curl_classifies_http_status_and_retains_failed_reservations(self):
        for status, retryable in ((429, True), (503, True), (401, False), (400, False)):
            with self.subTest(status=status), TemporaryDirectory() as folder:
                client = DeepSeekClient(Path(folder) / "budget.json", "test-key")
                output = subprocess.CompletedProcess([], 0, '{}\n' + str(status), '')
                with patch.dict("os.environ", {"NEXUS_HTTP_TRANSPORT": "curl"}), patch("app.model_budget.subprocess.run", return_value=output):
                    with self.assertRaises(ModelTransportError) as caught:
                        client.call("A01", "test", {}, {})
                self.assertEqual(caught.exception.retryable, retryable)
                self.assertEqual(json.loads(client.ledger.read_text())["entries"][0]["status"], "RESERVED")

    def test_curl_timeout_is_explicit_and_success_still_decodes(self):
        with TemporaryDirectory() as folder:
            client = DeepSeekClient(Path(folder) / "budget.json", "test-key")
            result = {"usage": {"prompt_tokens": 10, "completion_tokens": 10},
                      "choices": [{"finish_reason": "stop", "message": {"content": '{"ok": true}'}}]}
            outputs = [subprocess.CompletedProcess([], 28, '', ''),
                       subprocess.CompletedProcess([], 0, json.dumps(result) + '\n200', '')]
            with patch.dict("os.environ", {"NEXUS_HTTP_TRANSPORT": "curl"}), patch("app.model_budget.subprocess.run", side_effect=outputs):
                with self.assertRaises(TimeoutError):
                    client.call("A01", "test", {}, {})
                candidate, receipt = client.call("A01", "test", {}, {})
            self.assertEqual(candidate, {"ok": True})
            self.assertEqual(receipt["status"], "RECEIVED")


class WebAdmissionTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.store = JsonRunStore(Path(folder.name))
        for context in (patch.object(web_demo, "STORE", self.store), patch.object(web_demo, "JOBS", {}),
                        patch.dict("os.environ", {"NEXUS_DEMO_ACCESS_CODE": "test-code"}),
                        patch.object(web_demo, "Thread")):
            context.start()
            self.addCleanup(context.stop)
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), web_demo.Handler)
        self.worker = Thread(target=self.server.serve_forever, daemon=True)
        self.worker.start()
        self.addCleanup(self.close)

    def close(self):
        self.server.shutdown()
        self.worker.join(timeout=3)
        self.server.server_close()

    def request(self, payload=None, path="/action", host=None, access_code=None):
        conn = HTTPConnection(*self.server.server_address, timeout=5)
        try:
            headers = {"Content-Type": "application/json"}
            if access_code is not None:
                headers["X-Demo-Access-Code"] = access_code
            if host:
                headers["Host"] = host
            conn.request("POST" if payload is not None else "GET", path,
                         json.dumps(payload) if payload is not None else None, headers)
            response = conn.getresponse()
            return response.status, json.loads(response.read())
        finally:
            conn.close()

    def test_external_run_reload_requires_valid_access_code(self):
        decision, artifacts = load_demo_inputs(DEFAULT_PACKAGE, True)
        result = Orchestrator(default_agents(), self.store).start(decision, artifacts)
        path = "/runs/" + result["run_record"]["run_id"]
        self.assertEqual(self.request(path=path, host="demo.example")[0], 403)
        self.assertEqual(self.request(path=path, host="demo.example", access_code="wrong")[0], 403)
        code, restored = self.request(path=path, host="demo.example", access_code="test-code")
        self.assertEqual(code, 200)
        self.assertEqual(restored["run_record"]["run_id"], result["run_record"]["run_id"])

    def test_external_job_progress_requires_valid_access_code(self):
        code, queued = self.request({"action":"start", "mode":"DETERMINISTIC", "access_code":"test-code"}, host="demo.example")
        self.assertEqual(code, 202)
        path = "/jobs/" + queued["job_id"]
        self.assertEqual(self.request(path=path, host="demo.example")[0], 403)
        self.assertEqual(self.request(path=path, host="demo.example", access_code="test-code")[0], 200)

    def test_completed_jobs_do_not_block_and_evicted_results_remain_readable(self):
        for i in range(101):
            identifier = f"{i:032x}"
            job = {"job_id": identifier, "status": "DONE", "finished_at": time.monotonic(), "result": {"test": i}}
            web_demo.JOBS[identifier] = job
            self.store._write(self.store.root / "jobs" / (identifier + ".json"), job)
        code, _ = self.request({"action": "start", "mode": "DETERMINISTIC"})
        self.assertEqual(code, 202)
        self.assertNotIn("0" * 32, web_demo.JOBS)
        self.assertEqual(self.request(path="/jobs/" + "0" * 32), (200, {"job_id": "0" * 32,
            "status": "DONE", "finished_at": self.store._read(self.store.root / "jobs" / ("0" * 32 + ".json"))["finished_at"],
            "result": {"test": 0}}))
        for job in web_demo.JOBS.values():
            if job["status"] == "DONE":
                job["finished_at"] = time.monotonic() - 601
        self.request(path="/jobs/" + "0" * 32)
        self.assertTrue(all(job["status"] == "QUEUED" for job in web_demo.JOBS.values()))

    def test_concurrent_queue_limit_is_atomic(self):
        with ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(lambda _: self.request({"action": "start", "mode": "DETERMINISTIC"})[0], range(16)))
        self.assertEqual(results.count(202), web_demo.MAX_PENDING_JOBS)
        self.assertEqual(results.count(429), 16 - web_demo.MAX_PENDING_JOBS)

    @patch.dict(os.environ, {"DEEPSEEK_API_KEY": "synthetic-test-key"})
    def test_external_actions_require_code_for_both_modes(self):
        for mode in ("MODEL", "DETERMINISTIC"):
            payload = {"action": "start", "mode": mode}
            self.assertEqual(self.request(payload, host="demo.example")[0], 403)
            payload["access_code"] = "wrong"
            self.assertEqual(self.request(payload, host="demo.example")[0], 403)
            payload["access_code"] = "test-code"
            self.assertEqual(self.request(payload, host="demo.example")[0], 202)

    def test_real_http_worker_persists_completed_job(self):
        with patch.object(web_demo, "Thread", Thread):
            code, response = self.request({"action": "start", "mode": "DETERMINISTIC", "confirm_roles": True})
        self.assertEqual(code, 202)
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            code, job = self.request(path="/jobs/" + response["job_id"])
            if job["status"] in {"DONE", "ERROR"}:
                break
            time.sleep(.02)
        self.assertEqual(job["status"], "DONE")
        self.assertEqual(job["result"]["run_record"]["status"], "WAITING_FOR_INPUT")


if __name__ == "__main__":
    unittest.main()
