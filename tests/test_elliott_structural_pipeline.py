import unittest

from tools.elliott_structural_pipeline import run_structural_pipeline


def make_bars(closes):
    bars = []
    for i, c in enumerate(closes):
        bars.append({
            "timestamp": f"2026-01-{i + 1:02d}T00:00:00Z",
            "open": c,
            "high": c * 1.005,
            "low": c * 0.995,
            "close": c,
            "volume": 1000,
        })
    return bars


class TestElliottStructuralPipeline(unittest.TestCase):
    def test_blocks_corrupt_ohlcv(self):
        bars = make_bars([100, 110, 105])
        bars[1]["high"] = 50
        res = run_structural_pipeline({"bars": bars})
        self.assertEqual(res["status"], "FAIL")
        self.assertEqual(res["scenarios"], [])

    def test_handles_single_bar_without_crashing(self):
        res = run_structural_pipeline({"bars": make_bars([100])})
        self.assertEqual(res["status"], "UNKNOWN")

    def test_generates_classical_impulse_and_invalidation(self):
        # 6 confirmed pivots -> 5 monowaves: 100 -> 120 -> 108 -> 145 -> 130 -> 153
        res = run_structural_pipeline({
            "bars": make_bars([110, 100, 120, 108, 145, 130, 153, 140]),
            "threshold_pct": 3.0,
            "school_profiles": ["CLASSICAL"],
        })
        self.assertEqual(res["monowaves"]["monowave_count"], 5)
        imp = [s for s in res["scenarios"] if s["pattern"] == "STANDARD_IMPULSE_CANDIDATE"]
        self.assertEqual(len(imp), 1)
        self.assertEqual(imp[0]["school"], "CLASSICAL")
        self.assertEqual(imp[0]["hard_rule_summary"], "PASS")
        self.assertEqual(len(imp[0]["invalidation"]), 3)
        self.assertTrue(all(s["school"] == "CLASSICAL" for s in res["scenarios"] + res["rejected_scenarios"]))

    def test_preserves_rejected_and_alternative_scenarios(self):
        # Wave 4 (145 -> 115) overlaps wave 1 (100 -> 120) -> Impulse rejected
        res = run_structural_pipeline({
            "bars": make_bars([110, 100, 120, 108, 145, 115, 155, 140]),
            "threshold_pct": 3.0,
            "school_profiles": ["CLASSICAL"],
        })
        rejected_imp = [s for s in res["rejected_scenarios"] if s["pattern"] == "STANDARD_IMPULSE_CANDIDATE"]
        self.assertEqual(len(rejected_imp), 1)
        self.assertEqual(rejected_imp[0]["status"], "REJECTED")

    def test_isolates_neowave_school_from_classical(self):
        res = run_structural_pipeline({
            "bars": make_bars([110, 100, 120, 108, 145, 130]),
            "threshold_pct": 3.0,
            "school_profiles": ["NEOWAVE"],
        })
        all_items = res["scenarios"] + res["rejected_scenarios"]
        self.assertTrue(len(all_items) >= 1)
        self.assertTrue(all(s["school"] == "NEOWAVE" for s in all_items))

    def test_deterministic_reproducibility_and_snapshot_hash(self):
        payload = {"bars": make_bars([110, 100, 120, 108, 145, 130, 153, 140]), "threshold_pct": 3.0}
        r1 = run_structural_pipeline(payload)
        r2 = run_structural_pipeline(payload)
        self.assertEqual(r1["analysis_id"], r2["analysis_id"])
        self.assertEqual(r1["data_snapshot"]["bar_data_hash"], r2["data_snapshot"]["bar_data_hash"])


    def test_ranks_scenarios_and_includes_manifest(self):
        res = run_structural_pipeline({
            "bars": make_bars([110, 100, 120, 108, 145, 130, 153, 140]),
            "threshold_pct": 3.0,
            "school_profiles": ["CLASSICAL"],
        })
        self.assertIn("manifest", res)
        self.assertEqual(res["scenarios"][0]["rank"], 1)
        ranks = [s["rank"] for s in res["scenarios"]]
        self.assertEqual(ranks, sorted(ranks))

if __name__ == "__main__":
    unittest.main()
