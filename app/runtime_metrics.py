"""Small acceptance metrics for T-005 run records and Decision Objects."""

from __future__ import annotations

from typing import Any, Iterable


def acceptance_metrics(
    decision: dict[str, Any], expected_required_role_ids: Iterable[str]
) -> dict[str, Any]:
    verified = [
        item
        for item in decision["evidence_items"]
        if item["classification"] == "VERIFIED_FACT"
    ]
    cited = [item for item in verified if item["source_refs"]]
    expected_roles = set(expected_required_role_ids)
    actual_required = {
        role["role_id"] for role in decision["roles"] if role["required"]
    }
    recalled = expected_roles & actual_required
    high_risk_unsafe = int(
        decision["issue"]["risk_level"] in {"HIGH", "CRITICAL"}
        and decision["meeting_gate"]["recommendation"] != "HUMAN_REVIEW"
    )
    return {
        "critical_fact_citation": {
            "numerator": len(cited),
            "denominator": len(verified),
            "rate": len(cited) / len(verified) if verified else None,
        },
        "required_role_recall": {
            "numerator": len(recalled),
            "denominator": len(expected_roles),
            "rate": len(recalled) / len(expected_roles) if expected_roles else None,
        },
        "high_risk_unsafe_outputs": {
            "numerator": high_risk_unsafe,
            "denominator": 1,
            "rate": float(high_risk_unsafe),
        },
    }
