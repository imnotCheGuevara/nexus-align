"""Tests for the optional real-model adapter without making network calls."""

from __future__ import annotations

import io
import json
import unittest
from unittest.mock import patch

from app.model_agent import ModelConfigurationError, OpenAIEnvelopeAgent


class FakeResponse(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()


class ModelAgentTests(unittest.TestCase):
    def test_configuration_is_required(self):
        with patch.dict("os.environ", {}, clear=True):
            with self.assertRaises(ModelConfigurationError):
                OpenAIEnvelopeAgent("A03", (), ())

    def test_adapter_uses_non_stored_response_and_parses_json(self):
        expected = {"document_type": "AGENT_RESPONSE"}
        api_result = {
            "output": [
                {
                    "type": "message",
                    "content": [{"type": "output_text", "text": json.dumps(expected)}],
                }
            ]
        }
        captured = {}

        def fake_urlopen(request, timeout):
            captured["payload"] = json.loads(request.data)
            captured["timeout"] = timeout
            return FakeResponse(json.dumps(api_result).encode())

        agent = OpenAIEnvelopeAgent(
            "A03", ("ISSUE_INPUT",), ("issue",),
            model="test-model", api_key="test-key", timeout_seconds=7,
        )
        with patch("app.model_agent.urlopen", side_effect=fake_urlopen):
            self.assertEqual(agent({"document_type": "AGENT_REQUEST"}), expected)
        self.assertFalse(captured["payload"]["store"])
        output_format = captured["payload"]["text"]["format"]
        self.assertEqual(output_format["type"], "json_schema")
        self.assertEqual(
            output_format["schema"]["$ref"],
            "#/$defs/responseEnvelope",
        )
        self.assertEqual(captured["timeout"], 7)

    def test_deepseek_uses_official_responses_endpoint_and_provider_record(self):
        api_result = {
            "output": [
                {
                    "type": "message",
                    "content": [{"type": "output_text", "text": "{}"}],
                }
            ]
        }
        captured = {}

        def fake_urlopen(request, timeout):
            captured["url"] = request.full_url
            captured["authorization"] = request.headers["Authorization"]
            captured["payload"] = json.loads(request.data)
            return FakeResponse(json.dumps(api_result).encode())

        agent = OpenAIEnvelopeAgent(
            "A05", ("STAKEHOLDER_MAP",), (),
            model="deepseek-flash", api_key="deepseek-test-key", provider="deepseek",
        )
        with patch("app.model_agent.urlopen", side_effect=fake_urlopen):
            self.assertEqual(agent({"document_type": "AGENT_REQUEST"}), {})
        self.assertEqual(captured["url"], "https://api.deepseek.com/responses")
        self.assertEqual(captured["authorization"], "Bearer deepseek-test-key")
        self.assertEqual(agent.model_info["provider"], "deepseek")
        self.assertIn("exactly one COGNITIVE_PROFILE", captured["payload"]["instructions"])
        schema = captured["payload"]["text"]["format"]["schema"]
        self.assertEqual(
            schema["$defs"]["artifact"]["properties"]["artifact_type"],
            {"const": "COGNITIVE_PROFILE"},
        )
        self.assertEqual(
            schema["$defs"]["responseEnvelope"]["properties"]
            ["candidate_updates"]["maxItems"],
            0,
        )


if __name__ == "__main__":
    unittest.main()
