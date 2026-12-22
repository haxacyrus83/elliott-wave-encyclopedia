import ast
import json
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
NOTEBOOK = ROOT / "notebooks" / "01_elliott_wave_research_training_lab.ipynb"

class TestColabResearchNotebook(unittest.TestCase):
    def test_notebook_is_valid_nbformat_v4(self):
        data = json.loads(NOTEBOOK.read_text(encoding="utf-8"))
        self.assertEqual(data["nbformat"], 4)
        self.assertGreaterEqual(len(data["cells"]), 8)

    def test_code_cells_parse_as_python(self):
        data = json.loads(NOTEBOOK.read_text(encoding="utf-8"))
        for index, cell in enumerate(data["cells"]):
            if cell.get("cell_type") == "code":
                ast.parse("".join(cell.get("source", [])), filename=f"notebook-cell-{index}")

    def test_notebook_does_not_embed_api_secrets(self):
        raw = NOTEBOOK.read_text(encoding="utf-8")
        self.assertNotIn("AIza", raw)
        self.assertNotIn("GEMINI_API_KEY =", raw)
        self.assertNotIn("OPENAI_API_KEY =", raw)

if __name__ == "__main__":
    unittest.main()
