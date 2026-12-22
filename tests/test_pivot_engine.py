import unittest

from tools.pivot_engine import directional_change_pivots


def bars(closes):
    return [
        {"timestamp": f"2026-01-{i + 1:02d}T00:00:00Z", "close": value}
        for i, value in enumerate(closes)
    ]


class TestDirectionalChangePivots(unittest.TestCase):
    def test_confirms_high_only_after_reversal(self):
        result = directional_change_pivots(bars([100, 110, 108, 104]), 5)
        pivot = result["confirmed_pivots"][0]
        self.assertEqual(pivot["kind"], "HIGH")
        self.assertEqual(pivot["pivot_index"], 1)
        self.assertEqual(pivot["confirmation_index"], 3)

    def test_pivot_and_confirmation_timestamps_are_distinct(self):
        result = directional_change_pivots(bars([100, 110, 104]), 5)
        pivot = result["confirmed_pivots"][0]
        self.assertLess(pivot["pivot_timestamp"], pivot["confirmation_timestamp"])

    def test_terminal_extreme_remains_provisional(self):
        result = directional_change_pivots(bars([100, 105, 110]), 5)
        self.assertEqual(result["confirmed_pivots"], [])
        self.assertFalse(result["provisional_pivot"]["confirmed"])
        self.assertEqual(result["provisional_pivot"]["pivot_index"], 2)

    def test_confirms_alternating_high_and_low(self):
        result = directional_change_pivots(
            bars([100, 110, 104, 95, 101]), 5
        )
        self.assertEqual(
            [p["kind"] for p in result["confirmed_pivots"]],
            ["HIGH", "LOW"],
        )

    def test_initial_downtrend_can_confirm_a_low(self):
        result = directional_change_pivots(bars([100, 90, 95]), 5)
        pivot = result["confirmed_pivots"][0]
        self.assertEqual(pivot["kind"], "LOW")
        self.assertEqual(pivot["pivot_index"], 1)
        self.assertEqual(pivot["confirmation_index"], 2)

    def test_flat_series_stays_unresolved(self):
        result = directional_change_pivots(bars([100, 100, 100]), 5)
        self.assertEqual(result["confirmed_pivots"], [])
        self.assertEqual(result["provisional_pivot"]["kind"], "UNRESOLVED_CANDIDATE")

    def test_threshold_must_be_positive(self):
        with self.assertRaises(ValueError):
            directional_change_pivots(bars([100, 101]), 0)

    def test_requires_two_bars(self):
        with self.assertRaises(ValueError):
            directional_change_pivots(bars([100]), 3)

    def test_rejects_non_positive_close(self):
        with self.assertRaises(ValueError):
            directional_change_pivots(bars([100, 0]), 3)

    def test_rejects_non_finite_close(self):
        with self.assertRaises(ValueError):
            directional_change_pivots(bars([100, float("nan")]), 3)

    def test_rejects_duplicate_or_unsorted_timestamps(self):
        data = bars([100, 110, 105])
        data[2]["timestamp"] = data[1]["timestamp"]
        with self.assertRaises(ValueError):
            directional_change_pivots(data, 3)

    def test_confirmation_index_never_precedes_pivot(self):
        result = directional_change_pivots(bars([100, 110, 104, 95, 101]), 5)
        for pivot in result["confirmed_pivots"]:
            self.assertGreater(pivot["confirmation_index"], pivot["pivot_index"])


    def test_accepts_mixed_timezone_offsets_chronologically(self):
        data = [
            {"timestamp": "2026-01-01T01:00:00+02:00", "close": 100},
            {"timestamp": "2026-01-01T00:30:00Z", "close": 110},
            {"timestamp": "2026-01-01T01:00:00Z", "close": 104},
        ]
        res = directional_change_pivots(data, 5)
        self.assertEqual(res["confirmed_pivots"][0]["kind"], "HIGH")

    def test_rejects_timezone_naive_timestamp(self):
        data = [
            {"timestamp": "2026-01-01T00:00:00", "close": 100},
            {"timestamp": "2026-01-02T00:00:00", "close": 110},
        ]
        with self.assertRaises(ValueError):
            directional_change_pivots(data, 5)


if __name__ == "__main__":
    unittest.main()
