"""Run the T-005 decision-preparation demo from the command line."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from app.agents import default_agents
from app.model_agent import OpenAIEnvelopeAgent
from app.orchestrator import DEFAULT_PLAN, Orchestrator, OrchestratorConfig, build_initial_decision
from app.store import JsonRunStore


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PACKAGE = ROOT / "examples" / "synthetic-inputs" / "shared-design-capacity" / "package.json"
DEFAULT_STORE = ROOT / ".nexus-runs"
ROLE_IDS = (
    "role.orbit-lead",
    "role.lantern-risk-owner",
    "role.design-resource-owner",
    "role.portfolio-director",
)


def load_demo_inputs(package_path: Path, roles_confirmed: bool) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    package = _load_json(package_path)
    issue = {
        "decision_id": "decision.shared-design-capacity",
        "title": package["title"],
        "summary": package["scenario"],
        "decision_needed": package["decision_needed"],
        "submitted_at": "2026-09-14T02:00:00Z",
        "desired_by": package["desired_by"],
        "submitted_by_role_id": "role.portfolio-director",
        "submitted_by_name": "Portfolio Director",
        "risk_level": "MEDIUM",
        "constraints": ["Preserve the regulatory deadline.", "Do not infer approval from silence."],
    }
    artifacts = [
        {"artifact_id": "artifact.issue.input", "artifact_type": "ISSUE_INPUT", "content": issue, "evidence_refs": []}
    ]
    for entry in package["sources"]:
        source = _load_json(package_path.parent / entry["path"])
        artifacts.append(
            {
                "artifact_id": f"artifact.source.{source['source_id'][4:]}",
                "artifact_type": "SOURCE_MATERIAL",
                "content": source,
                "evidence_refs": [
                    {"source_id": source["source_id"], "quote_span": excerpt["quote_span"]}
                    for excerpt in source["excerpts"]
                ],
            }
        )
    artifacts.append(
        human_input(
            "role-confirmations",
            role_confirmations={role_id: roles_confirmed for role_id in ROLE_IDS},
        )
    )
    return build_initial_decision(issue), artifacts


def human_input(identifier: str, *, answers=None, role_confirmations=None) -> dict[str, Any]:
    return {
        "artifact_id": f"artifact.human.{identifier}",
        "artifact_type": "HUMAN_INPUT",
        "content": {
            "answers": answers or {},
            "role_confirmations": role_confirmations or {},
        },
        "evidence_refs": [],
    }


def configured_orchestrator(args) -> Orchestrator:
    if getattr(args, "semantic", False):
        from app.model_budget import DeepSeekClient
        from app.semantic_agents import semantic_agents
        return Orchestrator(semantic_agents(DeepSeekClient(args.store / "budget.json", timeout=args.timeout_seconds)),
                            JsonRunStore(args.store), OrchestratorConfig(
                                max_attempts=1, timeout_seconds=args.timeout_seconds + 5,
                                max_clarification_rounds=8))
    handlers = default_agents()
    for agent_id in args.model_agent or []:
        baseline = handlers[agent_id]
        handlers[agent_id] = OpenAIEnvelopeAgent(
            agent_id,
            baseline.input_types,
            baseline.decision_sections,
            timeout_seconds=args.timeout_seconds,
        )
    return Orchestrator(
        handlers,
        JsonRunStore(args.store),
        OrchestratorConfig(
            max_attempts=args.max_attempts,
            timeout_seconds=args.timeout_seconds,
            max_clarification_rounds=args.max_clarification_rounds,
        ),
    )


def result_summary(result: dict[str, Any]) -> dict[str, Any]:
    decision = result["decision"]
    return {
        "run_id": result["run_record"]["run_id"],
        "run_status": result["run_record"]["status"],
        "stage": decision["workflow"]["stage"],
        "flags": decision["workflow"]["flags"],
        "open_requests": [
            item["request_id"] for item in decision["requests"] if item["status"] != "ANSWERED"
        ],
        "gate": decision["meeting_gate"]["recommendation"],
        "human_review": decision["human_review"]["status"],
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--store", type=Path, default=DEFAULT_STORE)
    parser.add_argument("--semantic", action="store_true", help="All twelve model-backed Agents with a shared cost ledger")
    parser.add_argument("--model-agent", action="append", choices=list(DEFAULT_PLAN), default=[])
    parser.add_argument("--max-attempts", type=int, default=2)
    parser.add_argument("--timeout-seconds", type=float, default=20.0)
    parser.add_argument("--max-clarification-rounds", type=int, default=4)
    commands = parser.add_subparsers(dest="command", required=True)

    start = commands.add_parser("start")
    start.add_argument("--package", type=Path, default=DEFAULT_PACKAGE)
    start.add_argument("--confirm-roles", action="store_true")

    answer = commands.add_parser("answer")
    answer.add_argument("run_id")
    answer.add_argument("request_id")
    answer.add_argument("response")
    answer.add_argument(
        "--response-data",
        type=Path,
        help="JSON file containing a structured approval or allocation response.",
    )

    review = commands.add_parser("review")
    review.add_argument("run_id")
    review.add_argument("--actor-role-id", required=True)
    review.add_argument("--action", choices=["CONFIRM", "OVERRIDE"], required=True)
    review.add_argument("--reason", required=True)
    review.add_argument("--selected-outcome", choices=["NO_MEETING", "MEETING", "DEFER", "REJECT_PROCESS"])

    show = commands.add_parser("show")
    show.add_argument("run_id")

    recompute = commands.add_parser("recompute")
    recompute.add_argument("run_id")
    recompute.add_argument("--confirm-roles", action="store_true")

    args = parser.parse_args(argv)
    orchestrator = configured_orchestrator(args)
    if args.command == "start":
        decision, artifacts = load_demo_inputs(args.package, args.confirm_roles)
        plan = ("A01", "A02", "A03", "A04", "A05", "A06", "A07", "A09", "A10", "A08", "A11", "A12") if args.semantic else DEFAULT_PLAN
        result = orchestrator.start(decision, artifacts, plan=plan)
    elif args.command == "answer":
        answer_value = {"response": args.response, "evidence_refs": []}
        if args.response_data:
            answer_value["response_data"] = _load_json(args.response_data)
        artifact = human_input(
            f"answer.{args.request_id}",
            answers={args.request_id: answer_value},
        )
        plan = (
            ("A08", "A02", "A09", "A10", "A08", "A11", "A12")
            if args.request_id == "request.orbit.asset-approval"
            else ("A08", "A09", "A10", "A11", "A12")
        )
        if args.semantic:
            plan = ("A08", "A02", "A03", "A04", "A05", "A06", "A07", "A09", "A10", "A08", "A11", "A12")
        result = orchestrator.resume(args.run_id, [artifact], plan)
    elif args.command == "review":
        result = orchestrator.human_action(
            args.run_id,
            args.actor_role_id,
            args.action,
            args.reason,
            args.selected_outcome,
        )
    elif args.command == "recompute":
        correction = human_input(
            "role-correction",
            role_confirmations={role_id: args.confirm_roles for role_id in ROLE_IDS},
        )
        result = orchestrator.recompute(args.run_id, [correction])
    else:
        record = orchestrator.store.load_run(args.run_id)
        decision = orchestrator.store.load_snapshot(args.run_id, record["decision_snapshot_ids"][-1])
        result = {"run_record": record, "decision": decision}
    print(json.dumps(result_summary(result), indent=2, ensure_ascii=False))
    return 0


def _load_json(path: Path) -> dict[str, Any]:
    with path.open(encoding="utf-8") as handle:
        value = json.load(handle)
    if not isinstance(value, dict):
        raise ValueError(f"{path}: expected a JSON object")
    return value


if __name__ == "__main__":
    raise SystemExit(main())
