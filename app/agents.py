"""Deterministic A01-A12 baseline used by the repeatable local demo."""

from __future__ import annotations

import math

from copy import deepcopy
from datetime import date
import re
from typing import Any


MONTHS = {
    "january": 1, "february": 2, "march": 3, "april": 4,
    "may": 5, "june": 6, "july": 7, "august": 8,
    "september": 9, "october": 10, "november": 11, "december": 12,
}
NUMBER_WORDS = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14,
    "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18,
    "nineteen": 19, "twenty": 20, "thirty": 30, "forty": 40,
    "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80,
    "ninety": 90,
}
_ONES_PATTERN = (
    "one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|"
    "thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen"
)
_TENS_PATTERN = "twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety"
_NUMBER_PATTERN = (
    rf"\d+(?:\.\d+)?|(?:{_TENS_PATTERN})(?:[-\s]+(?:one|two|three|four|five|six|seven|eight|nine))?|"
    rf"{_ONES_PATTERN}"
)


def _format_hours(hours: float) -> str:
    return str(int(hours)) if hours.is_integer() else str(hours)


def _parse_number(value: str) -> float:
    if re.fullmatch(r"\d+(?:\.\d+)?", value):
        return float(value)
    parts = re.split(r"[-\s]+", value)
    return float(sum(NUMBER_WORDS[part] for part in parts))


def _hour_values(pattern: str, text: str) -> list[float]:
    return [_parse_number(value) for value in re.findall(pattern, text)]


def _resource_numbers(statements: list[str]) -> dict[str, Any] | None:
    """Derive resource quantities from submitted source statements."""

    demand_parts: list[float] = []
    aggregate_demands: list[float] = []
    project_demands: dict[str, float] = {}
    capacity: float | None = None
    movable_early: float | None = None
    early_capacity: float | None = None
    movable_early_date: tuple[int | None, int, int] | None = None
    early_capacity_date: tuple[int | None, int, int] | None = None
    delivery_window: tuple[tuple[int, int, int], tuple[int, int, int]] | None = None
    regulatory_deadline: tuple[int, int, int] | None = None
    approval_deadline: tuple[int | None, int, int] | None = None
    has_resource_signal = False
    for statement in statements:
        text = statement.lower()
        if "capacity" in text or "hours" in text or "hour" in text:
            has_resource_signal = True
        request_matches = _hour_values(
            rf"\brequest(?:s|ed)?\s+({_NUMBER_PATTERN})(?:[-\s]+hours?)",
            text,
        )
        if request_matches:
            if " and " in text[:text.find("request") + 1] or "total" in text:
                aggregate_demands.extend(request_matches)
            else:
                demand_parts.extend(request_matches)
                project_match = re.search(r"\bproject\s+(orbit|lantern)\b", text)
                if project_match and len(request_matches) == 1:
                    project_demands[project_match.group(1).upper()] = request_matches[0]
        if capacity is None and "allocatable" in text:
            matches = _hour_values(
                rf"\b({_NUMBER_PATTERN})(?:[-\s]+allocatable\s+hours?)",
                text,
            )
            if not matches:
                matches = _hour_values(
                    rf"\bhas\s+({_NUMBER_PATTERN})(?:[-\s]+hours?)\b[^.]*\ballocatable\b",
                    text,
                )
            if matches:
                capacity = matches[0]
        if movable_early is None and "can move" in text:
            matches = _hour_values(
                rf"\b({_NUMBER_PATTERN})\s+of\s+the\s+requested\s+hours\s+can\s+move\b",
                text,
            )
            if matches:
                movable_early = matches[0]
            date_match = re.search(
                r"\bcan\s+move\s+to\s+(\d{1,2})\s+([a-z]+)(?:\s+(\d{4}))?",
                text,
            )
            if date_match and date_match.group(2) in MONTHS:
                movable_early_date = (
                    int(date_match.group(3)) if date_match.group(3) else None,
                    MONTHS[date_match.group(2)],
                    int(date_match.group(1)),
                )
        if early_capacity is None and "additional" in text and "available" in text:
            matches = _hour_values(
                rf"\badditional\s+({_NUMBER_PATTERN})(?:[-\s]+hour)\s+(?:block|slot)\b",
                text,
            )
            if matches:
                early_capacity = matches[0]
            date_match = re.search(
                r"\bavailable\s+on\s+(\d{1,2})\s+([a-z]+)(?:\s+(\d{4}))?",
                text,
            )
            if date_match and date_match.group(2) in MONTHS:
                early_capacity_date = (
                    int(date_match.group(3)) if date_match.group(3) else None,
                    MONTHS[date_match.group(2)],
                    int(date_match.group(1)),
                )
        if delivery_window is None:
            window_match = re.search(
                r"\bduring\s+(\d{1,2})\s*[-–]\s*(\d{1,2})\s+([a-z]+)\s+(\d{4})",
                text,
            )
            if window_match and window_match.group(3) in MONTHS:
                month = MONTHS[window_match.group(3)]
                year = int(window_match.group(4))
                delivery_window = (
                    (year, month, int(window_match.group(1))),
                    (year, month, int(window_match.group(2))),
                )
        if regulatory_deadline is None:
            deadline_match = re.search(
                r"regulatory\s+submission\s+is\s+due\s+on\s+"
                r"(\d{1,2})\s+([a-z]+)\s+(\d{4})",
                text,
            )
            if deadline_match and deadline_match.group(2) in MONTHS:
                regulatory_deadline = (
                    int(deadline_match.group(3)),
                    MONTHS[deadline_match.group(2)],
                    int(deadline_match.group(1)),
                )
        if approval_deadline is None:
            approval_match = re.search(
                r"assets?\s+(?:are\s+)?approved\s+by\s+"
                r"(\d{1,2})\s+([a-z]+)(?:\s+(\d{4}))?",
                text,
            )
            if approval_match and approval_match.group(2) in MONTHS:
                approval_deadline = (
                    int(approval_match.group(3)) if approval_match.group(3) else None,
                    MONTHS[approval_match.group(2)],
                    int(approval_match.group(1)),
                )
    demand_values = demand_parts + aggregate_demands
    demand = (
        sum(demand_parts)
        if len(demand_parts) >= 2
        else max(demand_values) if demand_values else None
    )
    if not has_resource_signal:
        return None
    status = "UNKNOWN"
    if demand is not None and capacity is not None:
        status = "CONFLICT" if demand > capacity else "NO_CONFLICT"
    return {
        "status": status,
        "demand": demand,
        "project_demands": project_demands,
        "capacity": capacity,
        "shortfall": demand - capacity if demand is not None and capacity is not None and demand > capacity else None,
        "movable_early": movable_early,
        "early_capacity": early_capacity,
        "movable_early_date": movable_early_date,
        "early_capacity_date": early_capacity_date,
        "delivery_window": delivery_window,
        "regulatory_deadline": regulatory_deadline,
        "approval_deadline": approval_deadline,
    }


