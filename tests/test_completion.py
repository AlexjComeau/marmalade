"""`marmalade completion`: the script for each shell holds every command and flag the parser has, the shells accept it,
bash completes from it, and nothing in a help text or a choice can run when the script is loaded or Tab is pressed."""
try:
    import tidy  # noqa: F401
except ImportError:
    from tests import tidy  # noqa: F401
import argparse
import contextlib
import io
import os
import shlex
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from marmalade import cli, completion

NAMES = [name for _, commands in cli.COMMANDS for name, _, _ in commands]
# A help text and a choice with everything a shell acts on. Each `touch` would leave a file behind if it ever ran.
HELP = "it's `touch RAN1` and $(touch RAN2) with \"quotes\"\nand a second line"
CHOICE = "a`touch RAN3`$(touch RAN4)'\"\nb"
ONE_LINE = "It's `touch RAN1` and $(touch RAN2) with \"quotes\" and a second line."        # as a description: a sentence on one line
RAN = ("RAN1", "RAN2", "RAN3", "RAN4")
ODD = ("More", [("zebra", HELP, [cli.F("--hoof", choices=[CHOICE, "left"], help=HELP), cli.F("gait", choices=[CHOICE, "trot"], help=HELP)])])


def odd(shell):
    """The script with one more command whose help and choices try to run something."""
    with mock.patch.object(cli, "COMMANDS", [*cli.COMMANDS, ODD]):
        return printed("completion", shell)[1]


def after(words, mark, skip=0):
    """The word that follows `mark` in a list of words, `skip` words on."""
    return words[words.index(mark) + 1 + skip]


def fish_string(text, at=0):
    """Read one single-quoted fish string that starts at `at` -> (what it holds, where it ends). Between single quotes
    fish expands nothing, and a backslash escapes only a quote or another backslash."""
    assert text[at] == "'", text[at:at + 20]
    out, i = [], at + 1
    while text[i] != "'":
        if text[i] == "\\" and text[i + 1] in "'\\":
            i += 1
        out.append(text[i])
        i += 1
    return "".join(out), i + 1


def fish_words(text):
    """The words of a `-a` value as fish reads them when Tab is pressed: split at spaces, quotes honoured."""
    out, i = [], 0
    while i < len(text):
        if text[i] == "'":
            word, i = fish_string(text, i)
            out.append(word)
        elif text[i] == " ":
            i += 1
        else:
            end = text.find(" ", i) % (len(text) + 1)
            out.append(text[i:end])
            i = end
    return out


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


class Quoted(unittest.TestCase):
    """What the scripts say, read as each shell reads it. No shell is needed, so these run on every machine."""

    def test_bash_carries_no_help_and_quotes_a_choice_twice(self):
        script = odd("bash")
        for text in ("RAN1", "RAN2", "second line"):
            self.assertNotIn(text, script)
        words = shlex.split(script)                                 # the script as bash splits it into words
        flag, argument = (w for w in words if "RAN3" in w)          # the two lists `compgen -W` is handed, which it splits and expands once more
        self.assertEqual((after(words, "--hoof)", 2), argument[:6]), (flag, "words="))
        self.assertEqual((shlex.split(flag), shlex.split(argument[6:])), ([CHOICE, "left"], [CHOICE, "trot"]))
        self.assertEqual(script.splitlines()[-1], "complete -o default -F _marmalade marmalade")

    def test_zsh_quotes_every_description_and_choice(self):
        script = odd("zsh")
        words = shlex.split(script)                                 # zsh reads these quotes as any shell does
        self.assertEqual([w for w in words if "RAN1" in w], [f"zebra:{ONE_LINE})"])     # the last of the list, so its bracket closes behind it
        self.assertEqual([w for w in words if "RAN3" in w], [CHOICE] * 2)
        self.assertEqual(after(words, "--hoof)", 2), CHOICE)
        self.assertEqual(script.splitlines()[0], "#compdef marmalade")
        self.assertEqual(script.splitlines()[-1], 'if [[ ${funcstack[1]} == _marmalade ]]; then _marmalade "$@"; else compdef _marmalade marmalade; fi')

    def test_zsh_keeps_a_help_text_that_names_a_command_from_running(self):
        script = printed("completion", "zsh")[1]
        described = [w for w in shlex.split(script) if w.startswith("scan:")]
        self.assertEqual(len(described), 1)
        for line in script.splitlines():
            if "subcommands=(" in line:
                self.assertNotIn('"', line.replace("'\"'\"'", ""))    # no double quotes, where a backtick or $( ) would run
        self.assertIn("`", script)                                  # the table does hold help with a command in backticks

    def test_fish_quotes_every_description_and_choice(self):
        script = odd("fish")
        described = [line for line in script.split("\ncomplete ") if "RAN1" in line]
        self.assertEqual(len(described), 2)                         # the command and its flag: an argument has no description
        for line, said in zip(described, (ONE_LINE, " ".join(HELP.split()))):
            self.assertEqual(fish_string(line, line.index(" -d ") + 4), (said, len(line)))
        values = [line[line.index(" -a ") + 4:] for line in script.split("\ncomplete ") if "RAN3" in line]
        self.assertEqual(len(values), 2)
        for value, last in zip(values, ("left", "trot")):
            inner, end = fish_string(value)                         # what fish keeps for the Tab key, which it reads as a list of arguments
            self.assertEqual(fish_words(inner), [CHOICE, last])
            self.assertEqual(value[end:].split(" -d ")[0].strip(), "")      # the value ends where its quote does
        self.assertIn("-a 'bash zsh fish'", script)                  # plain choices read as they always did

    def test_the_plain_scripts_did_not_change_shape(self):
        bash, zsh, fish = (printed("completion", shell)[1] for shell in completion.SHELLS)
        self.assertIn("""--training) COMPREPLY=($(compgen -W 'keep block allow' -- "$cur")); return ;;""", bash)
        self.assertIn("--training) compadd -- keep block allow; return ;;", zsh)
        self.assertIn("-l training -x -a 'keep block allow' -d ", fish)


