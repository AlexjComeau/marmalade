"""Each translated README shows every command README.md shows, so a reader of a translation hears of the same tools.
A command counts when it is written `marmalade <command>` in a code block or in inline code; the names come from the
argument parser, so prose never counts. Agency Mode's tasks count as two words, `agency setup`. No network."""
try:
    import tidy  # noqa: F401  (the run's temporary folders are removed when it ends)
except ImportError:                     # run as tests.test_x from the top folder
    from tests import tidy  # noqa: F401
import argparse
import re
import unittest
from pathlib import Path

from marmalade import cli

ROOT = Path(__file__).resolve().parent.parent
TRANSLATIONS = ("de", "es", "fr", "ja", "pt-BR", "zh-CN")
NAMES = set(next(a for a in cli.build_parser()._actions if isinstance(a, argparse._SubParsersAction)).choices)
CODE = re.compile(r"^[ \t]*(`{3,}|~{3,})[^\n]*\n(.*?)^[ \t]*\1[ \t]*$|(`+)((?:(?!\n[ \t]*\n).)+?)(?<!`)\3(?!`)", re.M | re.S)
SHOWN = re.compile(r"(?<![\w/.-])marmalade[ \t\n]+([a-z][a-z-]*)(?:[ \t\n]+([a-z]+))?")


def commands(text):
    """The commands Markdown `text` shows in code -> {"scan", "agency", "agency setup", ...}."""
    found = set()
    for match in CODE.finditer(text):
        for name, task in SHOWN.findall(match[2] or match[4] or ""):
            if name not in NAMES:
                continue
            found.add(name)
            if name == "agency" and task in cli.AGENCY_TASKS:
                found.add(f"{name} {task}")
    return found


class ReadmeTranslations(unittest.TestCase):
    def test_each_translation_shows_every_command_the_readme_shows(self):
        english = commands((ROOT / "README.md").read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(english), 20, "the extractor found too few commands to mean anything")
        lacking = []
        for lang in TRANSLATIONS:
            path = ROOT / f"README.{lang}.md"
            missing = sorted(english - commands(path.read_text(encoding="utf-8")))
            if missing:
                lacking.append(f"{path.name} lacks: {', '.join(missing)}")
        self.assertEqual(lacking, [], "\n" + "\n".join(lacking))

    def test_the_extractor_reads_code_and_not_prose(self):
        page = "\n".join(["marmalade scan in prose, and marmalade is free.", "", "```bash", "marmalade demo --open   # marmalade is here",
                          "marmalade agency setup", "```", "", "Run `marmalade next`, or `marmalade",
                          "brief ID`. Not `marmalade.toml` or ``marmalade nothing``."])
        self.assertEqual(commands(page), {"demo", "agency", "agency setup", "next", "brief"})


if __name__ == "__main__":
    unittest.main()
