"""Causal directional-change pivot candidates for OHLCV close series.

Only confirmed pivots are emitted. Each pivot records its extreme bar and a
later confirmation bar. The terminal unconfirmed extreme remains provisional.
This is a candidate-pivot generator, not an Elliott wave counter.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any
import math


def _parse_aware_datetime(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        dt = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    return dt if dt.tzinfo is not None else None


def _finite(value: Any) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def directional_change_pivots(
    bars: list[dict[str, Any]],
    threshold_pct: float = 3.0,
) -> dict[str, Any]:
    """Find close-based directional-change pivots without look-ahead leakage."""
    threshold = _finite(threshold_pct)
    if threshold is None or threshold <= 0:
        raise ValueError("threshold_pct must be a finite positive number")
    if not isinstance(bars, list) or len(bars) < 2:
        raise ValueError("at least two bars are required")

    closes: list[float] = []
    timestamps: list[str] = []
    parsed_times: list[datetime] = []
    for index, bar in enumerate(bars):
        if not isinstance(bar, dict):
            raise ValueError(f"bar {index} must be an object")
        close = _finite(bar.get("close"))
        timestamp = bar.get("timestamp")
        if close is None or close <= 0:
            raise ValueError(f"bar {index} close must be finite and positive")
        dt = _parse_aware_datetime(timestamp)
        if dt is None:
            raise ValueError(f"bar {index} timestamp must be a timezone-aware ISO-8601 string")
        if parsed_times and dt <= parsed_times[-1]:
            raise ValueError("timestamps must be strictly increasing")
        closes.append(close)
        timestamps.append(timestamp)
        parsed_times.append(dt)

    # Establish the initial direction from the first non-flat close change.
    direction = 0
    for i in range(1, len(closes)):
        if closes[i] > closes[i - 1]:
            direction = 1
            extreme_index, extreme_price = i, closes[i]
            break
        if closes[i] < closes[i - 1]:
            direction = -1
            extreme_index, extreme_price = i, closes[i]
            break
    if direction == 0:
        return {
            "status": "SCREENED",
            "method": "close_based_directional_change",
            "threshold_pct": threshold,
            "bar_count": len(bars),
            "confirmed_pivots": [],
            "provisional_pivot": {
                "kind": "UNRESOLVED_CANDIDATE",
                "pivot_index": 0,
                "pivot_timestamp": timestamps[0],
                "price": closes[0],
                "confirmed": False,
                "reason": "no directional close change observed",
            },
            "limitations": [
                "pivots are geometric candidates, not Elliott wave labels",
                "confirmation occurs after the pivot; use confirmation_index for causal backtests",
                "close-based detection ignores intrabar high/low ordering",
                "threshold choice is scale- and instrument-dependent",
                "no degree, parent position, or pattern is inferred",
            ],
        }

    pivots: list[dict[str, Any]] = []
    for index in range(extreme_index + 1, len(closes)):
        price = closes[index]
        if direction == 1:
            if price >= extreme_price:
                extreme_index, extreme_price = index, price
            reversal = (extreme_price - price) / extreme_price * 100.0
            if reversal >= threshold:
                pivots.append({
                    "kind": "HIGH",
                    "pivot_index": extreme_index,
                    "pivot_timestamp": timestamps[extreme_index],
                    "price": extreme_price,
                    "confirmation_index": index,
                    "confirmation_timestamp": timestamps[index],
                    "confirmation_price": price,
                    "reversal_pct": reversal,
                })
                direction = -1
                extreme_index, extreme_price = index, price
        else:
            if price <= extreme_price:
                extreme_index, extreme_price = index, price
            reversal = (price - extreme_price) / abs(extreme_price) * 100.0
            if reversal >= threshold:
                pivots.append({
                    "kind": "LOW",
                    "pivot_index": extreme_index,
                    "pivot_timestamp": timestamps[extreme_index],
                    "price": extreme_price,
                    "confirmation_index": index,
                    "confirmation_timestamp": timestamps[index],
                    "confirmation_price": price,
                    "reversal_pct": reversal,
                })
                direction = 1
                extreme_index, extreme_price = index, price

    provisional = {
        "kind": "HIGH_CANDIDATE" if direction == 1 else "LOW_CANDIDATE",
        "pivot_index": extreme_index,
        "pivot_timestamp": timestamps[extreme_index],
        "price": extreme_price,
        "confirmed": False,
        "reason": "terminal extreme has not yet been followed by a threshold reversal",
    }
    return {
        "status": "SCREENED",
        "method": "close_based_directional_change",
        "threshold_pct": threshold,
        "bar_count": len(bars),
        "confirmed_pivots": pivots,
        "provisional_pivot": provisional,
        "limitations": [
            "pivots are geometric candidates, not Elliott wave labels",
            "confirmation occurs after the pivot; use confirmation_index for causal backtests",
            "close-based detection ignores intrabar high/low ordering",
            "threshold choice is scale- and instrument-dependent",
            "no degree, parent position, or pattern is inferred",
        ],
    }
