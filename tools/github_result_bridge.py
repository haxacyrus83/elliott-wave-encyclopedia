"""Publish compact Colab job outcomes to the feature branch via GitHub Contents API.

The caller supplies a short-lived or fine-grained repository token. Tokens are
never persisted, included in the result document, or written to logs.
"""
from __future__ import annotations

import base64
import json
import re
import urllib.error
import urllib.request
from typing import Any

REPOSITORY = "haxacyrus83/elliott-wave-encyclopedia"
BRANCH = "feature/colab-hybrid-agent-bootstrap"
JOB_ID_RE = re.compile(r"^[A-Za-z0-9-]{1,100}$")
ALLOWED_STATUSES = {"completed", "failed"}


def publish_job_result(
    job_id: str,
    status: str,
    outcome: dict[str, Any],
    token: str,
    *,
    repository: str = REPOSITORY,
    branch: str = BRANCH,
    opener: Any = urllib.request.urlopen,
) -> dict[str, Any]:
    """Create one immutable result JSON file on the selected branch."""
    if not JOB_ID_RE.fullmatch(str(job_id)):
        raise ValueError("Invalid job_id")
    if status not in ALLOWED_STATUSES:
        raise ValueError("status must be completed or failed")
    if not isinstance(outcome, dict):
        raise TypeError("outcome must be a dictionary")
    if not token or not token.strip():
        raise ValueError("A GitHub token is required")
    if repository.count("/") != 1 or any(part in repository for part in ("..", " ")):
        raise ValueError("Invalid repository")

    document = {
        "schema_version": "colab-job-result.v1",
        "job_id": job_id,
        "status": status,
        "outcome": outcome,
    }
    encoded = base64.b64encode(
        (json.dumps(document, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    ).decode("ascii")
    path = f"job_results/{status}/{job_id}.json"
    url = f"https://api.github.com/repos/{repository}/contents/{path}"
    body = json.dumps({
        "message": f"Publish Colab result for {job_id}",
        "content": encoded,
        "branch": branch,
    }).encode("utf-8")
    request = urllib.request.Request(
        url,
        data=body,
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {token.strip()}",
            "X-GitHub-Api-Version": "2022-11-28",
            "Content-Type": "application/json",
            "User-Agent": "elliott-colab-job-worker",
        },
        method="PUT",
    )
    try:
        with opener(request, timeout=30) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        # Do not include request headers or token in the raised error.
        detail = exc.read().decode("utf-8", errors="replace")[:1000]
        raise RuntimeError(f"GitHub result publish failed ({exc.code}): {detail}") from None
    commit = (payload.get("commit") or {}).get("sha")
    if not commit:
        raise RuntimeError("GitHub accepted no commit SHA for the result")
    return {"status": "PUBLISHED", "path": path, "commit_sha": commit}
