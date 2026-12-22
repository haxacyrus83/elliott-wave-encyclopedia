import unittest

from tools.monowave_engine import segment_monowaves


def pivots():
    return [
        {"kind": "LOW", "pivot_index": 0, "pivot_timestamp": "2026-01-01T00:00:00Z",
         "price": 100, "confirmation_index": 2, "confirmation_timestamp": "2026-01-03T00:00:00Z"},
        {"kind": "HIGH", "pivot_index": 3, "pivot_timestamp": "2026-01-04T00:00:00Z",
         "price": 110, "confirmation_index": 4, "confirmation_timestamp": "2026-01-05T00:00:00Z"},
        {"kind": "LOW", "pivot_index": 6, "pivot_timestamp": "2026-01-07T00:00:00Z",
         "price": 99, "confirmation_index": 8, "confirmation_timestamp": "2026-01-09T00:00:00Z"},
    ]


class TestMonowaveEngine(unittest.TestCase):
    def test_segments_consecutive_confirmed_pivots(self):
        result = segment_monowaves(pivots())
        self.assertEqual(result["monowave_count"], 2)
        self.assertEqual([w["direction"] for w in result["monowaves"]], ["UP", "DOWN"])

    def test_calculates_price_change_and_percentage(self):
        wave = segment_monowaves(pivots())["monowaves"][0]
        self.assertAlmostEqual(wave["price_change"], 10)
        self.assertAlmostEqual(wave["price_change_pct"], 10)
        self.assertEqual(wave["bar_span"], 3)

    def test_no_degree_or_elliott_label_is_invented(self):
        for wave in segment_monowaves(pivots())["monowaves"]:
            self.assertIsNone(wave["degree"])
            self.assertIsNone(wave["elliott_label"])

    def test_causal_availability_uses_end_confirmation(self):
        wave = segment_monowaves(pivots())["monowaves"][0]
        self.assertEqual(wave["causal_available_at_index"], 4)

    def test_unconfirmed_pivot_is_rejected(self):
        data = pivots()
        data[1]["confirmed"] = False
        with self.assertRaises(ValueError):
            segment_monowaves(data)

    def test_non_alternating_pivots_are_rejected(self):
        data = pivots()
        data[1]["kind"] = "LOW"
        with self.assertRaises(ValueError):
            segment_monowaves(data)

    def test_non_increasing_indices_are_rejected(self):
        data = pivots()
        data[1]["pivot_index"] = 0
        with self.assertRaises(ValueError):
            segment_monowaves(data)

    def test_confirmation_must_follow_pivot(self):
        data = pivots()
        data[1]["confirmation_index"] = data[1]["pivot_index"]
        with self.assertRaises(ValueError):
            segment_monowaves(data)

    def test_invalid_prices_are_rejected(self):
        data = pivots()
        data[1]["price"] = float("nan")
        with self.assertRaises(ValueError):
            segment_monowaves(data)

    def test_empty_and_single_pivot_inputs_return_no_waves(self):
        self.assertEqual(segment_monowaves([])["monowaves"], [])
        self.assertEqual(segment_monowaves(pivots()[:1])["monowaves"], [])


if __name__ == "__main__":
    unittest.main()
