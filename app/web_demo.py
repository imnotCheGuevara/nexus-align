"""Small single-process demo server; synthetic inputs only, no business actions."""

import hmac
import json
import logging
import os
import time
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Lock, Thread
from urllib.parse import urlsplit, parse_qs, quote
from uuid import uuid4

from app.demo import DEFAULT_PACKAGE, load_demo_inputs, human_input
from app.web_inputs import browser_inputs, template
from app.agents import default_agents
from app.model_budget import DeepSeekClient, budget_limits, BudgetExceeded, ModelTransportError, ModelOutputError
from urllib.error import HTTPError, URLError
from app.semantic_agents import semantic_agents
from app.orchestrator import Orchestrator, OrchestratorConfig, OrchestrationError
from app.store import JsonRunStore, StoreError

from app.local_config import load_local_config


START_PLAN = ("A01", "A02", "A03", "A04", "A05", "A06", "A07", "A09", "A10", "A08", "A11", "A12")
FEEDBACK_PLAN = ("A08", "A02", "A03", "A04", "A05", "A06", "A07", "A09", "A10", "A08", "A11", "A12")
CORRECTION_PLAN = START_PLAN[:7] + FEEDBACK_PLAN
ROOT = Path(__file__).resolve().parent
if os.getenv("DATABASE_URL"):
    from app.postgres_store import PostgresRunStore
    STORE = PostgresRunStore(Path(os.getenv("NEXUS_STORE", ".nexus-runs")))
else:
    STORE = JsonRunStore(Path(os.getenv("NEXUS_STORE", ".nexus-runs")))
from app.case_catalog import CaseCatalog
from app.documents import extract_uploads
from app.document_intake import recognize, correct_organization
CATALOG = CaseCatalog(STORE.root)
JOBS = {}
LOCK = Lock()
JOBS_LOCK = Lock()
JOB_TTL_SECONDS = 600
MAX_COMPLETED_JOBS = 100
MAX_PENDING_JOBS = 8
BOOT_ID = uuid4().hex


def budget_status():
    limit, max_calls = budget_limits()
    if os.getenv("DATABASE_URL"):
        return {"limit_cny": limit, "remaining_cny": None, "blocked": False}
    try:
        path = STORE.root / "budget.json"
        value = json.loads(path.read_text()) if path.exists() else {"entries": []}
        remaining = max(0, limit - sum(e["charged_upper_cny"] for e in value["entries"]))
        return {"limit_cny": limit, "remaining_cny": round(remaining, 3),
                "blocked": bool(value.get("blocked") or remaining <= 0 or len(value["entries"]) >= max_calls)}
    except (OSError, ValueError, KeyError):
        return {"limit_cny": limit, "remaining_cny": None, "blocked": True}


def presentation_artifacts(run_id):
    # Synthetic demo records only; role switching is not an authorization boundary.
    return [a for a in STORE.load_artifacts(run_id) if a["artifact_type"] != "DECISION_VIEW"]


def acknowledge_reply(job, run_id, artifact):
    """Publish a receipt only after the orchestrator has persisted the input."""
    receipt = {"run_id": run_id, "artifact_id": artifact["artifact_id"],
               "answers": artifact["content"]["answers"]}
    with JOBS_LOCK:
        job["saved_reply"] = receipt
        STORE._write(STORE.root / "jobs" / (job["job_id"] + ".json"), job)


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


def resolve_materials(materials):
    if not isinstance(materials, dict):
        return materials
    if materials.get('case_id'):
        saved = CATALOG.get(materials['case_id'], materials.get('version', '1.0.0'))
        if saved['case_id'] == 'shared-design':
            original = template()
            for key in ('title', 'summary', 'decision_needed', 'desired_by', 'risk_level'):
                if materials.get(key) != saved.get(key) and key in materials:
                    original[key] = materials[key]
            return original
    elif materials.get('draft_id'):
        identifier = materials['draft_id']
        if len(identifier) != 32 or any(c not in '0123456789abcdef' for c in identifier):
            raise ValueError('无效的材料草稿。')
        saved = STORE._read(STORE.root / 'document-drafts' / (identifier + '.json'))
    else:
        if materials.get('generic'):
            raise ValueError('请先通过上传或推荐案例创建材料草稿。')
        return materials
    for key in ('title', 'summary', 'decision_needed', 'desired_by', 'risk_level'):
        if key in materials:
            saved[key] = materials[key]
    return saved


