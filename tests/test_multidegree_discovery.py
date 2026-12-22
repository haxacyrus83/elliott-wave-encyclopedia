import unittest

from tools.elliott_structural_pipeline import run_structural_pipeline
from tools.multidegree_discovery import discover_multidegree_hierarchy


def _bars(closes):
    return [
        {
            "timestamp": f"2026-01-{i + 1:02d}T00:00:00Z",
            "open": c,
            "high": c * 1.004,
            "low": c * 0.996,
            "close": c,
            "volume": 1000,
        }
        for i, c in enumerate(closes)
    ]


def make_w3_only_subdivided_bars():
    return _bars([110, 100, 120, 108, 118, 112, 135, 128, 145, 130, 153, 140])


def make_full_multidegree_impulse_bars():
    # Coarse 6%: 100->120->108->145->130->153
    # Fine 2.5%: W2=3 legs (120->113->116->108), W3=5 legs (108->118->112->135->128->145), W4=3 legs (145->137->141->130)
    return _bars([110, 100, 120, 113, 116, 108, 118, 112, 135, 128, 145, 137, 141, 130, 153, 140])


class TestMultidegreeDiscovery(unittest.TestCase):
    def test_partial_subdivision_keeps_w2_w4_unknown_while_verifying_w3(self):
        res = discover_multidegree_hierarchy(make_w3_only_subdivided_bars(), thresholds=[6.0, 2.5], school="CLASSICAL")
        self.assertEqual(res["coarse_monowave_count"], 5)
        self.assertEqual(res["fine_monowave_count"], 9)
        imp_trees = [t for t in res["discovered_trees"] if t["root_pattern"] == "STANDARD_IMPULSE"]
        self.assertEqual(len(imp_trees), 1)
        checks = imp_trees[0]["validation"]["roots"][0]["checks"]
        self.assertEqual(checks[0]["status"], "PASS")     # CLASSIC_IMPULSE_W3_SUBDIVISION
        self.assertEqual(checks[1]["status"], "UNKNOWN")  # CLASSIC_IMPULSE_W2_W4_CORRECTIVE_SUBDIVISION
        self.assertEqual(imp_trees[0]["validation_status"], "UNKNOWN")

    def test_discovers_full_impulse_hierarchy_from_ohlcv_when_w2_w3_w4_subdivide(self):
        res = discover_multidegree_hierarchy(make_full_multidegree_impulse_bars(), thresholds=[6.0, 2.5], school="CLASSICAL")
        self.assertEqual(res["coarse_monowave_count"], 5)
        self.assertEqual(res["fine_monowave_count"], 13)
        imp_trees = [t for t in res["discovered_trees"] if t["root_pattern"] == "STANDARD_IMPULSE"]
        self.assertEqual(len(imp_trees), 1)
        self.assertEqual(imp_trees[0]["validation_status"], "PASS")
        self.assertGreaterEqual(len(imp_trees[0]["groups"]), 17)

    def test_pipeline_auto_multidegree_integrates_discovery(self):
        res = run_structural_pipeline({
            "bars": make_full_multidegree_impulse_bars(),
            "threshold_pct": 6.0,
            "school_profiles": ["CLASSICAL"],
            "auto_multidegree": True,
            "multidegree_thresholds": [6.0, 2.5],
        })
        self.assertIsNotNone(res["multidegree_validation"])
        self.assertEqual(res["multidegree_validation"]["status"], "PASS")

    def test_rejects_non_decreasing_thresholds(self):
        with self.assertRaises(ValueError):
            discover_multidegree_hierarchy(make_w3_only_subdivided_bars(), thresholds=[3.0, 6.0])

    def test_rejects_unsupported_three_scale_input_instead_of_ignoring_middle_scale(self):
        with self.assertRaisesRegex(ValueError, "exactly two thresholds"):
            discover_multidegree_hierarchy(
                make_w3_only_subdivided_bars(), thresholds=[6.0, 4.0, 2.5]
            )


if __name__ == "__main__":
    unittest.main()
