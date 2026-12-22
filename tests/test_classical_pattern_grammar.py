import unittest

from tools.classical_pattern_grammar import evaluate_classical_pattern_grammar


def impulse():
    return {
        "pattern": "STANDARD_IMPULSE",
        "waves": [
            {"subdivision": "5"},
            {"subdivision": "CORRECTIVE", "corrective_type": "ZIGZAG_5_3_5"},
            {"subdivision": "5", "subwaves": [
                {"mode": "MOTIVE"}, {"mode": "CORRECTIVE"}, {"mode": "MOTIVE"},
                {"mode": "CORRECTIVE"}, {"mode": "MOTIVE"},
            ]},
            {"subdivision": "CORRECTIVE", "corrective_type": "FLAT_3_3_5"},
            {"subdivision": "5"},
        ],
    }


class TestClassicalPatternGrammar(unittest.TestCase):
    def test_wave3_impulse_grammar_passes(self):
        r = evaluate_classical_pattern_grammar(impulse())
        self.assertEqual(r["checks"][0]["rule_id"], "CLASSIC_IMPULSE_W3_SUBDIVISION")
        self.assertEqual(r["checks"][0]["status"], "PASS")

    def test_wave3_wrong_child_mode_fails(self):
        d = impulse()
        d["waves"][2]["subwaves"][1]["mode"] = "MOTIVE"
        r = evaluate_classical_pattern_grammar(d)
        self.assertEqual(r["checks"][0]["status"], "FAIL")

    def test_wave2_and_wave4_corrective_grammar_passes(self):
        r = evaluate_classical_pattern_grammar(impulse())
        self.assertEqual(r["checks"][1]["rule_id"], "CLASSIC_IMPULSE_W2_W4_CORRECTIVE_SUBDIVISION")
        self.assertEqual(r["checks"][1]["status"], "PASS")

    def test_bare_three_label_is_unknown_not_pass(self):
        d = impulse()
        d["waves"][1] = {"subdivision": "3"}
        r = evaluate_classical_pattern_grammar(d)
        self.assertEqual(r["checks"][1]["status"], "UNKNOWN")

    def test_diagonal_ending_grammar(self):
        r = evaluate_classical_pattern_grammar({
            "pattern": "DIAGONAL", "diagonal_type": "ENDING", "parent_position": "WAVE_5",
            "waves": [{"subdivision": "3"} for _ in range(5)],
        })
        self.assertEqual(r["checks"][0]["status"], "PASS")

    def test_diagonal_leading_source_variants_are_preserved(self):
        r = evaluate_classical_pattern_grammar({
            "pattern": "DIAGONAL", "diagonal_type": "LEADING", "parent_position": "WAVE_1",
            "waves": [{"subdivision": x} for x in ["5", "3", "5", "3", "5"]],
        })
        self.assertEqual(r["checks"][0]["status"], "PASS")
        self.assertTrue(r["checks"][0]["evidence"]["leading_diagonal_source_ambiguity"])

    def test_diagonal_wrong_position_fails(self):
        r = evaluate_classical_pattern_grammar({
            "pattern": "DIAGONAL", "diagonal_type": "ENDING", "parent_position": "WAVE_1",
            "waves": [{"subdivision": "3"} for _ in range(5)],
        })
        self.assertEqual(r["checks"][0]["status"], "FAIL")

    def test_zigzag_internal_grammar_passes(self):
        r = evaluate_classical_pattern_grammar({
            "pattern": "ZIGZAG",
            "legs": {
                "A": {"start": 100, "end": 80, "subdivision": "5"},
                "B": {"start": 80, "end": 92, "subdivision": "3"},
                "C": {"start": 92, "end": 68, "subdivision": "5"},
            },
        })
        self.assertEqual(r["checks"][0]["rule_id"], "CLASSIC_ZIGZAG_INTERNAL_STRUCTURE")
        self.assertEqual(r["checks"][0]["status"], "PASS")

    def test_flat_internal_grammar_passes(self):
        r = evaluate_classical_pattern_grammar({
            "pattern": "FLAT",
            "legs": {
                "A": {"start": 100, "end": 90, "subdivision": "3"},
                "B": {"start": 90, "end": 100, "subdivision": "3"},
                "C": {"start": 100, "end": 85, "subdivision": "5"},
            },
        })
        self.assertEqual(r["checks"][0]["rule_id"], "CLASSIC_FLAT_INTERNAL_STRUCTURE")
        self.assertEqual(r["checks"][0]["status"], "PASS")

    def test_missing_grammar_evidence_is_unknown(self):
        r = evaluate_classical_pattern_grammar({"pattern": "DIAGONAL", "diagonal_type": "ENDING"})
        self.assertEqual(r["checks"][0]["status"], "UNKNOWN")


if __name__ == "__main__":
    unittest.main()
