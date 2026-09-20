"""Integration and failure-path tests for the T-005 orchestrator."""

from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import time
import unittest

from app.agents import default_agents
from app.orchestrator import Orchestrator, OrchestratorConfig, OrchestrationError, build_initial_decision
from app.runtime_contract import validate_runtime_document
from app.store import JsonRunStore, StoreError


NOW = datetime(2026, 9, 15, 5, 0, tzinfo=timezone.utc)


def issue_artifact(risk_level="MEDIUM"):
    content = {
        "decision_id": "decision.shared-design-capacity",
        "title": "Shared design capacity",
        "summary": "Orbit and Lantern require overlapping design capacity.",
        "decision_needed": "Choose a feasible allocation while preserving the regulatory deadline.",
        "submitted_at": "2026-09-15T05:00:00Z",
        "desired_by": "2026-09-17T09:00:00Z",
        "submitted_by_role_id": "role.portfolio-director",
        "submitted_by_name": "Portfolio Director",
        "risk_level": risk_level,
        "constraints": ["Do not assume approval from silence."],
    }
    return {
        "artifact_id": "artifact.issue.input",
        "artifact_type": "ISSUE_INPUT",
        "content": content,
        "evidence_refs": [],
    }


def source_artifacts():
    definitions = [
        (
            "src.project-orbit-brief", "role.orbit-lead",
            [
                ("orbit.request", "Project Orbit requests 24 hours of shared design capacity during 21-25 September 2026."),
                ("orbit.priority-wording", "The project sponsor calls this launch P0 because it is customer-visible."),
                ("orbit.flexibility", "Eight of the requested hours can move to 18 September if final assets are approved by 17 September."),
            ],
        ),
        (
            "src.project-lantern-brief", "role.lantern-risk-owner",
            [
                ("lantern.request", "Project Lantern requests 20 hours of the same shared design capacity during 21-25 September 2026."),
                ("lantern.deadline", "The regulatory submission is due on 25 September 2026."),
            ],
        ),
        (
            "src.shared-design-capacity", "role.design-resource-owner",
            [
                ("capacity.window", "The shared design team has 36 allocatable hours during 21-25 September 2026."),
                ("capacity.shortfall", "Orbit and Lantern request 44 hours in that window, exceeding confirmed capacity by eight hours."),
                ("capacity.early-slot", "An additional eight-hour block is available on 18 September."),
            ],
        ),
        (
            "src.portfolio-priority-policy", "role.portfolio-director",
            [
                ("policy.p0-definition", "P0 is reserved for a legal or regulatory deadline or a production outage."),
                ("policy.customer-launch", "A customer-visible campaign is P1 by default; visibility alone does not make it P0."),
                ("policy.decision-authority", "The portfolio director owns the final priority trade-off when demand exceeds capacity."),
            ],
        ),
    ]
    return [
        {
            "artifact_id": f"artifact.source.{source_id[4:]}",
            "artifact_type": "SOURCE_MATERIAL",
            "content": {
                "source_id": source_id,
                "provided_by_role_id": role_id,
                "excerpts": [
                    {"quote_span": span, "text": text} for span, text in excerpts
                ],
            },
            "evidence_refs": [],
        }
        for source_id, role_id, excerpts in definitions
    ]


def human_artifact(identifier, *, answers=None, confirmations=True):
    role_ids = (
        "role.orbit-lead", "role.lantern-risk-owner",
        "role.design-resource-owner", "role.portfolio-director",
    )
    return {
        "artifact_id": f"artifact.human.{identifier}",
        "artifact_type": "HUMAN_INPUT",
        "content": {
            "role_confirmations": {role_id: confirmations for role_id in role_ids},
            "answers": answers or {},
        },
        "evidence_refs": [],
    }


