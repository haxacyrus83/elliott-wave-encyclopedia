import base64
import json
import unittest
from unittest.mock import patch

from tools.github_result_bridge import publish_job_result


class _Response:
    def __init__(self, payload):
        self.payload = json.dumps(payload).encode()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self):
        return self.payload


class GitHubResultBridgeTests(unittest.TestCase):
    def test_publishes_compact_result_to_feature_branch(self):
        captured = {}

        def fake_open(request, timeout=30):
            captured["url"] = request.full_url
            captured["headers"] = dict(request.header_items())
            captured["body"] = json.loads(request.data.decode())
            captured["timeout"] = timeout
            return _Response({"commit": {"sha": "abc123"}})

        result = publish_job_result(
            "job-123", "completed", {"result": {"status": "PASS"}},
            "test-token", opener=fake_open,
        )
        self.assertEqual(result["status"], "PUBLISHED")
        self.assertEqual(result["path"], "job_results/completed/job-123.json")
        self.assertEqual(captured["body"]["branch"], "feature/colab-hybrid-agent-bootstrap")
        self.assertEqual(captured["headers"]["Authorization"], "Bearer test-token")
        document = json.loads(base64.b64decode(captured["body"]["content"]))
        self.assertEqual(document["job_id"], "job-123")
        self.assertEqual(document["status"], "completed")
        self.assertNotIn("test-token", json.dumps(document))

    def test_rejects_invalid_job_id(self):
        with self.assertRaises(ValueError):
            publish_job_result("../bad", "completed", {}, "token")

    def test_rejects_unknown_status(self):
        with self.assertRaises(ValueError):
            publish_job_result("job-123", "running", {}, "token")

    def test_requires_token(self):
        with self.assertRaises(ValueError):
            publish_job_result("job-123", "completed", {}, "")


if __name__ == "__main__":
    unittest.main()
