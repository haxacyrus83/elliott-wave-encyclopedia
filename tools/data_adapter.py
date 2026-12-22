#!/usr/bin/env python3
"""Market-data ingestion, Chapter 74 metadata contract, and snapshot persistence.

Normalizes CSV/JSON OHLCV inputs into UTC ISO-8601 bars without silently
repairing, dropping, or reordering invalid records, then delegates local
integrity verification to tools.ohlcv_integrity_gate.validate_ohlcv.
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from tools.ohlcv_integrity_gate import finite, validate_ohlcv

DEFAULT_METADATA = {
    "instrument": "UNSPECIFIED",
    "venue": "UNSPECIFIED",
    "asset_class": "UNSPECIFIED",
    "market_type": "unspecified",
    "timeframe": "UNSPECIFIED",
    "price_scale": "linear",
    "price_domain": "positive",
    "adjustment_policy": "unspecified",
    "roll_policy": "unspecified",
    "volume_type": "unspecified",
    "interval_seconds": None,
}


def _to_utc_iso(value: Any) -> Any:
    if not isinstance(value, str) or not value.strip():
        return value
    try:
        dt = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        return value
    if dt.tzinfo is None:
        return value
    return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def _canonical_sha256(obj: Any) -> str:
    raw = json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def normalize_ohlcv_bars(
    bars: list[dict[str, Any]],
    metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    if not isinstance(bars, list):
        raise ValueError("bars must be a list")

    meta = {**DEFAULT_METADATA, **(metadata or {})}
    normalized_bars: list[dict[str, Any]] = []
    for bar in bars:
        if not isinstance(bar, dict):
            normalized_bars.append(bar)
            continue
        item: dict[str, Any] = {
            "timestamp": _to_utc_iso(bar.get("timestamp")),
        }
        for key in ("open", "high", "low", "close"):
            num = finite(bar.get(key))
            item[key] = num if num is not None else bar.get(key)
        if "volume" in bar and bar["volume"] is not None:
            vol = finite(bar.get("volume"))
            item["volume"] = vol if vol is not None else bar.get("volume")
        normalized_bars.append(item)

    gate_payload: dict[str, Any] = {
        "bars": normalized_bars,
        "price_domain": meta["price_domain"],
    }
    if meta.get("interval_seconds") is not None:
        gate_payload["interval_seconds"] = meta["interval_seconds"]

    quality = validate_ohlcv(gate_payload)
    raw_hash = _canonical_sha256(bars)
    norm_hash = _canonical_sha256(normalized_bars)

    return {
        "schema_version": "ohlcv-snapshot.v1",
        "status": quality["status"],
        "metadata": meta,
        "raw_data_hash": raw_hash,
        "normalized_data_hash": norm_hash,
        "bar_count": len(normalized_bars),
        "data_quality": quality,
        "bars": normalized_bars,
    }


def load_ohlcv_csv(
    csv_source: str | Path,
    metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    if isinstance(csv_source, Path):
        text = csv_source.read_text(encoding="utf-8")
    elif "\n" not in csv_source and Path(csv_source).is_file():
        text = Path(csv_source).read_text(encoding="utf-8")
    else:
        text = csv_source

    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        raise ValueError("CSV source has no header row")
    field_map = {name: name.strip().lower() for name in reader.fieldnames if name is not None}
    bars: list[dict[str, Any]] = []
    for row in reader:
        cleaned = {field_map[k]: (v.strip() if isinstance(v, str) else v) for k, v in row.items() if k in field_map}
        if cleaned.get("volume") == "":
            cleaned["volume"] = None
        bars.append(cleaned)
    return normalize_ohlcv_bars(bars, metadata=metadata)


def save_snapshot(snapshot: dict[str, Any], path: Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(snapshot, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)
    return path


def load_snapshot(path: Path) -> dict[str, Any]:
    snapshot = json.loads(Path(path).read_text(encoding="utf-8"))
    expected = snapshot.get("normalized_data_hash")
    actual = _canonical_sha256(snapshot.get("bars", []))
    if expected != actual:
        raise ValueError("snapshot integrity mismatch: normalized_data_hash failed verification")
    return snapshot
