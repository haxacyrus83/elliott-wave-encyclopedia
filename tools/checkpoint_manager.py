"""Crash-safe, Drive-backed checkpoints for long-running Colab jobs.

Checkpoint records are atomic JSON documents keyed by validated job IDs.
They contain progress metadata only; callers decide what artifacts are safe to
resume and must make each stage idempotent.
"""
from __future__ import annotations

import json
import os
import re
import uuid
from pathlib import Path
from typing import Any

_JOB_ID = re.compile(r"^[A-Za-z0-9-]{1,100}$")


class CheckpointManager:
    def __init__(self, root: str | Path) -> None:
        self.root = Path(root) / "checkpoints"
        self.root.mkdir(parents=True, exist_ok=True)

    def _path(self, job_id: str) -> Path:
        if not _JOB_ID.fullmatch(str(job_id)):
            raise ValueError("Invalid job_id")
        return self.root / f"{job_id}.json"

    def save(self, job_id: str, stage: str, state: dict[str, Any],
             completed: bool = False) -> dict[str, Any]:
        if not stage or len(stage) > 120 or not isinstance(state, dict):
            raise ValueError("stage and dictionary state are required")
        path = self._path(job_id)
        previous = self.load(job_id) or {}
        record = {
            "schema_version": "colab-checkpoint.v1",
            "job_id": job_id,
            "stage": stage,
            "state": state,
            "completed": bool(completed),
            "revision": int(previous.get("revision", 0)) + 1,
        }
        tmp = path.with_name(f".{path.name}.{uuid.uuid4().hex}.tmp")
        tmp.write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        os.replace(tmp, path)
        return record

    def load(self, job_id: str) -> dict[str, Any] | None:
        path = self._path(job_id)
        try:
            value = json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return None
        if not isinstance(value, dict) or value.get("job_id") != job_id:
            raise ValueError("Checkpoint is malformed or has mismatched job_id")
        if value.get("schema_version") != "colab-checkpoint.v1":
            raise ValueError("Unsupported checkpoint schema")
        return value

    def clear(self, job_id: str) -> bool:
        path = self._path(job_id)
        if not path.exists():
            return False
        path.unlink()
        return True
