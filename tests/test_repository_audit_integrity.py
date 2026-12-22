import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

class TestRepositoryAuditIntegrity(unittest.TestCase):
    def test_numbered_chapter_inventory_is_contiguous_01_to_78(self):
        expected = [f"{i:02d}" for i in range(1, 79)]
        actual = sorted(
            p.name[:2] for p in ROOT.glob("[0-9][0-9] - *.md") if p.name[:2] != "00"
        )
        self.assertEqual(actual, expected)
        self.assertTrue(any(p.name.startswith("01 - ") for p in ROOT.glob("01 - *.md")) )

    def test_schema_id_uses_canonical_repository(self):
        schema = json.loads((ROOT / "rules/elliott_rules.schema.json").read_text(encoding="utf-8"))
        self.assertEqual(
            schema["$id"],
            "https://github.com/haxacyrus83/elliott-wave-encyclopedia/blob/main/rules/elliott_rules.schema.json",
        )

    def test_all_rules_have_direct_source_review_metadata(self):
        registry = json.loads((ROOT / "rules/elliott_rules.v1.json").read_text(encoding="utf-8"))
        self.assertEqual(len(registry["rules"]), 21)
        for rule in registry["rules"]:
            self.assertIn(
                rule.get("source_review_status"),
                {
                    "DIRECT_OFFICIAL_SOURCE_REVIEWED_EWI_WAVEOPEDIA",
                    "DIRECT_AUTHOR_SOURCE_REVIEWED_NEOWAVE_QOW",
                },
                rule["rule_id"],
            )
            self.assertEqual(rule.get("source_review_date"), "2026-12-22")
            self.assertTrue(rule.get("source_locator"), rule["rule_id"])
            self.assertIn(rule.get("implementation_status"), {"LIMITED_SCREEN_IMPLEMENTED", "NOT_IMPLEMENTED"})
            if rule["implementation_status"] == "LIMITED_SCREEN_IMPLEMENTED":
                self.assertTrue(rule.get("implementation_locator"), rule["rule_id"])

    def test_source_matrix_covers_every_rule_id(self):
        registry = json.loads((ROOT / "rules/elliott_rules.v1.json").read_text(encoding="utf-8"))
        matrix = (ROOT / "auditor/SOURCE_VERIFICATION_MATRIX.md").read_text(encoding="utf-8")
        for rule in registry["rules"]:
            self.assertIn(rule["rule_id"], matrix)

    def test_index_and_readme_report_78_numbered_chapters(self):
        index = (ROOT / "00 - Master Index.md").read_text(encoding="utf-8")
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("۷۸ فایل فصل شماره‌دار", index)
        self.assertIn("فهرست کامل ۷۸ فصل", readme)

if __name__ == "__main__":
    unittest.main()
