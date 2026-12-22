import json
import tempfile
import unittest
from pathlib import Path

from tools.job_queue import DriveJobQueue


class DriveJobQueueTests(unittest.TestCase):
    def test_enqueue_claim_complete_lifecycle(self):
        with tempfile.TemporaryDirectory() as tmp:
            queue = DriveJobQueue(tmp)
            created = queue.enqueue("ops_cycle", {"run_unittest": False}, job_id="job-001")
            self.assertEqual(created["status"], "pending")
            claimed = queue.claim_next("test-worker")
            self.assertEqual(claimed["job_id"], "job-001")
            self.assertEqual(claimed["status"], "running")
            self.assertEqual(claimed["attempt"], 1)
            completed = queue.complete("job-001", {"status": "PASS"})
            self.assertEqual(completed["status"], "completed")
            self.assertEqual(queue.list_jobs("completed")[0]["result"]["status"], "PASS")
            self.assertEqual(queue.list_jobs("pending"), [])

    def test_rejects_unsupported_job(self):
        with tempfile.TemporaryDirectory() as tmp:
            queue = DriveJobQueue(tmp)
            with self.assertRaises(ValueError):
                queue.enqueue("arbitrary_python", {})

    def test_retry_returns_job_to_pending(self):
        with tempfile.TemporaryDirectory() as tmp:
            queue = DriveJobQueue(tmp)
            queue.enqueue("dataset_export", {}, job_id="retry-1")
            queue.claim_next()
            queue.fail("retry-1", "temporary", retry=True)
            self.assertEqual(queue.list_jobs("pending")[0]["error"], "temporary")

    def test_expired_lease_is_recovered(self):
        with tempfile.TemporaryDirectory() as tmp:
            queue = DriveJobQueue(tmp, lease_seconds=60)
            queue.enqueue("ops_cycle", {}, job_id="stale-1")
            queue.claim_next()
            path = Path(tmp) / "running" / "stale-1.json"
            record = json.loads(path.read_text(encoding="utf-8"))
            record["claimed_at_epoch"] = 1
            path.write_text(json.dumps(record), encoding="utf-8")
            self.assertEqual(queue.recover_stale(now_epoch=1000), ["stale-1"])
            self.assertEqual(queue.list_jobs("pending")[0]["status"], "pending")


if __name__ == "__main__":
    unittest.main()