class OrchestratorTests(unittest.TestCase):
    def setUp(self):
        self.temporary = TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.store = JsonRunStore(Path(self.temporary.name))
        self.orchestrator = Orchestrator(
            default_agents(), self.store, now=lambda: NOW
        )

    def start_inputs(self, risk_level="MEDIUM"):
        issue = issue_artifact(risk_level)
        artifacts = [issue, *source_artifacts(), human_artifact("roles")]
        return build_initial_decision(issue["content"]), artifacts

    def test_a01_to_a08_waits_for_explicit_reply(self):
        decision, artifacts = self.start_inputs()
        result = self.orchestrator.start(decision, artifacts, plan=[f"A{i:02d}" for i in range(1, 9)], run_id="run.test.wait")
        self.assertEqual(result["run_record"]["status"], "WAITING_FOR_INPUT")
        request = next(item for item in result["decision"]["requests"] if item["request_id"] == "request.orbit.asset-approval")
        self.assertEqual(request["status"], "OPEN")
        self.assertIn("MISSING_EVIDENCE", result["decision"]["workflow"]["flags"])

    def test_all_twelve_agents_emit_independent_artifacts(self):
        decision, artifacts = self.start_inputs()
        artifacts.append(human_artifact("approved", answers={"request.orbit.asset-approval": {"response": "Approved by 17 September.", "evidence_refs": []}}))
        result = self.orchestrator.start(decision, artifacts, run_id="run.test.all-agents")
        output_types = {
            artifact["artifact_type"]
            for artifact in self.store.load_artifacts(result["run_record"]["run_id"])
        }
        self.assertTrue(
            {
                "CONTEXT_SUMMARY", "EVIDENCE_CANDIDATES", "ISSUE_GRAPH",
                "STAKEHOLDER_MAP", "COGNITIVE_PROFILE", "ROUTING_PLAN",
                "ROLE_PACKET", "CLARIFICATION", "CONFLICT_CANDIDATES",
                "CLASSIFIED_CONFLICTS", "READINESS_ASSESSMENT", "GATE_RECOMMENDATION",
            }.issubset(output_types)
        )
        self.assertEqual(
            {call["agent_id"] for call in result["run_record"]["calls"]},
            set(default_agents()),
        )
        routing = next(
            artifact for artifact in self.store.load_artifacts(result["run_record"]["run_id"])
            if artifact["artifact_type"] == "ROUTING_PLAN"
        )
        self.assertFalse(routing["content"]["broadcast"])
        self.assertTrue(all(len(route["artifact_ids"]) == 1 for route in routing["content"]["routes"]))

    def test_every_agent_returns_structured_missing_input_result(self):
        for agent_id, agent in default_agents().items():
            request = {
                "document_type": "AGENT_REQUEST",
                "protocol_version": "1.0.0",
                "message_id": f"msg.missing.{agent_id.lower()}",
                "run_id": "run.test.missing",
                "call_id": f"call.test.{agent_id.lower()}",
                "decision_ref": {
                    "decision_id": "decision.test.missing",
                    "schema_version": "1.0.0",
                    "snapshot_id": "snapshot.test.missing",
                },
                "agent_id": agent_id,
                "attempt": 1,
                "created_at": "2026-09-15T05:00:00Z",
                "input_artifacts": [
                    {
                        "artifact_id": f"artifact.view.{agent_id.lower()}",
                        "artifact_type": "DECISION_VIEW",
                        "content": {},
                        "evidence_refs": [],
                    }
                ],
            }
            with self.subTest(agent_id=agent_id):
                response = agent(request)
                self.assertIn(response["status"], {"NEEDS_INPUT", "FAILED"})
                self.assertEqual(validate_runtime_document(response), [])

    def test_async_reply_retrieves_again_and_reaches_no_meeting_gate(self):
        decision, artifacts = self.start_inputs()
        first = self.orchestrator.start(decision, artifacts, plan=[f"A{i:02d}" for i in range(1, 9)], run_id="run.test.async")
        answer = human_artifact(
            "asset-approved",
            answers={"request.orbit.asset-approval": {"response": "Final assets were approved by 17 September.", "evidence_refs": []}},
        )
        result = self.orchestrator.resume(
            first["run_record"]["run_id"], [answer],
            plan=["A08", "A02", "A09", "A10", "A11", "A12"],
        )
        self.assertEqual(result["run_record"]["status"], "AWAITING_HUMAN")
        self.assertEqual(result["decision"]["meeting_gate"]["recommendation"], "NO_MEETING")
        self.assertTrue(any(call["agent_id"] == "A02" and call["call_id"].endswith("a02") for call in result["run_record"]["calls"][8:]))
        resource = next(item for item in result["decision"]["conflicts"] if item["type"] == "RESOURCE")
        self.assertEqual(resource["status"], "RESOLVED")

    def test_unresolved_resource_conflict_triggers_second_clarification_loop(self):
        decision, artifacts = self.start_inputs()
        first = self.orchestrator.start(decision, artifacts, plan=[f"A{i:02d}" for i in range(1, 9)], run_id="run.test.conflict")
        not_approved = human_artifact(
            "asset-not-approved",
            answers={"request.orbit.asset-approval": {"response": "Final assets were not approved by 17 September.", "evidence_refs": []}},
        )
        second = self.orchestrator.resume(first["run_record"]["run_id"], [not_approved], plan=["A08", "A02", "A09", "A10", "A08"])
        self.assertEqual(second["run_record"]["status"], "WAITING_FOR_INPUT")
        self.assertTrue(any(item["request_id"] == "request.conflict.allocation" and item["status"] == "OPEN" for item in second["decision"]["requests"]))
        allocation = human_artifact(
            "allocation",
            answers={
                "request.conflict.allocation": {
                    "response": "Move eight Orbit hours to the confirmed 28 September capacity.",
                    "response_data": {
                        "kind": "ALLOCATION",
                        "status": "CONFIRMED",
                        "action": "MOVE",
                        "project_id": "ORBIT",
                        "hours": 8,
                        "source_window": {"start": "2026-09-21", "end": "2026-09-25"},
                        "target_window": {"start": "2026-09-28", "end": "2026-09-28"},
                        "target_capacity_hours": 8,
                    },
                    "evidence_refs": [],
                }
            },
        )
        final = self.orchestrator.resume(second["run_record"]["run_id"], [allocation], plan=["A08", "A09", "A10", "A11", "A12"])
        self.assertEqual(final["decision"]["meeting_gate"]["recommendation"], "NO_MEETING")
        self.assertTrue(all("response_data" not in item for item in final["decision"]["requests"]))

    def test_unproven_allocation_does_not_resolve_resource_conflict(self):
        decision, artifacts = self.start_inputs()
        first = self.orchestrator.start(decision, artifacts, plan=[f"A{i:02d}" for i in range(1, 9)], run_id="run.test.unproven-allocation")
        not_approved = human_artifact(
            "asset-not-approved",
            answers={"request.orbit.asset-approval": {"response": "Not approved.", "evidence_refs": []}},
        )
        second = self.orchestrator.resume(first["run_record"]["run_id"], [not_approved], plan=["A08", "A02", "A09", "A10", "A08"])
        unproven = human_artifact(
            "unproven-allocation",
            answers={"request.conflict.allocation": {"response": "We have not approved an allocation yet.", "evidence_refs": []}},
        )
        final = self.orchestrator.resume(second["run_record"]["run_id"], [unproven], plan=["A08", "A09", "A10", "A11", "A12"])
        resource = next(item for item in final["decision"]["conflicts"] if item["type"] == "RESOURCE")
        self.assertEqual(resource["status"], "OPEN")
        self.assertNotEqual(final["decision"]["meeting_gate"]["recommendation"], "NO_MEETING")

    def test_unapproved_or_late_assets_keep_resource_conflict_blocking(self):
        for identifier, response in (
            ("not-approved", "Not yet approved."),
            ("late-approved", "Approved on 20 September, after the deadline."),
        ):
            with self.subTest(response=response):
                decision, artifacts = self.start_inputs()
                artifacts.append(human_artifact(
                    identifier,
                    answers={"request.orbit.asset-approval": {"response": response, "evidence_refs": []}},
                ))
                result = self.orchestrator.start(decision, artifacts, run_id=f"run.test.{identifier}")
                resource = next(item for item in result["decision"]["conflicts"] if item["type"] == "RESOURCE")
                self.assertNotEqual(resource["status"], "RESOLVED")
                self.assertNotEqual(result["decision"]["meeting_gate"]["recommendation"], "NO_MEETING")

    def test_resource_conflict_uses_changed_source_numbers(self):
        decision, artifacts = self.start_inputs()
        changed = next(
            artifact for artifact in artifacts
            if artifact.get("content", {}).get("source_id") == "src.shared-design-capacity"
        )
        for excerpt in changed["content"]["excerpts"]:
            excerpt["text"] = excerpt["text"].replace("36 allocatable hours", "30 allocatable hours")
            excerpt["text"] = excerpt["text"].replace("eight hours", "fourteen hours")
        artifacts.append(human_artifact(
            "not-approved",
            answers={"request.orbit.asset-approval": {"response": "Not approved.", "evidence_refs": []}},
        ))
        result = self.orchestrator.start(decision, artifacts, run_id="run.test.changed-capacity")
        resource = next(item for item in result["decision"]["conflicts"] if item["type"] == "RESOURCE")
        self.assertEqual(resource["status"], "OPEN")
        self.assertIn("44 hours", resource["summary"])
        self.assertIn("30 hours", resource["summary"])
        self.assertIn("14 hours", resource["summary"])
        self.assertNotEqual(result["decision"]["meeting_gate"]["recommendation"], "NO_MEETING")

    def test_timely_approval_cannot_overfill_early_slot(self):
        decision, artifacts = self.start_inputs()
        changed = next(
            artifact for artifact in artifacts
            if artifact.get("content", {}).get("source_id") == "src.shared-design-capacity"
        )
        for excerpt in changed["content"]["excerpts"]:
            excerpt["text"] = excerpt["text"].replace("36 allocatable hours", "30 allocatable hours")
            excerpt["text"] = excerpt["text"].replace("eight hours", "fourteen hours")
        artifacts.append(human_artifact(
            "approved",
            answers={
                "request.orbit.asset-approval": {
                    "response": "Final assets were approved by 17 September.",
                    "evidence_refs": [],
                }
            },
        ))
        result = self.orchestrator.start(decision, artifacts, run_id="run.test.overfilled-early-slot")
        resource = next(item for item in result["decision"]["conflicts"] if item["type"] == "RESOURCE")
        self.assertEqual(resource["status"], "OPEN")
        self.assertIn("14 hours", resource["summary"])
        self.assertNotEqual(result["decision"]["meeting_gate"]["recommendation"], "NO_MEETING")

    def test_worded_capacity_does_not_drop_resource_conflict(self):
        decision, artifacts = self.start_inputs()
        changed = next(
            artifact for artifact in artifacts
            if artifact.get("content", {}).get("source_id") == "src.shared-design-capacity"
        )
        for excerpt in changed["content"]["excerpts"]:
            excerpt["text"] = excerpt["text"].replace("36 allocatable hours", "thirty-six allocatable hours")
        artifacts.append(human_artifact(
            "not-approved",
            answers={"request.orbit.asset-approval": {"response": "Not approved.", "evidence_refs": []}},
        ))
        result = self.orchestrator.start(decision, artifacts, run_id="run.test.worded-capacity")
        resource = next(item for item in result["decision"]["conflicts"] if item["type"] == "RESOURCE")
        self.assertEqual(resource["status"], "OPEN")
        self.assertIn("36 hours", resource["summary"])
        self.assertNotEqual(result["decision"]["meeting_gate"]["recommendation"], "NO_MEETING")

    def test_unparsed_capacity_stays_blocking(self):
        decision, artifacts = self.start_inputs()
        changed = next(
            artifact for artifact in artifacts
            if artifact.get("content", {}).get("source_id") == "src.shared-design-capacity"
        )
        for excerpt in changed["content"]["excerpts"]:
            excerpt["text"] = excerpt["text"].replace(
                "36 allocatable hours",
                "a confirmed but unreadable allocatable capacity",
            )
        artifacts.append(human_artifact(
            "approved",
            answers={
                "request.orbit.asset-approval": {
                    "response": "Final assets were approved by 17 September.",
                    "evidence_refs": [],
                }
            },
        ))
        result = self.orchestrator.start(decision, artifacts, run_id="run.test.unparsed-capacity")
        resource = next(item for item in result["decision"]["conflicts"] if item["type"] == "RESOURCE")
        self.assertEqual(resource["status"], "OPEN")
        self.assertIn("cannot be proven", resource["summary"])
        self.assertNotEqual(result["decision"]["meeting_gate"]["recommendation"], "NO_MEETING")

    def test_unparsed_demand_stays_blocking(self):
        decision, artifacts = self.start_inputs()
        for artifact in artifacts:
            for excerpt in artifact.get("content", {}).get("excerpts", []):
                excerpt["text"] = excerpt["text"].replace("requests 24 hours", "needs 24 hours")
                excerpt["text"] = excerpt["text"].replace("requests 20 hours", "needs 20 hours")
                excerpt["text"] = excerpt["text"].replace("request 44 hours", "need 44 hours")
        artifacts.append(human_artifact(
            "not-approved-unparsed-demand",
            answers={
                "request.orbit.asset-approval": {
                    "response": "Not approved.",
                    "evidence_refs": [],
                }
            },
        ))
        result = self.orchestrator.start(decision, artifacts, run_id="run.test.unparsed-demand")
        resource = next(item for item in result["decision"]["conflicts"] if item["type"] == "RESOURCE")
        self.assertEqual(resource["status"], "OPEN")
        self.assertIn("demand cannot be proven", resource["summary"])
        self.assertNotEqual(result["decision"]["meeting_gate"]["recommendation"], "NO_MEETING")

    def test_unparsed_demand_and_capacity_stay_blocking(self):
        decision, artifacts = self.start_inputs()
        for artifact in artifacts:
            for excerpt in artifact.get("content", {}).get("excerpts", []):
                excerpt["text"] = excerpt["text"].replace("requests 24 hours", "needs 24 hours")
                excerpt["text"] = excerpt["text"].replace("requests 20 hours", "needs 20 hours")
                excerpt["text"] = excerpt["text"].replace("request 44 hours", "need 44 hours")
                excerpt["text"] = excerpt["text"].replace("36 allocatable hours", "36 hours available")
        artifacts.append(human_artifact(
            "not-approved-unknown-resource-numbers",
            answers={
                "request.orbit.asset-approval": {
                    "response": "Not approved.",
                    "evidence_refs": [],
                }
            },
        ))
        result = self.orchestrator.start(
            decision,
            artifacts,
            run_id="run.test.unknown-resource-numbers",
        )
        resource = next(item for item in result["decision"]["conflicts"] if item["type"] == "RESOURCE")
        self.assertEqual(resource["status"], "OPEN")
        self.assertIn("cannot be proven", resource["summary"])
        self.assertNotEqual(result["decision"]["meeting_gate"]["recommendation"], "NO_MEETING")

    def test_early_slot_date_must_match_and_precede_delivery_window(self):
        for identifier, replacement in (("mismatch", "19 September"), ("late", "28 September")):
            with self.subTest(slot_date=replacement):
                decision, artifacts = self.start_inputs()
                capacity = next(
                    artifact for artifact in artifacts
                    if artifact.get("content", {}).get("source_id") == "src.shared-design-capacity"
                )
                for excerpt in capacity["content"]["excerpts"]:
                    if excerpt["quote_span"] == "capacity.early-slot":
                        excerpt["text"] = excerpt["text"].replace("18 September", replacement)
                artifacts.append(human_artifact(
                    f"approved-{identifier}",
                    answers={
                        "request.orbit.asset-approval": {
                            "response": "Final assets were approved by 17 September.",
                            "evidence_refs": [],
                        }
                    },
                ))
                result = self.orchestrator.start(
                    decision,
                    artifacts,
                    run_id=f"run.test.early-slot-{identifier}",
                )
                resource = next(
                    item for item in result["decision"]["conflicts"]
                    if item["type"] == "RESOURCE"
                )
                self.assertEqual(resource["status"], "OPEN")
                self.assertNotEqual(
                    result["decision"]["meeting_gate"]["recommendation"],
                    "NO_MEETING",
                )

    def test_early_slot_year_must_match_delivery_context(self):
        decision, artifacts = self.start_inputs()
        for artifact in artifacts:
            for excerpt in artifact.get("content", {}).get("excerpts", []):
                if excerpt["quote_span"] == "orbit.flexibility":
                    excerpt["text"] = excerpt["text"].replace("18 September", "18 September 2026")
                elif excerpt["quote_span"] == "capacity.early-slot":
                    excerpt["text"] = excerpt["text"].replace("18 September", "18 September 2027")
        artifacts.append(human_artifact(
            "approved-cross-year",
            answers={
                "request.orbit.asset-approval": {
                    "response": "Approved on 16 September.",
                    "evidence_refs": [],
                }
            },
        ))
        result = self.orchestrator.start(decision, artifacts, run_id="run.test.cross-year-slot")
        resource = next(item for item in result["decision"]["conflicts"] if item["type"] == "RESOURCE")
        self.assertEqual(resource["status"], "OPEN")
        self.assertNotEqual(result["decision"]["meeting_gate"]["recommendation"], "NO_MEETING")

    def test_next_year_approval_cannot_satisfy_current_year_deadline(self):
        decision, artifacts = self.start_inputs()
        artifacts.append(human_artifact(
            "approved-next-year",
            answers={
                "request.orbit.asset-approval": {
                    "response": "Approved on 16 September 2027.",
                    "evidence_refs": [],
                }
            },
        ))
        result = self.orchestrator.start(decision, artifacts, run_id="run.test.next-year-approval")
        resource = next(item for item in result["decision"]["conflicts"] if item["type"] == "RESOURCE")
        self.assertEqual(resource["status"], "OPEN")
        self.assertNotEqual(result["decision"]["meeting_gate"]["recommendation"], "NO_MEETING")

    def test_approval_question_stays_unknown(self):
        decision, artifacts = self.start_inputs()
        artifacts.append(human_artifact(
            "approval-question",
            answers={
                "request.orbit.asset-approval": {
                    "response": "Will the assets be approved by 17 September?",
                    "evidence_refs": [],
                }
            },
        ))
        result = self.orchestrator.start(decision, artifacts, run_id="run.test.approval-question")
        resource = next(item for item in result["decision"]["conflicts"] if item["type"] == "RESOURCE")
        self.assertEqual(resource["status"], "OPEN")
        self.assertNotEqual(result["decision"]["meeting_gate"]["recommendation"], "NO_MEETING")

    def test_structured_early_allocation_requires_asset_approval(self):
        decision, artifacts = self.start_inputs()
        artifacts.append(human_artifact(
            "not-approved-before-early-allocation",
            answers={
                "request.orbit.asset-approval": {
                    "response": "Not approved.",
                    "evidence_refs": [],
                }
            },
        ))
        first = self.orchestrator.start(
            decision,
            artifacts,
            plan=[f"A{i:02d}" for i in range(1, 11)] + ["A08"],
            run_id="run.test.early-allocation-without-approval",
        )
        allocation = human_artifact(
            "early-allocation-without-approval",
            answers={
                "request.conflict.allocation": {
                    "response": "Move eight hours to 2026-09-18.",
                    "response_data": {
                        "kind": "ALLOCATION",
                        "status": "CONFIRMED",
                        "action": "MOVE",
                        "project_id": "ORBIT",
                        "hours": 8,
                        "source_window": {"start": "2026-09-21", "end": "2026-09-25"},
                        "target_window": {"start": "2026-09-18", "end": "2026-09-18"},
                        "target_capacity_hours": 8,
                    },
                    "evidence_refs": [],
                }
            },
        )
        result = self.orchestrator.resume(
            first["run_record"]["run_id"],
            [allocation],
            plan=["A08", "A09", "A10", "A11", "A12"],
        )
        resource = next(item for item in result["decision"]["conflicts"] if item["type"] == "RESOURCE")
        self.assertEqual(resource["status"], "OPEN")
        self.assertNotEqual(result["decision"]["meeting_gate"]["recommendation"], "NO_MEETING")

    def test_structured_allocation_requires_canonical_project_id(self):
        base_response_data = {
            "kind": "ALLOCATION",
            "status": "CONFIRMED",
            "action": "MOVE",
            "project_id": "ORBIT",
            "hours": 8,
            "source_window": {"start": "2026-09-21", "end": "2026-09-25"},
            "target_window": {"start": "2026-09-28", "end": "2026-09-28"},
            "target_capacity_hours": 8,
        }
        cases = (("missing", None), ("lowercase", "orbit"))
        for identifier, project_id in cases:
            with self.subTest(case=identifier):
                decision, artifacts = self.start_inputs()
                artifacts.append(human_artifact(
                    f"not-approved-{identifier}-project-id",
                    answers={
                        "request.orbit.asset-approval": {
                            "response": "Not approved.",
                            "evidence_refs": [],
                        }
                    },
                ))
                first = self.orchestrator.start(
                    decision,
                    artifacts,
                    plan=[f"A{i:02d}" for i in range(1, 11)] + ["A08"],
                    run_id=f"run.test.allocation-project-id-{identifier}",
                )
                response_data = deepcopy(base_response_data)
                if project_id is None:
                    response_data.pop("project_id")
                else:
                    response_data["project_id"] = project_id
                allocation = human_artifact(
                    f"allocation-project-id-{identifier}",
                    answers={
                        "request.conflict.allocation": {
                            "response": "Move eight hours to 28 September.",
                            "response_data": response_data,
                            "evidence_refs": [],
                        }
                    },
                )
                result = self.orchestrator.resume(
                    first["run_record"]["run_id"],
                    [allocation],
                    plan=["A08", "A09", "A10", "A11", "A12"],
                )
                resource = next(
                    item for item in result["decision"]["conflicts"]
                    if item["type"] == "RESOURCE"
                )
                self.assertEqual(resource["status"], "OPEN")
                self.assertNotEqual(
                    result["decision"]["meeting_gate"]["recommendation"],
                    "NO_MEETING",
                )

    def test_early_allocation_cannot_exceed_source_limits(self):
        decision, artifacts = self.start_inputs()
        for artifact in artifacts:
            if artifact["artifact_type"] != "SOURCE_MATERIAL":
                continue
            for excerpt in artifact["content"]["excerpts"]:
                if excerpt["quote_span"] == "capacity.window":
                    excerpt["text"] = (
                        "The shared design team has 30 allocatable hours during "
                        "21-25 September 2026."
                    )
                elif excerpt["quote_span"] == "capacity.shortfall":
                    excerpt["text"] = (
                        "Orbit and Lantern request 44 hours in that window, "
                        "exceeding confirmed capacity by fourteen hours."
                    )
        artifacts.append(human_artifact(
            "approved-before-oversized-early-allocation",
            answers={
                "request.orbit.asset-approval": {
                    "response": "Approved on 16 September.",
                    "evidence_refs": [],
                }
            },
        ))
        first = self.orchestrator.start(
            decision,
            artifacts,
            plan=[f"A{i:02d}" for i in range(1, 11)] + ["A08"],
            run_id="run.test.oversized-early-allocation",
        )
        allocation = human_artifact(
            "oversized-early-allocation",
            answers={
                "request.conflict.allocation": {
                    "response": "Move fourteen Orbit hours to 18 September.",
                    "response_data": {
                        "kind": "ALLOCATION",
                        "status": "CONFIRMED",
                        "action": "MOVE",
                        "project_id": "ORBIT",
                        "hours": 14,
                        "source_window": {"start": "2026-09-21", "end": "2026-09-25"},
                        "target_window": {"start": "2026-09-18", "end": "2026-09-18"},
                        "target_capacity_hours": 14,
                    },
                    "evidence_refs": [],
                }
            },
        )
        result = self.orchestrator.resume(
            first["run_record"]["run_id"],
            [allocation],
            plan=["A08", "A09", "A10", "A11", "A12"],
        )
        resource = next(
            item for item in result["decision"]["conflicts"]
            if item["type"] == "RESOURCE"
        )
        self.assertEqual(resource["status"], "OPEN")
        self.assertNotEqual(
            result["decision"]["meeting_gate"]["recommendation"],
            "NO_MEETING",
        )

    def test_allocation_cannot_exceed_project_demand(self):
        decision, artifacts = self.start_inputs()
        for artifact in artifacts:
            if artifact["artifact_type"] != "SOURCE_MATERIAL":
                continue
            for excerpt in artifact["content"]["excerpts"]:
                if excerpt["quote_span"] == "capacity.window":
                    excerpt["text"] = (
                        "The shared design team has 10 allocatable hours during "
                        "21-25 September 2026."
                    )
                elif excerpt["quote_span"] == "capacity.shortfall":
                    excerpt["text"] = (
                        "Orbit and Lantern request 44 hours in that window, "
                        "exceeding confirmed capacity by 34 hours."
                    )
        artifacts.append(human_artifact(
            "not-approved-before-excessive-project-allocation",
            answers={
                "request.orbit.asset-approval": {
                    "response": "Not approved.",
                    "evidence_refs": [],
                }
            },
        ))
        first = self.orchestrator.start(
            decision,
            artifacts,
            plan=[f"A{i:02d}" for i in range(1, 11)] + ["A08"],
            run_id="run.test.excessive-project-allocation",
        )
        allocation = human_artifact(
            "excessive-project-allocation",
            answers={
                "request.conflict.allocation": {
                    "response": "Move 34 Orbit hours to 2026-09-28.",
                    "response_data": {
                        "kind": "ALLOCATION",
                        "status": "CONFIRMED",
                        "action": "MOVE",
                        "project_id": "ORBIT",
                        "hours": 34,
                        "source_window": {"start": "2026-09-21", "end": "2026-09-25"},
                        "target_window": {"start": "2026-09-28", "end": "2026-09-28"},
                        "target_capacity_hours": 34,
                    },
                    "evidence_refs": [],
                }
            },
        )
        result = self.orchestrator.resume(
            first["run_record"]["run_id"],
            [allocation],
            plan=["A08", "A09", "A10", "A11", "A12"],
        )
        resource = next(
            item for item in result["decision"]["conflicts"]
            if item["type"] == "RESOURCE"
        )
        self.assertEqual(resource["status"], "OPEN")
        self.assertNotEqual(
            result["decision"]["meeting_gate"]["recommendation"],
            "NO_MEETING",
        )

    def test_allocation_must_remove_demand_without_breaking_deadline(self):
        cases = (
            (
                "same-window",
                "Move eight Orbit hours from 21 September to 22 September within the same delivery window.",
                {
                    "kind": "ALLOCATION", "status": "CONFIRMED", "action": "MOVE",
                    "project_id": "ORBIT", "hours": 8,
                    "source_window": {"start": "2026-09-21", "end": "2026-09-25"},
                    "target_window": {"start": "2026-09-22", "end": "2026-09-22"},
                    "target_capacity_hours": 8,
                },
            ),
            (
                "late-lantern",
                "Defer eight Lantern hours to 28 September 2026.",
                {
                    "kind": "ALLOCATION", "status": "CONFIRMED", "action": "DEFER",
                    "project_id": "LANTERN", "hours": 8,
                    "source_window": {"start": "2026-09-21", "end": "2026-09-25"},
                    "target_window": {"start": "2026-09-28", "end": "2026-09-28"},
                    "target_capacity_hours": 8,
                },
            ),
        )
        for identifier, response, response_data in cases:
            with self.subTest(case=identifier):
                decision, artifacts = self.start_inputs()
                artifacts.append(human_artifact(
                    f"not-approved-{identifier}",
                    answers={
                        "request.orbit.asset-approval": {
                            "response": "Not approved.",
                            "evidence_refs": [],
                        }
                    },
                ))
                first = self.orchestrator.start(
                    decision,
                    artifacts,
                    plan=[f"A{i:02d}" for i in range(1, 11)] + ["A08"],
                    run_id=f"run.test.allocation-{identifier}",
                )
                answer = human_artifact(
                    f"allocation-{identifier}",
                    answers={
                        "request.conflict.allocation": {
                            "response": response,
                            "response_data": response_data,
                            "evidence_refs": [],
                        }
                    },
                )
                result = self.orchestrator.resume(
                    first["run_record"]["run_id"],
                    [answer],
                    plan=["A08", "A09", "A10", "A11", "A12"],
                )
                resource = next(
                    item for item in result["decision"]["conflicts"]
                    if item["type"] == "RESOURCE"
                )
                self.assertEqual(resource["status"], "OPEN")
                self.assertNotEqual(
                    result["decision"]["meeting_gate"]["recommendation"],
                    "NO_MEETING",
                )

    def test_tentative_allocation_question_stays_blocking(self):
        decision, artifacts = self.start_inputs()
        artifacts.append(human_artifact(
            "not-approved-before-tentative-allocation",
            answers={
                "request.orbit.asset-approval": {
                    "response": "Not approved.",
                    "evidence_refs": [],
                }
            },
        ))
        first = self.orchestrator.start(
            decision,
            artifacts,
            plan=[f"A{i:02d}" for i in range(1, 11)] + ["A08"],
            run_id="run.test.tentative-allocation",
        )
        tentative = human_artifact(
            "tentative-allocation",
            answers={
                "request.conflict.allocation": {
                    "response": "Could we move eight hours? Please confirm feasibility before deciding.",
                    "evidence_refs": [],
                }
            },
        )
        result = self.orchestrator.resume(
            first["run_record"]["run_id"],
            [tentative],
            plan=["A08", "A09", "A10", "A11", "A12"],
        )
        resource = next(item for item in result["decision"]["conflicts"] if item["type"] == "RESOURCE")
        self.assertEqual(resource["status"], "OPEN")
        self.assertNotEqual(result["decision"]["meeting_gate"]["recommendation"], "NO_MEETING")

    def test_high_risk_never_reaches_automatic_no_meeting(self):
        decision, artifacts = self.start_inputs("HIGH")
        artifacts.append(human_artifact("approved", answers={"request.orbit.asset-approval": {"response": "Approved by 17 September.", "evidence_refs": []}}))
        result = self.orchestrator.start(decision, artifacts, run_id="run.test.high-risk")
        self.assertEqual(result["decision"]["meeting_gate"]["recommendation"], "HUMAN_REVIEW")
        self.assertIn("HIGH_RISK", result["decision"]["workflow"]["flags"])

    def test_human_confirmation_is_required_for_completion(self):
        decision, artifacts = self.start_inputs()
        artifacts.append(human_artifact("approved", answers={"request.orbit.asset-approval": {"response": "Approved by 17 September.", "evidence_refs": []}}))
        awaiting = self.orchestrator.start(decision, artifacts, run_id="run.test.human")
        with self.assertRaisesRegex(OrchestrationError, "confirmed decision authority"):
            self.orchestrator.human_action(
                awaiting["run_record"]["run_id"], "role.lantern-risk-owner", "CONFIRM", "no meeting"
            )
        self.assertEqual(self.store.load_run(awaiting["run_record"]["run_id"])["status"], "AWAITING_HUMAN")
        completed = self.orchestrator.human_action(
            awaiting["run_record"]["run_id"], "role.portfolio-director", "CONFIRM", "I confirm the recommendation."
        )
        self.assertEqual(completed["decision"]["workflow"]["status"], "CONFIRMED")
        self.assertEqual(completed["run_record"]["status"], "COMPLETED")

    def test_human_correction_starts_clean_successor_run(self):
        decision, artifacts = self.start_inputs()
        first = self.orchestrator.start(decision, artifacts, plan=["A01"], run_id="run.test.original")
        correction = human_artifact("correction", confirmations=False)
        successor = self.orchestrator.recompute(first["run_record"]["run_id"], [correction], plan=["A01", "A02", "A03", "A04"])
        self.assertEqual(successor["run_record"]["supersedes_run_id"], "run.test.original")
        self.assertNotEqual(successor["run_record"]["run_id"], "run.test.original")
        self.assertIn("REQUIRED_ROLE_UNCERTAIN", successor["decision"]["workflow"]["flags"])

    def test_timeout_retries_then_fails_closed(self):
        class SlowAgent:
            mode = "DETERMINISTIC"
            input_types = ()
            decision_sections = ()

            def __call__(self, request):
                time.sleep(0.03)
                return {}

        decision, artifacts = self.start_inputs()
        orchestrator = Orchestrator(
            {"A01": SlowAgent()}, self.store,
            config=OrchestratorConfig(max_attempts=2, timeout_seconds=0.001),
            now=lambda: NOW,
        )
        result = orchestrator.start(decision, artifacts, plan=["A01"], run_id="run.test.timeout")
        self.assertEqual(result["run_record"]["status"], "FAILED")
        self.assertEqual(result["decision"]["errors"][0]["code"], "agent.retry-exhausted")
        self.assertEqual(len(result["run_record"]["calls"]), 2)

    def test_invalid_agent_output_retries_then_fails_closed(self):
        class InvalidAgent:
            mode = "DETERMINISTIC"
            input_types = ()
            decision_sections = ()

            def __call__(self, request):
                return {"unexpected": True}

        decision, artifacts = self.start_inputs()
        orchestrator = Orchestrator(
            {"A01": InvalidAgent()}, self.store,
            config=OrchestratorConfig(max_attempts=2), now=lambda: NOW,
        )
        result = orchestrator.start(decision, artifacts, plan=["A01"], run_id="run.test.invalid")
        self.assertEqual(result["run_record"]["status"], "FAILED")
        self.assertEqual(result["decision"]["meeting_gate"]["recommendation"], "HUMAN_REVIEW")

    def test_invalid_candidate_update_fails_closed_and_preserves_snapshot(self):
        class InvalidCandidateAgent:
            mode = "DETERMINISTIC"
            input_types = ()
            decision_sections = ()

            def __call__(self, request):
                return {
                    "document_type": "AGENT_RESPONSE",
                    "protocol_version": "1.0.0",
                    "message_id": f"msg.{request['call_id']}.response",
                    "parent_message_id": request["message_id"],
                    "run_id": request["run_id"],
                    "call_id": request["call_id"],
                    "decision_ref": deepcopy(request["decision_ref"]),
                    "agent_id": "A01",
                    "attempt": request["attempt"],
                    "created_at": request["created_at"],
                    "status": "SUCCEEDED",
                    "candidate_updates": [{
                        "section": "issue", "operation": "REPLACE", "value": {},
                        "reason": "Invalid but protocol-shaped update.", "evidence_refs": [],
                    }],
                    "output_artifacts": [],
                    "evidence_refs": [],
                    "error": None,
                }

        decision, artifacts = self.start_inputs()
        orchestrator = Orchestrator({"A01": InvalidCandidateAgent()}, self.store, now=lambda: NOW)
        result = orchestrator.start(decision, artifacts, plan=["A01"], run_id="run.test.invalid-candidate")
        self.assertEqual(result["run_record"]["status"], "FAILED")
        self.assertEqual(result["decision"]["errors"][0]["code"], "agent.invalid-decision-update")
        self.assertEqual(result["decision"]["meeting_gate"]["recommendation"], "HUMAN_REVIEW")
        self.assertEqual(len(result["run_record"]["decision_snapshot_ids"]), 2)

    def test_late_stage_invalid_candidate_updates_fail_closed(self):
        class InvalidLateStageAgent:
            mode = "DETERMINISTIC"
            input_types = ()
            decision_sections = ()

            def __init__(self, agent_id, section, value):
                self.agent_id = agent_id
                self.section = section
                self.value = value

            def __call__(self, request):
                return {
                    "document_type": "AGENT_RESPONSE",
                    "protocol_version": "1.0.0",
                    "message_id": f"msg.{request['call_id']}.response",
                    "parent_message_id": request["message_id"],
                    "run_id": request["run_id"],
                    "call_id": request["call_id"],
                    "decision_ref": deepcopy(request["decision_ref"]),
                    "agent_id": request["agent_id"],
                    "attempt": request["attempt"],
                    "created_at": request["created_at"],
                    "status": "SUCCEEDED",
                    "candidate_updates": [{
                        "section": self.section,
                        "operation": "REPLACE",
                        "value": self.value,
                        "reason": "Invalid but protocol-shaped update.",
                        "evidence_refs": [],
                    }],
                    "output_artifacts": [],
                    "evidence_refs": [],
                    "error": None,
                }

        cases = (
            (
                "A11",
                "readiness",
                {
                    "status": "READY",
                    "score": 1.2,
                    "reasons": ["Score is outside the Decision Object contract."],
                    "blocker_refs": [],
                },
            ),
            (
                "A12",
                "meeting_gate",
                {
                    "recommendation": "NO_MEETING",
                    "reason": "Invalid nonzero timebox for no meeting.",
                    "attendee_role_ids": [],
                    "agenda": [],
                    "timebox_minutes": 5,
                    "is_final_decision": False,
                },
            ),
        )
        for agent_id, section, value in cases:
            with self.subTest(agent_id=agent_id):
                decision, artifacts = self.start_inputs()
                orchestrator = Orchestrator(
                    {agent_id: InvalidLateStageAgent(agent_id, section, value)},
                    self.store,
                    now=lambda: NOW,
                )
                result = orchestrator.start(
                    decision,
                    artifacts,
                    plan=[agent_id],
                    run_id=f"run.test.invalid-{agent_id.lower()}",
                )
                self.assertEqual(result["run_record"]["status"], "FAILED")
                self.assertEqual(result["decision"]["errors"][0]["code"], "agent.invalid-decision-update")
                self.assertEqual(result["decision"]["meeting_gate"]["recommendation"], "HUMAN_REVIEW")

    def test_clarification_round_limit_fails_closed(self):
        decision, artifacts = self.start_inputs()
        orchestrator = Orchestrator(
            default_agents(), self.store,
            config=OrchestratorConfig(max_clarification_rounds=1), now=lambda: NOW,
        )
        waiting = orchestrator.start(
            decision, artifacts, plan=[f"A{i:02d}" for i in range(1, 9)],
            run_id="run.test.clarification-limit",
        )
        answer = human_artifact(
            "late-answer",
            answers={"request.orbit.asset-approval": {"response": "Approved by 17 September.", "evidence_refs": []}},
        )
        failed = orchestrator.resume(waiting["run_record"]["run_id"], [answer], plan=["A08"])
        self.assertEqual(failed["run_record"]["status"], "FAILED")
        self.assertEqual(failed["decision"]["errors"][0]["code"], "clarification.retry-exhausted")

    def test_uncertain_required_roles_force_human_review(self):
        issue = issue_artifact()
        artifacts = [issue, *source_artifacts(), human_artifact("uncertain", confirmations=False)]
        artifacts.append(human_artifact("approved", answers={"request.orbit.asset-approval": {"response": "Approved by 17 September.", "evidence_refs": []}}, confirmations=False))
        result = self.orchestrator.start(
            build_initial_decision(issue["content"]), artifacts,
            run_id="run.test.uncertain",
        )
        self.assertEqual(result["decision"]["meeting_gate"]["recommendation"], "HUMAN_REVIEW")
        self.assertIn("REQUIRED_ROLE_UNCERTAIN", result["decision"]["workflow"]["flags"])

    def test_human_override_is_recorded(self):
        decision, artifacts = self.start_inputs()
        artifacts.append(human_artifact("approved", answers={"request.orbit.asset-approval": {"response": "Approved by 17 September.", "evidence_refs": []}}))
        awaiting = self.orchestrator.start(decision, artifacts, run_id="run.test.override")
        completed = self.orchestrator.human_action(
            awaiting["run_record"]["run_id"], "role.portfolio-director",
            "OVERRIDE", "Use a short decision meeting instead.", "MEETING",
        )
        self.assertEqual(completed["decision"]["workflow"]["status"], "OVERRIDDEN")
        self.assertIn("HUMAN_OVERRIDE", completed["decision"]["workflow"]["flags"])

    def test_store_rejects_path_traversal(self):
        with self.assertRaises(StoreError):
            self.store.load_run("../secrets")


if __name__ == "__main__":
    unittest.main()
