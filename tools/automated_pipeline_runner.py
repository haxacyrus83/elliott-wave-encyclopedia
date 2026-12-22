#!/usr/bin/env python3
"""Automated end-to-end OHLCV ingestion, multidegree discovery, replay & invalidation monitor."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from tools.artifact_store import ArtifactStore
from tools.data_adapter import load_ohlcv_csv, normalize_ohlcv_bars
from tools.elliott_structural_pipeline import run_structural_pipeline
from tools.replay_engine import run_causal_replay
from tools.runtime_logging import get_logger, reproducibility_manifest


def smoke_test_bars() -> list[dict[str, Any]]:
    closes = [110, 100, 120, 113, 116, 108, 118, 112, 135, 128, 145, 137, 141, 130, 153, 140]
    return [
        {
            "timestamp": f"2026-01-{i + 1:02d}T00:00:00Z",
            "open": c,
            "high": c * 1.004,
            "low": c * 0.996,
            "close": c,
            "volume": 1000,
        }
        for i, c in enumerate(closes)
    ]


def run_market_analysis_job(
    bars: list[dict[str, Any]] | None = None,
    csv_source: str | Path | None = None,
    metadata: dict[str, Any] | None = None,
    threshold_pct: float = 6.0,
    multidegree_thresholds: list[float] | None = None,
    school_profiles: list[str] | None = None,
    store_dir: Path | None = None,
    backup_dir: Path | None = None,
    job_name: str = "market_analysis",
    master_root: Path | None = None,
) -> dict[str, Any]:
    logger = get_logger("elliott_market_job")
    md_scales = multidegree_thresholds if multidegree_thresholds is not None else [6.0, 2.5]
    schools = school_profiles if school_profiles is not None else ["CLASSICAL", "NEOWAVE"]

    if csv_source is not None:
        snapshot = load_ohlcv_csv(csv_source, metadata=metadata)
    elif bars is not None:
        snapshot = normalize_ohlcv_bars(bars, metadata=metadata)
    else:
        raise ValueError("either bars or csv_source must be provided")

    store = ArtifactStore(store_dir, backup_dir=backup_dir) if store_dir is not None else None
    if store is not None:
        store.save_artifact("snapshots", f"{job_name}_ohlcv_snapshot", snapshot)

    if snapshot["status"] in ("FAIL", "UNKNOWN"):
        blocked = {
            "status": snapshot["status"],
            "job_name": job_name,
            "reason": "OHLCV integrity gate blocked automated pipeline",
            "data_quality": snapshot["data_quality"],
            "snapshot_hash": snapshot["normalized_data_hash"],
            "invalidation_alerts": [],
            "manifest": reproducibility_manifest(ROOT_DIR, data_hash=snapshot["normalized_data_hash"]),
        }
        if store is not None:
            store.save_artifact("reports", f"{job_name}_summary", blocked)
            if backup_dir is not None:
                blocked["drive_backup"] = store.backup_to_drive()
        logger.warning(f"Market job={job_name} blocked status={blocked['status']}")
        return blocked

    norm_bars = snapshot["bars"]
    chart = {
        **(metadata or {}),
        "bars": norm_bars,
        "threshold_pct": threshold_pct,
        "school_profiles": schools,
        "auto_multidegree": "CLASSICAL" in schools,
        "multidegree_thresholds": md_scales,
    }
    if master_root is None:
        structural = run_structural_pipeline(chart)
    else:
        from tools.master_agent import Memory, analyze, digest, VERSION
        memory = Memory(master_root)
        case_id, case = analyze(chart, memory, digest([VERSION, chart]))
        structural = memory.get(case["pipeline"], "pipeline")["report"]
    replay = run_causal_replay(
        norm_bars,
        threshold_pct=threshold_pct,
        school_profiles=schools,
        metadata=metadata,
    )

    alerts = [
        {
            "alert_type": "INVALIDATION_BREACH",
            "school": b["school"],
            "pattern": b["pattern"],
            "rule_id": b["rule_id"],
            "level": b["level"],
            "at_index": b["breached_at_index"],
            "at_timestamp": b["breached_at_timestamp"],
        }
        for b in replay.get("invalidation_breaches", [])
    ]

    summary = {
        "status": "PASS" if replay["status"] == "PASS" else replay["status"],
        "job_name": job_name,
        "bar_count": snapshot["bar_count"],
        "snapshot_hash": snapshot["normalized_data_hash"],
        "pipeline_status": structural["status"],
        "active_scenario_count": len(structural.get("scenarios", [])),
        "rejected_scenario_count": len(structural.get("rejected_scenarios", [])),
        "multidegree_status": (structural.get("multidegree_validation") or {}).get("status"),
        "no_lookahead_verified": replay.get("no_lookahead_verified"),
        "invalidation_alert_count": len(alerts),
        "invalidation_alerts": alerts,
        "top_scenarios": [
            {
                "scenario_id": s["scenario_id"],
                "rank": s.get("rank"),
                "school": s["school"],
                "pattern": s["pattern"],
                "hard_rule_summary": s["hard_rule_summary"],
                "invalidation": s["invalidation"],
            }
            for s in structural.get("scenarios", [])[:5]
        ],
        "manifest": reproducibility_manifest(ROOT_DIR, data_hash=snapshot["normalized_data_hash"]),
    }

    if master_root is not None:
        summary["master_case"] = case_id
        summary["master_decision"] = case["decision"]
    if store is not None:
        store.save_artifact("analysis", f"{job_name}_structural", structural)
        store.save_artifact("replay", f"{job_name}_replay", replay)
        store.save_artifact("alerts", f"{job_name}_invalidation_alerts", {"alerts": alerts})
        store.save_artifact("reports", f"{job_name}_summary", summary)
        if backup_dir is not None:
            summary["drive_backup"] = store.backup_to_drive()

    logger.info(
        f"Market job={job_name} status={summary['status']} scenarios={summary['active_scenario_count']} alerts={len(alerts)}"
    )
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description="Automated Elliott Wave Market Pipeline Runner")
    parser.add_argument("--csv", type=Path, default=None)
    parser.add_argument("--smoke-test", action="store_true")
    parser.add_argument("--store-dir", type=Path, default=Path("/tmp/ew_market_store"))
    parser.add_argument("--backup-dir", type=Path, default=None)
    parser.add_argument("--threshold-pct", type=float, default=6.0)
    args = parser.parse_args()

    if args.smoke_test:
        res = run_market_analysis_job(
            bars=smoke_test_bars(),
            metadata={"instrument": "SMOKE_SYNTHETIC", "timeframe": "1d"},
            threshold_pct=args.threshold_pct,
            store_dir=args.store_dir,
            backup_dir=args.backup_dir,
            job_name="smoke_test",
        )
    elif args.csv is not None:
        res = run_market_analysis_job(
            csv_source=args.csv,
            metadata={"instrument": args.csv.stem},
            threshold_pct=args.threshold_pct,
            store_dir=args.store_dir,
            backup_dir=args.backup_dir,
            job_name=args.csv.stem,
        )
    else:
        raise SystemExit("Specify --smoke-test or --csv <path>")

    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0 if res["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