def _valid_early_slot(resource_numbers: dict[str, Any]) -> bool:
    movable_date = resource_numbers["movable_early_date"]
    slot_date = resource_numbers["early_capacity_date"]
    delivery_window = resource_numbers["delivery_window"]
    if not movable_date or not slot_date or not delivery_window:
        return False
    context_year = delivery_window[0][0]
    normalized_movable = (movable_date[0] or context_year, *movable_date[1:])
    normalized_slot = (slot_date[0] or context_year, *slot_date[1:])
    return (
        normalized_movable == normalized_slot
        and normalized_slot < tuple(delivery_window[0])
    )


def _context_year(resource_numbers: dict[str, Any] | None) -> int | None:
    window = resource_numbers.get("delivery_window") if resource_numbers else None
    return window[0][0] if window else None


def _source_date(match: re.Match[str], fallback_year: int | None) -> date | None:
    month_name = match.group(2)
    year = int(match.group(3)) if match.group(3) else fallback_year
    if month_name not in MONTHS or year is None:
        return None
    try:
        return date(year, MONTHS[month_name], int(match.group(1)))
    except ValueError:
        return None


def _approval_deadline(statements: list[str], context_year: int | None) -> date | None:
    for statement in statements:
        match = re.search(
            r"assets?\s+(?:are\s+)?approved\s+by\s+(\d{1,2})\s+([a-z]+)(?:\s+(\d{4}))?",
            statement.lower(),
        )
        if match:
            return _source_date(match, context_year)
    return None


def _timely_asset_approval(response_data: dict[str, Any], deadline: date | None) -> bool:
    if (
        not deadline
        or response_data.get("kind") != "ASSET_APPROVAL"
        or response_data.get("status") != "CONFIRMED"
    ):
        return False
    try:
        approved_on = date.fromisoformat(response_data["approved_on"])
    except (KeyError, TypeError, ValueError):
        return False
    return approved_on <= deadline


def _date_window(value: Any) -> tuple[date, date] | None:
    if not isinstance(value, dict):
        return None
    try:
        start = date.fromisoformat(value["start"])
        end = date.fromisoformat(value["end"])
    except (KeyError, TypeError, ValueError):
        return None
    return (start, end) if start <= end else None


