"""Explicit multidegree hierarchy data model and structural validator.

This module validates analyst-supplied parent/child groupings of monowaves.
It deliberately does not infer Elliott degrees, labels, or pattern rules.
"""
from __future__ import annotations

from typing import Any


def validate_multidegree_hierarchy(
    monowaves: list[dict[str, Any]],
    groups: list[dict[str, Any]],
) -> dict[str, Any]:
    """Validate explicit nested groups over a chronologically ordered sequence.

    Each group requires:
      group_id: unique non-empty string
      degree: non-empty analyst-supplied descriptor (not inferred)
      start_wave_id, end_wave_id: inclusive range in monowaves
      parent_group_id: None for root, otherwise an existing parent

    Children must be fully contained in their parent range. Sibling groups
    under the same parent may not overlap. Groups need not exhaustively cover
    the parent's range; gaps remain explicit rather than being auto-filled.
    """
    if not isinstance(monowaves, list) or not isinstance(groups, list):
        raise ValueError("monowaves and groups must be lists")

    wave_positions: dict[str, int] = {}
    for i, wave in enumerate(monowaves):
        if not isinstance(wave, dict):
            raise ValueError(f"monowave {i} must be an object")
        wave_id = wave.get("monowave_id")
        if not isinstance(wave_id, str) or not wave_id.strip():
            raise ValueError(f"monowave {i} requires monowave_id")
        if wave_id in wave_positions:
            raise ValueError(f"duplicate monowave_id: {wave_id}")
        wave_positions[wave_id] = i
        start = wave.get("start_pivot_index")
        end = wave.get("end_pivot_index")
        if (isinstance(start, bool) or not isinstance(start, int) or
                isinstance(end, bool) or not isinstance(end, int) or end <= start):
            raise ValueError(f"monowave {wave_id} has invalid pivot range")
        if i and start < monowaves[i - 1]["end_pivot_index"]:
            raise ValueError("monowaves must be chronologically non-overlapping")

    normalized: dict[str, dict[str, Any]] = {}
    for i, group in enumerate(groups):
        if not isinstance(group, dict):
            raise ValueError(f"group {i} must be an object")
        gid = group.get("group_id")
        degree = group.get("degree")
        start_id = group.get("start_wave_id")
        end_id = group.get("end_wave_id")
        parent_id = group.get("parent_group_id")
        if not isinstance(gid, str) or not gid.strip():
            raise ValueError(f"group {i} requires group_id")
        if gid in normalized:
            raise ValueError(f"duplicate group_id: {gid}")
        if not isinstance(degree, str) or not degree.strip():
            raise ValueError(f"group {gid} requires an explicit degree descriptor")
        if start_id not in wave_positions or end_id not in wave_positions:
            raise ValueError(f"group {gid} references an unknown monowave")
        start_pos, end_pos = wave_positions[start_id], wave_positions[end_id]
        if end_pos < start_pos:
            raise ValueError(f"group {gid} has reversed wave range")
        normalized[gid] = {
            "group_id": gid,
            "degree": degree,
            "start_pos": start_pos,
            "end_pos": end_pos,
            "start_wave_id": start_id,
            "end_wave_id": end_id,
            "parent_group_id": parent_id,
        }

    for gid, group in normalized.items():
        parent_id = group["parent_group_id"]
        if parent_id is not None:
            if parent_id not in normalized:
                raise ValueError(f"group {gid} references unknown parent {parent_id}")
            parent = normalized[parent_id]
            if not (parent["start_pos"] <= group["start_pos"] <=
                    group["end_pos"] <= parent["end_pos"]):
                raise ValueError(f"group {gid} is not contained in parent {parent_id}")
            if parent_id == gid:
                raise ValueError(f"group {gid} cannot parent itself")

    # Detect cycles and ensure every chain terminates at a root.
    for gid in normalized:
        seen: set[str] = set()
        current: str | None = gid
        while current is not None:
            if current in seen:
                raise ValueError(f"parent cycle detected at group {gid}")
            seen.add(current)
            current = normalized[current]["parent_group_id"]

    # Sibling ranges must not overlap.
    siblings: dict[str | None, list[dict[str, Any]]] = {}
    for group in normalized.values():
        siblings.setdefault(group["parent_group_id"], []).append(group)
    for parent_id, children in siblings.items():
        ordered = sorted(children, key=lambda x: x["start_pos"])
        for left, right in zip(ordered, ordered[1:]):
            if right["start_pos"] <= left["end_pos"]:
                raise ValueError(
                    f"sibling groups {left['group_id']} and {right['group_id']} overlap"
                )

    output_groups = []
    for group in sorted(normalized.values(), key=lambda x: (x["start_pos"], x["end_pos"])):
        output_groups.append({
            "group_id": group["group_id"],
            "degree": group["degree"],
            "start_wave_id": group["start_wave_id"],
            "end_wave_id": group["end_wave_id"],
            "parent_group_id": group["parent_group_id"],
            "child_group_ids": sorted(
                child["group_id"] for child in normalized.values()
                if child["parent_group_id"] == group["group_id"]
            ),
            "status": "STRUCTURE_VALIDATED",
        })

    return {
        "status": "SCREENED",
        "group_count": len(output_groups),
        "groups": output_groups,
        "limitations": [
            "degree descriptors and group boundaries are analyst-supplied",
            "this validates nesting and chronology, not Elliott wave theory",
            "no wave labels or pattern types are inferred",
            "uncovered ranges are retained and not automatically assigned",
        ],
    }
