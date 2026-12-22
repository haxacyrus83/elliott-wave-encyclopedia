import unittest
from tools.classical_impulse_checks import evaluate_standard_impulse

def valid_up():
    return {
        "direction": "up",
        "price_scale": "linear",
        "waves": [
            {"start": 100, "end": 120, "low": 100, "high": 120},
            {"start": 120, "end": 108, "low": 108, "high": 120},
            {"start": 108, "end": 145, "low": 108, "high": 145},
            {"start": 145, "end": 130, "low": 130, "high": 145},
            {"start": 130, "end": 153, "low": 130, "high": 153}
        ]
    }

class TestClassicalImpulseChecks(unittest.TestCase):
    def test_valid_geometry(self):
        self.assertEqual(evaluate_standard_impulse(valid_up())["status"], "PASS")

    def test_wave_two_origin_violation(self):
        d = valid_up()
        d["waves"][1]["low"] = 99
        self.assertEqual(evaluate_standard_impulse(d)["checks"][0]["status"], "FAIL")

    def test_wave_three_not_beyond_wave_one(self):
        d = valid_up()
        d["waves"][2].update(end=119, high=119)
        self.assertEqual(evaluate_standard_impulse(d)["checks"][1]["status"], "FAIL")

    def test_wave_three_shortest(self):
        d = valid_up()
        d["waves"][0].update(start=100, end=130, high=130, low=100)
        d["waves"][1].update(start=130, end=115, high=130, low=115)
        d["waves"][2].update(start=115, end=140, high=140, low=115)
        d["waves"][3].update(start=140, end=135, high=140, low=135)
        d["waves"][4].update(start=135, end=175, high=175, low=135)
        self.assertEqual(evaluate_standard_impulse(d)["checks"][2]["status"], "FAIL")

    def test_internal_wave_four_overlap(self):
        d = valid_up()
        d["waves"][3]["low"] = 118
        self.assertEqual(evaluate_standard_impulse(d)["checks"][3]["status"], "FAIL")

    def test_missing_internal_extreme_is_unknown(self):
        d = valid_up()
        del d["waves"][3]["low"]
        self.assertEqual(evaluate_standard_impulse(d)["checks"][3]["status"], "UNKNOWN")


    def test_disconnected_wave_boundaries_fail(self):
        d = valid_up()
        d["waves"][1]["start"] = 121
        self.assertEqual(evaluate_standard_impulse(d)["status"], "FAIL")

    def test_inconsistent_internal_extreme_fails(self):
        d = valid_up()
        d["waves"][3]["low"] = 150
        self.assertEqual(evaluate_standard_impulse(d)["status"], "FAIL")

    def test_wrong_alternating_direction_fails(self):
        d = valid_up()
        d["waves"][2].update(end=100, high=145, low=100)
        self.assertEqual(evaluate_standard_impulse(d)["status"], "FAIL")

    def test_downward_impulse_mirror(self):
        d = {
            "direction": "down",
            "price_scale": "linear",
            "waves": [
                {"start": 200, "end": 180, "high": 200, "low": 180},
                {"start": 180, "end": 192, "high": 192, "low": 180},
                {"start": 192, "end": 155, "high": 192, "low": 155},
                {"start": 155, "end": 170, "high": 170, "low": 155},
                {"start": 170, "end": 147, "high": 170, "low": 147}
            ]
        }
        self.assertEqual(evaluate_standard_impulse(d)["status"], "PASS")


    def test_wave_three_shortest_uses_percentage_by_default(self):
        d = {
            "direction":"up","waves":[
                {"start":100,"end":120,"low":100,"high":120},
                {"start":120,"end":50,"low":50,"high":120},
                {"start":50,"end":68,"low":50,"high":68},
                {"start":68,"end":40,"low":40,"high":68},
                {"start":40,"end":60,"low":40,"high":60}
            ]
        }
        check=evaluate_standard_impulse(d)["checks"][2]
        self.assertEqual(check["status"],"PASS")
        self.assertEqual(check["evidence"]["measurement"],"percentage")

    def test_linear_measurement_can_differ_from_percentage(self):
        d = {
            "direction":"up","wave3_measurement":"linear","waves":[
                {"start":100,"end":120,"low":100,"high":120},
                {"start":120,"end":50,"low":50,"high":120},
                {"start":50,"end":68,"low":50,"high":68},
                {"start":68,"end":40,"low":40,"high":68},
                {"start":40,"end":60,"low":40,"high":60}
            ]
        }
        self.assertEqual(evaluate_standard_impulse(d)["checks"][2]["status"],"FAIL")

    def test_percentage_measurement_requires_positive_start(self):
        d=valid_up()
        d["waves"][0]["start"]=0
        self.assertEqual(evaluate_standard_impulse(d)["checks"][2]["status"],"UNKNOWN")


    def test_futures_overlap_keeps_failure_and_adds_source_caveat(self):
        d=valid_up()
        d["market_type"]="futures"
        d["waves"][3]["low"]=118
        check=evaluate_standard_impulse(d)["checks"][3]
        self.assertEqual(check["status"],"FAIL")
        self.assertIn("leveraged futures",check["evidence"]["source_qualification"])


    def test_wave_two_touching_origin_fails_strict_policy(self):
        d=valid_up()
        d["waves"][1]["low"]=100
        check=evaluate_standard_impulse(d)["checks"][0]
        self.assertEqual(check["status"],"FAIL")
        self.assertEqual(check["evidence"]["boundary_policy"],"strict")

    def test_wave_two_touching_origin_allowed_only_when_explicit(self):
        d=valid_up()
        d["waves"][1]["low"]=100
        d["wave2_origin_boundary"]="allow_touch"
        check=evaluate_standard_impulse(d)["checks"][0]
        self.assertEqual(check["status"],"PASS")

    def test_down_wave_two_touching_origin_fails_strict_policy(self):
        d={
            "direction":"down","waves":[
                {"start":200,"end":180,"high":200,"low":180},
                {"start":180,"end":200,"high":200,"low":180},
                {"start":200,"end":155,"high":200,"low":155},
                {"start":155,"end":170,"high":170,"low":155},
                {"start":170,"end":147,"high":170,"low":147}
            ]
        }
        self.assertEqual(evaluate_standard_impulse(d)["checks"][0]["status"],"FAIL")


    def test_wave_four_may_not_fully_retrace_wave_three(self):
        d=valid_up()
        d["waves"][3]["low"]=108
        check=evaluate_standard_impulse(d)["checks"][4]
        self.assertEqual(check["status"],"FAIL")

    def test_down_wave_four_may_not_fully_retrace_wave_three(self):
        d={
            "direction":"down","waves":[
                {"start":200,"end":180,"high":200,"low":180},
                {"start":180,"end":192,"high":192,"low":180},
                {"start":192,"end":155,"high":192,"low":155},
                {"start":155,"end":170,"high":192,"low":155},
                {"start":170,"end":147,"high":170,"low":147}
            ]
        }
        check=evaluate_standard_impulse(d)["checks"][4]
        self.assertEqual(check["status"],"FAIL")

    def test_invalid_wave3_measurement_returns_unknown(self):
        d = valid_up()
        d["wave3_measurement"] = "invalid_scale"
        res = evaluate_standard_impulse(d)
        self.assertEqual(res["status"], "UNKNOWN")
        self.assertIn("wave3_measurement", res["reason"])

if __name__ == "__main__":
    unittest.main()
