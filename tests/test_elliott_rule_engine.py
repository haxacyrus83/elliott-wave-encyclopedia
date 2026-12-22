from __future__ import annotations

import copy
import unittest

from tools.elliott_rule_engine import evaluate_request, evaluate_rule, _load_registry


class ElliottRuleEngineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.registry = _load_registry()

    def test_unknown_rule_is_unknown(self):
        r = evaluate_rule("DOES_NOT_EXIST", "CLASSICAL", {}, self.registry)
        self.assertEqual(r["status"], "UNKNOWN")

    def test_school_isolation_blocks_classical_rule_in_neowave_request(self):
        r = evaluate_rule("CLASSIC_IMPULSE_W2_ORIGIN", "NEOWAVE", {}, self.registry)
        self.assertEqual(r["status"], "NOT_APPLICABLE")
        self.assertIn("cross-school", r["reason"])

    def test_diagonal_requires_source_scoped_grammar(self):
        r = evaluate_rule("CLASSIC_DIAGONAL_GRAMMAR_EWI", "CLASSICAL", {}, self.registry)
        self.assertEqual(r["status"], "UNKNOWN")
        self.assertIn("diagonal_type", r["reason"])

    def test_diagonal_positive_leading_candidate(self):
        data={"diagonal_type":"LEADING","parent_position":"WAVE_1","direction":"up",
              "waves":[
                {"start":100,"end":120,"high":120,"low":100,"subdivision":"3"},
                {"start":120,"end":108,"high":120,"low":108,"subdivision":"3"},
                {"start":108,"end":135,"high":135,"low":108,"subdivision":"3"},
                {"start":135,"end":125,"high":135,"low":115,"subdivision":"3"},
                {"start":125,"end":145,"high":145,"low":125,"subdivision":"3"}]}
        r=evaluate_rule("CLASSIC_DIAGONAL_GRAMMAR_EWI","CLASSICAL",data,self.registry)
        self.assertEqual(r["status"],"PASS")

    def test_diagonal_wrong_parent_position_fails(self):
        data={"diagonal_type":"LEADING","parent_position":"WAVE_3","direction":"up","waves":[]}
        r=evaluate_rule("CLASSIC_DIAGONAL_GRAMMAR_EWI","CLASSICAL",data,self.registry)
        self.assertEqual(r["status"],"FAIL")

    def test_impulse_w2_origin_pass(self):
        data = {"direction":"up","waves":[
            {"start":100,"end":120,"high":120,"low":100},
            {"start":120,"end":110,"high":120,"low":108},
            {"start":110,"end":140,"high":140,"low":110},
            {"start":140,"end":130,"high":140,"low":128},
            {"start":130,"end":150,"high":150,"low":130}]}
        r = evaluate_rule("CLASSIC_IMPULSE_W2_ORIGIN", "CLASSICAL", data, self.registry)
        self.assertEqual(r["status"], "PASS")
        self.assertEqual(r["verification_status"], "PARTIAL")

    def test_impulse_w2_touch_fails_strict_profile(self):
        data = {"direction":"up","waves":[
            {"start":100,"end":120,"high":120,"low":100},
            {"start":120,"end":100,"high":120,"low":100},
            {"start":100,"end":140,"high":140,"low":100},
            {"start":140,"end":130,"high":140,"low":128},
            {"start":130,"end":150,"high":150,"low":130}]}
        r = evaluate_rule("CLASSIC_IMPULSE_W2_ORIGIN", "CLASSICAL", data, self.registry)
        self.assertEqual(r["status"], "FAIL")

    def test_impulse_wave3_subdivision_requires_five_wave_motive_label(self):
        data={"direction":"up","waves":[
            {"start":100,"end":120,"high":120,"low":100},
            {"start":120,"end":110,"high":120,"low":108},
            {"start":110,"end":140,"high":140,"low":110},
            {"start":140,"end":130,"high":140,"low":128},
            {"start":130,"end":150,"high":150,"low":130}],
            "subwave_classification":{"wave3":"MOTIVE_5"}}
        self.assertEqual(evaluate_rule("CLASSIC_IMPULSE_W3_SUBDIVISION","CLASSICAL",data,self.registry)["status"],"PASS")
        data["subwave_classification"]["wave3"]="CORRECTIVE"
        self.assertEqual(evaluate_rule("CLASSIC_IMPULSE_W3_SUBDIVISION","CLASSICAL",data,self.registry)["status"],"FAIL")

    def test_impulse_waves2_and4_must_be_labelled_corrective(self):
        data={"direction":"up","waves":[
            {"start":100,"end":120,"high":120,"low":100},
            {"start":120,"end":110,"high":120,"low":108},
            {"start":110,"end":140,"high":140,"low":110},
            {"start":140,"end":130,"high":140,"low":128},
            {"start":130,"end":150,"high":150,"low":130}],
            "subwave_classification":{"wave2":"CORRECTIVE","wave4":"CORRECTIVE"}}
        self.assertEqual(evaluate_rule("CLASSIC_IMPULSE_W2_W4_CORRECTIVE_SUBDIVISION","CLASSICAL",data,self.registry)["status"],"PASS")
        data["subwave_classification"]["wave4"]="MOTIVE_5"
        self.assertEqual(evaluate_rule("CLASSIC_IMPULSE_W2_W4_CORRECTIVE_SUBDIVISION","CLASSICAL",data,self.registry)["status"],"FAIL")

    def test_impulse_subwave_rules_remain_unknown_without_internal_labels(self):
        data={"direction":"up","waves":[
            {"start":100,"end":120,"high":120,"low":100},
            {"start":120,"end":110,"high":120,"low":108},
            {"start":110,"end":140,"high":140,"low":110},
            {"start":140,"end":130,"high":140,"low":128},
            {"start":130,"end":150,"high":150,"low":130}]}
        for rule_id in ("CLASSIC_IMPULSE_W3_SUBDIVISION","CLASSIC_IMPULSE_W2_W4_CORRECTIVE_SUBDIVISION"):
            self.assertEqual(evaluate_rule(rule_id,"CLASSICAL",data,self.registry)["status"],"UNKNOWN")

    def test_classical_zigzag_candidate_uses_3_3_5_not_5_3_5(self):
        data={"legs":{
            "A":{"start":100,"end":80,"subdivision":"5"},
            "B":{"start":80,"end":95,"subdivision":"3"},
            "C":{"start":95,"end":70,"subdivision":"5"}}}
        r=evaluate_rule("CLASSIC_ZIGZAG_INTERNAL_STRUCTURE","CLASSICAL",data,self.registry)
        self.assertEqual(r["status"],"PASS")

    def test_classical_flat_candidate(self):
        data={"legs":{
            "A":{"start":100,"end":90,"subdivision":"3"},
            "B":{"start":90,"end":99,"subdivision":"3"},
            "C":{"start":99,"end":85,"subdivision":"5"}}}
        r=evaluate_rule("CLASSIC_FLAT_INTERNAL_STRUCTURE","CLASSICAL",data,self.registry)
        self.assertEqual(r["status"],"PASS")

    def test_neowave_qow12_is_not_applicable_to_classical(self):
        r=evaluate_rule("NEOWAVE_ZIGZAG_B_DURATION_QOW12","CLASSICAL",{},self.registry)
        self.assertEqual(r["status"],"NOT_APPLICABLE")

    def test_qow12_rejects_b_shorter_than_a_and_c(self):
        data={"A_duration":10,"B_duration":5,"C_duration":12,"C_complete":True}
        r=evaluate_rule("NEOWAVE_ZIGZAG_B_DURATION_QOW12","NEOWAVE",data,self.registry)
        self.assertEqual(r["status"],"FAIL")

    def test_qow12_requires_completed_c(self):
        data={"A_duration":10,"B_duration":5,"C_duration":12,"C_complete":False}
        r=evaluate_rule("NEOWAVE_ZIGZAG_B_DURATION_QOW12","NEOWAVE",data,self.registry)
        self.assertEqual(r["status"],"UNKNOWN")

    def test_qow852_allowed_nested_child(self):
        data={"parent_type":"CONTRACTING","child_position":"E","child_type":"NEUTRAL"}
        r=evaluate_rule("NEOWAVE_NESTED_TRIANGLE_VARIATIONS_QOW852","NEOWAVE",data,self.registry)
        self.assertEqual(r["status"],"PASS")

    def test_qow852_rejects_disallowed_nested_child(self):
        data={"parent_type":"CONTRACTING","child_position":"E","child_type":"EXPANDING"}
        r=evaluate_rule("NEOWAVE_NESTED_TRIANGLE_VARIATIONS_QOW852","NEOWAVE",data,self.registry)
        self.assertEqual(r["status"],"FAIL")

    def test_qow78_similarity_result_is_mapped(self):
        data={"group_1":{"price_span":100,"duration":10,"monowave_count":3},
              "group_2":{"price_span":50,"duration":8,"monowave_count":2}}
        r=evaluate_rule("NEOWAVE_SIMILARITY_QOW78","NEOWAVE",data,self.registry)
        self.assertEqual(r["status"],"PASS")

    def test_qow32_complexity_is_separate(self):
        data={"group_1":{"price_span":100,"duration":10,"monowave_count":2},
              "group_2":{"price_span":50,"duration":8,"monowave_count":8}}
        r=evaluate_rule("NEOWAVE_COMPLEXITY_QOW32","NEOWAVE",data,self.registry)
        self.assertEqual(r["status"],"FAIL")

    def test_diagnostic_only_qow509_does_not_claim_pass(self):
        data={"A_duration":10,"B_duration":12}
        r=evaluate_rule("NEOWAVE_QOW509_EARLY_CORRECTION_DIAGNOSIS","NEOWAVE",data,self.registry)
        self.assertEqual(r["status"],"UNKNOWN")
        self.assertEqual(r["diagnostic"]["early_family_diagnostic"],"FLAT_OR_ZIGZAG_REMAIN_POSSIBLE")

    def test_qow98_deep_short_b_is_diagnostic_not_proof(self):
        data={"A_duration":10,"B_duration":7,"A_price_span":100,"B_price_span":70}
        r=evaluate_rule("NEOWAVE_EARLY_CORRECTION_DIAGNOSIS_QOW98","NEOWAVE",data,self.registry)
        self.assertEqual(r["status"],"UNKNOWN")
        self.assertEqual(r["diagnostic"]["family_diagnostic"],"DIAMETRIC_OR_SYMMETRICAL_OR_SUBWAVE_A_OF_LARGER_B")

    def test_qow24_triangle_family_is_diagnostic_not_hard_pass(self):
        data={"A_price_span":10,"C_price_span":8,"E_price_span":6}
        r=evaluate_rule("NEOWAVE_TRIANGLE_CLASSIFICATION_QOW24","NEOWAVE",data,self.registry)
        self.assertEqual(r["status"],"UNKNOWN")
        self.assertEqual(r["diagnostic"]["family_candidate"],"CONTRACTING")

    def test_impulse_adapter_exposes_all_five_rule_results(self):
        data={"direction":"up","waves":[
            {"start":100,"end":120,"high":120,"low":100},
            {"start":120,"end":110,"high":120,"low":108},
            {"start":110,"end":140,"high":140,"low":110},
            {"start":140,"end":130,"high":140,"low":128},
            {"start":130,"end":150,"high":150,"low":130}]}
        ids=["CLASSIC_IMPULSE_W2_ORIGIN","CLASSIC_IMPULSE_W3_BEYOND_W1",
             "CLASSIC_IMPULSE_W3_NOT_SHORTEST","CLASSIC_IMPULSE_W4_NO_OVERLAP",
             "CLASSIC_IMPULSE_W4_NOT_FULL_RETRACE"]
        for rule_id in ids:
            with self.subTest(rule_id=rule_id):
                r=evaluate_rule(rule_id,"CLASSICAL",data,self.registry)
                self.assertEqual(r["rule_id"],rule_id)
                self.assertIn(r["status"],{"PASS","FAIL","UNKNOWN"})

    def test_qow509_diagnostic_is_preserved_without_false_pass(self):
        r=evaluate_rule("NEOWAVE_QOW509_EARLY_CORRECTION_DIAGNOSIS","NEOWAVE",
                        {"A_duration":10,"B_duration":12},self.registry)
        self.assertEqual(r["status"],"UNKNOWN")
        self.assertEqual(r["diagnostic"]["status"],"SCREENED")

    def test_qow3_diametric_diagnostic_is_preserved(self):
        segments=[{"duration":5+i,"monowave_count":3+i} for i in range(7)]
        r=evaluate_rule("NEOWAVE_DIAMETRIC_SEVEN_LEGS","NEOWAVE",{"segments":segments,"has_x_wave":False},self.registry)
        self.assertEqual(r["status"],"UNKNOWN")
        self.assertEqual(r["diagnostic"]["status"],"SCREENED")

    def test_qow5_symmetrical_diagnostic_is_preserved(self):
        segments=[{"price_span":10+i,"duration":5+i,"monowave_count":3+i} for i in range(9)]
        r=evaluate_rule("NEOWAVE_SYMMETRICAL_NINE_LEGS_QOW5","NEOWAVE",{"segments":segments,"has_x_wave":False},self.registry)
        self.assertEqual(r["status"],"UNKNOWN")
        self.assertEqual(r["diagnostic"]["status"],"SCREENED")

    def test_qow16_alternation_is_diagnostic_not_pattern_proof(self):
        r=evaluate_rule("NEOWAVE_TRIANGLE_REVERSE_ALTERNATION_QOW16","NEOWAVE",
                        {"triangle_type":"CONTRACTING","B_price_span":10,"D_price_span":8},self.registry)
        self.assertEqual(r["status"],"UNKNOWN")
        self.assertEqual(r["diagnostic"]["alternation_candidate"],"STANDARD")

    def test_qow98_similarity_family_remains_diagnostic(self):
        data={"price_similarity":True,"time_similarity":True,"complexity_similarity":True}
        r=evaluate_rule("NEOWAVE_PATTERN_FAMILY_SIMILARITY_QOW98","NEOWAVE",data,self.registry)
        self.assertEqual(r["status"],"UNKNOWN")
        self.assertEqual(r["diagnostic"]["family_candidate"],"SYMMETRICAL_CANDIDATE")

    def test_request_has_reproducible_hashes_and_summary(self):
        request={"school":"NEOWAVE","rules":["NEOWAVE_ZIGZAG_B_DURATION_QOW12"],
                 "data":{"A_duration":10,"B_duration":12,"C_duration":15,"C_complete":True}}
        a=evaluate_request(request)
        b=evaluate_request(copy.deepcopy(request))
        self.assertEqual(a["input_sha256"],b["input_sha256"])
        self.assertEqual(a["registry_sha256"],b["registry_sha256"])
        self.assertEqual(a["summary"]["PASS"],1)

    def test_request_rejects_duplicate_rules(self):
        with self.assertRaises(ValueError):
            evaluate_request({"school":"NEOWAVE","rules":["NEOWAVE_ZIGZAG_B_DURATION_QOW12"]*2,"data":{}})

    def test_request_rejects_missing_school(self):
        with self.assertRaises(ValueError):
            evaluate_request({"rules":["NEOWAVE_ZIGZAG_B_DURATION_QOW12"],"data":{}})

    def test_all_registered_rules_have_a_deterministic_dispatch_result(self):
        for rule in self.registry["rules"]:
            result=evaluate_rule(rule["rule_id"],rule["school"],{},self.registry)
            self.assertIn(result["status"],{"PASS","FAIL","UNKNOWN","NOT_APPLICABLE"})
            self.assertEqual(result["rule_id"],rule["rule_id"])


if __name__ == "__main__":
    unittest.main()
