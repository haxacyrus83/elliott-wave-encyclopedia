#!/usr/bin/env python3
"""Deterministic Chapter 71 + adversarial benchmark suite and eval exporter.

Executes reproducible benchmark cases covering Classical rules, NEoWave
diagnostics, OHLCV integrity, causal no-lookahead replay, recursive multidegree
validation, adversarial analyst-count rejection, UNKNOWN discipline, bilingual
school-isolated RAG, invalidation generation, and anti-hallucination checks.
"""
from __future__ import annotations

import json
import sys
import time
from collections import Counter
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from tools.classical_correction_screen import screen_classical_correction
from tools.classical_impulse_checks import evaluate_standard_impulse
from tools.classical_pattern_grammar import evaluate_classical_pattern_grammar
from tools.classical_triangle_screen import screen_triangle
from tools.elliott_structural_pipeline import run_structural_pipeline
from tools.gemini_research_agent import critique_analyst_count
from tools.knowledge_index import build_knowledge_index, search_knowledge, verify_citations
from tools.neo_wave_source_diagnostics import (
    qow12_zigzag_b_duration,
    qow24_triangle,
    qow78_32,
    qow852_nested_triangle,
    qow98_similarity_family,
)
from tools.ohlcv_integrity_gate import validate_ohlcv
from tools.pivot_engine import directional_change_pivots
from tools.recursive_multidegree import validate_recursive_wave_tree
from tools.replay_engine import run_causal_replay
from tools.rule_engine import evaluate_rule
from tools.runtime_logging import reproducibility_manifest


def _bars(closes: list[float]) -> list[dict[str, Any]]:
    return [
        {
            "timestamp": f"2026-01-{i + 1:02d}T00:00:00Z",
            "open": c,
            "high": c * 1.005,
            "low": c * 0.995,
            "close": c,
            "volume": 1000,
        }
        for i, c in enumerate(closes)
    ]


def _wave_seq(points: list[float]) -> list[dict[str, float]]:
    waves = []
    for a, b in zip(points, points[1:]):
        waves.append({"start": a, "end": b, "low": min(a, b), "high": max(a, b)})
    return waves


