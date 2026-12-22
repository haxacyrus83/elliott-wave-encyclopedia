#!/usr/bin/env python3
"""Builds versioned JSONL evaluation & future-training datasets without model training.

Combines registry rule fixtures (positive/negative/boundary/unknown), Chapter 71
benchmark & adversarial analyst-independence cases, and causal replay prefixes
into reproducible JSONL artifacts persisted via tools.artifact_store.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from tools.artifact_store import ArtifactStore
from tools.benchmark_runner import export_training_examples, run_benchmark_suite
from tools.replay_engine import run_causal_replay
from tools.runtime_logging import reproducibility_manifest


def build_training_dataset_records(root: Path = ROOT_DIR) -> list[dict[str, Any]]:
    root = Path(root).resolve()
    records: list[dict[str, Any]] = []

    reg_ds = export_training_examples(root)
    for item in reg_ds["examples"]:
        records.append({
            "record_id": f"REG::{item['example_id']}",
            "source_suite": "RULE_REGISTRY_V1",
            "school": item["school"],
            "rule_id": item["rule_id"],
            "case_type": item["case_type"],
            "prompt": item["prompt"],
            "expected_status": item["expected_status"],
            "verification_status": item["verification_status"],
        })

    bench = run_benchmark_suite(root)
    for c in bench["cases"]:
        records.append({
            "record_id": f"BENCH::{c['case_id']}",
            "source_suite": "CHAPTER_71_BENCHMARK",
            "category": c["category"],
            "expected_passed": c["passed"],
        })

    sample_bars = [
        {
            "timestamp": f"2026-01-{i + 1:02d}T00:00:00Z",
            "open": p, "high": p * 1.005, "low": p * 0.995, "close": p, "volume": 1000,
        }
        for i, p in enumerate([110, 100, 120, 108, 145, 130, 153, 140])
    ]
    replay = run_causal_replay(sample_bars, threshold_pct=3.0, school_profiles=["CLASSICAL"])
    for step in replay["steps"]:
        records.append({
            "record_id": f"REPLAY::IDX_{step['as_of_index']}",
            "source_suite": "CAUSAL_REPLAY_PREFIX",
            "school": "CLASSICAL",
            "as_of_index": step["as_of_index"],
            "as_of_timestamp": step["as_of_timestamp"],
            "confirmed_pivot_count": step["confirmed_pivot_count"],
            "monowave_count": step["monowave_count"],
            "active_scenario_count": step["active_scenario_count"],
        })

    return records


def export_dataset_bundle(
    root: Path = ROOT_DIR,
    store_dir: Path | None = None,
    backup_dir: Path | None = None,
) -> dict[str, Any]:
    root = Path(root).resolve()
    records = build_training_dataset_records(root)
    jsonl_text = "\n".join(json.dumps(r, ensure_ascii=False) for r in records) + "\n"
    jsonl_sha256 = hashlib.sha256(jsonl_text.encode("utf-8")).hexdigest()

    meta: dict[str, Any] = {
        "artifact_type": "EVALUATION_AND_SUPERVISED_TRAINING_DATASET_ONLY_NO_MODEL_TRAINING",
        "record_count": len(records),
        "jsonl_sha256": jsonl_sha256,
        "manifest": reproducibility_manifest(root, data_hash=jsonl_sha256),
    }

    if store_dir is not None:
        store_dir = Path(store_dir)
        ds_dir = store_dir / "datasets"
        ds_dir.mkdir(parents=True, exist_ok=True)
        jsonl_path = ds_dir / "elliott_eval_dataset.v1.jsonl"
        tmp = jsonl_path.with_suffix(".tmp")
        tmp.write_text(jsonl_text, encoding="utf-8")
        tmp.replace(jsonl_path)

        store = ArtifactStore(store_dir, backup_dir=backup_dir)
        saved = store.save_artifact("datasets", "elliott_eval_dataset_manifest", meta)
        meta["jsonl_path"] = str(jsonl_path)
        meta["manifest_artifact"] = saved
        if backup_dir is not None:
            bk_ds = Path(backup_dir) / "datasets"
            bk_ds.mkdir(parents=True, exist_ok=True)
            (bk_ds / "elliott_eval_dataset.v1.jsonl").write_text(jsonl_text, encoding="utf-8")
            meta["backup"] = store.backup_to_drive()

    return meta


def main() -> None:
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path.cwd()
    out_dir = Path(sys.argv[2]) if len(sys.argv) > 2 else None
    print(json.dumps(export_dataset_bundle(root, store_dir=out_dir), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
