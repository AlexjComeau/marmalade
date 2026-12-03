"""The release gates are wired up: one version everywhere, a verify script that runs, CI that covers every
supported Python, and lint settings that are present. Offline and fast; the linters themselves run in
scripts/verify.py, not here."""
import re
import subprocess
import sys
import tomllib
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import marmalade  # noqa: E402


def pyproject():
    return tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))


class ReleaseGates(unittest.TestCase):
    def test_pyproject_version_matches_the_package(self):
        self.assertEqual(pyproject()["project"]["version"], marmalade.__version__)

    def test_verify_script_imports_and_shows_help(self):
        p = subprocess.run([sys.executable, str(ROOT / "scripts" / "verify.py"), "--help"], capture_output=True, text=True, timeout=60)
        self.assertEqual(p.returncode, 0, p.stderr)
        for word in ("--only", "--no-lint"):
            self.assertIn(word, p.stdout)

    def test_the_checks_run_on_a_console_that_cannot_show_every_character(self):
        import os
        env = dict(os.environ, PYTHONIOENCODING="cp1252")                # what a piped Windows console used before Python 3.15
        p = subprocess.run([sys.executable, "-m", "marmalade.i18n"], cwd=ROOT, env=env, capture_output=True, timeout=60)
        self.assertEqual(p.returncode, 0, p.stderr[-400:])
        p = subprocess.run([sys.executable, str(ROOT / "scripts" / "verify.py"), "--only", "drift"], cwd=ROOT, env=env, capture_output=True, timeout=120)
        self.assertEqual(p.returncode, 0, (p.stdout + p.stderr)[-600:])
        self.assertIn(b"3 of 3 steps passed", p.stdout)

    def test_verify_script_pins_its_linters(self):
        text = (ROOT / "scripts" / "verify.py").read_text(encoding="utf-8")
        for name in ("RUFF_VERSION", "PYRIGHT_VERSION"):
            self.assertRegex(text, rf'(?m)^{name} = "\d+\.\d+\.\d+"', name)

    def test_ci_tests_every_python_in_the_classifiers(self):
        classifiers = pyproject()["project"]["classifiers"]
        versions = {m.group(1) for c in classifiers if (m := re.fullmatch(r"Programming Language :: Python :: (3\.\d+)", c))}
        self.assertTrue(versions)
        ci = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
        matrix = re.search(r"^\s*python:\s*\[([^\]]*)\]", ci, re.M)
        self.assertIsNotNone(matrix, "no python matrix in ci.yml")
        listed = set(re.findall(r"\d+\.\d+", matrix.group(1)))
        self.assertFalse(versions - listed, f"ci.yml does not test {sorted(versions - listed)}")

    def test_ci_has_lint_and_wheel_jobs(self):
        ci = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
        for job in ("lint", "wheel"):
            self.assertRegex(ci, rf"(?m)^  {job}:", job)

    def test_lint_settings_exist(self):
        tool = pyproject()["tool"]
        self.assertIn("ruff", tool)
        self.assertIn("pyright", tool)
        self.assertIn("F", tool["ruff"]["lint"]["select"])
        self.assertEqual(tool["pyright"]["include"], ["marmalade"])

    def test_no_runtime_dependencies(self):
        self.assertEqual(pyproject()["project"]["dependencies"], [])


if __name__ == "__main__":
    unittest.main()
