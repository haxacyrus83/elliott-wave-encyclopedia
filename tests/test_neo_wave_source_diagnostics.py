import unittest
from tools.neo_wave_source_diagnostics import qow509, qow78_32, qow3_diametric, qow5_symmetrical, qow12_zigzag_b_duration, qow24_triangle, qow852_nested_triangle, qow16_triangle_alternation, qow98_similarity_family, qow32_complexity, qow98_early_correction

class TestQOW509(unittest.TestCase):
    def test_b_equal_a_keeps_flat_zigzag_possible(self):
        self.assertEqual(qow509({"A_duration":10,"B_duration":10})["early_family_diagnostic"],"FLAT_OR_ZIGZAG_REMAIN_POSSIBLE")


    def test_qow509_incomplete_b_is_marked_provisional(self):
        r=qow509({"A_duration":10,"B_duration":7,"B_complete":False})
        self.assertEqual(r["B_completion_status"],"IN_PROGRESS")
        self.assertIn("provisional",r["limitation"])

    def test_b_longer_a_keeps_flat_zigzag_possible(self):
        self.assertEqual(qow509({"A_duration":10,"B_duration":12})["early_family_diagnostic"],"FLAT_OR_ZIGZAG_REMAIN_POSSIBLE")

    def test_b_shorter_a_flags_other_family(self):
        self.assertEqual(qow509({"A_duration":10,"B_duration":7})["early_family_diagnostic"],"TRIANGLE_DIAMETRIC_OR_SYMMETRICAL_CANDIDATES")


    def test_deep_b_shorter_time_preserves_larger_b_alternative(self):
        r=qow509({"A_duration":10,"B_duration":7,"A_price_span":100,"B_price_span":70})
        self.assertIn("subwave-a of a larger B",r["deep_B_shorter_time_note"])


    def test_qow98_refines_deep_b_shorter_time(self):
        r=qow509({"A_duration":10,"B_duration":7,"A_price_span":100,"B_price_span":61.8})
        self.assertEqual(r["qow98_refined_family_diagnostic"],"DIAMETRIC_OR_SYMMETRICAL_OR_SUBWAVE_A_OF_LARGER_B")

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


    def test_fractional_monowave_count_is_unknown(self):
        d={"group_1":{"price_span":40,"duration":5,"monowave_count":2.5},
           "group_2":{"price_span":100,"duration":30,"monowave_count":8}}
        self.assertEqual(qow78_32(d)["qow32_complexity_similarity"],"UNKNOWN")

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


class TestNEoWaveTriangleRules(unittest.TestCase):
    def test_qow12_b_shorter_than_both_rejects_zigzag(self):
        self.assertEqual(qow12_zigzag_b_duration({"A_duration":10,"B_duration":5,"C_duration":8,"C_complete":True})["status"],"FAIL")

    def test_qow12_b_not_shorter_than_both_does_not_reject(self):
        self.assertEqual(qow12_zigzag_b_duration({"A_duration":10,"B_duration":8,"C_duration":8,"C_complete":True})["status"],"PASS")


    def test_qow12_incomplete_c_unknown(self):
        self.assertEqual(qow12_zigzag_b_duration({"A_duration":10,"B_duration":5,"C_duration":8,"C_complete":False})["status"],"UNKNOWN")

    def test_qow12_missing_time_unknown(self):
        self.assertEqual(qow12_zigzag_b_duration({"A_duration":10,"B_duration":5})["status"],"UNKNOWN")

    def test_qow24_contracting_type_uses_a(self):
        r=qow24_triangle({"A_price_span":100,"C_price_span":62,"E_price_span":45,"B_price_span":30,"D_price_span":20})
        self.assertEqual(r["family_candidate"],"CONTRACTING")
        self.assertEqual(r["alternation_candidate"],"STANDARD")

    def test_qow24_neutral_type_uses_c(self):
        r=qow24_triangle({"A_price_span":60,"C_price_span":100,"E_price_span":65})
        self.assertEqual(r["family_candidate"],"NEUTRAL")

    def test_qow24_expanding_type_uses_e_even_if_b_large(self):
        r=qow24_triangle({"A_price_span":40,"C_price_span":70,"E_price_span":100,"B_price_span":200,"D_price_span":50})
        self.assertEqual(r["family_candidate"],"EXPANDING")
        self.assertEqual(r["alternation_candidate"],"REVERSE")

    def test_qow24_tied_largest_unknown(self):
        self.assertEqual(qow24_triangle({"A_price_span":10,"C_price_span":10,"E_price_span":5})["status"],"UNKNOWN")

    def test_qow852_neutral_parent_c_accepts_expanding_child(self):
        self.assertEqual(qow852_nested_triangle({"parent_type":"NEUTRAL","child_position":"C","child_type":"EXPANDING"})["status"],"PASS")

    def test_qow852_contracting_parent_e_rejects_expanding_child(self):
        self.assertEqual(qow852_nested_triangle({"parent_type":"CONTRACTING","child_position":"E","child_type":"EXPANDING"})["status"],"FAIL")

    def test_qow852_unspecified_parent_position_unknown(self):
        self.assertEqual(qow852_nested_triangle({"parent_type":"EXPANDING","child_position":"C","child_type":"NEUTRAL"})["status"],"UNKNOWN")


    def test_qow16_contracting_standard(self):
        self.assertEqual(qow16_triangle_alternation({"triangle_type":"CONTRACTING","B_price_span":8,"D_price_span":5})["alternation_candidate"],"STANDARD")

    def test_qow16_expanding_reverse(self):
        self.assertEqual(qow16_triangle_alternation({"triangle_type":"EXPANDING","B_price_span":8,"D_price_span":5})["alternation_candidate"],"REVERSE")

    def test_qow16_neutral_standard(self):
        self.assertEqual(qow16_triangle_alternation({"triangle_type":"NEUTRAL","B_price_span":4,"D_price_span":6})["alternation_candidate"],"STANDARD")

    def test_qow16_equal_b_and_d_unknown(self):
        self.assertEqual(qow16_triangle_alternation({"triangle_type":"NEUTRAL","B_price_span":5,"D_price_span":5})["status"],"UNKNOWN")


