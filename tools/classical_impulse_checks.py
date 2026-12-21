#!/usr/bin/env python3
"""Transparent geometry checks for four classical standard-Impulse hard rules.

This module does NOT identify pivots, validate subwave grammar, determine degree,
or prove that a complete five-wave structure is an Impulse. It only checks the
four explicitly named constraints on already supplied wave boundaries/extremes.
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

def _length(wave: dict[str, Any], scale: str) -> float | None:
    start, end = _num(wave, "start"), _num(wave, "end")
    if start is None or end is None:
        return None
    if scale == "linear":
        return abs(end - start)
    if scale == "log":
        if start <= 0 or end <= 0:
            return None
        return abs(math.log(end) - math.log(start))
    return None

def evaluate_standard_impulse(data: dict[str, Any]) -> dict[str, Any]:
    direction = data.get("direction")
    scale = data.get("price_scale", "linear")
    waves = data.get("waves")
    if direction not in {"up", "down"} or scale not in {"linear", "log"}:
        return {"status": "UNKNOWN", "checks": [], "reason": "direction or price_scale is missing/unsupported"}
    if not isinstance(waves, list) or len(waves) != 5 or any(not isinstance(w, dict) for w in waves):
        return {"status": "UNKNOWN", "checks": [], "reason": "exactly five wave objects are required"}
    w1, w2, w3, w4, w5 = waves
    checks = []

    # Wave 2 may not pass the origin of wave 1.
    origin = _num(w1, "start")
    w2_extreme = _num(w2, "low" if direction == "up" else "high")
    if origin is None or w2_extreme is None:
        checks.append(result("CLASSIC_IMPULSE_W2_ORIGIN", "UNKNOWN", {}, "wave-1 origin or wave-2 internal extreme unavailable"))
    else:
        failed = w2_extreme < origin if direction == "up" else w2_extreme > origin
        checks.append(result("CLASSIC_IMPULSE_W2_ORIGIN", "FAIL" if failed else "PASS",
                             {"wave1_origin": origin, "wave2_extreme": w2_extreme},
                             "wave 2 passed wave 1 origin" if failed else "wave 2 did not pass wave 1 origin"))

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
    lengths = [_length(w, scale) for w in (w1, w3, w5)]
    if any(v is None for v in lengths):
        checks.append(result("CLASSIC_IMPULSE_W3_NOT_SHORTEST", "UNKNOWN", {"lengths": lengths, "scale": scale},
                             "one or more motive-wave endpoints unavailable or invalid for scale"))
    else:
        shortest = lengths[1] < min(lengths[0], lengths[2])
        checks.append(result("CLASSIC_IMPULSE_W3_NOT_SHORTEST", "FAIL" if shortest else "PASS",
                             {"wave1": lengths[0], "wave3": lengths[1], "wave5": lengths[2], "scale": scale},
                             "wave 3 is strictly shortest" if shortest else "wave 3 is not strictly shortest"))

    # Wave 4 may not enter wave 1 price territory. Touching the boundary is not entry.
    w1_boundary = _num(w1, "high" if direction == "up" else "low")
    w4_extreme = _num(w4, "low" if direction == "up" else "high")
    if w1_boundary is None or w4_extreme is None:
        checks.append(result("CLASSIC_IMPULSE_W4_NO_OVERLAP", "UNKNOWN", {}, "wave-1 boundary or wave-4 internal extreme unavailable"))
    else:
        overlap = w4_extreme < w1_boundary if direction == "up" else w4_extreme > w1_boundary
        checks.append(result("CLASSIC_IMPULSE_W4_NO_OVERLAP", "FAIL" if overlap else "PASS",
                             {"wave1_boundary": w1_boundary, "wave4_extreme": w4_extreme},
                             "wave 4 entered wave 1 price territory" if overlap else "wave 4 did not enter wave 1 price territory"))

    statuses = [c["status"] for c in checks]
    overall = "FAIL" if "FAIL" in statuses else ("UNKNOWN" if "UNKNOWN" in statuses else "PASS")
    return {
        "status": overall,
        "interpretation": "PASS means only these four geometric checks pass; subwave grammar, parent position, degree, data quality and source-profile checks remain separate.",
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