def _feasible_allocation(
    response_data: dict[str, Any],
    shortfall: float,
    resource_numbers: dict[str, Any],
    asset_response: dict[str, Any],
) -> bool:
    project_id = response_data.get("project_id")
    if (
        response_data.get("kind") != "ALLOCATION"
        or response_data.get("status") != "CONFIRMED"
        or response_data.get("action") not in {"MOVE", "DEFER", "REALLOCATE"}
        or project_id not in {"ORBIT", "LANTERN"}
    ):
        return False
    try:
        hours = float(response_data["hours"])
        target_capacity = float(response_data["target_capacity_hours"])
    except (KeyError, TypeError, ValueError):
        return False
    source_window = _date_window(response_data.get("source_window"))
    target_window = _date_window(response_data.get("target_window"))
    delivery_window = resource_numbers.get("delivery_window")
    if not source_window or not target_window or not delivery_window:
        return False
    confirmed_window = (date(*delivery_window[0]), date(*delivery_window[1]))
    overlaps_target = not (
        target_window[1] < confirmed_window[0]
        or target_window[0] > confirmed_window[1]
    )
    if source_window != confirmed_window or overlaps_target:
        return False
    project_demands = resource_numbers.get("project_demands")
    try:
        project_demand = float(project_demands[project_id])
        total_demand = float(resource_numbers["demand"])
        source_capacity = float(resource_numbers["capacity"])
    except (KeyError, TypeError, ValueError):
        return False
    remaining_demand = total_demand - hours
    if (
        not all(math.isfinite(v) for v in (hours, target_capacity, project_demand, total_demand, source_capacity, shortfall))
        or hours <= 0
        or hours < shortfall
        or hours > project_demand
        or remaining_demand > source_capacity
        or target_capacity < hours
    ):
        return False
    if project_id == "ORBIT" and target_window[0] < confirmed_window[0]:
        movable_hours = resource_numbers.get("movable_early")
        early_capacity = resource_numbers.get("early_capacity")
        if (
            movable_hours is None
            or early_capacity is None
            or hours > movable_hours
            or hours > early_capacity
            or target_capacity > early_capacity
        ):
            return False
        early_date = resource_numbers.get("early_capacity_date")
        context_year = _context_year(resource_numbers)
        normalized_early = (
            date(early_date[0] or context_year, early_date[1], early_date[2])
            if early_date and context_year else None
        )
        movable_date = resource_numbers.get("movable_early_date")
        if movable_date and context_year:
            movable_day = date(
                movable_date[0] or context_year,
                movable_date[1],
                movable_date[2],
            )
        else:
            movable_day = None
        approval_deadline = resource_numbers.get("approval_deadline")
        deadline = (
            date(
                approval_deadline[0] or context_year,
                approval_deadline[1],
                approval_deadline[2],
            )
            if approval_deadline and context_year else None
        )
        if (
            not normalized_early
            or target_window != (normalized_early, normalized_early)
            or movable_day != normalized_early
            or not _valid_early_slot(resource_numbers)
            or not _timely_asset_approval(asset_response, deadline)
        ):
            return False
    if project_id == "LANTERN":
        deadline_value = resource_numbers.get("regulatory_deadline")
        deadline = date(*deadline_value) if deadline_value else None
        if not deadline or target_window[1] > deadline:
            return False
    return True


def _validated_response_data(
    request_id: str,
    supplied: Any,
) -> dict[str, Any] | None:
    if not isinstance(supplied, dict):
        return None
    if request_id == "request.orbit.asset-approval":
        allowed = {"kind", "status", "approved_on"}
        if set(supplied) - allowed or supplied.get("kind") != "ASSET_APPROVAL":
            return None
        status = supplied.get("status")
        if status not in {"CONFIRMED", "REJECTED", "UNKNOWN"}:
            return None
        if status == "CONFIRMED":
            try:
                date.fromisoformat(supplied["approved_on"])
            except (KeyError, TypeError, ValueError):
                return None
        return deepcopy(supplied)
    if request_id == "request.conflict.allocation":
        allowed = {
            "kind", "status", "action", "project_id", "hours",
            "source_window", "target_window", "target_capacity_hours",
        }
        if set(supplied) - allowed or supplied.get("kind") != "ALLOCATION":
            return None
        status = supplied.get("status")
        if status not in {"CONFIRMED", "PROPOSED", "UNKNOWN"}:
            return None
        if status != "CONFIRMED":
            return {"kind": "ALLOCATION", "status": status}
        hours = supplied.get("hours")
        target_capacity = supplied.get("target_capacity_hours")
        if (
            not isinstance(hours, (int, float))
            or isinstance(hours, bool)
            or not isinstance(target_capacity, (int, float))
            or isinstance(target_capacity, bool)
            or not math.isfinite(hours)
            or not math.isfinite(target_capacity)
        ):
            return None
        if (
            supplied.get("action") not in {"MOVE", "DEFER", "REALLOCATE"}
            or supplied.get("project_id") not in {"ORBIT", "LANTERN"}
            or hours <= 0
            or target_capacity < 0
            or not isinstance(supplied.get("source_window"), dict)
            or set(supplied["source_window"]) != {"start", "end"}
            or not isinstance(supplied.get("target_window"), dict)
            or set(supplied["target_window"]) != {"start", "end"}
            or not _date_window(supplied.get("source_window"))
            or not _date_window(supplied.get("target_window"))
        ):
            return None
        return deepcopy(supplied)
    return None


def _normalize_answer(
    request_id: str,
    value: dict[str, Any],
    resource_numbers: dict[str, Any] | None,
) -> dict[str, Any]:
    if "response_data" in value:
        supplied = _validated_response_data(request_id, value["response_data"])
        if supplied is not None:
            return supplied
        kind = (
            "ASSET_APPROVAL"
            if request_id == "request.orbit.asset-approval"
            else "ALLOCATION"
        )
        return {"kind": kind, "status": "UNKNOWN"}
    text = value.get("response", "").lower().strip()
    if request_id != "request.orbit.asset-approval":
        return {"kind": "ALLOCATION", "status": "UNKNOWN"}
    if "?" in text or re.search(
        r"\b(will|would|could|may|might|expected|expect|planned|planning)\b",
        text,
    ):
        return {"kind": "ASSET_APPROVAL", "status": "UNKNOWN"}
    if re.search(r"\b(not|no|pending|unapproved)\b[^.]{0,24}\bapproved\b|\bnot yet\b", text):
        return {"kind": "ASSET_APPROVAL", "status": "REJECTED"}
    match = re.search(
        r"\b(?:approved\s+)?(?:on|by|before)\s+(\d{1,2})\s+([a-z]+)(?:\s+(\d{4}))?",
        text,
    )
    approved_on = _source_date(match, _context_year(resource_numbers)) if match else None
    if "approved" in text and approved_on:
        return {
            "kind": "ASSET_APPROVAL",
            "status": "CONFIRMED",
            "approved_on": approved_on.isoformat(),
        }
    return {"kind": "ASSET_APPROVAL", "status": "UNKNOWN"}


