import unittest
from tools.classical_triangle_screen import screen_triangle

class TestTriangleScreen(unittest.TestCase):
    def test_contracting_triangle(self):
        r=screen_triangle({"pivots":[0,10,2,8,4,6],"times":[0,1,2,3,4,5],"subdivisions":["3"]*5})
        self.assertEqual(r["status"],"PASS")
        self.assertEqual(r["geometry"],"CONTRACTING_GEOMETRY")

    def test_expanding_triangle(self):
        r=screen_triangle({"pivots":[4,6,2,8,0,10],"times":[0,1,2,3,4,5],"subdivisions":["3"]*5})
        self.assertEqual(r["status"],"PASS")
        self.assertEqual(r["geometry"],"EXPANDING_GEOMETRY")

    def test_non_alternating_fails(self):
        r=screen_triangle({"pivots":[0,10,12,8,4,6],"times":[0,1,2,3,4,5],"subdivisions":["3"]*5})
        self.assertEqual(r["status"],"FAIL")

    def test_wrong_subdivision_fails(self):
        r=screen_triangle({"pivots":[0,10,2,8,4,6],"times":[0,1,2,3,4,5],"subdivisions":["3","3","5","3","3"]})
        self.assertEqual(r["status"],"FAIL")

    def test_missing_subdivision_unknown(self):
        r=screen_triangle({"pivots":[0,10,2,8,4,6],"times":[0,1,2,3,4,5],"subdivisions":["3","3",None,"3","3"]})
        self.assertEqual(r["status"],"UNKNOWN")

    def test_equal_ranges_not_forced_into_contracting(self):
        r=screen_triangle({"pivots":[0,10,1,11,2,12],"times":[0,1,2,3,4,5],"subdivisions":["3"]*5})
        self.assertEqual(r["geometry"],"PARALLEL_OR_UNCLASSIFIED_GEOMETRY")
        self.assertEqual(r["status"],"UNKNOWN")


    def test_shrinking_leg_lengths_are_not_the_only_geometry_measure(self):
        r=screen_triangle({"pivots":[0,10,5,8,4,6],"times":[0,1,2,3,4,5],"subdivisions":["3"]*5})
        self.assertEqual(r["geometry"],"CONTRACTING_GEOMETRY")
        self.assertEqual(r["status"],"PASS")


    def test_downward_first_leg_contracting_triangle(self):
        r=screen_triangle({"pivots":[10,0,8,2,6,4],"times":[0,1,2,3,4,5],"subdivisions":["3"]*5})
        self.assertEqual(r["status"],"PASS")
        self.assertEqual(r["geometry"],"CONTRACTING_GEOMETRY")

    def test_downward_first_leg_expanding_triangle(self):
        r=screen_triangle({"pivots":[6,4,8,2,10,0],"times":[0,1,2,3,4,5],"subdivisions":["3"]*5})
        self.assertEqual(r["status"],"PASS")
        self.assertEqual(r["geometry"],"EXPANDING_GEOMETRY")


    def test_b_d_price_territory_must_overlap(self):
        r=screen_triangle({"pivots":[0,10,2,15,12,18],"times":[0,1,2,3,4,5],"subdivisions":["3"]*5})
        self.assertEqual(r["status"],"FAIL")
        check=next(x for x in r["checks"] if x["rule_id"]=="TRIANGLE_B_D_PRICE_OVERLAP")
        self.assertEqual(check["status"],"FAIL")


    def test_barrier_triangle_geometry(self):
        r=screen_triangle({"pivots":[0,10,2,10,4,8],"times":[0,1,2,3,4,5],"subdivisions":["3"]*5})
        self.assertEqual(r["geometry"],"BARRIER_GEOMETRY")
        self.assertEqual(r["status"],"PASS")

    def test_running_triangle_is_contracting_variant(self):
        r=screen_triangle({"pivots":[100,90,103,96,101,98],"times":[0,1,2,3,4,5],"subdivisions":["3"]*5})
        self.assertEqual(r["geometry"],"RUNNING_CONTRACTING_GEOMETRY")
        self.assertTrue(r["measurements"]["B_beyond_A_origin"])

    def test_missing_times_keeps_boundary_geometry_unknown(self):
        r=screen_triangle({"pivots":[0,10,2,8,4,6],"subdivisions":["3"]*5})
        self.assertEqual(r["status"],"UNKNOWN")

    def test_requires_six_pivots(self):
        self.assertEqual(screen_triangle({"pivots":[0,1,0],"subdivisions":["3"]*5})["status"],"UNKNOWN")

    def test_zero_leg_fails(self):
        self.assertEqual(screen_triangle({"pivots":[0,10,10,8,4,6],"times":[0,1,2,3,4,5],"subdivisions":["3"]*5})["status"],"FAIL")

    def test_accepts_iso_8601_timestamps(self):
        iso=[f"2026-01-0{i+1}T00:00:00Z" for i in range(6)]
        r=screen_triangle({"pivots":[0,10,2,8,4,6],"times":iso,"subdivisions":["3"]*5})
        self.assertEqual(r["status"],"PASS")
        self.assertEqual(r["geometry"],"CONTRACTING_GEOMETRY")

if __name__=="__main__": unittest.main()
