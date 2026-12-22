#!/usr/bin/env python3
"""Integrated deterministic Elliott Wave & NEoWave structural pipeline.

Connects OHLCV integrity gating, causal pivot detection, monowave
segmentation, school-isolated rule checks, alternative candidate tracking,
and deterministic invalidation levels under the Chapter 70/73 data contract.
"""
from __future__ import annotations

import hashlib
import json
import sys
import uuid
from typing import Any

from pathlib import Path
ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from tools.classical_correction_screen import screen_classical_correction
from tools.classical_impulse_checks import evaluate_standard_impulse
from tools.classical_triangle_screen import screen_triangle
from tools.monowave_engine import segment_monowaves
from tools.neo_wave_source_diagnostics import qow12_zigzag_b_duration, qow509
from tools.ohlcv_integrity_gate import parse_time, validate_ohlcv
from tools.pivot_engine import directional_change_pivots
from tools.runtime_logging import reproducibility_manifest


def _canonical_hash(payload: Any) -> str:
    raw = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _impulse_invalidation(waves: list[dict[str, Any]], direction: str, w2_policy: str) -> list[dict[str, Any]]:
    w1, w3 = waves[0], waves[2]
    return [
        {
            "rule_id": "CLASSIC_IMPULSE_W2_ORIGIN",
            "level": w1["start"],
            "condition": f"price {'<=' if w2_policy == 'strict' else '<'} {w1['start']}" if direction == "up"
                         else f"price {'>=' if w2_policy == 'strict' else '>'} {w1['start']}",
        },
        {
            "rule_id": "CLASSIC_IMPULSE_W4_NO_OVERLAP",
            "level": w1["high"] if direction == "up" else w1["low"],
            "condition": f"wave_4_low < {w1['high']}" if direction == "up"
                         else f"wave_4_high > {w1['low']}",
        },
        {
            "rule_id": "CLASSIC_IMPULSE_W4_NOT_FULL_RETRACE",
            "level": w3["start"],
            "condition": f"wave_4_low <= {w3['start']}" if direction == "up"
                         else f"wave_4_high >= {w3['start']}",
        },
    ]


