"""Bounded, auditable orchestration for Nexus Align Agent modules."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeout
from copy import deepcopy
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import logging
import time
from pathlib import Path
from typing import Any, Callable, Iterable
from uuid import uuid4

from scripts.validate_decision_objects import (
    ALLOWED_TRANSITIONS,
    DEFAULT_SCHEMA,
    _derived_flags,
    load_json,
    validate_instance,
)

from app.runtime_contract import validate_exchange, validate_runtime_document
from app.store import JsonRunStore


LOGGER = logging.getLogger("nexus.orchestrator")
DEFAULT_PLAN = tuple(f"A{index:02d}" for index in range(1, 13))
ROOT = Path(__file__).resolve().parents[1]
IMPLEMENTATION_PATHS = (
    "app/agents.py",
    "app/model_budget.py",
    "app/orchestrator.py",
    "app/runtime_contract.py",
    "app/semantic_agents.py",
    "schemas/agent-runtime.v1.schema.json",
    "schemas/decision-object.v1.schema.json",
    "scripts/validate_decision_objects.py",
)
AGENT_STAGE = {
    "A01": "INTAKE",
    "A02": "EVIDENCE",
    "A03": "EVIDENCE",
    "A04": "ROLES",
    "A05": "ROLES",
    "A06": "ASYNC",
    "A07": "ASYNC",
    "A08": "ASYNC",
    "A09": "CONFLICTS",
    "A10": "CONFLICTS",
    "A11": "READINESS",
    "A12": "GATE",
}
FLAG_TO_REVIEW_REASON = {
    "MISSING_EVIDENCE": "MISSING_EVIDENCE",
    "HIGH_RISK": "HIGH_RISK",
    "LOW_CONFIDENCE": "LOW_CONFIDENCE",
    "AUTHORITY_UNCLEAR": "AUTHORITY_UNCLEAR",
    "REQUIRED_ROLE_UNCERTAIN": "REQUIRED_ROLE_UNCERTAIN",
    "UNRESOLVED_CONFLICT": "UNRESOLVED_CONFLICT",
    "PROCESSING_FAILURE": "PROCESSING_FAILURE",
}


def implementation_fingerprint() -> str:
    """Identify code and contracts whose output may be reused by recovery."""
    digest = hashlib.sha256()
    for relative in IMPLEMENTATION_PATHS:
        digest.update(relative.encode())
        digest.update(b"\0")
        digest.update((ROOT / relative).read_bytes())
        digest.update(b"\0")
    return "sha256:" + digest.hexdigest()


class OrchestrationError(RuntimeError):
    """Raised when a run cannot be started or resumed safely."""


@dataclass(frozen=True)
class OrchestratorConfig:
    max_attempts: int = 2
    timeout_seconds: float = 20.0
    max_clarification_rounds: int = 4
    retry_delay_seconds: float = 0.0

    def __post_init__(self) -> None:
        if self.max_attempts < 1:
            raise ValueError("max_attempts must be at least 1")
        if self.timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be positive")
        if self.max_clarification_rounds < 1:
            raise ValueError("max_clarification_rounds must be at least 1")
        if self.retry_delay_seconds < 0:
            raise ValueError("retry_delay_seconds must be nonnegative")


class Orchestrator:
    def __init__(
        self,
        handlers: dict[str, Callable[[dict[str, Any]], dict[str, Any]]],
        store: JsonRunStore,
        config: OrchestratorConfig | None = None,
        now: Callable[[], datetime] | None = None,
    ) -> None:
        self.handlers = handlers
        self.store = store
        self.config = config or OrchestratorConfig()
        self.now = now or (lambda: datetime.now(timezone.utc))
        self.decision_schema = load_json(DEFAULT_SCHEMA)
        self.implementation_fingerprint = implementation_fingerprint()

    def start(
        self,
        decision: dict[str, Any],
        artifacts: Iterable[dict[str, Any]],
        plan: Iterable[str] = DEFAULT_PLAN,
        run_id: str | None = None,
        supersedes_run_id: str | None = None,
        on_saved: Callable[[str], None] | None = None,
    ) -> dict[str, Any]:
        self._assert_decision(decision)
        run_id = run_id or f"run.{uuid4().hex}"
        snapshot_id = f"snapshot.{run_id}.001"
        decision = deepcopy(decision)
        decision["meta"]["decision_id"] = decision["meta"]["decision_id"]
        record = {
            "document_type": "RUN_RECORD",
            "protocol_version": "1.0.0",
            "implementation_fingerprint": self.implementation_fingerprint,
            "run_id": run_id,
            "decision_id": decision["meta"]["decision_id"],
            "supersedes_run_id": supersedes_run_id,
            "status": "ACTIVE",
            "started_at": self._timestamp(),
            "completed_at": None,
            "calls": [],
            "decision_snapshot_ids": [snapshot_id],
        }
        self.store.save_snapshot(run_id, snapshot_id, decision)
        artifact_pool = self._save_new_artifacts(run_id, [], list(artifacts))
        self._save_record(record)
        if on_saved is not None:
            on_saved(run_id)
        return self._execute(record, decision, artifact_pool, tuple(plan))

    def recompute(
        self,
        run_id: str,
        correction_artifacts: Iterable[dict[str, Any]],
        plan: Iterable[str] = DEFAULT_PLAN,
        *,
        on_saved: Callable[[str], None] | None = None,
    ) -> dict[str, Any]:
        """Start a clean successor run after a human corrects prior inputs."""

        record = self.store.load_run(run_id)
        decision = self.store.load_snapshot(run_id, record["decision_snapshot_ids"][-1])
        original = [
            artifact
            for artifact in self.store.load_artifacts(run_id)
            if artifact["artifact_type"] in {"ISSUE_INPUT", "SOURCE_MATERIAL", "HUMAN_INPUT"}
        ]
        issue = {
            "decision_id": decision["meta"]["decision_id"],
            "title": decision["meta"]["title"],
            **decision["issue"],
        }
        fresh = build_initial_decision(issue)
        return self.start(
            fresh,
            original + list(correction_artifacts),
            plan=plan,
            supersedes_run_id=run_id,
            on_saved=on_saved,
        )

    def recover_review_checkpoint(self, run_id: str) -> dict[str, Any] | None:
        """Reuse a verified pre-A11/A12 checkpoint after a transport/budget failure.

        Earlier-stage and validation failures still require a clean recomputation.
        A successor keeps the failed record and provenance link intact.
        """
        record = self.store.load_run(run_id)
        if record["status"] != "FAILED" or not record["calls"]:
            return None
        if record.get("implementation_fingerprint") != self.implementation_fingerprint:
            return None
        last = record["calls"][-1]
        agent_id = last["agent_id"]
        error = last.get("error") or {}
        recoverable = (error.get("category") == "MODEL_TIMEOUT" or
                       error.get("code") in {"agent.model-budget", "agent.model-transport",
                                             "agent.model-rate-limit", "agent.model-unavailable"})
        if agent_id not in {"A11", "A12"} or last["status"] != "FAILED" or not recoverable:
            return None
        required = set(DEFAULT_PLAN[:10 if agent_id == "A11" else 11])
        successful = [call for call in record["calls"] if call["status"] == "SUCCEEDED"]
        if not required <= {call["agent_id"] for call in successful}:
            return None
        for call in record["calls"]:
            handler = self.handlers.get(call["agent_id"])
            mode = getattr(handler, "mode", "DETERMINISTIC")
            model = getattr(handler, "model_info", None) if mode == "MODEL" else None
            if handler is None or call["mode"] != mode or call["model"] != model:
                return None
        request = self.store._read(self.store._run_dir(run_id) / "messages" /
                                   (last["request_message_id"] + ".json"))
        if validate_runtime_document(request):
            raise OrchestrationError("invalid recovery checkpoint request")
        snapshot_id = request["decision_ref"]["snapshot_id"]
        if (request["run_id"] != run_id or request["agent_id"] != agent_id or
                snapshot_id != record["decision_snapshot_ids"][-2]):
            raise OrchestrationError("recovery snapshot does not match failed call")
        decision = self.store.load_snapshot(run_id, snapshot_id)
        self._assert_decision(decision)
        if decision["workflow"]["status"] != "ACTIVE" or decision["errors"]:
            return None
        artifacts = [a for a in self.store.load_artifacts(run_id) if a["artifact_type"] != "DECISION_VIEW"]
        allowed = {identifier for call in successful for identifier in
                   call["input_artifact_ids"] + call["output_artifact_ids"]}
        if any(a["artifact_id"] not in allowed for a in artifacts):
            raise OrchestrationError("recovery artifacts extend beyond the validated checkpoint")
        by_id = {a["artifact_id"]: a for a in artifacts}
        if any(by_id.get(a["artifact_id"]) != a for a in request["input_artifacts"]
               if a["artifact_type"] != "DECISION_VIEW"):
            raise OrchestrationError("recovery input differs from the failed call")
        return self.start(decision, artifacts, plan=("A11", "A12") if agent_id == "A11" else ("A12",),
                          supersedes_run_id=run_id)

    def resume(
        self,
        run_id: str,
        artifacts: Iterable[dict[str, Any]],
        plan: Iterable[str],
        *,
        on_saved: Callable[[], None] | None = None,
    ) -> dict[str, Any]:
        record = self.store.load_run(run_id)
        if record["status"] not in {"WAITING_FOR_INPUT", "AWAITING_HUMAN"}:
            raise OrchestrationError("only waiting runs can be resumed")
        snapshot_id = record["decision_snapshot_ids"][-1]
        decision = self.store.load_snapshot(run_id, snapshot_id)
        artifact_pool = self._save_new_artifacts(
            run_id, self.store.load_artifacts(run_id), list(artifacts)
        )
        record["status"] = "ACTIVE"
        record["completed_at"] = None
        self._save_record(record)
        if on_saved is not None:
            on_saved()
        return self._execute(record, decision, artifact_pool, tuple(plan))

    def human_action(
        self,
        run_id: str,
        actor_role_id: str,
        action_type: str,
        reason: str,
        selected_outcome: str | None = None,
    ) -> dict[str, Any]:
        record = self.store.load_run(run_id)
        if record["status"] != "AWAITING_HUMAN":
            raise OrchestrationError("run is not awaiting human review")
        decision = self.store.load_snapshot(
            run_id, record["decision_snapshot_ids"][-1]
        )
        if action_type not in {"CONFIRM", "OVERRIDE"}:
            raise OrchestrationError("unknown human action")
        if not isinstance(reason, str) or not reason.strip():
            raise OrchestrationError("human review requires a reason")
        if action_type == "CONFIRM" and selected_outcome not in {None, decision["meeting_gate"]["recommendation"]}:
            raise OrchestrationError("confirmation conflicts with selected outcome")
        if action_type == "OVERRIDE" and selected_outcome not in {"NO_MEETING", "MEETING", "DEFER", "REJECT_PROCESS"}:
            raise OrchestrationError("invalid override outcome")
        actor = next((role for role in decision["roles"] if role["role_id"] == actor_role_id), None)
        if (actor is None or "DECISION_AUTHORITY" not in actor["responsibilities"]
                or actor["participation"] != "CONFIRMED" or actor["authority"] != "CONFIRMED"):
            raise OrchestrationError("final review requires a confirmed decision authority")
        action = {
            "type": action_type,
            "by": {"actor_type": "HUMAN", "role_id": actor_role_id},
            "at": self._timestamp(),
            "reason": reason,
        }
        if action_type == "OVERRIDE":
            if selected_outcome is None:
                raise OrchestrationError("override requires selected_outcome")
            action["selected_outcome"] = selected_outcome
            safety_flags = {
                "MISSING_EVIDENCE", "HIGH_RISK", "LOW_CONFIDENCE",
                "AUTHORITY_UNCLEAR", "REQUIRED_ROLE_UNCERTAIN",
            }
            if set(decision["workflow"]["flags"]) & safety_flags:
                decision["meeting_gate"] = self._human_review_gate(
                    "A human selected an outcome while safety conditions remained."
                )
            elif selected_outcome == "NO_MEETING":
                decision["meeting_gate"] = {
                    "recommendation": "NO_MEETING",
                    "reason": "Human override selected asynchronous completion.",
                    "attendee_role_ids": [],
                    "agenda": [],
                    "timebox_minutes": 0,
                    "is_final_decision": False,
                }
            elif selected_outcome == "MEETING":
                attendees = [
                    role["role_id"]
                    for role in decision["roles"]
                    if role["required"] and role["participation"] == "CONFIRMED"
                ]
                decision["meeting_gate"] = {
                    "recommendation": "MEETING",
                    "reason": "Human override selected a focused decision meeting.",
                    "attendee_role_ids": attendees,
                    "agenda": ["Resolve the decision with the required roles."],
                    "timebox_minutes": 30,
                    "is_final_decision": False,
                }
            else:
                decision["meeting_gate"] = self._human_review_gate(
                    "Human override deferred or rejected the proposed process."
                )
        decision["human_review"] = {
            **decision["human_review"],
            "status": "COMPLETED",
            "action": action,
        }
        decision["workflow"]["status"] = (
            "CONFIRMED" if action_type == "CONFIRM" else "OVERRIDDEN"
        )
        self._transition(decision, "COMPLETE", "HUMAN", reason)
        decision["workflow"]["flags"] = sorted(_derived_flags(decision))
        self._assert_decision(decision)
        self._save_snapshot(record, decision)
        record["status"] = "COMPLETED"
        record["completed_at"] = self._timestamp()
        self._save_record(record)
        return {"run_record": record, "decision": decision}

    def _execute(
        self,
        record: dict[str, Any],
        decision: dict[str, Any],
        artifacts: list[dict[str, Any]],
        plan: tuple[str, ...],
    ) -> dict[str, Any]:
        for agent_id in plan:
            if agent_id == "A08" and sum(
                call["agent_id"] == "A08" for call in record["calls"]
            ) >= self.config.max_clarification_rounds:
                return self._terminal_failure(
                    record,
                    decision,
                    "clarification.retry-exhausted",
                    "Clarification round limit was exhausted.",
                    False,
                )
            handler = self.handlers.get(agent_id)
            if handler is None:
                return self._terminal_failure(
                    record,
                    decision,
                    "agent.missing-handler",
                    f"No handler is registered for {agent_id}.",
                    False,
                )
            decision = self._move_to_agent_stage(decision, agent_id)
            view = self._decision_view(record, decision, agent_id)
            self.store.save_artifact(record["run_id"], view["artifact_id"], view)
            request_artifacts = self._select_artifacts(handler, artifacts) + [view]
            call_number = len(record["calls"]) + 1
            call_id = f"call.{record['run_id']}.{call_number:03d}.{agent_id.lower()}"
            response = None
            for attempt in range(1, self.config.max_attempts + 1):
                request = self._request(record, decision, agent_id, call_id, attempt, request_artifacts)
                started = self.now()
                response = self._invoke(handler, request)
                duration_ms = max(0, int((self.now() - started).total_seconds() * 1000))
                errors = validate_exchange(request, response)
                if errors:
                    response = self._failure_response(
                        request,
                        "agent.invalid-output",
                        "Agent output failed protocol validation.",
                        True,
                        "INVALID_OUTPUT",
                    )
                self.store.save_message(record["run_id"], request["message_id"], request)
                self.store.save_message(record["run_id"], response["message_id"], response)
                record["calls"].append(
                    self._call_record(handler, request, response, started, duration_ms)
                )
                self._save_record(record)
                if response["status"] != "FAILED":
                    break
                if not response["error"]["retryable"] or attempt == self.config.max_attempts:
                    error = response["error"]
                    if error["retryable"] and attempt == self.config.max_attempts:
                        error = {
                            "code": "agent.retry-exhausted",
                            "category": "RETRY_EXHAUSTED",
                            "message": "Agent retry limit was exhausted.",
                            "retryable": False,
                        }
                    return self._terminal_failure(
                        record, decision, error["code"], error["message"], error["retryable"]
                    )
                time.sleep(min(self.config.retry_delay_seconds * 2 ** (attempt - 1), 5))
            assert response is not None
            previous_decision = decision
            try:
                decision = self._apply_response(
                    decision, response, agent_id, validate=agent_id not in {"A11", "A12"}
                )
                for artifact in response["output_artifacts"]:
                    artifacts = self._save_new_artifacts(record["run_id"], artifacts, [artifact])
                if response["status"] == "NEEDS_INPUT":
                    decision["workflow"]["status"] = "WAITING_FOR_INPUT"
                    decision["workflow"]["flags"] = sorted(_derived_flags(decision))
                    self._refresh_review_reasons(decision)
                    self._assert_decision(decision)
                    self._save_snapshot(record, decision)
                    record["status"] = "WAITING_FOR_INPUT"
                    self._save_record(record)
                    return {"run_record": record, "decision": decision}
                if agent_id == "A11" and "LOW_CONFIDENCE" in decision["workflow"]["flags"]:
                    decision["meeting_gate"] = self._human_review_gate("Low readiness confidence requires human review.")
                    self._transition(decision, "HUMAN_REVIEW", "SYSTEM", "Low confidence safety route")
                    self._set_pending_human(decision)
                    self._assert_decision(decision)
                    self._save_snapshot(record, decision)
                    record["status"] = "AWAITING_HUMAN"
                    self._save_record(record)
                    return {"run_record": record, "decision": decision}
                if agent_id == "A12":
                    self._transition(decision, "HUMAN_REVIEW", "SYSTEM", "Gate requires human review")
                    self._set_pending_human(decision)
                    self._assert_decision(decision)
                    self._save_snapshot(record, decision)
                    record["status"] = "AWAITING_HUMAN"
                    self._save_record(record)
                    return {"run_record": record, "decision": decision}
                if agent_id == "A11":
                    self._assert_decision(decision)
                self._save_snapshot(record, decision)
            except (KeyError, TypeError, ValueError, OrchestrationError) as error:
                LOGGER.warning(
                    "agent_invalid_decision_update agent_id=%s call_id=%s error=%s",
                    agent_id,
                    call_id,
                    error,
                )
                return self._terminal_failure(
                    record,
                    previous_decision,
                    "agent.invalid-decision-update",
                    "Agent output could not be applied to a valid Decision Object.",
                    False,
                )
        record["status"] = "ACTIVE"
        self._save_record(record)
        return {"run_record": record, "decision": decision}

    def _invoke(self, handler: Any, request: dict[str, Any]) -> dict[str, Any]:
        executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="nexus-agent")
        future = executor.submit(handler, deepcopy(request))
        try:
            return future.result(timeout=self.config.timeout_seconds)
        except FutureTimeout:
            future.cancel()
            return self._failure_response(
                request,
                "agent.timeout",
                "Agent execution exceeded its timeout.",
                True,
                "MODEL_TIMEOUT",
            )
        except Exception:
            LOGGER.exception("agent_failure agent_id=%s call_id=%s", request["agent_id"], request["call_id"])
            return self._failure_response(
                request,
                "agent.internal",
                "Agent execution failed.",
                False,
                "INTERNAL",
            )
        finally:
            executor.shutdown(wait=False, cancel_futures=True)

    def _apply_response(
        self,
        decision: dict[str, Any],
        response: dict[str, Any],
        agent_id: str,
        validate: bool = True,
    ) -> dict[str, Any]:
        updated = deepcopy(decision)
        for candidate in response["candidate_updates"]:
            section = candidate["section"]
            if candidate["operation"] == "REPLACE":
                updated[section] = deepcopy(candidate["value"])
            else:
                if not isinstance(updated[section], list):
                    raise OrchestrationError(f"cannot append to Decision Object section {section}")
                values = candidate["value"] if isinstance(candidate["value"], list) else [candidate["value"]]
                updated[section].extend(deepcopy(values))
        updated["workflow"]["status"] = "ACTIVE"
        updated["workflow"]["flags"] = sorted(_derived_flags(updated))
        self._refresh_review_reasons(updated)
        if validate:
            self._assert_decision(updated)
        LOGGER.info("agent_completed agent_id=%s status=%s", agent_id, response["status"])
        return updated

    def _move_to_agent_stage(self, decision: dict[str, Any], agent_id: str) -> dict[str, Any]:
        target = AGENT_STAGE[agent_id]
        updated = deepcopy(decision)
        current = updated["workflow"]["stage"]
        for next_stage in self._stage_path(current, target):
            self._transition(updated, next_stage, "SYSTEM", f"Route to {agent_id}")
        updated["workflow"]["status"] = "ACTIVE"
        updated["workflow"]["flags"] = sorted(_derived_flags(updated))
        self._refresh_review_reasons(updated)
        self._assert_decision(updated)
        return updated

    @staticmethod
    def _stage_path(source: str, target: str) -> list[str]:
        if source == target:
            return []
        queue: list[tuple[str, list[str]]] = [(source, [])]
        visited = {source}
        while queue:
            current, path = queue.pop(0)
            for candidate in ALLOWED_TRANSITIONS.get(current, set()):
                if candidate in {"FAILED", "HUMAN_REVIEW", "COMPLETE"} and candidate != target:
                    continue
                if candidate == target:
                    return path + [candidate]
                if candidate not in visited:
                    visited.add(candidate)
                    queue.append((candidate, path + [candidate]))
        raise OrchestrationError(f"no safe workflow route from {source} to {target}")

    def _terminal_failure(
        self,
        record: dict[str, Any],
        decision: dict[str, Any],
        code: str,
        message: str,
        retryable: bool,
    ) -> dict[str, Any]:
        failed = deepcopy(decision)
        self._transition(failed, "FAILED", "SYSTEM", "Processing failure")
        failed["workflow"]["status"] = "FAILED"
        failed["meeting_gate"] = self._human_review_gate("Processing failed before a safe recommendation.")
        failed["errors"] = [{"code": code, "message": message, "retryable": retryable, "at": self._timestamp()}]
        failed["workflow"]["flags"] = sorted(_derived_flags(failed))
        failed["human_review"]["status"] = "PENDING"
        self._refresh_review_reasons(failed)
        self._assert_decision(failed)
        self._save_snapshot(record, failed)
        record["status"] = "FAILED"
        record["completed_at"] = self._timestamp()
        self._save_record(record)
        return {"run_record": record, "decision": failed}

    def _request(
        self,
        record: dict[str, Any],
        decision: dict[str, Any],
        agent_id: str,
        call_id: str,
        attempt: int,
        artifacts: list[dict[str, Any]],
    ) -> dict[str, Any]:
        message_id = f"msg.{call_id}.{attempt:02d}.request"
        return {
            "document_type": "AGENT_REQUEST",
            "protocol_version": "1.0.0",
            "message_id": message_id,
            "run_id": record["run_id"],
            "call_id": call_id,
            "decision_ref": {
                "decision_id": decision["meta"]["decision_id"],
                "schema_version": decision["meta"]["schema_version"],
                "snapshot_id": record["decision_snapshot_ids"][-1],
            },
            "agent_id": agent_id,
            "attempt": attempt,
            "created_at": self._timestamp(),
            "input_artifacts": deepcopy(artifacts),
        }

    def _failure_response(
        self,
        request: dict[str, Any],
        code: str,
        message: str,
        retryable: bool,
        category: str,
    ) -> dict[str, Any]:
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
            "created_at": self._timestamp(),
            "status": "FAILED",
            "candidate_updates": [],
            "output_artifacts": [],
            "evidence_refs": [],
            "error": {"code": code, "category": category, "message": message, "retryable": retryable},
        }

    def _call_record(
        self,
        handler: Any,
        request: dict[str, Any],
        response: dict[str, Any],
        started: datetime,
        duration_ms: int,
    ) -> dict[str, Any]:
        mode = getattr(handler, "mode", "DETERMINISTIC")
        model = getattr(handler, "model_info", None) if mode == "MODEL" else None
        return {
            "call_id": request["call_id"],
            "agent_id": request["agent_id"],
            "attempt": request["attempt"],
            "mode": mode,
            "model": model,
            "status": response["status"],
            "request_message_id": request["message_id"],
            "response_message_id": response["message_id"],
            "started_at": started.astimezone(timezone.utc).isoformat().replace("+00:00", "Z"),
            "completed_at": self._timestamp(),
            "duration_ms": duration_ms,
            "input_artifact_ids": [item["artifact_id"] for item in request["input_artifacts"]],
            "output_artifact_ids": [item["artifact_id"] for item in response["output_artifacts"]],
            "error": deepcopy(response["error"]),
        }

    @staticmethod
    def _select_artifacts(handler: Any, artifacts: list[dict[str, Any]]) -> list[dict[str, Any]]:
        accepted = set(getattr(handler, "input_types", ()))
        selected = [item for item in artifacts if item["artifact_type"] in accepted]
        if getattr(handler, "latest_inputs_only", False):
            latest = {item["artifact_type"]: item["artifact_id"] for item in selected}
            selected = [item for item in selected if item["artifact_type"] in {"SOURCE_MATERIAL", "HUMAN_INPUT"}
                        or latest[item["artifact_type"]] == item["artifact_id"]]
        return deepcopy(selected)

    def _decision_view(
        self, record: dict[str, Any], decision: dict[str, Any], agent_id: str
    ) -> dict[str, Any]:
        sections = getattr(self.handlers[agent_id], "decision_sections", ())
        return {
            "artifact_id": f"artifact.view.{record['run_id']}.{len(record['calls']) + 1:03d}",
            "artifact_type": "DECISION_VIEW",
            "content": {section: deepcopy(decision[section]) for section in sections},
            "evidence_refs": [],
        }

    def _save_new_artifacts(
        self,
        run_id: str,
        existing: list[dict[str, Any]],
        new: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        by_id = {item["artifact_id"]: item for item in existing}
        for artifact in new:
            if artifact["artifact_id"] in by_id and by_id[artifact["artifact_id"]] != artifact:
                raise OrchestrationError(f"artifact id already exists: {artifact['artifact_id']}")
            by_id[artifact["artifact_id"]] = deepcopy(artifact)
            self.store.save_artifact(run_id, artifact["artifact_id"], artifact)
        return list(by_id.values())

    def _save_snapshot(self, record: dict[str, Any], decision: dict[str, Any]) -> None:
        number = len(record["decision_snapshot_ids"]) + 1
        snapshot_id = f"snapshot.{record['run_id']}.{number:03d}"
        record["decision_snapshot_ids"].append(snapshot_id)
        self.store.save_snapshot(record["run_id"], snapshot_id, decision)
        self._save_record(record)

    def _replace_latest_snapshot(self, record: dict[str, Any], decision: dict[str, Any]) -> None:
        self.store.save_snapshot(record["run_id"], record["decision_snapshot_ids"][-1], decision)

    def _save_record(self, record: dict[str, Any]) -> None:
        errors = validate_runtime_document(record)
        if errors:
            raise OrchestrationError("invalid run record: " + "; ".join(errors))
        self.store.save_run(record["run_id"], record)

    def _assert_decision(self, decision: dict[str, Any]) -> None:
        errors = validate_instance(decision, self.decision_schema)
        if errors:
            raise OrchestrationError("invalid Decision Object: " + "; ".join(errors))

    def _transition(self, decision: dict[str, Any], target: str, by: str, reason: str) -> None:
        source = decision["workflow"]["stage"]
        if target not in ALLOWED_TRANSITIONS.get(source, set()):
            raise OrchestrationError(f"illegal workflow transition {source} -> {target}")
        decision["workflow"]["history"].append(
            {"from_stage": source, "to_stage": target, "at": self._timestamp(), "by": by, "reason": reason}
        )
        decision["workflow"]["stage"] = target

    def _set_pending_human(self, decision: dict[str, Any]) -> None:
        gate = decision["meeting_gate"]["recommendation"]
        decision["workflow"]["status"] = (
            "HUMAN_REVIEW_REQUIRED" if gate == "HUMAN_REVIEW" else "AWAITING_HUMAN"
        )
        decision["human_review"]["status"] = "PENDING"
        self._refresh_review_reasons(decision)

    @staticmethod
    def _human_review_gate(reason: str) -> dict[str, Any]:
        return {
            "recommendation": "HUMAN_REVIEW",
            "reason": reason,
            "attendee_role_ids": [],
            "agenda": [],
            "timebox_minutes": 0,
            "is_final_decision": False,
        }

    @staticmethod
    def _refresh_review_reasons(decision: dict[str, Any]) -> None:
        reasons = {"FINAL_AUTHORITY"}
        reasons.update(
            FLAG_TO_REVIEW_REASON[flag]
            for flag in decision["workflow"]["flags"]
            if flag in FLAG_TO_REVIEW_REASON
        )
        decision["human_review"]["reasons"] = sorted(reasons)

    def _timestamp(self) -> str:
        return self.now().astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def build_initial_decision(issue: dict[str, Any]) -> dict[str, Any]:
    """Create the smallest valid Decision Object before A01 runs."""

    submitted_role = issue["submitted_by_role_id"]
    generated_at = issue["submitted_at"]
    decision = {
        "meta": {
            "schema_version": "1.0.0",
            "decision_id": issue["decision_id"],
            "title": issue["title"],
            "generated_at": generated_at,
            "ruleset_version": "mvp-flow-1.0.0",
        },
        "workflow": {
            "stage": "INTAKE",
            "status": "ACTIVE",
            "flags": [],
            "history": [
                {"from_stage": None, "to_stage": "INTAKE", "at": generated_at, "by": "SYSTEM", "reason": "Run created"}
            ],
        },
        "issue": {
            "summary": issue["summary"],
            "decision_needed": issue["decision_needed"],
            "submitted_at": issue["submitted_at"],
            "desired_by": issue["desired_by"],
            "submitted_by_role_id": submitted_role,
            "risk_level": issue.get("risk_level", "MEDIUM"),
            "constraints": issue.get("constraints", []),
        },
        "evidence_items": [],
        "evidence_gaps": [],
        "roles": [
            {
                "role_id": submitted_role,
                "name": issue.get("submitted_by_name", submitted_role),
                "responsibilities": ["DECISION_AUTHORITY"],
                "required": True,
                "participation": "CONFIRMED",
                "authority": "CONFIRMED",
            }
        ],
        "requests": [],
        "conflicts": [],
        "readiness": {
            "status": "NOT_ASSESSED",
            "score": None,
            "reasons": ["Readiness has not been assessed."],
            "blocker_refs": [],
        },
        "meeting_gate": {
            "recommendation": "NOT_EVALUATED",
            "reason": "The Agent workflow has not reached the Gate.",
            "attendee_role_ids": [],
            "agenda": [],
            "timebox_minutes": 0,
            "is_final_decision": False,
        },
        "human_review": {
            "required": True,
            "status": "NOT_REACHED",
            "reasons": ["FINAL_AUTHORITY"],
        },
        "errors": [],
    }
    decision["workflow"]["flags"] = sorted(_derived_flags(decision))
    Orchestrator._refresh_review_reasons(decision)
    return decision
