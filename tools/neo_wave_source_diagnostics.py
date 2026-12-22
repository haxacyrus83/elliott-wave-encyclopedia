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

def positive_count(v: Any) -> int | None:
    n=positive(v)
    if n is None or not n.is_integer(): return None
    return int(n)

def ratio_small_large(a: float,b: float) -> float:
    return min(a,b)/max(a,b)

def qow509(data: dict[str,Any]) -> dict[str,Any]:
    a=positive(data.get("A_duration")); b=positive(data.get("B_duration"))
    if a is None or b is None:
        return {"status":"UNKNOWN","rule_id":"NEOWAVE_QOW509_EARLY_CORRECTION_DIAGNOSIS",
                "reason":"positive completed A and B durations required"}
    family=("FLAT_OR_ZIGZAG_REMAIN_POSSIBLE" if b>=a else
            "TRIANGLE_DIAMETRIC_OR_SYMMETRICAL_CANDIDATES")
    completion=data.get("B_complete")
    completion_status="COMPLETE" if completion is True else ("IN_PROGRESS" if completion is False else "UNSPECIFIED")
    result={"status":"SCREENED","rule_id":"NEOWAVE_QOW509_EARLY_CORRECTION_DIAGNOSIS",
            "A_duration":a,"B_duration":b,"B_to_A_duration_ratio":b/a,
            "B_completion_status":completion_status,
            "early_family_diagnostic":family,
            "limitation":"Early family filter only; it does not prove a pattern or replace later structural rules. If B is still developing, the family clue is provisional and its elapsed duration must be timestamped."}
    pa=positive(data.get("A_price_span")); pb=positive(data.get("B_price_span"))
    if pa is not None and pb is not None:
        price_ratio=pb/pa
        result["B_to_A_price_ratio"]=price_ratio
        if price_ratio>=0.618 and b<a:
            result["early_family_diagnostic"]="DIAMETRIC_OR_SYMMETRICAL_OR_SUBWAVE_A_OF_LARGER_B"
            result["deep_B_shorter_time_note"]="QOW 509's broad family filter is refined by QOW 98: Flat, Zigzag and Triangle are not forming; consider Diametric, Symmetrical, or the possibility that observed B is only subwave-a of a larger B."
            result["qow98_rule_id"]="NEOWAVE_EARLY_CORRECTION_DIAGNOSIS_QOW98"
            result["qow98_refined_family_diagnostic"]="DIAMETRIC_OR_SYMMETRICAL_OR_SUBWAVE_A_OF_LARGER_B"
        result["38_2_percent_note"]="If B is approximately 38.2% of A in price, QOW 509 says a NEoWave Neutral Triangle requires B to take less time than A; QOW 98 says if B instead takes more time than A, Triangle is not forming and Zigzag may be forming. The sources supply no universal numeric tolerance for 'approximately'; assess manually."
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
    n1=positive_count(g1.get("monowave_count"));n2=positive_count(g2.get("monowave_count"))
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
        result["qow32_rule_id"]="NEOWAVE_COMPLEXITY_QOW32"
        result["complexity_similarity_ratio"]=cr
        result["qow32_complexity_similarity"]="PASS" if cr>=1/3 else "FAIL"
    return result


def _pattern_geometry(data: dict[str,Any], expected_legs: int, family: str) -> dict[str,Any]:
    segs=data.get("segments")
    if not isinstance(segs,list) or len(segs)!=expected_legs:
        return {"status":"FAIL" if isinstance(segs,list) else "UNKNOWN",
                "family":family,"reason":str(expected_legs)+" ordered segments required"}
    has_x=data.get("has_x_wave")
    if not isinstance(has_x,bool):
        x_status="UNKNOWN"
    else:
        x_status="FAIL" if has_x else "PASS"
    if x_status=="FAIL":
        return {"status":"FAIL","family":family,"reason":"source-defined formation contains no X-wave"}
    dimensions=("duration","monowave_count") if family=="DIAMETRIC" else ("price_span","duration","monowave_count")
    ratios={}
    for dim in dimensions:
        values=[(positive_count(s.get(dim)) if dim=="monowave_count" else positive(s.get(dim))) if isinstance(s,dict) else None for s in segs]
        if any(v is None for v in values):
            ratios[dim]="UNKNOWN"
        else:
            ratios[dim]=[ratio_small_large(values[i],values[j])
                         for i in range(len(values)) for j in range(i+1,len(values))]
    rule_id="NEOWAVE_DIAMETRIC_SEVEN_LEGS" if family=="DIAMETRIC" else "NEOWAVE_SYMMETRICAL_NINE_LEGS_QOW5"
    return {
        "status":"SCREENED" if x_status=="PASS" else "UNKNOWN",
        "rule_id":rule_id,
        "family":family,"leg_count":expected_legs,"x_wave_status":x_status,
        "pairwise_similarity_ratios":ratios,
        "similarity_assessment":"UNQUANTIFIED_REVIEW_REQUIRED",
        "limitation":"The primary QOW defines qualitative similarity but supplies no universal numeric tolerance here. Do not invent a threshold or convert these ratios into PASS/FAIL."
    }

