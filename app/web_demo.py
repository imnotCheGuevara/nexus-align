"""Small single-process demo server; synthetic inputs only, no business actions."""

import hmac
import json
import os
import time
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Lock, Thread
from urllib.parse import urlsplit
from uuid import uuid4

from app.demo import DEFAULT_PACKAGE, load_demo_inputs, human_input
from app.agents import default_agents
from app.model_budget import DeepSeekClient
from app.semantic_agents import semantic_agents
from app.orchestrator import Orchestrator, OrchestratorConfig
from app.store import JsonRunStore, StoreError

START_PLAN = ("A01", "A02", "A03", "A04", "A05", "A06", "A07", "A09", "A10", "A08", "A11", "A12")
FEEDBACK_PLAN = ("A08", "A02", "A03", "A04", "A05", "A06", "A07", "A09", "A10", "A08", "A11", "A12")
CORRECTION_PLAN = START_PLAN[:7] + FEEDBACK_PLAN
ROOT = Path(__file__).resolve().parent
if os.getenv("DATABASE_URL"):
    from app.postgres_store import PostgresRunStore
    STORE = PostgresRunStore(Path(os.getenv("NEXUS_STORE", ".nexus-runs")))
else:
    STORE = JsonRunStore(Path(os.getenv("NEXUS_STORE", ".nexus-runs")))
JOBS = {}
LOCK = Lock()
JOBS_LOCK = Lock()
JOB_TTL_SECONDS = 600
MAX_COMPLETED_JOBS = 100
MAX_PENDING_JOBS = 8
BOOT_ID = uuid4().hex


def prune_jobs():
    """Called under JOBS_LOCK; persisted results remain readable after eviction."""
    completed = sorted((job["finished_at"], identifier) for identifier, job in JOBS.items()
                       if job["status"] in {"DONE", "ERROR"} and "finished_at" in job)
    now = time.monotonic()
    for position, (finished, identifier) in enumerate(completed):
        if now - finished >= JOB_TTL_SECONDS or position < len(completed) - MAX_COMPLETED_JOBS:
            del JOBS[identifier]


class DemoActionError(Exception):
    """A safe, user-facing reason for rejecting a demo action."""


def orchestrator(mode):
    if mode == "MODEL":
        if os.getenv("RENDER") and not os.getenv("DATABASE_URL"):
            raise ValueError("Live calls require persistent budget storage on hosting")
        handlers = semantic_agents(DeepSeekClient(STORE.root / "budget.json"))
    elif mode == "DETERMINISTIC":
        handlers = default_agents()
    else:
        raise ValueError("Unknown mode")
    return Orchestrator(handlers, STORE, OrchestratorConfig(max_attempts=2, timeout_seconds=65,
                        max_clarification_rounds=8, retry_delay_seconds=0.5))