def _normalized_answers(request: dict[str, Any]) -> dict[str, dict[str, Any]]:
    answers: dict[str, dict[str, Any]] = {}
    for artifact in _artifacts(request, "CLARIFICATION"):
        for item in artifact["content"].get("normalized_answers", []):
            answers[item["request_id"]] = deepcopy(item["response_data"])
    return answers


def _artifacts(request: dict[str, Any], artifact_type: str) -> list[dict[str, Any]]:
    return [item for item in request["input_artifacts"] if item["artifact_type"] == artifact_type]


def _view(request: dict[str, Any]) -> dict[str, Any]:
    matches = _artifacts(request, "DECISION_VIEW")
    return matches[-1]["content"] if matches else {}


def _refs(artifact: dict[str, Any]) -> list[dict[str, str]]:
    return deepcopy(artifact.get("evidence_refs", []))


def _update(section: str, value: Any, reason: str, evidence_refs=None) -> dict[str, Any]:
    return {
        "section": section,
        "operation": "REPLACE",
        "value": value,
        "reason": reason,
        "evidence_refs": evidence_refs or [],
    }


class BaseAgent:
    mode = "DETERMINISTIC"
    model_info = None
    input_types: tuple[str, ...] = ()
    decision_sections: tuple[str, ...] = ()
    required_input_types: tuple[str, ...] = ()
    agent_id = ""

    def __call__(self, request: dict[str, Any]) -> dict[str, Any]:
        missing = [
            artifact_type
            for artifact_type in self.required_input_types
            if not _artifacts(request, artifact_type)
        ]
        if missing:
            return self._envelope(
                request,
                "FAILED",
                [],
                [],
                [],
                {
                    "code": "agent.missing-input",
                    "category": "INVALID_INPUT",
                    "message": f"Required input artifacts are missing: {', '.join(missing)}.",
                    "retryable": False,
                },
            )
        try:
            status, updates, outputs, refs = self.process(request)
        except (KeyError, TypeError, ValueError):
            return self._envelope(
                request,
                "FAILED",
                [],
                [],
                [],
                {
                    "code": "agent.invalid-input",
                    "category": "INVALID_INPUT",
                    "message": "Agent input did not match the module contract.",
                    "retryable": False,
                },
            )
        return self._envelope(request, status, updates, outputs, refs, None)

    @staticmethod
    def _envelope(request, status, updates, outputs, refs, error):
        return {
            "document_type": "AGENT_RESPONSE",
            "protocol_version": "1.0.0",
            "message_id": f"msg.{request['call_id']}.{request['attempt']:02d}.response",
            "parent_message_id": request["message_id"],
            "run_id": request["run_id"],
            "call_id": request["call_id"],
            "decision_ref": deepcopy(request["decision_ref"]),
            "agent_id": request["agent_id"],
            "attempt": request["attempt"],
            "created_at": request["created_at"],
            "status": status,
            "candidate_updates": updates,
            "output_artifacts": outputs,
            "evidence_refs": refs,
            "error": error,
        }

    def process(self, request: dict[str, Any]):
        raise NotImplementedError

    def artifact(
        self,
        request: dict[str, Any],
        artifact_type: str,
        content: dict[str, Any],
        refs=None,
    ) -> dict[str, Any]:
        return {
            "artifact_id": f"artifact.{request['call_id']}.{artifact_type.lower()}",
            "artifact_type": artifact_type,
            "content": content,
            "evidence_refs": refs or [],
        }


class ContextIntakeAgent(BaseAgent):
    agent_id = "A01"
    input_types = ("ISSUE_INPUT", "SOURCE_MATERIAL")
    decision_sections = ("issue",)

    def process(self, request):
        issues = _artifacts(request, "ISSUE_INPUT")
        if not issues:
            return "NEEDS_INPUT", [], [], []
        issue = issues[-1]["content"]
        update_value = {
            key: issue[key]
            for key in (
                "summary", "decision_needed", "submitted_at", "desired_by",
                "submitted_by_role_id", "risk_level", "constraints",
            )
        }
        output = self.artifact(
            request,
            "CONTEXT_SUMMARY",
            {
                "title": issue["title"],
                "source_count": len(_artifacts(request, "SOURCE_MATERIAL")),
                "missing_fields": [],
            },
        )
        return "SUCCEEDED", [_update("issue", update_value, "Normalize the submitted issue.")], [output], []


