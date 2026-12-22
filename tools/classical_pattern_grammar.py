#!/usr/bin/env python3
"""Source-profile-aware screening of five classical Elliott subwave-grammar rules.

This module checks declared subdivisions and a limited set of supplied labels.
It does NOT discover pivots, inspect raw subwaves, prove degree/parent position,
or independently verify caller-supplied classifications. PASS therefore means
"the supplied grammar declaration is consistent with this screen", not that a
market pattern is confirmed.
"""
from __future__ import annotations

from typing import Any

from tools.classical_correction_screen import screen_classical_correction

CORRECTIVE_TYPES = {
    "ZIGZAG_5_3_5",
    "FLAT_3_3_5",
    "TRIANGLE_3_3_3_3_3",
    "COMBINATION_W_X_Y",
    "COMBINATION_W_X_Y_X_Z",
}
W3_INTERNAL_MODES = ["MOTIVE", "CORRECTIVE", "MOTIVE", "CORRECTIVE", "MOTIVE"]


def _check(rule_id: str, status: str, evidence: dict[str, Any], reason: str) -> dict[str, Any]:
    return {
        "rule_id": rule_id,
        "status": status,
        "evidence": evidence,
        "reason": reason,
        "evidence_quality": "CALLER_SUPPLIED_LABELS_NOT_RECOMPUTED",
    }


def _label_status(value: Any, allowed: set[str]) -> str:
    if value is None:
        return "UNKNOWN"
    return "PASS" if value in allowed else "FAIL"


def _impulse_checks(data: dict[str, Any]) -> list[dict[str, Any]]:
    waves = data.get("waves")
    if not isinstance(waves, list) or len(waves) != 5 or any(not isinstance(w, dict) for w in waves):
        return [
            _check("CLASSIC_IMPULSE_W3_SUBDIVISION", "UNKNOWN", {}, "exactly five wave objects are required"),
            _check("CLASSIC_IMPULSE_W2_W4_CORRECTIVE_SUBDIVISION", "UNKNOWN", {}, "exactly five wave objects are required"),
        ]

    w1, w2, w3, w4, w5 = waves
    w3_subdivision = _label_status(w3.get("subdivision"), {"5", "MOTIVE_5"})
    children = w3.get("subwaves")
    if not isinstance(children, list) or len(children) != 5:
        w3_internal = "UNKNOWN"
        child_evidence: list[Any] = children if isinstance(children, list) else []
        child_reason = "wave 3 requires five supplied child-mode labels to screen its impulse grammar"
    else:
        modes = [child.get("mode") if isinstance(child, dict) else None for child in children]
        if any(mode is None for mode in modes):
            w3_internal = "UNKNOWN"
        else:
            w3_internal = "PASS" if modes == W3_INTERNAL_MODES else "FAIL"
        child_evidence = modes
        child_reason = "wave 3 child modes match 5-3-5-3-5" if w3_internal == "PASS" else "wave 3 child modes do not match motive-corrective-motive-corrective-motive"

    w3_status = "FAIL" if "FAIL" in (w3_subdivision, w3_internal) else ("UNKNOWN" if "UNKNOWN" in (w3_subdivision, w3_internal) else "PASS")
    w3_check = _check(
        "CLASSIC_IMPULSE_W3_SUBDIVISION",
        w3_status,
        {"wave3_subdivision": w3.get("subdivision"), "wave3_child_modes": child_evidence},
        "wave 3 must itself be an impulse with 5-3-5-3-5 grammar; " + child_reason,
    )

    def corrective_status(wave: dict[str, Any]) -> str:
        # A bare "3" is insufficient: it does not identify a valid corrective grammar.
        label = wave.get("corrective_type")
        if label is None and wave.get("subdivision") in {"3", "CORRECTIVE"}:
            return "UNKNOWN"
        return _label_status(label, CORRECTIVE_TYPES)

    w2_status, w4_status = corrective_status(w2), corrective_status(w4)
    corr_status = "FAIL" if "FAIL" in (w2_status, w4_status) else ("UNKNOWN" if "UNKNOWN" in (w2_status, w4_status) else "PASS")
    corr_check = _check(
        "CLASSIC_IMPULSE_W2_W4_CORRECTIVE_SUBDIVISION",
        corr_status,
        {"wave2_corrective_type": w2.get("corrective_type"), "wave4_corrective_type": w4.get("corrective_type")},
        "waves 2 and 4 must each be independently classified as a recognized corrective family; a bare three-label is not sufficient",
    )
    return [w3_check, corr_check]