def execute(job, payload):
    try:
        with LOCK:  # ponytail: one demo run at a time; queue workers if real traffic warrants it.
            job["status"] = "RUNNING"
            mode = payload.get("mode", "DETERMINISTIC")
            o = orchestrator(mode)
            if payload["action"] == "start":
                decision, artifacts = load_demo_inputs(DEFAULT_PACKAGE, payload.get("confirm_roles") is True)
                result = o.start(decision, artifacts, plan=START_PLAN)
            elif payload["action"] == "answer":
                run_id = payload["run_id"]
                record = STORE.load_run(run_id)
                decision = STORE.load_snapshot(run_id, record["decision_snapshot_ids"][-1])
                valid_ids = {r["request_id"] for r in decision["requests"] if r["status"] != "ANSWERED"}
                answers = payload["answers"]
                if not answers or not set(answers) <= valid_ids:
                    raise ValueError("Answer must target an outstanding request")
                artifact = human_input("reply." + uuid4().hex, answers=answers)
                result = o.resume(run_id, [artifact], FEEDBACK_PLAN)
            elif payload["action"] == "recover":
                run_id = payload["run_id"]
                previous = STORE.load_run(run_id)
                if previous["status"] != "FAILED":
                    raise ValueError("Only failed runs can be recovered")
                waiting = [STORE.load_snapshot(run_id, sid) for sid in previous["decision_snapshot_ids"]
                           if STORE.load_snapshot(run_id, sid)["workflow"]["status"] == "WAITING_FOR_INPUT"]
                if not waiting:
                    raise ValueError("No waiting checkpoint to recover")
                artifacts = [a for a in STORE.load_artifacts(run_id) if a["artifact_type"] != "DECISION_VIEW"]
                result = o.start(waiting[-1], artifacts, plan=FEEDBACK_PLAN, supersedes_run_id=run_id)
            elif payload["action"] == "review":
                if not payload.get("reason", "").strip():
                    raise ValueError("Human review requires a reason")
                run_id = payload["run_id"]
                record = STORE.load_run(run_id)
                decision = STORE.load_snapshot(run_id, record["decision_snapshot_ids"][-1])
                actor = next((r for r in decision["roles"] if r["role_id"] == payload["actor_role_id"]), None)
                if (actor is None or "DECISION_AUTHORITY" not in actor["responsibilities"]
                        or actor["participation"] != "CONFIRMED" or actor["authority"] != "CONFIRMED"):
                    raise DemoActionError("只有已确认的决策负责人可以提交最终审核。请选择项目组合负责人。")
                result = o.human_action(payload["run_id"], payload["actor_role_id"], payload["review_action"],
                                        payload["reason"], payload.get("selected_outcome"))
            elif payload["action"] == "correct":
                if not payload.get("reason", "").strip():
                    raise ValueError("Correction requires reason")
                correction = human_input("correction." + uuid4().hex, role_confirmations=payload["role_confirmations"])
                correction["content"]["conflict_corrections"] = [
                    {"conflict_id": cid, "type": kind, "reason": payload["reason"]}
                    for cid, kind in payload.get("conflict_types", {}).items()]
                correction["content"]["reason"] = payload["reason"]
                result = o.recompute(payload["run_id"], [correction], plan=CORRECTION_PLAN)
            else:
                raise ValueError("Unknown action")
            run_id = result["run_record"]["run_id"]
            outputs = [a for a in STORE.load_artifacts(run_id) if a["artifact_type"] not in {"DECISION_VIEW", "HUMAN_INPUT"}]
            job.update(status="DONE", result={**result, "artifacts": outputs, "mode": mode})
    except DemoActionError as error:
        job.update(status="ERROR", error=str(error))
    except Exception:
        job.update(status="ERROR", error="运行未完成，请检查配置、预算或输入；未产生人工批准。")
    finally:
        with JOBS_LOCK:
            STORE._write(STORE.root / "jobs" / (job["job_id"] + ".json"), job)
            job["finished_at"] = time.monotonic()
            prune_jobs()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass  # Never log access credentials or request bodies.

    def send(self, code, value, content_type="application/json"):
        body = value.encode() if isinstance(value, str) else json.dumps(value, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", content_type + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if urlsplit(self.path).path == "/":
            return self.send(200, (ROOT / "demo.html").read_text(), "text/html")
        if self.path == "/health":
            return self.send(200, {"status": "ok"})
        if self.path == "/latest":
            local = (self.client_address[0] in {"127.0.0.1", "::1"}
                     and self.headers.get("Host", "").split(":")[0] in {"127.0.0.1", "localhost"}
                     and not self.headers.get("CF-Connecting-IP") and not self.headers.get("X-Forwarded-For"))
            if not local or os.getenv("DATABASE_URL"):
                return self.send(404, {"error": "Unknown run"})
            records = [STORE.load_run(p.name) for p in (STORE.root / "runs").glob("run.*") if (p / "run.json").exists()]
            if not records:
                return self.send(404, {"error": "Unknown run"})
            return self.send(200, {"run_id": max(records, key=lambda r: r["started_at"])["run_id"]})
        if self.path.startswith("/runs/"):
            identifier = self.path[6:]
            local = (self.client_address[0] in {"127.0.0.1", "::1"}
                     and self.headers.get("Host", "").split(":")[0] in {"127.0.0.1", "localhost"}
                     and not self.headers.get("CF-Connecting-IP") and not self.headers.get("X-Forwarded-For"))
            if not local or not identifier.startswith("run.") or len(identifier) != 36 or any(c not in "0123456789abcdef" for c in identifier[4:]):
                return self.send(404, {"error": "Unknown run"})
            try:
                record = STORE.load_run(identifier)
                decision = STORE.load_snapshot(identifier, record["decision_snapshot_ids"][-1])
                artifacts = [a for a in STORE.load_artifacts(identifier) if a["artifact_type"] not in {"DECISION_VIEW", "HUMAN_INPUT"}]
            except StoreError:
                return self.send(409, {"error": "运行记录无法安全读取，请检查记录完整性及回复顺序。"})
            except (FileNotFoundError, KeyError, IndexError):
                return self.send(404, {"error": "Unknown run"})
            mode = "MODEL" if any(c["mode"] == "MODEL" for c in record["calls"]) else "DETERMINISTIC"
            return self.send(200, {"run_record": record, "decision": decision, "artifacts": artifacts, "mode": mode})
        if self.path.startswith("/jobs/"):
            identifier = self.path[6:]
            if len(identifier) != 32 or any(c not in "0123456789abcdef" for c in identifier):
                return self.send(404, {"error": "Unknown job"})
            with JOBS_LOCK:
                prune_jobs()
                job = JOBS.get(identifier)
            if job is None:
                try:
                    job = STORE._read(STORE.root / "jobs" / (identifier + ".json"))
                    if job.get("boot_id") != BOOT_ID and job["status"] not in {"DONE", "ERROR"}:
                        job = {"status": "ERROR", "error": "服务重启中断了此运行；预算预留仍保留，请创建新运行。"}
                except Exception:
                    job = None
            return self.send(200 if job else 404, job or {"error": "Unknown job"})
        self.send(404, {"error": "Not found"})

    def do_POST(self):
        if self.path != "/action" or self.headers.get("Content-Type") != "application/json":
            return self.send(400, {"error": "Expected JSON action"})
        origin = self.headers.get("Origin")
        if origin and origin.split("://", 1)[-1] != self.headers.get("Host"):
            return self.send(403, {"error": "Cross-origin action forbidden"})
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 20000:
                raise ValueError("Invalid body size")
            payload = json.loads(self.rfile.read(size))
            if (not isinstance(payload, dict) or payload.get("action") not in {"start", "answer", "review", "correct", "recover"}
                    or payload.get("mode") not in {"MODEL", "DETERMINISTIC"}):
                raise ValueError("Invalid action or mode")
            local = (self.client_address[0] in {"127.0.0.1", "::1"}
                     and self.headers.get("Host", "").split(":")[0] in {"127.0.0.1", "localhost"}
                     and not self.headers.get("CF-Connecting-IP") and not self.headers.get("X-Forwarded-For"))
            if not local:
                expected = os.getenv("NEXUS_DEMO_ACCESS_CODE", "")
                if not expected or not hmac.compare_digest(payload.pop("access_code", ""), expected):
                    return self.send(403, {"error": "外网演示操作需要演示访问码。"})
            if payload.get("action") in {"answer", "review", "correct", "recover"}:
                record = STORE.load_run(payload["run_id"])
                recorded_mode = "MODEL" if any(c["mode"] == "MODEL" for c in record["calls"]) else "DETERMINISTIC"
                if payload.get("mode") != recorded_mode:
                    return self.send(403, {"error": "Run mode cannot be changed"})
            with JOBS_LOCK:
                prune_jobs()
                if sum(job["status"] in {"QUEUED", "RUNNING"} for job in JOBS.values()) >= MAX_PENDING_JOBS:
                    return self.send(429, {"error": "演示队列已满，请稍后重试。"})
                identifier = uuid4().hex
                job = {"status": "QUEUED", "job_id": identifier, "boot_id": BOOT_ID}
                STORE._write(STORE.root / "jobs" / (identifier + ".json"), job)
                JOBS[identifier] = job
            try:
                Thread(target=execute, args=(job, payload), daemon=True).start()
            except RuntimeError:
                with JOBS_LOCK:
                    job.update(status="ERROR", error="无法启动演示任务，请稍后重试。")
                    STORE._write(STORE.root / "jobs" / (identifier + ".json"), job)
                    job["finished_at"] = time.monotonic()
            self.send(202, {"job_id": identifier})
        except (ValueError, TypeError, KeyError, StoreError):
            self.send(400, {"error": "Invalid input"})


if __name__ == "__main__":
    ThreadingHTTPServer((os.getenv("HOST", "127.0.0.1"), int(os.getenv("PORT", "8765"))), Handler).serve_forever()
