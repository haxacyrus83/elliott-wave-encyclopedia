"""Monowave segmentation from causally confirmed pivot sequences.

A monowave is the directional price movement between two consecutive,
confirmed pivots. This module does not assign Elliott labels, wave degree,
pattern membership, or theoretical validity.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any
import math


def _parse_aware_datetime(value: Any, field: str) -> datetime:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} must be non-empty")
    try:
        dt = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        raise ValueError(f"{field} must be a valid ISO-8601 timestamp") from None
    if dt.tzinfo is None:
        raise ValueError(f"{field} must be timezone-aware")
    return dt


def _number(value: Any, field: str) -> float:
    if isinstance(value, bool):
        raise ValueError(f"{field} must be a finite number")
    try:
        result = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{field} must be a finite number") from None
    if not math.isfinite(result):
        raise ValueError(f"{field} must be a finite number")
    return result


def segment_monowaves(confirmed_pivots: list[dict[str, Any]]) -> dict[str, Any]:
    """Build monowaves from an ordered list of confirmed pivot records.

    Required fields per pivot:
      kind: HIGH or LOW
      pivot_index, pivot_timestamp, price
      confirmation_index, confirmation_timestamp

    Consecutive pivots must alternate HIGH/LOW and have strictly increasing
    pivot indices. Each confirmation must occur after its own pivot. The
    confirmation of a later pivot cannot precede the previous pivot's
    confirmation. No inferred terminal leg is emitted.
    """
    if not isinstance(confirmed_pivots, list):
        raise ValueError("confirmed_pivots must be a list")

    normalized: list[dict[str, Any]] = []
    for i, pivot in enumerate(confirmed_pivots):
        if not isinstance(pivot, dict):
            raise ValueError(f"pivot {i} must be an object")
        kind = pivot.get("kind")
        if kind not in ("HIGH", "LOW"):
            raise ValueError(f"pivot {i} kind must be HIGH or LOW")
        if pivot.get("confirmed", True) is not True:
            raise ValueError(f"pivot {i} is not confirmed")

        pi = pivot.get("pivot_index")
        ci = pivot.get("confirmation_index")
        if isinstance(pi, bool) or not isinstance(pi, int) or pi < 0:
            raise ValueError(f"pivot {i} pivot_index must be a non-negative integer")
        if isinstance(ci, bool) or not isinstance(ci, int) or ci <= pi:
            raise ValueError(f"pivot {i} confirmation_index must be after pivot_index")

        pt = pivot.get("pivot_timestamp")
        ct = pivot.get("confirmation_timestamp")
        pt_dt = _parse_aware_datetime(pt, f"pivot {i} pivot_timestamp")
        _parse_aware_datetime(ct, f"pivot {i} confirmation_timestamp")
        price = _number(pivot.get("price"), f"pivot {i} price")
        if price <= 0:
            raise ValueError(f"pivot {i} price must be positive")

        normalized.append({
            "kind": kind, "pivot_index": pi, "pivot_timestamp": pt,
            "pivot_dt": pt_dt,
            "confirmation_index": ci, "confirmation_timestamp": ct,
            "price": price,
        })

    for i in range(1, len(normalized)):
        previous, current = normalized[i - 1], normalized[i]
        if current["kind"] == previous["kind"]:
            raise ValueError("confirmed pivot kinds must alternate")
        if current["pivot_index"] <= previous["pivot_index"]:
            raise ValueError("pivot indices must be strictly increasing")
        if current["confirmation_index"] < previous["confirmation_index"]:
            raise ValueError("confirmation indices must not move backwards")
        if current["pivot_dt"] <= previous["pivot_dt"]:
            raise ValueError("pivot timestamps must be strictly increasing")

    waves: list[dict[str, Any]] = []
    for i, (start, end) in enumerate(zip(normalized, normalized[1:]), start=1):
        change = end["price"] - start["price"]
        pct = change / start["price"] * 100.0
        waves.append({
            "monowave_id": f"MW{i:04d}",
            "start_pivot_index": start["pivot_index"],
            "end_pivot_index": end["pivot_index"],
            "start_timestamp": start["pivot_timestamp"],
            "end_timestamp": end["pivot_timestamp"],
            "start_price": start["price"],
            "end_price": end["price"],
            "direction": "UP" if change > 0 else "DOWN" if change < 0 else "FLAT",
            "price_change": change,
            "price_change_pct": pct,
            "bar_span": end["pivot_index"] - start["pivot_index"],
            "start_confirmation_index": start["confirmation_index"],
            "end_confirmation_index": end["confirmation_index"],
            "causal_available_at_index": end["confirmation_index"],
            "status": "SEGMENTED",
            "degree": None,
            "elliott_label": None,
        })

    return {
        "status": "SCREENED",
        "method": "consecutive_confirmed_pivot_segmentation",
        "confirmed_pivot_count": len(normalized),
        "monowave_count": len(waves),
        "monowaves": waves,
        "limitations": [
            "monowaves are geometric segments, not Elliott wave labels",
            "degree and pattern membership are intentionally not inferred",
            "a segment becomes causally available only at its end pivot confirmation",
            "unconfirmed terminal extremes are excluded",
            "equal-price consecutive pivots produce a FLAT segment for review",
        ],
    }