@unittest.skipIf(os.name == "nt", "the shells on a Windows machine differ too much to drive here")
class Shells(unittest.TestCase):
    def script(self, shell, text=None, name=None):
        path = Path(tempfile.mkdtemp()) / (name or f"marmalade.{shell}")
        path.write_text(printed("completion", shell)[1] if text is None else text, encoding="utf-8")
        return str(path)

    def run_in(self, shell, code, *args):
        """Run `code` in `shell` from an empty folder with an empty home -> (what it printed, the files it left)."""
        folder = tempfile.mkdtemp()
        env = {**os.environ, "HOME": folder, "ZDOTDIR": folder}
        done = subprocess.run([shell, *(["--norc"] if shell == "bash" else ["-f"]), "-c", code, "-", *args], cwd=folder, env=env,
                              capture_output=True, text=True, timeout=60)
        return done, sorted(os.listdir(folder))

    @unittest.skipUnless(shutil.which("bash"), "bash is not installed")
    def test_bash_loads_and_completes_without_running_what_a_help_or_a_choice_holds(self):
        path = self.script("bash", odd("bash"))
        run = 'source "$1"; shift; COMP_WORDS=("$@"); COMP_CWORD=$((${#COMP_WORDS[@]}-1)); _marmalade; printf "%s\\n" "${COMPREPLY[@]}"'
        for words, last in ((("marmalade", "zebra", "--hoof", ""), "left"), (("marmalade", "zebra", ""), "trot")):
            done, left = self.run_in("bash", run, path, *words)
            self.assertEqual((done.returncode, done.stderr, left), (0, "", []), words)
            self.assertEqual("".join(done.stdout.split()), "".join((CHOICE + last).split()))
        done, left = self.run_in("bash", run, path, "marmalade", "ze")
        self.assertEqual((done.stdout.split(), left), (["zebra"], []))

    @unittest.skipUnless(shutil.which("zsh"), "zsh is not installed")
    def test_zsh_loads_and_completes_without_running_what_a_help_or_a_choice_holds(self):
        path = self.script("zsh", odd("zsh"))
        # compadd and _describe are zsh's own, and only work while Tab is being handled: stand-ins print what they are given
        run = ('compdef() { print -r -- "registered: $*" }; compadd() { shift; print -rl -- "$@" }; _describe() { print -rl -- "${(@P)2}" }; _files() { : }; '
               'source "$1"; shift; words=("$@"); CURRENT=$#words; PREFIX=${words[CURRENT]}; _marmalade')
        for words, last in ((("marmalade", "zebra", "--hoof", ""), "left"), (("marmalade", "zebra", ""), "trot")):
            done, left = self.run_in("zsh", run, path, *words)
            self.assertEqual((done.returncode, done.stderr, left), (0, "", []), words)
            self.assertEqual(done.stdout, f"registered: _marmalade marmalade\n{CHOICE}\n{last}\n")
        done, left = self.run_in("zsh", run, path, "marmalade", "")
        self.assertEqual((done.returncode, done.stderr, left), (0, "", []))
        self.assertIn(f"zebra:{ONE_LINE}", done.stdout.splitlines())
        self.assertFalse(set(RAN) & set(left))

    @unittest.skipUnless(shutil.which("zsh"), "zsh is not installed")
    def test_zsh_registers_when_sourced_and_when_found_on_fpath(self):
        ready = "autoload -Uz compinit && compinit -D -u 2>/dev/null || exit 77; "
        sourced, _ = self.run_in("zsh", ready + 'source "$1"; print -r -- "$_comps[marmalade]"', self.script("zsh"))
        if sourced.returncode == 77:
            self.skipTest("this zsh has no compinit")
        self.assertEqual((sourced.returncode, sourced.stdout, sourced.stderr), (0, "_marmalade\n", ""))
        found, _ = self.run_in("zsh", 'fpath=("$1" $fpath); ' + ready + 'print -r -- "$_comps[marmalade]"', str(Path(self.script("zsh", name="_marmalade")).parent))
        self.assertEqual((found.returncode, found.stdout, found.stderr), (0, "_marmalade\n", ""))

    @unittest.skipUnless(shutil.which("bash"), "bash is not installed")
    def test_bash_registers_and_keeps_file_completion_for_everything_else(self):
        done, _ = self.run_in("bash", 'source "$1"; complete -p marmalade', self.script("bash"))
        self.assertEqual((done.returncode, done.stdout, done.stderr), (0, "complete -o default -F _marmalade marmalade\n", ""))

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
