import pathlib
import unittest

from tools.knowledge_index import (
    audit_knowledge_consistency,
    build_knowledge_index,
    search_knowledge,
    load_knowledge_index,
    save_knowledge_index,
    verify_citations,
)

ROOT = pathlib.Path(__file__).resolve().parents[1]


class TestKnowledgeIndex(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.chunks = build_knowledge_index(ROOT)

    def test_indexes_all_80_markdown_files_and_all_21_rules(self):
        md_paths = {c["source_path"] for c in self.chunks if c["source_type"] == "MARKDOWN"}
        rule_ids = {c["section_title"] for c in self.chunks if c["source_type"] == "RULE_REGISTRY"}
        self.assertGreaterEqual(len(md_paths), 80)
        self.assertEqual(len(rule_ids), 21)

    def test_strict_school_isolation_excludes_cross_school_chapters(self):
        classical_hits = search_knowledge(self.chunks, "Impulse wave 4 overlap", school="CLASSICAL", strict_school=True, top_k=5)
        self.assertTrue(len(classical_hits) >= 1)
        self.assertTrue(all(h["school"] == "CLASSICAL" for h in classical_hits))

        neowave_hits = search_knowledge(self.chunks, "Diametric QOW98 Neutral Triangle", school="NEOWAVE", strict_school=True, top_k=5)
        self.assertTrue(len(neowave_hits) >= 1)
        self.assertTrue(all(h["school"] == "NEOWAVE" for h in neowave_hits))

    def test_citation_verifier_flags_hallucinations(self):
        ok = verify_citations(ROOT, ["04 - Impulse Wave Mastery.md"], ["CLASSIC_IMPULSE_W2_ORIGIN"])
        self.assertEqual(ok["status"], "PASS")
        bad = verify_citations(ROOT, ["99 - Fake Chapter.md"], ["NEOWAVE_FAKE_RULE"])
        self.assertEqual(bad["status"], "FAIL")
        self.assertEqual(bad["hallucinated_paths"], ["99 - Fake Chapter.md"])
        self.assertEqual(bad["hallucinated_rule_ids"], ["NEOWAVE_FAKE_RULE"])

    def test_audit_reports_unpinned_and_unimplemented_rules(self):
        audit = audit_knowledge_consistency(ROOT)
        self.assertEqual(audit["total_registry_rules"], 21)
        self.assertNotIn("CLASSIC_IMPULSE_W2_ORIGIN", audit["unpinned_source_rules"])
        self.assertNotIn("CLASSIC_DIAGONAL_GRAMMAR_EWI", audit["unimplemented_or_untagged_tool_rule_ids"])
        self.assertNotIn("CLASSIC_IMPULSE_W3_SUBDIVISION", audit["unimplemented_or_untagged_tool_rule_ids"])
        self.assertNotIn("CLASSIC_IMPULSE_W2_W4_CORRECTIVE_SUBDIVISION", audit["unimplemented_or_untagged_tool_rule_ids"])
        self.assertNotIn("CLASSIC_ZIGZAG_INTERNAL_STRUCTURE", audit["unimplemented_or_untagged_tool_rule_ids"])
        self.assertNotIn("CLASSIC_FLAT_INTERNAL_STRUCTURE", audit["unimplemented_or_untagged_tool_rule_ids"])
        self.assertEqual(audit["unimplemented_or_untagged_tool_rule_ids"], [])


    def test_bilingual_persian_query_retrieves_english_rules(self):
        hits = search_knowledge(self.chunks, "همپوشانی موج ۴ ایمپالس کلاسیک", school="CLASSICAL", top_k=5)
        self.assertTrue(len(hits) >= 1)

    def test_cross_school_citation_leakage_is_flagged(self):
        leak = verify_citations(
            ROOT,
            ["78 - NEoWave Diametric and Symmetrical Structures.md"],
            ["NEOWAVE_DIAMETRIC_SEVEN_LEGS"],
            expected_school="CLASSICAL",
        )
        self.assertEqual(leak["status"], "FAIL")
        self.assertIn("NEOWAVE_DIAMETRIC_SEVEN_LEGS", leak["cross_school_rule_ids"])
        self.assertIn("78 - NEoWave Diametric and Symmetrical Structures.md", leak["cross_school_paths"])

    def test_save_and_load_knowledge_index_roundtrip(self):
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            p = pathlib.Path(td) / "idx.json"
            meta = save_knowledge_index(self.chunks[:10], p)
            self.assertEqual(meta["chunk_count"], 10)
            loaded = load_knowledge_index(p)
            self.assertEqual(len(loaded), 10)

if __name__ == "__main__":
    unittest.main()
