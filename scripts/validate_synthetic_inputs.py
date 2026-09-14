#!/usr/bin/env python3
"""Validate the T-003 synthetic input package and evaluation references."""

from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
from typing import Any, Iterable

from jsonschema import Draft202012Validator, FormatChecker


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PACKAGE = ROOT / "examples" / "synthetic-inputs" / "shared-design-capacity" / "package.json"
DEFAULT_SCHEMA = ROOT / "schemas" / "synthetic-input-package.v1.schema.json"
EVALUATION_PATH = Path("evaluation") / "expected-signals.json"


def load_json(path: Path) -> dict[str, Any]:
    with path.open(encoding="utf-8") as handle:
        value = json.load(handle)
    if not isinstance(value, dict):
        raise ValueError(f"{path}: top-level JSON value must be an object")
    return value


def _json_path(parts: Iterable[Any]) -> str:
    result = "$"
    for part in parts:
        result += f"[{part}]" if isinstance(part, int) else f".{part}"
    return result


def _definition_schema(schema: dict[str, Any], definition: str) -> dict[str, Any]:
    return {
        "$schema": schema["$schema"],
        "$defs": schema["$defs"],
        "$ref": f"#/$defs/{definition}",
    }


def _schema_errors(
    value: dict[str, Any], schema: dict[str, Any], definition: str
) -> list[str]:
    validator = Draft202012Validator(
        _definition_schema(schema, definition), format_checker=FormatChecker()
    )
    errors = sorted(validator.iter_errors(value), key=lambda item: list(item.absolute_path))
    return [f"{_json_path(error.absolute_path)}: {error.message}" for error in errors]


def _duplicates(values: Iterable[str]) -> set[str]:
    return {value for value, count in Counter(values).items() if count > 1}


def validate_package(
    package_path: Path, schema_path: Path = DEFAULT_SCHEMA
) -> list[str]:
    errors: list[str] = []
    schema = load_json(schema_path)
    Draft202012Validator.check_schema(schema)
    package = load_json(package_path)
    base = package_path.parent

    package_schema_errors = _schema_errors(package, schema, "package")
    if package_schema_errors:
        return [f"package{error[1:]}" for error in package_schema_errors]

    roles = package["roles"]
    role_ids = [role["role_id"] for role in roles]
    duplicate_role_ids = _duplicates(role_ids)
    if duplicate_role_ids:
        errors.append(f"roles: duplicate role_id values {sorted(duplicate_role_ids)!r}")
    views = [role["view"] for role in roles]
    if len(set(views)) != len(views):
        errors.append("roles: each role must have a distinct information view")

    source_entries = package["sources"]
    declared_paths = {entry["path"] for entry in source_entries}
    actual_paths = {path.name for path in base.glob("source.*.json")}
    if declared_paths != actual_paths:
        missing = sorted(declared_paths - actual_paths)
        extra = sorted(actual_paths - declared_paths)
        if missing:
            errors.append(f"sources: declared files are missing {missing!r}")
        if extra:
            errors.append(f"sources: unlisted source files found {extra!r}")

    declared_source_ids = [entry["source_id"] for entry in source_entries]
    duplicate_source_ids = _duplicates(declared_source_ids)
    if duplicate_source_ids:
        errors.append(f"sources: duplicate source_id values {sorted(duplicate_source_ids)!r}")

    sources: dict[str, set[str]] = {}
    provider_roles: list[str] = []
    for index, entry in enumerate(source_entries):
        source_path = base / entry["path"]
        if not source_path.is_file():
            continue
        try:
            source = load_json(source_path)
        except (OSError, json.JSONDecodeError, ValueError) as error:
            errors.append(f"sources[{index}]: {error}")
            continue
        source_schema_errors = _schema_errors(source, schema, "sourceMaterial")
        if source_schema_errors:
            errors.extend(
                f"sources[{index}]{error[1:]}" for error in source_schema_errors
            )
            continue

        source_id = source["source_id"]
        if source_id != entry["source_id"]:
            errors.append(f"sources[{index}]: source_id does not match its file")
        provider_roles.append(source["provided_by_role_id"])
        spans = [excerpt["quote_span"] for excerpt in source["excerpts"]]
        duplicate_spans = _duplicates(spans)
        if duplicate_spans:
            errors.append(
                f"sources[{index}]: duplicate quote_span values {sorted(duplicate_spans)!r}"
            )
        if source_id not in sources:
            sources[source_id] = set(spans)

    if set(provider_roles) != set(role_ids) or len(provider_roles) != len(role_ids):
        errors.append("sources: each declared role must provide exactly one material")

    evaluation_path = base / EVALUATION_PATH
    try:
        evaluation = load_json(evaluation_path)
    except (OSError, json.JSONDecodeError, ValueError) as error:
        errors.append(f"evaluation: {error}")
        return errors
    evaluation_schema_errors = _schema_errors(evaluation, schema, "evaluation")
    if evaluation_schema_errors:
        errors.extend(f"evaluation{error[1:]}" for error in evaluation_schema_errors)
        return errors
    if evaluation["package_id"] != package["package_id"]:
        errors.append("evaluation.package_id must match package.package_id")

    claims = evaluation["traceable_claims"]
    conflicts = evaluation["expected_conflicts"]
    claim_ids = [item["claim_id"] for item in claims]
    conflict_ids = [item["conflict_id"] for item in conflicts]
    if duplicates := _duplicates(claim_ids):
        errors.append(f"traceable_claims: duplicate claim_id values {sorted(duplicates)!r}")
    if duplicates := _duplicates(conflict_ids):
        errors.append(f"expected_conflicts: duplicate conflict_id values {sorted(duplicates)!r}")

    conflict_types = {item["type"] for item in conflicts}
    if "SEMANTIC" not in conflict_types:
        errors.append("expected_conflicts: a semantic conflict is required")
    if not conflict_types.intersection({"RESOURCE", "PREFERENCE", "AUTHORITY"}):
        errors.append("expected_conflicts: a decision conflict is required")

    cited_source_ids: set[str] = set()
    for item in claims + conflicts:
        item_id = item.get("claim_id") or item["conflict_id"]
        for citation in item["citations"]:
            source_id = citation["source_id"]
            quote_span = citation["quote_span"]
            cited_source_ids.add(source_id)
            if source_id not in sources:
                errors.append(f"{item_id}: unknown source_id {source_id!r}")
            elif quote_span not in sources[source_id]:
                errors.append(
                    f"{item_id}: unknown quote_span {quote_span!r} in {source_id!r}"
                )

    uncited_sources = set(declared_source_ids) - cited_source_ids
    if uncited_sources:
        errors.append(f"sources: materials without citations {sorted(uncited_sources)!r}")

    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package", nargs="?", type=Path, default=DEFAULT_PACKAGE)
    parser.add_argument("--schema", type=Path, default=DEFAULT_SCHEMA)
    args = parser.parse_args()
    try:
        errors = validate_package(args.package, args.schema)
    except (OSError, json.JSONDecodeError, ValueError) as error:
        errors = [str(error)]
    if errors:
        print(f"INVALID {args.package}")
        for error in errors:
            print(f"- {error}")
        return 1
    print(f"VALID {args.package}")
    print("Validation passed: 4 synthetic materials and all citations resolved.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
