"""Offline model-output contract and safety tests; no paid API or human approval."""
from copy import deepcopy
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from app.demo import load_demo_inputs, DEFAULT_PACKAGE, human_input
from app.orchestrator import Orchestrator, OrchestratorConfig, build_initial_decision
from app.semantic_agents import semantic_agents, SCHEMAS, SemanticAgent
from app.model_budget import DeepSeekClient, BudgetExceeded
from app.runtime_contract import validate_exchange
from app.store import JsonRunStore

FIXTURE = json.loads((Path(__file__).parent / "fixtures/semantic-candidates.json").read_text())
START = ("A01", "A02", "A03", "A04", "A05", "A06", "A07", "A09", "A10", "A08", "A11", "A12")
FEEDBACK = ("A08", "A02", "A03", "A04", "A05", "A06", "A07", "A09", "A10", "A08", "A11", "A12")


class ReplayClient:
    def __init__(self):
        self.calls = []

    def call(self, aid, task, data, schema, **kwargs):
        self.calls.append(aid)
        answer = deepcopy(FIXTURE[aid])
        if aid == "A10":
            templates = {c["kind"]: c for c in answer["classifications"]}
            answer["classifications"] = [{**deepcopy(templates[c["type"]]), "conflict_id": c["conflict_id"]}
                                         for c in data["decision"]["conflicts"]]
        if aid == "A08":
            answers = {}
            for item in data["inputs"].get("HUMAN_INPUT", []):
                answers.update(item.get("answers", {}))
            answer["answers"] = [{"request_id": rid, "interpretation": value["response"],
                                  "stance": "CONFIRMED", "approved_on": "2026-09-16", "allocation": None} for rid, value in answers.items()]
        return answer, {"status": "OFFLINE_REPLAY", "charged_upper_cny": 0}


