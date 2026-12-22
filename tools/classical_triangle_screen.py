#!/usr/bin/env python3
"""Five-leg classical triangle geometry screen (not a full recognizer).

Input is six ordered alternating pivots p0..p5 and five caller-labelled
subdivisions. The screen checks alternation, B/D overlap, caller-supplied 3-wave labels and
convergence/divergence of the time-stamped A-C and B-D boundary lines. Barrier/irregular variants, nesting,
position and all source-specific exceptions remain for expert review.
"""
from __future__ import annotations
from pathlib import Path
import json, math, sys
from typing import Any

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))
from tools.runtime_logging import parse_aware_datetime

def num(x: Any) -> float | None:
    if isinstance(x,bool) or x is None: return None
    try: v=float(x)
    except (TypeError,ValueError): return None
    return v if math.isfinite(v) else None

def time_val(x: Any) -> float | None:
    n=num(x)
    if n is not None: return n
    dt=parse_aware_datetime(x)
    return dt.timestamp() if dt is not None else None


def screen_triangle(data: dict[str,Any]) -> dict[str,Any]:
    pivots=data.get("pivots")
    times=data.get("times")
    subdivisions=data.get("subdivisions")
    if not isinstance(pivots,list) or len(pivots)!=6:
        return {"status":"UNKNOWN","reason":"exactly six ordered pivots p0..p5 required"}
    p=[num(x) for x in pivots]
    if any(x is None for x in p):
        return {"status":"UNKNOWN","reason":"all pivot prices must be finite"}
    if not isinstance(times,list) or len(times)!=6:
        return {"status":"UNKNOWN","reason":"six ordered pivot timestamps required to measure triangle boundary convergence"}
    t=[time_val(x) for x in times]
    if any(x is None for x in t) or any(t[i]>=t[i+1] for i in range(5)):
        return {"status":"UNKNOWN","reason":"six finite strictly increasing pivot timestamps required"}
    if not isinstance(subdivisions,list) or len(subdivisions)!=5:
        return {"status":"UNKNOWN","reason":"five subdivision labels for A..E required"}
    directions=[]
    for i in range(5):
        d=p[i+1]-p[i]
        if d==0: return {"status":"FAIL","reason":f"zero-length leg {i+1}"}
        directions.append(1 if d>0 else -1)
    alternating=all(directions[i]!=directions[i+1] for i in range(4))
    subdivision_status=["UNKNOWN" if s is None else ("PASS" if s=="3" else "FAIL") for s in subdivisions]

    # EWI trendlines connect the termination points of A/C and B/D.
    # Extrapolate A-C to the B and D termination times and compare vertical gaps.
    slope_ac=(p[3]-p[1])/(t[3]-t[1])
    slope_bd=(p[4]-p[2])/(t[4]-t[2])
    ac_at_b=p[1]+slope_ac*(t[2]-t[1])
    ac_at_d=p[1]+slope_ac*(t[4]-t[1])
    gap_b=abs(p[2]-ac_at_b)
    gap_d=abs(p[4]-ac_at_d)
    if math.isclose(gap_b,gap_d,rel_tol=1e-9,abs_tol=1e-9):
        geometry="PARALLEL_OR_UNCLASSIFIED_GEOMETRY"
    elif gap_b>gap_d:
        if math.isclose(slope_ac,0.0,abs_tol=1e-9) or math.isclose(slope_bd,0.0,abs_tol=1e-9):
            geometry="BARRIER_GEOMETRY"
        else:
            geometry="CONTRACTING_GEOMETRY"
    else:
        geometry="EXPANDING_GEOMETRY"

    b_low,b_high=sorted((p[1],p[2]))
    d_low,d_high=sorted((p[3],p[4]))
    bd_overlap=max(b_low,d_low)<min(b_high,d_high)
    b_direction=directions[1]
    b_beyond_a_origin=(p[2]-p[0])*b_direction>0
    if b_beyond_a_origin and geometry=="CONTRACTING_GEOMETRY":
        geometry="RUNNING_CONTRACTING_GEOMETRY"
    elif b_beyond_a_origin and geometry=="BARRIER_GEOMETRY":
        geometry="RUNNING_BARRIER_GEOMETRY"

    checks=[
        {"rule_id":"TRIANGLE_ALTERNATING_LEGS","status":"PASS" if alternating else "FAIL"},
        {"rule_id":"TRIANGLE_B_D_PRICE_OVERLAP","status":"PASS" if bd_overlap else "FAIL"},
        {"rule_id":"TRIANGLE_A_TO_E_SUBDIVISION_3","status":"FAIL" if "FAIL" in subdivision_status else ("UNKNOWN" if "UNKNOWN" in subdivision_status else "PASS")},
        {"rule_id":"TRIANGLE_BOUNDARY_CONVERGENCE_OR_DIVERGENCE","status":"PASS" if geometry in {"CONTRACTING_GEOMETRY","RUNNING_CONTRACTING_GEOMETRY","BARRIER_GEOMETRY","RUNNING_BARRIER_GEOMETRY","EXPANDING_GEOMETRY"} else "UNKNOWN"}
    ]
    statuses=[x["status"] for x in checks]
    status="FAIL" if "FAIL" in statuses else ("UNKNOWN" if "UNKNOWN" in statuses else "PASS")
    return {
        "status":status,
        "geometry":geometry,
        "measurements":{
            "A_C_boundary_slope":slope_ac,"B_D_boundary_slope":slope_bd,
            "gap_at_B":gap_b,"gap_at_D":gap_d,
            "B_beyond_A_origin":b_beyond_a_origin,
            "B_range":[b_low,b_high],"D_range":[d_low,d_high],"B_D_overlap":bd_overlap,
            "pivot_times":t
        },
        "checks":checks,
        "interpretation":"PASS is only a five-leg geometric screen. It does not prove triangle position, internal 3-wave grammar, degree, complete barrier/running subtype, completion, net retracement of the preceding wave or post-triangle thrust."
    }

def main():
    try:
        x=json.load(sys.stdin)
        if not isinstance(x,dict): raise ValueError("JSON root must be object")
        print(json.dumps(screen_triangle(x),ensure_ascii=False,indent=2))
    except Exception as e:
        print(json.dumps({"status":"UNKNOWN","reason":str(e)},ensure_ascii=False,indent=2));raise SystemExit(2)
if __name__=="__main__": main()
