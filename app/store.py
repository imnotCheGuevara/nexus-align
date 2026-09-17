"""Small local JSON store for repeatable Nexus Align demo runs."""

from __future__ import annotations

import json
import fcntl
import os
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
from typing import Any


SAFE_ID = re.compile(r"^[a-zA-Z][a-zA-Z0-9._:-]{2,127}$")


class StoreError(RuntimeError):
    """Raised when a run artifact cannot be stored safely."""


class JsonRunStore:
    """Persist run metadata and payloads as owner-readable JSON files."""

    def __init__(self, root: Path) -> None:
        self.root = root.resolve()
        self.root.mkdir(parents=True, exist_ok=True, mode=0o700)
        os.chmod(self.root, 0o700)

    def save_run(self, run_id: str, document: dict[str, Any]) -> None:
        self._write(self._run_dir(run_id) / "run.json", document)

    def load_run(self, run_id: str) -> dict[str, Any]:
        return self._read(self._run_dir(run_id) / "run.json")

    def save_message(
        self, run_id: str, message_id: str, document: dict[str, Any]
    ) -> None:
        self._write(self._run_dir(run_id) / "messages" / f"{self._id(message_id)}.json", document)

    def save_artifact(
        self, run_id: str, artifact_id: str, document: dict[str, Any]
    ) -> None:
        self._id(artifact_id)
        with (self.root / ".artifact.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            index = self._artifact_index(run_id)
            order = list(index["ids"]) if index is not None else self._artifact_order(run_id, self._artifact_documents(run_id))
            if artifact_id not in order:
                order.append(artifact_id)
            # Readers share this lock. A crash between these writes leaves an
            # inconsistent index, which readers reject rather than replay stale facts.
            self._write(self._run_dir(run_id) / "artifacts" / f"{artifact_id}.json", document)
            self._write(self._run_dir(run_id) / "artifact-order.json", {"ids": order})

    def _artifact_documents(self, run_id: str) -> list[dict[str, Any]]:
        directory = self._run_dir(run_id) / "artifacts"
        if not directory.exists():
            return []
        return [self._read(path) for path in sorted(directory.glob("*.json"))]

    def _artifact_index(self, run_id):
        path = self._run_dir(run_id) / "artifact-order.json"
        return self._read(path) if path.exists() else None

    def _artifact_order(self, run_id, documents, index=None):
        by_id = {item["artifact_id"]: item for item in documents}
        if index is not None:
            order = list(index["ids"])
            if len(order) != len(set(order)) or set(order) != set(by_id):
                raise StoreError("Artifact order index is inconsistent; human review required")
            return order
        # Legacy stores have no index. First appearance in persisted calls gives
        # the original submission order, unlike random UUIDs or file mtimes.
        try:
            record = self.load_run(run_id)
        except StoreError:
            record = {"calls": []}
        order = []
        for call in record["calls"]:
            for identifier in call["input_artifact_ids"] + call["output_artifact_ids"]:
                if identifier in by_id and identifier not in order:
                    order.append(identifier)
        remaining = [item for item in documents if item["artifact_id"] not in order]
        if sum(item["artifact_type"] == "HUMAN_INPUT" for item in remaining) > 1:
            raise StoreError("Legacy reply order cannot be established; human review required")
        return order + [item["artifact_id"] for item in remaining]

    def load_artifacts(self, run_id: str) -> list[dict[str, Any]]:
        with (self.root / ".artifact.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_SH)
            documents = self._artifact_documents(run_id)
            by_id = {item["artifact_id"]: item for item in documents}
            return [by_id[identifier] for identifier in self._artifact_order(run_id, documents, self._artifact_index(run_id))]

    def save_snapshot(
        self, run_id: str, snapshot_id: str, document: dict[str, Any]
    ) -> None:
        self._write(self._run_dir(run_id) / "snapshots" / f"{self._id(snapshot_id)}.json", document)

    def load_snapshot(self, run_id: str, snapshot_id: str) -> dict[str, Any]:
        return self._read(
            self._run_dir(run_id) / "snapshots" / f"{self._id(snapshot_id)}.json"
        )

    def _run_dir(self, run_id: str) -> Path:
        return self.root / "runs" / self._id(run_id)

    @staticmethod
    def _id(value: str) -> str:
        if not SAFE_ID.fullmatch(value):
            raise StoreError("unsafe or invalid record identifier")
        return value

    @staticmethod
    def _read(path: Path) -> dict[str, Any]:
        try:
            with path.open(encoding="utf-8") as handle:
                value = json.load(handle)
        except (OSError, json.JSONDecodeError) as error:
            raise StoreError(f"unable to read record {path.name}") from error
        if not isinstance(value, dict):
            raise StoreError(f"record {path.name} is not a JSON object")
        return value

    @staticmethod
    def _write(path: Path, document: dict[str, Any]) -> None:
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        os.chmod(path.parent, 0o700)
        try:
            with NamedTemporaryFile(
                "w", encoding="utf-8", dir=path.parent, delete=False
            ) as handle:
                json.dump(document, handle, indent=2, ensure_ascii=False)
                handle.write("\n")
                temporary = Path(handle.name)
            os.chmod(temporary, 0o600)
            os.replace(temporary, path)
        except (OSError, TypeError, ValueError) as error:
            raise StoreError(f"unable to write record {path.name}") from error
