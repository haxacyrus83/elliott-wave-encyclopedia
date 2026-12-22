#!/usr/bin/env python3
"""Transparent geometry checks for four classical standard-Impulse hard rules.

This module does NOT identify pivots, validate subwave grammar, determine degree,
or prove that a complete five-wave structure is an Impulse. It only checks the
five explicitly named constraints on already supplied wave boundaries/extremes.
"""
from __future__ import annotations
import json
import math
import sys
from typing import Any

VALID = {"PASS", "FAIL", "UNKNOWN"}

def result(rule_id: str, status: str, evidence: dict[str, Any], reason: str) -> dict[str, Any]:
    return {"rule_id": rule_id, "status": status, "evidence": evidence, "reason": reason}

def _num(wave: dict[str, Any], key: str) -> float | None:
    value = wave.get(key)
    if value is None or isinstance(value, bool):
        return None
    try:
        n = float(value)
    except (TypeError, ValueError):
        return None
    return n if math.isfinite(n) else None

def _length(wave: dict[str, Any], method: str) -> float | None:
    start, end = _num(wave, "start"), _num(wave, "end")
    if start is None or end is None:
        return None
    if method == "percentage":
        if start <= 0:
            return None
        return abs(end - start) / start * 100.0
    if method == "linear":
        return abs(end - start)
    if method == "log":
        if start <= 0 or end <= 0:
            return None
        return abs(math.log(end) - math.log(start))
    return None

def _validate_wave_sequence(waves: list[dict[str, Any]], direction: str) -> list[dict[str, Any]]:
    checks = []
    endpoints = []
    signs = []
    for i, wave in enumerate(waves):
        start, end = _num(wave, "start"), _num(wave, "end")
        high, low = _num(wave, "high"), _num(wave, "low")
        if None in (start, end, high, low):
            checks.append(result(f"INPUT_WAVE_{i+1}_OHLC", "UNKNOWN", {}, "start/end/high/low incomplete"))
            endpoints.append((start, end))
            signs.append(None)
            continue
        if high < max(start, end) or low > min(start, end) or high < low:
            checks.append(result(f"INPUT_WAVE_{i+1}_OHLC", "FAIL",
                                 {"start": start, "end": end, "high": high, "low": low},
                                 "wave extremes are inconsistent with endpoints"))
        else:
            checks.append(result(f"INPUT_WAVE_{i+1}_OHLC", "PASS",
                                 {"start": start, "end": end, "high": high, "low": low},
                                 "wave extremes contain both endpoints"))
        endpoints.append((start, end))
        signs.append(1 if end > start else (-1 if end < start else 0))

    for i in range(4):
        left_end, right_start = endpoints[i][1], endpoints[i+1][0]
        if left_end is None or right_start is None:
            status, reason = "UNKNOWN", "adjacent wave endpoint unavailable"
        elif not math.isclose(left_end, right_start, rel_tol=1e-9, abs_tol=1e-9):
            status, reason = "FAIL", "adjacent waves are not price-contiguous"
        else:
            status, reason = "PASS", "adjacent wave endpoints are contiguous"
        checks.append(result(f"INPUT_CONTINUITY_{i+1}_{i+2}", status,
                             {"left_end": left_end, "right_start": right_start}, reason))

    expected_first = 1 if direction == "up" else -1
    for i, sign in enumerate(signs):
        expected = expected_first if i % 2 == 0 else -expected_first
        if sign is None or sign == 0:
            status, reason = "UNKNOWN", "wave direction unavailable or zero-length"
        elif sign != expected:
            status, reason = "FAIL", "wave direction does not alternate in the proposed impulse"
        else:
            status, reason = "PASS", "wave direction matches alternating impulse sequence"
        checks.append(result(f"INPUT_DIRECTION_WAVE_{i+1}", status,
                             {"observed_sign": sign, "expected_sign": expected}, reason))
    return checks