def execute(job, payload):
    try:
        with LOCK:  # ponytail: one demo run at a time; queue workers if real traffic warrants it.
            job["status"] = "RUNNING"
            mode = payload.get("mode", "DETERMINISTIC")
            o = orchestrator(mode)
            if payload["action"] == "start":
                decision, artifacts = browser_inputs(resolve_materials(payload.get("materials")), payload.get("confirm_roles") is True, mode)
                if isinstance(payload.get('materials'), dict) and payload['materials'].get('case_id') == 'shared-design':
                    preset = CATALOG.get('shared-design', payload['materials'].get('version', '1.0.0'))
                    artifacts[0]['content'].update(organization=preset['organization'], case_id=preset['case_id'], case_version=preset['version'])
                result = o.start(decision, artifacts, plan=START_PLAN)
            elif payload["action"] == "answer":
                run_id = payload["run_id"]
                record = STORE.load_run(run_id)
                decision = STORE.load_snapshot(run_id, record["decision_snapshot_ids"][-1])
                valid_ids = {r["request_id"] for r in decision["requests"] if r["status"] != "ANSWERED"}
                answers = payload["answers"]
                if not answers or not set(answers) <= valid_ids:
                    raise DemoActionError("问题已更新，请刷新本轮状态后再提交。")
                if any(not isinstance(a, dict) or not isinstance(a.get("response"), str)
                       or not a["response"].strip() for a in answers.values()):
                    raise DemoActionError("请填写回复；无法确认时可以明确说明。")
                artifact = human_input("reply." + uuid4().hex, answers=answers)
                result = o.resume(run_id, [artifact], FEEDBACK_PLAN,
                                  on_saved=lambda: acknowledge_reply(job, run_id, artifact))
                result["previous_decision"] = decision
            elif payload["action"] == "recover":
                run_id = payload["run_id"]
                previous = STORE.load_run(run_id)
                if previous["status"] != "FAILED":
                    raise ValueError("Only failed runs can be recovered")
                waiting = [STORE.load_snapshot(run_id, sid) for sid in previous["decision_snapshot_ids"]
                           if STORE.load_snapshot(run_id, sid)["workflow"]["status"] == "WAITING_FOR_INPUT"]
                artifacts = [a for a in STORE.load_artifacts(run_id) if a["artifact_type"] != "DECISION_VIEW"]
                if waiting:
                    result = o.start(waiting[-1], artifacts, plan=FEEDBACK_PLAN, supersedes_run_id=run_id)
                else:
                    # Initial analysis can fail before its first waiting checkpoint.
                    # Start a linked successor from original inputs, not partial outputs.
                    initial = STORE.load_snapshot(run_id, previous["decision_snapshot_ids"][0])
                    original = [a for a in artifacts if a["artifact_type"] in
                                {"ISSUE_INPUT", "SOURCE_MATERIAL", "HUMAN_INPUT"}]
                    has_answers = any(a["artifact_type"] == "HUMAN_INPUT" and
                                      a["content"].get("answers") for a in original)
                    result = o.start(initial, original,
                                     plan=CORRECTION_PLAN if has_answers else START_PLAN,
                                     supersedes_run_id=run_id)
            elif payload["action"] == "review":
                if not payload.get("reason", "").strip():
                    raise ValueError("Human review requires a reason")
                run_id = payload["run_id"]
                record = STORE.load_run(run_id)
                decision = STORE.load_snapshot(run_id, record["decision_snapshot_ids"][-1])
                actor = next((r for r in decision["roles"] if r["role_id"] == payload["actor_role_id"]), None)
                if (actor is None or "DECISION_AUTHORITY" not in actor["responsibilities"]
                        or actor["participation"] != "CONFIRMED" or actor["authority"] != "CONFIRMED"):
                    raise DemoActionError("只有已确认的决策负责人可以提交最终审核。请选择本轮已确认的决策负责人。")
                outcome = payload.get("selected_outcome")
                # Older browsers used a Gate enum where V1 requires a human action.
                # Deferring is the contract's explicit route to human review.
                if payload["review_action"] == "OVERRIDE" and outcome == "HUMAN_REVIEW":
                    outcome = "DEFER"
                result = o.human_action(payload["run_id"], payload["actor_role_id"], payload["review_action"],
                                        payload["reason"], outcome)
            elif payload["action"] == "correct":
                if not payload.get("reason", "").strip():
                    raise ValueError("Correction requires reason")
                record = STORE.load_run(payload["run_id"])
                before = STORE.load_snapshot(payload["run_id"], record["decision_snapshot_ids"][-1])
                answers = payload.get("answers", {})
                if (not isinstance(answers, dict) or not set(answers) <= {r["request_id"] for r in before["requests"]}
                        or any(not isinstance(a, dict) or not isinstance(a.get("response"), str)
                               or not a["response"].strip() for a in answers.values())):
                    raise DemoActionError("更正回复必须对应本轮已有问题，并填写明确内容。")
                correction = human_input("correction." + uuid4().hex,
                                         role_confirmations=payload["role_confirmations"], answers=answers)
                correction["content"]["conflict_corrections"] = [
                    {"conflict_id": cid, "type": kind, "reason": payload["reason"]}
                    for cid, kind in payload.get("conflict_types", {}).items()]
                additional = payload.get("additional_facts", "")
                if not isinstance(additional, str) or len(additional) > 4000:
                    raise DemoActionError("补充事实须为不超过 4000 字的文本。")
                if additional.strip():
                    actor = next((r for r in before["roles"] if r["role_id"] == payload.get("actor_role_id")), None)
                    if actor is None or actor["participation"] != "CONFIRMED":
                        raise DemoActionError("请选择已确认参与的角色来补充事实。")
                    correction["content"]["additional_facts"] = {
                        "statement": additional.strip(), "provided_by_role_id": actor["role_id"],
                        "classification": "TO_CONFIRM"}
                correction["content"]["reason"] = payload["reason"]
                result = o.recompute(payload["run_id"], [correction], plan=CORRECTION_PLAN,
                                     on_saved=(lambda rid: acknowledge_reply(job, rid, correction)) if answers else None)
                result["previous_decision"] = before
            else:
                raise ValueError("Unknown action")
            run_id = result["run_record"]["run_id"]
            outputs = presentation_artifacts(run_id)
            job.update(status="DONE", result={**result, "artifacts": outputs, "mode": mode})
    except DemoActionError as error:
        job.update(status="ERROR", error=str(error))
    except OrchestrationError as error:
        messages = {
            "confirmation conflicts with selected outcome": "所选决定与接受建议按钮不一致。请刷新页面，选择唯一的最终决定后提交。",
            "invalid override outcome": "最终决定选项无效，请刷新页面后重新选择。",
            "run is not awaiting human review": "本轮当前不等待审核，可能已完成。请刷新运行记录核对最终决定。",
            "only waiting runs can be resumed": "本轮状态已变化，请刷新后再提交回复。",
            "human review requires a reason": "请填写审核理由后提交。",
        }
        job.update(status="ERROR", error_code="review.invalid-action",
                   error=messages.get(str(error), "运行校验未通过；原记录保留，请核对当前状态。"))
    except BudgetExceeded:
        job.update(status="ERROR", error="调用预算或单次输入上限已达到；未发送新的模型请求。请检查预算或缩短材料。")
    except (TimeoutError, URLError):
        job.update(status="ERROR", error="模型网络连接失败或超时。已保存记录保留，请检查网络后恢复分析。")
    except ModelTransportError:
        job.update(status="ERROR", error="DeepSeek 请求失败，请检查密钥权限、账户额度或服务可用性后重试。")
    except ModelOutputError:
        job.update(status="ERROR", error="模型返回的内容不完整；未采用该结果，请重试或交人工复核。")
    except Exception as error:
        # Diagnose failures without logging keys, request bodies or human prose.
        logging.getLogger(__name__).error("demo_action_failed action=%s error_type=%s job=%s",
                                         payload.get("action"), type(error).__name__, job.get("job_id"))
        job.update(status="ERROR", error="运行内部校验失败；未产生有效建议。请查看运行记录或交人工复核。")
    finally:
        with JOBS_LOCK:
            STORE._write(STORE.root / "jobs" / (job["job_id"] + ".json"), job)
            job["finished_at"] = time.monotonic()
            prune_jobs()


