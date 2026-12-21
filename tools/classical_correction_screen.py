#!/usr/bin/env python3
"""Endpoint/subdivision screening for classical Zigzag and Flat candidates.

This is deliberately NOT a complete Elliott pattern recognizer. It checks
candidate geometry and caller-supplied subdivision classifications only.
It cannot discover pivots, verify internal subwaves, assign degree/parent
position, or establish that a candidate is the correct market count.
"""
from __future__ import annotations
import json
import math
import sys
from typing import Any

def _finite(x: Any) -> float | None:
    if isinstance(x, bool) or x is None:
        return None
    try:
        n = float(x)
    except (TypeError, ValueError):
        return None
    return n if math.isfinite(n) else None

def _leg(x: Any) -> tuple[float, float] | None:
    if not isinstance(x, dict):
        return None
    a, b = _finite(x.get("start")), _finite(x.get("end"))
    return (a, b) if a is not None and b is not None and a != b else None

def _status(ok: bool | None) -> str:
    return "UNKNOWN" if ok is None else ("PASS" if ok else "FAIL")

def _subdivision(leg: dict[str, Any], expected: str) -> str:
    observed = leg.get("subdivision")
    if observed is None:
        return "UNKNOWN"
    return "PASS" if observed == expected else "FAIL"

def screen_classical_correction(data: dict[str, Any]) -> dict[str, Any]:
    legs = data.get("legs")
    if not isinstance(legs, dict) or any(k not in legs for k in ("A", "B", "C")):
        return {"status": "UNKNOWN", "candidates": [], "reason": "A, B and C legs required"}
    parsed = {k: _leg(legs[k]) for k in ("A", "B", "C")}
    if any(v is None for v in parsed.values()):
        return {"status": "UNKNOWN", "candidates": [], "reason": "each leg needs distinct finite start/end prices"}
    A, B, C = parsed["A"], parsed["B"], parsed["C"]
    # A and C must point in the same direction; B must oppose them.
    da, db, dc = A[1]-A[0], B[1]-B[0], C[1]-C[0]
    alternating = (da * db < 0 and db * dc < 0 and da * dc > 0)
    contiguous = (
        math.isclose(A[1], B[0], rel_tol=1e-9, abs_tol=1e-9)
        and math.isclose(B[1], C[0], rel_tol=1e-9, abs_tol=1e-9)
    )
    common = [
        {"rule_id":"CORRECTION_ALTERNATING_DIRECTIONS","status":_status(alternating)},
        {"rule_id":"CORRECTION_CONTIGUOUS_LEGS","status":_status(contiguous)}
    ]
    if not alternating or not contiguous:
        overall = "FAIL" if not alternating or not contiguous else "UNKNOWN"
        return {"status":overall,"candidates":[
                    {"candidate":"ZIGZAG_5_3_5","status":overall,"checks":common},
                    {"candidate":"FLAT_3_3_5","status":overall,"checks":common}],
                "common_checks":common,"reason":"leg directions or boundaries are inconsistent"}

    a_len = abs(da)
    b_retrace = abs(db) / a_len
    b_beyond_origin = (B[1] - A[0]) * (1 if da > 0 else -1) < 0
    c_beyond_a_end = (C[1] - A[1]) * (1 if da > 0 else -1) > 0
    c_reaches_a_end = (C[1] - A[1]) * (1 if da > 0 else -1) >= 0

    zigzag_checks = [
        {"rule_id":"ZIGZAG_A_SUBDIVISION_5","status":_subdivision(legs["A"],"5")},
        {"rule_id":"ZIGZAG_B_SUBDIVISION_3","status":_subdivision(legs["B"],"3")},
        {"rule_id":"ZIGZAG_C_SUBDIVISION_5","status":_subdivision(legs["C"],"5")},
        {"rule_id":"ZIGZAG_B_WITHIN_A_ORIGIN","status":_status(not b_beyond_origin)},
        {"rule_id":"ZIGZAG_C_BEYOND_A_ENDPOINT","status":_status(c_beyond_a_end)}
    ]
    flat_checks = [
        {"rule_id":"FLAT_A_SUBDIVISION_3","status":_subdivision(legs["A"],"3")},
        {"rule_id":"FLAT_B_SUBDIVISION_3","status":_subdivision(legs["B"],"3")},
        {"rule_id":"FLAT_C_SUBDIVISION_5","status":_subdivision(legs["C"],"5")},
        {"rule_id":"FLAT_B_RETRACE_AT_LEAST_90_PERCENT","status":_status(b_retrace >= 0.90)}
    ]
    if b_beyond_origin and c_beyond_a_end:
        flat_type = "EXPANDED_FLAT_GEOMETRY"
    elif b_beyond_origin and not c_reaches_a_end:
        flat_type = "RUNNING_FLAT_GEOMETRY"
    elif not b_beyond_origin and c_beyond_a_end:
        flat_type = "REGULAR_FLAT_GEOMETRY"
    else:
        flat_type = "FLAT_GEOMETRY_UNCLASSIFIED"

    def candidate(name: str, checks: list[dict[str,str]], label: str | None = None) -> dict[str,Any]:
        all_checks = common + checks
        statuses = [x["status"] for x in all_checks]
        status = "FAIL" if "FAIL" in statuses else ("UNKNOWN" if "UNKNOWN" in statuses else "PASS")
        return {"candidate":name,"geometry_label":label,"status":status,"checks":all_checks}

    candidates = [
        candidate("ZIGZAG_5_3_5", zigzag_checks),
        candidate("FLAT_3_3_5", flat_checks, flat_type)
    ]
    return {
        "status":"SCREENED",
        "measurements":{
            "A_length":a_len,
            "B_retracement_ratio":b_retrace,
            "B_beyond_A_origin":b_beyond_origin,
            "C_beyond_A_endpoint":c_beyond_a_end
        },
        "candidates":candidates,
        "interpretation":"PASS is only a candidate screen. Subdivision labels are caller-supplied and unverified here; parent position, degree, complete internal grammar, source profile and market-data quality remain separate."
    }

def main() -> None:
    try:
        obj=json.load(sys.stdin)
        if not isinstance(obj,dict):
            raise ValueError("input root must be a JSON object")
        print(json.dumps(screen_classical_correction(obj),ensure_ascii=False,indent=2))
    except Exception as exc:
        print(json.dumps({"status":"UNKNOWN","reason":str(exc)},ensure_ascii=False,indent=2))
        raise SystemExit(2)

if __name__=="__main__":
    main()