def _build_wave_dicts(bars: list[dict[str, Any]], monowaves: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out = []
    for mw in monowaves:
        i0, i1 = mw["start_pivot_index"], mw["end_pivot_index"]
        seg_bars = bars[i0 : i1 + 1]
        out.append({
            "start": mw["start_price"],
            "end": mw["end_price"],
            "low": min(float(b["low"]) for b in seg_bars),
            "high": max(float(b["high"]) for b in seg_bars),
            "start_timestamp": mw["start_timestamp"],
            "end_timestamp": mw["end_timestamp"],
            "monowave_id": mw["monowave_id"],
        })
    return out



def _rank_scenarios(scenarios: list[dict[str, Any]]) -> list[dict[str, Any]]:
    def score_tuple(s: dict[str, Any]) -> tuple[int, int, int, int]:
        rules = s.get("rules", [])
        passes = sum(1 for r in rules if r.get("status") == "PASS")
        fails = sum(1 for r in rules if r.get("status") == "FAIL")
        unknowns = sum(1 for r in rules if r.get("status") == "UNKNOWN")
        span = len(s.get("monowave_ids", []))
        return (passes, -fails, -unknowns, span)

    ranked = sorted(scenarios, key=lambda s: (*score_tuple(s), s["scenario_id"]), reverse=True)
    # Assign tie-preserving ranks
    last_score = None
    current_rank = 0
    for i, item in enumerate(ranked, start=1):
        sc = score_tuple(item)
        if sc != last_score:
            current_rank = i
            last_score = sc
        item["rank"] = current_rank
    return ranked


def _normalize_schools(school_profiles: list[str] | None) -> list[str]:
    if school_profiles is None:
        return ["CLASSICAL", "NEOWAVE"]
    if not isinstance(school_profiles, list) or not school_profiles:
        raise ValueError("school_profiles must be a non-empty list")
    valid = {"CLASSICAL", "NEOWAVE"}
    cleaned = []
    for s in school_profiles:
        if s not in valid:
            raise ValueError(f"unsupported school profile: {s}")
        if s not in cleaned:
            cleaned.append(s)
    return cleaned


def run_structural_pipeline(data: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(data, dict):
        raise ValueError("input root must be a JSON object")

    bars = data.get("bars")
    threshold_pct = data.get("threshold_pct", 3.0)
    price_scale = data.get("price_scale", "linear")
    wave3_measurement = data.get("wave3_measurement", "percentage")
    w2_policy = data.get("wave2_origin_boundary", "strict")
    market_type = data.get("market_type", "unspecified")
    schools = _normalize_schools(data.get("school_profiles"))

    bar_hash = _canonical_hash({"bars": bars, "threshold_pct": threshold_pct, "schools": schools})
    analysis_id = str(uuid.uuid5(uuid.NAMESPACE_URL, f"elliott-wave:{bar_hash}"))

    quality = validate_ohlcv({
        "bars": bars,
        "interval_seconds": data.get("interval_seconds"),
        "price_domain": data.get("price_domain", "positive"),
    })
    as_of = bars[-1].get("timestamp") if isinstance(bars, list) and bars and isinstance(bars[-1], dict) else None

    base = {
        "analysis_id": analysis_id,
        "as_of": as_of,
        "instrument": data.get("instrument", "UNSPECIFIED"),
        "school_profiles": schools,
        "data_snapshot": {
            "venue": data.get("venue", "UNSPECIFIED"),
            "timeframe": data.get("timeframe", "UNSPECIFIED"),
            "price_scale": price_scale,
            "market_type": market_type,
            "bar_data_hash": bar_hash,
            "pivot_method": "close_based_directional_change",
            "pivot_parameters": {"threshold_pct": threshold_pct},
            "data_quality_status": quality["status"],
            "intrabar_note": "OHLC_ONLY_INTRABAR_ORDER_UNVERIFIED",
        },
        "data_quality": quality,
    }

    if quality["status"] in ("FAIL", "UNKNOWN"):
        return {
            **base,
            "status": quality["status"],
            "pivots": None,
            "monowaves": None,
            "scenarios": [],
            "rejected_scenarios": [],
            "reason": "OHLCV integrity gate blocked structural analysis",
        }

    if len(bars) < 2:
        return {
            **base,
            "status": "UNKNOWN",
            "pivots": {"confirmed_pivots": [], "provisional_pivot": None},
            "monowaves": {"monowave_count": 0, "monowaves": []},
            "scenarios": [],
            "rejected_scenarios": [],
            "reason": "at least two bars are required for pivot detection",
        }

    pivots_res = directional_change_pivots(bars, threshold_pct=threshold_pct)
    confirmed = pivots_res["confirmed_pivots"]
    monowaves_res = segment_monowaves(confirmed)
    monowaves = monowaves_res["monowaves"]

    scenarios: list[dict[str, Any]] = []
    rejected: list[dict[str, Any]] = []
    idx = 1

    # CLASSICAL SCENARIOS (strictly isolated from NEOWAVE)
    if "CLASSICAL" in schools:
        if len(monowaves) >= 5:
            for start_i in range(len(monowaves) - 4):
                window = monowaves[start_i : start_i + 5]
                if window[0]["direction"] not in ("UP", "DOWN"):
                    continue
                direction = "up" if window[0]["direction"] == "UP" else "down"
                wave_dicts = _build_wave_dicts(bars, window)
                imp = evaluate_standard_impulse({
                    "direction": direction,
                    "price_scale": price_scale,
                    "wave3_measurement": wave3_measurement,
                    "wave2_origin_boundary": w2_policy,
                    "market_type": market_type,
                    "waves": wave_dicts,
                })
                scenario = {
                    "scenario_id": f"C_IMP_{idx}",
                    "school": "CLASSICAL",
                    "pattern": "STANDARD_IMPULSE_CANDIDATE",
                    "direction": direction,
                    "monowave_ids": [w["monowave_id"] for w in window],
                    "causal_available_at_index": window[-1]["causal_available_at_index"],
                    "status": "PROVISIONAL" if imp["status"] in ("PASS", "UNKNOWN") else "REJECTED",
                    "hard_rule_summary": imp["status"],
                    "rules": imp["checks"],
                    "invalidation": _impulse_invalidation(wave_dicts, direction, w2_policy),
                    "limitations": [
                        "5-wave geometric hard rules only; W3 and W2/W4 internal subdivisions remain unverified",
                    ],
                }
                idx += 1
                (rejected if imp["status"] == "FAIL" else scenarios).append(scenario)

        if len(monowaves) >= 3:
            sub_map = data.get("correction_subdivisions", {})
            for start_i in range(len(monowaves) - 2):
                window = monowaves[start_i : start_i + 3]
                legs_payload = {
                    "legs": {
                        label: {
                            "start": mw["start_price"],
                            "end": mw["end_price"],
                            "subdivision": sub_map.get(mw["monowave_id"]),
                        }
                        for label, mw in zip(("A", "B", "C"), window)
                    }
                }
                corr = screen_classical_correction(legs_payload)
                for cand in corr.get("candidates", []):
                    a0 = window[0]["start_price"]
                    da = window[0]["end_price"] - a0
                    inv = []
                    if cand["candidate"] == "ZIGZAG_5_3_5":
                        inv.append({
                            "rule_id": "ZIGZAG_B_WITHIN_A_ORIGIN",
                            "level": a0,
                            "condition": f"wave_B_beyond_{a0}" if da != 0 else "UNSPECIFIED",
                        })
                    elif cand["candidate"] == "FLAT_3_3_5" and da != 0:
                        min_b_level = a0 - 0.10 * da
                        inv.append({
                            "rule_id": "FLAT_B_RETRACE_AT_LEAST_90_PERCENT",
                            "level": min_b_level,
                            "condition": f"wave_B_retrace < 0.90 * wave_A ({min_b_level})",
                        })
                    scenario = {
                        "scenario_id": f"C_CORR_{idx}",
                        "school": "CLASSICAL",
                        "pattern": cand["candidate"],
                        "geometry_label": cand.get("geometry_label"),
                        "monowave_ids": [w["monowave_id"] for w in window],
                        "causal_available_at_index": window[-1]["causal_available_at_index"],
                        "status": "REJECTED" if cand["status"] == "FAIL" else "PROVISIONAL",
                        "hard_rule_summary": cand["status"],
                        "rules": cand["checks"],
                        "invalidation": inv,
                        "limitations": [
                            "subdivision labels must be independently verified unless supplied",
                        ],
                    }
                    idx += 1
                    (rejected if cand["status"] == "FAIL" else scenarios).append(scenario)

        if len(monowaves) >= 5:
            tri_subs = data.get("triangle_subdivisions")
            for start_i in range(len(monowaves) - 4):
                window = monowaves[start_i : start_i + 5]
                piv_prices = [window[0]["start_price"]] + [w["end_price"] for w in window]
                piv_times = [parse_time(window[0]["start_timestamp"])] + [parse_time(w["end_timestamp"]) for w in window]
                subs = tri_subs if isinstance(tri_subs, list) and len(tri_subs) == 5 else [None] * 5
                tri = screen_triangle({"pivots": piv_prices, "times": piv_times, "subdivisions": subs})
                scenario = {
                    "scenario_id": f"C_TRI_{idx}",
                    "school": "CLASSICAL",
                    "pattern": tri.get("geometry", "CLASSICAL_TRIANGLE_CANDIDATE"),
                    "monowave_ids": [w["monowave_id"] for w in window],
                    "causal_available_at_index": window[-1]["causal_available_at_index"],
                    "status": "REJECTED" if tri.get("status") == "FAIL" else "PROVISIONAL",
                    "hard_rule_summary": tri.get("status", "UNKNOWN"),
                    "rules": tri.get("checks", []),
                    "invalidation": [
                        {
                            "rule_id": "TRIANGLE_B_D_PRICE_OVERLAP",
                            "level": (tri.get("measurements") or {}).get("B_range"),
                            "condition": "B and D price territories must overlap",
                        }
                    ] if tri.get("measurements") else [],
                    "limitations": [
                        "5-leg triangle screen only; position, internal 3-wave grammar and thrust unverified",
                    ],
                }
                idx += 1
                (rejected if tri.get("status") == "FAIL" else scenarios).append(scenario)

    # NEOWAVE SCENARIOS (strictly isolated from CLASSICAL)
    if "NEOWAVE" in schools and len(monowaves) >= 3:
        for start_i in range(len(monowaves) - 2):
            wA, wB, wC = monowaves[start_i : start_i + 3]
            dur_a = (parse_time(wA["end_timestamp"]) or 0) - (parse_time(wA["start_timestamp"]) or 0)
            dur_b = (parse_time(wB["end_timestamp"]) or 0) - (parse_time(wB["start_timestamp"]) or 0)
            dur_c = (parse_time(wC["end_timestamp"]) or 0) - (parse_time(wC["start_timestamp"]) or 0)
            pa = abs(wA["price_change"])
            pb = abs(wB["price_change"])
            q509 = qow509({
                "A_duration": dur_a,
                "B_duration": dur_b,
                "B_complete": True,
                "A_price_span": pa,
                "B_price_span": pb,
            })
            q12 = qow12_zigzag_b_duration({
                "A_duration": dur_a,
                "B_duration": dur_b,
                "C_duration": dur_c,
                "C_complete": True,
            })
            scenarios.append({
                "scenario_id": f"NW_CORR_{idx}",
                "school": "NEOWAVE",
                "pattern": q509.get("early_family_diagnostic", "UNKNOWN"),
                "monowave_ids": [wA["monowave_id"], wB["monowave_id"], wC["monowave_id"]],
                "causal_available_at_index": wC["causal_available_at_index"],
                "status": "PROVISIONAL",
                "hard_rule_summary": q12["status"],
                "rules": [
                    {"rule_id": q509["rule_id"], "status": q509["status"], "diagnostic": q509.get("early_family_diagnostic")},
                    {"rule_id": q12["rule_id"], "status": q12["status"], "interpretation": q12.get("interpretation")},
                ],
                "invalidation": [
                    {
                        "rule_id": "NEOWAVE_ZIGZAG_B_DURATION_QOW12",
                        "level": None,
                        "condition": "B_duration < min(A_duration, C_duration) invalidates NEoWave Zigzag",
                    }
                ],
                "limitations": [
                    "NEoWave QOW509/QOW12/QOW98 diagnostics only; do not transfer to Classical Elliott",
                ],
            })
            idx += 1

    scenarios = _rank_scenarios(scenarios)
    overall = "PROVISIONAL_COUNT_AVAILABLE" if scenarios else ("NO_ACTIVE_SCENARIOS" if rejected else "INSUFFICIENT_MONOWAVES")
    return {
        **base,
        "status": overall,
        "pivots": pivots_res,
        "monowaves": monowaves_res,
        "scenarios": scenarios,
        "rejected_scenarios": rejected,
        "manifest": reproducibility_manifest(Path(__file__).resolve().parents[1], data_hash=bar_hash),
    }


def main() -> None:
    try:
        obj = json.load(sys.stdin)
        print(json.dumps(run_structural_pipeline(obj), ensure_ascii=False, indent=2))
    except Exception as exc:
        print(json.dumps({"status": "UNKNOWN", "reason": str(exc)}, ensure_ascii=False, indent=2))
        raise SystemExit(2)


if __name__ == "__main__":
    main()
