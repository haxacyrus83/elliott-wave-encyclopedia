"""Shared runtime logging, canonical ResultStatus, secret redaction, and manifests."""
from __future__ import annotations

import hashlib
import json
import logging
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SENSITIVE_KEYS = frozenset({
    "api_key", "apikey", "token", "access_token", "password",
    "secret", "pat", "github_pat", "gemini_api_key",
})

_KEY_PATTERNS = (
    (re.compile(r"AIza[0-9A-Za-z_-]{20,}"), "[REDACTED_GOOGLE_KEY]"),
    (re.compile(r"ghp_[0-9A-Za-z]{20,}"), "[REDACTED_GITHUB_TOKEN]"),
    (re.compile(r"github_pat_[0-9A-Za-z_]{20,}"), "[REDACTED_GITHUB_PAT]"),
)


class ResultStatus:
    PASS = "PASS"
    FAIL = "FAIL"
    UNKNOWN = "UNKNOWN"
    NOT_APPLICABLE = "NOT_APPLICABLE"
    VALID = frozenset({PASS, FAIL, UNKNOWN, NOT_APPLICABLE})


def normalize_result_status(status: str | None) -> str:
    if status in ResultStatus.VALID:
        return str(status)
    return ResultStatus.UNKNOWN


def redact_secrets(value: Any) -> Any:
    if isinstance(value, str):
        out = value
        for pattern, replacement in _KEY_PATTERNS:
            out = pattern.sub(replacement, out)
        return out
    if isinstance(value, dict):
        cleaned = {}
        for k, v in value.items():
            if str(k).lower() in SENSITIVE_KEYS:
                cleaned[k] = "[REDACTED]"
            else:
                cleaned[k] = redact_secrets(v)
        return cleaned
    if isinstance(value, list):
        return [redact_secrets(item) for item in value]
    return value


class _JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "timestamp_utc": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            "level": record.levelname,
            "logger": record.name,
            "message": redact_secrets(record.getMessage()),
        }
        return json.dumps(payload, ensure_ascii=False)


def get_logger(name: str = "elliott_agent") -> logging.Logger:
    logger = logging.getLogger(name)
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(_JsonFormatter())
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
        logger.propagate = False
    return logger


def reproducibility_manifest(
    root: Path,
    data_hash: str | None = None,
    model_name: str | None = None,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    root = Path(root).resolve()
    reg_path = root / "rules" / "elliott_rules.v1.json"
    reg_version = "UNKNOWN"
    reg_status = "UNKNOWN"
    rule_count = 0
    if reg_path.is_file():
        reg = json.loads(reg_path.read_text(encoding="utf-8"))
        reg_version = reg.get("schema_version", "UNKNOWN")
        reg_status = reg.get("registry_status", "UNKNOWN")
        rule_count = len(reg.get("rules", []))

    git_sha = "UNAVAILABLE"
    try:
        res = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "HEAD"],
            capture_output=True, text=True, check=True,
        )
        git_sha = res.stdout.strip() or "UNAVAILABLE"
    except Exception:
        pass

    return {
        "timestamp_utc": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "git_commit": git_sha,
        "registry_schema_version": reg_version,
        "registry_status": reg_status,
        "registry_rule_count": rule_count,
        "data_hash": data_hash,
        "model_name": model_name,
        "extra": redact_secrets(extra or {}),
    }


def canonical_sha256(payload: Any) -> str:
    raw = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def parse_aware_datetime(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        dt = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except (ValueError, OverflowError):
        return None
    return dt if dt.tzinfo is not None else None


def to_utc_iso(value: Any) -> Any:
    dt = parse_aware_datetime(value)
    if dt is None:
        return value
    return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
