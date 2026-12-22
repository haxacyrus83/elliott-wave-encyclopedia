import json
import tempfile
import unittest
from pathlib import Path

from tools.training_pipeline_orchestrator import build_training_readiness_plan


class TrainingPipelineOrchestratorTests(unittest.TestCase):
    def test_plan_is_preparation_only_and_preserves_partial_gates(self):
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "readiness.json"
            plan = build_training_readiness_plan(root, out)
            self.assertFalse(plan["training_started"])
            self.assertFalse(plan["gates"]["training_allowed"])
            self.assertTrue(plan["gates"]["dataset_exported"])
            self.assertTrue(out.is_file())
            saved = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(saved["mode"], "PREPARATION_ONLY_NO_TRAINING")
            self.assertFalse(saved["registry"]["all_rules_verified"])


if __name__ == "__main__":
    unittest.main()
