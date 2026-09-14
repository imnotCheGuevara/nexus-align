#!/usr/bin/env python3
"""Validate Nexus Align Decision Object JSON files."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Iterable

from jsonschema import Draft202012Validator, FormatChecker


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SCHEMA = ROOT / "schemas/decision-object.v1.schema.json"
DEFAULT_EXAMPLES = ROOT / "examples/decision-objects"
LOW_CONFIDENCE_THRESHOLD = 0.7

ALLOWED_TRANSITIONS: dict[str | None, set[str]] = {
    None: {"INTAKE"},
    "INTAKE": {"EVIDENCE", "FAILED"},
    "EVIDENCE": {"ROLES", "ASYNC", "HUMAN_REVIEW", "FAILED"},
    "ROLES": {"ASYNC", "CONFLICTS", "HUMAN_REVIEW", "FAILED"},
    "ASYNC": {"EVIDENCE", "ROLES", "CONFLICTS", "HUMAN_REVIEW", "FAILED"},
    "CONFLICTS": {"ASYNC", "READINESS", "HUMAN_REVIEW", "FAILED"},
    "READINESS": {"ASYNC", "GATE", "HUMAN_REVIEW", "FAILED"},
    "GATE": {"HUMAN_REVIEW", "FAILED"},
    "HUMAN_REVIEW": {"COMPLETE", "FAILED"},
    "COMPLETE": set(),
    "FAILED": set(),
}


def load_json(path: Path) -> dict[str, Any]:
    with path.open(encoding="utf-8") as handle:
        value = json.load(handle)
    if not isinstance(value, dict):
        raise ValueError("top-level JSON value must be an object")
    return value


def _json_path(parts: Iterable[Any]) -> str:
    result = "$"
    for part in parts:
        result += f"[{part}]" if isinstance(part, int) else f".{part}"
    return result


def schema_errors(instance: dict[str, Any], schema: dict[str, Any]) -> list[str]:
    validator = Draft202012Validator(schema, format_checker=FormatChecker())
    errors = sorted(validator.iter_errors(instance), key=lambda item: list(item.absolute_path))
    return [f"{_json_path(error.absolute_path)}: {error.message}" for error in errors]


def _ids(items: list[dict[str, Any]], key: str, label: str) -> tuple[set[str], list[str]]:
    values = [item[key] for item in items]
    duplicates = sorted({value for value in values if values.count(value) > 1})
    return set(values), [f"{label}: duplicate id {value!r}" for value in duplicates]


def _unknown_refs(
    refs: Iterable[str], valid: set[str], location: str, target: str
) -> list[str]:
    return [
        f"{location}: unknown {target} reference {reference!r}"
        for reference in refs
        if reference not in valid
    ]


def _derived_flags(instance: dict[str, Any]) -> set[str]:
    flags: set[str] = set()
    required_roles = {
        role["role_id"] for role in instance["roles"] if role["required"]
    }
    if any(
        gap["blocking"] and gap["status"] in {"OPEN", "REQUESTED"}
        for gap in instance["evidence_gaps"]
    ) or any(
        request["to_role_id"] in required_roles and request["status"] != "ANSWERED"
        for request in instance["requests"]
    ):
        flags.add("MISSING_EVIDENCE")
    if instance["issue"]["risk_level"] in {"HIGH", "CRITICAL"}:
        flags.add("HIGH_RISK")
    readiness = instance["readiness"]
    if (
        readiness["status"] != "NOT_ASSESSED"
        and readiness["score"] is not None
        and readiness["score"] < LOW_CONFIDENCE_THRESHOLD
    ):
        flags.add("LOW_CONFIDENCE")
    if any(role["authority"] == "UNCLEAR" for role in instance["roles"]):
        flags.add("AUTHORITY_UNCLEAR")
    if any(
        role["required"] and role["participation"] == "UNCERTAIN"
        for role in instance["roles"]
    ):
        flags.add("REQUIRED_ROLE_UNCERTAIN")
    if any(
        conflict["blocking"] and conflict["status"] != "RESOLVED"
        for conflict in instance["conflicts"]
    ):
        flags.add("UNRESOLVED_CONFLICT")
    if instance["workflow"]["stage"] == "FAILED":
        flags.add("PROCESSING_FAILURE")
    if instance["workflow"]["status"] == "OVERRIDDEN":
        flags.add("HUMAN_OVERRIDE")
    return flags


def semantic_errors(instance: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    evidence_ids, found = _ids(instance["evidence_items"], "evidence_id", "evidence_items")
    errors.extend(found)
    gap_ids, found = _ids(instance["evidence_gaps"], "gap_id", "evidence_gaps")
    errors.extend(found)
    role_ids, found = _ids(instance["roles"], "role_id", "roles")
    errors.extend(found)
    request_ids, found = _ids(instance["requests"], "request_id", "requests")
    errors.extend(found)
    conflict_ids, found = _ids(instance["conflicts"], "conflict_id", "conflicts")
    errors.extend(found)

    groups = [evidence_ids, gap_ids, role_ids, request_ids, conflict_ids]
    if len(set().union(*groups)) != sum(len(group) for group in groups):
        errors.append("all Decision Object ids must be globally unique")

    errors.extend(
        _unknown_refs(
            [instance["issue"]["submitted_by_role_id"]],
            role_ids,
            "issue.submitted_by_role_id",
            "role",
        )
    )
    for index, gap in enumerate(instance["evidence_gaps"]):
        errors.extend(
            _unknown_refs(
                gap["owner_role_ids"], role_ids, f"evidence_gaps[{index}].owner_role_ids", "role"
            )
        )
        errors.extend(
            _unknown_refs(
                gap["evidence_refs"], evidence_ids, f"evidence_gaps[{index}].evidence_refs", "evidence"
            )
        )
    for index, request in enumerate(instance["requests"]):
        errors.extend(
            _unknown_refs(
                [request["to_role_id"]], role_ids, f"requests[{index}].to_role_id", "role"
            )
        )
        errors.extend(
            _unknown_refs(
                request["evidence_refs"], evidence_ids, f"requests[{index}].evidence_refs", "evidence"
            )
        )
    for index, conflict in enumerate(instance["conflicts"]):
        errors.extend(
            _unknown_refs(
                conflict["role_ids"], role_ids, f"conflicts[{index}].role_ids", "role"
            )
        )

    blocker_ids = evidence_ids | gap_ids | conflict_ids
    errors.extend(
        _unknown_refs(
            instance["readiness"]["blocker_refs"],
            blocker_ids,
            "readiness.blocker_refs",
            "blocker",
        )
    )
    errors.extend(
        _unknown_refs(
            instance["meeting_gate"]["attendee_role_ids"],
            role_ids,
            "meeting_gate.attendee_role_ids",
            "role",
        )
    )

    role_by_id = {role["role_id"]: role for role in instance["roles"]}
    if any(role["required"] and role["participation"] == "NOT_REQUIRED" for role in instance["roles"]):
        errors.append("a required role cannot have NOT_REQUIRED participation")
    if instance["meeting_gate"]["recommendation"] == "MEETING":
        for role_id in instance["meeting_gate"]["attendee_role_ids"]:
            role = role_by_id.get(role_id)
            if role and role["participation"] != "CONFIRMED":
                errors.append("meeting attendees must be confirmed roles")

    action = instance["human_review"].get("action")
    if action:
        action_role_id = action["by"]["role_id"]
        errors.extend(_unknown_refs([action_role_id], role_ids, "human_review.action.by.role_id", "role"))
        role = role_by_id.get(action_role_id)
        if role and not ({"DECISION_AUTHORITY", "RISK_OWNER"} & set(role["responsibilities"])):
            errors.append("human final action requires a decision-authority or risk-owner role")
        if role and (role["authority"] != "CONFIRMED" or role["participation"] != "CONFIRMED"):
            errors.append("human final action requires confirmed authority and participation")

    history = instance["workflow"]["history"]
    for index, transition in enumerate(history):
        source = transition["from_stage"]
        target = transition["to_stage"]
        if target not in ALLOWED_TRANSITIONS.get(source, set()):
            errors.append(f"workflow.history[{index}]: illegal transition {source!r} -> {target!r}")
        if index and source != history[index - 1]["to_stage"]:
            errors.append(f"workflow.history[{index}]: transition history is not continuous")
    if history[-1]["to_stage"] != instance["workflow"]["stage"]:
        errors.append("workflow.stage must equal the final history.to_stage")

    actual_flags = set(instance["workflow"]["flags"])
    expected_flags = _derived_flags(instance)
    for flag in sorted(expected_flags - actual_flags):
        errors.append(f"workflow.flags is missing {flag}")
    for flag in sorted(actual_flags - expected_flags):
        errors.append(f"workflow.flags contains unsupported {flag}")

    readiness = instance["readiness"]
    if readiness["status"] == "NOT_ASSESSED" and readiness["score"] is not None:
        errors.append("readiness.score must be null when readiness is NOT_ASSESSED")
    if readiness["status"] != "NOT_ASSESSED" and readiness["score"] is None:
        errors.append("readiness.score is required after readiness is assessed")
    if (
        readiness["status"] == "READY"
        and readiness["score"] is not None
        and readiness["score"] < LOW_CONFIDENCE_THRESHOLD
    ):
        errors.append("readiness cannot be READY below 0.70")
    if readiness["status"] == "READY" and readiness["blocker_refs"]:
        errors.append("readiness cannot be READY while blocker_refs remain")

    workflow = instance["workflow"]
    stage = workflow["stage"]
    status = workflow["status"]
    gate = instance["meeting_gate"]["recommendation"]
    review = instance["human_review"]
    early_stages = {"INTAKE", "EVIDENCE", "ROLES", "ASYNC", "CONFLICTS", "READINESS", "GATE"}
    if stage in early_stages:
        if status not in {"ACTIVE", "WAITING_FOR_INPUT"}:
            errors.append("an active workflow stage must be ACTIVE or WAITING_FOR_INPUT")
        if gate != "NOT_EVALUATED" or review["status"] != "NOT_REACHED":
            errors.append("Gate and human review cannot be completed before HUMAN_REVIEW stage")
    elif stage == "HUMAN_REVIEW":
        expected_status = "HUMAN_REVIEW_REQUIRED" if gate == "HUMAN_REVIEW" else "AWAITING_HUMAN"
        if status != expected_status or review["status"] != "PENDING":
            errors.append("HUMAN_REVIEW stage requires the matching pending workflow status")
        if gate == "NOT_EVALUATED":
            errors.append("HUMAN_REVIEW stage requires a Gate recommendation")
    elif stage == "COMPLETE":
        if status not in {"CONFIRMED", "OVERRIDDEN"} or review["status"] != "COMPLETED":
            errors.append("COMPLETE requires a confirmed or overridden human action")
        if gate == "NOT_EVALUATED" or history[-1]["by"] != "HUMAN":
            errors.append("completion requires a Gate recommendation and final human transition")
        if action and (
            (status == "CONFIRMED" and action["type"] != "CONFIRM")
            or (status == "OVERRIDDEN" and action["type"] != "OVERRIDE")
        ):
            errors.append("human action type must match the completed workflow status")
    elif stage == "FAILED":
        if status != "FAILED" or not instance["errors"]:
            errors.append("FAILED requires FAILED status and at least one processing error")
        if gate != "HUMAN_REVIEW" or review["status"] != "PENDING":
            errors.append("FAILED must route to pending human review")

    if stage != "FAILED" and instance["errors"]:
        errors.append("processing errors are only valid in FAILED stage")

    safety_flags = {
        "MISSING_EVIDENCE",
        "HIGH_RISK",
        "LOW_CONFIDENCE",
        "AUTHORITY_UNCLEAR",
        "REQUIRED_ROLE_UNCERTAIN",
    }
    if gate != "NOT_EVALUATED" and actual_flags & safety_flags and gate != "HUMAN_REVIEW":
        errors.append("safety flags require a HUMAN_REVIEW Gate recommendation")
    if "LOW_CONFIDENCE" in actual_flags and stage not in {"HUMAN_REVIEW", "COMPLETE", "FAILED"}:
        errors.append("readiness below 0.70 must enter human review")
    if "UNRESOLVED_CONFLICT" in actual_flags and gate == "NO_MEETING":
        errors.append("NO_MEETING is invalid while a blocking conflict is unresolved")

    reason_map = {
        "MISSING_EVIDENCE": "MISSING_EVIDENCE",
        "HIGH_RISK": "HIGH_RISK",
        "LOW_CONFIDENCE": "LOW_CONFIDENCE",
        "AUTHORITY_UNCLEAR": "AUTHORITY_UNCLEAR",
        "REQUIRED_ROLE_UNCERTAIN": "REQUIRED_ROLE_UNCERTAIN",
        "UNRESOLVED_CONFLICT": "UNRESOLVED_CONFLICT",
        "PROCESSING_FAILURE": "PROCESSING_FAILURE",
    }
    review_reasons = set(review["reasons"])
    for flag, reason in reason_map.items():
        if flag in actual_flags and reason not in review_reasons:
            errors.append(f"human_review.reasons is missing {reason}")

    return errors


def validate_instance(instance: dict[str, Any], schema: dict[str, Any]) -> list[str]:
    errors = schema_errors(instance, schema)
    if not errors:
        errors.extend(semantic_errors(instance))
    return errors


def validate_paths(paths: Iterable[Path], schema_path: Path = DEFAULT_SCHEMA) -> int:
    schema = load_json(schema_path)
    Draft202012Validator.check_schema(schema)
    checked = 0
    failures = 0
    for path in paths:
        checked += 1
        try:
            errors = validate_instance(load_json(path), schema)
        except (OSError, json.JSONDecodeError, ValueError) as error:
            errors = [str(error)]
        if errors:
            failures += 1
            print(f"INVALID {path}")
            for error in errors:
                print(f"- {error}")
        else:
            print(f"VALID {path}")
    if not checked:
        print("No Decision Object files were selected.")
        return 2
    if failures:
        print(f"Validation failed: {failures} of {checked} file(s) invalid.")
        return 1
    print(f"Validation passed: {checked} file(s) valid.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs="*", type=Path)
    parser.add_argument("--schema", type=Path, default=DEFAULT_SCHEMA)
    args = parser.parse_args()
    paths = args.paths or sorted(DEFAULT_EXAMPLES.glob("*.json"))
    return validate_paths(paths, args.schema)


if __name__ == "__main__":
    raise SystemExit(main())
