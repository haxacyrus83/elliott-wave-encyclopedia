"""Allow-listed execution layer for jobs claimed by the Colab Drive worker."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from tools.artifact_store import ArtifactStore
from tools.automated_pipeline_runner import run_market_analysis_job
from tools.colab_ops_runner import run_ops_cycle
from tools.job_queue import DriveJobQueue
from tools.checkpoint_manager import CheckpointManager
from tools.training_dataset_builder import export_dataset_bundle


def execute_job(job: dict[str, Any], repo_root: str | Path, store_dir: str | Path,
                drive_root: str | Path) -> dict[str, Any]:
    root, store, drive = Path(repo_root).resolve(), Path(store_dir), Path(drive_root)
    kind, payload = job.get("job_type"), job.get("payload") or {}
    if kind == "ops_cycle":
        return run_ops_cycle(root=root, store_dir=store, backup_dir=drive,
                             run_unittest=bool(payload.get("run_unittest", False)),
                             restore_first=bool(payload.get("restore_first", True)))
    if kind == "dataset_export":
        return export_dataset_bundle(root, store_dir=store, backup_dir=drive)
    if kind == "market_analysis_csv":
        inbox = (drive / "inbox").resolve()
        source = (inbox / str(payload.get("filename", ""))).resolve()
        if source.parent != inbox or not source.is_file() or source.suffix.lower() != ".csv":
            raise ValueError("CSV job must name an existing .csv directly inside Drive inbox/")
        metadata = payload.get("metadata") or {"instrument": source.stem}
        return run_market_analysis_job(
            csv_source=source, metadata=metadata,
            threshold_pct=float(payload.get("threshold_pct", 6.0)),
            store_dir=store, backup_dir=drive, job_name=source.stem,
            master_root=drive / "master" if payload.get("master_agent") is True else None,
        )
    raise ValueError(f"Unsupported job type: {kind}")


def process_one(queue: DriveJobQueue, repo_root: str | Path, store_dir: str | Path,
                drive_root: str | Path, worker_id: str = "colab-worker") -> dict[str, Any] | None:
    job = queue.claim_next(worker_id=worker_id)
    if job is None:
        return None
    checkpoints = CheckpointManager(drive_root)
    job_id = job["job_id"]
    try:
        checkpoints.save(job_id, "claimed", {
            "worker_id": worker_id, "attempt": job.get("attempt", 1),
            "job_type": job.get("job_type"),
        })
        checkpoints.save(job_id, "execution_started", {"job_type": job.get("job_type")})
        result = execute_job(job, repo_root, store_dir, drive_root)
        checkpoints.save(job_id, "execution_finished", {
            "result_status": result.get("status", "UNKNOWN"),
        }, completed=True)
        queue.complete(job_id, {"status": result.get("status", "UNKNOWN"), "output": result})
        return {"job_id": job_id, "status": "completed", "result": result}
    except Exception as exc:
        message = f"{type(exc).__name__}: {exc}"
        checkpoints.save(job_id, "execution_failed", {"error": message})
        queue.fail(job_id, message)
        return {"job_id": job_id, "status": "failed", "error": message}
