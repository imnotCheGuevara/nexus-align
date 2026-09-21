"""Durable, cross-process reservation before any paid DeepSeek request."""

import fcntl
import json
import math
import os
import subprocess
import time
import tempfile
from pathlib import Path
from urllib.request import Request, urlopen


def budget_limits():
    limit = float(os.getenv("NEXUS_BUDGET_CNY", "4.5"))
    calls = int(os.getenv("NEXUS_MAX_MODEL_CALLS", "180"))
    if not math.isfinite(limit) or limit <= 0 or calls <= 0:
        raise ValueError("Budget limits must be finite and positive")
    return limit, calls


class BudgetExceeded(RuntimeError):
    pass


class ModelInputLimit(ValueError):
    """Request is too large; no paid request has been sent."""


class ModelTransportError(RuntimeError):
    def __init__(self, retryable, status=None):
        super().__init__("Model transport failed; reservation retained")
        self.retryable = retryable
        self.status = status


class ModelOutputError(ValueError):
    """The provider returned an incomplete response; a fresh attempt may help."""


class DeepSeekClient:
    """Peak cache-miss upper bound; uncertain requests keep their reservation.

    Official Flash peak USD rates checked 2026-09-17: 0.30 input / 1.20
    output per million. Use a conservative 10 CNY/USD ceiling (3 / 12),
    exceeding published CNY rates. UTF-8 bytes plus 2048 protocol tokens
    bound text input. No tools, images, hidden thinking, or automatic retry.
    """

    def __init__(self, ledger, api_key=None, limit=None, timeout=60):
        self.ledger = Path(ledger)
        self.api_key = api_key or os.environ.get("DEEPSEEK_API_KEY")
        configured_limit, self.max_calls = budget_limits()
        self.limit = min(float(limit), configured_limit) if limit is not None else configured_limit
        self.timeout = timeout
        if not self.api_key:
            raise ValueError("DEEPSEEK_API_KEY is required")
        self.ledger.parent.mkdir(parents=True, exist_ok=True)

    def _transaction(self, edit):
        if os.getenv("DATABASE_URL"):
            from app.postgres_store import budget_transaction
            return budget_transaction(edit)
        with self.ledger.with_suffix(".lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            value = json.loads(self.ledger.read_text()) if self.ledger.exists() else {"entries": []}
            result = edit(value)
            temp = self.ledger.with_suffix(".tmp")
            temp.write_text(json.dumps(value, indent=2))
            os.chmod(temp, 0o600)
            temp.replace(self.ledger)
            return result

    def call(self, agent_id, task, data, schema, max_tokens=2400):
        messages = [
            {"role": "system", "content": task + "\nReturn only JSON matching this schema: " + json.dumps(schema, separators=(",", ":"))},
            {"role": "user", "content": json.dumps(data, ensure_ascii=False, separators=(",", ":"))},
        ]
        input_bound = len(json.dumps(messages, ensure_ascii=False).encode()) + 2048
        if input_bound > 42000 or max_tokens > 5000:
            raise ModelInputLimit("Per-call input/output limit exceeded")
        reservation = (input_bound * 3 + max_tokens * 12) / 1_000_000

        def reserve(value):
            if value.get("blocked") or sum(e.get("status") != "IMPORTED" for e in value["entries"]) >= self.max_calls or sum(e["charged_upper_cny"] for e in value["entries"]) + reservation > self.limit:
                raise BudgetExceeded("Cumulative paid-call budget exhausted; no request sent")
            value["entries"].append({"agent_id": agent_id, "charged_upper_cny": reservation,
                                     "status": "RESERVED", "input_token_bound": input_bound,
                                     "output_token_limit": max_tokens, "at": time.time()})
            return len(value["entries"]) - 1

        index = self._transaction(reserve)
        payload = {"model": "deepseek-flash", "messages": messages, "max_tokens": max_tokens,
                   "thinking": {"type": "disabled"}, "response_format": {"type": "json_object"},
                   "temperature": 0}
        request = Request("https://api.deepseek.com/chat/completions", data=json.dumps(payload).encode(),
                          headers={"Authorization": "Bearer " + self.api_key, "Content-Type": "application/json"})
        started = time.monotonic()
        if os.getenv("NEXUS_HTTP_TRANSPORT") == "curl":
            # Optional native TLS transport for macOS networks rejecting Python TLS.
            # Credentials go through stdin, never process arguments or logs.
            with tempfile.NamedTemporaryFile(mode="w+") as body:
                json.dump(payload, body)
                body.flush()
                config = "header = " + json.dumps("Authorization: Bearer " + self.api_key) + "\n"
                completed = subprocess.run(["curl", "-sS", "--max-time", str(self.timeout), "--config", "-",
                    "--write-out", "\n%{http_code}",
                    "-H", "Content-Type: application/json", "--data-binary", "@" + body.name,
                    "https://api.deepseek.com/chat/completions"], input=config, text=True, capture_output=True,
                    timeout=self.timeout + 2)
                if completed.returncode:
                    if completed.returncode == 28:
                        raise TimeoutError("Model request timed out; reservation retained")
                    raise ModelTransportError(completed.returncode in {5, 6, 7, 18, 35, 52, 55, 56})
                body_text, _, status = completed.stdout.rpartition("\n")
                if not status.isdigit():
                    raise ModelTransportError(False)
                status = int(status)
                if not 200 <= status < 300:
                    raise ModelTransportError(status in {408, 429} or 500 <= status < 600, status=status)
                result = json.loads(body_text)
        else:
            with urlopen(request, timeout=self.timeout) as response:
                result = json.load(response)
        if not isinstance(result, dict):
            raise ModelOutputError("Provider response must be an object")
        usage = result.get("usage", {})
        if not isinstance(usage, dict):
            raise ModelOutputError("Provider usage must be an object")
        def settle(value):
            entry = value["entries"][index]
            entry.update(status="RECEIVED", usage=usage, duration_ms=int((time.monotonic()-started)*1000))
            if all(type(usage.get(k)) is int and usage[k] >= 0 for k in ("prompt_tokens", "completion_tokens")):
                actual_upper = (usage["prompt_tokens"] * 3 + usage["completion_tokens"] * 12) / 1_000_000
                if actual_upper > reservation:
                    entry["status"] = "BOUND_VIOLATION"
                    entry["charged_upper_cny"] = actual_upper
                    value["blocked"] = True
                else:
                    entry["charged_upper_cny"] = actual_upper
            return dict(entry)
        receipt = self._transaction(settle)
        if receipt["status"] == "BOUND_VIOLATION":
            raise BudgetExceeded("Provider usage exceeded reservation")
        choices = result.get("choices")
        if not isinstance(choices, list) or not choices or not isinstance(choices[0], dict):
            raise ModelOutputError("Provider response has no valid choice")
        choice = choices[0]
        message = choice.get("message")
        if (not isinstance(choice.get("finish_reason"), str) or not isinstance(message, dict)
                or not isinstance(message.get("content"), str)):
            raise ModelOutputError("Provider choice is missing required fields")
        if choice["finish_reason"] != "stop":
            raise ModelOutputError("Model output incomplete")
        candidate = json.loads(message["content"])
        candidate_dir = self.ledger.parent / "model-candidates"
        candidate_dir.mkdir(exist_ok=True, mode=0o700)
        candidate_path = candidate_dir / f"{index:04d}-{agent_id}.json"
        candidate_path.write_text(json.dumps(candidate, ensure_ascii=False, indent=2))
        os.chmod(candidate_path, 0o600)
        return candidate, receipt
