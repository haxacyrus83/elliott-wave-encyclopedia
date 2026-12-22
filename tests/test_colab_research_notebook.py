import ast
import json
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
NOTEBOOKS = [
    ROOT / "notebooks" / "01_elliott_wave_research_training_lab.ipynb",
    ROOT / "notebooks" / "02_elliott_local_rag_agent_no_api.ipynb",
    ROOT / "notebooks" / "03_elliott_gemini_rag_hybrid_agent.ipynb",
]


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
                    source = "".join(cell.get("source", []))
                    self.assertFalse(
                        re.search(r"(?m)^\s*[%!]", source),
                        msg=f"Notebook magic is not plain Python: {notebook.name}, cell {index}",
                    )
                    ast.parse(source, filename=f"{notebook.name}-cell-{index}")

    def test_notebooks_do_not_embed_api_secrets(self):
        for notebook in NOTEBOOKS:
            raw = notebook.read_text(encoding="utf-8")
            self.assertNotRegex(raw, r"AIza[0-9A-Za-z_-]{20,}")
            self.assertNotRegex(
                raw,
                r"""(?m)^\s*[A-Z0-9_]*(?:API_KEY|ACCESS_TOKEN)\s*=\s*['"][^'"]{12,}['"]""",
            )

    def test_no_api_notebook_has_no_gemini_backend(self):
        raw = (ROOT / "notebooks" / "02_elliott_local_rag_agent_no_api.ipynb").read_text(encoding="utf-8")
        self.assertNotIn("google-genai", raw)
        self.assertNotIn("GEMINI_API_KEY", raw)
        self.assertNotIn("gemini_client", raw)


if __name__ == "__main__":
    unittest.main()