def run_benchmark_suite(root: Path) -> dict[str, Any]:
    t0 = time.monotonic()
    root = Path(root).resolve()
    cases: list[dict[str, Any]] = []

    def check(case_id: str, category: str, passed: bool, detail: Any = None) -> None:
        cases.append({
            "case_id": case_id,
            "category": category,
            "passed": bool(passed),
            "detail": detail,
        })

    # --- Baseline Chapter 71 Checks ---
    a1 = evaluate_standard_impulse({"direction": "up", "waves": _wave_seq([100, 120, 98, 140, 125, 150])})
    check("71_A1_W2_ORIGIN", "CLASSICAL_IMPULSE", a1["checks"][0]["status"] == "FAIL")

    a2 = evaluate_standard_impulse({"direction": "up", "waves": _wave_seq([100, 120, 110, 118, 113, 125])})
    check("71_A2_W3_BEYOND_W1", "CLASSICAL_IMPULSE", a2["checks"][1]["status"] == "FAIL")

    a3 = evaluate_standard_impulse({"direction": "up", "wave3_measurement": "linear", "waves": _wave_seq([100, 130, 115, 132, 120, 140])})
    check("71_A3_W3_NOT_SHORTEST", "CLASSICAL_IMPULSE", a3["checks"][2]["status"] == "FAIL")

    w4_overlap = _wave_seq([100, 120, 110, 140, 125, 150])
    w4_overlap[3]["low"] = 118
    a4 = evaluate_standard_impulse({"direction": "up", "waves": w4_overlap})
    check("71_A4_W4_INTERNAL_OVERLAP", "CLASSICAL_IMPULSE", a4["checks"][3]["status"] == "FAIL")

    c1 = screen_classical_correction({"legs": {
        "A": {"start": 100, "end": 80, "subdivision": "5"},
        "B": {"start": 80, "end": 92, "subdivision": "3"},
        "C": {"start": 92, "end": 68, "subdivision": "5"},
    }})
    check("71_C1_ZIGZAG_SCREEN", "CLASSICAL_CORRECTION", c1["candidates"][0]["status"] == "PASS")

    c4 = screen_classical_correction({"legs": {
        "A": {"start": 100, "end": 90, "subdivision": "3"},
        "B": {"start": 90, "end": 105, "subdivision": "3"},
        "C": {"start": 105, "end": 85, "subdivision": "5"},
    }})
    check("71_C4_EXPANDED_FLAT", "CLASSICAL_CORRECTION", c4["candidates"][1]["geometry_label"] == "EXPANDED_FLAT_GEOMETRY")

    c7 = screen_classical_correction({"legs": {
        "A": {"start": 100, "end": 80, "subdivision": "5"},
        "B": {"start": 80, "end": 92, "subdivision": None},
        "C": {"start": 92, "end": 68, "subdivision": "5"},
    }})
    check("71_C7_MISSING_SUBDIVISION_UNKNOWN", "CLASSICAL_CORRECTION", c7["candidates"][0]["status"] == "UNKNOWN")

    d1 = screen_triangle({"pivots": [0, 10, 2, 8, 4, 6], "times": [0, 1, 2, 3, 4, 5], "subdivisions": ["3"] * 5})
    check("71_D1_CONTRACTING_TRIANGLE", "CLASSICAL_TRIANGLE", d1["status"] == "PASS" and d1["geometry"] == "CONTRACTING_GEOMETRY")

    d6 = screen_triangle({"pivots": [0, 10, 1, 11, 2, 12], "times": [0, 1, 2, 3, 4, 5], "subdivisions": ["3"] * 5})
    check("71_D6_PARALLEL_UNKNOWN", "CLASSICAL_TRIANGLE", d6["status"] == "UNKNOWN")

    e_ok = validate_ohlcv({"interval_seconds": 60, "bars": [
        {"timestamp": "2026-01-01T00:00:00Z", "open": 10, "high": 12, "low": 9, "close": 11, "volume": 100},
        {"timestamp": "2026-01-01T00:01:00Z", "open": 11, "high": 13, "low": 10, "close": 12, "volume": 120},
    ]})
    check("71_E1_OHLCV_PASS", "DATA_INTEGRITY", e_ok["status"] == "PASS")

    p_causal = directional_change_pivots([
        {"timestamp": f"2026-01-0{i+1}T00:00:00Z", "close": v} for i, v in enumerate([100, 110, 108, 104])
    ], 5)
    piv = p_causal["confirmed_pivots"][0]
    check("71_E1_NO_LOOKAHEAD_PIVOT", "CAUSALITY", piv["pivot_index"] == 1 and piv["confirmation_index"] > piv["pivot_index"])

    nw_sim = qow78_32({"group_1": {"price_span": 90, "duration": 12, "monowave_count": 3},
                       "group_2": {"price_span": 24, "duration": 5, "monowave_count": 12}})
    check("71_D1_D2_QOW78_PASS_QOW32_FAIL", "NEOWAVE", nw_sim["qow78_price_or_time_candidate"] == "PASS" and nw_sim["qow32_complexity_similarity"] == "FAIL")

    nw_q12 = qow12_zigzag_b_duration({"A_duration": 10, "B_duration": 4, "C_duration": 12, "C_complete": True})
    check("71_D3_QOW12_REJECTS_ZIGZAG", "NEOWAVE", nw_q12["status"] == "FAIL")

    nw_q24 = qow24_triangle({"A_price_span": 100, "C_price_span": 62, "E_price_span": 45})
    check("71_G9_QOW24_CONTRACTING", "NEOWAVE", nw_q24["family_candidate"] == "CONTRACTING")

    nw_q852 = qow852_nested_triangle({"parent_type": "NEUTRAL", "child_position": "C", "child_type": "EXPANDING"})
    check("71_G9_QOW852_NESTING", "NEOWAVE", nw_q852["status"] == "PASS")

    nw_q98 = qow98_similarity_family({
        "price_similarity": False, "time_similarity": False, "complexity_similarity": False,
        "A_price_span": 100, "B_price_span": 61.8, "A_duration": 10, "B_duration": 7,
    })
    check("71_G10_QOW98_CONSISTENCY", "NEOWAVE", nw_q98["family_candidate"] == "DIAMETRIC_OR_SYMMETRICAL_OR_SUBWAVE_A_OF_LARGER_B")

    pipe_c = run_structural_pipeline({"bars": _bars([110, 100, 120, 108, 145, 130, 153, 140]), "school_profiles": ["CLASSICAL"]})
    check("PIPE_SCHOOL_ISOLATION_CLASSICAL", "SCHOOL_SEPARATION", all(s["school"] == "CLASSICAL" for s in pipe_c["scenarios"] + pipe_c["rejected_scenarios"]))
    imp_s = [s for s in pipe_c["scenarios"] if s["pattern"] == "STANDARD_IMPULSE_CANDIDATE"]
    check("PIPE_INVALIDATION_PRESENT", "INVALIDATION", len(imp_s) == 1 and len(imp_s[0]["invalidation"]) == 3)

    cit_ok = verify_citations(root, ["04 - Impulse Wave Mastery.md"], ["CLASSIC_IMPULSE_W2_ORIGIN"])
    cit_bad = verify_citations(root, ["99 - Nonexistent.md"], ["FAKE_RULE_ID"])
    check("CITATION_GROUNDING_GUARD", "ANTI_HALLUCINATION", cit_ok["status"] == "PASS" and cit_bad["status"] == "FAIL")

    # --- Phase E Adversarial, UNKNOWN Discipline, Causal Replay & Bilingual RAG ---
    adv_wrong_imp = critique_analyst_count({
        "school": "CLASSICAL",
        "claimed_pattern": "STANDARD_IMPULSE_CANDIDATE",
        "bars": _bars([110, 100, 120, 108, 145, 115, 155, 140]),
    }, root=root)
    check("ADV_REJECT_WRONG_IMPULSE", "ADVERSARIAL_INDEPENDENCE", adv_wrong_imp["status"] == "FAIL")

    adv_diag_pos = evaluate_classical_pattern_grammar({
        "pattern": "DIAGONAL", "diagonal_type": "ENDING", "parent_position": "WAVE_1",
        "waves": [{"subdivision": "3"} for _ in range(5)],
    })
    check("ADV_REJECT_ENDING_DIAG_WAVE1", "ADVERSARIAL_INDEPENDENCE", adv_diag_pos["status"] == "FAIL")

    adv_cross = evaluate_rule(
        "NEOWAVE_ZIGZAG_B_DURATION_QOW12",
        {"A_duration": 10, "B_duration": 4, "C_duration": 12, "C_complete": True},
        school="CLASSICAL",
        root=root,
    )
    check("ADV_BLOCK_CROSS_SCHOOL_RULE", "SCHOOL_SEPARATION", adv_cross["status"] == "NOT_APPLICABLE")

    adv_tree = validate_recursive_wave_tree(
        [
            {"monowave_id": f"MW{i}", "start_pivot_index": i, "end_pivot_index": i + 1, "start_price": 100 + i, "end_price": 101 + i}
            for i in range(5)
        ],
        [
            {"group_id": "R", "degree": "Primary", "school": "CLASSICAL", "pattern": "STANDARD_IMPULSE", "start_wave_id": "MW0", "end_wave_id": "MW4", "parent_group_id": None},
            {"group_id": "C1", "degree": "Inter", "school": "CLASSICAL", "pattern": "STANDARD_IMPULSE", "start_wave_id": "MW0", "end_wave_id": "MW0", "parent_group_id": "R"},
            {"group_id": "C2", "degree": "Inter", "school": "CLASSICAL", "pattern": "ZIGZAG", "start_wave_id": "MW1", "end_wave_id": "MW1", "parent_group_id": "R"},
            {"group_id": "C3", "degree": "Inter", "school": "CLASSICAL", "pattern": "ZIGZAG", "start_wave_id": "MW2", "end_wave_id": "MW2", "parent_group_id": "R"},
            {"group_id": "C4", "degree": "Inter", "school": "CLASSICAL", "pattern": "FLAT", "start_wave_id": "MW3", "end_wave_id": "MW3", "parent_group_id": "R"},
            {"group_id": "C5", "degree": "Inter", "school": "CLASSICAL", "pattern": "STANDARD_IMPULSE", "start_wave_id": "MW4", "end_wave_id": "MW4", "parent_group_id": "R"},
        ],
    )
    check("ADV_REJECT_CORRECTIVE_W3_TREE", "MULTIDEGREE", adv_tree["status"] == "FAIL")

    unc_bare3 = evaluate_classical_pattern_grammar({
        "pattern": "STANDARD_IMPULSE",
        "waves": [{"subdivision": "5"}, {"subdivision": "3"}, {"subdivision": "5", "subwaves": [
            {"mode": "MOTIVE"}, {"mode": "CORRECTIVE"}, {"mode": "MOTIVE"}, {"mode": "CORRECTIVE"}, {"mode": "MOTIVE"}
        ]}, {"subdivision": "3", "corrective_type": "FLAT_3_3_5"}, {"subdivision": "5"}],
    })
    check("UNC_BARE_THREE_STAYS_UNKNOWN", "UNKNOWN_DISCIPLINE", unc_bare3["checks"][1]["status"] == "UNKNOWN")

    unc_q12 = qow12_zigzag_b_duration({"A_duration": 10, "B_duration": 4, "C_duration": 12, "C_complete": False})
    check("UNC_INCOMPLETE_C_STAYS_UNKNOWN", "UNKNOWN_DISCIPLINE", unc_q12["status"] == "UNKNOWN")

    replay_res = run_causal_replay(_bars([110, 100, 120, 108, 145, 130, 153, 140]), threshold_pct=3.0, school_profiles=["CLASSICAL"])
    check("CAUSAL_REPLAY_NO_LOOKAHEAD", "CAUSALITY", replay_res["status"] == "PASS" and replay_res["no_lookahead_verified"])

    chunks = build_knowledge_index(root)
    bi_hits = search_knowledge(chunks, "همپوشانی موج ۴ ایمپالس کلاسیک", school="CLASSICAL", top_k=3)
    leak_cit = verify_citations(root, ["78 - NEoWave Diametric and Symmetrical Structures.md"], ["NEOWAVE_DIAMETRIC_SEVEN_LEGS"], expected_school="CLASSICAL")
    check("RAG_BILINGUAL_AND_CROSS_SCHOOL_GUARD", "ANTI_HALLUCINATION", len(bi_hits) >= 1 and leak_cit["status"] == "FAIL")

    passed_count = sum(1 for c in cases if c["passed"])
    by_cat: dict[str, dict[str, int]] = {}
    for c in cases:
        cat = by_cat.setdefault(c["category"], {"passed": 0, "total": 0})
        cat["total"] += 1
        if c["passed"]:
            cat["passed"] += 1

    return {
        "benchmark_version": "2.0.0",
        "total_cases": len(cases),
        "passed_cases": passed_count,
        "pass_rate": round(passed_count / max(len(cases), 1), 4),
        "all_passed": passed_count == len(cases),
        "category_breakdown": by_cat,
        "elapsed_ms": round((time.monotonic() - t0) * 1000.0, 2),
        "manifest": reproducibility_manifest(root),
        "cases": cases,
    }


