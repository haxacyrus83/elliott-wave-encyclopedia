import unittest

from tools.multidegree_hierarchy import validate_multidegree_hierarchy


def waves():
    return [
        {"monowave_id": f"MW{i}", "start_pivot_index": i, "end_pivot_index": i + 1}
        for i in range(6)
    ]


def groups():
    return [
        {"group_id": "G0", "degree": "analyst-degree-A",
         "start_wave_id": "MW0", "end_wave_id": "MW5", "parent_group_id": None},
        {"group_id": "G1", "degree": "analyst-degree-B",
         "start_wave_id": "MW0", "end_wave_id": "MW2", "parent_group_id": "G0"},
        {"group_id": "G2", "degree": "analyst-degree-B",
         "start_wave_id": "MW3", "end_wave_id": "MW5", "parent_group_id": "G0"},
        {"group_id": "G3", "degree": "analyst-degree-C",
         "start_wave_id": "MW0", "end_wave_id": "MW1", "parent_group_id": "G1"},
    ]


class TestMultidegreeHierarchy(unittest.TestCase):
    def test_accepts_valid_nested_hierarchy(self):
        result = validate_multidegree_hierarchy(waves(), groups())
        self.assertEqual(result["group_count"], 4)
        self.assertEqual(result["status"], "SCREENED")

    def test_child_ids_are_returned(self):
        result = validate_multidegree_hierarchy(waves(), groups())
        root = next(g for g in result["groups"] if g["group_id"] == "G0")
        self.assertEqual(root["child_group_ids"], ["G1", "G2"])

    def test_unknown_wave_reference_is_rejected(self):
        data = groups()
        data[0]["end_wave_id"] = "MW99"
        with self.assertRaises(ValueError):
            validate_multidegree_hierarchy(waves(), data)

    def test_child_outside_parent_is_rejected(self):
        data = groups()
        data[1]["start_wave_id"] = "MW4"
        with self.assertRaises(ValueError):
            validate_multidegree_hierarchy(waves(), data)

    def test_overlapping_siblings_are_rejected(self):
        data = groups()
        data[2]["start_wave_id"] = "MW2"
        with self.assertRaises(ValueError):
            validate_multidegree_hierarchy(waves(), data)

    def test_unknown_parent_is_rejected(self):
        data = groups()
        data[1]["parent_group_id"] = "MISSING"
        with self.assertRaises(ValueError):
            validate_multidegree_hierarchy(waves(), data)

    def test_duplicate_group_ids_are_rejected(self):
        data = groups()
        data[1]["group_id"] = "G0"
        with self.assertRaises(ValueError):
            validate_multidegree_hierarchy(waves(), data)

    def test_cycles_are_rejected(self):
        data = groups()
        data[0]["parent_group_id"] = "G1"
        with self.assertRaises(ValueError):
            validate_multidegree_hierarchy(waves(), data)

    def test_missing_degree_descriptor_is_rejected(self):
        data = groups()
        data[0]["degree"] = ""
        with self.assertRaises(ValueError):
            validate_multidegree_hierarchy(waves(), data)

    def test_empty_hierarchy_is_valid(self):
        result = validate_multidegree_hierarchy(waves(), [])
        self.assertEqual(result["group_count"], 0)


if __name__ == "__main__":
    unittest.main()