class TestQOW98SimilarityFamily(unittest.TestCase):
    def test_all_three_similar_is_symmetrical(self):
        r=qow98_similarity_family({"price_similarity":True,"time_similarity":True,"complexity_similarity":True})
        self.assertEqual(r["family_candidate"],"SYMMETRICAL_CANDIDATE")

    def test_time_and_complexity_similar_but_not_price_is_diametric(self):
        r=qow98_similarity_family({"price_similarity":False,"time_similarity":True,"complexity_similarity":True})
        self.assertEqual(r["family_candidate"],"DIAMETRIC_CANDIDATE")

    def test_complexity_only_is_triangle(self):
        r=qow98_similarity_family({"price_similarity":False,"time_similarity":False,"complexity_similarity":True})
        self.assertEqual(r["family_candidate"],"TRIANGLE_CANDIDATE")

    def test_all_dimensions_different_and_b_below_618_is_zigzag(self):
        r=qow98_similarity_family({"price_similarity":False,"time_similarity":False,"complexity_similarity":False,"A_price_span":100,"B_price_span":50})
        self.assertEqual(r["family_candidate"],"ZIGZAG_CANDIDATE")

    def test_all_dimensions_different_and_b_at_618_is_flat(self):
        r=qow98_similarity_family({"price_similarity":False,"time_similarity":False,"complexity_similarity":False,"A_price_span":100,"B_price_span":61.8})
        self.assertEqual(r["family_candidate"],"FLAT_CANDIDATE")

    def test_unknown_similarity_assessment_is_unknown(self):
        r=qow98_similarity_family({"price_similarity":None,"time_similarity":True,"complexity_similarity":True})
        self.assertEqual(r["status"],"UNKNOWN")

    def test_missing_ab_spans_for_flat_zigzag_split_is_unknown(self):
        r=qow98_similarity_family({"price_similarity":False,"time_similarity":False,"complexity_similarity":False})
        self.assertEqual(r["status"],"UNKNOWN")


class TestRegressionGuards(unittest.TestCase):
    def test_qow509_reconciles_early_family_when_qow98_fires(self):
        r=qow509({"A_duration":10,"B_duration":7,"A_price_span":100,"B_price_span":61.8})
        self.assertEqual(r["early_family_diagnostic"],"DIAMETRIC_OR_SYMMETRICAL_OR_SUBWAVE_A_OF_LARGER_B")

    def test_qow98_similarity_respects_qow98_shorter_duration_exclusion(self):
        r=qow98_similarity_family({
            "price_similarity":False,"time_similarity":False,"complexity_similarity":False,
            "A_price_span":100,"B_price_span":61.8,"A_duration":10,"B_duration":7
        })
        self.assertEqual(r["family_candidate"],"DIAMETRIC_OR_SYMMETRICAL_OR_SUBWAVE_A_OF_LARGER_B")

    def test_qow98_similarity_rejects_int_booleans(self):
        r=qow98_similarity_family({"price_similarity":1,"time_similarity":0,"complexity_similarity":0})
        self.assertEqual(r["status"],"UNKNOWN")

    def test_rare_pattern_rejects_non_bool_x_wave(self):
        segs=[{"price_span":10,"duration":10,"monowave_count":3} for _ in range(7)]
        r=qow3_diametric({"segments":segs,"has_x_wave":"yes"})
        self.assertEqual(r["status"],"UNKNOWN")
        self.assertEqual(r["rule_id"],"NEOWAVE_DIAMETRIC_SEVEN_LEGS")

    def test_qow32_complexity_standalone_pass_fail_unknown(self):
        self.assertEqual(qow32_complexity({"group_1":{"monowave_count":3},"group_2":{"monowave_count":9}})["status"],"PASS")
        self.assertEqual(qow32_complexity({"group_1":{"monowave_count":3},"group_2":{"monowave_count":12}})["status"],"FAIL")
        self.assertEqual(qow32_complexity({"group_1":{"monowave_count":2.5},"group_2":{"monowave_count":8}})["status"],"UNKNOWN")

    def test_qow98_early_correction_standalone_pass_not_applicable_unknown(self):
        r_pass=qow98_early_correction({"A_duration":10,"B_duration":7,"A_price_span":100,"B_price_span":61.8})
        self.assertEqual(r_pass["status"],"PASS")
        self.assertEqual(r_pass["rule_id"],"NEOWAVE_EARLY_CORRECTION_DIAGNOSIS_QOW98")
        self.assertEqual(r_pass["excluded_families"],["FLAT","ZIGZAG","TRIANGLE"])
        r_na=qow98_early_correction({"A_duration":10,"B_duration":12,"A_price_span":100,"B_price_span":38.2})
        self.assertEqual(r_na["status"],"NOT_APPLICABLE")
        self.assertIn("qualitative_38_2_note",r_na)
        self.assertEqual(qow98_early_correction({"A_duration":10})["status"],"UNKNOWN")

if __name__=="__main__": unittest.main()
