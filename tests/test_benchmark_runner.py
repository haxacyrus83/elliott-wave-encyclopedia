import pathlib
import unittest

from tools.benchmark_runner import export_training_examples, run_benchmark_suite

ROOT = pathlib.Path(__file__).resolve().parents[1]


class TestBenchmarkRunner(unittest.TestCase):
    def test_all_benchmark_cases_pass(self):
        report = run_benchmark_suite(ROOT)
        self.assertTrue(report["all_passed"], msg=report)
        self.assertGreaterEqual(report["total_cases"], 26)
        self.assertIn("ADVERSARIAL_INDEPENDENCE", report["category_breakdown"])
        self.assertIn("UNKNOWN_DISCIPLINE", report["category_breakdown"])

    def test_exports_84_supervised_eval_examples_from_21_rules(self):
        ds = export_training_examples(ROOT)
        self.assertEqual(ds["artifact_type"], "RAG_AND_SUPERVISED_EVAL_ONLY_NOT_MODEL_FINETUNING")
        self.assertEqual(ds["example_count"], 84)


if __name__ == "__main__":
    unittest.main()
