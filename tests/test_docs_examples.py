"""Every `marmalade ...` example in the READMEs, AGENTS.md, CONTRIBUTING.md, docs/ and the answer pages in pages/ parses
with the real argument parser, so a reader who copies one is never told the command or a flag does not exist. Parse
only: no command runs. No network.

An example is a command line inside a fenced code block, or an inline code span (single backticks, outside the blocks)
that starts with `marmalade `. A fenced line counts when, after any leading `NAME=value` words (the value may be
quoted), its first word is `marmalade`; a line ending in a backslash is joined to the next one. A span wrapped over two
lines is joined with a space, and one ending in a backslash is left out. In both, a `# comment` is dropped, and only the
words after `marmalade` and before the first shell operator (| && ; > <) are parsed.

The skip rule: an example is left out when an argument holds `...` (or the one-character ellipsis), or is a placeholder.
An argument is a placeholder only when the whole of it is one: after dropping a trailing file extension (a dot and 1 to 5
lower-case letters or digits) it holds only capital letters, digits, spaces and - _ /, with at least one run of two
capitals, as in ID, SITE, THEIR-DOMAIN, BUILD-FOLDER, "THEIR AGENCY" or FILE.csv. "Northwind CRM", GPTBot and
yoursite.com are not. A word the parser lists as a choice for an option is a real value and never counts.

A bare mention of a command is not an example to copy, so an inline span that holds `[` (usage notation) is left out, and
one whose only fault is a missing value is not broken. Unknown commands, unknown flags and invalid choices still fail,
and a fenced line must parse whole."""
try:
    import tidy  # noqa: F401  (the run's temporary folders are removed when it ends)
except ImportError:                     # run as tests.test_x from the top folder
    from tests import tidy  # noqa: F401
import argparse
import contextlib
import io
import re
import shlex
import unittest
from pathlib import Path

from marmalade import cli

ROOT = Path(__file__).resolve().parent.parent
FENCE = re.compile(r"\s*(`{3,}|~{3,})")
SPAN = re.compile(r"(?<!`)(`+)(?!`)((?:(?!\n[ \t]*\n).)+?)(?<!`)\1(?!`)", re.S)
COMMAND = re.compile(r"""(?:[A-Za-z_]\w*=(?:"(?:\\.|[^"\\])*"|'[^']*'|[^\s"'])*\s+)*marmalade(?!\S)""")
EXTENSION = re.compile(r"\.[a-z0-9]{1,5}$")
PLACEHOLDER = re.compile(r"[A-Z0-9 _/-]*[A-Z]{2}[A-Z0-9 _/-]*")
MISSING = re.compile(r"the following arguments are required|expected (one|at least one) argument")


def parsers(parser):
    """`parser` and every sub-command's parser."""
    yield parser
    for action in parser._actions:
        if isinstance(action, argparse._SubParsersAction):
            for sub in action.choices.values():
                yield from parsers(sub)


CHOICES = {str(c) for p in parsers(cli.build_parser()) for a in p._actions for c in a.choices or ()}


def split(text):
    """Markdown `text` -> (its lines inside fenced blocks as [(line number, line, block)], the rest of the text with those
    lines and the fences left empty, so that line numbers hold)."""
    inside, outside, fence, block = [], [], "", 0
    for number, line in enumerate(text.splitlines(), 1):
        mark = FENCE.match(line)
        if mark and (not fence or (mark[1].startswith(fence) and not line[mark.end():].strip())):
            fence, block = "" if fence else mark[1], block + 1
            outside.append("")
            continue
        if fence:
            inside.append((number, line, block))
        outside.append("" if fence else line)
    return inside, "\n".join(outside)


def examples(text):
    """The command lines in the fenced blocks of Markdown `text` -> [(line number, line)], continuations joined."""
    found, open_line = [], None
    for number, line, block in split(text)[0]:
        if open_line and open_line[2] == block:
            start, line = open_line[0], open_line[1] + " " + line.strip()
        elif COMMAND.match(line.strip()):
            start, line = number, line.strip()
        else:
            continue
        if line.endswith("\\"):
            open_line = (start, line[:-1].rstrip(), block)
        else:
            open_line = None
            found.append((start, line))
    return found


def inline(text):
    """The inline code spans of Markdown `text` that start with `marmalade ` -> [(line number, command)]."""
    prose, found = split(text)[1], []
    for match in SPAN.finditer(prose):
        line = re.sub(r"[ \t]*\n[ \t>]*", " ", match[2]).strip()
        if len(match[1]) == 1 and line.startswith("marmalade ") and "[" not in line and not line.endswith("\\"):
            found.append((prose.count("\n", 0, match.start()) + 1, line))
    return found


def words(line):
    """The words `marmalade` would receive from shell `line`: no comment, nothing from the first operator on."""
    lexer = shlex.shlex(line[COMMAND.match(line).end():], posix=True, punctuation_chars=True)
    lexer.whitespace_split = True
    out = []
    for word in lexer:
        if word and set(word) <= set("();<>|&"):
            if word[0] in "<>&" and out and out[-1] in ("1", "2"):          # the 2 of `2>&1`
                out.pop()
            break
        out.append(word)
    return out


def is_placeholder(line):
    """True when `line` cannot be run as written (the skip rule at the top of this file)."""
    try:
        args = words(line)
    except ValueError:                  # an unclosed quote is a broken example, for the parser test to report
        return False
    return any("..." in w or "\u2026" in w or (w not in CHOICES and PLACEHOLDER.fullmatch(EXTENSION.sub("", w)))
               for w in args)


