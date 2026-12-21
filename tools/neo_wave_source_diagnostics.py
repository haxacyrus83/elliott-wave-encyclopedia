#!/usr/bin/env python3
"""Narrow, source-scoped NEoWave diagnostics for QOW 509, 78 and 32.

These are early filters, not a complete NEoWave pattern recognizer. Do not
transfer their outcomes to Classical Elliott or use them as final confirmation.
"""
from __future__ import annotations
import json, math, sys
from typing import Any

def positive(v: Any) -> float | None:
    if isinstance(v,bool) or v is None: return None
    try: x=float(v)
    except (TypeError,ValueError): return None
    return x if math.isfinite(x) and x>0 else None

def ratio_small_large(a: float,b: float) -> float:
    return min(a,b)/max(a,b)

def qow509(data: dict[str,Any]) -> dict[str,Any]:
    a=positive(data.get("A_duration")); b=positive(data.get("B_duration"))
    if a is None or b is None:
        return {"status":"UNKNOWN","rule_id":"NEOWAVE_QOW509_EARLY_CORRECTION_DIAGNOSIS",
                "reason":"positive completed A and B durations required"}
    family=("FLAT_OR_ZIGZAG_REMAIN_POSSIBLE" if b>=a else
            "TRIANGLE_DIAMETRIC_OR_SYMMETRICAL_CANDIDATES")
    result={"status":"SCREENED","rule_id":"NEOWAVE_QOW509_EARLY_CORRECTION_DIAGNOSIS",
            "A_duration":a,"B_duration":b,"B_to_A_duration_ratio":b/a,
            "early_family_diagnostic":family,
            "limitation":"Early family filter only; it does not prove a pattern or replace later structural rules."}
    segs=data.get("triangle_segments")
    if segs is not None:
        if not isinstance(segs,list) or len(segs)!=3:
            result["triangle_A_violence"]="UNKNOWN"
            result["triangle_reason"]="A, C and E price_span/duration required"
        else:
            vel=[]
            for item in segs:
                if not isinstance(item,dict):
                    vel=[];break
                p=positive(item.get("price_span")); t=positive(item.get("duration"))
                if p is None or t is None:
                    vel=[];break
                vel.append(p/t)
            if not vel:
                result["triangle_A_violence"]="UNKNOWN"
                result["triangle_reason"]="all three segments need positive finite price_span and duration"
            elif vel[0]>max(vel[1],vel[2]):
                result["triangle_A_violence"]="PASS"
                result["triangle_reason"]="A has the highest price-per-time velocity among A/C/E, supporting the QOW 509 clue for contracting/expanding triangles"
            else:
                result["triangle_A_violence"]="NOT_CONFIRMED"
                result["triangle_reason"]="consider Neutral Triangle or a non-triangle pattern; this clue alone does not classify the structure"
            result["A_C_E_price_per_time"]=vel
    return result

def qow78_32(data: dict[str,Any]) -> dict[str,Any]:
    g1=data.get("group_1"); g2=data.get("group_2")
    if not isinstance(g1,dict) or not isinstance(g2,dict):
        return {"status":"UNKNOWN","reason":"two adjacent wave-group records required"}
    p1=positive(g1.get("price_span"));p2=positive(g2.get("price_span"))
    t1=positive(g1.get("duration"));t2=positive(g2.get("duration"))
    n1=positive(g1.get("monowave_count"));n2=positive(g2.get("monowave_count"))
    if None in (p1,p2,t1,t2):
        return {"status":"UNKNOWN","reason":"positive price spans and durations required"}
    pr=ratio_small_large(p1,p2);tr=ratio_small_large(t1,t2)
    result={
        "status":"SCREENED",
        "rule_id":"NEOWAVE_SIMILARITY_QOW78",
        "price_similarity_ratio":pr,
        "time_similarity_ratio":tr,
        "qow78_price_or_time_candidate":"PASS" if pr>=1/3 or tr>=1/3 else "FAIL",
        "limitation":"A same-degree candidate filter only; it does not establish degree by itself."
    }
    if n1 is None or n2 is None:
        result["qow32_complexity_similarity"]="UNKNOWN"
    else:
        cr=ratio_small_large(n1,n2)
        result["complexity_similarity_ratio"]=cr
        result["qow32_complexity_similarity"]="PASS" if cr>=1/3 else "FAIL"
    return result

def main():
    try:
        x=json.load(sys.stdin)
        if not isinstance(x,dict): raise ValueError("JSON root must be object")
        mode=x.get("mode")
        if mode=="QOW509": out=qow509(x)
        elif mode=="QOW78_32": out=qow78_32(x)
        else: raise ValueError("mode must be QOW509 or QOW78_32")
        print(json.dumps(out,ensure_ascii=False,indent=2))
    except Exception as e:
        print(json.dumps({"status":"UNKNOWN","reason":str(e)},ensure_ascii=False,indent=2));raise SystemExit(2)
if __name__=="__main__": main()
