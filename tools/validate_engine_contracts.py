#!/usr/bin/env python3
"""Validate Step 2 request/result contracts and execute the checked-in example."""
from __future__ import annotations
import json
import sys
from pathlib import Path
from jsonschema import Draft202012Validator

ROOT=Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0,str(ROOT))
from tools.elliott_rule_engine import evaluate_request
def load(path):
    return json.loads((ROOT/path).read_text(encoding="utf-8"))

def main():
    request_schema=load(Path("rules/elliott_engine_request.schema.json"))
    result_schema=load(Path("rules/elliott_engine_result.schema.json"))
    request=load(Path("examples/engine_request_neowave_qow12.json"))
    Draft202012Validator.check_schema(request_schema)
    Draft202012Validator.check_schema(result_schema)
    Draft202012Validator(request_schema).validate(request)
    result=evaluate_request(request)
    Draft202012Validator(result_schema).validate(result)
    if result["result_count"] != len(request["rules"]):
        raise SystemExit("FAIL: result count does not match request")
    print("PASS: engine request/result schemas are valid; example request executes and validates.")
    print("SUMMARY: "+json.dumps(result["summary"],sort_keys=True))

if __name__=="__main__":
    main()
