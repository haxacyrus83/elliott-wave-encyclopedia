#!/usr/bin/env python3
"""Automated Elliott Wave infrastructure ops, health monitoring & Drive backup runner."""
from __future__ import annotations

import argparse
import importlib.util
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from tools.artifact_store import ArtifactStore
from tools.automated_pipeline_runner import run_market_analysis_job, smoke_test_bars
from tools.benchmark_runner import run_benchmark_suite
from tools.knowledge_index import audit_knowledge_consistency, build_knowledge_index, save_knowledge_index
from tools.runtime_logging import get_logger, reproducibility_manifest
from tools.training_dataset_builder import export_dataset_bundle
from tools.validate_internal_links import validate_tree


def run_ops_cycle(
    root: Path = ROOT_DIR,
    store_dir: Path = Path("/tmp/ew_ops_store"),
    backup_dir: Path | None = None,
    run_unittest: bool = True,
    restore_first: bool = False,
    run_market_smoke: bool = True,
) -> dict[str, Any]:
    root = Path(root).resolve()
    store_dir = Path(store_dir)
    logger = get_logger("elliott_ops")
    store = ArtifactStore(store_dir, backup_dir=backup_dir)

    restore_info: dict[str, Any] | None = None
    if restore_first and backup_dir is not None:
        try:
            restore_info = store.restore_from_drive()
        except Exception as exc:
            restore_info = {"status": "RESTORE_ERROR", "restored_count": 0, "reason": str(exc)}
            logger.warning(f"Drive restore recovered with error: {exc}")

    chunks = build_knowledge_index(root)
    idx_meta = save_knowledge_index(chunks, store_dir / "knowledge" / "knowledge_index.json")
    knowledge_audit = audit_knowledge_consistency(root)
    link_errors = validate_tree(root)

    reg_res = subprocess.run(
        [sys.executable, str(root / "tools" / "validate_rule_registry.py"), str(root / "rules" / "elliott_rules.v1.json")],
        cwd=root, capture_output=True, text=True,
    )
    schema_status = "SKIPPED_NO_JSONSCHEMA"
    if importlib.util.find_spec("jsonschema") is not None:
        sch_res = subprocess.run([sys.executable, str(root / "tools" / "validate_rule_schema.py")], cwd=root, capture_output=True, text=True)
        schema_status = "PASS" if sch_res.returncode == 0 else "FAIL"

    benchmark = run_benchmark_suite(root)
    store.save_artifact("reports", "benchmark_report", benchmark)

    dataset_meta = export_dataset_bundle(root, store_dir=store_dir, backup_dir=backup_dir)

    market_smoke: dict[str, Any] | None = None
    if run_market_smoke:
        market_smoke = run_market_analysis_job(
            bars=smoke_test_bars(),
            metadata={"instrument": "SMOKE_SYNTHETIC", "timeframe": "1d"},
            threshold_pct=6.0,
            store_dir=store_dir,
            backup_dir=None,
            job_name="ops_smoke",
        )

    unittest_status = "SKIPPED"
    if run_unittest:
        ut = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"], cwd=root, capture_output=True, text=True)
        unittest_status = "PASS" if ut.returncode == 0 else "FAIL"

    overall_ok = (
        len(link_errors) == 0
        and reg_res.returncode == 0
        and schema_status in ("PASS", "SKIPPED_NO_JSONSCHEMA")
        and benchmark["all_passed"]
        and (market_smoke is None or market_smoke["status"] == "PASS")
        and unittest_status in ("PASS", "SKIPPED")
    )

    report = {
        "status": "PASS" if overall_ok else "FAIL",
        "restore": restore_info,
        "knowledge": {"indexed_chunks": idx_meta["chunk_count"], "sha256": idx_meta["sha256"], "audit": knowledge_audit},
        "markdown_link_errors": link_errors,
        "registry_validation": "PASS" if reg_res.returncode == 0 else "FAIL",
        "schema_validation": schema_status,
        "benchmark": {
            "total_cases": benchmark["total_cases"],
            "passed_cases": benchmark["passed_cases"],
            "pass_rate": benchmark["pass_rate"],
            "elapsed_ms": benchmark["elapsed_ms"],
        },
        "market_smoke": {
            "status": market_smoke["status"],
            "multidegree_status": market_smoke["multidegree_status"],
            "no_lookahead_verified": market_smoke["no_lookahead_verified"],
        } if market_smoke else None,
        "dataset": {"record_count": dataset_meta["record_count"], "jsonl_sha256": dataset_meta["jsonl_sha256"]},
        "unittest": unittest_status,
        "manifest": reproducibility_manifest(root, data_hash=dataset_meta["jsonl_sha256"]),
    }
    store.save_artifact("reports", "ops_health_report", report)
    if backup_dir is not None:
        report["drive_backup"] = store.backup_to_drive()
    logger.info(f"Ops cycle finished status={report['status']} benchmark={benchmark['passed_cases']}/{benchmark['total_cases']}")
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description="Elliott Wave Infrastructure Ops Runner")
    parser.add_argument("--root", type=Path, default=ROOT_DIR)
    parser.add_argument("--store-dir", type=Path, default=Path("/tmp/ew_ops_store"))
    parser.add_argument("--backup-dir", type=Path, default=None)
    parser.add_argument("--skip-unittest", action="store_true")
    parser.add_argument("--restore", action="store_true")
    args = parser.parse_args()

    rep = run_ops_cycle(
        root=args.root,
        store_dir=args.store_dir,
        backup_dir=args.backup_dir,
        run_unittest=not args.skip_unittest,
        restore_first=args.restore,
    )
    print(json.dumps(rep, ensure_ascii=False, indent=2))
    return 0 if rep["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
