import pathlib
import tempfile
import unittest

from tools.artifact_store import ArtifactStore


class TestArtifactStore(unittest.TestCase):
    def test_save_load_redact_and_tamper_detection(self):
        with tempfile.TemporaryDirectory() as td:
            store = ArtifactStore(pathlib.Path(td) / "local")
            store.save_artifact("reports", "run1", {"status": "PASS", "api_key": "secret-123"})
            loaded = store.load_artifact("reports", "run1")
            self.assertEqual(loaded["status"], "PASS")
            self.assertEqual(loaded["api_key"], "[REDACTED]")

            target = pathlib.Path(td) / "local" / "reports" / "run1.json"
            target.write_text('{"status": "TAMPERED"}\n', encoding="utf-8")
            with self.assertRaises(ValueError):
                store.load_artifact("reports", "run1")

    def test_backup_and_restore_roundtrip(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            s1 = ArtifactStore(root / "vm1", backup_dir=root / "drive_backup")
            s1.save_artifact("snapshots", "btc", {"bars": 10})
            bk = s1.backup_to_drive()
            self.assertEqual(bk["backed_up_count"], 1)

            s2 = ArtifactStore(root / "vm2", backup_dir=root / "drive_backup")
            rs = s2.restore_from_drive()
            self.assertEqual(rs["status"], "PASS")
            self.assertEqual(s2.load_artifact("snapshots", "btc"), {"bars": 10})


if __name__ == "__main__":
    unittest.main()