class EvidenceRetrievalAgent(BaseAgent):
    agent_id = "A02"
    input_types = ("SOURCE_MATERIAL", "HUMAN_INPUT", "CLARIFICATION")
    decision_sections = ("evidence_items", "evidence_gaps", "requests")

    def process(self, request):
        evidence = []
        refs = []
        for source_artifact in _artifacts(request, "SOURCE_MATERIAL"):
            source = source_artifact["content"]
            source_id = source["source_id"]
            for excerpt in source.get("excerpts", []):
                quote_span = excerpt["quote_span"]
                reference = {"source_id": source_id, "quote_span": quote_span}
                refs.append(reference)
                evidence.append(
                    {
                        "evidence_id": f"evidence.{source_id[4:]}.{quote_span}",
                        "classification": "VERIFIED_FACT",
                        "statement": excerpt["text"],
                        "source_refs": [f"{source_id}#{quote_span}"],
                    }
                )
        for human in _artifacts(request, "HUMAN_INPUT"):
            for answer in human["content"].get("answers", {}).values():
                if answer.get("evidence_id") and answer.get("statement"):
                    evidence.append(
                        {
                            "evidence_id": answer["evidence_id"],
                            "classification": "TO_CONFIRM" if not answer.get("confirmed") else "VERIFIED_FACT",
                            "statement": answer["statement"],
                            "source_refs": answer.get("source_refs", []),
                        }
                    )
        if not evidence:
            gaps = deepcopy(_view(request).get("evidence_gaps", []))
            return "NEEDS_INPUT", [_update("evidence_gaps", gaps, "No source material was available.")], [], []
        output = self.artifact(request, "EVIDENCE_CANDIDATES", {"items": evidence}, refs)
        return "SUCCEEDED", [_update("evidence_items", evidence, "Retrieve traceable source excerpts.", refs)], [output], refs


class IssueDecompositionAgent(BaseAgent):
    agent_id = "A03"
    input_types = ("ISSUE_INPUT", "EVIDENCE_CANDIDATES")
    decision_sections = ("issue", "requests", "evidence_items")
    required_input_types = ("EVIDENCE_CANDIDATES",)

    def process(self, request):
        view = _view(request)
        issue = deepcopy(view["issue"])
        statements = [item["statement"] for item in view.get("evidence_items", [])]
        resource_facts = _resource_numbers(statements)
        dependencies = []
        if any("if final assets are approved" in text.lower() for text in statements):
            dependencies.append("request.orbit.asset-approval")
        output = self.artifact(
            request,
            "ISSUE_GRAPH",
            {
                "decision": issue["decision_needed"],
                "constraints": issue["constraints"],
                "dependencies": dependencies,
                "resource_facts": resource_facts,
            },
            _refs(_artifacts(request, "EVIDENCE_CANDIDATES")[-1]),
        )
        return "SUCCEEDED", [], [output], []


class StakeholderMappingAgent(BaseAgent):
    agent_id = "A04"
    input_types = ("SOURCE_MATERIAL", "HUMAN_INPUT")
    decision_sections = ("roles", "issue")
    required_input_types = ("SOURCE_MATERIAL",)
    RESPONSIBILITIES = {
        "role.orbit-lead": ["INFORMATION_HOLDER", "AFFECTED_PARTY"],
        "role.lantern-risk-owner": ["INFORMATION_HOLDER", "RISK_OWNER"],
        "role.design-resource-owner": ["INFORMATION_HOLDER", "RESOURCE_OWNER"],
        "role.portfolio-director": ["DECISION_AUTHORITY"],
    }

    def process(self, request):
        confirmations = {}
        for human in _artifacts(request, "HUMAN_INPUT"):
            confirmations.update(human["content"].get("role_confirmations", {}))
        role_ids = []
        for source in _artifacts(request, "SOURCE_MATERIAL"):
            role_id = source["content"]["provided_by_role_id"]
            if role_id not in role_ids:
                role_ids.append(role_id)
        roles = []
        for role_id in role_ids:
            confirmed = confirmations.get(role_id, False)
            responsibilities = self.RESPONSIBILITIES.get(role_id, ["AFFECTED_PARTY"])
            roles.append(
                {
                    "role_id": role_id,
                    "name": role_id.removeprefix("role.").replace("-", " ").title(),
                    "responsibilities": responsibilities,
                    "required": True,
                    "participation": "CONFIRMED" if confirmed else "UNCERTAIN",
                    "authority": "CONFIRMED" if confirmed and "DECISION_AUTHORITY" in responsibilities else ("NONE" if "DECISION_AUTHORITY" not in responsibilities else "UNCLEAR"),
                }
            )
        output = self.artifact(request, "STAKEHOLDER_MAP", {"roles": roles, "uncertainty_preserved": True})
        return "SUCCEEDED", [_update("roles", roles, "Map source providers to explicit decision responsibilities.")], [output], []


class CognitiveProfileAgent(BaseAgent):
    agent_id = "A05"
    input_types = ("STAKEHOLDER_MAP", "SOURCE_MATERIAL")
    decision_sections = ("roles",)
    required_input_types = ("STAKEHOLDER_MAP",)

    def process(self, request):
        roles = _view(request).get("roles", [])
        profiles = [
            {
                "role_id": role["role_id"],
                "known": {"responsibilities": role["responsibilities"]},
                "unknown": ["preferred_format", "domain_familiarity", "accessibility_needs"],
            }
            for role in roles
        ]
        output = self.artifact(request, "COGNITIVE_PROFILE", {"profiles": profiles, "inferences": []})
        return "SUCCEEDED", [], [output], []


