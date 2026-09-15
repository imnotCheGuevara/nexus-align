"""Regression tests for the minimal Decision Object v1 contract."""

from __future__ import annotations

from copy import deepcopy
from pathlib import Path
import sys
import unittest


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from validate_decision_objects import load_json, validate_instance  # noqa: E402


SCHEMA_PATH = ROOT / "schemas/decision-object.v1.schema.json"
EXAMPLE_DIR = ROOT / "examples/decision-objects"


class DecisionObjectSchemaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.schema = load_json(SCHEMA_PATH)
        cls.normal = load_json(EXAMPLE_DIR / "normal-no-meeting.json")
        cls.escalation = load_json(EXAMPLE_DIR / "human-escalation.json")

    def assert_rejected(self, instance: dict, fragment: str | None = None) -> None:
        errors = validate_instance(instance, self.schema)
        self.assertTrue(errors, "expected the Decision Object to be rejected")
        if fragment:
            self.assertTrue(
                any(fragment in error for error in errors),
                f"expected {fragment!r} in errors:\n" + "\n".join(errors),
            )

    def test_normal_example_is_valid(self) -> None:
        self.assertEqual(validate_instance(self.normal, self.schema), [])

    def test_human_escalation_example_is_valid(self) -> None:
        self.assertEqual(validate_instance(self.escalation, self.schema), [])

    def test_low_confidence_below_point_seven_enters_human_review(self) -> None:
        instance = deepcopy(self.normal)
        instance["readiness"]["score"] = 0.69
        self.assert_rejected(instance, "0.70")

    def test_point_seven_is_not_low_confidence(self) -> None:
        instance = deepcopy(self.normal)
        instance["readiness"]["score"] = 0.7
        self.assertEqual(validate_instance(instance, self.schema), [])

    def test_high_risk_cannot_bypass_human_review(self) -> None:
        instance = deepcopy(self.normal)
        instance["issue"]["risk_level"] = "HIGH"
        self.assert_rejected(instance, "HIGH_RISK")

    def test_no_response_cannot_be_treated_as_consent(self) -> None:
        instance = deepcopy(self.normal)
        request = instance["requests"][1]
        request["status"] = "NO_RESPONSE"
        del request["response"]
        self.assert_rejected(instance, "MISSING_EVIDENCE")

    def test_no_response_cannot_include_a_response(self) -> None:
        instance = deepcopy(self.normal)
        instance["requests"][1]["status"] = "NO_RESPONSE"
        self.assert_rejected(instance, "response")

    def test_confirmed_allocation_requires_machine_checkable_facts(self) -> None:
        instance = deepcopy(self.normal)
        instance["requests"][0]["response_data"] = {
            "kind": "ALLOCATION",
            "status": "CONFIRMED",
            "action": "MOVE",
            "project_id": "ORBIT",
            "hours": 8,
        }
        self.assert_rejected(instance, "not valid under any")

    def test_structured_approval_rejects_invalid_calendar_date(self) -> None:
        instance = deepcopy(self.normal)
        instance["requests"][0]["response_data"] = {
            "kind": "ASSET_APPROVAL",
            "status": "CONFIRMED",
            "approved_on": "2026-02-30",
        }
        self.assert_rejected(instance, "not valid under any")

    def test_agent_cannot_record_final_action(self) -> None:
        instance = deepcopy(self.normal)
        instance["human_review"]["action"]["by"]["actor_type"] = "AGENT"
        self.assert_rejected(instance, "HUMAN")

    def test_dangling_role_reference_is_rejected(self) -> None:
        instance = deepcopy(self.normal)
        instance["requests"][0]["to_role_id"] = "role.missing"
        self.assert_rejected(instance, "unknown role reference")

    def test_required_role_cannot_be_marked_not_required(self) -> None:
        instance = deepcopy(self.normal)
        instance["roles"][1]["participation"] = "NOT_REQUIRED"
        self.assert_rejected(instance, "required role")

    def test_final_actor_must_have_confirmed_authority(self) -> None:
        instance = deepcopy(self.normal)
        instance["roles"][0]["authority"] = "UNCLEAR"
        instance["workflow"]["flags"] = ["AUTHORITY_UNCLEAR"]
        instance["meeting_gate"]["recommendation"] = "HUMAN_REVIEW"
        instance["human_review"]["reasons"].append("AUTHORITY_UNCLEAR")
        self.assert_rejected(instance, "confirmed authority")

    def test_ready_state_cannot_keep_blockers(self) -> None:
        instance = deepcopy(self.normal)
        instance["readiness"]["blocker_refs"] = ["evidence.capacity-plan"]
        self.assert_rejected(instance, "blocker_refs")

    def test_illegal_stage_transition_is_rejected(self) -> None:
        instance = deepcopy(self.normal)
        instance["workflow"]["history"][1]["to_stage"] = "COMPLETE"
        instance["workflow"]["history"][2]["from_stage"] = "COMPLETE"
        self.assert_rejected(instance, "illegal transition")

    def test_failed_state_requires_error_details(self) -> None:
        instance = self._failed_instance()
        instance["errors"] = []
        self.assert_rejected(instance, "processing error")

    def test_complete_failed_state_is_valid(self) -> None:
        self.assertEqual(validate_instance(self._failed_instance(), self.schema), [])

    def test_human_override_state_is_valid(self) -> None:
        instance = deepcopy(self.normal)
        instance["workflow"]["status"] = "OVERRIDDEN"
        instance["workflow"]["flags"] = ["HUMAN_OVERRIDE"]
        action = instance["human_review"]["action"]
        action["type"] = "OVERRIDE"
        action["selected_outcome"] = "DEFER"
        action["reason"] = "The authorized human chose to defer execution."
        self.assertEqual(validate_instance(instance, self.schema), [])

    def _failed_instance(self) -> dict:
        instance = deepcopy(self.escalation)
        workflow = instance["workflow"]
        workflow["stage"] = "FAILED"
        workflow["status"] = "FAILED"
        workflow["flags"].append("PROCESSING_FAILURE")
        workflow["history"][-1]["to_stage"] = "FAILED"
        instance["human_review"]["reasons"].append("PROCESSING_FAILURE")
        instance["errors"] = [
            {
                "code": "error.evidence-service-unavailable",
                "message": "The synthetic evidence service could not be queried.",
                "retryable": True,
                "at": "2026-09-14T03:47:00Z"
            }
        ]
        return instance


if __name__ == "__main__":
    unittest.main()
