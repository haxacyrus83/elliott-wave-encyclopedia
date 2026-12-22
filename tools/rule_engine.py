#!/usr/bin/env python3
"""Unified registry-backed Rule Engine for all 21 Classical & NEoWave rules.

Loads rules/elliott_rules.v1.json, enforces strict school isolation
(CLASSICAL vs NEOWAVE), applies NEoWave QOW509/QOW98/QOW12 precedence,
and normalizes outputs to ResultStatus (PASS | FAIL | UNKNOWN | NOT_APPLICABLE).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from tools.classical_correction_screen import screen_classical_correction
from tools.classical_impulse_checks import evaluate_standard_impulse
from tools.classical_pattern_grammar import evaluate_classical_pattern_grammar
from tools.neo_wave_source_diagnostics import (
    qow12_zigzag_b_duration,
    qow16_triangle_alternation,
    qow24_triangle,
    qow32_complexity,
    qow3_diametric,
    qow509,
    qow5_symmetrical,
    qow78_32,
    qow852_nested_triangle,
    qow98_early_correction,
    qow98_similarity_family,
)
from tools.runtime_logging import ResultStatus, normalize_result_status


def load_registry(root: Path = ROOT_DIR) -> dict[str, dict[str, Any]]:
    path = Path(root) / "rules" / "elliott_rules.v1.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    return {r["rule_id"]: r for r in data.get("rules", [])}


def _envelope(
    rule: dict[str, Any],
    status: str,
    evidence: Any,
    reason: str,
    school_requested: str,
) -> dict[str, Any]:
    return {
        "rule_id": rule["rule_id"],
        "school": rule["school"],
        "requested_school": school_requested,
        "source_profile": rule["source_profile"],
        "verification_status": rule["verification_status"],
        "status": normalize_result_status(status),
        "evidence": evidence,
        "reason": reason,
    }


def evaluate_rule(
    rule_id: str,
    payload: dict[str, Any],
    school: str,
    root: Path = ROOT_DIR,
) -> dict[str, Any]:
    if school not in ("CLASSICAL", "NEOWAVE"):
        raise ValueError("school must be CLASSICAL or NEOWAVE")
    registry = load_registry(root)
    if rule_id not in registry:
        raise ValueError(f"unknown rule_id: {rule_id}")
    rule = registry[rule_id]

    # Strict cross-school guard
    if rule["school"] != school:
        return _envelope(
            rule,
            ResultStatus.NOT_APPLICABLE,
            {"cross_school_blocked": True},
            f"Rule {rule_id} belongs to {rule['school']} and cannot be applied under {school}",
            school,
        )

    # Classical Impulse hard rules
    if rule_id in {
        "CLASSIC_IMPULSE_W2_ORIGIN",
        "CLASSIC_IMPULSE_W3_NOT_SHORTEST",
        "CLASSIC_IMPULSE_W3_BEYOND_W1",
        "CLASSIC_IMPULSE_W4_NO_OVERLAP",
        "CLASSIC_IMPULSE_W4_NOT_FULL_RETRACE",
    }:
        res = evaluate_standard_impulse(payload)
        match = next((c for c in res.get("checks", []) if c["rule_id"] == rule_id), None)
        if match is None:
            return _envelope(rule, res.get("status", ResultStatus.UNKNOWN), res, res.get("reason", "incomplete input"), school)
        return _envelope(rule, match["status"], match.get("evidence", {}), match.get("reason", ""), school)

    # Classical Structural & Diagonal rules
    if rule_id in {"CLASSIC_IMPULSE_W3_SUBDIVISION", "CLASSIC_IMPULSE_W2_W4_CORRECTIVE_SUBDIVISION"}:
        res = evaluate_classical_pattern_grammar({**payload, "pattern": "STANDARD_IMPULSE"})
        match = next((c for c in res.get("checks", []) if c["rule_id"] == rule_id), None)
        return _envelope(rule, match["status"] if match else ResultStatus.UNKNOWN, match or res, (match or {}).get("reason", ""), school)

    if rule_id == "CLASSIC_DIAGONAL_GRAMMAR_EWI":
        res = evaluate_classical_pattern_grammar({**payload, "pattern": "DIAGONAL"})
        c = res["checks"][0]
        return _envelope(rule, c["status"], c.get("evidence", {}), c.get("reason", ""), school)

    if rule_id == "CLASSIC_ZIGZAG_INTERNAL_STRUCTURE":
        res = evaluate_classical_pattern_grammar({**payload, "pattern": "ZIGZAG"})
        c = res["checks"][0]
        return _envelope(rule, c["status"], c.get("evidence", {}), c.get("reason", ""), school)

    if rule_id == "CLASSIC_FLAT_INTERNAL_STRUCTURE":
        res = evaluate_classical_pattern_grammar({**payload, "pattern": "FLAT"})
        c = res["checks"][0]
        return _envelope(rule, c["status"], c.get("evidence", {}), c.get("reason", ""), school)

    # NEoWave rules
    if rule_id == "NEOWAVE_SIMILARITY_QOW78":
        r = qow78_32(payload)
        st = r.get("qow78_price_or_time_candidate", r.get("status", ResultStatus.UNKNOWN))
        return _envelope(rule, st, r, r.get("reason", r.get("limitation", "")), school)

    if rule_id == "NEOWAVE_COMPLEXITY_QOW32":
        r = qow32_complexity(payload)
        return _envelope(rule, r["status"], r, r.get("reason", r.get("limitation", "")), school)

    if rule_id == "NEOWAVE_ZIGZAG_B_DURATION_QOW12":
        r = qow12_zigzag_b_duration(payload)
        return _envelope(rule, r["status"], r, r.get("interpretation", r.get("reason", "")), school)

    if rule_id == "NEOWAVE_DIAMETRIC_SEVEN_LEGS":
        r = qow3_diametric(payload)
        st = ResultStatus.PASS if r.get("status") == "SCREENED" else r.get("status", ResultStatus.UNKNOWN)
        return _envelope(rule, st, r, r.get("reason", r.get("limitation", "")), school)

    if rule_id == "NEOWAVE_SYMMETRICAL_NINE_LEGS_QOW5":
        r = qow5_symmetrical(payload)
        st = ResultStatus.PASS if r.get("status") == "SCREENED" else r.get("status", ResultStatus.UNKNOWN)
        return _envelope(rule, st, r, r.get("reason", r.get("limitation", "")), school)

    if rule_id == "NEOWAVE_QOW509_EARLY_CORRECTION_DIAGNOSIS":
        r = qow509(payload)
        st = ResultStatus.PASS if r.get("status") == "SCREENED" else r.get("status", ResultStatus.UNKNOWN)
        return _envelope(rule, st, r, r.get("limitation", r.get("reason", "")), school)

    if rule_id == "NEOWAVE_EARLY_CORRECTION_DIAGNOSIS_QOW98":
        r = qow98_early_correction(payload)
        return _envelope(rule, r["status"], r, r.get("limitation", r.get("reason", "")), school)

    if rule_id == "NEOWAVE_TRIANGLE_CLASSIFICATION_QOW24":
        r = qow24_triangle(payload)
        st = ResultStatus.PASS if r.get("status") == "SCREENED" else r.get("status", ResultStatus.UNKNOWN)
        return _envelope(rule, st, r, r.get("limitation", r.get("reason", "")), school)

    if rule_id == "NEOWAVE_NESTED_TRIANGLE_VARIATIONS_QOW852":
        r = qow852_nested_triangle(payload)
        return _envelope(rule, r["status"], r, r.get("limitation", r.get("reason", "")), school)

    if rule_id == "NEOWAVE_TRIANGLE_REVERSE_ALTERNATION_QOW16":
        r = qow16_triangle_alternation(payload)
        st = ResultStatus.PASS if r.get("status") == "SCREENED" else r.get("status", ResultStatus.UNKNOWN)
        return _envelope(rule, st, r, r.get("limitation", r.get("reason", "")), school)

    if rule_id == "NEOWAVE_PATTERN_FAMILY_SIMILARITY_QOW98":
        r = qow98_similarity_family(payload)
        st = ResultStatus.PASS if r.get("status") == "SCREENED" else r.get("status", ResultStatus.UNKNOWN)
        return _envelope(rule, st, r, r.get("limitation", r.get("reason", "")), school)

    return _envelope(rule, ResultStatus.UNKNOWN, {}, "unhandled rule", school)


def evaluate_neowave_early_correction_precedence(
    payload: dict[str, Any],
    root: Path = ROOT_DIR,
) -> dict[str, Any]:
    """Evaluate QOW509 -> QOW98 -> QOW12 precedence explicitly under NEOWAVE."""
    r509 = evaluate_rule("NEOWAVE_QOW509_EARLY_CORRECTION_DIAGNOSIS", payload, "NEOWAVE", root)
    r98 = evaluate_rule("NEOWAVE_EARLY_CORRECTION_DIAGNOSIS_QOW98", payload, "NEOWAVE", root)
    r12 = evaluate_rule("NEOWAVE_ZIGZAG_B_DURATION_QOW12", payload, "NEOWAVE", root)

    candidate_family = (r509.get("evidence") or {}).get("early_family_diagnostic", "UNKNOWN")
    if r98["status"] == ResultStatus.PASS:
        candidate_family = r98["evidence"].get("qow98_diagnostic", candidate_family)
    if r12["status"] == ResultStatus.FAIL and candidate_family == "FLAT_OR_ZIGZAG_REMAIN_POSSIBLE":
        candidate_family = "FLAT_ONLY_OR_NEUTRAL_EXPANDING_TRIANGLE_CANDIDATE"

    return {
        "school": "NEOWAVE",
        "resolved_candidate_family": candidate_family,
        "rules": [r509, r98, r12],
    }
