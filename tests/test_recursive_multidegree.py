import unittest

from tools.recursive_multidegree import validate_recursive_wave_tree


def make_waves():
    # 9 monowaves: W1(0), W2(1), W3(2..6 = 5 subwaves), W4(7), W5(8)
    prices = [
        (100, 120), (120, 108),
        (108, 118), (118, 112), (112, 135), (135, 128), (128, 145),
        (145, 130), (130, 153),
    ]
    return [
        {
            "monowave_id": f"MW{i}",
            "start_pivot_index": i,
            "end_pivot_index": i + 1,
            "start_price": a,
            "end_price": b,
        }
        for i, (a, b) in enumerate(prices)
    ]


def valid_groups():
    return [
        {"group_id": "ROOT", "degree": "Primary", "school": "CLASSICAL", "pattern": "STANDARD_IMPULSE",
         "start_wave_id": "MW0", "end_wave_id": "MW8", "parent_group_id": None},
        {"group_id": "W1", "degree": "Intermediate", "school": "CLASSICAL", "pattern": "STANDARD_IMPULSE",
         "start_wave_id": "MW0", "end_wave_id": "MW0", "parent_group_id": "ROOT"},
        {"group_id": "W2", "degree": "Intermediate", "school": "CLASSICAL", "pattern": "ZIGZAG",
         "start_wave_id": "MW1", "end_wave_id": "MW1", "parent_group_id": "ROOT"},
        {"group_id": "W3", "degree": "Intermediate", "school": "CLASSICAL", "pattern": "STANDARD_IMPULSE",
         "start_wave_id": "MW2", "end_wave_id": "MW6", "parent_group_id": "ROOT"},
        {"group_id": "W3_1", "degree": "Minor", "school": "CLASSICAL", "pattern": "STANDARD_IMPULSE",
         "start_wave_id": "MW2", "end_wave_id": "MW2", "parent_group_id": "W3"},
        {"group_id": "W3_2", "degree": "Minor", "school": "CLASSICAL", "pattern": "ZIGZAG",
         "start_wave_id": "MW3", "end_wave_id": "MW3", "parent_group_id": "W3"},
        {"group_id": "W3_3", "degree": "Minor", "school": "CLASSICAL", "pattern": "STANDARD_IMPULSE",
         "start_wave_id": "MW4", "end_wave_id": "MW4", "parent_group_id": "W3"},
        {"group_id": "W3_4", "degree": "Minor", "school": "CLASSICAL", "pattern": "FLAT",
         "start_wave_id": "MW5", "end_wave_id": "MW5", "parent_group_id": "W3"},
        {"group_id": "W3_5", "degree": "Minor", "school": "CLASSICAL", "pattern": "STANDARD_IMPULSE",
         "start_wave_id": "MW6", "end_wave_id": "MW6", "parent_group_id": "W3"},
        {"group_id": "W4", "degree": "Intermediate", "school": "CLASSICAL", "pattern": "FLAT",
         "start_wave_id": "MW7", "end_wave_id": "MW7", "parent_group_id": "ROOT"},
        {"group_id": "W5", "degree": "Intermediate", "school": "CLASSICAL", "pattern": "STANDARD_IMPULSE",
         "start_wave_id": "MW8", "end_wave_id": "MW8", "parent_group_id": "ROOT"},
    ]


class TestRecursiveMultidegree(unittest.TestCase):
    def test_valid_recursive_impulse_passes(self):
        res = validate_recursive_wave_tree(make_waves(), valid_groups())
        self.assertEqual(res["status"], "PASS")

    def test_corrective_w3_child_fails_parent_impulse(self):
        groups = valid_groups()
        for g in groups:
            if g["group_id"] == "W3":
                g["pattern"] = "ZIGZAG"
        res = validate_recursive_wave_tree(make_waves(), groups)
        self.assertEqual(res["status"], "FAIL")

    def test_motive_w2_child_fails_parent_impulse(self):
        groups = valid_groups()
        for g in groups:
            if g["group_id"] == "W2":
                g["pattern"] = "STANDARD_IMPULSE"
        res = validate_recursive_wave_tree(make_waves(), groups)
        self.assertEqual(res["status"], "FAIL")

    def test_leaf_only_group_stays_unknown(self):
        groups = [
            {"group_id": "ROOT", "degree": "Primary", "school": "CLASSICAL", "pattern": "STANDARD_IMPULSE",
             "start_wave_id": "MW0", "end_wave_id": "MW8", "parent_group_id": None}
        ]
        res = validate_recursive_wave_tree(make_waves(), groups)
        self.assertEqual(res["status"], "UNKNOWN")


if __name__ == "__main__":
    unittest.main()
