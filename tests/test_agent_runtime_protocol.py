"""Contract tests for the T-005 Agent runtime envelopes."""

from __future__ import annotations

from copy import deepcopy
from pathlib import Path
import unittest

from app.runtime_contract import load_json, validate_exchange, validate_runtime_document


ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "examples" / "agent-runtime"


class AgentRuntimeProtocolTests(unittest.TestCase):
    def setUp(self) -> None:
        self.request = load_json(EXAMPLES / "a02-request.json")
        self.success = load_json(EXAMPLES / "a02-success.json")
        self.failure = load_json(EXAMPLES / "a02-failure.json")

    def test_examples_are_valid(self) -> None:
        for name in (
            "a02-request.json",
            "a02-success.json",
            "a02-failure.json",
            "run-record.json",
        ):
            with self.subTest(name=name):
                self.assertEqual(validate_runtime_document(load_json(EXAMPLES / name)), [])

    def test_valid_exchange_is_accepted(self) -> None:
        self.assertEqual(validate_exchange(self.request, self.success), [])

    def test_response_must_reference_request(self) -> None:
        response = deepcopy(self.success)
        response["parent_message_id"] = "msg.another.request"
        self.assertIn(
            "response.parent_message_id must reference request.message_id",
            validate_exchange(self.request, response),
        )

    def test_response_identity_must_match_request(self) -> None:
        response = deepcopy(self.success)
        response["agent_id"] = "A03"
        self.assertIn(
            "response.agent_id must match request.agent_id",
            validate_exchange(self.request, response),
        )

    def test_failed_response_requires_error(self) -> None:
        response = deepcopy(self.failure)
        response["error"] = None
        self.assertNotEqual(validate_runtime_document(response), [])

    def test_failed_response_cannot_update_decision_object(self) -> None:
        response = deepcopy(self.failure)
        response["candidate_updates"] = deepcopy(self.success["candidate_updates"])
        self.assertNotEqual(validate_runtime_document(response), [])

    def test_success_response_cannot_hide_an_error(self) -> None:
        response = deepcopy(self.success)
        response["error"] = deepcopy(self.failure["error"])
        self.assertNotEqual(validate_runtime_document(response), [])

    def test_agents_cannot_write_human_review(self) -> None:
        response = deepcopy(self.success)
        response["candidate_updates"][0]["section"] = "human_review"
        self.assertNotEqual(validate_runtime_document(response), [])

    def test_agent_cannot_update_another_agents_section(self) -> None:
        response = deepcopy(self.success)
        response["candidate_updates"][0]["section"] = "roles"
        self.assertIn(
            "response.candidate_updates[0].section is not allowed for A02",
            validate_exchange(self.request, response),
        )

    def test_agent_cannot_return_another_agents_artifact_type(self) -> None:
        response = deepcopy(self.success)
        response["output_artifacts"][0]["artifact_type"] = "COGNITIVE_PROFILE"
        self.assertIn(
            "response.output_artifacts[0].artifact_type is not allowed for A02",
            validate_exchange(self.request, response),
        )


if __name__ == "__main__":
    unittest.main()
