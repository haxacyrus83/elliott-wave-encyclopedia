#!/usr/bin/env python3
"""Causal OHLCV swing extraction and conservative Classical structure screening.

This module proposes auditable candidates; it does not claim complete Elliott counts.
"""
from __future__ import annotations
import argparse, json, math, sys
from pathlib import Path
from typing import Any

REQUIRED = ("timestamp", "open", "high", "low", "close", "volume")

def validate_bars(bars: Any) -> list[str]:
    errors=[]
    if not isinstance(bars,list) or len(bars)<3:
        return ["bars must be an array containing at least three OHLCV records"]
    previous=None
    for i,b in enumerate(bars):
        if not isinstance(b,dict) or any(k not in b for k in REQUIRED):
            errors.append(f"bar[{i}] missing required OHLCV fields"); continue
        vals=[]
        for k in REQUIRED:
            try: v=float(b[k])
            except (TypeError,ValueError): errors.append(f"bar[{i}].{k} is not numeric"); continue
            if not math.isfinite(v): errors.append(f"bar[{i}].{k} is not finite")
            vals.append(v)
        if len(vals)!=6: continue
        ts,o,h,l,c,v=vals
        if previous is not None and ts<=previous: errors.append(f"bar[{i}] timestamp is not strictly increasing")
        previous=ts
        if h<max(o,c,l) or l>min(o,c,h): errors.append(f"bar[{i}] violates OHLC high/low geometry")
        if v<0: errors.append(f"bar[{i}] volume is negative")
    return errors

def detect_confirmed_pivots(bars: list[dict[str,Any]], left: int=2, right: int=2) -> list[dict[str,Any]]:
    if left<1 or right<1: raise ValueError("left and right windows must be >= 1")
    out=[]
    for i in range(left, len(bars)-right):
        window=bars[i-left:i+right+1]
        high=float(bars[i]["high"]); low=float(bars[i]["low"])
        is_high=all(high>float(x["high"]) for j,x in enumerate(window) if j!=left)
        is_low=all(low<float(x["low"]) for j,x in enumerate(window) if j!=left)
        if is_high == is_low: continue
        kind="HIGH" if is_high else "LOW"
        price=high if is_high else low
        p={"index":i,"timestamp":bars[i]["timestamp"],"price":price,"kind":kind,
           "confirmed_at":bars[i+right]["timestamp"],"confirmation_index":i+right,
           "left_bars":left,"right_bars":right}
        if out and out[-1]["kind"]==kind:
            more_extreme=(price>out[-1]["price"]) if kind=="HIGH" else (price<out[-1]["price"])
            if more_extreme: out[-1]=p
        else: out.append(p)
    return out

def _segment(pivots: list[dict[str,Any]]) -> list[dict[str,Any]]:
    return [{"wave":i+1,"start":pivots[i],"end":pivots[i+1],
             "direction":"UP" if pivots[i+1]["price"]>pivots[i]["price"] else "DOWN",
             "change":pivots[i+1]["price"]-pivots[i]["price"]} for i in range(len(pivots)-1)]

def screen_impulse(p: list[dict[str,Any]]) -> dict[str,Any]:
    if len(p)!=6: return {"status":"UNKNOWN","reason":"impulse screen requires six alternating pivots (origin plus waves 1–5)"}
    s=_segment(p); up=s[0]["direction"]=="UP"
    if any(x["direction"] != ("UP" if (i%2==0)==up else "DOWN") for i,x in enumerate(s)):
        return {"status":"FAIL","reason":"segments do not alternate in direction"}
    origin=p[0]["price"]; w1=p[1]["price"]-origin; w2=p[2]["price"]-p[1]["price"]
    w3=p[3]["price"]-p[2]["price"]; w4=p[4]["price"]-p[3]["price"]; w5=p[5]["price"]-p[4]["price"]
    sign=1 if up else -1
    a,b,c,d,e=[x*sign for x in (w1,w2,w3,w4,w5)]
    checks={
      "wave_2_does_not_retrace_origin": b > -a,
      "wave_3_not_shortest": abs(c)>=min(abs(a),abs(e)),
      "wave_4_no_wave_1_overlap": (p[4]["price"]>p[1]["price"]) if up else (p[4]["price"]<p[1]["price"]),
      "wave_3_progresses_beyond_wave_1": c>0 and (p[3]["price"]>p[1]["price"] if up else p[3]["price"]<p[1]["price"])
    }
    return {"status":"PASS" if all(checks.values()) else "FAIL","checks":checks,
            "reason":"limited five-wave geometry screen; subdivision and degree are not verified"}

def screen_abc(p: list[dict[str,Any]]) -> dict[str,Any]:
    if len(p)!=4: return {"status":"UNKNOWN","reason":"ABC screen requires four pivots"}
    s=_segment(p)
    if len({x["direction"] for x in s})<2: return {"status":"FAIL","reason":"A/B/C legs do not show corrective alternation"}
    return {"status":"UNKNOWN","reason":"ABC endpoints alone cannot verify 5-3-5 or 3-3-5 subdivisions"}

def analyze(request: dict[str,Any]) -> dict[str,Any]:
    if not isinstance(request,dict): raise ValueError("request must be an object")
    bars=request.get("bars")
    errors=validate_bars(bars)
    if errors: return {"agent":"elliott-structure-counting","status":"INVALID_DATA","errors":errors,"candidates":[]}
    left=int(request.get("left_bars",2)); right=int(request.get("right_bars",2))
    pivots=detect_confirmed_pivots(bars,left,right)
    candidates=[]
    for i in range(max(0,len(pivots)-5)):
        chunk=pivots[i:i+6]
        if len(chunk)==6:
            result=screen_impulse(chunk)
            if result["status"]!="FAIL": candidates.append({"type":"CLASSICAL_IMPULSE_CANDIDATE","pivot_start":i,"pivots":chunk,"screen":result})
    for i in range(max(0,len(pivots)-3)):
        chunk=pivots[i:i+4]
        result=screen_abc(chunk)
        if result["status"]!="FAIL": candidates.append({"type":"CLASSICAL_ABC_CANDIDATE","pivot_start":i,"pivots":chunk,"screen":result})
    return {"agent":"elliott-structure-counting","version":"0.1.0","status":"PROVISIONAL",
      "symbol":request.get("symbol"),"timeframe":request.get("timeframe"),
      "pivot_method":{"type":"confirmed_fractal","left_bars":left,"right_bars":right},
      "bar_count":len(bars),"confirmed_pivot_count":len(pivots),"pivots":pivots,
      "candidate_count":len(candidates),"candidates":candidates,
      "causality":{"no_lookahead":True,"pivot_time_is_separate_from_confirmation_time":True},
      "limitations":["Classical structural screening only; no NEoWave inference.",
       "No automatic subdivision recognition, degree assignment, chart-image reading or live feed.",
       "PASS is a limited geometry screen, not proof of a complete Elliott count.",
       "No probabilities, trade signals or investment recommendations."]}

def main():
    ap=argparse.ArgumentParser(description=__doc__); ap.add_argument("input",nargs="?"); args=ap.parse_args()
    raw=Path(args.input).read_text(encoding="utf-8") if args.input else sys.stdin.read()
    try: print(json.dumps(analyze(json.loads(raw)),ensure_ascii=False,indent=2))
    except Exception as exc:
        print(json.dumps({"agent":"elliott-structure-counting","status":"UNKNOWN","error":str(exc)},indent=2)); raise SystemExit(2)
if __name__=="__main__": main()
