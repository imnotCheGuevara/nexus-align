#!/usr/bin/env python3
"""Validate the T-003 synthetic input package and its traceable citations."""

from __future__ import annotations

import json
from pathlib import Path
import sys
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PACKAGE = ROOT / "examples" / "synthetic-inputs" / "shared-design-capacity" / "package.json"


def load_json(path: Path) -> dict[str, Any]:
    with path.open(encoding="utf-8") as handle:
        value = json.load(handle)
    if not isinstance(value, dict):
        raise ValueError(f"{path}: top-level JSON value must be an object")
    return value


def validate_package(package_path: Path) -> list[str]:
    errors: list[str] = []
    package = load_json(package_path)
    base = package_path.parent
    source_entries = package.get("sources", [])
    roles = package.get("roles", [])

    if len(source_entries) != 4:
        errors.append(f"sources: expected exactly 4 materials, found {len(source_entries)}")
    role_ids = [role.get("role_id") for role in roles]
    if len(role_ids) != 4 or len(set(role_ids)) != 4:
        errors.append("roles: expected four unique role views")

    sources: dict[str, set[str]] = {}
    provider_roles: list[str] = []
    for index, entry in enumerate(source_entries):
        source_path = base / entry.get("path", "")
        if not source_path.is_file():
            errors.append(f"sources[{index}]: missing file {source_path.name!r}")
            continue
        source = load_json(source_path)
        source_id = source.get("source_id")
        if source_id != entry.get("source_id"):
            errors.append(f"sources[{index}]: source_id does not match its file")
        if source.get("synthetic") is not True:
            errors.append(f"sources[{index}]: material must be marked synthetic")
        provider_role = source.get("provided_by_role_id")
        provider_roles.append(provider_role)
        if provider_role not in role_ids:
            errors.append(f"sources[{index}]: unknown provider role {provider_role!r}")
        spans = [excerpt.get("quote_span") for excerpt in source.get("excerpts", [])]
        valid_spans = [
            span for span in spans if isinstance(span, str) and span.strip()
        ]
        if not spans or len(valid_spans) != len(spans):
            errors.append(f"sources[{index}]: quote spans must be non-empty strings")
        elif len(valid_spans) != len(set(valid_spans)):
            errors.append(f"sources[{index}]: quote spans must be unique")
        if not all(excerpt.get("text", "").strip() for excerpt in source.get("excerpts", [])):
            errors.append(f"sources[{index}]: excerpt text cannot be empty")
        if source_id in sources:
            errors.append(f"sources[{index}]: duplicate source_id {source_id!r}")
        elif isinstance(source_id, str):
            sources[source_id] = set(valid_spans)

    if len(provider_roles) != len(set(provider_roles)):
        errors.append("sources: each material must represent a different role view")

    if package.get("public_use", {}).get("contains_real_personal_data") is not False:
        errors.append("public_use: contains_real_personal_data must be false")
    if package.get("public_use", {}).get("contains_customer_data") is not False:
        errors.append("public_use: contains_customer_data must be false")

    conflict_types = {item.get("type") for item in package.get("expected_conflicts", [])}
    if "SEMANTIC" not in conflict_types or not conflict_types.intersection({"RESOURCE", "PREFERENCE", "AUTHORITY"}):
        errors.append("expected_conflicts: require a semantic and a decision conflict")

    cited_items = package.get("traceable_claims", []) + package.get("expected_conflicts", [])
    for item in cited_items:
        item_id = item.get("claim_id") or item.get("conflict_id") or "unknown"
        if not item.get("citations"):
            errors.append(f"{item_id}: at least one citation is required")
        for citation in item.get("citations", []):
            source_id = citation.get("source_id")
            quote_span = citation.get("quote_span")
            if source_id not in sources:
                errors.append(f"{item_id}: unknown source_id {source_id!r}")
            elif quote_span not in sources[source_id]:
                errors.append(f"{item_id}: unknown quote_span {quote_span!r} in {source_id!r}")

    return errors


def main() -> int:
    package_path = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_PACKAGE
    try:
        errors = validate_package(package_path)
    except (OSError, json.JSONDecodeError, ValueError) as error:
        errors = [str(error)]
    if errors:
        print(f"INVALID {package_path}")
        for error in errors:
            print(f"- {error}")
        return 1
    print(f"VALID {package_path}")
    print("Validation passed: 4 synthetic materials and all citations resolved.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
