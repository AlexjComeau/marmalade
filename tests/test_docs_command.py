"""`marmalade docs` prints the guides that ship with the installed version: every listed topic can be read, the runbook
is AGENTS.md, each print names the version, and the copy inside the package stays identical to AGENTS.md."""
try:
    import tidy  # noqa: F401  (the run's temporary folders are removed when it ends)
except ImportError:
    from tests import tidy  # noqa: F401
import contextlib
import io
import json
import re
import shutil
import tempfile
import tomllib
import unittest
from pathlib import Path

from marmalade import __version__, cli, manual, mcp

ROOT = Path(__file__).resolve().parent.parent


def run(*argv):
    """-> (exit status or the message a command stopped with, what it printed)."""
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
        try:
            code = cli.main(list(argv))
        except SystemExit as e:
            code = e.code
    return code, out.getvalue()


class Docs(unittest.TestCase):
    def setUp(self):
        self.empty = tempfile.mkdtemp()                 # no project here: the command needs none

    def docs(self, *argv):
        return run("-C", self.empty, "docs", *argv)

    def test_the_list_holds_every_guide_and_the_runbook_with_its_heading(self):
        code, out = self.docs()
        self.assertEqual(code, 0)
        self.assertEqual(out.splitlines()[0], f"These docs are for Marmalade {__version__}, the version you are running.")
        data = json.loads(self.docs("--json")[1])
        self.assertEqual(data["version"], __version__)
        names = [t["topic"] for t in data["topics"]]
        self.assertEqual(names[0], "runbook")
        self.assertEqual(set(names[1:]), {p.stem for p in (ROOT / "docs").glob("*.md")} - {"pypi", "README"})
        self.assertIn({"topic": "audit", "title": "The site audit and the AI-readiness score"}, data["topics"])
        self.assertEqual([p.name for p in Path(self.empty).iterdir()], [])

    def test_every_listed_topic_can_be_read(self):
        for t in manual.topics():
            with self.subTest(topic=t["topic"]):
                code, out = self.docs(t["topic"])
                self.assertEqual(code, 0)
                self.assertIn(t["title"], out)
                self.assertIn(__version__, out.splitlines()[0])

    def test_one_topic_is_the_files_own_markdown_under_the_version_line(self):
        code, out = self.docs("Audit.md")
        self.assertEqual(code, 0)
        self.assertEqual(out, manual.version_line() + "\n\n" + (ROOT / "docs" / "audit.md").read_text(encoding="utf-8").rstrip() + "\n")
        data = json.loads(self.docs("audit", "--json")[1])
        self.assertEqual(sorted(data), ["text", "title", "topic", "version"])
        self.assertEqual((data["topic"], data["version"]), ("audit", __version__))

    def test_the_runbook_and_agents_both_print_agents_md(self):
        text = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
        for name in ("runbook", "agents", "AGENTS"):
            code, out = self.docs(name)
            self.assertEqual(code, 0, name)
            self.assertIn(text.rstrip(), out)

    def test_search_names_the_topic_and_the_first_matching_line(self):
        data = json.loads(self.docs("--search", "Robots.TXT", "--json")[1])
        self.assertEqual(sorted(data), ["matches", "search", "version"])
        audit = next(m for m in data["matches"] if m["topic"] == "audit")
        lines = (ROOT / "docs" / "audit.md").read_text(encoding="utf-8").splitlines()
        self.assertEqual(audit["text"], lines[audit["line"] - 1].strip())
        self.assertFalse([n for n in lines[:audit["line"] - 1] if "robots.txt" in n.lower()])
        self.assertEqual(audit["count"], sum("robots.txt" in n.lower() for n in lines))
        code, out = self.docs("--search", "robots.txt")
        self.assertEqual(code, 0)
        self.assertIn(f"line {audit['line']}:", out)
        self.assertIn(__version__, out.splitlines()[0])
        first = json.loads(self.docs("--search", "notes for ai", "--json")[1])["matches"][0]      # written "Notes for AI" in the file
        self.assertEqual((first["topic"], first["text"]), ("runbook", "# Notes for AI agents"))
        code, out = self.docs("--search", "zzznothingholdsthis")
        self.assertEqual(code, 0)
        self.assertIn("No topic holds", out)

    def test_an_unknown_topic_names_the_closest_and_fails(self):
        code, out = self.docs("audti")
        self.assertIsInstance(code, str)                # a SystemExit with words: the shell reads status 1
        self.assertIn("audit", code)
        self.assertEqual(out, "")
        self.assertIsInstance(self.docs("audit", "--search", "x")[0], str)
        self.assertIsInstance(self.docs("--search", "  ")[0], str)

    def test_the_copy_in_the_package_is_agents_md(self):
        self.assertEqual((ROOT / "marmalade" / "runbook.md").read_bytes(), (ROOT / "AGENTS.md").read_bytes(),
                         "AGENTS.md changed. Copy it: python3 -c 'from marmalade import manual; manual.write_runbook()'")

    def test_an_installed_copy_reads_its_own_docs_and_runbook(self):
        package = Path(tempfile.mkdtemp()) / "site-packages" / "marmalade"
        (package / "docs").mkdir(parents=True)
        (package / "docs" / "audit.md").write_text("# Audit, installed\n", encoding="utf-8")
        shutil.copy(ROOT / "marmalade" / "runbook.md", package / "runbook.md")
        (package.parent / "docs").mkdir()               # another package's folder of the same name is not ours
        (package.parent / "docs" / "other.md").write_text("# Not ours\n", encoding="utf-8")
        self.assertIsNone(manual.checkout(package))
        self.assertEqual(manual.files(package), {"runbook": package / "runbook.md", "audit": package / "docs" / "audit.md"})

    def test_the_pypi_page_and_the_index_are_not_guides(self):
        self.assertTrue((ROOT / "docs" / "pypi.md").is_file() and (ROOT / "docs" / "README.md").is_file())
        for name in ("pypi", "README", "readme"):
            self.assertIsInstance(self.docs(name)[0], str, name)
        found = {m["topic"] for m in json.loads(self.docs("--search", "marmalade", "--json")[1])["matches"]}
        self.assertFalse(found & {"pypi", "README"})

    def test_the_wheel_is_told_to_carry_the_guides(self):
        text = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
        self.assertIn('"marmalade.docs" = "docs"', text)
        self.assertIn('"marmalade.docs" = ["*.md"]', text)
        self.assertIn('"runbook.md"', text)
        self.assertIn("marmalade.docs", tomllib.loads(text)["tool"]["setuptools"]["packages"])

    def test_the_agent_guide_names_every_tool_of_a_project_and_of_an_agency(self):
        text = (ROOT / "docs" / "agent.md").read_text(encoding="utf-8")
        rows = [line.split("|")[1] for line in text.splitlines() if line.startswith("| `")]      # the first column of each table
        named = {name for cell in rows for name in re.findall(r"`([a-z_]+)`", cell)}
        self.assertEqual(sorted({*mcp.TOOLS, *mcp.AGENCY_TOOLS} - named), [])


if __name__ == "__main__":
    unittest.main()
