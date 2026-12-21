#!/usr/bin/env python3
"""Five-leg classical triangle geometry screen (not a full recognizer).

Input is six ordered alternating pivots p0..p5 and five caller-labelled
subdivisions. The screen checks alternation, continuity, 3-wave labels and
contracting/expanding endpoint geometry. Barrier/irregular variants, nesting,
position and all source-specific exceptions remain for expert review.
"""
from __future__ import annotations
import json, math, sys
from typing import Any

def num(x: Any) -> float | None:
    if isinstance(x,bool) or x is None: return None
    try: v=float(x)
    except (TypeError,ValueError): return None
    return v if math.isfinite(v) else None

def screen_triangle(data: dict[str,Any]) -> dict[str,Any]:
    pivots=data.get("pivots")
    subdivisions=data.get("subdivisions")
    if not isinstance(pivots,list) or len(pivots)!=6:
        return {"status":"UNKNOWN","reason":"exactly six ordered pivots p0..p5 required"}
    p=[num(x) for x in pivots]
    if any(x is None for x in p):
        return {"status":"UNKNOWN","reason":"all pivot prices must be finite"}
    if not isinstance(subdivisions,list) or len(subdivisions)!=5:
        return {"status":"UNKNOWN","reason":"five subdivision labels for A..E required"}
    directions=[]
    for i in range(5):
        d=p[i+1]-p[i]
        if d==0: return {"status":"FAIL","reason":f"zero-length leg {i+1}"}
        directions.append(1 if d>0 else -1)
    alternating=all(directions[i]!=directions[i+1] for i in range(4))
    contiguous=True # each leg shares its pivot by construction
    subdivision_status=["UNKNOWN" if s is None else ("PASS" if s=="3" else "FAIL") for s in subdivisions]
    # Alternating pivot sequence: p0,p2,p4 are one side; p1,p3,p5 the other.
    even=p[0::2]; odd=p[1::2]
    contracting=all(even[i]<even[i+1] for i in range(2)) and all(odd[i]>odd[i+1] for i in range(2))
    expanding=all(even[i]>even[i+1] for i in range(2)) and all(odd[i]<odd[i+1] for i in range(2))
    # Orientation may be mirrored; classify contraction/expansion by range width
    # at successive alternating pivot pairs rather than assuming even pivots are lows.
    widths=[abs(odd[i]-even[i]) for i in range(3)]
    width_contract=widths[0]>widths[1]>widths[2]
    width_expand=widths[0]<widths[1]<widths[2]
    if width_contract: geometry="CONTRACTING_GEOMETRY"
    elif width_expand: geometry="EXPANDING_GEOMETRY"
    else: geometry="UNCLASSIFIED_OR_BARRIER_GEOMETRY"
    checks=[
        {"rule_id":"TRIANGLE_ALTERNATING_LEGS","status":"PASS" if alternating else "FAIL"},
        {"rule_id":"TRIANGLE_A_TO_E_SUBDIVISION_3","status":"FAIL" if "FAIL" in subdivision_status else ("UNKNOWN" if "UNKNOWN" in subdivision_status else "PASS")},
        {"rule_id":"TRIANGLE_CONTRACTING_OR_EXPANDING_RANGE","status":"PASS" if width_contract or width_expand else "UNKNOWN"}
    ]
    statuses=[x["status"] for x in checks]
    status="FAIL" if "FAIL" in statuses else ("UNKNOWN" if "UNKNOWN" in statuses else "PASS")
    return {
        "status":status,
        "geometry":geometry,
        "measurements":{"alternating_pair_ranges":widths,"even_pivots":even,"odd_pivots":odd},
        "checks":checks,
        "interpretation":"PASS is only a five-leg geometric screen. It does not prove triangle position, internal 3-wave grammar, degree, trendline validity, barrier subtype, completion or post-triangle thrust."
    }

def main():
    try:
        x=json.load(sys.stdin)
        if not isinstance(x,dict): raise ValueError("JSON root must be object")
        print(json.dumps(screen_triangle(x),ensure_ascii=False,indent=2))
    except Exception as e:
        print(json.dumps({"status":"UNKNOWN","reason":str(e)},ensure_ascii=False,indent=2));raise SystemExit(2)
if __name__=="__main__": main()