class RelevanceRoutingAgent(BaseAgent):
    agent_id = "A06"
    input_types = ("SOURCE_MATERIAL", "ISSUE_GRAPH", "STAKEHOLDER_MAP")
    decision_sections = ("roles", "requests")
    required_input_types = ("STAKEHOLDER_MAP", "ISSUE_GRAPH")

    def process(self, request):
        routes = []
        requests = deepcopy(_view(request).get("requests", []))
        issue_graphs = _artifacts(request, "ISSUE_GRAPH")
        dependencies = issue_graphs[-1]["content"].get("dependencies", []) if issue_graphs else []
        if "request.orbit.asset-approval" in dependencies and not any(
            item["request_id"] == "request.orbit.asset-approval" for item in requests
        ):
            requests.append(
                {
                    "request_id": "request.orbit.asset-approval",
                    "to_role_id": "role.orbit-lead",
                    "type": "EVIDENCE",
                    "question": "Were Orbit final assets approved by 17 September?",
                    "status": "OPEN",
                    "evidence_refs": [],
                }
            )
        sources = _artifacts(request, "SOURCE_MATERIAL")
        for role in _view(request).get("roles", []):
            role_id = role["role_id"]
            own_sources = [
                item for item in sources if item["content"]["provided_by_role_id"] == role_id
            ]
            targeted = [item for item in requests if item["to_role_id"] == role_id]
            facts = [
                {
                    "text": excerpt["text"],
                    "evidence_refs": [
                        {
                            "source_id": source["content"]["source_id"],
                            "quote_span": excerpt["quote_span"],
                        }
                    ],
                }
                for source in own_sources
                for excerpt in source["content"].get("excerpts", [])
            ]
            routes.append(
                {
                    "role_id": role_id,
                    "artifact_ids": [item["artifact_id"] for item in own_sources],
                    "facts": facts,
                    "request_ids": [item["request_id"] for item in targeted],
                    "reason": "Role receives its own source and questions tied to its responsibility.",
                }
            )
        routed_refs = [reference for route in routes for fact in route["facts"] for reference in fact["evidence_refs"]]
        output = self.artifact(request, "ROUTING_PLAN", {"routes": routes, "broadcast": False}, routed_refs)
        return "SUCCEEDED", [_update("requests", requests, "Create only role-targeted clarification requests.")], [output], []


class CognitiveTranslationAgent(BaseAgent):
    agent_id = "A07"
    input_types = ("ROUTING_PLAN", "COGNITIVE_PROFILE")
    decision_sections = ("requests",)
    required_input_types = ("ROUTING_PLAN", "COGNITIVE_PROFILE")

    def process(self, request):
        plans = _artifacts(request, "ROUTING_PLAN")
        routes = plans[-1]["content"]["routes"] if plans else []
        profile_artifacts = _artifacts(request, "COGNITIVE_PROFILE")
        profiles = {
            profile["role_id"]: profile
            for profile in profile_artifacts[-1]["content"]["profiles"]
        } if profile_artifacts else {}
        packets = [
            {
                "role_id": route["role_id"],
                "facts": route["facts"],
                "questions": route["request_ids"],
                "audience_profile": deepcopy(profiles[route["role_id"]]),
                "constraints_preserved": True,
            }
            for route in routes
        ]
        refs = [reference for packet in packets for fact in packet["facts"] for reference in fact["evidence_refs"]]
        output = self.artifact(request, "ROLE_PACKET", {"packets": packets}, refs)
        return "SUCCEEDED", [], [output], refs


class ClarificationAgent(BaseAgent):
    agent_id = "A08"
    input_types = ("HUMAN_INPUT", "ROLE_PACKET", "ISSUE_GRAPH")
    decision_sections = ("requests", "evidence_gaps")
    required_input_types = ("ROLE_PACKET",)

    def process(self, request):
        view = _view(request)
        requests = deepcopy(view.get("requests", []))
        issue_graphs = _artifacts(request, "ISSUE_GRAPH")
        resource_facts = (
            issue_graphs[-1]["content"].get("resource_facts")
            if issue_graphs else None
        )
        answers = {}
        explicit_no_response = set()
        for human in _artifacts(request, "HUMAN_INPUT"):
            answers.update(human["content"].get("answers", {}))
            explicit_no_response.update(human["content"].get("no_response", []))
        changed = []
        normalized_answers = []
        for item in requests:
            if item["status"] == "ANSWERED":
                continue
            if item["request_id"] in answers:
                value = answers[item["request_id"]]
                item["status"] = "ANSWERED"
                item["response"] = value["response"]
                normalized_answers.append({
                    "request_id": item["request_id"],
                    "response_data": _normalize_answer(
                        item["request_id"], value, resource_facts
                    ),
                })
                item["evidence_refs"] = value.get("evidence_refs", [])
                changed.append(item["request_id"])
            elif item["request_id"] in explicit_no_response:
                item["status"] = "NO_RESPONSE"
        open_requests = [item for item in requests if item["status"] != "ANSWERED"]
        output = self.artifact(request, "CLARIFICATION", {
            "answered_request_ids": changed,
            "open_request_ids": [item["request_id"] for item in open_requests],
            "normalized_answers": normalized_answers,
        })
        status = "NEEDS_INPUT" if open_requests else "SUCCEEDED"
        return status, [_update("requests", requests, "Apply explicit human replies; preserve missing replies.")], [output], []


