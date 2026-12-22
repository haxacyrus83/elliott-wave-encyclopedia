import ast
import json
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
NOTEBOOKS = [ROOT / "notebooks" / "01_elliott_wave_research_training_lab.ipynb", ROOT / "notebooks" / "02_elliott_local_rag_agent_no_api.ipynb"]

class TestColabResearchNotebook(unittest.TestCase):
    def test_notebook_is_valid_nbformat_v4(self):
        for notebook in NOTEBOOKS:
            data = json.loads(notebook.read_text(encoding="utf-8"))
            self.assertEqual(data["nbformat"], 4)
            self.assertGreaterEqual(len(data["cells"]), 8)

    def test_code_cells_parse_as_python(self):
        for notebook in NOTEBOOKS:
            data = json.loads(notebook.read_text(encoding="utf-8"))
            for index, cell in enumerate(data["cells"]):
                if cell.get("cell_type") == "code":
                    ast.parse("".join(cell.get("source", [])), filename=f"{notebook.name}-cell-{index}")

    def test_notebook_does_not_embed_api_secrets(self):
        for notebook in NOTEBOOKS:
            raw = notebook.read_text(encoding="utf-8")
            self.assertNotIn("AIza", raw)
            self.assertNotIn("GEMINI_API_KEY =", raw)
            self.assertNotIn("OPENAI_API_KEY =", raw)

if __name__ == "__main__":
    unittest.main()
