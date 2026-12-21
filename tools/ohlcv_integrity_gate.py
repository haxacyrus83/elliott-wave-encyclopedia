#!/usr/bin/env python3
"""Deterministic OHLCV integrity gate; not a market-data provenance verifier."""
from __future__ import annotations
import json, math, sys
from datetime import datetime
from typing import Any

def finite(v: Any) -> float | None:
    if isinstance(v,bool) or v is None: return None
    try: x=float(v)
    except (TypeError,ValueError): return None
    return x if math.isfinite(x) else None

def parse_time(v: Any) -> float | None:
    if not isinstance(v,str) or not v.strip(): return None
    try:
        s=v.replace("Z","+00:00")
        dt=datetime.fromisoformat(s)
        if dt.tzinfo is None: return None
        return dt.timestamp()
    except (ValueError,OverflowError): return None

def validate_ohlcv(data: dict[str,Any]) -> dict[str,Any]:
    bars=data.get("bars")
    if not isinstance(bars,list) or not bars:
        return {"status":"UNKNOWN","checks":[],"reason":"non-empty bars array required"}
    errors=[]; warnings=[]; parsed=[]; seen=set(); prev=None
    for i,b in enumerate(bars):
        if not isinstance(b,dict):
            errors.append({"bar":i,"issue":"BAR_NOT_OBJECT"});continue
        ts=parse_time(b.get("timestamp"))
        if ts is None:
            errors.append({"bar":i,"issue":"TIMESTAMP_MISSING_INVALID_OR_TIMEZONE_NAIVE"})
        else:
            if ts in seen: errors.append({"bar":i,"issue":"DUPLICATE_TIMESTAMP"})
            if prev is not None and ts<prev: errors.append({"bar":i,"issue":"TIMESTAMPS_NOT_STRICTLY_ORDERED"})
            if prev is not None and ts==prev: pass
            seen.add(ts);prev=ts
        vals={k:finite(b.get(k)) for k in ("open","high","low","close")}
        missing=[k for k,v in vals.items() if v is None]
        if missing:
            errors.append({"bar":i,"issue":"PRICE_MISSING_OR_NONFINITE","fields":missing});continue
        o,h,l,c=(vals[k] for k in ("open","high","low","close"))
        if min(o,h,l,c)<=0 and data.get("price_domain","positive")=="positive":
            errors.append({"bar":i,"issue":"NONPOSITIVE_PRICE_OUTSIDE_DECLARED_DOMAIN"})
        if h<max(o,c,l): errors.append({"bar":i,"issue":"HIGH_BELOW_OPEN_CLOSE_OR_LOW"})
        if l>min(o,c,h): errors.append({"bar":i,"issue":"LOW_ABOVE_OPEN_CLOSE_OR_HIGH"})
        vol=b.get("volume")
        if vol is None: warnings.append({"bar":i,"issue":"VOLUME_MISSING"})
        else:
            v=finite(vol)
            if v is None or v<0: errors.append({"bar":i,"issue":"VOLUME_INVALID"})
        parsed.append({"timestamp":ts,"open":o,"high":h,"low":l,"close":c})
    if len(bars)==1: warnings.append({"issue":"SINGLE_BAR_CANNOT_ESTABLISH_SERIES_CONTINUITY"})
    if data.get("interval_seconds") is not None:
        interval=finite(data.get("interval_seconds"))
        if interval is None or interval<=0:
            errors.append({"issue":"INTERVAL_SECONDS_INVALID"})
        elif all(x["timestamp"] is not None for x in parsed):
            for i in range(1,len(parsed)):
                delta=parsed[i]["timestamp"]-parsed[i-1]["timestamp"]
                if delta>interval*1.5:
                    warnings.append({"bar":i,"issue":"TIME_GAP_OR_MISSING_BARS","elapsed_seconds":delta})
                elif delta<interval*0.5:
                    warnings.append({"bar":i,"issue":"IRREGULAR_OR_DUPLICATE_INTERVAL","elapsed_seconds":delta})
    status="FAIL" if errors else ("WARN" if warnings else "PASS")
    return {
        "status":status,
        "bar_count":len(bars),
        "checks":[
            {"rule_id":"OHLC_FINITE_AND_PRESENT","status":"FAIL" if any(x["issue"]=="PRICE_MISSING_OR_NONFINITE" for x in errors) else "PASS"},
            {"rule_id":"OHLC_ENVELOPE_VALID","status":"FAIL" if any(x["issue"] in ("HIGH_BELOW_OPEN_CLOSE_OR_LOW","LOW_ABOVE_OPEN_CLOSE_OR_HIGH") for x in errors) else "PASS"},
            {"rule_id":"TIMESTAMP_AWARE_AND_ORDERED","status":"FAIL" if any("TIMESTAMP" in x["issue"] for x in errors) else "PASS"},
            {"rule_id":"VOLUME_VALID_WHEN_PRESENT","status":"FAIL" if any(x["issue"]=="VOLUME_INVALID" for x in errors) else ("WARN" if any(x["issue"]=="VOLUME_MISSING" for x in warnings) else "PASS")}
        ],
        "errors":errors,"warnings":warnings,
        "limitations":["Does not verify source authenticity, symbol/venue identity, corporate actions, futures rolls, session calendars, timezone provenance, completeness against an external exchange calendar or true intrabar high/low ordering.","PASS means only these local structural checks passed; it is not proof of data correctness or wave-count validity."]
    }

def main():
    try:
        obj=json.load(sys.stdin)
        if not isinstance(obj,dict): raise ValueError("JSON root must be object")
        print(json.dumps(validate_ohlcv(obj),ensure_ascii=False,indent=2))
    except Exception as e:
        print(json.dumps({"status":"UNKNOWN","reason":str(e)},ensure_ascii=False,indent=2));raise SystemExit(2)
if __name__=="__main__": main()
