#!/usr/bin/env python3
"""Validate the rule registry against its Draft 2020-12 JSON Schema."""
import json
from pathlib import Path
from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[1]
schema_path = ROOT / "rules" / "elliott_rules.schema.json"
data_path = ROOT / "rules" / "elliott_rules.v1.json"
schema = json.loads(schema_path.read_text(encoding="utf-8"))
data = json.loads(data_path.read_text(encoding="utf-8"))
Draft202012Validator.check_schema(schema)
validator = Draft202012Validator(schema)
errors = sorted(validator.iter_errors(data), key=lambda e: list(map(str, e.path)))
if errors:
    for error in errors:
        where = ".".join(map(str, error.path)) or "<root>"
        print(f"ERROR {where}: {error.message}")
    raise SystemExit(1)
print("PASS: rule registry conforms to Draft 2020-12 JSON Schema.")
