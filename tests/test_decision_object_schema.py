"""Regression tests for the Nexus Align Decision Object v1 contract."""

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

    def assert_rejected(self, instance: dict, expected_fragment: str | None = None) -> None:
        errors = validate_instance(instance, self.schema)
        self.assertTrue(errors, "expected the Decision Object to be rejected")
        if expected_fragment:
            self.assertTrue(
                any(expected_fragment in error for error in errors),
                f"expected {expected_fragment!r} in errors:\n" + "\n".join(errors),
            )

    def test_normal_example_is_valid(self) -> None:
        self.assertEqual(validate_instance(self.normal, self.schema), [])

    def test_human_escalation_example_is_valid(self) -> None:
        self.assertEqual(validate_instance(self.escalation, self.schema), [])

    def test_high_risk_cannot_bypass_human_escalation(self) -> None:
        instance = deepcopy(self.normal)
        instance["input"]["risk_level"] = "HIGH"
        self.assert_rejected(instance)

    def test_low_confidence_cannot_bypass_human_escalation(self) -> None:
        instance = deepcopy(self.normal)
        instance["consensus_readiness"]["confidence"] = 0.2
        self.assert_rejected(instance)

    def test_failed_state_requires_failure_details(self) -> None:
        instance = deepcopy(self.escalation)
        instance["workflow"]["state"] = "FAILED"
        instance["workflow"]["transition_history"][-1]["to_state"] = "FAILED"
        self.assert_rejected(instance)

    def test_complete_failed_state_is_valid(self) -> None:
        instance = deepcopy(self.escalation)
        instance["workflow"]["state"] = "FAILED"
        instance["workflow"]["conditions"].append("FAILURE")
        instance["workflow"]["processing_errors"] = [
            {
                "error_code": "error.evidence-service-unavailable",
                "message": "The synthetic evidence service could not be queried.",
                "retryable": True,
                "observed_at": "2026-09-13T10:20:00Z"
            }
        ]
        instance["workflow"]["transition_history"][-1]["to_state"] = "FAILED"
        instance["human_checkpoint"]["reason_codes"].append("PROCESSING_FAILURE")
        self.assertEqual(validate_instance(instance, self.schema), [])

    def test_agent_cannot_record_final_human_action(self) -> None:
        instance = deepcopy(self.normal)
        instance["human_checkpoint"]["action"]["actor"]["actor_type"] = "AGENT"
        self.assert_rejected(instance, "HUMAN")

    def test_dangling_evidence_reference_is_rejected(self) -> None:
        instance = deepcopy(self.normal)
        instance["knowledge"]["verified_facts"][0]["source_evidence_ids"] = [
            "evidence.does-not-exist"
        ]
        self.assert_rejected(instance, "unknown evidence reference")

    def test_unclear_authority_requires_explicit_condition(self) -> None:
        instance = deepcopy(self.normal)
        instance["stakeholders"][0]["authority_status"] = "UNCLEAR"
        self.assert_rejected(instance, "AUTHORITY_UNCLEAR")

    def test_human_override_state_is_valid(self) -> None:
        instance = deepcopy(self.normal)
        instance["workflow"]["state"] = "COMPLETED_OVERRIDDEN"
        instance["workflow"]["conditions"] = ["HUMAN_OVERRIDE"]
        instance["workflow"]["transition_history"][-1]["to_state"] = "COMPLETED_OVERRIDDEN"
        action = instance["human_checkpoint"]["action"]
        action["action_type"] = "OVERRIDE_RECOMMENDATION"
        action["reason"] = "The authorized human requested a short coordination meeting."
        action["override"] = {
            "selected_outcome": "MEETING",
            "minimum_attendee_role_ids": [
                "role.project-lead",
                "role.design-resource-owner"
            ],
            "agenda": [
                {
                    "topic": "Confirm the final split schedule",
                    "owner_role_id": "role.project-lead",
                    "desired_output": "A human-owned execution schedule"
                }
            ],
            "timebox_minutes": 15
        }
        self.assertEqual(validate_instance(instance, self.schema), [])

    def test_illegal_workflow_transition_is_rejected(self) -> None:
        instance = deepcopy(self.normal)
        instance["workflow"]["transition_history"][1]["to_state"] = "COMPLETED_CONFIRMED"
        instance["workflow"]["transition_history"][2]["from_state"] = "COMPLETED_CONFIRMED"
        self.assert_rejected(instance, "illegal transition")


if __name__ == "__main__":
    unittest.main()
