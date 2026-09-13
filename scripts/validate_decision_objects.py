#!/usr/bin/env python3
"""Validate Nexus Align Decision Object JSON files.

JSON Schema covers the portable data contract. This script adds cross-reference
and state-history checks that JSON Schema cannot express clearly on its own.
"""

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
    "INTAKE": {"EVIDENCE_REVIEW", "FAILED"},
    "EVIDENCE_REVIEW": {"EVIDENCE_GAPS_OPEN", "ROLE_REVIEW", "FAILED"},
    "EVIDENCE_GAPS_OPEN": {
        "ASYNC_CLARIFICATION",
        "ROLE_REVIEW",
        "HUMAN_REVIEW_REQUIRED",
        "FAILED",
    },
    "ROLE_REVIEW": {
        "ROLE_GAPS_OPEN",
        "ASYNC_CLARIFICATION",
        "CONFLICT_REVIEW",
        "FAILED",
    },
    "ROLE_GAPS_OPEN": {"ASYNC_CLARIFICATION", "HUMAN_REVIEW_REQUIRED", "FAILED"},
    "ASYNC_CLARIFICATION": {
        "EVIDENCE_REVIEW",
        "ROLE_REVIEW",
        "CONFLICT_REVIEW",
        "HUMAN_REVIEW_REQUIRED",
        "FAILED",
    },
    "CONFLICT_REVIEW": {
        "ASYNC_CLARIFICATION",
        "CONSENSUS_ASSESSMENT",
        "HUMAN_REVIEW_REQUIRED",
        "FAILED",
    },
    "CONSENSUS_ASSESSMENT": {
        "ASYNC_CLARIFICATION",
        "MEETING_GATE_REVIEW",
        "HUMAN_REVIEW_REQUIRED",
        "FAILED",
    },
    "MEETING_GATE_REVIEW": {
        "HUMAN_REVIEW_REQUIRED",
        "AWAITING_HUMAN_CONFIRMATION",
        "FAILED",
    },
    "HUMAN_REVIEW_REQUIRED": {
        "AWAITING_HUMAN_CONFIRMATION",
        "COMPLETED_CONFIRMED",
        "COMPLETED_OVERRIDDEN",
        "FAILED",
    },
    "AWAITING_HUMAN_CONFIRMATION": {
        "COMPLETED_CONFIRMED",
        "COMPLETED_OVERRIDDEN",
        "FAILED",
    },
    "COMPLETED_CONFIRMED": set(),
    "COMPLETED_OVERRIDDEN": set(),
    "FAILED": set(),
}


def load_json(path: Path) -> dict[str, Any]:
    """Load a UTF-8 JSON object from path."""
    with path.open(encoding="utf-8") as handle:
        value = json.load(handle)
    if not isinstance(value, dict):
        raise ValueError("top-level JSON value must be an object")
    return value


def _json_path(parts: Iterable[Any]) -> str:
    result = "$"
    for part in parts:
        if isinstance(part, int):
            result += f"[{part}]"
        else:
            result += f".{part}"
    return result


def schema_errors(instance: dict[str, Any], schema: dict[str, Any]) -> list[str]:
    """Return stable, readable JSON Schema validation errors."""
    validator = Draft202012Validator(schema, format_checker=FormatChecker())
    errors = sorted(validator.iter_errors(instance), key=lambda item: list(item.absolute_path))
    return [f"{_json_path(error.absolute_path)}: {error.message}" for error in errors]


def _collect_ids(items: list[dict[str, Any]], key: str, label: str) -> tuple[set[str], list[str]]:
    values = [item[key] for item in items]
    duplicates = sorted({value for value in values if values.count(value) > 1})
    errors = [f"{label}: duplicate {key} {value!r}" for value in duplicates]
    return set(values), errors


def _check_refs(
    refs: Iterable[str], valid_ids: set[str], location: str, target_label: str
) -> list[str]:
    return [
        f"{location}: unknown {target_label} reference {reference!r}"
        for reference in refs
        if reference not in valid_ids
    ]