def evaluate_standard_impulse(data: dict[str, Any]) -> dict[str, Any]:
    direction = data.get("direction")
    scale = data.get("price_scale", "linear")
    length_method = data.get("wave3_measurement", "percentage")
    waves = data.get("waves")
    if direction not in {"up", "down"} or scale not in {"linear", "log"} or length_method not in {"percentage", "linear", "log"}:
        return {"status": "UNKNOWN", "checks": [], "reason": "direction or price_scale is missing/unsupported"}
    if not isinstance(waves, list) or len(waves) != 5 or any(not isinstance(w, dict) for w in waves):
        return {"status": "UNKNOWN", "checks": [], "reason": "exactly five wave objects are required"}
    w1, w2, w3, w4, w5 = waves
    input_checks = _validate_wave_sequence(waves, direction)
    checks = []

    # Wave 2 may not pass the origin of wave 1.
    origin = _num(w1, "start")
    w2_extreme = _num(w2, "low" if direction == "up" else "high")
    w2_boundary_policy = data.get("wave2_origin_boundary", "strict")
    if origin is None or w2_extreme is None or w2_boundary_policy not in {"strict", "allow_touch"}:
        checks.append(result("CLASSIC_IMPULSE_W2_ORIGIN", "UNKNOWN", {}, "wave-1 origin, wave-2 internal extreme or boundary policy unavailable/unsupported"))
    else:
        if direction == "up":
            failed = w2_extreme <= origin if w2_boundary_policy == "strict" else w2_extreme < origin
        else:
            failed = w2_extreme >= origin if w2_boundary_policy == "strict" else w2_extreme > origin
        checks.append(result("CLASSIC_IMPULSE_W2_ORIGIN", "FAIL" if failed else "PASS",
                             {"wave1_origin": origin, "wave2_extreme": w2_extreme,
                              "boundary_policy": w2_boundary_policy},
                             "wave 2 reached/passed wave 1 origin under the selected boundary policy" if failed else "wave 2 remained within the selected origin boundary policy"))

    # Wave 3 must pass the end of wave 1.
    w1_end = _num(w1, "end")
    w3_extreme = _num(w3, "high" if direction == "up" else "low")
    if w1_end is None or w3_extreme is None:
        checks.append(result("CLASSIC_IMPULSE_W3_BEYOND_W1", "UNKNOWN", {}, "wave-1 endpoint or wave-3 internal extreme unavailable"))
    else:
        passed = w3_extreme > w1_end if direction == "up" else w3_extreme < w1_end
        checks.append(result("CLASSIC_IMPULSE_W3_BEYOND_W1", "PASS" if passed else "FAIL",
                             {"wave1_end": w1_end, "wave3_extreme": w3_extreme},
                             "wave 3 passed wave 1 endpoint" if passed else "wave 3 did not pass wave 1 endpoint"))

    # Wave 3 must not be the shortest of motive waves 1, 3, 5.
    lengths = [_length(w, length_method) for w in (w1, w3, w5)]
    if any(v is None for v in lengths):
        checks.append(result("CLASSIC_IMPULSE_W3_NOT_SHORTEST", "UNKNOWN", {"lengths": lengths, "measurement": length_method},
                             "one or more motive-wave endpoints unavailable or invalid for the declared measurement"))
    else:
        shortest = lengths[1] < min(lengths[0], lengths[2])
        checks.append(result("CLASSIC_IMPULSE_W3_NOT_SHORTEST", "FAIL" if shortest else "PASS",
                             {"wave1": lengths[0], "wave3": lengths[1], "wave5": lengths[2], "measurement": length_method},
                             "wave 3 is strictly shortest" if shortest else "wave 3 is not strictly shortest"))

    # Wave 4 may not enter wave 1 price territory. Touching the boundary is not entry.
    w1_boundary = _num(w1, "high" if direction == "up" else "low")
    w4_extreme = _num(w4, "low" if direction == "up" else "high")
    if w1_boundary is None or w4_extreme is None:
        checks.append(result("CLASSIC_IMPULSE_W4_NO_OVERLAP", "UNKNOWN", {}, "wave-1 boundary or wave-4 internal extreme unavailable"))
    else:
        overlap = w4_extreme < w1_boundary if direction == "up" else w4_extreme > w1_boundary
        evidence = {"wave1_boundary": w1_boundary, "wave4_extreme": w4_extreme,
                    "market_type": data.get("market_type", "unspecified")}
        reason = "wave 4 entered wave 1 price territory" if overlap else "wave 4 did not enter wave 1 price territory"
        if overlap and data.get("market_type") == "futures":
            evidence["source_qualification"] = "EWI notes leveraged futures may produce short-term extremes not seen in cash markets; investigate intraday/daily context, but do not automatically waive the overlap rule."
        checks.append(result("CLASSIC_IMPULSE_W4_NO_OVERLAP", "FAIL" if overlap else "PASS",
                             evidence, reason))

    # Wave 4 must not fully retrace wave 3 (strictly less than 100%).
    w3_start = _num(w3, "start")
    w4_retrace_extreme = _num(w4, "low" if direction == "up" else "high")
    if w3_start is None or w4_retrace_extreme is None:
        checks.append(result("CLASSIC_IMPULSE_W4_NOT_FULL_RETRACE", "UNKNOWN", {},
                             "wave-3 start or wave-4 internal extreme unavailable"))
    else:
        full_retrace = w4_retrace_extreme <= w3_start if direction == "up" else w4_retrace_extreme >= w3_start
        checks.append(result("CLASSIC_IMPULSE_W4_NOT_FULL_RETRACE", "FAIL" if full_retrace else "PASS",
                             {"wave3_start": w3_start, "wave4_extreme": w4_retrace_extreme},
                             "wave 4 retraced 100% or more of wave 3" if full_retrace else "wave 4 retraced less than 100% of wave 3"))

    # Caller-labelled internal grammar is screened separately from parent-wave geometry.
    grammar = data.get("subwave_classification")
    if not isinstance(grammar, dict):
        checks.append(result("CLASSIC_IMPULSE_W3_SUBDIVISION", "UNKNOWN", {},
                             "explicit subwave_classification.wave3 label required"))
        checks.append(result("CLASSIC_IMPULSE_W2_W4_CORRECTIVE_SUBDIVISION", "UNKNOWN", {},
                             "explicit subwave_classification.wave2 and wave4 labels required"))
    else:
        wave3_label = grammar.get("wave3")
        if wave3_label is None:
            checks.append(result("CLASSIC_IMPULSE_W3_SUBDIVISION", "UNKNOWN", {},
                                 "wave3 internal classification unavailable"))
        else:
            passed = wave3_label in {"MOTIVE_5", "IMPULSE"}
            checks.append(result("CLASSIC_IMPULSE_W3_SUBDIVISION", "PASS" if passed else "FAIL",
                                 {"wave3": wave3_label},
                                 "wave 3 is caller-labelled as a five-wave motive structure" if passed else "wave 3 is not caller-labelled as a five-wave motive structure"))

        wave2_label, wave4_label = grammar.get("wave2"), grammar.get("wave4")
        if wave2_label is None or wave4_label is None:
            checks.append(result("CLASSIC_IMPULSE_W2_W4_CORRECTIVE_SUBDIVISION", "UNKNOWN",
                                 {"wave2": wave2_label, "wave4": wave4_label},
                                 "both wave2 and wave4 internal classifications are required"))
        else:
            allowed_corrective = {"CORRECTIVE"}
            passed = wave2_label in allowed_corrective and wave4_label in allowed_corrective
            checks.append(result("CLASSIC_IMPULSE_W2_W4_CORRECTIVE_SUBDIVISION", "PASS" if passed else "FAIL",
                                 {"wave2": wave2_label, "wave4": wave4_label},
                                 "waves 2 and 4 are caller-labelled corrective" if passed else "wave 2 and/or wave 4 is not caller-labelled corrective"))

    statuses = [c["status"] for c in checks] + [c["status"] for c in input_checks]
    overall = "FAIL" if "FAIL" in statuses else ("UNKNOWN" if "UNKNOWN" in statuses else "PASS")
    return {
        "status": overall,
        "interpretation": "PASS means only these five geometric checks pass; subwave grammar, parent position, degree, data quality and source-profile checks remain separate.",
        "input_checks": input_checks,
        "checks": checks
    }

def main() -> None:
    try:
        data = json.load(sys.stdin)
        if not isinstance(data, dict):
            raise ValueError("input root must be a JSON object")
        print(json.dumps(evaluate_standard_impulse(data), ensure_ascii=False, indent=2))
    except Exception as exc:
        print(json.dumps({"status": "UNKNOWN", "reason": str(exc)}, ensure_ascii=False, indent=2))
        raise SystemExit(2)

if __name__ == "__main__":
    main()