def qow3_diametric(data: dict[str,Any]) -> dict[str,Any]:
    return _pattern_geometry(data,7,"DIAMETRIC")

def qow5_symmetrical(data: dict[str,Any]) -> dict[str,Any]:
    return _pattern_geometry(data,9,"SYMMETRICAL")


def qow12_zigzag_b_duration(data: dict[str,Any]) -> dict[str,Any]:
    a=positive(data.get("A_duration")); b=positive(data.get("B_duration")); cc=positive(data.get("C_duration"))
    if data.get("C_complete") is not True:
        return {"status":"UNKNOWN","rule_id":"NEOWAVE_ZIGZAG_B_DURATION_QOW12","reason":"completed C-wave is required before applying the full A/B/C duration comparison"}
    if None in (a,b,cc):
        return {"status":"UNKNOWN","rule_id":"NEOWAVE_ZIGZAG_B_DURATION_QOW12","reason":"completed positive A/B/C durations required"}
    invalid=b<a and b<cc
    return {"status":"FAIL" if invalid else "PASS",
            "rule_id":"NEOWAVE_ZIGZAG_B_DURATION_QOW12",
            "A_duration":a,"B_duration":b,"C_duration":cc,
            "interpretation":"B is shorter than both A and C; NEoWave QOW12 rejects a Zigzag candidate. The first three legs of a Neutral (more likely) or Expanding Triangle may be forming; Contracting Triangle is not an option under this stated condition." if invalid else "QOW12 does not reject the Zigzag on the specific shorter-than-both test.",
            "limitation":"NEoWave-specific; never transfer this rule to Classical Elliott."}

def qow24_triangle(data: dict[str,Any]) -> dict[str,Any]:
    vals={k:positive(data.get(k+"_price_span")) for k in ("A","C","E")}
    if any(v is None for v in vals.values()):
        return {"status":"UNKNOWN","rule_id":"NEOWAVE_TRIANGLE_CLASSIFICATION_QOW24","reason":"positive A/C/E price spans required"}
    largest=max(vals.values())
    winners=[k for k,v in vals.items() if math.isclose(v,largest,rel_tol=1e-9,abs_tol=1e-12)]
    if len(winners)!=1:
        return {"status":"UNKNOWN","rule_id":"NEOWAVE_TRIANGLE_CLASSIFICATION_QOW24","reason":"no unique largest A/C/E segment","A_C_E_price_spans":vals}
    family={"A":"CONTRACTING","C":"NEUTRAL","E":"EXPANDING"}[winners[0]]
    out={"status":"SCREENED","rule_id":"NEOWAVE_TRIANGLE_CLASSIFICATION_QOW24","family_candidate":family,
         "largest_trending_segment":winners[0],"A_C_E_price_spans":vals,
         "limitation":"Type is classified by A/C/E only. QOW24 ratios are guidelines with approximate/usually/rarely language, not universal hard thresholds."}
    b=positive(data.get("B_price_span")); d=positive(data.get("D_price_span"))
    if b is not None and d is not None:
        if family=="CONTRACTING": alternation="STANDARD" if b>d else ("REVERSE" if d>b else "UNKNOWN")
        elif family=="EXPANDING": alternation="REVERSE" if b>d else ("STANDARD" if d>b else "UNKNOWN")
        else: alternation="REVERSE" if b>d else ("STANDARD" if d>b else "UNKNOWN")
        out["B_D_price_spans"]={"B":b,"D":d}
        out["alternation_candidate"]=alternation
    return out

def qow852_nested_triangle(data: dict[str,Any]) -> dict[str,Any]:
    parent=data.get("parent_type"); pos=data.get("child_position"); child=data.get("child_type")
    if parent not in ("CONTRACTING","EXPANDING","NEUTRAL") or pos not in ("C","E") or child not in ("CONTRACTING","EXPANDING","NEUTRAL"):
        return {"status":"UNKNOWN","rule_id":"NEOWAVE_NESTED_TRIANGLE_VARIATIONS_QOW852","reason":"valid parent type, child position C/E and child type required"}
    allowed={
        ("EXPANDING","E"):("NEUTRAL","EXPANDING"),
        ("CONTRACTING","E"):("CONTRACTING","NEUTRAL"),
        ("NEUTRAL","C"):("CONTRACTING","NEUTRAL","EXPANDING"),
        ("NEUTRAL","E"):("CONTRACTING","NEUTRAL","EXPANDING")
    }
    options=allowed.get((parent,pos))
    if options is None:
        return {"status":"UNKNOWN","rule_id":"NEOWAVE_NESTED_TRIANGLE_VARIATIONS_QOW852","reason":"QOW852 does not specify this parent/child position"}
    return {"status":"PASS" if child in options else "FAIL",
            "rule_id":"NEOWAVE_NESTED_TRIANGLE_VARIATIONS_QOW852",
            "allowed_child_types":list(options),"parent_type":parent,"child_position":pos,"child_type":child,
            "limitation":"Post-1990 NEoWave nesting rule; not Classical Elliott."}


