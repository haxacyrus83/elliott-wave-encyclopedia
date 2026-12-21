import unittest
from tools.classical_correction_screen import screen_classical_correction

def zigzag():
    return {"legs":{
        "A":{"start":100,"end":80,"subdivision":"5"},
        "B":{"start":80,"end":92,"subdivision":"3"},
        "C":{"start":92,"end":68,"subdivision":"5"}
    }}

def flat():
    return {"legs":{
        "A":{"start":100,"end":90,"subdivision":"3"},
        "B":{"start":90,"end":100,"subdivision":"3"},
        "C":{"start":100,"end":85,"subdivision":"5"}
    }}

class TestCorrectionScreen(unittest.TestCase):
    def test_zigzag_candidate_passes_screen(self):
        r=screen_classical_correction(zigzag())
        self.assertEqual(r["candidates"][0]["status"],"PASS")

    def test_flat_candidate_passes_screen(self):
        r=screen_classical_correction(flat())
        self.assertEqual(r["candidates"][1]["status"],"PASS")
        self.assertEqual(r["candidates"][1]["geometry_label"],"REGULAR_FLAT_GEOMETRY")

    def test_expanded_flat_geometry(self):
        d={"legs":{
            "A":{"start":100,"end":90,"subdivision":"3"},
            "B":{"start":90,"end":105,"subdivision":"3"},
            "C":{"start":105,"end":85,"subdivision":"5"}}}
        r=screen_classical_correction(d)
        self.assertEqual(r["candidates"][1]["geometry_label"],"EXPANDED_FLAT_GEOMETRY")

    def test_running_flat_geometry(self):
        d={"legs":{
            "A":{"start":100,"end":90,"subdivision":"3"},
            "B":{"start":90,"end":105,"subdivision":"3"},
            "C":{"start":105,"end":95,"subdivision":"5"}}}
        r=screen_classical_correction(d)
        self.assertEqual(r["candidates"][1]["geometry_label"],"RUNNING_FLAT_GEOMETRY")

    def test_zigzag_b_breaks_a_origin(self):
        d=zigzag()
        d["legs"]["B"]["end"]=101
        d["legs"]["C"]["start"]=101
        r=screen_classical_correction(d)
        self.assertEqual(r["candidates"][0]["status"],"FAIL")

    def test_zigzag_c_does_not_pass_a_endpoint(self):
        d=zigzag()
        d["legs"]["C"]["end"]=82
        r=screen_classical_correction(d)
        self.assertEqual(r["candidates"][0]["status"],"FAIL")

    def test_flat_b_retrace_below_90_percent(self):
        d=flat()
        d["legs"]["B"]["end"]=98
        d["legs"]["C"]["start"]=98
        r=screen_classical_correction(d)
        self.assertEqual(r["candidates"][1]["status"],"FAIL")

    def test_missing_subdivision_is_unknown(self):
        d=zigzag()
        del d["legs"]["B"]["subdivision"]
        r=screen_classical_correction(d)
        self.assertEqual(r["candidates"][0]["status"],"UNKNOWN")

    def test_disconnected_legs_fail(self):
        d=zigzag()
        d["legs"]["B"]["start"]=81
        r=screen_classical_correction(d)
        self.assertEqual(r["candidates"][0]["status"],"FAIL")

    def test_invalid_direction_sequence_fails(self):
        d=zigzag()
        d["legs"]["C"]["end"]=105
        r=screen_classical_correction(d)
        self.assertEqual(r["candidates"][0]["status"],"FAIL")

if __name__=="__main__":
    unittest.main()
