#!/usr/bin/env python3
"""Automatic causal multi-degree wave hierarchy discovery from OHLCV bars.

Uses exactly two strictly decreasing directional-change thresholds (coarse -> fine)
without look-ahead leakage to group fine monowaves under coarser parent legs,
then evaluates discovered Classical impulse/correction candidates via
tools.recursive_multidegree.validate_recursive_wave_tree.

Operational scale descriptors (e.g., 'scale-6.0pct', 'scale-2.0pct') are used
instead of inventing unverified Elliott calendar degree names.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from tools.classical_impulse_checks import evaluate_standard_impulse
from tools.data_adapter import normalize_ohlcv_bars
from tools.monowave_engine import segment_monowaves
from tools.pivot_engine import directional_change_pivots
from tools.recursive_multidegree import validate_recursive_wave_tree
from tools.runtime_logging import ResultStatus


def _leg_extremes(bars: list[dict[str, Any]], mw: dict[str, Any]) -> dict[str, Any]:
    seg = bars[mw["start_pivot_index"] : mw["end_pivot_index"] + 1]
    return {
        "start": mw["start_price"],
        "end": mw["end_price"],
        "low": min(float(b["low"]) for b in seg),
        "high": max(float(b["high"]) for b in seg),
    }


def _classify_coarse_leg(
    bars: list[dict[str, Any]],
    fine_children: list[dict[str, Any]],
) -> str:
    n = len(fine_children)
    if n == 5 and fine_children[0]["direction"] in ("UP", "DOWN"):
        direction = "up" if fine_children[0]["direction"] == "UP" else "down"
        waves = [_leg_extremes(bars, w) for w in fine_children]
        imp = evaluate_standard_impulse({"direction": direction, "waves": waves})
        if imp["status"] != ResultStatus.FAIL:
            return "STANDARD_IMPULSE"
    if n == 3:
        return "ZIGZAG"
    return "UNCLASSIFIED_LEG"


def discover_multidegree_hierarchy(
    bars: list[dict[str, Any]],
    thresholds: list[float] | None = None,
    school: str = "CLASSICAL",
) -> dict[str, Any]:
    if school != "CLASSICAL":
        return {
            "status": ResultStatus.UNKNOWN,
            "reason": "automatic recursive multidegree discovery currently supports CLASSICAL profile only",
            "discovered_trees": [],
        }

    scales = list(thresholds) if thresholds is not None else [6.0, 2.5]
    if len(scales) != 2:
        raise ValueError("current discovery implementation supports exactly two thresholds: [coarse, fine]; N-scale discovery is not implemented")
    if any(not isinstance(value, (int, float)) or isinstance(value, bool) for value in scales):
        raise ValueError("thresholds must be numeric")
    if any(scales[i] <= scales[i + 1] or scales[i + 1] <= 0 for i in range(len(scales) - 1)):
        raise ValueError("thresholds must be strictly decreasing positive numbers")

    snap = normalize_ohlcv_bars(bars)
    if snap["status"] in ("FAIL", "UNKNOWN"):
        return {
            "status": snap["status"],
            "reason": "OHLCV integrity gate blocked multidegree discovery",
            "data_quality": snap["data_quality"],
            "discovered_trees": [],
        }
    norm_bars = snap["bars"]
    if len(norm_bars) < 2:
        return {"status": ResultStatus.UNKNOWN, "reason": "at least two bars required", "discovered_trees": []}

    coarse_pct, fine_pct = scales[0], scales[-1]
    fine_piv = directional_change_pivots(norm_bars, threshold_pct=fine_pct)
    fine_mw_res = segment_monowaves(fine_piv["confirmed_pivots"])
    fine_monowaves = fine_mw_res["monowaves"]

    coarse_piv = directional_change_pivots(norm_bars, threshold_pct=coarse_pct)
    coarse_mw_res = segment_monowaves(coarse_piv["confirmed_pivots"])
    coarse_monowaves = coarse_mw_res["monowaves"]

    if len(coarse_monowaves) < 3 or not fine_monowaves:
        return {
            "status": ResultStatus.UNKNOWN,
            "reason": f"insufficient coarse monowaves ({len(coarse_monowaves)}) at threshold {coarse_pct}%",
            "coarse_threshold_pct": coarse_pct,
            "fine_threshold_pct": fine_pct,
            "fine_monowaves": fine_monowaves,
            "coarse_monowaves": coarse_monowaves,
            "discovered_trees": [],
        }

    # Map each coarse monowave to non-overlapping fine monowaves strictly contained in its pivot span
    fine_idx = {w["monowave_id"]: i for i, w in enumerate(fine_monowaves)}
    coarse_children: list[list[dict[str, Any]]] = []
    last_used_fine = -1
    for cmw in coarse_monowaves:
        c0, c1 = cmw["start_pivot_index"], cmw["end_pivot_index"]
        children = [
            fmw for fmw in fine_monowaves
            if fine_idx[fmw["monowave_id"]] > last_used_fine
            and fmw["start_pivot_index"] >= c0
            and fmw["end_pivot_index"] <= c1
        ]
        if children:
            last_used_fine = fine_idx[children[-1]["monowave_id"]]
        coarse_children.append(children)

    discovered_trees: list[dict[str, Any]] = []
    window_specs: list[tuple[int, str]] = []
    if len(coarse_monowaves) >= 5:
        window_specs.extend((5, "STANDARD_IMPULSE") for _ in [0])
    window_specs.append((3, "ZIGZAG"))

    tree_counter = 1
    for win_len, root_pattern in window_specs:
        if len(coarse_monowaves) < win_len:
            continue
        for start_i in range(len(coarse_monowaves) - win_len + 1):
            child_lists = coarse_children[start_i : start_i + win_len]
            if any(not cl for cl in child_lists):
                continue
            root_start_id = child_lists[0][0]["monowave_id"]
            root_end_id = child_lists[-1][-1]["monowave_id"]
            root_id = f"MD_ROOT_{tree_counter}"
            tree_counter += 1

            groups: list[dict[str, Any]] = [
                {
                    "group_id": root_id,
                    "degree": f"scale-{coarse_pct}pct",
                    "school": "CLASSICAL",
                    "pattern": root_pattern,
                    "start_wave_id": root_start_id,
                    "end_wave_id": root_end_id,
                    "parent_group_id": None,
                }
            ]
            for leg_i, cl in enumerate(child_lists, start=1):
                leg_gid = f"{root_id}_L{leg_i}"
                leg_pattern = _classify_coarse_leg(norm_bars, cl)
                groups.append({
                    "group_id": leg_gid,
                    "degree": f"subscale-{coarse_pct}pct",
                    "school": "CLASSICAL",
                    "pattern": leg_pattern,
                    "start_wave_id": cl[0]["monowave_id"],
                    "end_wave_id": cl[-1]["monowave_id"],
                    "parent_group_id": root_id,
                })
                if len(cl) >= 2 and leg_pattern in ("STANDARD_IMPULSE", "ZIGZAG"):
                    for sub_i, sub_mw in enumerate(cl, start=1):
                        groups.append({
                            "group_id": f"{leg_gid}_S{sub_i}",
                            "degree": f"scale-{fine_pct}pct",
                            "school": "CLASSICAL",
                            "pattern": "SUBWAVE_M" if (leg_pattern == "STANDARD_IMPULSE" and sub_i in (1, 3, 5)) or (leg_pattern == "ZIGZAG" and sub_i in (1, 3)) else "SUBWAVE_C",
                            "start_wave_id": sub_mw["monowave_id"],
                            "end_wave_id": sub_mw["monowave_id"],
                            "parent_group_id": leg_gid,
                        })

            # For subwave leaf classification compatibility, map SUBWAVE_M -> STANDARD_IMPULSE, SUBWAVE_C -> ZIGZAG
            for g in groups:
                if g["pattern"] == "SUBWAVE_M":
                    g["pattern"] = "STANDARD_IMPULSE"
                elif g["pattern"] == "SUBWAVE_C":
                    g["pattern"] = "ZIGZAG"

            validation = validate_recursive_wave_tree(fine_monowaves, groups)
            discovered_trees.append({
                "root_id": root_id,
                "root_pattern": root_pattern,
                "coarse_monowave_ids": [cm["monowave_id"] for cm in coarse_monowaves[start_i : start_i + win_len]],
                "validation_status": validation["status"],
                "groups": groups,
                "validation": validation,
            })

    overall = ResultStatus.PASS if any(t["validation_status"] == ResultStatus.PASS for t in discovered_trees) else (
        ResultStatus.UNKNOWN if discovered_trees else ResultStatus.UNKNOWN
    )
    return {
        "status": overall,
        "coarse_threshold_pct": coarse_pct,
        "fine_threshold_pct": fine_pct,
        "coarse_monowave_count": len(coarse_monowaves),
        "fine_monowave_count": len(fine_monowaves),
        "fine_monowaves": fine_monowaves,
        "discovered_trees": discovered_trees,
        "limitations": [
            "degree names reflect directional-change thresholds, not historical Elliott calendar degrees",
            "leaf legs without subwave decomposition remain unverified unless subdivided at fine scale",
        ],
    }


def main() -> None:
    try:
        obj = json.load(sys.stdin)
        res = discover_multidegree_hierarchy(
            bars=obj["bars"],
            thresholds=obj.get("thresholds"),
            school=obj.get("school", "CLASSICAL"),
        )
        print(json.dumps(res, ensure_ascii=False, indent=2))
    except Exception as exc:
        print(json.dumps({"status": "UNKNOWN", "reason": str(exc)}, ensure_ascii=False, indent=2))
        raise SystemExit(2)


if __name__ == "__main__":
    main()