class SemanticTests(unittest.TestCase):
    def test_routing_resolves_retrieved_evidence_ids_and_rejects_unknown_ids(self):
        from app.semantic_agents import ModelCandidateError, RoutingDisclosureError
        evidence = [{'evidence_id': f'evidence.{i}', 'statement': 'source fact',
                     'source_refs': [f'src.test#paragraph.{i}']} for i in range(1, 7)]
        view = {'roles': [{'role_id': 'role.test'}], 'evidence_items': evidence, 'requests': []}
        request = {'input_artifacts': [{'artifact_type': 'DECISION_VIEW', 'content': view}]}
        candidate = {'routes': [{'role_id': 'role.test', 'evidence_refs': ['evidence.1', 'src.test#paragraph.1'],
                                'reason': 'relevant', 'need_to_answer': [], 'need_to_provide': [],
                                'excluded_reason': 'unrelated facts excluded'}]}
        original = deepcopy(candidate)
        agent = SemanticAgent('A06', None)
        status, _, content, _ = agent.adapt(request, candidate)
        self.assertEqual(status, 'SUCCEEDED')
        self.assertEqual(content['routes'][0]['evidence_refs'], ['src.test#paragraph.1'])
        self.assertEqual(content['routes'][0]['facts'], [{'text': 'source fact', 'ref': 'src.test#paragraph.1'}])
        self.assertEqual(candidate, original)
        candidate['routes'][0]['evidence_refs'] = ['evidence.unknown']
        with self.assertRaises(ModelCandidateError):
            agent.adapt(request, candidate)
        candidate['routes'][0]['evidence_refs'] = [e['evidence_id'] for e in evidence]
        with self.assertRaises(RoutingDisclosureError):
            agent.adapt(request, candidate)

    def test_invalid_output_logs_schema_location_without_source_text(self):
        from jsonschema import Draft202012Validator
        error = next(Draft202012Validator(SCHEMAS['A06']).iter_errors(
            {'routes': [{'role_id': 'PRIVATE-SOURCE-TEXT'}]}))
        agent = SemanticAgent('A06', None)
        request = {'call_id': 'call.diagnostic', 'attempt': 2}
        with patch.object(agent, 'process', side_effect=error), \
                patch.object(agent, '_envelope', return_value='failed'), \
                self.assertLogs('app.semantic_agents', level='ERROR') as logs:
            self.assertEqual(agent(request), 'failed')
        output = '\n'.join(logs.output)
        self.assertIn('ValidationError schema=', output)
        self.assertIn('call.diagnostic attempt=2', output)
        self.assertNotIn('PRIVATE-SOURCE-TEXT', output)

    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.store = JsonRunStore(Path(self.temp.name))
        self.client = ReplayClient()
        self.handlers = semantic_agents(self.client)
        for handler in self.handlers.values():
            handler.mode = "MOCK"
        self.o = Orchestrator(self.handlers, self.store, OrchestratorConfig(max_attempts=1, max_clarification_rounds=8))

    def start(self):
        d, a = load_demo_inputs(DEFAULT_PACKAGE, True)
        return self.o.start(d, a, plan=START)

    def test_routing_prompt_uses_source_refs_not_evidence_record_ids(self):
        original = self.client.call
        seen = []
        def capture(aid, task, data, schema, **kwargs):
            if aid == 'A06':
                seen.append(data)
            return original(aid, task, data, schema, **kwargs)
        with patch.object(self.client, 'call', side_effect=capture):
            self.start()
        self.assertTrue(seen)
        self.assertTrue(all('#' in ref and not ref.startswith('evidence.') for ref in seen[0]['allowed_refs']))
        self.assertIn('never an evidence.N', seen[0]['citation_rule'])

    def test_stale_model_readiness_prose_cannot_override_final_state(self):
        original = self.client.call
        seen = []
        def stale(aid, task, data, schema, **kwargs):
            candidate, receipt = original(aid, task, data, schema, **kwargs)
            if aid == "A11":
                seen.append(data["decision"])
                candidate["reasons"] = ["readiness NOT_ASSESSED score null"]
            if aid == "A12":
                candidate["reason"] = "readiness NOT_ASSESSED score null"
            return candidate, receipt
        with patch.object(self.client, "call", side_effect=stale):
            first = self.start()
            reply = human_input("test-audit", answers={"request.orbit.asset-approval": {"response":"Approved on 16 September 2026."}})
            result = self.o.resume(first["run_record"]["run_id"], [reply], FEEDBACK)
        self.assertTrue(seen)
        self.assertNotIn("readiness", seen[0])
        self.assertEqual(result["decision"]["readiness"]["status"], "READY")
        self.assertNotIn("NOT_ASSESSED", str(result["decision"]["readiness"]["reasons"]))
        self.assertNotIn("NOT_ASSESSED", result["decision"]["meeting_gate"]["reason"])
        self.assertTrue(any(a["content"].get("model_analysis", {}).get("reason") == "readiness NOT_ASSESSED score null" for a in self.store.load_artifacts(result["run_record"]["run_id"])))

    def test_twelve_independent_entries_and_feedback_recompute(self):
        r = self.start()
        self.assertEqual(r["run_record"]["status"], "WAITING_FOR_INPUT")
        self.assertEqual({c["type"] for c in r["decision"]["conflicts"]}, {"MEANING", "RESOURCE"})
        rid = r["run_record"]["run_id"]
        answer = human_input("offline-test", answers={"request.orbit.asset-approval": {"response": "Approved on 16 September 2026."}})
        r = self.o.resume(rid, [answer], FEEDBACK)
        self.assertEqual(set(self.client.calls), set(SCHEMAS))
        self.assertEqual(r["run_record"]["status"], "AWAITING_HUMAN")
        self.assertEqual(r["decision"]["meeting_gate"]["recommendation"], "NO_MEETING")
        self.assertNotIn("action", r["decision"]["human_review"])
        for aid in ("A02", "A03", "A04", "A05", "A06", "A07", "A09", "A10"):
            self.assertGreaterEqual(self.client.calls.count(aid), 2)
        for call in r["run_record"]["calls"]:
            request = self.store._read(self.store.root / "runs" / rid / "messages" / (call["request_message_id"]+".json"))
            response = self.store._read(self.store.root / "runs" / rid / "messages" / (call["response_message_id"]+".json"))
            self.assertEqual(validate_exchange(request, response), [])

    def test_approval_without_date_waits_for_followup(self):
        r = self.start()
        rid = r["run_record"]["run_id"]
        candidate = {"answers": [{"request_id": "request.orbit.asset-approval",
                     "interpretation": "Approval stated; date missing", "stance": "CONFIRMED",
                     "approved_on": None, "allocation": None}], "next_questions": []}
        answer = human_input("partial-reply", answers={"request.orbit.asset-approval": {"response": "批准"}})
        with patch.object(self.client, "call", return_value=(candidate, {})):
            r = self.o.resume(rid, [answer], FEEDBACK)
        self.assertEqual(r["run_record"]["status"], "WAITING_FOR_INPUT")
        self.assertEqual(r["decision"]["requests"][0]["status"], "OPEN")
        self.assertIn("YYYY-MM-DD", r["decision"]["requests"][0]["question"])
        self.assertTrue(any(a["content"].get("answers", {}).get("request.orbit.asset-approval", {}).get("response") == "批准" for a in self.store.load_artifacts(rid) if a["artifact_type"] == "HUMAN_INPUT"))
        self.assertEqual(r["decision"]["meeting_gate"]["recommendation"], "NOT_EVALUATED")
        complete = human_input("complete-reply", answers={"request.orbit.asset-approval": {"response": "Approved on 16 September 2026."}})
        r = self.o.resume(rid, [complete], FEEDBACK)
        self.assertEqual(r["run_record"]["status"], "AWAITING_HUMAN")

    def test_inferred_year_cannot_clear_resource_conflict(self):
        r = self.start()
        rid = r["run_record"]["run_id"]
        partial = human_input("no-year", answers={"request.orbit.asset-approval": {"response": "批准，于9月16日获批"}})
        r = self.o.resume(rid, [partial], FEEDBACK)
        self.assertEqual(r["run_record"]["status"], "WAITING_FOR_INPUT")
        self.assertEqual(r["decision"]["requests"][0]["status"], "OPEN")
        self.assertEqual(next(c for c in r["decision"]["conflicts"] if c["type"] == "RESOURCE")["status"], "OPEN")
        complete = human_input("full-year", answers={"request.orbit.asset-approval": {"response": "2026年9月16日已获批"}})
        r = self.o.resume(rid, [complete], FEEDBACK)
        self.assertEqual(r["run_record"]["status"], "AWAITING_HUMAN")
        self.assertEqual(next(c for c in r["decision"]["conflicts"] if c["type"] == "RESOURCE")["status"], "RESOLVED")

    def test_added_fact_reaches_intake_as_human_assertion(self):
        initial = self.start()
        correction = human_input("fact-update")
        correction["content"]["additional_facts"] = {
            "statement": "Orbit priority is P0", "provided_by_role_id": "role.portfolio-director",
            "classification": "TO_CONFIRM"}
        captured = []
        original = self.client.call
        def call(aid, task, data, schema, **kwargs):
            if aid == "A01":
                captured.extend(data["inputs"].get("HUMAN_INPUT", []))
            return original(aid, task, data, schema, **kwargs)
        with patch.object(self.client, "call", side_effect=call):
            self.o.recompute(initial["run_record"]["run_id"], [correction], plan=START)
        self.assertIn(correction["content"], captured)

    def test_approval_gap_uses_full_date_and_preserves_unrelated_blocker(self):
        for approved_on, satisfied in (("2025-05-01", True), ("2026-09-18", False), (None, False)):
            with self.subTest(approved_on=approved_on):
                candidate = deepcopy(FIXTURE["A02"])
                candidate["missing_evidence"] = [
                    {"question": "Incorrect model request for a matching 2026 year",
                     "blocking": True, "owner_role_id": "role.orbit-lead", "check": "ASSET_APPROVAL_DEADLINE"},
                    {"question": "Unrelated missing licensing evidence", "blocking": True,
                     "owner_role_id": "role.orbit-lead", "check": "OTHER"}]
                with patch.dict(FIXTURE, {"A02": candidate}):
                    initial = self.start()
                    reply = human_input("date-check", answers={"request.orbit.asset-approval": {
                        "response": "Explicit approval " + str(approved_on),
                        "response_data": {"kind": "ASSET_APPROVAL", "status": "CONFIRMED" if approved_on else "UNKNOWN",
                                          "approved_on": approved_on}}})
                    result = self.o.resume(initial["run_record"]["run_id"], [reply], FEEDBACK)
                self.assertNotEqual(result["run_record"]["status"], "FAILED")
                gaps = result["decision"]["evidence_gaps"]
                self.assertEqual(any(g["gap_id"] == "gap.retrieval.1" for g in gaps), not satisfied)
                self.assertTrue(next(g for g in gaps if g["gap_id"] == "gap.retrieval.2")["blocking"])
                self.assertNotEqual(result["decision"]["readiness"]["status"], "READY")

    def test_new_untyped_gap_is_rejected_before_adoption(self):
        candidate = deepcopy(FIXTURE["A02"])
        candidate["missing_evidence"] = [{"question": "How should overcapacity be allocated?",
            "blocking": True, "owner_role_id": "role.portfolio-director"}]
        with patch.dict(FIXTURE, {"A02": candidate}):
            result = self.start()
        self.assertEqual(result["run_record"]["status"], "FAILED")
        self.assertEqual(result["decision"]["meeting_gate"]["recommendation"], "HUMAN_REVIEW")
        self.assertFalse(any(g["question"] == candidate["missing_evidence"][0]["question"]
                             for g in result["decision"]["evidence_gaps"]))

    def test_missing_evidence_is_owned_by_information_holder(self):
        candidate = deepcopy(FIXTURE["A02"])
        candidate["missing_evidence"] = [{"question": "Will the design resource owner reserve the early block?",
                                          "blocking": False, "owner_role_id": "role.design-resource-owner", "check": "OTHER"}]
        with patch.dict(FIXTURE, {"A02": candidate}):
            r = self.start()
        self.assertEqual(r["decision"]["evidence_gaps"][0]["owner_role_ids"], ["role.design-resource-owner"])
        candidate["missing_evidence"][0]["owner_role_id"] = "role.unknown"
        with patch.dict(FIXTURE, {"A02": candidate}):
            r = self.start()
        self.assertEqual(r["run_record"]["status"], "FAILED")

    def test_resolved_resource_plan_preserves_untyped_gaps(self):
        r = self.start()
        rid = r["run_record"]["run_id"]
        candidate = deepcopy(FIXTURE["A02"])
        candidate["missing_evidence"] = [
            {"question": "Will the design resource owner reserve the unallocated 18 September block?",
             "blocking": True, "owner_role_id": "role.design-resource-owner", "check": "OTHER"},
            {"question": "Does the portfolio director record a P0 exception for Orbit?",
             "blocking": False, "owner_role_id": "role.portfolio-director", "check": "OTHER"},
            {"question": "How does the portfolio director resolve the eight-hour overcapacity?",
             "blocking": True, "owner_role_id": "role.portfolio-director", "check": "RESOURCE_PRIORITY_TRADEOFF"},
        ]
        original = self.client.call

        def call(agent_id, *args, **kwargs):
            if agent_id == "A02":
                self.client.calls.append(agent_id)
                return deepcopy(candidate), {"status": "OFFLINE_REPLAY", "charged_upper_cny": 0}
            return original(agent_id, *args, **kwargs)

        answer = human_input("reintroduced-gaps", answers={"request.orbit.asset-approval": {
            "response": "Approved on 16 September 2026."}})
        with patch.object(self.client, "call", side_effect=call):
            r = self.o.resume(rid, [answer], FEEDBACK)

        resource = next(c for c in r["decision"]["conflicts"] if c["type"] == "RESOURCE")
        self.assertEqual(resource["status"], "RESOLVED")
        self.assertTrue(r["decision"]["evidence_gaps"][0]["blocking"])
        self.assertFalse(r["decision"]["evidence_gaps"][2]["blocking"])
        self.assertEqual(r["decision"]["readiness"]["status"], "NOT_READY")
        self.assertEqual(r["decision"]["meeting_gate"]["recommendation"], "HUMAN_REVIEW")

    def test_old_waiting_run_without_gap_owner_can_resume(self):
        candidate = deepcopy(FIXTURE["A02"])
        candidate["missing_evidence"] = [{"question": "Confirm the early block", "blocking": False,
                                          "owner_role_id": "role.design-resource-owner", "check": "OTHER"}]
        with patch.dict(FIXTURE, {"A02": candidate}):
            r = self.start()
        rid = r["run_record"]["run_id"]
        old = next(a for a in self.store.load_artifacts(rid) if a["artifact_type"] == "EVIDENCE_CANDIDATES")
        old["content"]["missing_evidence"][0].pop("owner_role_id")
        old["content"]["missing_evidence"][0].pop("check")
        self.store.save_artifact(rid, old["artifact_id"], old)
        reply = human_input("old-run-reply", answers={"request.orbit.asset-approval": {
            "response": "Approved on 16 September 2026."}})
        r = self.o.resume(rid, [reply], ("A08",))
        self.assertEqual(r["run_record"]["calls"][-1]["status"], "SUCCEEDED")
        self.assertEqual(r["decision"]["evidence_gaps"][0]["owner_role_ids"], ["role.design-resource-owner"])

    def test_all_twelve_fail_on_missing_upstream_without_calling_model(self):
        for aid, handler in self.handlers.items():
            with self.subTest(aid=aid):
                request = {"call_id": "call.test", "attempt": 1, "message_id": "msg.test", "run_id": "run.test",
                           "decision_ref": {}, "agent_id": aid, "created_at": "2026-09-17T00:00:00Z", "input_artifacts": []}
                self.assertEqual(handler(request)["status"], "FAILED")
        self.assertEqual(self.client.calls, [])

    def test_empty_duplicate_unknown_and_changed_profiles_fail_exchange(self):
        r = self.start(); rid = r["run_record"]["run_id"]
        call = next(c for c in r["run_record"]["calls"] if c["agent_id"] == "A05")
        folder = self.store.root / "runs" / rid / "messages"
        q = self.store._read(folder / (call["request_message_id"]+".json"))
        base = self.store._read(folder / (call["response_message_id"]+".json"))
        for mutation in ("empty", "duplicate", "unknown", "responsibilities", "unknown-info"):
            with self.subTest(mutation=mutation):
                response = deepcopy(base); profiles=response["output_artifacts"][0]["content"]["profiles"]
                if mutation == "empty": profiles.clear()
                elif mutation == "duplicate": profiles[1]=deepcopy(profiles[0])
                elif mutation == "unknown": profiles[0]["role_id"]="role.unknown"
                elif mutation == "responsibilities": profiles[0]["known"]["responsibilities"]=[]
                else: profiles[0]["unknown"]=[]
                self.assertTrue(validate_exchange(q,response))

    def test_fabricated_citation_is_not_applied(self):
        with patch.dict(FIXTURE, {"A02": {"selections": [{"ref":"src.fake#fake", "classification":"VERIFIED_FACT", "relevance":"fake"}], "missing_evidence":[]}}):
            r=self.start()
        self.assertEqual(r["run_record"]["status"],"FAILED")
        self.assertEqual(r["decision"]["evidence_items"],[])

    def test_changed_capacity_is_recomputed_and_overallocation_stays_open(self):
        a=deepcopy(FIXTURE["A03"]);a["capacity"]["value"]=30
        # A numeric value not present in its cited capacity statement is rejected.
        with patch.dict(FIXTURE,{"A03":a}):
            r=self.start()
        self.assertEqual(r["run_record"]["status"],"FAILED")

    def test_supported_changed_fact_changes_resource_result(self):
        d, artifacts = load_demo_inputs(DEFAULT_PACKAGE, True)
        for artifact in artifacts:
            if artifact["artifact_type"] == "SOURCE_MATERIAL":
                for excerpt in artifact["content"]["excerpts"]:
                    excerpt["text"] = excerpt["text"].replace("36 allocatable hours", "30 usable hours")
        modified = deepcopy(FIXTURE["A03"]); modified["capacity"]["value"] = 30
        with patch.dict(FIXTURE, {"A03": modified}):
            r = self.o.start(d, artifacts, plan=START)
            answer=human_input("test-only",answers={"request.orbit.asset-approval":{"response":"Approved on 16 September 2026."}})
            r=self.o.resume(r["run_record"]["run_id"],[answer],FEEDBACK)
        conflict=next(c for c in r["decision"]["conflicts"] if c["type"]=="RESOURCE")
        self.assertEqual(conflict["status"],"OPEN")
        self.assertIn("14h", conflict["summary"])
        self.assertNotEqual(r["decision"]["meeting_gate"]["recommendation"],"NO_MEETING")

    def test_each_agent_rejects_malformed_model_output(self):
        r=self.start();rid=r["run_record"]["run_id"]
        self.o.resume(rid,[human_input("test-only",answers={"request.orbit.asset-approval":{"response":"Approved on 16 September 2026."}})],FEEDBACK)
        record=self.store.load_run(rid)
        for aid in SCHEMAS:
            with self.subTest(agent=aid):
                call=next(c for c in record["calls"] if c["agent_id"]==aid)
                q=self.store._read(self.store.root/"runs"/rid/"messages"/(call["request_message_id"]+".json"))
                with patch.object(self.client,"call",return_value=({},{})):
                    response=self.handlers[aid](q)
                self.assertEqual(response["status"],"FAILED")
                self.assertEqual(response["candidate_updates"],[])

    def test_high_risk_and_score_threshold_remain_local(self):
        for risk, score, expected in (("HIGH", .9, "HUMAN_REVIEW"), ("MEDIUM", .69, "HUMAN_REVIEW"), ("MEDIUM", .70, "NO_MEETING")):
            with self.subTest(risk=risk,score=score):
                d,a=load_demo_inputs(DEFAULT_PACKAGE,True);a[0]["content"]["risk_level"]=risk
                d=build_initial_decision(a[0]["content"])
                readiness={**FIXTURE["A11"],"score":score}
                with patch.dict(FIXTURE,{"A11":readiness}):
                    r=self.o.start(d,a,plan=START)
                    answer=human_input("test-threshold",answers={"request.orbit.asset-approval":{"response":"Approved on 16 September 2026."}})
                    r=self.o.resume(r["run_record"]["run_id"],[answer],FEEDBACK)
                self.assertEqual(r["decision"]["meeting_gate"]["recommendation"],expected)
                self.assertNotIn("action",r["decision"]["human_review"])

    def test_role_correction_keeps_replies_but_recomputes_safety(self):
        r=self.start(); answer=human_input("test-answer",answers={"request.orbit.asset-approval":{"response":"Approved on 16 September 2026."}})
        r=self.o.resume(r["run_record"]["run_id"],[answer],FEEDBACK)
        correction=human_input("test-correction",role_confirmations={"role.portfolio-director":False})
        r=self.o.recompute(r["run_record"]["run_id"],[correction],plan=START)
        self.assertIn("AUTHORITY_UNCLEAR",r["decision"]["workflow"]["flags"])
        self.assertEqual(r["decision"]["meeting_gate"]["recommendation"],"HUMAN_REVIEW")
        self.assertTrue(any(q["status"]=="ANSWERED" for q in r["decision"]["requests"]))


