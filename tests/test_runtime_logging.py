import json
import pathlib
import unittest

from tools.runtime_logging import (
    ResultStatus,
    get_logger,
    normalize_result_status,
    redact_secrets,
    reproducibility_manifest,
)

ROOT = pathlib.Path(__file__).resolve().parents[1]


class TestRuntimeLogging(unittest.TestCase):
    def test_result_status_constants_and_normalization(self):
        self.assertEqual(ResultStatus.VALID, {"PASS", "FAIL", "UNKNOWN", "NOT_APPLICABLE"})
        self.assertEqual(normalize_result_status("PASS"), "PASS")
        self.assertEqual(normalize_result_status("SCREENED"), "UNKNOWN")

    def test_redact_secrets_masks_tokens_and_keys(self):
        sample = {
            "api_key": "secret-value",
            "GITHUB_PAT": "github_pat_1234567890123456789012345",
            "note": "leaked AIzaSyDummyKeyValue123456789012345 here",
        }
        redacted = redact_secrets(sample)
        self.assertEqual(redacted["api_key"], "[REDACTED]")
        self.assertEqual(redacted["GITHUB_PAT"], "[REDACTED]")
        self.assertIn("[REDACTED_GOOGLE_KEY]", redacted["note"])
        self.assertNotIn("AIza", json.dumps(redacted))

    def test_reproducibility_manifest_captures_registry_metadata(self):
        m = reproducibility_manifest(ROOT, data_hash="abc123", extra={"token": "raw"})
        self.assertEqual(m["registry_rule_count"], 21)
        self.assertEqual(m["registry_status"], "PARTIAL")
        self.assertEqual(m["data_hash"], "abc123")
        self.assertEqual(m["extra"]["token"], "[REDACTED]")

    def test_logger_initializes(self):
        logger = get_logger("test_elliott_agent")
        self.assertEqual(len(logger.handlers), 1)


if __name__ == "__main__":
    unittest.main()
