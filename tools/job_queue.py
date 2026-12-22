"""Drive-backed, filesystem-atomic job queue for a Colab worker.

The queue is designed for a single active Colab worker. GitHub Actions may
publish job specifications as repository artifacts or commits; Colab polls the
Drive queue and writes durable results there. No credentials are stored in jobs.
"""
from __future__ import annotations

import json
import os
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


STATUSES = ("pending", "running", "completed", "failed")


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _atomic_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.{uuid.uuid4().hex}.tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)


class DriveJobQueue:
    """Persistent queue backed by a mounted Drive directory."""

    def __init__(self, root: str | Path, lease_seconds: int = 6 * 60 * 60) -> None:
        self.root = Path(root)
        self.lease_seconds = max(60, int(lease_seconds))
        for status in STATUSES:
            (self.root / status).mkdir(parents=True, exist_ok=True)

    def enqueue(self, job_type: str, payload: dict[str, Any] | None = None,
                job_id: str | None = None) -> dict[str, Any]:
        if job_type not in {"ops_cycle", "market_analysis_csv", "dataset_export"}:
            raise ValueError(f"Unsupported job_type: {job_type}")
        jid = job_id or uuid.uuid4().hex
        if not jid.replace("-", "").isalnum():
            raise ValueError("job_id must be alphanumeric with optional hyphens")
        target = self.root / "pending" / f"{jid}.json"
        if any((self.root / s / target.name).exists() for s in STATUSES):
            raise FileExistsError(f"Job already exists: {jid}")
        record = {
            "schema_version": "colab-job.v1", "job_id": jid, "job_type": job_type,
            "payload": payload or {}, "status": "pending", "attempt": 0,
            "created_at_utc": _utc_now(), "updated_at_utc": _utc_now(),
        }
        _atomic_json(target, record)
        return record

    def recover_stale(self, now_epoch: float | None = None) -> list[str]:
        now = time.time() if now_epoch is None else now_epoch
        recovered: list[str] = []
        for path in sorted((self.root / "running").glob("*.json")):
            try:
                record = json.loads(path.read_text(encoding="utf-8"))
                claimed = float(record.get("claimed_at_epoch", path.stat().st_mtime))
                if now - claimed >= self.lease_seconds:
                    record.update(status="pending", updated_at_utc=_utc_now(),
                                  recovery_reason="expired_worker_lease")
                    record.pop("claimed_at_epoch", None)
                    _atomic_json(self.root / "pending" / path.name, record)
                    path.unlink(missing_ok=True)
                    recovered.append(record["job_id"])
            except (OSError, ValueError, KeyError, json.JSONDecodeError):
                continue
        return recovered

    def claim_next(self, worker_id: str = "colab-worker") -> dict[str, Any] | None:
        self.recover_stale()
        for path in sorted((self.root / "pending").glob("*.json")):
            running = self.root / "running" / path.name
            try:
                # Same-filesystem rename is the atomic claim operation.
                os.replace(path, running)
            except FileNotFoundError:
                continue
            record = json.loads(running.read_text(encoding="utf-8"))
            record.update(status="running", worker_id=worker_id,
                          attempt=int(record.get("attempt", 0)) + 1,
                          claimed_at_epoch=time.time(), updated_at_utc=_utc_now())
            _atomic_json(running, record)
            return record
        return None

    def complete(self, job_id: str, result: dict[str, Any]) -> dict[str, Any]:
        return self._finish(job_id, "completed", result=result)

    def fail(self, job_id: str, error: str, retry: bool = False) -> dict[str, Any]:
        return self._finish(job_id, "pending" if retry else "failed",
                            error=str(error)[:4000], retry=retry)

    def _finish(self, job_id: str, status: str, **fields: Any) -> dict[str, Any]:
        path = self.root / "running" / f"{job_id}.json"
        if not path.is_file():
            raise FileNotFoundError(f"Running job not found: {job_id}")
        record = json.loads(path.read_text(encoding="utf-8"))
        record.update(status=status, updated_at_utc=_utc_now(), **fields)
        if status == "pending":
            record.pop("claimed_at_epoch", None)
            target = self.root / "pending" / path.name
        else:
            target = self.root / status / path.name
        _atomic_json(target, record)
        path.unlink(missing_ok=True)
        return record

    def list_jobs(self, status: str = "pending") -> list[dict[str, Any]]:
        if status not in STATUSES:
            raise ValueError(f"Unknown status: {status}")
        result = []
        for path in sorted((self.root / status).glob("*.json")):
            try:
                result.append(json.loads(path.read_text(encoding="utf-8")))
            except (OSError, json.JSONDecodeError):
                continue
        return result
