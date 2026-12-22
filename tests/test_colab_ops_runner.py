import pathlib
import tempfile
import unittest

from tools.colab_ops_runner import run_ops_cycle

ROOT = pathlib.Path(__file__).resolve().parents[1]


class TestColabOpsRunner(unittest.TestCase):
    def test_ops_cycle_passes_and_backs_up_to_drive(self):
        with tempfile.TemporaryDirectory() as td:
            base = pathlib.Path(td)
            rep = run_ops_cycle(
                root=ROOT,
                store_dir=base / "store",
                backup_dir=base / "drive",
                run_unittest=False,
            )
            self.assertEqual(rep["status"], "PASS")
            self.assertGreaterEqual(rep["benchmark"]["total_cases"], 26)
            self.assertGreaterEqual(rep["dataset"]["record_count"], 115)
            self.assertEqual(rep["drive_backup"]["status"], "PASS")
            self.assertTrue((base / "drive" / "reports" / "ops_health_report.json").is_file())


if __name__ == "__main__":
    unittest.main()
