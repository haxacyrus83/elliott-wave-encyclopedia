#!/usr/bin/env python3
"""Deterministic, school-isolated dispatcher for the encyclopedia's machine-readable rules.

The engine orchestrates existing source-scoped screens. It is not a chart reader,
pivot detector, autonomous wave counter, probability model, or proof of a pattern.
PARTIAL rules may return provisional results; UNVERIFIED/DISPUTED rules are blocked.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
REGISTRY_PATH = ROOT / "rules" / "elliott_rules.v1.json"
VALID_SCHOOLS = {"CLASSICAL", "NEOWAVE"}
VALID_STATUSES = {"PASS", "FAIL", "UNKNOWN", "NOT_APPLICABLE"}
BLOCKED_VERIFICATION = {"UNVERIFIED", "DISPUTED"}


def _canonical_hash(value: Any) -> str:
    raw = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _load_registry() -> dict[str, Any]:
    registry = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))
    rules = registry.get("rules")
    if not isinstance(rules, list):
        raise ValueError("rule registry must contain a rules array")
    ids = [r.get("rule_id") for r in rules if isinstance(r, dict)]
    if len(ids) != len(rules) or len(ids) != len(set(ids)):
        raise ValueError("rule registry contains malformed or duplicate rule IDs")
    return registry


def _check(rule_id: str, status: str, evidence: dict[str, Any], reason: str,
           diagnostic: dict[str, Any] | None = None) -> dict[str, Any]:
    if status not in VALID_STATUSES:
        status = "UNKNOWN"
        reason = "adapter received an unsupported status"
    out = {"rule_id": rule_id, "status": status, "evidence": evidence, "reason": reason}
    if diagnostic is not None:
        out["diagnostic"] = diagnostic
    return out


def _impulse(rule_id: str, data: dict[str, Any]) -> dict[str, Any]:
    from tools.classical_impulse_checks import evaluate_standard_impulse
    result = evaluate_standard_impulse(data)
    match = next((x for x in result.get("checks", []) if x.get("rule_id") == rule_id), None)
    if match is None:
        return _check(rule_id, "UNKNOWN", {}, result.get("reason", "required impulse check unavailable"),
                      {"screen_status": result.get("status"), "interpretation": result.get("interpretation")})
    return _check(rule_id, match.get("status", "UNKNOWN"), match.get("evidence", {}),
                  match.get("reason", "no reason supplied"),
                  {"input_checks": result.get("input_checks", []), "screen_interpretation": result.get("interpretation")})


def _correction(rule_id: str, data: dict[str, Any]) -> dict[str, Any]:
    from tools.classical_correction_screen import screen_classical_correction
    result = screen_classical_correction(data)
    candidate_id = {
        "CLASSIC_ZIGZAG_INTERNAL_STRUCTURE": "ZIGZAG_5_3_5",
        "CLASSIC_FLAT_INTERNAL_STRUCTURE": "FLAT_3_3_5",
    }[rule_id]
    candidate = next((x for x in result.get("candidates", []) if x.get("candidate") == candidate_id), None)
    if candidate is None:
        return _check(rule_id, "UNKNOWN", {}, result.get("reason", "candidate screen unavailable"),
                      {"screen_status": result.get("status"), "measurements": result.get("measurements")})
    return _check(rule_id, candidate.get("status", "UNKNOWN"),
                  {"checks": candidate.get("checks", []), "geometry_label": candidate.get("geometry_label")},
                  "candidate status from classical A/B/C correction screen",
                  {"screen_status": result.get("status"), "interpretation": result.get("interpretation")})


def _neowave(rule_id: str, data: dict[str, Any]) -> dict[str, Any]:
    from tools import neo_wave_source_diagnostics as neo

    if rule_id in {"NEOWAVE_SIMILARITY_QOW78", "NEOWAVE_COMPLEXITY_QOW32"}:
        raw = neo.qow78_32(data)
        key = "qow78_price_or_time_candidate" if rule_id == "NEOWAVE_SIMILARITY_QOW78" else "qow32_complexity_similarity"
        value = raw.get(key)
        status = value if value in VALID_STATUSES else "UNKNOWN"
        evidence = {k: v for k, v in raw.items() if k != "limitation"}
        return _check(rule_id, status, evidence, raw.get("limitation", raw.get("reason", "QOW78/32 diagnostic")))

    handlers = {
        "NEOWAVE_ZIGZAG_B_DURATION_QOW12": neo.qow12_zigzag_b_duration,
        "NEOWAVE_NESTED_TRIANGLE_VARIATIONS_QOW852": neo.qow852_nested_triangle,
    }
    if rule_id in handlers:
        raw = handlers[rule_id](data)
        status = raw.get("status") if raw.get("status") in VALID_STATUSES else "UNKNOWN"
        return _check(rule_id, status, {k: v for k, v in raw.items() if k not in {"status", "reason", "limitation"}},
                      raw.get("reason", raw.get("interpretation", raw.get("limitation", "source-scoped diagnostic"))), raw)

    diagnostics = {
        "NEOWAVE_DIAMETRIC_SEVEN_LEGS": neo.qow3_diametric,
        "NEOWAVE_QOW509_EARLY_CORRECTION_DIAGNOSIS": neo.qow509,
        "NEOWAVE_SYMMETRICAL_NINE_LEGS_QOW5": neo.qow5_symmetrical,
        "NEOWAVE_TRIANGLE_CLASSIFICATION_QOW24": neo.qow24_triangle,
        "NEOWAVE_TRIANGLE_REVERSE_ALTERNATION_QOW16": neo.qow16_triangle_alternation,
        "NEOWAVE_EARLY_CORRECTION_DIAGNOSIS_QOW98": neo.qow98_early_correction_diagnosis,
        "NEOWAVE_PATTERN_FAMILY_SIMILARITY_QOW98": neo.qow98_similarity_family,
    }
    raw = diagnostics[rule_id](data)
    raw_status = raw.get("status")
    if raw_status in VALID_STATUSES:
        status = raw_status
    else:
        # SCREENED means a diagnostic was produced, not that a complete pattern passed.
        status = "UNKNOWN"
    return _check(rule_id, status,
                  {k: v for k, v in raw.items() if k not in {"status", "reason", "limitation"}},
                  raw.get("reason", raw.get("limitation", "diagnostic only; no complete structural verdict")),
                  raw)


def evaluate_rule(rule_id: str, school: str, data: dict[str, Any],
                  registry: dict[str, Any] | None = None) -> dict[str, Any]:
    """Evaluate one registered rule with strict school and verification guards."""
    registry = registry or _load_registry()
    if school not in VALID_SCHOOLS:
        return _check(rule_id, "UNKNOWN", {}, "school must be CLASSICAL or NEOWAVE")
    if not isinstance(data, dict):
        return _check(rule_id, "UNKNOWN", {}, "rule input data must be a JSON object")

    rule = next((r for r in registry["rules"] if r.get("rule_id") == rule_id), None)
    if rule is None:
        return _check(rule_id, "UNKNOWN", {}, "rule_id is not present in the active registry")
    if rule.get("school") != school:
        return _check(rule_id, "NOT_APPLICABLE", {}, "cross-school execution blocked: requested school does not match registry")
    verification = rule.get("verification_status", "UNVERIFIED")
    if verification in BLOCKED_VERIFICATION:
        return _check(rule_id, "UNKNOWN", {}, f"execution blocked because verification_status is {verification}")
    if rule.get("implementation_status") == "NOT_IMPLEMENTED" or not rule.get("implementation_locator"):
        return _check(rule_id, "UNKNOWN", {}, "no evaluator is registered for this rule")

    try:
        if rule_id == "CLASSIC_DIAGONAL_GRAMMAR_EWI":
            from tools.classical_diagonal_screen import screen_classical_diagonal
            raw = screen_classical_diagonal(data)
            outcome = _check(rule_id, raw.get("status", "UNKNOWN"),
                             raw.get("evidence", {}), raw.get("reason", raw.get("limitation", "diagonal screen")),
                             raw)
        elif rule_id.startswith("CLASSIC_IMPULSE_"):
            outcome = _impulse(rule_id, data)
        elif rule_id in {"CLASSIC_ZIGZAG_INTERNAL_STRUCTURE", "CLASSIC_FLAT_INTERNAL_STRUCTURE"}:
            outcome = _correction(rule_id, data)
        elif rule_id.startswith("NEOWAVE_"):
            outcome = _neowave(rule_id, data)
        else:
            outcome = _check(rule_id, "UNKNOWN", {}, "registered evaluator adapter is not implemented")
    except (TypeError, ValueError, KeyError, ZeroDivisionError) as exc:
        outcome = _check(rule_id, "UNKNOWN", {}, f"invalid or incomplete input: {type(exc).__name__}: {exc}")

    outcome["school"] = school
    outcome["verification_status"] = verification
    outcome["source_profile"] = rule.get("source_profile")
    outcome["implementation_status"] = rule.get("implementation_status")
    outcome["source_locator"] = rule.get("source_locator")
    return outcome


def evaluate_request(request: dict[str, Any]) -> dict[str, Any]:
    """Evaluate one or more rules and return a reproducible, provenance-bearing envelope."""
    if not isinstance(request, dict):
        raise ValueError("request root must be a JSON object")
    school = request.get("school")
    rules = request.get("rules")
    data = request.get("data")
    if school not in VALID_SCHOOLS:
        raise ValueError("school must be CLASSICAL or NEOWAVE")
    if not isinstance(rules, list) or not rules or any(not isinstance(x, str) for x in rules):
        raise ValueError("rules must be a non-empty array of rule_id strings")
    if len(rules) != len(set(rules)):
        raise ValueError("duplicate rule IDs are not allowed in one request")
    if not isinstance(data, dict):
        raise ValueError("data must be a JSON object")

    registry = _load_registry()
    results = [evaluate_rule(rule_id, school, data, registry) for rule_id in rules]
    raw_hash = _canonical_hash(request)
    registry_hash = _canonical_hash(registry)
    return {
        "engine": "elliott-wave-rule-engine",
        "engine_version": "0.1.0",
        "registry_version": registry.get("schema_version"),
        "school": school,
        "input_sha256": raw_hash,
        "registry_sha256": registry_hash,
        "result_count": len(results),
        "summary": {
            "PASS": sum(x["status"] == "PASS" for x in results),
            "FAIL": sum(x["status"] == "FAIL" for x in results),
            "UNKNOWN": sum(x["status"] == "UNKNOWN" for x in results),
            "NOT_APPLICABLE": sum(x["status"] == "NOT_APPLICABLE" for x in results),
        },
        "results": results,
        "limitations": [
            "The engine evaluates supplied measurements and caller-labelled subdivisions; it does not read charts or discover pivots.",
            "A PASS is limited to the named predicate and is not proof of a complete wave count.",
            "PARTIAL verification remains visible in every result; no probabilities or trade recommendations are generated.",
            "NEoWave SCREENED diagnostics are returned as UNKNOWN rule verdicts unless the source-specific evaluator explicitly emits PASS or FAIL.",
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", nargs="?", help="JSON request file; defaults to stdin")
    args = parser.parse_args()
    try:
        raw = Path(args.input).read_text(encoding="utf-8") if args.input else sys.stdin.read()
        request = json.loads(raw)
        print(json.dumps(evaluate_request(request), ensure_ascii=False, indent=2, sort_keys=True))
    except Exception as exc:
        print(json.dumps({"error": str(exc), "status": "UNKNOWN"}, ensure_ascii=False, indent=2))
        raise SystemExit(2)


if __name__ == "__main__":
    main()
