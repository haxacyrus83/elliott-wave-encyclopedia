import pathlib
import re
import tomllib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]

SECRET_PATTERNS = [
    re.compile(r"AIza" + r"[0-9A-Za-z_-]{20,}"),
    re.compile(r"ghp_" + r"[0-9A-Za-z]{20,}"),
    re.compile(r"github_pat_" + r"[0-9A-Za-z_]{20,}"),
    re.compile(r"-----BEGIN " + r"(?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
]
UNSAFE_CALL_PATTERNS = [
    re.compile(r"shell\s*=\s*True"),
    re.compile(r"\bpickle\.loads?\("),
    re.compile(r"\bmarshal\.loads?\("),
    re.compile(r"(?<![A-Za-z0-9_.])(?:eval|exec)\("),
]


class TestSecurityAndDependencyHygiene(unittest.TestCase):
    def test_no_hardcoded_secrets_across_code_notebooks_and_workflows(self):
        scan_dirs = [ROOT / "tools", ROOT / "notebooks", ROOT / ".github", ROOT / "rules"]
        files = [ROOT / "pyproject.toml"]
        for d in scan_dirs:
            if d.is_dir():
                files.extend(p for p in d.rglob("*") if p.is_file() and "__pycache__" not in p.parts)
        for path in files:
            raw = path.read_text(encoding="utf-8", errors="replace")
            for pat in SECRET_PATTERNS:
                self.assertIsNone(pat.search(raw), msg=f"Potential secret pattern in {path.relative_to(ROOT)}")

    def test_no_unsafe_shell_or_deserialization_in_tools(self):
        for py in sorted((ROOT / "tools").glob("*.py")):
            raw = py.read_text(encoding="utf-8")
            for pat in UNSAFE_CALL_PATTERNS:
                self.assertIsNone(pat.search(raw), msg=f"Unsafe pattern {pat.pattern} in {py.name}")

    def test_pyproject_toml_is_valid_and_has_zero_paid_required_deps(self):
        data = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
        self.assertEqual(data["project"]["dependencies"], [])
        self.assertIn("jsonschema>=4,<5", data["project"]["optional-dependencies"]["dev"])


if __name__ == "__main__":
    unittest.main()
