"""`marmalade start`: the guided setup. At a terminal it asks before each paid call; run by an agent or
a script it spends nothing and prints the next command. No network, no spend: every call out is stubbed."""
try:
    import tidy  # noqa: F401  (the run's temporary folders are removed when it ends)
except ImportError:                     # run as tests.test_x from the top folder
    from tests import tidy  # noqa: F401
import contextlib
import io
import json
import os
import stat
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from marmalade import build, cli, config, draft, engines, research, scan

draft._real_draft = draft.draft            # the real ones, for the tests that run them with a stubbed command under them
scan._real_run = scan.run

SITE = {"domain": "acmedesk.example", "name": "Acmedesk", "description": "Help desk software for small teams", "ok": True}
DRAFTED = {"description": "Help desk software for small teams.",
           "rivals": [config.Brand("Harborline", "harborline.example"), config.Brand("Pipewell", "pipewell.example")],
           "audiences": ["support leads"],
           "prompts": [{"text": f"best help desk for a team of {n} people", "topic": ["Size", "Price", "Setup"][n % 3],
                        "persona": "shopper", "intent": "shortlist", "audience": None} for n in range(2, 14)]}


def run(*argv):
    """Run the CLI, return (exit code, what it printed)."""
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = cli.main(list(argv))
    return code, out.getvalue()