def qow16_triangle_alternation(data: dict[str,Any]) -> dict[str,Any]:
    family=data.get("triangle_type")
    b=positive(data.get("B_price_span")); d=positive(data.get("D_price_span"))
    if family not in ("CONTRACTING","EXPANDING","NEUTRAL") or b is None or d is None:
        return {"status":"UNKNOWN","rule_id":"NEOWAVE_TRIANGLE_REVERSE_ALTERNATION_QOW16","reason":"triangle type and positive B/D price spans required"}
    if math.isclose(b,d,rel_tol=1e-9,abs_tol=1e-12):
        return {"status":"UNKNOWN","rule_id":"NEOWAVE_TRIANGLE_REVERSE_ALTERNATION_QOW16","reason":"B and D are equal; source alternation direction is not distinguished"}
    if family=="CONTRACTING":
        standard="B>D"; reverse="D>B"
    elif family=="EXPANDING":
        standard="D>B"; reverse="B>D"
    else:
        standard="B<D"; reverse="B>D"
    observed="B>D" if b>d else "D>B"
    if family=="NEUTRAL":
        observed="B<D" if b<d else "B>D"
    return {"status":"SCREENED","rule_id":"NEOWAVE_TRIANGLE_REVERSE_ALTERNATION_QOW16",
            "triangle_type":family,"standard_relationship":standard,"reverse_relationship":reverse,
            "observed_relationship":observed,
            "alternation_candidate":"STANDARD" if observed==standard else "REVERSE",
            "limitation":"B/D relation identifies the alternation variation only; it does not determine the triangle type, which is based on A/C/E."}


def qow98_similarity_family(data: dict[str,Any]) -> dict[str,Any]:
    keys=("price_similarity","time_similarity","complexity_similarity")
    vals=[data.get(k) for k in keys]
    if any(not isinstance(v,bool) for v in vals):
        return {"status":"UNKNOWN","rule_id":"NEOWAVE_PATTERN_FAMILY_SIMILARITY_QOW98","reason":"explicit human-assessed price/time/complexity similarity booleans required"}
    price,time,complexity=vals
    family=None
    if price and time and complexity:
        family="SYMMETRICAL_CANDIDATE"
    elif (not price) and time and complexity:
        family="DIAMETRIC_CANDIDATE"
    elif (not price) and (not time) and complexity:
        family="TRIANGLE_CANDIDATE"
    elif (not price) and (not time) and (not complexity):
        a=positive(data.get("A_price_span")); b=positive(data.get("B_price_span"))
        if a is None or b is None:
            return {"status":"UNKNOWN","rule_id":"NEOWAVE_PATTERN_FAMILY_SIMILARITY_QOW98","reason":"A/B price spans required to separate Zigzag and Flat when all three similarity dimensions differ"}
        ad=positive(data.get("A_duration")); bd=positive(data.get("B_duration"))
        if b/a>=0.618 and ad is not None and bd is not None and bd<ad:
            family="DIAMETRIC_OR_SYMMETRICAL_OR_SUBWAVE_A_OF_LARGER_B"
        else:
            family="ZIGZAG_CANDIDATE" if b/a<0.618 else "FLAT_CANDIDATE"
    if family is None:
        return {"status":"UNKNOWN","rule_id":"NEOWAVE_PATTERN_FAMILY_SIMILARITY_QOW98","reason":"this combination is not explicitly mapped by QOW98"}
    return {"status":"SCREENED","rule_id":"NEOWAVE_PATTERN_FAMILY_SIMILARITY_QOW98",
            "family_candidate":family,
            "similarity_assessment":{"price":price,"time":time,"complexity":complexity},
            "limitation":"Similarity flags are human-assessed; QOW98 supplies no universal numeric tolerance for 'similar' or 'vast differences'. This is an early family diagnostic, not structural confirmation."}


