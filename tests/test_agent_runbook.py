"""The runbook in AGENTS.md never has an agent run something that can cost money, and its table of what is free
agrees with what the CLI says can spend (`cli.SPENDS`, the list `marmalade schema` gives agents). So a command that
starts to cost money cannot stay in the runbook's free steps, and a new paid command cannot be left out of the table.
No network."""
try:
    import tidy  # noqa: F401  (the run's temporary folders are removed when it ends)
except ImportError:                     # run as tests.test_x from the top folder
    from tests import tidy  # noqa: F401
import re
import unittest
from pathlib import Path

from marmalade import cli, engines

try:
    from test_docs_examples import examples, words
except ImportError:
    from tests.test_docs_examples import examples, words

ROOT = Path(__file__).resolve().parent.parent
CODE = re.compile(r"`([^`]+)`")


def runbook(text):
    """The runbook part of AGENTS.md: from its heading to the next heading of the same level."""
    start = text.index("## The runbook")
    return text[start:text.index("\n## ", start + 1)]


def command_words(line):
    """The words of a `marmalade ...` line from its command on: the global options before it are skipped."""
    args = words(line)
    while args and args[0] in ("-C", "--dir", "--version", "-h"):
        args = args[2 if args[0] in ("-C", "--dir") else 1:]
    return args


def only_coding_agents(args):
    """Does `--engines` name coding agents alone? Those run on the person's own plan and bill nobody."""
    return "--engines" in args and all(e in engines.LOCAL for e in args[args.index("--engines") + 1].split(","))


def spends(line):
    """Can this `marmalade ...` line cost money when an agent runs it as written?"""
    args = command_words(line)
    command = args[0] if args else ""
    if command not in cli.SPENDS or "--dry-run" in args:
        return False
    if command == "init":
        return "--no-draft" not in args
    if command in ("scan", "run"):
        return not only_coding_agents(args)
    return True


def table(text):
    """The rows of "What is free and what is not" -> {first cell: [commands named in the second cell]}."""
    start = text.index("### What is free and what is not")
    rows = {}
    for line in text[start:].splitlines()[1:]:
        if line.startswith("#"):
            break
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) == 3 and cells[0] and not set(cells[0]) <= set("- "):
            rows[cells[0]] = CODE.findall(cells[1])
    return rows


class Runbook(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = runbook((ROOT / "AGENTS.md").read_text(encoding="utf-8"))

    def test_no_step_runs_a_command_that_costs_money(self):
        lines = [line for _, line in examples(self.text)]
        self.assertGreaterEqual(len(lines), 10, "the runbook lost its commands")
        self.assertEqual([line for line in lines if spends(line)], [])

    def test_the_first_look_is_the_only_step_that_asks_an_engine(self):
        asking = [line for _, line in examples(self.text) if command_words(line)[:1] in (["scan"], ["run"]) and "--dry-run" not in line]
        self.assertTrue(asking)
        for line in asking:
            self.assertIn("--sample 10", line)
            self.assertTrue(only_coding_agents(command_words(line)), line)
        self.assertLess(self.text.index("### 7."), self.text.index(asking[0]))

    def test_the_table_agrees_with_what_the_cli_says_can_spend(self):
        rows = table(self.text)
        self.assertEqual(len(rows), 3, rows)
        free, plan, money = rows.values()
        for shown in free:
            command = shown.split()[0]
            self.assertTrue(command not in cli.SPENDS or shown == "init --no-draft", f"`{shown}` is listed as free, and the CLI says it can spend")
        named = {shown.split()[0] for shown in plan + money}
        self.assertEqual(set(cli.SPENDS) - named, set(), "commands the CLI says can spend that the table leaves out")
        said = re.findall(r"[a-z]+", cli.SPENDS["agency"].split("only with")[0])
        tasks = {f"agency {task}" for task in said if task in cli.AGENCY_TASKS}
        self.assertTrue(tasks, "cli.SPENDS no longer names the agency tasks that can spend")
        both = {" ".join(shown.split()[:2]) for shown in plan + money}
        self.assertEqual(tasks - both, set(), "agency tasks the CLI says can spend that the table leaves out")

    def test_the_checker_knows_a_paid_line_from_a_free_one(self):
        for line in ("marmalade scan", "marmalade run --sample 10", "marmalade init --site yoursite.com", "marmalade volume",
                     "marmalade run --sample 10 --engines chatgpt,claude_code", "marmalade agency run --yes", "marmalade -C shop run",
                     'MARMALADE_CLAUDE_CODE_ARGS="--safe-mode" marmalade run --sample 10 --engines chatgpt'):
            self.assertTrue(spends(line), line)
        for line in ("marmalade audit yoursite.com", "marmalade init --site yoursite.com --no-draft", "marmalade scan --dry-run",
                     "marmalade run --sample 10 --engines claude_code --no-judge", "marmalade -C shop doctor"):
            self.assertFalse(spends(line), line)


if __name__ == "__main__":
    unittest.main()