def semantic_errors(instance: dict[str, Any]) -> list[str]:
    """Validate cross-references and invariants outside portable JSON Schema."""
    errors: list[str] = []
    knowledge = instance["knowledge"]

    evidence_by_id = {item["evidence_id"]: item for item in knowledge["evidence"]}
    evidence_ids, duplicate_errors = _collect_ids(
        knowledge["evidence"], "evidence_id", "knowledge.evidence"
    )
    errors.extend(duplicate_errors)
    fact_ids, duplicate_errors = _collect_ids(
        knowledge["verified_facts"], "fact_id", "knowledge.verified_facts"
    )
    errors.extend(duplicate_errors)
    assumption_ids, duplicate_errors = _collect_ids(
        knowledge["assumptions"], "assumption_id", "knowledge.assumptions"
    )
    errors.extend(duplicate_errors)
    open_item_ids, duplicate_errors = _collect_ids(
        knowledge["open_items"], "open_item_id", "knowledge.open_items"
    )
    errors.extend(duplicate_errors)
    gap_ids, duplicate_errors = _collect_ids(
        knowledge["evidence_gaps"], "gap_id", "knowledge.evidence_gaps"
    )
    errors.extend(duplicate_errors)
    role_ids, duplicate_errors = _collect_ids(
        instance["stakeholders"], "role_id", "stakeholders"
    )
    errors.extend(duplicate_errors)
    interaction_ids, duplicate_errors = _collect_ids(
        instance["directed_interactions"], "interaction_id", "directed_interactions"
    )
    errors.extend(duplicate_errors)
    conflict_ids, duplicate_errors = _collect_ids(
        instance["conflicts"], "conflict_id", "conflicts"
    )
    errors.extend(duplicate_errors)

    all_item_ids = fact_ids | assumption_ids | open_item_ids | gap_ids | conflict_ids
    all_ids = (
        evidence_ids
        | all_item_ids
        | role_ids
        | interaction_ids
        | {instance["decision_id"]}
    )
    expected_count = (
        len(evidence_ids)
        + len(fact_ids)
        + len(assumption_ids)
        + len(open_item_ids)
        + len(gap_ids)
        + len(role_ids)
        + len(interaction_ids)
        + len(conflict_ids)
        + 1
    )
    if len(all_ids) != expected_count:
        errors.append("identifiers must be unique across the Decision Object")

    for index, fact in enumerate(knowledge["verified_facts"]):
        location = f"knowledge.verified_facts[{index}].source_evidence_ids"
        errors.extend(_check_refs(fact["source_evidence_ids"], evidence_ids, location, "evidence"))
        for evidence_id in fact["source_evidence_ids"]:
            evidence = evidence_by_id.get(evidence_id)
            if evidence and evidence["verification_status"] != "VERIFIED":
                errors.append(
                    f"{location}: verified fact cites non-verified evidence {evidence_id!r}"
                )

    for index, item in enumerate(knowledge["open_items"]):
        errors.extend(
            _check_refs(
                item["assigned_role_ids"],
                role_ids,
                f"knowledge.open_items[{index}].assigned_role_ids",
                "role",
            )
        )

    for index, gap in enumerate(knowledge["evidence_gaps"]):
        errors.extend(
            _check_refs(
                gap["requested_from_role_ids"],
                role_ids,
                f"knowledge.evidence_gaps[{index}].requested_from_role_ids",
                "role",
            )
        )
        errors.extend(
            _check_refs(
                gap["resolution_evidence_ids"],
                evidence_ids,
                f"knowledge.evidence_gaps[{index}].resolution_evidence_ids",
                "evidence",
            )
        )

    for index, interaction in enumerate(instance["directed_interactions"]):
        errors.extend(
            _check_refs(
                [interaction["to_role_id"]],
                role_ids,
                f"directed_interactions[{index}].to_role_id",
                "role",
            )
        )
        errors.extend(
            _check_refs(
                interaction["response_evidence_ids"],
                evidence_ids,
                f"directed_interactions[{index}].response_evidence_ids",
                "evidence",
            )
        )

    for index, conflict in enumerate(instance["conflicts"]):
        errors.extend(
            _check_refs(
                conflict["involved_role_ids"],
                role_ids,
                f"conflicts[{index}].involved_role_ids",
                "role",
            )
        )

    errors.extend(
        _check_refs(
            instance["consensus_readiness"]["blocking_item_refs"],
            all_item_ids,
            "consensus_readiness.blocking_item_refs",
            "fact, assumption, open item, evidence gap, or conflict",
        )
    )
    errors.extend(
        _check_refs(
            instance["meeting_gate"]["blocking_conflict_ids"],
            conflict_ids,
            "meeting_gate.blocking_conflict_ids",
            "conflict",
        )
    )
    errors.extend(
        _check_refs(
            instance["meeting_gate"]["minimum_attendee_role_ids"],
            role_ids,
            "meeting_gate.minimum_attendee_role_ids",
            "role",
        )
    )
    role_by_id = {role["role_id"]: role for role in instance["stakeholders"]}
    meeting_attendees = set(instance["meeting_gate"]["minimum_attendee_role_ids"])
    if instance["meeting_gate"]["recommendation"] == "MEETING":
        for role_id in meeting_attendees:
            role = role_by_id.get(role_id)
            if role and role["participation_status"] != "CONFIRMED":
                errors.append(
                    "meeting_gate.minimum_attendee_role_ids: meeting attendees must be confirmed"
                )
    for index, item in enumerate(instance["meeting_gate"]["agenda"]):
        errors.extend(
            _check_refs(
                [item["owner_role_id"]],
                role_ids,
                f"meeting_gate.agenda[{index}].owner_role_id",
                "role",
            )
        )
        if meeting_attendees and item["owner_role_id"] not in meeting_attendees:
            errors.append(
                f"meeting_gate.agenda[{index}].owner_role_id must be a minimum attendee"
            )

    human_action = instance["human_checkpoint"].get("action")
    if human_action and "override" in human_action:
        override = human_action["override"]
        override_attendees = set(override["minimum_attendee_role_ids"])
        errors.extend(
            _check_refs(
                override["minimum_attendee_role_ids"],
                role_ids,
                "human_checkpoint.action.override.minimum_attendee_role_ids",
                "role",
            )
        )
        if override["selected_outcome"] == "MEETING":
            for role_id in override_attendees:
                role = role_by_id.get(role_id)
                if role and role["participation_status"] != "CONFIRMED":
                    errors.append(
                        "human_checkpoint.action.override.minimum_attendee_role_ids: "
                        "meeting attendees must be confirmed"
                    )
        for index, item in enumerate(override["agenda"]):
            errors.extend(
                _check_refs(
                    [item["owner_role_id"]],
                    role_ids,
                    f"human_checkpoint.action.override.agenda[{index}].owner_role_id",
                    "role",
                )
            )
            if override_attendees and item["owner_role_id"] not in override_attendees:
                errors.append(
                    "human_checkpoint.action.override.agenda"
                    f"[{index}].owner_role_id must be a minimum attendee"
                )

    history = instance["workflow"]["transition_history"]
    if history[0]["from_state"] is not None:
        errors.append("workflow.transition_history[0].from_state must be null")
    for index, transition in enumerate(history):
        from_state = transition["from_state"]
        to_state = transition["to_state"]
        if to_state not in ALLOWED_TRANSITIONS.get(from_state, set()):
            errors.append(
                f"workflow.transition_history[{index}]: illegal transition "
                f"{from_state!r} -> {to_state!r}"
            )
    for index in range(1, len(history)):
        if history[index]["from_state"] != history[index - 1]["to_state"]:
            errors.append(
                f"workflow.transition_history[{index}].from_state does not continue the prior transition"
            )
    if history[-1]["to_state"] != instance["workflow"]["state"]:
        errors.append("workflow.state must equal the final transition_history.to_state")

    conditions = set(instance["workflow"]["conditions"])
    reasons = set(instance["human_checkpoint"]["reason_codes"])
    risk_level = instance["input"]["risk_level"]
    readiness = instance["consensus_readiness"]

    if risk_level in {"HIGH", "CRITICAL"} and "HIGH_RISK" not in conditions:
        errors.append("workflow.conditions must include HIGH_RISK for high or critical risk")
    if risk_level not in {"HIGH", "CRITICAL"} and "HIGH_RISK" in conditions:
        errors.append("workflow.conditions cannot include HIGH_RISK for low or medium risk")
    if (
        readiness["status"] != "NOT_ASSESSED"
        and readiness["confidence"] < LOW_CONFIDENCE_THRESHOLD
        and "LOW_CONFIDENCE" not in conditions
    ):
        errors.append("workflow.conditions must include LOW_CONFIDENCE below 0.70")
    if (
        readiness["status"] != "NOT_ASSESSED"
        and readiness["confidence"] >= LOW_CONFIDENCE_THRESHOLD
        and "LOW_CONFIDENCE" in conditions
    ):
        errors.append("workflow.conditions cannot include LOW_CONFIDENCE at or above 0.70")
    has_missing_evidence = any(
        gap["blocking"] and gap["status"] in {"OPEN", "REQUESTED"}
        for gap in knowledge["evidence_gaps"]
    )
    if has_missing_evidence and "MISSING_EVIDENCE" not in conditions:
        errors.append("workflow.conditions must include MISSING_EVIDENCE for an open blocking gap")
    if not has_missing_evidence and "MISSING_EVIDENCE" in conditions:
        errors.append("workflow.conditions cannot include MISSING_EVIDENCE without an open blocking gap")
    has_unclear_authority = any(
        role["authority_status"] == "UNCLEAR" for role in instance["stakeholders"]
    )
    if has_unclear_authority:
        if "AUTHORITY_UNCLEAR" not in conditions:
            errors.append("workflow.conditions must include AUTHORITY_UNCLEAR")
    elif "AUTHORITY_UNCLEAR" in conditions:
        errors.append("workflow.conditions cannot include AUTHORITY_UNCLEAR when authority is clear")
    has_uncertain_required_role = any(
        role["required"] and role["participation_status"] == "UNCERTAIN"
        for role in instance["stakeholders"]
    )
    if has_uncertain_required_role:
        if "REQUIRED_ROLE_UNCERTAIN" not in conditions:
            errors.append("workflow.conditions must include REQUIRED_ROLE_UNCERTAIN")
    elif "REQUIRED_ROLE_UNCERTAIN" in conditions:
        errors.append(
            "workflow.conditions cannot include REQUIRED_ROLE_UNCERTAIN when required roles are confirmed"
        )

    has_unresolved_conflict = any(
        conflict["blocking"] and conflict["status"] != "RESOLVED_ASYNC"
        for conflict in instance["conflicts"]
    )
    if has_unresolved_conflict and "UNRESOLVED_CONFLICT" not in conditions:
        errors.append("workflow.conditions must include UNRESOLVED_CONFLICT")
    if not has_unresolved_conflict and "UNRESOLVED_CONFLICT" in conditions:
        errors.append("workflow.conditions cannot include UNRESOLVED_CONFLICT without a blocker")

    recommendation = instance["meeting_gate"]["recommendation"]
    if has_missing_evidence and recommendation in {"NO_MEETING", "MEETING"}:
        errors.append(
            "an open blocking evidence gap must remain unevaluated or escalate to a human"
        )
    if has_unresolved_conflict and recommendation == "NO_MEETING":
        errors.append("NO_MEETING is invalid while a blocking conflict is unresolved")
    if recommendation == "ESCALATE_TO_HUMAN" and "HUMAN_ESCALATION" not in conditions:
        errors.append("ESCALATE_TO_HUMAN requires workflow condition HUMAN_ESCALATION")
    if "HUMAN_ESCALATION" in conditions and recommendation != "ESCALATE_TO_HUMAN":
        errors.append("HUMAN_ESCALATION requires meeting recommendation ESCALATE_TO_HUMAN")
    if instance["workflow"]["state"] == "COMPLETED_OVERRIDDEN":
        if "HUMAN_OVERRIDE" not in conditions:
            errors.append("COMPLETED_OVERRIDDEN requires workflow condition HUMAN_OVERRIDE")
    elif "HUMAN_OVERRIDE" in conditions:
        errors.append("HUMAN_OVERRIDE is only valid with COMPLETED_OVERRIDDEN")
    if instance["workflow"]["state"] == "FAILED":
        if "FAILURE" not in conditions:
            errors.append("FAILED requires workflow condition FAILURE")
    elif "FAILURE" in conditions:
        errors.append("FAILURE is only valid with FAILED")

    abnormal_conditions = conditions - {"NORMAL"}
    if "NORMAL" in conditions and abnormal_conditions:
        errors.append("NORMAL cannot be combined with abnormal workflow conditions")

    condition_reason_pairs = {
        "HIGH_RISK": "HIGH_RISK",
        "LOW_CONFIDENCE": "LOW_CONFIDENCE",
        "AUTHORITY_UNCLEAR": "AUTHORITY_UNCLEAR",
        "REQUIRED_ROLE_UNCERTAIN": "REQUIRED_ROLE_UNCERTAIN",
        "FAILURE": "PROCESSING_FAILURE",
    }
    for condition, reason in condition_reason_pairs.items():
        if condition in conditions and reason not in reasons:
            errors.append(f"human_checkpoint.reason_codes must include {reason}")

    return errors


