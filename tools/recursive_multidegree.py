#!/usr/bin/env python3
"""Recursive multidegree wave-tree grammar validator.

Combines structural nesting validation (tools.multidegree_hierarchy) with
recursive Classical pattern grammar verification (tools.classical_pattern_grammar)
so parent wave counts verify actual child group structures whenever present.
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from tools.classical_pattern_grammar import CORRECTIVE_TYPES, evaluate_classical_pattern_grammar
from tools.multidegree_hierarchy import validate_multidegree_hierarchy
from tools.runtime_logging import ResultStatus

MOTIVE_PATTERNS = {"STANDARD_IMPULSE", "IMPULSE", "DIAGONAL", "LEADING_DIAGONAL", "ENDING_DIAGONAL"}
CORRECTIVE_MAP = {
    "ZIGZAG": "ZIGZAG_5_3_5",
    "ZIGZAG_5_3_5": "ZIGZAG_5_3_5",
    "FLAT": "FLAT_3_3_5",
    "FLAT_3_3_5": "FLAT_3_3_5",
    "TRIANGLE": "TRIANGLE_3_3_3_3_3",
    "TRIANGLE_3_3_3_3_3": "TRIANGLE_3_3_3_3_3",
    "COMBINATION_W_X_Y": "COMBINATION_W_X_Y",
    "COMBINATION_W_X_Y_X_Z": "COMBINATION_W_X_Y_X_Z",
}


def validate_recursive_wave_tree(
    monowaves: list[dict[str, Any]],
    groups: list[dict[str, Any]],
    require_corrective_subwaves: bool = False,
) -> dict[str, Any]:
    hierarchy = validate_multidegree_hierarchy(monowaves, groups)
    by_id = {g["group_id"]: g for g in groups}
    struct_by_id = {g["group_id"]: g for g in hierarchy["groups"]}
    wave_by_id = {w["monowave_id"]: w for w in monowaves}
    wave_idx = {w["monowave_id"]: i for i, w in enumerate(monowaves)}

    memo: dict[str, dict[str, Any]] = {}

    def eval_group(gid: str) -> dict[str, Any]:
        if gid in memo:
            return memo[gid]
        g = by_id[gid]
        meta = struct_by_id[gid]
        child_ids = meta["child_group_ids"]
        child_results = [eval_group(cid) for cid in child_ids]

        school = g.get("school", "CLASSICAL")
        pattern = g.get("pattern")
        if school != "CLASSICAL":
            res = {
                "group_id": gid,
                "degree": g["degree"],
                "school": school,
                "pattern": pattern,
                "status": ResultStatus.UNKNOWN,
                "reason": "recursive classical grammar applies only to CLASSICAL groups",
                "children": child_results,
            }
            memo[gid] = res
            return res

        if not child_results:
            res = {
                "group_id": gid,
                "degree": g["degree"],
                "school": school,
                "pattern": pattern,
                "status": ResultStatus.UNKNOWN,
                "reason": "leaf group has no lower-degree child breakdown; unverified independently",
                "children": [],
            }
            memo[gid] = res
            return res

        if pattern == "STANDARD_IMPULSE":
            if len(child_results) != 5:
                res = {
                    "group_id": gid, "degree": g["degree"], "school": school, "pattern": pattern,
                    "status": ResultStatus.FAIL, "reason": "STANDARD_IMPULSE requires 5 child groups",
                    "children": child_results,
                }
                memo[gid] = res
                return res

            wave_payloads = []
            for i, cr in enumerate(child_results):
                c_pat = cr["pattern"]
                if i in (0, 2, 4):
                    if c_pat in MOTIVE_PATTERNS:
                        sub_payload: dict[str, Any] = {"subdivision": "5"}
                        if i == 2 and cr["children"]:
                            sub_payload["subwaves"] = [
                                {"mode": "MOTIVE" if gc["pattern"] in MOTIVE_PATTERNS else ("CORRECTIVE" if gc["pattern"] in CORRECTIVE_MAP else None)}
                                for gc in cr["children"]
                            ]
                        elif i == 2 and cr["status"] == ResultStatus.PASS:
                            sub_payload["subwaves"] = [
                                {"mode": "MOTIVE"}, {"mode": "CORRECTIVE"}, {"mode": "MOTIVE"},
                                {"mode": "CORRECTIVE"}, {"mode": "MOTIVE"},
                            ]
                        wave_payloads.append(sub_payload)
                    elif c_pat in CORRECTIVE_MAP:
                        wave_payloads.append({"subdivision": "3"})
                    else:
                        wave_payloads.append({})
                else:
                    corr_type = CORRECTIVE_MAP.get(c_pat)
                    if corr_type:
                        if require_corrective_subwaves and not cr["children"] and c_pat in ("ZIGZAG", "ZIGZAG_5_3_5", "FLAT", "FLAT_3_3_5"):
                            wave_payloads.append({"subdivision": "3"})
                        else:
                            wave_payloads.append({"subdivision": "CORRECTIVE", "corrective_type": corr_type})
                    elif c_pat in MOTIVE_PATTERNS:
                        wave_payloads.append({"subdivision": "5", "corrective_type": "IMPULSE_NOT_CORRECTIVE"})
                    else:
                        wave_payloads.append({})

            gram = evaluate_classical_pattern_grammar({"pattern": "STANDARD_IMPULSE", "waves": wave_payloads})
            child_failed = any(cr["status"] == ResultStatus.FAIL for cr in child_results)
            status = ResultStatus.FAIL if (gram["status"] == ResultStatus.FAIL or child_failed) else gram["status"]
            leaf_corr_unverified = any((not child_results[i]["children"]) for i in (1, 3) if child_results[i]["pattern"] in CORRECTIVE_MAP)
            res = {
                "group_id": gid, "degree": g["degree"], "school": school, "pattern": pattern,
                "status": status, "checks": gram["checks"],
                "leaf_corrective_unverified": leaf_corr_unverified,
                "subwave_verification_mode": "RECURSIVE_STRICT" if require_corrective_subwaves else "LEAF_LABEL_SCREENED",
                "children": child_results,
            }
            memo[gid] = res
            return res

        if pattern in ("ZIGZAG", "FLAT"):
            if len(child_results) != 3:
                res = {
                    "group_id": gid, "degree": g["degree"], "school": school, "pattern": pattern,
                    "status": ResultStatus.FAIL, "reason": f"{pattern} requires 3 child groups (A, B, C)",
                    "children": child_results,
                }
                memo[gid] = res
                return res
            legs = {}
            for label, cr in zip(("A", "B", "C"), child_results):
                cg = by_id[cr["group_id"]]
                w_start = wave_by_id[cg["start_wave_id"]]
                w_end = wave_by_id[cg["end_wave_id"]]
                c_pat = cr["pattern"]
                sub = "5" if c_pat in MOTIVE_PATTERNS else ("3" if c_pat in CORRECTIVE_MAP else None)
                legs[label] = {
                    "start": w_start.get("start_price", wave_idx[cg["start_wave_id"]]),
                    "end": w_end.get("end_price", wave_idx[cg["end_wave_id"]] + 1),
                    "subdivision": sub,
                }
            gram = evaluate_classical_pattern_grammar({"pattern": pattern, "legs": legs})
            child_failed = any(cr["status"] == ResultStatus.FAIL for cr in child_results)
            status = ResultStatus.FAIL if (gram["status"] == ResultStatus.FAIL or child_failed) else gram["status"]
            res = {
                "group_id": gid, "degree": g["degree"], "school": school, "pattern": pattern,
                "status": status, "checks": gram["checks"], "children": child_results,
            }
            memo[gid] = res
            return res

        res = {
            "group_id": gid, "degree": g["degree"], "school": school, "pattern": pattern,
            "status": ResultStatus.UNKNOWN, "reason": f"unsupported pattern for recursive grammar: {pattern}",
            "children": child_results,
        }
        memo[gid] = res
        return res

    roots = [g["group_id"] for g in hierarchy["groups"] if g["parent_group_id"] is None]
    root_evals = [eval_group(rid) for rid in roots]
    statuses = [r["status"] for r in root_evals]
    overall = ResultStatus.FAIL if ResultStatus.FAIL in statuses else (ResultStatus.UNKNOWN if ResultStatus.UNKNOWN in statuses else (ResultStatus.PASS if statuses else ResultStatus.UNKNOWN))
    return {
        "status": overall,
        "root_count": len(root_evals),
        "roots": root_evals,
        "hierarchy": hierarchy,
    }
