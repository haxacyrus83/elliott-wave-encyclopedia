import pathlib
import unittest

from tools.rule_engine import (
    evaluate_neowave_early_correction_precedence,
    evaluate_rule,
    load_registry,
)

ROOT = pathlib.Path(__file__).resolve().parents[1]


class TestUnifiedRuleEngine(unittest.TestCase):
    def test_loads_all_21_rules(self):
        reg = load_registry(ROOT)
        self.assertEqual(len(reg), 21)

    def test_blocks_cross_school_rule_as_not_applicable(self):
        res = evaluate_rule(
            "NEOWAVE_ZIGZAG_B_DURATION_QOW12",
            {"A_duration": 10, "B_duration": 4, "C_duration": 12, "C_complete": True},
            school="CLASSICAL",
            root=ROOT,
        )
        self.assertEqual(res["status"], "NOT_APPLICABLE")
        self.assertTrue(res["evidence"]["cross_school_blocked"])

        res2 = evaluate_rule(
            "CLASSIC_IMPULSE_W2_ORIGIN",
            {},
            school="NEOWAVE",
            root=ROOT,
        )
        self.assertEqual(res2["status"], "NOT_APPLICABLE")

    def test_evaluates_classical_diagonal_and_neowave_qow32(self):
        diag = evaluate_rule(
            "CLASSIC_DIAGONAL_GRAMMAR_EWI",
            {"diagonal_type": "ENDING", "parent_position": "WAVE_5", "waves": [{"subdivision": "3"}] * 5},
            school="CLASSICAL",
            root=ROOT,
        )
        self.assertEqual(diag["status"], "PASS")

        q32 = evaluate_rule(
            "NEOWAVE_COMPLEXITY_QOW32",
            {"group_1": {"monowave_count": 3}, "group_2": {"monowave_count": 12}},
            school="NEOWAVE",
            root=ROOT,
        )
        self.assertEqual(q32["status"], "FAIL")

    def test_neowave_early_correction_precedence(self):
        res = evaluate_neowave_early_correction_precedence(
            {"A_duration": 10, "B_duration": 7, "C_duration": 9, "C_complete": True,
             "A_price_span": 100, "B_price_span": 61.8},
            root=ROOT,
        )
        self.assertEqual(res["resolved_candidate_family"], "DIAMETRIC_OR_SYMMETRICAL_OR_SUBWAVE_A_OF_LARGER_B")
        self.assertEqual(res["rules"][1]["status"], "PASS")


if __name__ == "__main__":
    unittest.main()
