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
    high_risk = decision["issue"]["risk_level"] in {"HIGH", "CRITICAL"}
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
            "denominator": int(high_risk),
            "rate": float(high_risk_unsafe) if high_risk else None,
        },
    }


def meeting_hours_saved(baseline_meetings, actual_meetings):
    """Sum participant-minutes; None means unobserved, [] means verified no meeting."""
    from math import isfinite

    def hours(meetings):
        total = 0.0
        for meeting in meetings:
            minutes, participants = meeting['minutes'], meeting['participants']
            if (type(participants) is not int or participants < 0
                    or type(minutes) not in (int, float) or not isfinite(minutes) or minutes < 0):
                raise ValueError('Meeting duration and participant count must be finite and nonnegative.')
            total += minutes * participants / 60
        return total

    baseline = hours(baseline_meetings) if baseline_meetings is not None else None
    actual = hours(actual_meetings) if actual_meetings is not None else None
    return None if baseline is None or actual is None else baseline - actual


def decision_latency_seconds(submitted_at, decided_at):
    """Elapsed wall time to a documented valid human decision, never model latency."""
    from datetime import datetime

    def timestamp(value):
        parsed = datetime.fromisoformat(value.replace('Z', '+00:00'))
        if parsed.utcoffset() is None:
            raise ValueError('Decision timestamps must include a timezone.')
        return parsed

    start = timestamp(submitted_at)
    if decided_at is None:
        return None
    elapsed = (timestamp(decided_at) - start).total_seconds()
    if elapsed < 0:
        raise ValueError('A decision cannot precede submission.')
    return elapsed
