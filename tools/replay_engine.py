#!/usr/bin/env python3
"""Causal no-lookahead historical replay engine (Chapter 70 Section 6).

Replays OHLCV bars chronologically so every step t receives ONLY bars[:t].
Verifies confirmation causality, tracks scenario lifecycle transitions, and
records deterministic invalidation level breaches on subsequent bars.
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from tools.elliott_structural_pipeline import run_structural_pipeline
from tools.runtime_logging import reproducibility_manifest


def _scenario_key(scenario: dict[str, Any]) -> tuple[str, str, tuple[str, ...]]:
    return (
        str(scenario.get("school")),
        str(scenario.get("pattern")),
        tuple(scenario.get("monowave_ids", [])),
    )


def _check_origin_breach(bar: dict[str, Any], scenario: dict[str, Any], inv: dict[str, Any]) -> bool:
    rule_id = inv.get("rule_id")
    level = inv.get("level")
    if not isinstance(level, (int, float)):
        return False
    low = float(bar["low"])
    high = float(bar["high"])
    if rule_id == "CLASSIC_IMPULSE_W2_ORIGIN":
        direction = scenario.get("direction")
        if direction == "up":
            return low <= level
        if direction == "down":
            return high >= level
    if rule_id == "ZIGZAG_B_WITHIN_A_ORIGIN":
        cond = str(inv.get("condition", ""))
        if ">" in cond:
            return high > level
        if "<" in cond:
            return low < level
    return False


def run_causal_replay(
    bars: list[dict[str, Any]],
    threshold_pct: float = 3.0,
    school_profiles: list[str] | None = None,
    min_bars: int = 2,
    step: int = 1,
    metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    if not isinstance(bars, list) or not bars:
        return {"status": "UNKNOWN", "steps": [], "reason": "non-empty bars required"}
    if min_bars < 2 or step < 1:
        raise ValueError("min_bars must be >= 2 and step >= 1")

    steps: list[dict[str, Any]] = []
    lifecycle: dict[tuple[str, str, tuple[str, ...]], dict[str, Any]] = {}
    active_invalidations: dict[tuple[str, str, tuple[str, ...]], dict[str, Any]] = {}
    seen_breaches: set[tuple[tuple[str, str, tuple[str, ...]], str]] = set()
    invalidation_breaches: list[dict[str, Any]] = []
    transitions: list[dict[str, Any]] = []
    lookahead_violations: list[dict[str, Any]] = []

    indices = list(range(min_bars, len(bars) + 1, step))
    if indices and indices[-1] != len(bars):
        indices.append(len(bars))
    elif not indices:
        indices = [len(bars)]

    extra_meta = metadata or {}

    for end_idx in indices:
        as_of_index = end_idx - 1
        prefix = bars[:end_idx]
        curr_bar = prefix[-1]
        as_of_ts = curr_bar.get("timestamp")

        # Check previously active scenario origin invalidations against current bar
        if isinstance(curr_bar, dict) and "low" in curr_bar and "high" in curr_bar:
            for s_key, s_meta in list(active_invalidations.items()):
                if as_of_index <= s_meta["confirmed_at_index"]:
                    continue
                for inv in s_meta.get("invalidation", []):
                    rid = str(inv.get("rule_id"))
                    if (s_key, rid) in seen_breaches:
                        continue
                    try:
                        breached = _check_origin_breach(curr_bar, s_meta, inv)
                    except (TypeError, ValueError):
                        breached = False
                    if breached:
                        seen_breaches.add((s_key, rid))
                        invalidation_breaches.append({
                            "school": s_key[0],
                            "pattern": s_key[1],
                            "monowave_ids": list(s_key[2]),
                            "rule_id": rid,
                            "level": inv.get("level"),
                            "breached_at_index": as_of_index,
                            "breached_at_timestamp": as_of_ts,
                        })

        payload: dict[str, Any] = {
            **extra_meta,
            "bars": prefix,
            "threshold_pct": threshold_pct,
        }
        if school_profiles is not None:
            payload["school_profiles"] = school_profiles
        res = run_structural_pipeline(payload)

        if res["status"] in ("FAIL", "UNKNOWN") and res.get("pivots") is None:
            return {
                "status": res["status"],
                "stopped_at_index": as_of_index,
                "reason": res.get("reason", "pipeline blocked replay"),
                "data_quality": res.get("data_quality"),
                "steps": steps,
            }

        pivots = (res.get("pivots") or {}).get("confirmed_pivots", [])
        monowaves = (res.get("monowaves") or {}).get("monowaves", [])

        for p in pivots:
            if p["confirmation_index"] > as_of_index or p["confirmation_index"] <= p["pivot_index"]:
                lookahead_violations.append({"as_of_index": as_of_index, "pivot": p})
        for mw in monowaves:
            if mw["causal_available_at_index"] > as_of_index:
                lookahead_violations.append({"as_of_index": as_of_index, "monowave": mw["monowave_id"]})

        for s in res.get("scenarios", []):
            key = _scenario_key(s)
            if key not in active_invalidations and s.get("invalidation"):
                active_invalidations[key] = {
                    "direction": s.get("direction"),
                    "confirmed_at_index": as_of_index,
                    "invalidation": s.get("invalidation", []),
                }

        for s in res.get("scenarios", []) + res.get("rejected_scenarios", []):
            key = _scenario_key(s)
            prev = lifecycle.get(key)
            curr_status = s["status"]
            if prev is None:
                lifecycle[key] = {
                    "school": key[0],
                    "pattern": key[1],
                    "monowave_ids": list(key[2]),
                    "first_seen_index": as_of_index,
                    "first_seen_timestamp": as_of_ts,
                    "last_status": curr_status,
                    "last_seen_index": as_of_index,
                }
            else:
                if prev["last_status"] != curr_status:
                    transitions.append({
                        "school": key[0],
                        "pattern": key[1],
                        "monowave_ids": list(key[2]),
                        "from_status": prev["last_status"],
                        "to_status": curr_status,
                        "at_index": as_of_index,
                        "at_timestamp": as_of_ts,
                    })
                prev["last_status"] = curr_status
                prev["last_seen_index"] = as_of_index

        steps.append({
            "as_of_index": as_of_index,
            "as_of_timestamp": as_of_ts,
            "status": res["status"],
            "confirmed_pivot_count": len(pivots),
            "monowave_count": len(monowaves),
            "active_scenario_count": len(res.get("scenarios", [])),
            "rejected_scenario_count": len(res.get("rejected_scenarios", [])),
        })

    manifest = reproducibility_manifest(
        ROOT_DIR,
        extra={"threshold_pct": threshold_pct, "steps_evaluated": len(steps)},
    )
    return {
        "status": "FAIL" if lookahead_violations else "PASS",
        "no_lookahead_verified": len(lookahead_violations) == 0,
        "lookahead_violations": lookahead_violations,
        "steps_evaluated": len(steps),
        "unique_scenarios_observed": len(lifecycle),
        "status_transitions": transitions,
        "invalidation_breaches": invalidation_breaches,
        "steps": steps,
        "manifest": manifest,
    }
