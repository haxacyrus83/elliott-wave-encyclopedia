import importlib.util
import json
import pathlib
import subprocess
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "tools" / "validate_rule_schema.py"
SCHEMA = ROOT / "rules" / "elliott_rules.schema.json"
HAS_JSONSCHEMA = importlib.util.find_spec("jsonschema") is not None


class TestValidateRuleSchema(unittest.TestCase):
    @unittest.skipUnless(HAS_JSONSCHEMA, "jsonschema not installed")
    def test_schema_validation_passes_on_registry(self):
        res = subprocess.run([sys.executable, str(SCRIPT)], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(res.returncode, 0, msg=res.stdout + res.stderr)
        self.assertIn("PASS:", res.stdout)

    @unittest.skipUnless(HAS_JSONSCHEMA, "jsonschema not installed")
    def test_schema_rejects_invalid_registry(self):
        from jsonschema import Draft202012Validator

        schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
        validator = Draft202012Validator(schema)
        errors = list(validator.iter_errors({"schema_version": "bad"}))
        self.assertGreaterEqual(len(errors), 1)


if __name__ == "__main__":
    unittest.main()