class Handler(BaseHTTPRequestHandler):
    def can_read_run(self):
        local = (self.client_address[0] in {"127.0.0.1", "::1"}
                 and self.headers.get("Host", "").split(":")[0] in {"127.0.0.1", "localhost"}
                 and not self.headers.get("CF-Connecting-IP") and not self.headers.get("X-Forwarded-For"))
        expected = os.getenv("NEXUS_DEMO_ACCESS_CODE", "")
        return local or bool(expected and hmac.compare_digest(self.headers.get("X-Demo-Access-Code", ""), expected))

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
        path = urlsplit(self.path).path
        static = {"/demo.css": "text/css", "/demo.js": "text/javascript"}
        if path in static:
            return self.send(200, (ROOT / path[1:]).read_text(), static[path])
        if path.startswith("/assets/") and Path(path).name == path[len("/assets/"):] and Path(path).suffix in {".svg", ".png"}:
            asset = ROOT / "assets" / Path(path).name
            if asset.is_file():
                body = asset.read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "image/svg+xml" if asset.suffix == ".svg" else "image/png")
                self.send_header("Content-Length", str(len(body)))
                self.send_header("X-Content-Type-Options", "nosniff")
                self.end_headers()
                self.wfile.write(body)
                return
        if path == '/cases':
            return self.send(200, {'cases': CATALOG.listing()})
        if path.startswith('/cases/'):
            try:
                parts = path.split('/')
                identifier = parts[2]
                query = parse_qs(urlsplit(self.path).query)
                version = query.get('version', ['1.0.0'])[0]
                if len(parts) == 3:
                    return self.send(200, CATALOG.get(identifier, version))
                if len(parts) != 4 or parts[3] != 'download':
                    raise ValueError('未知下载。')
                index = int(query['file'][0]) if 'file' in query else None
                name, body = CATALOG.download(identifier, version, index)
                self.send_response(200)
                self.send_header('Content-Type', 'application/octet-stream')
                self.send_header('Content-Disposition', "attachment; filename*=UTF-8''" + quote(name))
                self.send_header('Content-Length', str(len(body)))
                self.send_header('X-Content-Type-Options', 'nosniff')
                self.end_headers(); self.wfile.write(body)
                return
            except (ValueError, FileNotFoundError):
                return self.send(404, {'error': '案例或下载文件不可用。'})
        if path == "/demo-context":
            _, artifacts = load_demo_inputs(DEFAULT_PACKAGE, False)
            package = json.loads(DEFAULT_PACKAGE.read_text())
            return self.send(200, {"sources": [a["content"] for a in artifacts if a["artifact_type"] == "SOURCE_MATERIAL"],
                                   "roles": package["roles"], "input_template": template(),
                                   "model_ready": bool(os.getenv("DEEPSEEK_API_KEY")), "model": "deepseek-flash", "budget": budget_status()})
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
            if not self.can_read_run():
                return self.send(403, {"error": "请输入演示访问码以读取本轮记录。"})
            if not identifier.startswith("run.") or len(identifier) != 36 or any(c not in "0123456789abcdef" for c in identifier[4:]):
                return self.send(404, {"error": "Unknown run"})
            try:
                record = STORE.load_run(identifier)
                decision = STORE.load_snapshot(identifier, record["decision_snapshot_ids"][-1])
                artifacts = presentation_artifacts(identifier)
            except StoreError:
                return self.send(409, {"error": "运行记录无法安全读取，请检查记录完整性及回复顺序。"})
            except (FileNotFoundError, KeyError, IndexError):
                return self.send(404, {"error": "Unknown run"})
            mode = "MODEL" if any(c["mode"] == "MODEL" for c in record["calls"]) else "DETERMINISTIC"
            return self.send(200, {"run_record": record, "decision": decision, "artifacts": artifacts, "mode": mode})
        if self.path.startswith("/jobs/"):
            if not self.can_read_run():
                return self.send(403, {"error": "请输入演示访问码以读取任务进度。"})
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
                        job = {**job, "status": "ERROR", "error": "服务重启中断了此运行；请核对已保存回复与运行记录。"}
                except Exception:
                    job = None
            return self.send(200 if job else 404, job or {"error": "Unknown job"})
        self.send(404, {"error": "Not found"})

    def document_request(self):
        if not self.can_read_run():
            return self.send(403, {'error': '请输入演示访问码。'})
        origin = self.headers.get('Origin')
        if origin and origin.split('://', 1)[-1] != self.headers.get('Host'):
            return self.send(403, {'error': 'Cross-origin action forbidden'})
        try:
            limit = 8 * 1024 * 1024 if self.path == '/documents' else 80000
            size = int(self.headers.get('Content-Length', '0'))
            if self.headers.get('Content-Type') != 'application/json' or not 0 < size <= limit:
                raise ValueError('请求过大或格式无效。每批文件合计请控制在 5 MB 内。')
            data = json.loads(self.rfile.read(size))
            if self.path == '/organization-edit':
                base = data['base']
                saved = CATALOG.get(base['case_id'], base.get('version','1.0.0')) if base.get('case_id') else resolve_materials(base)
                prepared = correct_organization(saved, data['nodes'], data['edges'], data['reason'])
                identifier = uuid4().hex
                prepared['draft_id'] = identifier
            elif self.path == '/documents':
                sources = extract_uploads(data['files']) if data.get('files') else []
                if data.get('base'):
                    base = (CATALOG.get(data['base']['case_id'], data['base'].get('version', '1.0.0'))
                            if data['base'].get('case_id') else resolve_materials(data['base']))
                    allowed = {s['source_id'] for s in base['sources']}
                    keep = data.get('keep_source_ids', [])
                    if not isinstance(keep, list) or not set(keep) <= allowed:
                        raise ValueError('保留的来源无效。')
                    sources = [s for s in base['sources'] if s['source_id'] in keep] + sources
                    from app.documents import validate_sources
                    if sources: validate_sources(sources)
                elif not sources:
                    raise ValueError('请选择文档。')
                identifier = uuid4().hex
                prepared = {'draft_id': identifier, 'generic': True, 'sources': sources, 'title': '', 'summary': '',
                            'decision_needed': '', 'desired_by': '', 'risk_level': 'UNKNOWN'}
            else:
                saved = resolve_materials({'draft_id': data['draft_id']})
                identifier = data['draft_id']
                if saved.get('organization'):
                    return self.send(200, saved)
                if not os.getenv('DEEPSEEK_API_KEY'):
                    raise ValueError('DeepSeek 未配置，可先使用已预加载的推荐案例。')
                with LOCK:
                    saved = resolve_materials({'draft_id': identifier})
                    if saved.get('organization'):
                        return self.send(200, saved)
                    prepared = {**recognize(saved['sources'], DeepSeekClient(STORE.root / 'budget.json')), 'draft_id': identifier}
                    STORE._write(STORE.root / 'document-drafts' / (identifier + '.json'), prepared)
                    return self.send(200, prepared)
            STORE._write(STORE.root / 'document-drafts' / (identifier + '.json'), prepared)
            return self.send(200, prepared)
        except ValueError as error:
            return self.send(400, {'error': str(error)[:300]})
        except Exception:
            return self.send(400, {'error': '材料处理失败，原草稿保留。请检查文件或模型配置后重试。'})

    def do_POST(self):
        if self.path in {'/documents', '/document-intake', '/organization-edit'}:
            return self.document_request()
        if self.path != "/action" or self.headers.get("Content-Type") != "application/json":
            return self.send(400, {"error": "Expected JSON action"})
        origin = self.headers.get("Origin")
        if origin and origin.split("://", 1)[-1] != self.headers.get("Host"):
            return self.send(403, {"error": "Cross-origin action forbidden"})
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 80000:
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
                    return self.send(403, {"error": "本轮运行方式不能更改；请使用原运行方式继续。"})
            if payload["action"] == "start":
                try:
                    browser_inputs(resolve_materials(payload.get("materials")), payload.get("confirm_roles") is True, payload["mode"])
                except ValueError as error:
                    return self.send(400, {"error": str(error)})
                if payload["mode"] == "MODEL" and budget_status()["blocked"]:
                    return self.send(400, {"error": "模型调用预算不可用，请检查预算账本后再开始。"})
                if payload["mode"] == "MODEL" and not os.getenv("DEEPSEEK_API_KEY"):
                    return self.send(400, {"error": "DeepSeek 尚未配置，请在本机设置密钥并重启服务。"})
            with JOBS_LOCK:
                prune_jobs()
                if sum(job["status"] in {"QUEUED", "RUNNING"} for job in JOBS.values()) >= MAX_PENDING_JOBS:
                    return self.send(429, {"error": "演示队列已满，请稍后重试。"})
                identifier = uuid4().hex
                job = {"status": "QUEUED", "job_id": identifier, "boot_id": BOOT_ID,
                       "action": payload["action"], "run_id": payload.get("run_id")}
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
            self.send(400, {"error": "输入无效或运行记录不可用，请核对后重试。"})


if __name__ == "__main__":
    load_local_config()
    ThreadingHTTPServer((os.getenv("HOST", "127.0.0.1"), int(os.getenv("PORT", "8765"))), Handler).serve_forever()