def validate_instance(instance: dict[str, Any], schema: dict[str, Any]) -> list[str]:
    """Return all schema and semantic errors for one Decision Object."""
    errors = schema_errors(instance, schema)
    if not errors:
        errors.extend(semantic_errors(instance))
    return errors


def validate_paths(paths: Iterable[Path], schema_path: Path = DEFAULT_SCHEMA) -> int:
    """Validate paths and print a concise report. Return a process exit code."""
    schema = load_json(schema_path)
    Draft202012Validator.check_schema(schema)
    checked = 0
    failures = 0

    for path in paths:
        checked += 1
        try:
            instance = load_json(path)
            errors = validate_instance(instance, schema)
        except (OSError, json.JSONDecodeError, ValueError) as error:
            errors = [str(error)]

        if errors:
            failures += 1
            print(f"INVALID {path}")
            for error in errors:
                print(f"- {error}")
        else:
            print(f"VALID {path}")

    if checked == 0:
        print("No Decision Object files were selected.")
        return 2
    if failures:
        print(f"Validation failed: {failures} of {checked} file(s) invalid.")
        return 1
    print(f"Validation passed: {checked} file(s) valid.")
    return 0


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "paths",
        nargs="*",
        type=Path,
        help="Decision Object JSON files; defaults to examples/decision-objects/*.json",
    )
    parser.add_argument(
        "--schema",
        type=Path,
        default=DEFAULT_SCHEMA,
        help="JSON Schema path",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    paths = args.paths or sorted(DEFAULT_EXAMPLES.glob("*.json"))
    return validate_paths(paths, args.schema)


if __name__ == "__main__":
    raise SystemExit(main())
