"""Validation helpers for the shared T-005 Agent runtime protocol."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_RUNTIME_SCHEMA = ROOT / "schemas" / "agent-runtime.v1.schema.json"


def load_json(path: Path) -> dict[str, Any]:
    with path.open(encoding="utf-8") as handle:
        value = json.load(handle)
    if not isinstance(value, dict):
        raise ValueError(f"{path}: top-level JSON value must be an object")
    return value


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
    return errors


def _json_path(parts: Any) -> str:
    result = "$"
    for part in parts:
        result += f"[{part}]" if isinstance(part, int) else f".{part}"
    return result

