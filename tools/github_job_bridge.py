"""Import allow-listed GitHub job request files into the Colab Drive queue."""
from __future__ import annotations

import json
import os
import uuid
from pathlib import Path
from typing import Any

from tools.job_queue import DriveJobQueue

ALLOWED_JOB_TYPES = {"ops_cycle", "market_analysis_csv", "dataset_export"}


def import_github_job_requests(
    repo_root: str | Path,
    drive_root: str | Path,
    queue: DriveJobQueue | None = None,
) -> dict[str, Any]:
    """Import job_requests/pending/*.json once, recording IDs durably in Drive."""
    repo = Path(repo_root).resolve()
    drive = Path(drive_root).resolve()
    q = queue or DriveJobQueue(drive)
    inbox = repo / "job_requests" / "pending"
    marker = drive / "github_bridge" / "imported_ids.json"
    marker.parent.mkdir(parents=True, exist_ok=True)
    try:
        imported = json.loads(marker.read_text(encoding="utf-8"))
        if not isinstance(imported, list):
            imported = []
    except (OSError, json.JSONDecodeError):
        imported = []
    known = {str(x) for x in imported}
    newly_imported: list[str] = []
    skipped: list[str] = []

    for path in sorted(inbox.glob("*.json")) if inbox.is_dir() else []:
        try:
            request = json.loads(path.read_text(encoding="utf-8"))
            job_id = str(request["job_id"])
            job_type = str(request["job_type"])
            payload = request.get("payload", {})
            if job_id in known:
                skipped.append(job_id)
                continue
            if job_type not in ALLOWED_JOB_TYPES or not isinstance(payload, dict):
                raise ValueError("Unsupported job type or payload")
            if len(job_id) > 100 or not job_id.replace("-", "").isalnum():
                raise ValueError("Invalid job_id")
            try:
                q.enqueue(job_type, payload, job_id=job_id)
            except FileExistsError:
                # The queue already contains this ID; mark it imported, never duplicate it.
                pass
            known.add(job_id)
            newly_imported.append(job_id)
        except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
            raise ValueError(f"Invalid GitHub job request {path.name}: {exc}") from exc

    tmp = marker.with_name(f".{marker.name}.{uuid.uuid4().hex}.tmp")
    tmp.write_text(json.dumps(sorted(known), indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, marker)
    return {
        "status": "PASS",
        "imported_count": len(newly_imported),
        "imported_job_ids": newly_imported,
        "already_seen_count": len(skipped),
        "pending_count": len(q.list_jobs("pending")),
        "marker_path": str(marker),
    }
