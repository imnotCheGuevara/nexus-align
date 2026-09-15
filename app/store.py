"""Small local JSON store for repeatable Nexus Align demo runs."""

from __future__ import annotations

import json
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
        self._write(self._run_dir(run_id) / "artifacts" / f"{self._id(artifact_id)}.json", document)

    def load_artifacts(self, run_id: str) -> list[dict[str, Any]]:
        directory = self._run_dir(run_id) / "artifacts"
        if not directory.exists():
            return []
        return [self._read(path) for path in sorted(directory.glob("*.json"))]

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