def parse_error(line):
    """What argparse says is wrong with `line`, or None when it parses."""
    said = io.StringIO()
    try:
        with contextlib.redirect_stderr(said), contextlib.redirect_stdout(io.StringIO()):
            cli.build_parser().parse_args(words(line))
    except ValueError as e:
        return str(e)
    except SystemExit as e:
        if e.code:                      # --help and --version leave with 0
            lines = re.sub(r"\x1b\[[0-9;]*m", "", said.getvalue()).strip().splitlines()
            return lines[-1] if lines else f"exit {e.code}"
    return None


def unknown_flags(args):
    """The flags in `args` that neither `marmalade` nor the command they name takes."""
    parser = cli.build_parser()
    flags = set(parser._option_string_actions)
    for word in args:
        for action in parser._actions:
            if isinstance(action, argparse._SubParsersAction) and word in action.choices:
                parser = action.choices[word]
                flags |= set(parser._option_string_actions)
    return [w for w in args if w.startswith("-") and w.split("=")[0] not in flags]


def inline_error(line):
    """`parse_error` for an inline span, where a missing value is forgiven. argparse stops at that complaint, so the
    flags are then checked here."""
    error = parse_error(line)
    if not error or not MISSING.search(error):
        return error
    unknown = unknown_flags(words(line))
    return f"unknown flags: {' '.join(unknown)}" if unknown else None


class DocsExamples(unittest.TestCase):
    def test_every_example_parses(self):
        files = (sorted(ROOT.glob("README*.md")) + [ROOT / "AGENTS.md", ROOT / "CONTRIBUTING.md"]
                 + sorted((ROOT / "docs").glob("*.md")) + sorted((ROOT / "pages").glob("*.md")))
        parsed, broken = {"fenced": 0, "inline": 0}, []
        for path in files:
            text = path.read_text(encoding="utf-8")
            for kind, find, check in (("fenced", examples, parse_error), ("inline", inline, inline_error)):
                for number, line in find(text):
                    if is_placeholder(line):
                        continue
                    parsed[kind] += 1
                    error = check(line)
                    if error:
                        broken.append(f"{path.relative_to(ROOT)}:{number} ({kind}): {line}\n    {error}")
        self.assertGreaterEqual(parsed["fenced"], 90, "the collector found too few fenced examples to mean anything")
        self.assertGreaterEqual(parsed["inline"], 400, "the collector found too few inline examples to mean anything")
        self.assertEqual(broken, [], "examples that do not parse:\n" + "\n".join(broken))


class Extractor(unittest.TestCase):
    PAGE = "\n".join(["marmalade outside", "", "```bash", "marmalade scan   # a comment", "  marmalade check draft.md \\",
                      "      --for ID", "marmalade export | head -5", "echo marmalade no", "```", "marmalade after"])
    SET = 'MARMALADE_CLAUDE_CODE_ARGS="--safe-mode --x" A=1 marmalade run --sample 10'
    PROSE = "\n".join(["Run `marmalade next`, or `marmalade", "brief ID`. Not `marmalade.toml`, ``marmalade no`` or `marmalade a \\`.",
                       "", "```", "`marmalade fenced`", "```", "Then `marmalade demo`."])

    def test_only_fenced_lines_with_continuations_joined(self):
        self.assertEqual(examples(self.PAGE), [(4, "marmalade scan   # a comment"), (5, "marmalade check draft.md --for ID"),
                                               (7, "marmalade export | head -5")])

    def test_variables_set_before_the_command(self):
        self.assertEqual(examples(f"```\n{self.SET}\nA=1 echo marmalade no\n```"), [(2, self.SET)])
        self.assertEqual(words(self.SET), ["run", "--sample", "10"])

    def test_inline_spans_outside_the_blocks(self):
        self.assertEqual(inline(self.PROSE), [(1, "marmalade next"), (1, "marmalade brief ID"), (7, "marmalade demo")])

    def test_words_stop_at_comments_and_operators(self):
        self.assertEqual(words("marmalade scan   # a comment"), ["scan"])
        self.assertEqual(words("marmalade export | head -5"), ["export"])
        for tail in ("&& open x", "; ls", "> out.txt", "2>&1", "2> errors.txt"):
            self.assertEqual(words(f'marmalade agency setup "A | B" {tail}'), ["agency", "setup", "A | B"], tail)

    def test_the_skip_rule(self):
        for line in ("marmalade brief ID", "marmalade start THEIR-DOMAIN", 'marmalade agency setup "THEIR AGENCY"',
                     "marmalade twins --from BUILD-FOLDER", "marmalade paste --import FILE.csv", "marmalade add-prompt ...", "marmalade brief \u2026"):
            self.assertTrue(is_placeholder(line), line)
        for line in ("marmalade twins yoursite.com --check   # as GPTBot", "marmalade agency prospects \"dentist\" --city Austin",
                     'marmalade add-competitor "Northwind CRM" --domain northwind.example'):
            self.assertFalse(is_placeholder(line), line)

    def test_a_bare_mention_is_not_a_broken_example(self):
        for line in ("marmalade add-competitor", "marmalade init --site", "marmalade suggest --from"):
            self.assertIsNone(inline_error(line), line)
            self.assertIsNotNone(parse_error(line), line)
        for line in ("marmalade add-competitor --nope", "marmalade init --nope --site", "marmalade scna", "marmalade agency nope"):
            self.assertIsNotNone(inline_error(line), line)
        self.assertEqual(inline("Usage: `marmalade demo [--nope]`."), [])

    def test_a_broken_example_says_why(self):
        self.assertIsNone(parse_error("marmalade demo --open"))
        self.assertIsNone(parse_error("marmalade --version"))
        self.assertIn("--nope", parse_error("marmalade demo --nope"))
        self.assertIn("no command `scna`", parse_error("marmalade scna"))
        self.assertIn("quotation", parse_error('marmalade agency setup "Bright'))


if __name__ == "__main__":
    unittest.main()
