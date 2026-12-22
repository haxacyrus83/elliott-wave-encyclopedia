import unittest

from tools.replay_engine import run_causal_replay


def make_bars(closes):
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


class TestReplayEngine(unittest.TestCase):
    def test_strict_no_lookahead_invariance(self):
        base = make_bars([110, 100, 120, 108, 145, 130, 153, 140])
        altered = make_bars([110, 100, 120, 108, 145, 999, 500, 1200])
        r1 = run_causal_replay(base, threshold_pct=3.0, school_profiles=["CLASSICAL"])
        r2 = run_causal_replay(altered, threshold_pct=3.0, school_profiles=["CLASSICAL"])
        self.assertEqual(r1["status"], "PASS")
        self.assertTrue(r1["no_lookahead_verified"])
        # Steps before bar index 5 must be completely identical regardless of future bars
        self.assertEqual(r1["steps"][:4], r2["steps"][:4])

    def test_blocks_replay_on_invalid_ohlcv(self):
        bad = make_bars([100, 110, 105])
        bad[1]["high"] = 10
        res = run_causal_replay(bad)
        self.assertEqual(res["status"], "FAIL")


if __name__ == "__main__":
    unittest.main()
