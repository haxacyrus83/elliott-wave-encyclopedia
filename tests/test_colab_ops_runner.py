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


    def test_corrupted_backup_restore_recovers_gracefully(self):
        with tempfile.TemporaryDirectory() as td:
            base = pathlib.Path(td)
            drive = base / "drive"
            drive.mkdir(parents=True, exist_ok=True)
            (drive / "artifact_manifest.json").write_text('{"artifacts":{"reports/x.json":{"sha256":"deadbeef"}}}', encoding="utf-8")
            (drive / "reports").mkdir(parents=True, exist_ok=True)
            (drive / "reports" / "x.json").write_text('{"tampered": true}', encoding="utf-8")
            rep = run_ops_cycle(
                root=ROOT,
                store_dir=base / "store",
                backup_dir=drive,
                run_unittest=False,
                restore_first=True,
            )
            self.assertEqual(rep["restore"]["status"], "RESTORE_ERROR")
            self.assertEqual(rep["status"], "PASS")

if __name__ == "__main__":
    unittest.main()
