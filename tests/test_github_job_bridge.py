import json
import tempfile
import unittest
from pathlib import Path

from tools.github_job_bridge import import_github_job_requests
from tools.job_queue import DriveJobQueue


class GitHubJobBridgeTests(unittest.TestCase):
    def test_imports_request_once(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            repo, drive = root / "repo", root / "drive"
            inbox = repo / "job_requests" / "pending"
            inbox.mkdir(parents=True)
            request = {"job_id": "gha-123-1", "job_type": "ops_cycle",
                       "payload": {"run_unittest": False}}
            (inbox / "gha-123-1.json").write_text(json.dumps(request), encoding="utf-8")
            queue = DriveJobQueue(drive)

            first = import_github_job_requests(repo, drive, queue)
            second = import_github_job_requests(repo, drive, queue)

            self.assertEqual(first["imported_count"], 1)
            self.assertEqual(second["imported_count"], 0)
            self.assertEqual(len(queue.list_jobs("pending")), 1)

    def test_rejects_unknown_job_type(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            repo, drive = root / "repo", root / "drive"
            inbox = repo / "job_requests" / "pending"
            inbox.mkdir(parents=True)
            (inbox / "bad.json").write_text(json.dumps({
                "job_id": "bad-1", "job_type": "arbitrary_python", "payload": {}
            }), encoding="utf-8")
            with self.assertRaises(ValueError):
                import_github_job_requests(repo, drive)

if __name__ == "__main__":
    unittest.main()