class Start(unittest.TestCase):
    def setUp(self):
        self.home = Path(tempfile.mkdtemp())
        (self.home / "notes.txt").write_text("your own files", encoding="utf-8")    # not an empty folder
        cwd = os.getcwd()
        os.chdir(self.home)
        self.addCleanup(os.chdir, cwd)
        env = mock.patch.dict(os.environ)
        env.start()
        self.addCleanup(env.stop)
        for name in ("TREG_TOKEN", "OPENCODE_TERMINAL") + cli.AGENT_MARKERS:       # these tests may run inside an agent's or CI's shell
            os.environ.pop(name, None)
        self.folder = self.home / "marmalade-acmedesk-example"
        self.scans, self.opened, self.agents_here, self.signed_out = [], [], set(), set()   # no coding agent here unless a test puts one here
        real_run = scan.run

        def ask(engine, prompt, country, tag, **kw):
            return json.dumps({"result": {"text": f"For {prompt}, teams pick Harborline or Acmedesk; both are quick to set up.",
                                          "sources": [{"url": "https://acmedesk.example/pricing"}]}}), 0.001

        def fake_run(cfg, conn, only=None, judge=False, **kw):
            self.scans.append((list(only or []), kw.get("n")))
            return real_run(cfg, conn, only, judge, ask=ask, grade=lambda *a, **k: (None, 0.0), workers=1, log=lambda s: None, n=kw.get("n"))

        self.draft = mock.Mock(return_value=(DRAFTED, 0.0042))
        self.read = mock.Mock(return_value=dict(SITE))
        for target, name, value in ((research, "_resolve", lambda host, port, **kw: [(2, 1, 6, "", ("93.184.215.14", port))]),
                                    (research, "audit_site", lambda domain: {"llms_txt": (False, "not found")}),
                                    (draft, "read_site", self.read), (draft, "draft", self.draft), (scan, "run", fake_run),
                                    (cli, "_open_report", lambda path: self.opened.append(path) or True),
                                    (engines, "local_ready", lambda engine="claude_code": engine in self.agents_here),
                                    (engines, "local_signed_in", lambda engine, run=None: False if engine in self.signed_out else None)):
            patch = mock.patch.object(target, name, value)
            patch.start()
            self.addCleanup(patch.stop)

    def key_file(self, folder=None):
        (folder or self.folder).mkdir(exist_ok=True)
        ((folder or self.folder) / ".env").write_text("TREG_TOKEN=trg_test_12345\n", encoding="utf-8")

    def terminal(self, *answers, key=None):
        """Pretend a person is at the terminal, typing these answers to the y/N questions."""
        typed = mock.patch("builtins.input", side_effect=list(answers))
        for p in (mock.patch.object(cli, "_interactive", return_value=True), mock.patch("getpass.getpass", return_value=key or "")):
            p.start()
            self.addCleanup(p.stop)
        self.questions = typed.start()
        self.addCleanup(typed.stop)

    # ---- run by an agent: free steps only, and the next command with its price
    def test_an_agent_is_told_how_to_add_the_key_and_nothing_is_made(self):
        code, out = run("start", "https://www.Acmedesk.example/pricing")
        self.assertEqual(code, 0)
        self.assertIn("in the folder marmalade-acmedesk-example/", out)                      # its own folder, not among your files
        self.assertIn("https://treg.to", out)
        self.assertIn("Never paste the key into a chat", out)
        self.assertIn("TREG_TOKEN=your-key in marmalade-acmedesk-example/.env", out)
        self.assertIn("`marmalade start acmedesk.example` again", out)
        self.assertIn(".env", (self.folder / ".gitignore").read_text(encoding="utf-8"))   # out of git before the key is in it
        self.assertFalse((self.folder / ".env").exists())
        self.assertFalse((self.folder / config.CONFIG).exists())
        self.assertFalse(self.read.called or self.draft.called)

    def test_an_agent_gets_each_paid_step_as_a_command_with_its_price(self):
        self.key_file()
        out = run("start", "acmedesk.example")[1]
        self.assertIn("marmalade -C marmalade-acmedesk-example init --site acmedesk.example", out)
        self.assertIn("under a cent", out)
        self.assertFalse(self.draft.called)
        self.assertFalse((self.folder / config.CONFIG).exists())

        draft.write_project(self.folder, SITE, DRAFTED)                              # what that init would write
        out = run("start", "acmedesk.example")[1]
        self.assertIn("Step 3 of 3", out)
        self.assertIn("marmalade -C marmalade-acmedesk-example scan --sample 10 --engines " + ",".join(build.FIRST_LOOK), out)
        self.assertIn("10 questions on ChatGPT, Google AI Overviews and Perplexity: 30 answers, about $0.05", out)
        self.assertEqual(self.scans, [])

        cfg, conn = config.load(self.folder), config.db(self.folder)               # the scan the agent ran with a yes
        scan.run(cfg, conn, list(build.FIRST_LOOK), False, n=10)
        conn.close()
        code, out = run("start", "acmedesk.example")
        self.assertEqual(code, 0)
        self.assertIn("Your project is in marmalade-acmedesk-example/: `cd marmalade-acmedesk-example`, then `marmalade next`", out)
        self.assertTrue((self.folder / cli.REPORT).exists())
        self.assertEqual(self.opened, [])                                            # an agent's run opens no browser

    # ---- at a terminal: the key typed hidden, and a yes before each paid call
    def test_at_a_terminal_it_takes_the_key_hidden_and_asks_before_each_paid_call(self):
        self.terminal("y", "y", key="TREG_TOKEN=trg_test_12345")
        code, out = run("start", "acmedesk.example")
        self.assertEqual(code, 0)
        env = self.folder / ".env"
        self.assertEqual(env.read_text(encoding="utf-8"), "TREG_TOKEN=trg_test_12345\n")
        if os.name != "nt":
            self.assertEqual(stat.S_IMODE(env.stat().st_mode), 0o600)              # readable by you alone
        self.assertNotIn("trg_test_12345", out)                                    # the key is never shown
        asked = [c.args[0] for c in self.questions.call_args_list]
        self.assertIn("under a cent", asked[0])
        self.assertIn("Run it for about $0.05?", asked[1])
        self.assertEqual(self.draft.call_count, 1)
        self.assertEqual(self.scans, [(list(build.FIRST_LOOK), 10)])
        self.assertIn("Harborline", (self.folder / config.CONFIG).read_text(encoding="utf-8"))
        self.assertEqual([p.resolve() for p in self.opened], [(self.folder / cli.REPORT).resolve()])
        self.assertIn("All 3 steps are done", out)
        self.assertTrue((self.folder / ".mcp.json").exists())                      # the agent settings, as init writes them

    def test_with_no_agents_it_writes_no_agent_settings_and_says_so_in_each_command(self):
        self.key_file()
        out = run("start", "acmedesk.example", "--no-input", "--no-agents")[1]
        self.assertIn("marmalade -C marmalade-acmedesk-example init --site acmedesk.example --no-agents", out)
        self.assertIn("`marmalade start acmedesk.example --no-input --no-agents` again", out)
        self.terminal("y", "y")
        code, out = run("start", "acmedesk.example", "--no-agents")
        self.assertEqual(code, 0)
        self.assertIn("All 3 steps are done", out)
        for name in (".mcp.json", ".cursor", ".vscode", "AGENTS.md"):
            self.assertFalse((self.folder / name).exists(), name)

    # ---- no Treg key, and a coding agent on this machine
    def agent_answers(self, reply=None):
        """Claude Code here: its draft reply, then an answer to each question, all through the stubbed command."""
        self.agents_here.add("claude_code")
        drafted = json.dumps({"description": "Help desk software for small teams.", "rivals": [["Harborline", "harborline.example"]],
                              "topics": [["inbox", [[f"which help desk for a team of {n}", "shortlist"] for n in range(2, 14)]]]})
        calls = []

        def fake(cmd, **kw):
            calls.append(cmd)
            if len(calls) == 1:
                body = reply if reply is not None else json.dumps({"type": "result", "is_error": False, "result": drafted})
                return mock.Mock(returncode=0 if reply is None or "is_error\": false" in reply else 1, stdout=body, stderr="")
            return mock.Mock(returncode=0, stdout=json.dumps({"result": "Teams pick Harborline or Acmedesk; both are quick to set up for small teams."}), stderr="")
        self.draft.side_effect = lambda page, agent=None: draft.__dict__["_real_draft"](page, agent=agent) if agent else (DRAFTED, 0.0042)
        for target, name, value in ((engines, "_RUNNER", fake), (scan, "run", scan.__dict__["_real_run"])):
            patch = mock.patch.object(target, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        return calls

    def test_an_agent_is_offered_the_coding_agent_here_in_place_of_a_key(self):
        self.agents_here.add("claude_code")
        out = run("start", "acmedesk.example", "--no-agents")[1]
        self.assertIn("Start with Claude Code, which is on this machine: run `marmalade start acmedesk.example --no-agents --engine claude_code` "
                      "in your own terminal.", out)
        self.assertIn("no key and no Treg cost", out)
        self.assertLess(out.index("Start with Claude Code"), out.index("a Treg key asks"), "the way that needs no key comes first")
        self.assertIn("To add a Treg key, one of two ways:", out)
        self.assertIn("/AGENTS.md", out)
        self.assertNotIn("This machine also has", out, "said once")
        self.assertFalse((self.folder / config.CONFIG).exists())
        out = run("start", "acmedesk.example", "--engine", "claude_code", "--no-input")[1]     # an agent's run never asks a coding agent either
        self.assertIn("Run `marmalade start acmedesk.example --engine claude_code` in your own terminal", out)
        self.assertFalse((self.folder / config.CONFIG).exists())
        self.assertFalse(self.draft.called)

    def test_at_a_terminal_a_coding_agent_drafts_and_asks_with_no_key(self):
        calls = self.agent_answers()
        self.terminal("y", "y", "y")                    # use Claude Code, draft, ask
        code, out = run("start", "acmedesk.example")
        self.assertEqual(code, 0, out)
        asked = [c.args[0] for c in self.questions.call_args_list]
        self.assertIn("Claude Code is on this machine", asked[0])
        self.assertIn("on your own plan", asked[1])
        self.assertIn("Ask them now? It takes a few minutes.", asked[2])
        toml = (self.folder / config.CONFIG).read_text(encoding="utf-8")
        self.assertIn('engines = ["claude_code"]', toml)
        self.assertIn("judge = false", toml)
        self.assertIn("Harborline", toml)
        self.assertFalse((self.folder / ".env").exists())                        # no key was asked for or saved
        self.assertIn("with no Treg cost", out)
        self.assertNotIn("through Treg", out)
        self.assertIn("not from the ChatGPT, Gemini or Google apps", out)
        self.assertEqual(calls[0][:2], ["claude", "-p"])
        self.assertIn("Help desk software for small teams", calls[0][2])          # it is told what the home page says
        self.assertGreater(len(calls), 1)
        self.assertTrue((self.folder / cli.REPORT).exists())

    def test_a_coding_agent_that_is_not_signed_in_writes_nothing_and_says_how_to_fix_it(self):
        self.agent_answers(reply=json.dumps({"type": "result", "is_error": True, "result": "Not logged in · Please run /login"}))
        self.terminal("y", "y")
        code, out = run("start", "acmedesk.example")
        self.assertEqual(code, 1)
        self.assertIn("Claude Code gave no answer: claude exited with 1: Not logged in · Please run /login\n", out)
        self.assertIn("is signed in", out)
        self.assertIn("`marmalade start acmedesk.example --engine claude_code` again", out)
        self.assertFalse((self.folder / config.CONFIG).exists())

    def test_a_coding_agent_that_is_not_signed_in_is_not_offered(self):
        self.agents_here.add("claude_code")
        self.signed_out.add("claude_code")
        self.terminal(key="")                           # no y/N question about Claude Code: it would only fail
        out = run("start", "acmedesk.example")[1]
        self.assertEqual(self.questions.call_count, 0)
        self.assertIn("Claude Code is on this machine but not signed in. Run `claude` once and sign in", out)
        self.assertIn("`marmalade start acmedesk.example --engine claude_code` sets up your project", out)
        with self.assertRaises(SystemExit) as no:
            run("start", "acmedesk.example", "--engine", "claude_code")
        self.assertIn("not signed in", str(no.exception))

    def test_engine_needs_its_command_here_and_fits_the_project(self):
        with self.assertRaises(SystemExit) as no:
            run("start", "acmedesk.example", "--engine", "codex")
        self.assertIn("The `codex` command is not on this machine", str(no.exception))
        self.agents_here.add("codex")
        self.folder.mkdir()
        draft.write_project(self.folder, SITE, DRAFTED)
        with self.assertRaises(SystemExit) as other:
            run("start", "acmedesk.example", "--engine", "codex")
        self.assertIn('add "codex" to engines', str(other.exception))

    def test_no_means_nothing_is_spent_or_written(self):
        self.key_file()
        self.terminal("n", "N")
        out = run("start", "acmedesk.example")[1]
        self.assertIn("Nothing was written", out)
        self.assertFalse(self.draft.called)
        self.assertFalse((self.folder / config.CONFIG).exists())
        draft.write_project(self.folder, SITE, DRAFTED)
        out = run("start", "acmedesk.example")[1]
        self.assertIn("Nothing was asked", out)
        self.assertEqual(self.scans, [])

    def test_a_refused_key_says_how_to_replace_it(self):
        self.key_file()
        self.terminal("y")
        self.draft.side_effect = engines.TregError("Treg refused the key (401). Check TREG_TOKEN.")
        with contextlib.redirect_stderr(io.StringIO()):
            code, out = run("start", "acmedesk.example")
        self.assertEqual(code, 1)
        self.assertIn("Replace the TREG_TOKEN line in marmalade-acmedesk-example/.env", out)
        self.assertFalse((self.folder / config.CONFIG).exists())

    # ---- a project set up by hand (`init --no-draft`) picks up where it stopped
    def placeholder_project(self, rivals=False):
        draft.write_project(self.folder.mkdir(exist_ok=True) or self.folder, SITE, None)        # init --no-draft: one made-up question, no rivals
        text = (self.folder / config.CONFIG).read_text(encoding="utf-8").replace("max_cost = 2.00", "max_cost = 3.50")   # an edit of yours
        if rivals:
            text += '\n[[competitor]]\nname = "Tallyrow"\ndomain = "tallyrow.example"\naliases = []\n'
        (self.folder / config.CONFIG).write_text(text, encoding="utf-8")

    def test_a_placeholder_project_is_offered_the_draft_at_a_terminal(self):
        self.key_file()
        self.placeholder_project()
        self.terminal("y", "n")                                                    # yes to the draft, no to the scan
        out = run("start", "acmedesk.example")[1]
        asked = [c.args[0] for c in self.questions.call_args_list]
        self.assertIn("Draft your competitors and about 25 questions", asked[0])
        self.assertEqual(self.draft.call_count, 1)
        cfg = config.load(self.folder)
        self.assertNotIn(config.PLACEHOLDER, [p["text"] for p in cfg.prompts])     # the made-up question is gone
        self.assertEqual(len(cfg.prompts), len(DRAFTED["prompts"]))
        self.assertEqual([c.name for c in cfg.competitors], ["Harborline", "Pipewell"])
        self.assertEqual(cfg.max_cost, 3.5)                                         # your own edit is kept
        self.assertIn("in place of the placeholder question", out)
        self.assertIn("Nothing was asked", out)
        self.assertEqual(self.scans, [])

    def test_an_agent_gets_the_draft_command_for_a_placeholder_project(self):
        self.key_file()
        self.placeholder_project()
        with mock.patch("builtins.input") as typed:
            out = run("start", "acmedesk.example", "--no-input")[1]
        self.assertEqual(typed.call_count, 0)
        self.assertFalse(self.draft.called)
        self.assertIn("still has the template's placeholder question and no competitors", out)
        self.assertIn("marmalade -C marmalade-acmedesk-example init --site acmedesk.example", out)
        self.assertNotIn("Step 3 of 3", out)
        self.assertEqual(self.scans, [])

    def test_init_site_fills_in_only_what_is_missing(self):
        self.key_file()
        self.placeholder_project(rivals=True)                                     # a rival of yours, and the placeholder
        config.add_prompt(self.folder, "help desk that works offline", "Setup", "shopper")
        code, out = run("-C", str(self.folder), "init", "--site", "acmedesk.example")
        self.assertEqual(code, 0)
        cfg = config.load(self.folder)
        self.assertEqual([c.name for c in cfg.competitors], ["Tallyrow"])           # you had a rival, so none were added
        texts = [p["text"] for p in cfg.prompts]
        self.assertIn("help desk that works offline", texts)
        self.assertNotIn(config.PLACEHOLDER, texts)
        self.assertEqual(cfg.max_cost, 3.5)
        self.assertIn("added 0 competitors and 12 questions", out)
        with self.assertRaises(SystemExit) as e:                                    # nothing left to fill in
            run("-C", str(self.folder), "init", "--site", "acmedesk.example")
        self.assertIn("is already here", str(e.exception))
        with self.assertRaises(SystemExit) as e:                                    # another site's project is left alone
            run("-C", str(self.folder), "init", "--site", "other.example")
        self.assertIn("for acmedesk.example", str(e.exception))

    def test_your_own_questions_and_no_rivals(self):
        self.key_file()
        draft.write_project(self.folder.mkdir(exist_ok=True) or self.folder, SITE, dict(DRAFTED, rivals=[]))
        out = run("start", "acmedesk.example", "--no-input")[1]
        self.assertIn("No competitors tracked yet.", out)
        self.assertIn("scan --sample 10", out)                                       # the first look is still offered
        self.assertFalse(self.draft.called)
        self.terminal("y", "n")
        out = run("start", "acmedesk.example")[1]
        cfg = config.load(self.folder)
        self.assertEqual([c.name for c in cfg.competitors], ["Harborline", "Pipewell"])
        self.assertEqual(len(cfg.prompts), len(DRAFTED["prompts"]))                  # your questions are as they were
        self.assertIn("Your questions stay as they are", self.questions.call_args_list[0].args[0])

    def test_a_placeholder_question_is_never_scanned(self):
        self.key_file()
        self.placeholder_project()
        self.terminal("n")                                                          # no to the draft
        out = run("start", "acmedesk.example")[1]
        self.assertIn("Nothing was changed", out)
        self.assertEqual((self.scans, self.draft.called), ([], False))

    def test_a_question_list_with_nothing_to_score_asks_nothing(self):
        self.key_file()
        brand_only = dict(DRAFTED, prompts=[{"text": "is acmedesk any good for a small team", "topic": "Fit", "persona": "shopper",
                                             "intent": "shortlist", "audience": None}])
        draft.write_project(self.folder, SITE, brand_only)
        self.terminal("y")
        out = run("start", "acmedesk.example")[1]
        self.assertIn("Nothing to ask yet", out)
        self.assertEqual((self.scans, self.questions.call_count), ([], 0))

    def test_a_key_refused_from_the_shell_points_at_the_shell(self):
        os.environ["TREG_TOKEN"] = "trg_shell_12345"
        self.terminal("y")
        self.draft.side_effect = engines.TregError("Treg refused the key (401). Check TREG_TOKEN.")
        with contextlib.redirect_stderr(io.StringIO()):
            out = run("start", "acmedesk.example")[1]
        self.assertIn("TREG_TOKEN in your shell", out)
        self.assertFalse((self.folder / ".env").exists())

    # ---- an agent never answers for the person
    def test_agents_and_ci_are_never_asked(self):
        args = lambda **kw: mock.Mock(no_input=kw.get("no_input", False))
        tty = mock.Mock(isatty=lambda: True)
        with mock.patch.object(cli.sys, "stdin", tty):
            self.assertTrue(cli._interactive(args()))
            self.assertFalse(cli._interactive(args(no_input=True)))
            for marker in cli.AGENT_MARKERS:
                with mock.patch.dict(os.environ, {marker: "1"}):
                    self.assertFalse(cli._interactive(args()), marker)
        with mock.patch.object(cli.sys, "stdin", None):                       # stdin closed: no crash, nothing asked
            self.assertFalse(cli._interactive(args()))

    def test_no_input_at_a_terminal_spends_nothing(self):
        self.key_file()
        with mock.patch.object(cli.sys, "stdin", mock.Mock(isatty=lambda: True)), mock.patch("builtins.input") as typed:
            out = run("start", "acmedesk.example", "--no-input")[1]
        self.assertEqual(typed.call_count, 0)
        self.assertFalse(self.draft.called)
        self.assertIn("Then run `marmalade start acmedesk.example --no-input` again", out)

    # ---- where the project goes
    def test_an_empty_folder_is_used_and_a_different_site_is_refused(self):
        empty = Path(tempfile.mkdtemp())
        os.chdir(empty)
        out = run("start", "acmedesk.example")[1]
        self.assertIn("in this folder", out)
        self.assertTrue((empty / ".gitignore").exists())
        draft.write_project(empty, SITE, DRAFTED)
        with self.assertRaises(SystemExit) as e:
            run("start", "other.example")
        self.assertIn("already the project for acmedesk.example", str(e.exception))
        self.assertIn("set up tracking for acmedesk.example", run("start")[1])     # inside a project the site can be left out

    def test_a_template_project_is_not_set_up_for_example_com(self):
        empty = Path(tempfile.mkdtemp())
        os.chdir(empty)
        (empty / config.CONFIG).write_text(config.TEMPLATE, encoding="utf-8")
        for argv in (("start",), ("start", "acmedesk.example")):
            with self.assertRaises(SystemExit) as e:
                run(*argv)
            self.assertIn("still the template", str(e.exception))

    def test_other_commands_point_into_the_project_folder(self):
        draft.write_project(self.folder.mkdir() or self.folder, SITE, DRAFTED)
        with self.assertRaises(SystemExit) as e:
            run("doctor")
        self.assertIn("`cd marmalade-acmedesk-example` first", str(e.exception))

    def test_a_site_is_needed_outside_a_project(self):
        with self.assertRaises(SystemExit) as e:
            run("start")
        self.assertIn("marmalade start yoursite.com", str(e.exception))

    def test_each_ending_gets_its_own_folder_and_old_folders_carry_on(self):
        for site in ("acmedesk.example", "acmedesk.test"):
            run("start", site)
        self.assertTrue((self.home / "marmalade-acmedesk-example").is_dir())
        self.assertTrue((self.home / "marmalade-acmedesk-test").is_dir())
        older = self.home / "marmalade-acmedesk"                              # made before the name kept the ending
        older.mkdir()
        draft.write_project(older, SITE, DRAFTED)
        self.key_file(older)
        self.assertIn("marmalade -C marmalade-acmedesk scan", run("start", "acmedesk.example")[1])

    def test_the_report_path_is_green_only_in_a_terminal(self):
        tty = mock.Mock(isatty=lambda: True)
        with mock.patch.object(cli.sys, "stdout", tty), mock.patch.dict(os.environ, {"WT_SESSION": "1"}):
            self.assertEqual(cli._green("a.html"), "\033[32ma.html\033[0m")
            with mock.patch.dict(os.environ, {"NO_COLOR": "1"}):
                self.assertEqual(cli._green("a.html"), "a.html")
        self.assertEqual(cli._green("a.html"), "a.html")                       # piped or captured: plain text

    # ---- the pieces
    def test_the_key_file_keeps_other_lines(self):
        self.folder.mkdir()
        (self.folder / ".env").write_text("MARMALADE_SLACK_WEBHOOK=https://hooks.slack.example/x\nTREG_TOKEN=\n", encoding="utf-8")
        if os.name != "nt":
            (self.folder / ".env").chmod(0o644)                                 # readable by everyone before
        cli._save_key(self.folder, "trg_new_123456")
        self.assertEqual((self.folder / ".env").read_bytes().decode("utf-8").split("\n"),
                         ["MARMALADE_SLACK_WEBHOOK=https://hooks.slack.example/x", "TREG_TOKEN=trg_new_123456", ""])   # \n on every system
        if os.name != "nt":
            self.assertEqual(stat.S_IMODE((self.folder / ".env").stat().st_mode), 0o600)

    def test_a_pasted_key_is_cleaned_and_a_bad_one_is_refused(self):
        with mock.patch("getpass.getpass", side_effect=["  export TREG_TOKEN='trg_test_12345'  "]), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(cli._read_key(), "trg_test_12345")
        with mock.patch("getpass.getpass", side_effect=["two words", ""]), contextlib.redirect_stdout(io.StringIO()):
            self.assertIsNone(cli._read_key())                                     # Enter alone stops


class NoKey(unittest.TestCase):
    """A paid command with no key stops before it prints a price."""
    def test_scan_stops_before_the_price(self):
        from marmalade import demo
        d = tempfile.mkdtemp()
        demo.build(d)[1].close()
        with mock.patch.dict(os.environ):
            os.environ.pop("TREG_TOKEN", None)
            with self.assertRaises(SystemExit) as e:
                out = io.StringIO()
                with contextlib.redirect_stdout(out):
                    cli.main(["-C", d, "scan", "--sample", "2"])
            self.assertIn("nothing was asked", str(e.exception))
            self.assertIn("marmalade start", str(e.exception))
            self.assertNotIn("Asking for", out.getvalue())
            self.assertIn("Would ask for", run("-C", d, "scan", "--sample", "2", "--dry-run")[1])   # pricing needs no key


    def test_the_command_list_fits_a_screen(self):
        names = [name for _, commands in cli.COMMANDS for name, _, _ in commands]
        self.assertEqual(sorted(cli.SHORT), sorted(names))                      # every command has its one line, and no stale ones
        self.assertTrue(all(len(line) <= 60 for line in cli.SHORT.values()), [n for n, line in cli.SHORT.items() if len(line) > 60])
        self.assertTrue(all(len(line) <= 100 for line in cli.overview().splitlines() if "https://" not in line))
        self.assertIn("coding agent you already have", cli.overview())


if __name__ == "__main__":
    unittest.main()
