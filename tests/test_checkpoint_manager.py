import tempfile
import unittest
from pathlib import Path

from tools.checkpoint_manager import CheckpointManager


class CheckpointManagerTests(unittest.TestCase):
    def test_roundtrip_and_monotonic_revision(self):
        with tempfile.TemporaryDirectory() as tmp:
            manager = CheckpointManager(tmp)
            first = manager.save("job-1", "ingest", {"rows": 100})
            second = manager.save("job-1", "replay", {"bars_done": 75})
            self.assertEqual(first["revision"], 1)
            self.assertEqual(second["revision"], 2)
            self.assertEqual(manager.load("job-1")["state"]["bars_done"], 75)

    def test_resume_state_survives_new_manager_instance(self):
        with tempfile.TemporaryDirectory() as tmp:
            CheckpointManager(tmp).save("job-2", "dataset_audit", {"cursor": 42})
            restored = CheckpointManager(tmp).load("job-2")
            self.assertEqual(restored["stage"], "dataset_audit")
            self.assertEqual(restored["state"]["cursor"], 42)

    def test_completed_checkpoint_and_clear(self):
        with tempfile.TemporaryDirectory() as tmp:
            manager = CheckpointManager(tmp)
            manager.save("job-3", "finalize", {"artifact": "sha256:abc"}, completed=True)
            self.assertTrue(manager.load("job-3")["completed"])
            self.assertTrue(manager.clear("job-3"))
            self.assertIsNone(manager.load("job-3"))
            self.assertFalse(manager.clear("job-3"))

    def test_rejects_path_traversal_job_id(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                CheckpointManager(tmp).save("../escape", "stage", {})


if __name__ == "__main__":
    unittest.main()
