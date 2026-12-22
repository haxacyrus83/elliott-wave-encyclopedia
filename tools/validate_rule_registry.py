#!/usr/bin/env python3
"""Validate the Elliott rule registry's structural contract (stdlib only).

This checks registry shape and metadata completeness. It does NOT prove that
rule predicates are mathematically correct or that source citations support them.
"""
from __future__ import annotations
import json
import sys
from pathlib import Path

REQUIRED = {
    "rule_id", "school", "source_profile", "rule_class", "scope",
    "predicate", "measurement", "exceptions", "verification_status",
    "source_locator", "tests", "source_review_status", "source_review_date", "implementation_status", "implementation_locator",
}
TESTS = {"positive", "negative", "boundary", "unknown"}
SCHOOLS = {"CLASSICAL", "NEOWAVE"}
STATUSES = {"VERIFIED", "PARTIAL", "UNVERIFIED", "DISPUTED"}
RESULTS = {"PASS", "FAIL", "UNKNOWN", "NOT_APPLICABLE"}

def fail(message: str) -> None:
    print(f"FAIL: {message}")
    raise SystemExit(1)

def main() -> None:
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("rules/elliott_rules.v1.json")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        fail(f"cannot parse {path}: {exc}")
    if not isinstance(data, dict):
        fail("root must be an object")
    for key in ("schema_version", "registry_status", "result_enum", "verification_enum", "rules"):
        if key not in data:
            fail(f"missing root key: {key}")
    if set(data["result_enum"]) != RESULTS:
        fail("result_enum does not match the supported result states")
    if set(data["verification_enum"]) != STATUSES:
        fail("verification_enum does not match the supported verification states")
    if not isinstance(data["rules"], list) or not data["rules"]:
        fail("rules must be a non-empty array")

    seen = set()
    errors = []
    for i, rule in enumerate(data["rules"]):
        prefix = f"rules[{i}]"
        if not isinstance(rule, dict):
            errors.append(f"{prefix} must be an object")
            continue
        missing = REQUIRED - set(rule)
        if missing:
            errors.append(f"{prefix} missing {sorted(missing)}")
            continue
        rid = rule["rule_id"]
        if rid in seen:
            errors.append(f"duplicate rule_id: {rid}")
        seen.add(rid)
        if rule["school"] not in SCHOOLS:
            errors.append(f"{rid}: unsupported school")
        if rule["verification_status"] not in STATUSES:
            errors.append(f"{rid}: unsupported verification_status")
        if not isinstance(rule["scope"], dict) or not {"pattern", "position"} <= set(rule["scope"]):
            errors.append(f"{rid}: scope requires pattern and position")
        if not isinstance(rule["exceptions"], list):
            errors.append(f"{rid}: exceptions must be an array")
        if not isinstance(rule["tests"], dict) or set(rule["tests"]) != TESTS:
            errors.append(f"{rid}: tests must contain exactly {sorted(TESTS)}")
        elif any(not isinstance(v, str) or not v.strip() for v in rule["tests"].values()):
            errors.append(f"{rid}: every test fixture must be a non-empty string")
        if rule.get("source_review_status") not in {"DIRECT_OFFICIAL_SOURCE_REVIEWED_EWI_WAVEOPEDIA", "DIRECT_AUTHOR_SOURCE_REVIEWED_NEOWAVE_QOW", "NOT_REVIEWED"}:
            errors.append(f"{rid}: invalid or missing source_review_status")
        if rule.get("implementation_status") not in {"LIMITED_SCREEN_IMPLEMENTED", "NOT_IMPLEMENTED"}:
            errors.append(f"{rid}: invalid or missing implementation_status")
        if rule.get("implementation_status") == "LIMITED_SCREEN_IMPLEMENTED" and not rule.get("implementation_locator"):
            errors.append(f"{rid}: implemented rule requires implementation_locator")
        if rule.get("implementation_status") == "NOT_IMPLEMENTED" and rule.get("implementation_locator") is not None:
            errors.append(f"{rid}: NOT_IMPLEMENTED rule must not claim implementation_locator")
        for field in ("source_profile", "rule_class", "predicate", "measurement", "source_locator"):
            if not isinstance(rule[field], str) or not rule[field].strip():
                errors.append(f"{rid}: {field} must be non-empty text")

    if errors:
        for error in errors:
            print(f"ERROR: {error}")
        raise SystemExit(1)
    print(f"PASS: {len(seen)} rules; unique IDs; source provenance, implementation mapping and four fixture descriptions present.")
    print("LIMITATION: this is a structural metadata check, not a rule-engine or source-authenticity test.")
    if any(r["verification_status"] != "VERIFIED" for r in data["rules"]):
        print("NOTICE: one or more rules remain non-VERIFIED; do not treat the registry as fully audited.")

if __name__ == "__main__":
    main()