class ConflictDetectionAgent(BaseAgent):
    agent_id = "A09"
    input_types = ("EVIDENCE_CANDIDATES", "ISSUE_GRAPH", "CLARIFICATION", "HUMAN_INPUT")
    decision_sections = ("evidence_items", "requests", "roles", "conflicts")
    required_input_types = ("EVIDENCE_CANDIDATES", "ISSUE_GRAPH")

    def process(self, request):
        view = _view(request)
        evidence = view.get("evidence_items", [])
        statements = " ".join(item["statement"] for item in evidence).lower()
        role_ids = {item["role_id"] for item in view.get("roles", [])}
        conflicts = []
        if "customer-visible" in statements and "p1 by default" in statements:
            conflicts.append(
                {
                    "conflict_id": "conflict.priority-meaning",
                    "type": "MEANING",
                    "summary": "Orbit calls a customer-visible launch P0 while policy classifies it as P1 by default.",
                    "role_ids": [role for role in ("role.orbit-lead", "role.portfolio-director") if role in role_ids],
                    "blocking": False,
                    "status": "OPEN",
                }
            )
        normalized_answers = _normalized_answers(request)
        asset_response = normalized_answers.get("request.orbit.asset-approval", {})
        allocation_response = normalized_answers.get("request.conflict.allocation", {})
        issue_graphs = _artifacts(request, "ISSUE_GRAPH")
        resource_numbers = deepcopy(issue_graphs[-1]["content"].get("resource_facts"))
        if resource_numbers and resource_numbers.get("status") != "NO_CONFLICT":
            demand = resource_numbers["demand"]
            capacity = resource_numbers["capacity"]
            shortfall = resource_numbers["shortfall"]
            shortfall_text = _format_hours(shortfall) if shortfall is not None else "unknown"
            if demand is not None and capacity is not None:
                summary = (
                    f"Confirmed demand ({_format_hours(demand)} hours) exceeds shared "
                    f"design capacity ({_format_hours(capacity)} hours) by {shortfall_text} hours."
                )
            elif demand is not None:
                summary = (
                    f"Confirmed demand ({_format_hours(demand)} hours) cannot be proven "
                    "within shared design capacity because the capacity statement was not parsed."
                )
            elif capacity is not None:
                summary = (
                    "Shared resource demand cannot be proven from the submitted source "
                    "statements because the demand statements were not parsed."
                )
            else:
                summary = "Shared design capacity cannot be proven from the submitted source statements."
            conflict = {
                "conflict_id": "conflict.shared-capacity",
                "type": "RESOURCE",
                "summary": summary,
                "role_ids": [role for role in ("role.orbit-lead", "role.lantern-risk-owner", "role.design-resource-owner", "role.portfolio-director") if role in role_ids],
                "blocking": True,
                "status": "OPEN",
            }
            early_cover = min(
                resource_numbers["movable_early"] or 0,
                resource_numbers["early_capacity"] or 0,
            )
            if (
                shortfall is not None
                and _timely_asset_approval(
                    asset_response,
                    _approval_deadline(
                        [item["statement"] for item in evidence],
                        _context_year(resource_numbers),
                    ),
                )
                and early_cover >= shortfall
                and _valid_early_slot(resource_numbers)
            ):
                conflict.update(
                    status="RESOLVED",
                    resolution=(
                        f"Move {shortfall_text} Orbit hours to the confirmed early slot after "
                        "timely explicit asset approval."
                    ),
                )
            elif shortfall is not None and _feasible_allocation(
                allocation_response,
                shortfall,
                resource_numbers,
                asset_response,
            ):
                allocation_text = next(
                    (item.get("response", "Confirmed resource allocation.") for item in view.get("requests", []) if item["request_id"] == "request.conflict.allocation"),
                    "Confirmed resource allocation.",
                )
                conflict.update(status="RESOLVED", resolution=allocation_text)
            conflicts.append(conflict)
        output = self.artifact(request, "CONFLICT_CANDIDATES", {"conflicts": conflicts})
        return "SUCCEEDED", [_update("conflicts", conflicts, "Detect conflicts from source statements and explicit replies.")], [output], []


