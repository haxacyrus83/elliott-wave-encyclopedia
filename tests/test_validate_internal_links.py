import tempfile
import unittest
from pathlib import Path
from tools.validate_internal_links import validate_tree

class TestInternalMarkdownLinks(unittest.TestCase):
    def test_valid_relative_link(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);(root/"a.md").write_text("[b](<b.md>)",encoding="utf-8");(root/"b.md").write_text("# B",encoding="utf-8")
            self.assertEqual(validate_tree(root),[])

    def test_missing_target_is_reported(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);(root/"a.md").write_text("[missing](missing.md)",encoding="utf-8")
            self.assertTrue(any("missing local target" in x for x in validate_tree(root)))

    def test_external_and_anchor_links_are_ignored(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);(root/"a.md").write_text("[web](https://example.com) [anchor](#part)",encoding="utf-8")
            self.assertEqual(validate_tree(root),[])

    def test_percent_encoded_spaces_resolve(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);(root/"A B.md").write_text("# B",encoding="utf-8");(root/"a.md").write_text("[b](A%20B.md)",encoding="utf-8")
            self.assertEqual(validate_tree(root),[])

    def test_link_cannot_escape_repository(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);outside=root.parent/"outside-test-file.md";outside.write_text("# outside",encoding="utf-8")
            (root/"a.md").write_text("[outside](../outside-test-file.md)",encoding="utf-8")
            self.assertTrue(any("escapes repository" in x for x in validate_tree(root)))
            outside.unlink()

if __name__=="__main__": unittest.main()