def _diagonal_check(data: dict[str, Any]) -> dict[str, Any]:
    diagonal_type = data.get("diagonal_type")
    position = data.get("parent_position")
    waves = data.get("waves")
    if diagonal_type not in {"LEADING", "ENDING"}:
        return _check("CLASSIC_DIAGONAL_GRAMMAR_EWI", "UNKNOWN", {"diagonal_type": diagonal_type}, "diagonal_type must be LEADING or ENDING")
    allowed_positions = {"WAVE_1", "WAVE_A"} if diagonal_type == "LEADING" else {"WAVE_5", "WAVE_C"}
    if position is None or not isinstance(waves, list) or len(waves) != 5 or any(not isinstance(w, dict) for w in waves):
        return _check("CLASSIC_DIAGONAL_GRAMMAR_EWI", "UNKNOWN", {"parent_position": position}, "parent position and five wave objects are required")
    if position not in allowed_positions:
        return _check("CLASSIC_DIAGONAL_GRAMMAR_EWI", "FAIL", {"diagonal_type": diagonal_type, "parent_position": position}, "diagonal type is not in an allowed classical position")
    subdivisions = [w.get("subdivision") for w in waves]
    if any(v is None for v in subdivisions):
        return _check("CLASSIC_DIAGONAL_GRAMMAR_EWI", "UNKNOWN", {"subdivisions": subdivisions}, "all five supplied wave subdivision labels are required")
    if diagonal_type == "ENDING":
        passed = subdivisions == ["3"] * 5
        reason = "ending diagonal uses 3-3-3-3-3" if passed else "ending diagonal screen expects 3-3-3-3-3"
    else:
        # EWI says leading-diagonal evidence is limited and a strict definition remains unsettled.
        allowed = (["3"] * 5, ["5", "3", "5", "3", "5"])
        passed = subdivisions in allowed
        reason = (
            "leading diagonal matches one of the source-reported subdivisions; source ambiguity retained"
            if passed else
            "leading diagonal does not match either source-reported subdivision (3-3-3-3-3 or 5-3-5-3-5)"
        )
    return _check(
        "CLASSIC_DIAGONAL_GRAMMAR_EWI",
        "PASS" if passed else "FAIL",
        {"diagonal_type": diagonal_type, "parent_position": position, "subdivisions": subdivisions,
         "leading_diagonal_source_ambiguity": diagonal_type == "LEADING"},
        reason,
    )


def evaluate_classical_pattern_grammar(data: dict[str, Any]) -> dict[str, Any]:
    """Screen one classical pattern's subwave grammar; preserve UNKNOWN on missing evidence."""
    if not isinstance(data, dict):
        raise ValueError("data must be an object")
    pattern = data.get("pattern")
    if pattern == "STANDARD_IMPULSE":
        checks = _impulse_checks(data)
    elif pattern == "DIAGONAL":
        checks = [_diagonal_check(data)]
    elif pattern in {"ZIGZAG", "FLAT"}:
        screened = screen_classical_correction({"legs": data.get("legs")})
        candidate_name = "ZIGZAG_5_3_5" if pattern == "ZIGZAG" else "FLAT_3_3_5"
        candidate = next((c for c in screened.get("candidates", []) if c.get("candidate") == candidate_name), None)
        rule_id = "CLASSIC_ZIGZAG_INTERNAL_STRUCTURE" if pattern == "ZIGZAG" else "CLASSIC_FLAT_INTERNAL_STRUCTURE"
        if candidate is None:
            checks = [_check(rule_id, "UNKNOWN", {}, screened.get("reason", "A/B/C leg evidence unavailable"))]
        else:
            checks = [_check(rule_id, candidate["status"], candidate, "existing classical correction screen; caller-supplied subdivisions are not independently recomputed")]
    else:
        checks = [_check("CLASSICAL_PATTERN_GRAMMAR", "UNKNOWN", {"pattern": pattern}, "unsupported pattern")]
    statuses = [c["status"] for c in checks]
    status = "FAIL" if "FAIL" in statuses else ("UNKNOWN" if "UNKNOWN" in statuses else "PASS")
    return {
        "school": "CLASSICAL",
        "pattern": pattern,
        "status": status,
        "checks": checks,
        "limitations": [
            "This is a grammar screen, not an Elliott Wave pattern recognizer.",
            "Subwave and corrective-family labels are caller-supplied and are not recomputed from raw bars.",
            "Parent position, degree, data quality, pivot causality and full internal structure require separate validation.",
            "Leading Diagonal subdivision remains source-ambiguous in the EWI Waveopedia treatment.",
        ],
    }
