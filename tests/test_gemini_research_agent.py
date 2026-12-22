import ast
import json
import pathlib
import re
import tempfile
import unittest

from tools.gemini_research_agent import GeminiQuotaGuard, critique_analyst_count, run_hybrid_research_agent

ROOT = pathlib.Path(__file__).resolve().parents[1]
NB3 = ROOT / "notebooks" / "03_elliott_gemini_rag_hybrid_agent.ipynb"


def make_bars(closes):
    return [
        {
            "timestamp": f"2026-01-{i + 1:02d}T00:00:00Z",
            "open": c,
            "high": c * 1.005,
            "low": c * 0.995,
            "close": c,
            "volume": 1000,
        }
        for i, c in enumerate(closes)
    ]


class TestGeminiResearchAgent(unittest.TestCase):
    def test_offline_mode_runs_rag_and_pipeline_without_api(self):
        res = run_hybrid_research_agent(
            question="Classical impulse wave 4 overlap invalidation",
            root=ROOT,
            school="CLASSICAL",
            bars=make_bars([110, 100, 120, 108, 145, 130, 153, 140]),
            use_gemini=False,
        )
        self.assertEqual(res["llm_mode"], "OFFLINE_DETERMINISTIC_ONLY")
        self.assertEqual(res["citation_audit"]["status"], "PASS")
        self.assertTrue(len(res["retrieved_sources"]) >= 1)
        self.assertTrue(all(s["school"] in ("CLASSICAL", "GENERAL") for s in res["retrieved_sources"]))

    def test_gemini_cache_prevents_duplicate_api_calls_and_flags_hallucination(self):
        calls = {"count": 0}

        def fake_gemini(prompt, system_prompt, model_name, api_key):
            calls["count"] += 1
            return "See `04 - Impulse Wave Mastery.md` and CLASSIC_IMPULSE_W4_NO_OVERLAP."

        with tempfile.TemporaryDirectory() as td:
            cache_file = pathlib.Path(td) / "cache.json"
            r1 = run_hybrid_research_agent(
                question="Wave 4 overlap rule",
                root=ROOT,
                school="CLASSICAL",
                use_gemini=True,
                api_key="dummy-test-key",
                cache_path=cache_file,
                gemini_caller=fake_gemini,
            )
            r2 = run_hybrid_research_agent(
                question="Wave 4 overlap rule",
                root=ROOT,
                school="CLASSICAL",
                use_gemini=True,
                api_key="dummy-test-key",
                cache_path=cache_file,
                gemini_caller=fake_gemini,
            )
            self.assertEqual(calls["count"], 1)
            self.assertEqual(r1["llm_mode"], "GEMINI_API_LIVE")
            self.assertEqual(r2["llm_mode"], "GEMINI_CACHE_HIT")
            self.assertEqual(r1["citation_audit"]["status"], "PASS")

        def hallucinating_gemini(prompt, system_prompt, model_name, api_key):
            return "Per 99 - Fake Chapter.md and NEOWAVE_INVENTED_RULE, this passes."

        r_bad = run_hybrid_research_agent(
            question="Fake rule test",
            root=ROOT,
            school="NEOWAVE",
            use_gemini=True,
            api_key="dummy-test-key",
            gemini_caller=hallucinating_gemini,
        )
        self.assertEqual(r_bad["citation_audit"]["status"], "FAIL")
        self.assertIn("99 - Fake Chapter.md", r_bad["citation_audit"]["hallucinated_paths"])
        self.assertIn("NEOWAVE_INVENTED_RULE", r_bad["citation_audit"]["hallucinated_rule_ids"])

    def test_critique_analyst_count_rejects_invalid_impulse(self):
        res = critique_analyst_count(
            {
                "school": "CLASSICAL",
                "claimed_pattern": "STANDARD_IMPULSE_CANDIDATE",
                "bars": make_bars([110, 100, 120, 108, 145, 115, 155, 140]),
            },
            root=ROOT,
        )
        self.assertEqual(res["status"], "FAIL")
        self.assertEqual(res["matching_rejected_count"], 1)

    def test_notebook_03_is_valid_clean_python_without_secrets(self):
        self.assertTrue(NB3.is_file())
        raw = NB3.read_text(encoding="utf-8")
        self.assertNotRegex(raw, r"AIza[0-9A-Za-z_-]{20,}")
        self.assertNotRegex(raw, r"""(?m)^\s*[A-Z0-9_]*(?:API_KEY|ACCESS_TOKEN)\s*=\s*['"][^'"]{12,}['"]""")
        nb = json.loads(raw)
        self.assertEqual(nb["nbformat"], 4)
        self.assertGreaterEqual(len(nb["cells"]), 8)
        for i, cell in enumerate(nb["cells"]):
            if cell.get("cell_type") == "code":
                src = "".join(cell.get("source", []))
                self.assertFalse(re.search(r"(?m)^\s*[%!]", src), msg=f"Magic found in cell {i}")
                ast.parse(src, filename=f"{NB3.name}-cell-{i}")


    def test_quota_guard_retries_429_and_enforces_cap(self):
        attempts = {"n": 0}
        def flaky():
            attempts["n"] += 1
            if attempts["n"] == 1:
                raise RuntimeError("429 RESOURCE_EXHAUSTED")
            return "See `04 - Impulse Wave Mastery.md`"
        guard = GeminiQuotaGuard(max_live_calls=2, max_retries=1, sleep_fn=lambda _: None)
        out = guard.execute(flaky)
        self.assertIn("04 - Impulse Wave Mastery.md", out)
        with self.assertRaises(RuntimeError):
            guard.execute(lambda: "blocked")

    def test_structured_json_mode_and_cross_school_audit(self):
        def json_caller(prompt, system_prompt, model_name, api_key):
            return json.dumps({
                "school": "CLASSICAL",
                "summary": "Cross-school test",
                "cited_paths": ["78 - NEoWave Diametric and Symmetrical Structures.md"],
                "cited_rule_ids": ["NEOWAVE_DIAMETRIC_SEVEN_LEGS"],
                "invalidation_levels": [],
                "uncertainty_notes": [],
            })
        res = run_hybrid_research_agent(
            question="Impulse check",
            root=ROOT,
            school="CLASSICAL",
            use_gemini=True,
            api_key="dummy-key",
            gemini_caller=json_caller,
            structured_json=True,
        )
        self.assertIsInstance(res["structured_answer"], dict)
        self.assertEqual(res["citation_audit"]["status"], "FAIL")
        self.assertIn("NEOWAVE_DIAMETRIC_SEVEN_LEGS", res["citation_audit"]["cross_school_rule_ids"])

    def test_critique_analyst_count_supports_rule_and_multidegree_modes(self):
        res_rule = critique_analyst_count({
            "school": "CLASSICAL",
            "rule_id": "NEOWAVE_ZIGZAG_B_DURATION_QOW12",
            "payload": {},
        }, root=ROOT)
        self.assertEqual(res_rule["status"], "NOT_APPLICABLE")

if __name__ == "__main__":
    unittest.main()
