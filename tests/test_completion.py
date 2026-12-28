"""`marmalade completion`: the script for each shell holds every command and flag the parser has, the shells accept it,
and bash completes from it."""
try:
    import tidy  # noqa: F401
except ImportError:
    from tests import tidy  # noqa: F401
import argparse
import contextlib
import io
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from marmalade import cli, completion

NAMES = [name for _, commands in cli.COMMANDS for name, _, _ in commands]


def printed(*argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = cli.main(list(argv))
    return code, out.getvalue()


def commands():
    return next(a for a in cli.build_parser()._actions if isinstance(a, argparse._SubParsersAction)).choices


class Script(unittest.TestCase):
    def test_the_printed_script_is_built_from_the_parser(self):
        for shell in completion.SHELLS:
            code, out = printed("completion", shell)
            self.assertEqual(code, 0)
            self.assertEqual(out, completion.script(shell, cli.build_parser(), cli.SHORT), shell)

    def test_every_command_flag_and_choice_is_in_each_script(self):
        for shell in completion.SHELLS:
            out = printed("completion", shell)[1]
            for name, sp in commands().items():
                self.assertIn(name, out, (shell, name))
                for a in sp._actions:
                    for flag in a.option_strings:
                        long = flag.lstrip("-")
                        self.assertIn(f"-l {long}" if shell == "fish" and flag.startswith("--") else f"-s {long}" if shell == "fish" else flag, out, (shell, name, flag))
                    for c in a.choices or ():
                        self.assertIn(str(c), out, (shell, name, c))

    def test_a_new_command_and_flag_show_up(self):
        added = ("More", [("zebra", "stripes", [cli.F("--hoof", choices=["left", "right"], help="which one")])])
        with mock.patch.object(cli, "COMMANDS", [*cli.COMMANDS, added]):
            for shell in completion.SHELLS:
                out = printed("completion", shell)[1]
                self.assertTrue("zebra" in out and "hoof" in out and "left right" in out, shell)

    def test_an_unknown_shell_is_a_usage_mistake(self):
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as stop:
            cli.main(["completion", "tcsh"])
        self.assertEqual(stop.exception.code, 2)

    def test_it_needs_no_project(self):
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(printed("-C", folder, "completion", "bash")[0], 0)
            self.assertEqual(os.listdir(folder), [])


@unittest.skipIf(os.name == "nt", "the shells on a Windows machine differ too much to drive here")
class Shells(unittest.TestCase):
    def script(self, shell):
        path = Path(tempfile.mkdtemp()) / f"marmalade.{shell}"
        path.write_text(printed("completion", shell)[1], encoding="utf-8")
        return str(path)

    def test_each_shell_that_is_here_accepts_its_script(self):
        for shell in completion.SHELLS:
            with self.subTest(shell):
                if not shutil.which(shell):
                    self.skipTest(f"{shell} is not installed")
                done = subprocess.run([shell, "-n", self.script(shell)], capture_output=True, text=True, timeout=60)
                self.assertEqual((done.returncode, done.stderr), (0, ""))

    @unittest.skipUnless(shutil.which("bash"), "bash is not installed")
    def test_bash_completes_commands_flags_and_choices(self):
        path = self.script("bash")

        def complete(*words):
            run = 'source "$1"; shift; COMP_WORDS=("$@"); COMP_CWORD=$((${#COMP_WORDS[@]}-1)); _marmalade; printf "%s\\n" "${COMPREPLY[@]}"'
            done = subprocess.run(["bash", "--norc", "-c", run, "-", path, *words], capture_output=True, text=True, timeout=60)
            self.assertEqual((done.returncode, done.stderr), (0, ""))
            return done.stdout.split()

        self.assertEqual(complete("marmalade", "au"), ["audit"])
        self.assertEqual(complete("marmalade", ""), NAMES)
        self.assertEqual(complete("marmalade", "-C", "somewhere", "pic"), ["picks"])
        self.assertIn("--all", complete("marmalade", "audit", "--"))
        self.assertIn("--vs", complete("marmalade", "audit", "site.example", "--v"))
        self.assertEqual(complete("marmalade", "audit", "--training", ""), ["keep", "block", "allow"])
        self.assertEqual(complete("marmalade", "completion", "z"), ["zsh"])
        self.assertEqual(complete("marmalade", "audit", "--kit", ""), [])      # a folder: left to the shell
        self.assertIn("--json", complete("marmalade", "audit", "--vs", "--j"))


if __name__ == "__main__":
    unittest.main()