class ConflictClassificationAgent(BaseAgent):
    agent_id = "A10"
    input_types = ("CONFLICT_CANDIDATES",)
    decision_sections = ("conflicts", "requests")
    required_input_types = ("CONFLICT_CANDIDATES",)

    def process(self, request):
        view = _view(request)
        conflicts = deepcopy(view.get("conflicts", []))
        requests = deepcopy(view.get("requests", []))
        approval_pending = any(item["request_id"] == "request.orbit.asset-approval"
                               and item["status"] != "ANSWERED" for item in requests)
        # First resolve the approval dependency; a premature allocation question
        # stops A08 before A09 can reevaluate the newly feasible resource path.
        if not approval_pending and any(item["type"] == "RESOURCE" and item["status"] != "RESOLVED" for item in conflicts):
            if not any(item["request_id"] == "request.conflict.allocation" for item in requests):
                requests.append(
                    {
                        "request_id": "request.conflict.allocation",
                        "to_role_id": "role.portfolio-director",
                        "type": "FEEDBACK",
                        "question": "Which allocation should resolve the remaining resource shortfall?",
                        "status": "OPEN",
                        "evidence_refs": [],
                    }
                )
        output = self.artifact(request, "CLASSIFIED_CONFLICTS", {"conflicts": conflicts})
        return "SUCCEEDED", [
            _update("conflicts", conflicts, "Preserve supported V1 conflict classifications."),
            _update("requests", requests, "Request a human trade-off for unresolved resource conflicts."),
        ], [output], []


class ConsensusReadinessAgent(BaseAgent):
    agent_id = "A11"
    input_types = ("CLASSIFIED_CONFLICTS", "CLARIFICATION")
    decision_sections = ("conflicts", "requests", "roles", "evidence_gaps", "issue")
    required_input_types = ("CLASSIFIED_CONFLICTS",)

    def process(self, request):
        view = _view(request)
        blockers = [item["gap_id"] for item in view.get("evidence_gaps", []) if item["blocking"] and item["status"] in {"OPEN", "REQUESTED"}]
        blockers.extend(item["conflict_id"] for item in view.get("conflicts", []) if item["blocking"] and item["status"] != "RESOLVED")
        unanswered = [item["request_id"] for item in view.get("requests", []) if item["status"] != "ANSWERED" and any(role["role_id"] == item["to_role_id"] and role["required"] for role in view.get("roles", []))]
        uncertain = any(role["required"] and (role["participation"] == "UNCERTAIN" or role["authority"] == "UNCLEAR") for role in view.get("roles", []))
        score = 0.69 if blockers or unanswered or uncertain else 0.82
        readiness = {
            "status": "NOT_READY" if blockers or unanswered or uncertain else "READY",
            "score": score,
            "reasons": ["Blocking items, unanswered requests or role uncertainty remain." if blockers or unanswered or uncertain else "Required evidence, roles and blocking conflicts are resolved."],
            "blocker_refs": blockers,
        }
        output = self.artifact(request, "READINESS_ASSESSMENT", readiness)
        return "SUCCEEDED", [_update("readiness", readiness, "Assess readiness from explicit blockers and role state.")], [output], []


class MeetingGatekeeperAgent(BaseAgent):
    agent_id = "A12"
    input_types = ("READINESS_ASSESSMENT", "CLASSIFIED_CONFLICTS", "STAKEHOLDER_MAP")
    decision_sections = ("readiness", "conflicts", "roles", "issue", "workflow")
    required_input_types = ("READINESS_ASSESSMENT",)

    def process(self, request):
        view = _view(request)
        flags = set(view.get("workflow", {}).get("flags", []))
        readiness = view["readiness"]
        if flags & {"HIGH_RISK", "LOW_CONFIDENCE", "AUTHORITY_UNCLEAR", "REQUIRED_ROLE_UNCERTAIN", "MISSING_EVIDENCE"}:
            gate = {
                "recommendation": "HUMAN_REVIEW",
                "reason": "Safety conditions require direct human review.",
                "attendee_role_ids": [],
                "agenda": [],
                "timebox_minutes": 0,
                "is_final_decision": False,
            }
        elif any(item["blocking"] and item["status"] != "RESOLVED" for item in view.get("conflicts", [])):
            attendees = [role["role_id"] for role in view.get("roles", []) if role["required"] and role["participation"] == "CONFIRMED"]
            gate = {
                "recommendation": "MEETING",
                "reason": "A blocking resource trade-off remains.",
                "attendee_role_ids": attendees,
                "agenda": ["Resolve the remaining shared-capacity allocation."],
                "timebox_minutes": 30,
                "is_final_decision": False,
            }
        elif readiness["status"] == "READY":
            gate = {
                "recommendation": "NO_MEETING",
                "reason": "The blocking resource conflict was resolved asynchronously.",
                "attendee_role_ids": [],
                "agenda": [],
                "timebox_minutes": 0,
                "is_final_decision": False,
            }
        else:
            gate = {
                "recommendation": "HUMAN_REVIEW",
                "reason": "The run is not ready for a safe meeting recommendation.",
                "attendee_role_ids": [],
                "agenda": [],
                "timebox_minutes": 0,
                "is_final_decision": False,
            }
        output = self.artifact(request, "GATE_RECOMMENDATION", gate)
        return "SUCCEEDED", [_update("meeting_gate", gate, "Apply the Meeting Gate safety rules.")], [output], []


def default_agents() -> dict[str, BaseAgent]:
    agents = [
        ContextIntakeAgent(), EvidenceRetrievalAgent(), IssueDecompositionAgent(),
        StakeholderMappingAgent(), CognitiveProfileAgent(), RelevanceRoutingAgent(),
        CognitiveTranslationAgent(), ClarificationAgent(), ConflictDetectionAgent(),
        ConflictClassificationAgent(), ConsensusReadinessAgent(), MeetingGatekeeperAgent(),
    ]
    return {agent.agent_id: agent for agent in agents}
