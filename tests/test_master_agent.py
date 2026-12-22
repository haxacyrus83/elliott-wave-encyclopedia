import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from jsonschema import ValidationError

from tools import master_agent as m
from tools.automated_pipeline_runner import run_market_analysis_job, smoke_test_bars


class TestMaster(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.memory = m.Memory(self.root)
        self.atoms = m.compile_atoms()
        self.data = {"bars": smoke_test_bars(), "threshold_pct": 6.0}

    def test_duplicates(self):
        row = next(iter(self.atoms.values()))["source"]
        self.assertEqual(m.compile_atoms([row]), m.compile_atoms([row, row]))
        with self.assertRaises(ValueError):
            m.compile_atoms([row, dict(row, predicate="changed")])

    def test_incremental(self):
        before = self.memory.ingest(self.atoms)
        rows = [a["source"] for a in self.atoms.values()]
        rows[0] = dict(rows[0], measurement="revision")
        after = self.memory.ingest(m.compile_atoms(rows))
        self.assertEqual(len(set(after.values()) - set(before.values())), 1)
        self.assertEqual(len(list((self.root/"atoms").glob("*.json"))), 22)

    def test_retrieve(self):
        for term in ("مثلث", "triangle"):
            hits = m.retrieve(self.atoms, "NEOWAVE", term, "NEOWAVE_TRIANGLE")
            self.assertEqual(len(hits["evidence"]), 3)
        key = "CLASSIC_IMPULSE_W2_ORIGIN"
        self.assertEqual(m.retrieve(self.atoms, "NEOWAVE", key)["missing"], [key])
        self.assertEqual(len(m.retrieve(self.atoms, "CLASSICAL", key, expand=True)["evidence"]), 7)

    def test_contract(self):
        with self.assertRaises(ValidationError):
            m.validator("specialist").validate({"status":"PASS"})
        with self.assertRaises(ValueError):
            m.dispatch("CLASSICAL/FLAT", "CLASSIC_DIAGONAL_GRAMMAR_EWI", "a", {})

    def test_dispatch(self):
        for worker, key, payload, expected in [
            ("CLASSICAL/DIAGONAL", "CLASSIC_DIAGONAL_GRAMMAR_EWI",
             dict(diagonal_type="ENDING", parent_position="WAVE_5",
                  waves=[{"subdivision":"3"}]*5), "PASS"),
            ("NEOWAVE/DEGREE_SIMILARITY", "NEOWAVE_COMPLEXITY_QOW32",
             dict(group_1={"monowave_count":3}, group_2={"monowave_count":12}), "FAIL")]:
            out = m.dispatch(worker, key, "scope", payload)
            self.assertEqual(out["status"], expected)
            self.assertEqual(out["source_locators"], self.atoms[key]["source_locators"])
            with self.assertRaises(ValueError):
                m.verify_result(dict(out, source_locators=["invented"]), worker, key, "scope", payload)

    def test_wrong_scope(self):
        for key in ["NEOWAVE_COMPLEXITY_QOW32", "CLASSIC_DIAGONAL_GRAMMAR_EWI", "absent"]:
            result = m.audit(dict(scenario_id="C_IMP_1", school="CLASSICAL",
                                  rules=[dict(rule_id=key, status="PASS")]), self.atoms)
            self.assertEqual(result["missing"], [key])
            self.assertFalse(result["checks"])

    def test_conflict(self):
        rules = [dict(rule_id="CLASSIC_IMPULSE_W2_ORIGIN", status=s) for s in ("PASS","FAIL")]
        audit = m.audit(dict(scenario_id="C_IMP_1", school="CLASSICAL", rules=rules), self.atoms)
        self.assertEqual(audit["checks"][-1]["status"], "CONFLICT")

    def test_restart(self):
        save = self.memory.jobs.save
        def crash(*args, **kwargs):
            save(*args, **kwargs)
            if args[1] == "audit":
                raise InterruptedError
        with patch.object(self.memory.jobs, "save", crash), self.assertRaises(InterruptedError):
            m.analyze(self.data, self.memory)
        with patch.object(m, "run_structural_pipeline", side_effect=AssertionError):
            key, case = m.analyze(self.data, m.Memory(self.root))
            self.assertEqual((key,case), m.analyze(self.data, m.Memory(self.root)))
        self.assertTrue(case["alternatives"])
        self.assertTrue(case["rejected"])
        self.assertIsNone(case["primary"])
        with self.assertRaises(ValueError):
            m.analyze(dict(self.data, threshold_pct=5), self.memory)

    def test_corruption(self):
        key = self.memory.put("case", {"a":1})
        (self.root/"memory"/(key+".json")).write_text("{}")
        with self.assertRaises(ValueError):
            self.memory.get(key, "case")

    def test_review(self):
        key, case = m.analyze({"bars":[]}, self.memory)
        self.assertEqual(case["decision"], "UNKNOWN")
        ref = self.memory.feedback(key, "insufficient data", "UNKNOWN", "test")
        self.assertEqual(self.memory.get(ref,"review")["status"], "PENDING_REVIEW")
        replay = m.analyze({"bars":[]}, self.memory, "next", [ref])[1]
        self.assertEqual(replay["review_alerts"], [ref])
        self.assertEqual(case["atoms"], replay["atoms"])
        self.assertEqual(m.evaluate_reviews(self.memory, [ref])["accuracy"], 1)

    def test_regression(self):
        key, case = m.analyze(self.data, self.memory)
        self.assertEqual(case["decision"], "PROVISIONAL")
        ref = self.memory.feedback(key, "synthetic disagreement", "REJECTED", "fixture")
        metrics = m.evaluate_reviews(self.memory, [ref, ref])
        self.assertEqual(metrics["counts"]["false_acceptance"], 1)
        self.assertEqual(metrics["regressions"][0]["review"], ref)

    def test_job(self):
        def run():
            return run_market_analysis_job(bars=smoke_test_bars(), master_root=self.root,
                                           store_dir=self.root/"market")
        a = run()
        self.assertTrue(a["no_lookahead_verified"])
        saved = m.ArtifactStore(self.root/"market").load_artifact("reports","market_analysis_summary")
        self.assertEqual(saved["master_case"], a["master_case"])
        self.assertEqual(a["master_case"], run()["master_case"])
