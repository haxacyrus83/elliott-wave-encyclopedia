import json
import pathlib
import tempfile
import unittest

from tools.training_dataset_builder import build_training_dataset_records, export_dataset_bundle

ROOT = pathlib.Path(__file__).resolve().parents[1]


class TestTrainingDatasetBuilder(unittest.TestCase):
    def test_builds_deterministic_records_across_suites(self):
        records = build_training_dataset_records(ROOT)
        suites = {r["source_suite"] for r in records}
        self.assertEqual(suites, {"RULE_REGISTRY_V1", "CHAPTER_71_BENCHMARK", "CAUSAL_REPLAY_PREFIX"})
        self.assertGreaterEqual(len(records), 115)

    def test_exports_jsonl_bundle_and_drive_backup(self):
        with tempfile.TemporaryDirectory() as td:
            base = pathlib.Path(td)
            meta = export_dataset_bundle(ROOT, store_dir=base / "store", backup_dir=base / "drive")
            self.assertEqual(meta["artifact_type"], "EVALUATION_AND_SUPERVISED_TRAINING_DATASET_ONLY_NO_MODEL_TRAINING")
            jsonl_path = pathlib.Path(meta["jsonl_path"])
            self.assertTrue(jsonl_path.is_file())
            lines = jsonl_path.read_text(encoding="utf-8").strip().splitlines()
            self.assertEqual(len(lines), meta["record_count"])
            first = json.loads(lines[0])
            self.assertIn("record_id", first)
            self.assertTrue((base / "drive" / "datasets" / "elliott_eval_dataset.v1.jsonl").is_file())


if __name__ == "__main__":
    unittest.main()