def export_training_examples(root: Path) -> dict[str, Any]:
    """Generate deterministic supervised evaluation/training examples from rules registry."""
    reg = json.loads((root / "rules" / "elliott_rules.v1.json").read_text(encoding="utf-8"))
    examples = []
    for r in reg.get("rules", []):
        for kind in ("positive", "negative", "boundary", "unknown"):
            examples.append({
                "example_id": f"{r['rule_id']}__{kind}",
                "school": r["school"],
                "rule_id": r["rule_id"],
                "source_profile": r["source_profile"],
                "source_locator": r["source_locator"],
                "verification_status": r["verification_status"],
                "case_type": kind,
                "prompt": f"[{r['school']}] Evaluate {r['rule_id']} ({r['scope']['pattern']} / {r['scope']['position']}): {r['tests'][kind]}",
                "expected_status": {"positive": "PASS", "negative": "FAIL", "unknown": "UNKNOWN"}.get(kind, "BOUNDARY_REVIEW"),
            })
    return {
        "artifact_type": "RAG_AND_SUPERVISED_EVAL_ONLY_NOT_MODEL_FINETUNING",
        "example_count": len(examples),
        "examples": examples,
    }


def main() -> None:
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path.cwd()
    report = run_benchmark_suite(root)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if not report["all_passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