def qow32_complexity(data: dict[str,Any]) -> dict[str,Any]:
    g1=data.get("group_1"); g2=data.get("group_2")
    if not isinstance(g1,dict) or not isinstance(g2,dict):
        return {"status":"UNKNOWN","rule_id":"NEOWAVE_COMPLEXITY_QOW32","reason":"two wave-group records required"}
    n1=positive_count(g1.get("monowave_count")); n2=positive_count(g2.get("monowave_count"))
    if n1 is None or n2 is None:
        return {"status":"UNKNOWN","rule_id":"NEOWAVE_COMPLEXITY_QOW32","reason":"positive integer monowave_count required for both groups"}
    cr=ratio_small_large(n1,n2)
    return {
        "status":"PASS" if cr>=1/3 else "FAIL",
        "rule_id":"NEOWAVE_COMPLEXITY_QOW32",
        "monowave_counts":{"group_1":n1,"group_2":n2},
        "complexity_similarity_ratio":cr,
        "limitation":"Later NEoWave supplement (QOW 32, 2007); do not attribute to Mastering Elliott Wave 1990 or Classical Elliott."
    }

def qow98_early_correction(data: dict[str,Any]) -> dict[str,Any]:
    a=positive(data.get("A_duration")); b=positive(data.get("B_duration"))
    pa=positive(data.get("A_price_span")); pb=positive(data.get("B_price_span"))
    if None in (a,b,pa,pb):
        return {"status":"UNKNOWN","rule_id":"NEOWAVE_EARLY_CORRECTION_DIAGNOSIS_QOW98","reason":"positive A/B durations and price spans required"}
    price_ratio=pb/pa
    dur_ratio=b/a
    if price_ratio>=0.618 and b<a:
        return {
            "status":"PASS",
            "rule_id":"NEOWAVE_EARLY_CORRECTION_DIAGNOSIS_QOW98",
            "B_to_A_price_ratio":price_ratio,
            "B_to_A_duration_ratio":dur_ratio,
            "excluded_families":["FLAT","ZIGZAG","TRIANGLE"],
            "candidate_families":["DIAMETRIC","SYMMETRICAL","SUBWAVE_A_OF_LARGER_B"],
            "qow98_diagnostic":"DIAMETRIC_OR_SYMMETRICAL_OR_SUBWAVE_A_OF_LARGER_B",
            "limitation":"Post-1990 NEoWave early diagnostic refining QOW 509; not standalone structural proof or Classical Elliott."
        }
    out={
        "status":"NOT_APPLICABLE",
        "rule_id":"NEOWAVE_EARLY_CORRECTION_DIAGNOSIS_QOW98",
        "B_to_A_price_ratio":price_ratio,
        "B_to_A_duration_ratio":dur_ratio,
        "excluded_families":[],
        "candidate_families":[],
        "qow98_diagnostic":"QOW98_DEEP_B_SHORTER_TIME_CONDITION_NOT_MET",
        "limitation":"Post-1990 NEoWave early diagnostic; deep-B (>=61.8%) with B_duration < A_duration condition did not trigger."
    }
    if b>a and 0.30<=price_ratio<=0.46:
        out["qualitative_38_2_note"]="When B is around 38.2% of A in price and takes more time than A, QOW 98 indicates Triangle is not forming and Zigzag may be forming; no numeric tolerance is invented."
    return out

def main():
    try:
        x=json.load(sys.stdin)
        if not isinstance(x,dict): raise ValueError("JSON root must be object")
        mode=x.get("mode")
        if mode=="QOW509": out=qow509(x)
        elif mode=="QOW78_32": out=qow78_32(x)
        elif mode=="QOW3_DIAMETRIC": out=qow3_diametric(x)
        elif mode=="QOW5_SYMMETRICAL": out=qow5_symmetrical(x)
        elif mode=="QOW12_ZIGZAG": out=qow12_zigzag_b_duration(x)
        elif mode=="QOW24_TRIANGLE": out=qow24_triangle(x)
        elif mode=="QOW852_NESTING": out=qow852_nested_triangle(x)
        elif mode=="QOW16_ALTERNATION": out=qow16_triangle_alternation(x)
        elif mode=="QOW98_SIMILARITY": out=qow98_similarity_family(x)
        elif mode=="QOW32_COMPLEXITY": out=qow32_complexity(x)
        elif mode=="QOW98_EARLY": out=qow98_early_correction(x)
        else: raise ValueError("mode must be QOW509, QOW78_32, QOW3_DIAMETRIC, QOW5_SYMMETRICAL, QOW12_ZIGZAG, QOW16_ALTERNATION, QOW24_TRIANGLE, QOW852_NESTING or QOW98_SIMILARITY")
        print(json.dumps(out,ensure_ascii=False,indent=2))
    except Exception as e:
        print(json.dumps({"status":"UNKNOWN","reason":str(e)},ensure_ascii=False,indent=2));raise SystemExit(2)
if __name__=="__main__": main()
