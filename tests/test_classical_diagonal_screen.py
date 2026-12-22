from __future__ import annotations
import unittest
from tools.classical_diagonal_screen import screen_classical_diagonal

BASE={"diagonal_type":"LEADING","parent_position":"WAVE_1","direction":"up",
      "waves":[
        {"start":100,"end":120,"high":120,"low":100,"subdivision":"3"},
        {"start":120,"end":108,"high":120,"low":108,"subdivision":"3"},
        {"start":108,"end":135,"high":135,"low":108,"subdivision":"3"},
        {"start":135,"end":125,"high":135,"low":115,"subdivision":"3"},
        {"start":125,"end":145,"high":145,"low":125,"subdivision":"3"}]}

class ClassicalDiagonalScreenTests(unittest.TestCase):
    def test_leading_33333_candidate_passes_limited_screen(self):
        self.assertEqual(screen_classical_diagonal(BASE)["status"],"PASS")

    def test_leading_53535_source_observed_variant_is_retained(self):
        data={**BASE,"waves":[dict(w,subdivision=s) for w,s in zip(BASE["waves"],["5","3","5","3","5"])]}
        self.assertEqual(screen_classical_diagonal(data)["status"],"PASS")

    def test_ending_diagonal_rejects_leading_only_parent_position(self):
        data={**BASE,"diagonal_type":"ENDING","parent_position":"WAVE_1"}
        self.assertEqual(screen_classical_diagonal(data)["status"],"FAIL")

    def test_no_wave_four_overlap_fails(self):
        data={**BASE,"waves":[dict(w) for w in BASE["waves"]]}
        data["waves"][3]["low"]=121
        self.assertEqual(screen_classical_diagonal(data)["status"],"FAIL")

    def test_missing_subdivision_is_unknown(self):
        data={**BASE,"waves":[dict(w) for w in BASE["waves"]]}
        data["waves"][2]["subdivision"]=None
        self.assertEqual(screen_classical_diagonal(data)["status"],"UNKNOWN")

    def test_rare_expanding_case_requires_human_review(self):
        self.assertEqual(screen_classical_diagonal({**BASE,"expanding":True})["status"],"UNKNOWN")

if __name__=="__main__":
    unittest.main()
