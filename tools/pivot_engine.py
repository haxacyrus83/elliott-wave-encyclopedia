"""Causal directional-change pivot candidates for OHLCV close series.

This module emits confirmed pivots only. A pivot is timestamped at the bar
where its extreme occurred and carries a later confirmation_index/timestamp.
The final unconfirmed extreme is returned separately as provisional, never
silently promoted to a confirmed pivot.

This is a pivot candidate generator, not an Elliott wave counter.
"""
from __future__ import annotations

from typing import Any
import math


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
    """Find close-based directional-change pivots without look-ahead leakage.

    Required bar fields: timestamp, close. Bars must be strictly chronological
    and closes must be finite and positive. A reversal of threshold_pct from
    the running extreme confirms that extreme at the current bar.
    """
    threshold = _finite(threshold_pct)
    if threshold is None or threshold <= 0:
        raise ValueError("threshold_pct must be a finite positive number")
    if not isinstance(bars, list) or len(bars) < 2:
        raise ValueError("at least two bars are required")

    closes: list[float] = []
    timestamps: list[str] = []
    for index, bar in enumerate(bars):
        if not isinstance(bar, dict):
            raise ValueError(f"bar {index} must be an object")
        close = _finite(bar.get("close"))
        timestamp = bar.get("timestamp")
        if close is None or close <= 0:
            raise ValueError(f"bar {index} close must be finite and positive")
        if not isinstance(timestamp, str) or not timestamp.strip():
            raise ValueError(f"bar {index} timestamp must be a non-empty string")
        if timestamps and timestamp <= timestamps[-1]:
            raise ValueError("timestamps must be strictly increasing")
        closes.append(close)
        timestamps.append(timestamp)

    direction = 0  # 0 unknown, +1 rising, -1 falling
    extreme_index = 0
    extreme_price = closes[0]
    pivots: list[dict[str, Any]] = []

    for index in range(1, len(closes)):
        price = closes[index]
        if direction == 0:
            if price >= extreme_price:
                extreme_price, extreme_index = price, index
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
            elif price < extreme_price:
                # The initial direction is not established until a threshold
                # move occurs; retain the initial low as the opposite anchor.
                pass
        elif direction == 1:
            if price >= extreme_price:
                extreme_price, extreme_index = price, index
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
        else:  # direction == -1
            if price <= extreme_price:
                extreme_price, extreme_index = price, index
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
        "kind": "HIGH_CANDIDATE" if direction >= 0 else "LOW_CANDIDATE",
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
