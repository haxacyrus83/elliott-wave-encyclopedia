import unittest
from tools.neo_wave_source_diagnostics import qow509, qow78_32, qow3_diametric, qow5_symmetrical

class TestQOW509(unittest.TestCase):
    def test_b_equal_a_keeps_flat_zigzag_possible(self):
        self.assertEqual(qow509({"A_duration":10,"B_duration":10})["early_family_diagnostic"],"FLAT_OR_ZIGZAG_REMAIN_POSSIBLE")

    def test_b_longer_a_keeps_flat_zigzag_possible(self):
        self.assertEqual(qow509({"A_duration":10,"B_duration":12})["early_family_diagnostic"],"FLAT_OR_ZIGZAG_REMAIN_POSSIBLE")

    def test_b_shorter_a_flags_other_family(self):
        self.assertEqual(qow509({"A_duration":10,"B_duration":7})["early_family_diagnostic"],"TRIANGLE_DIAMETRIC_OR_SYMMETRICAL_CANDIDATES")


    def test_deep_b_shorter_time_preserves_larger_b_alternative(self):
        r=qow509({"A_duration":10,"B_duration":7,"A_price_span":100,"B_price_span":70})
        self.assertIn("smaller wave-a within a larger B",r["deep_B_shorter_time_note"])

    def test_approximate_38_2_rule_not_given_fake_tolerance(self):
        r=qow509({"A_duration":10,"B_duration":8,"A_price_span":100,"B_price_span":38.2})
        self.assertIn("no universal numeric tolerance",r["38_2_percent_note"])

    def test_missing_duration_unknown(self):
        self.assertEqual(qow509({"A_duration":10})["status"],"UNKNOWN")

    def test_a_is_fastest_triangle_segment(self):
        d={"A_duration":2,"B_duration":1,"triangle_segments":[
            {"price_span":20,"duration":2},{"price_span":12,"duration":3},{"price_span":8,"duration":4}]}
        self.assertEqual(qow509(d)["triangle_A_violence"],"PASS")

    def test_a_not_fastest_does_not_confirm_classic_triangle(self):
        d={"A_duration":2,"B_duration":1,"triangle_segments":[
            {"price_span":10,"duration":4},{"price_span":12,"duration":3},{"price_span":8,"duration":4}]}
        self.assertEqual(qow509(d)["triangle_A_violence"],"NOT_CONFIRMED")

class TestSimilarity(unittest.TestCase):
    def test_qow78_price_only_passes(self):
        d={"group_1":{"price_span":40,"duration":5,"monowave_count":3},
           "group_2":{"price_span":100,"duration":30,"monowave_count":8}}
        r=qow78_32(d)
        self.assertEqual(r["qow78_price_or_time_candidate"],"PASS")
        self.assertEqual(r["qow32_complexity_similarity"],"PASS")

    def test_qow78_time_only_passes(self):
        d={"group_1":{"price_span":10,"duration":5,"monowave_count":2},
           "group_2":{"price_span":100,"duration":12,"monowave_count":8}}
        self.assertEqual(qow78_32(d)["qow78_price_or_time_candidate"],"PASS")

    def test_qow78_both_dimensions_fail(self):
        d={"group_1":{"price_span":10,"duration":5,"monowave_count":2},
           "group_2":{"price_span":100,"duration":30,"monowave_count":8}}
        self.assertEqual(qow78_32(d)["qow78_price_or_time_candidate"],"FAIL")

    def test_complexity_unknown_when_counts_missing(self):
        d={"group_1":{"price_span":40,"duration":5},
           "group_2":{"price_span":100,"duration":30}}
        self.assertEqual(qow78_32(d)["qow32_complexity_similarity"],"UNKNOWN")


class TestRareNEoWaveFamilies(unittest.TestCase):
    def test_seven_leg_diametric_candidate_without_x(self):
        segs=[{"price_span":10+i,"duration":10+i%2,"monowave_count":3+i%2} for i in range(7)]
        r=qow3_diametric({"segments":segs,"has_x_wave":False})
        self.assertEqual(r["status"],"SCREENED")
        self.assertEqual(r["similarity_assessment"],"UNQUANTIFIED_REVIEW_REQUIRED")

    def test_diametric_with_x_fails_source_grammar(self):
        segs=[{"price_span":10,"duration":10,"monowave_count":3} for _ in range(7)]
        self.assertEqual(qow3_diametric({"segments":segs,"has_x_wave":True})["status"],"FAIL")

    def test_nine_leg_symmetrical_candidate_without_x(self):
        segs=[{"price_span":10+i%2,"duration":10+i%2,"monowave_count":3+i%2} for i in range(9)]
        r=qow5_symmetrical({"segments":segs,"has_x_wave":False})
        self.assertEqual(r["status"],"SCREENED")
        self.assertEqual(r["similarity_assessment"],"UNQUANTIFIED_REVIEW_REQUIRED")

    def test_symmetrical_with_x_fails_source_grammar(self):
        segs=[{"price_span":10,"duration":10,"monowave_count":3} for _ in range(9)]
        self.assertEqual(qow5_symmetrical({"segments":segs,"has_x_wave":True})["status"],"FAIL")

    def test_wrong_rare_pattern_leg_count_fails(self):
        segs=[{"price_span":10,"duration":10,"monowave_count":3} for _ in range(8)]
        self.assertEqual(qow5_symmetrical({"segments":segs,"has_x_wave":False})["status"],"FAIL")

if __name__=="__main__": unittest.main()
