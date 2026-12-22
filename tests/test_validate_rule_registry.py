import json
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "tools" / "validate_rule_registry.py"
REGISTRY = ROOT / "rules" / "elliott_rules.v1.json"


class TestValidateRuleRegistry(unittest.TestCase):
    def test_valid_registry_passes(self):
        res = subprocess.run([sys.executable, str(SCRIPT), str(REGISTRY)], capture_output=True, text=True)
        self.assertEqual(res.returncode, 0, msg=res.stderr)
        self.assertIn("PASS: 21 rules", res.stdout)

    def test_missing_root_key_fails(self):
        with tempfile.TemporaryDirectory() as td:
            bad = pathlib.Path(td) / "bad.json"
            bad.write_text(json.dumps({"schema_version": "1.0.0"}), encoding="utf-8")
            res = subprocess.run([sys.executable, str(SCRIPT), str(bad)], capture_output=True, text=True)
            self.assertEqual(res.returncode, 1)
            self.assertIn("FAIL:", res.stdout)

    def test_duplicate_rule_id_fails(self):
        data = json.loads(REGISTRY.read_text(encoding="utf-8"))
        data["rules"].append(dict(data["rules"][0]))
        with tempfile.TemporaryDirectory() as td:
            dup = pathlib.Path(td) / "dup.json"
            dup.write_text(json.dumps(data), encoding="utf-8")
            res = subprocess.run([sys.executable, str(SCRIPT), str(dup)], capture_output=True, text=True)
            self.assertEqual(res.returncode, 1)
            self.assertIn("duplicate rule_id", res.stdout)


if __name__ == "__main__":
    unittest.main()
