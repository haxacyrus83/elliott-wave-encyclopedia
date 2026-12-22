"""Persistent atomic artifact store with SHA-256 verification and Drive backup/recovery."""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from tools.runtime_logging import redact_secrets


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def write_json_atomic(path: Path, payload: Any) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    safe_payload = redact_secrets(payload)
    raw = (json.dumps(safe_payload, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    tmp.write_bytes(raw)
    tmp.replace(path)
    return path


class ArtifactStore:
    """Manages persistent versioned artifacts and optional Drive backup/recovery."""

    def __init__(self, store_dir: Path, backup_dir: Path | None = None) -> None:
        self.store_dir = Path(store_dir)
        self.backup_dir = Path(backup_dir) if backup_dir is not None else None
        self.store_dir.mkdir(parents=True, exist_ok=True)
        self.manifest_path = self.store_dir / "artifact_manifest.json"

    def _load_manifest(self) -> dict[str, Any]:
        if self.manifest_path.is_file():
            return json.loads(self.manifest_path.read_text(encoding="utf-8"))
        return {"schema_version": "artifact-manifest.v1", "artifacts": {}}

    def save_artifact(self, category: str, name: str, payload: Any) -> dict[str, Any]:
        if not category.strip() or not name.strip():
            raise ValueError("category and name must be non-empty")
        safe_name = name if name.endswith(".json") else f"{name}.json"
        rel = f"{category}/{safe_name}"
        target = self.store_dir / rel
        write_json_atomic(target, payload)
        digest = _sha256_bytes(target.read_bytes())

        manifest = self._load_manifest()
        manifest["artifacts"][rel] = {
            "sha256": digest,
            "updated_at_utc": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            "size_bytes": target.stat().st_size,
        }
        write_json_atomic(self.manifest_path, manifest)
        return {"relative_path": rel, "sha256": digest, "path": str(target)}

    def save_raw_artifact(self, category: str, filename: str, raw_text: str) -> dict[str, Any]:
        if not category.strip() or not filename.strip():
            raise ValueError("category and filename must be non-empty")
        rel = f"{category}/{filename}"
        target = self.store_dir / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        tmp = target.with_name(f".{target.name}.{os.getpid()}.tmp")
        raw_bytes = raw_text.encode("utf-8")
        tmp.write_bytes(raw_bytes)
        tmp.replace(target)
        digest = _sha256_bytes(target.read_bytes())
        manifest = self._load_manifest()
        manifest["artifacts"][rel] = {
            "sha256": digest,
            "updated_at_utc": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            "size_bytes": target.stat().st_size,
        }
        write_json_atomic(self.manifest_path, manifest)
        return {"relative_path": rel, "sha256": digest, "path": str(target)}

    def load_artifact(self, category: str, name: str, verify_hash: bool = True) -> Any:
        safe_name = name if name.endswith(".json") else f"{name}.json"
        rel = f"{category}/{safe_name}"
        target = self.store_dir / rel
        if not target.is_file():
            raise FileNotFoundError(f"Artifact not found: {rel}")
        raw = target.read_bytes()
        if verify_hash:
            manifest = self._load_manifest()
            rec = manifest.get("artifacts", {}).get(rel)
            if not rec or _sha256_bytes(raw) != rec["sha256"]:
                raise ValueError(f"Artifact integrity check failed for {rel}")
        return json.loads(raw.decode("utf-8"))

    def list_artifacts(self, category: str | None = None) -> list[str]:
        manifest = self._load_manifest()
        keys = sorted(manifest.get("artifacts", {}).keys())
        if category is None:
            return keys
        prefix = f"{category}/"
        return [k for k in keys if k.startswith(prefix)]

    def backup_to_drive(self) -> dict[str, Any]:
        if self.backup_dir is None:
            raise ValueError("backup_dir is not configured")
        self.backup_dir.mkdir(parents=True, exist_ok=True)
        manifest = self._load_manifest()
        copied = []
        for rel in sorted(manifest.get("artifacts", {}).keys()):
            src = self.store_dir / rel
            dst = self.backup_dir / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            copied.append(rel)
        if self.manifest_path.is_file():
            shutil.copy2(self.manifest_path, self.backup_dir / self.manifest_path.name)
        return {"status": "PASS", "backed_up_count": len(copied), "files": copied}

    def restore_from_drive(self, verify_hash: bool = True) -> dict[str, Any]:
        if self.backup_dir is None:
            raise ValueError("backup_dir is not configured")
        backup_manifest = self.backup_dir / "artifact_manifest.json"
        if not backup_manifest.is_file():
            return {"status": "UNKNOWN", "restored_count": 0, "reason": "backup manifest not found"}
        manifest = json.loads(backup_manifest.read_text(encoding="utf-8"))
        restored = []
        for rel, rec in sorted(manifest.get("artifacts", {}).items()):
            src = self.backup_dir / rel
            if not src.is_file():
                raise FileNotFoundError(f"Missing backup artifact: {rel}")
            if verify_hash and _sha256_bytes(src.read_bytes()) != rec["sha256"]:
                raise ValueError(f"Backup checksum mismatch for {rel}")
            dst = self.store_dir / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            restored.append(rel)
        shutil.copy2(backup_manifest, self.manifest_path)
        return {"status": "PASS", "restored_count": len(restored), "files": restored}
