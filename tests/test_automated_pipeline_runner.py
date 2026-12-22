import pathlib
import tempfile
import unittest

from tools.automated_pipeline_runner import run_market_analysis_job, smoke_test_bars


class TestAutomatedPipelineRunner(unittest.TestCase):
    def test_smoke_job_runs_multidegree_replay_and_drive_backup(self):
        with tempfile.TemporaryDirectory() as td:
            base = pathlib.Path(td)
            res = run_market_analysis_job(
                bars=smoke_test_bars(),
                metadata={"instrument": "SMOKE", "timeframe": "1d"},
                store_dir=base / "store",
                backup_dir=base / "drive",
                job_name="smoke",
            )
            self.assertEqual(res["status"], "PASS")
            self.assertEqual(res["multidegree_status"], "PASS")
            self.assertTrue(res["no_lookahead_verified"])
            self.assertGreaterEqual(res["active_scenario_count"], 1)
            self.assertEqual(res["drive_backup"]["status"], "PASS")
            self.assertTrue((base / "drive" / "reports" / "smoke_summary.json").is_file())

    def test_corrupt_csv_blocks_cleanly_with_fail_artifact(self):
        csv_text = "timestamp,open,high,low,close,volume\n2026-01-01T00:00:00Z,10,5,9,8,100\n"
        with tempfile.TemporaryDirectory() as td:
            base = pathlib.Path(td)
            res = run_market_analysis_job(csv_source=csv_text, store_dir=base / "store", job_name="bad")
            self.assertEqual(res["status"], "FAIL")
            self.assertTrue((base / "store" / "reports" / "bad_summary.json").is_file())


if __name__ == "__main__":
    unittest.main()
