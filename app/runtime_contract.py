"""Validation helpers for the shared T-005 Agent runtime protocol."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_RUNTIME_SCHEMA = ROOT / "schemas" / "agent-runtime.v1.schema.json"

AGENT_UPDATE_SECTIONS = {
    "A01": {"issue", "evidence_gaps"},
    "A02": {"evidence_items", "evidence_gaps"},
    "A03": {"issue", "requests"},
    "A04": {"roles"},
    "A05": set(),
    "A06": {"requests"},
    "A07": set(),
    "A08": {"requests", "evidence_gaps"},
    "A09": {"conflicts"},
    "A10": {"conflicts", "requests"},
    "A11": {"readiness"},
    "A12": {"meeting_gate"},
}

AGENT_OUTPUT_TYPES = {
    "A01": {"CONTEXT_SUMMARY"},
    "A02": {"EVIDENCE_CANDIDATES"},
    "A03": {"ISSUE_GRAPH"},
    "A04": {"STAKEHOLDER_MAP"},
    "A05": {"COGNITIVE_PROFILE"},
    "A06": {"ROUTING_PLAN"},
    "A07": {"ROLE_PACKET"},
    "A08": {"CLARIFICATION"},
    "A09": {"CONFLICT_CANDIDATES"},
    "A10": {"CLASSIFIED_CONFLICTS"},
    "A11": {"READINESS_ASSESSMENT"},
    "A12": {"GATE_RECOMMENDATION"},
}


def load_json(path: Path) -> dict[str, Any]:
    with path.open(encoding="utf-8") as handle:
        value = json.load(handle)
    if not isinstance(value, dict):
        raise ValueError(f"{path}: top-level JSON value must be an object")
    return value


@lru_cache(maxsize=4)
def runtime_validator(
    schema_path: Path = DEFAULT_RUNTIME_SCHEMA,
) -> Draft202012Validator:
    schema = load_json(schema_path)
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema, format_checker=FormatChecker())


def validate_runtime_document(
    document: dict[str, Any], schema_path: Path = DEFAULT_RUNTIME_SCHEMA
) -> list[str]:
    errors = sorted(
        runtime_validator(schema_path).iter_errors(document),
        key=lambda error: list(error.absolute_path),
    )
    return [f"{_json_path(error.absolute_path)}: {error.message}" for error in errors]


def validate_exchange(
    request: dict[str, Any], response: dict[str, Any]
) -> list[str]:
    """Validate a request/response pair before an orchestrator accepts it."""

    errors = [f"request {error}" for error in validate_runtime_document(request)]
    errors.extend(f"response {error}" for error in validate_runtime_document(response))
    if errors:
        return errors

    if request["document_type"] != "AGENT_REQUEST":
        errors.append("request.document_type must be AGENT_REQUEST")
    if response["document_type"] != "AGENT_RESPONSE":
        errors.append("response.document_type must be AGENT_RESPONSE")
    for field in ("run_id", "call_id", "agent_id", "attempt"):
        if request[field] != response[field]:
            errors.append(f"response.{field} must match request.{field}")
    if request["decision_ref"] != response["decision_ref"]:
        errors.append("response.decision_ref must match request.decision_ref")
    if response["parent_message_id"] != request["message_id"]:
        errors.append("response.parent_message_id must reference request.message_id")
    allowed_sections = AGENT_UPDATE_SECTIONS[request["agent_id"]]
    for index, update in enumerate(response["candidate_updates"]):
        if update["section"] not in allowed_sections:
            errors.append(
                f"response.candidate_updates[{index}].section is not allowed for "
                f"{request['agent_id']}"
            )
    allowed_artifact_types = AGENT_OUTPUT_TYPES[request["agent_id"]]
    for index, artifact in enumerate(response["output_artifacts"]):
        if artifact["artifact_type"] not in allowed_artifact_types:
            errors.append(
                f"response.output_artifacts[{index}].artifact_type is not allowed for "
                f"{request['agent_id']}"
            )
    if request["agent_id"] == "A05" and response["status"] == "SUCCEEDED":
        try:
            views = [a["content"] for a in request["input_artifacts"] if a["artifact_type"] == "DECISION_VIEW"]
            roles = {r["role_id"]: r for r in views[-1]["roles"]}
            outputs = response["output_artifacts"]
            if len(outputs) != 1:
                raise ValueError("exactly one profile artifact required")
            content = outputs[0]["content"]
            profiles = content["profiles"]
            ids = [p["role_id"] for p in profiles]
            if not roles or len(ids) != len(set(ids)) or set(ids) != set(roles):
                raise ValueError("profiles must cover every known role exactly once")
            for profile in profiles:
                if profile["known"]["responsibilities"] != roles[profile["role_id"]]["responsibilities"]:
                    raise ValueError("profile responsibilities differ from verified role")
                if not {"preferred_format", "domain_familiarity", "accessibility_needs"} <= set(profile["unknown"]):
                    raise ValueError("unknown personal information must remain explicit")
            if content["inferences"]:
                raise ValueError("personal inferences are forbidden")
        except (KeyError, IndexError, TypeError, ValueError) as error:
            errors.append(f"response.profile: {error}")
    return errors


def _json_path(parts: Any) -> str:
    result = "$"
    for part in parts:
        result += f"[{part}]" if isinstance(part, int) else f".{part}"
    return result