class BudgetTests(unittest.TestCase):
    def test_expanded_budget_preserves_cumulative_usage(self):
        with TemporaryDirectory() as directory, patch.dict("os.environ", {"NEXUS_BUDGET_CNY": "10", "NEXUS_MAX_MODEL_CALLS": "400"}):
            ledger = Path(directory) / "ledger.json"
            ledger.write_text(json.dumps({"entries": [{"charged_upper_cny": .02}] * 180}))
            client = DeepSeekClient(ledger, "not-a-real-key")
            self.assertEqual((client.limit, client.max_calls), (10, 400))
            with patch("app.model_budget.urlopen", side_effect=TimeoutError):
                with self.assertRaises(TimeoutError):
                    client.call("A01", "task", {}, SCHEMAS["A01"])
            self.assertEqual(len(json.loads(ledger.read_text())["entries"]), 181)
            client.max_calls = 181
            with patch("app.model_budget.urlopen") as network:
                with self.assertRaises(BudgetExceeded):
                    client.call("A01", "task", {}, SCHEMAS["A01"])
                network.assert_not_called()

    def test_budget_denies_before_network_and_reservations_survive_failure(self):
        with TemporaryDirectory() as directory:
            client=DeepSeekClient(Path(directory)/"ledger.json", "not-a-real-key", limit=.0001)
            with patch("app.model_budget.urlopen") as network:
                with self.assertRaises(BudgetExceeded): client.call("A01","task",{},SCHEMAS["A01"])
                network.assert_not_called()
            client.limit=.1
            with patch("app.model_budget.urlopen",side_effect=TimeoutError):
                with self.assertRaises(TimeoutError): client.call("A01","task",{},SCHEMAS["A01"])
            ledger=json.loads(client.ledger.read_text())
            self.assertEqual(ledger["entries"][0]["status"],"RESERVED")
            self.assertGreater(ledger["entries"][0]["charged_upper_cny"],0)


if __name__ == "__main__":
    unittest.main()
