#!/usr/bin/env python3
"""Source-scoped classical diagonal grammar screen.

The caller supplies five parent waves and their internal subdivision labels.
This checks a limited EWI-compatible candidate grammar; it does not discover
subwaves or prove a diagonal count. Leading-diagonal subdivision variants are
kept explicit because EWI documents the classification as unsettled.
"""
from __future__ import annotations
import math
from typing import Any

def _n(value: Any) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        n=float(value)
    except (TypeError,ValueError):
        return None
    return n if math.isfinite(n) else None

def screen_classical_diagonal(data: dict[str,Any]) -> dict[str,Any]:
    kind=data.get("diagonal_type")
    position=data.get("parent_position")
    direction=data.get("direction")
    waves=data.get("waves")
    rid="CLASSIC_DIAGONAL_GRAMMAR_EWI"
    if kind not in {"LEADING","ENDING"} or direction not in {"up","down"}:
        return {"status":"UNKNOWN","rule_id":rid,"reason":"diagonal_type LEADING/ENDING and direction up/down are required"}
    allowed_positions={"LEADING":{"WAVE_1","WAVE_A"},
                       "ENDING":{"WAVE_5","WAVE_C","FINAL_C_OF_DOUBLE_TRIPLE_THREE"}}
    if position not in allowed_positions[kind]:
        return {"status":"FAIL","rule_id":rid,"reason":"parent position is outside the source-scoped candidate positions",
                "allowed_parent_positions":sorted(allowed_positions[kind]),"parent_position":position}
    if data.get("expanding") is True or data.get("truncated") is True:
        return {"status":"UNKNOWN","rule_id":rid,"reason":"rare expanding/truncated diagonal forms require explicit source-case review"}
    if not isinstance(waves,list) or len(waves)!=5 or any(not isinstance(w,dict) for w in waves):
        return {"status":"UNKNOWN","rule_id":rid,"reason":"five parent-wave objects with internal extremes and subdivision labels required"}
    parsed=[]
    for i,w in enumerate(waves):
        vals={k:_n(w.get(k)) for k in ("start","end","high","low")}
        if any(v is None for v in vals.values()):
            return {"status":"UNKNOWN","rule_id":rid,"reason":f"wave {i+1} requires finite start/end/high/low"}
        if vals["high"] < max(vals["start"],vals["end"]) or vals["low"] > min(vals["start"],vals["end"]) or vals["high"]<vals["low"]:
            return {"status":"FAIL","rule_id":rid,"reason":f"wave {i+1} extremes contradict endpoints"}
        parsed.append(vals)
    signs=[1 if w["end"]>w["start"] else -1 if w["end"]<w["start"] else 0 for w in parsed]
    expected=1 if direction=="up" else -1
    if any(s==0 for s in signs) or any(s != (expected if i%2==0 else -expected) for i,s in enumerate(signs)):
        return {"status":"FAIL","rule_id":rid,"reason":"five parent-wave directions do not alternate in the proposed diagonal"}
    continuity=[math.isclose(parsed[i]["end"],parsed[i+1]["start"],rel_tol=1e-9,abs_tol=1e-9) for i in range(4)]
    if not all(continuity):
        return {"status":"FAIL","rule_id":rid,"reason":"adjacent parent waves are not price-contiguous"}
    w1_boundary=parsed[0]["high"] if direction=="up" else parsed[0]["low"]
    w4_extreme=parsed[3]["low"] if direction=="up" else parsed[3]["high"]
    overlap=w4_extreme < w1_boundary if direction=="up" else w4_extreme > w1_boundary
    if not overlap:
        return {"status":"FAIL","rule_id":rid,"reason":"wave 4 does not overlap wave 1 price territory; overlap is a defining diagonal screen"}
    lengths=[]
    for w in (parsed[0],parsed[2],parsed[4]):
        if w["start"]<=0:
            return {"status":"UNKNOWN","rule_id":rid,"reason":"percentage movement convention requires positive wave starting prices"}
        lengths.append(abs(w["end"]-w["start"])/w["start"]*100.0)
    if lengths[1] < min(lengths[0],lengths[2]):
        return {"status":"FAIL","rule_id":rid,"reason":"wave 3 is strictly shortest under the declared percentage movement convention"}
    subdivisions=[w.get("subdivision") for w in waves]
    if any(not isinstance(x,str) or not x for x in subdivisions):
        return {"status":"UNKNOWN","rule_id":rid,"reason":"five caller-supplied internal subdivision labels required"}
    if kind=="ENDING":
        allowed=[["3","3","3","3","3"]]
    else:
        allowed=[["3","3","3","3","3"],["5","3","5","3","5"]]
    if subdivisions not in allowed:
        return {"status":"FAIL","rule_id":rid,"reason":"subdivision sequence is not among the EWI source-observed candidate variants",
                "observed_subdivisions":subdivisions,"allowed_subdivision_variants":allowed}
    return {"status":"PASS","rule_id":rid,
            "evidence":{"diagonal_type":kind,"parent_position":position,"wave4_wave1_overlap":overlap,
                        "motive_wave_percentage_lengths":{"W1":lengths[0],"W3":lengths[1],"W5":lengths[2]},
                        "subdivisions":subdivisions,"source_observed_variants":allowed},
            "reason":"limited diagonal grammar and geometry screen passed; caller labels and parent position are not independently verified",
            "limitation":"A PASS is a candidate screen only. Leading-diagonal subdivision remains source-qualified; wedge appearance alone is insufficient."}
