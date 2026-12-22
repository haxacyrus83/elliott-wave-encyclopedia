import json
import pathlib
import tempfile
import unittest

from tools.artifact_store import ArtifactStore
from tools.colab_ops_runner import run_ops_cycle
from tools.data_adapter import load_ohlcv_csv
from tools.elliott_structural_pipeline import run_structural_pipeline
from tools.gemini_research_agent import run_hybrid_research_agent
from tools.replay_engine import run_causal_replay

ROOT = pathlib.Path(__file__).resolve().parents[1]


class TestEndToEndIntegration(unittest.TestCase):
    def test_mixed_timezone_csv_through_data_adapter_replay_and_pipeline(self):
        # Mixed +02:00 and Z offsets strictly ascending in UTC
        csv_text = "\n".join([
            "timestamp,open,high,low,close,volume",
            "2026-01-01T01:00:00+02:00,110,111,109,110,100",
            "2026-01-01T00:00:00Z,100,101,99,100,100",
            "2026-01-01T01:00:00Z,120,121,119,120,100",
            "2026-01-01T02:00:00Z,108,109,107,108,100",
            "2026-01-01T03:00:00Z,145,146,144,145,100",
            "2026-01-01T04:00:00Z,130,131,129,130,100",
            "2026-01-01T05:00:00Z,153,154,152,153,100",
            "2026-01-01T06:00:00Z,140,141,139,140,100",
        ])
        snap = load_ohlcv_csv(csv_text, metadata={"instrument": "TEST"})
        self.assertEqual(snap["status"], "PASS")

        replay = run_causal_replay(snap["bars"], threshold_pct=3.0, school_profiles=["CLASSICAL"])
        self.assertEqual(replay["status"], "PASS")
        self.assertTrue(replay["no_lookahead_verified"])

        # Pipeline also accepts unnormalized raw mixed-offset bars without crashing monowave_engine
        raw_mixed = [
            {"timestamp": "2026-01-01T01:00:00+02:00", "open": 110, "high": 111, "low": 109, "close": 110, "volume": 100},
            {"timestamp": "2026-01-01T00:00:00Z", "open": 100, "high": 101, "low": 99, "close": 100, "volume": 100},
            {"timestamp": "2026-01-01T01:00:00Z", "open": 120, "high": 121, "low": 119, "close": 120, "volume": 100},
            {"timestamp": "2026-01-01T02:00:00Z", "open": 108, "high": 109, "low": 107, "close": 108, "volume": 100},
            {"timestamp": "2026-01-01T03:00:00Z", "open": 145, "high": 146, "low": 144, "close": 145, "volume": 100},
            {"timestamp": "2026-01-01T04:00:00Z", "open": 130, "high": 131, "low": 129, "close": 130, "volume": 100},
        ]
        pipe = run_structural_pipeline({"bars": raw_mixed, "threshold_pct": 3.0})
        self.assertEqual(pipe["status"], "PROVISIONAL_COUNT_AVAILABLE")
        self.assertIn("tie_group", pipe["scenarios"][0])

    def test_flat_90_percent_invalidation_math_is_exact(self):
        # Downward A: 100 -> 90 (da = -10); 90% retrace target is 99.0 (NOT 101.0)
        bars = [
            {"timestamp": f"2026-01-{i+1:02d}T00:00:00Z", "open": p, "high": p + 0.1, "low": p - 0.1, "close": p, "volume": 100}
            for i, p in enumerate([95, 100, 90, 99.5, 85, 92])
        ]
        pipe = run_structural_pipeline({"bars": bars, "threshold_pct": 3.0, "school_profiles": ["CLASSICAL"]})
        flats = [s for s in pipe["scenarios"] + pipe["rejected_scenarios"] if s["pattern"] == "FLAT_3_3_5" and s["monowave_ids"] == ["MW0001", "MW0002", "MW0003"]]
        self.assertEqual(len(flats), 1)
        self.assertAlmostEqual(flats[0]["invalidation"][0]["level"], 99.0)

    def test_pipeline_runs_recursive_multidegree_validation(self):
        bars = [
            {"timestamp": f"2026-01-{i+1:02d}T00:00:00Z", "open": p, "high": p * 1.005, "low": p * 0.995, "close": p, "volume": 100}
            for i, p in enumerate([110, 100, 120, 108, 145, 130, 153, 140])
        ]
        groups = [
            {"group_id": "R", "degree": "Primary", "school": "CLASSICAL", "pattern": "STANDARD_IMPULSE", "start_wave_id": "MW0001", "end_wave_id": "MW0005", "parent_group_id": None},
            {"group_id": "W1", "degree": "Inter", "school": "CLASSICAL", "pattern": "STANDARD_IMPULSE", "start_wave_id": "MW0001", "end_wave_id": "MW0001", "parent_group_id": "R"},
            {"group_id": "W2", "degree": "Inter", "school": "CLASSICAL", "pattern": "ZIGZAG", "start_wave_id": "MW0002", "end_wave_id": "MW0002", "parent_group_id": "R"},
            {"group_id": "W3", "degree": "Inter", "school": "CLASSICAL", "pattern": "ZIGZAG", "start_wave_id": "MW0003", "end_wave_id": "MW0003", "parent_group_id": "R"},
            {"group_id": "W4", "degree": "Inter", "school": "CLASSICAL", "pattern": "FLAT", "start_wave_id": "MW0004", "end_wave_id": "MW0004", "parent_group_id": "R"},
            {"group_id": "W5", "degree": "Inter", "school": "CLASSICAL", "pattern": "STANDARD_IMPULSE", "start_wave_id": "MW0005", "end_wave_id": "MW0005", "parent_group_id": "R"},
        ]
        pipe = run_structural_pipeline({"bars": bars, "school_profiles": ["CLASSICAL"], "multidegree_groups": groups})
        self.assertEqual(pipe["multidegree_validation"]["status"], "FAIL")

    def test_backtick_wrapped_hallucinated_citation_is_caught(self):
        def sneaky_caller(prompt, system_prompt, model_name, api_key):
            return "See `99 - Fake Hallucinated Chapter.md` for details."

        res = run_hybrid_research_agent(
            question="Impulse wave 4",
            root=ROOT,
            school="CLASSICAL",
            use_gemini=True,
            api_key="dummy",
            gemini_caller=sneaky_caller,
        )
        self.assertEqual(res["citation_audit"]["status"], "FAIL")
        self.assertIn("99 - Fake Hallucinated Chapter.md", res["citation_audit"]["hallucinated_paths"])

    def test_ops_backup_and_fresh_vm_restore_includes_jsonl_dataset(self):
        with tempfile.TemporaryDirectory() as td:
            base = pathlib.Path(td)
            run_ops_cycle(root=ROOT, store_dir=base / "vm1", backup_dir=base / "drive", run_unittest=False)
            fresh = ArtifactStore(base / "vm2", backup_dir=base / "drive")
            rs = fresh.restore_from_drive()
            self.assertEqual(rs["status"], "PASS")
            self.assertTrue((base / "vm2" / "datasets" / "elliott_eval_dataset.v1.jsonl").is_file())
            self.assertTrue((base / "vm2" / "reports" / "ops_health_report.json").is_file())


if __name__ == "__main__":
    unittest.main()
