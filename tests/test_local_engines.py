try:
    import tidy  # noqa: F401  (the run's temporary folders are removed when it ends)
except ImportError:                     # run as tests.test_x from the top folder
    from tests import tidy  # noqa: F401
import contextlib
import io
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from marmalade import cli, config, demo, engines, scan

Q = "which crm should a five person agency use"
ANSWER = "Try Pipedrive (https://pipedrive.com/) or Copper. Both suit a five person agency: pipelines, email sync and a free trial."


def run(*argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = cli.main(list(argv))
    return code, out.getvalue()


class LocalEngines(unittest.TestCase):
    """The coding agents on this machine as engines: Claude Code, Codex and Gemini CLI, asked through their own commands,
    nothing billed through Treg. Each command is replaced by a stand-in here, so no test runs an agent or spends anything."""

    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.cfg, self.conn = demo.build(self.dir)
        self.addCleanup(self.conn.close)
        self.calls = []
        for e in engines.LOCAL.values():
            os.environ.pop(e["env"], None)
            self.addCleanup(os.environ.pop, e["env"], None)
        self.help = mock.patch.object(engines, "_help_text", return_value="").start()     # an older claude unless a test says otherwise
        self.addCleanup(mock.patch.stopall)

    def stand_in(self, stdout=None, returncode=0, stderr="", raises=None, file_text=None):
        """A fake command: records the call, writes `file_text` to the file after -o (Codex), prints `stdout`."""
        def fake(cmd, **kw):
            self.calls.append((cmd, kw))
            if raises:
                raise raises
            if cmd[0] == "codex" and file_text is not None:                 # Codex writes its last message to the file after -o
                Path(cmd[cmd.index("-o") + 1]).write_text(file_text, encoding="utf-8")
            return subprocess.CompletedProcess(cmd, returncode, stdout=stdout or "", stderr=stderr)
        patch = mock.patch.object(engines, "_RUNNER", fake)
        patch.start()
        self.addCleanup(patch.stop)

    def test_claude_code_is_asked_in_an_empty_folder_and_costs_nothing_through_treg(self):
        self.stand_in(json.dumps({"type": "result", "subtype": "success", "is_error": False, "result": ANSWER, "total_cost_usd": 0.18}))
        raw, cost = engines.ask("claude_code", Q, "US", "marmalade", max_cost=0.25)     # the scan passes a Treg cap: ignored here
        self.assertEqual(cost, 0.0)
        (cmd, kw), = self.calls
        self.assertEqual(cmd, ["claude", "-p", Q, "--output-format", "json"])
        self.assertNotEqual(Path(kw["cwd"]).resolve(), Path.cwd().resolve())              # no project's CLAUDE.md shapes the answer
        self.assertEqual(kw["stdin"], subprocess.DEVNULL)
        self.assertEqual(kw["timeout"], engines.LOCAL_TIMEOUT)
        answered, text, urls = engines.extract("claude_code", raw)
        self.assertTrue(answered)
        self.assertIn("Pipedrive", text)
        self.assertEqual(urls, ["https://pipedrive.com/"])

    def test_codex_reads_the_file_it_writes_its_last_message_to(self):
        self.stand_in(stdout="thinking...\n", file_text=ANSWER)
        raw, cost = engines.ask("codex", Q)
        (cmd, kw), = self.calls
        self.assertEqual(cmd[:2], ["codex", "exec"])
        self.assertIn("--skip-git-repo-check", cmd)
        self.assertIn("read-only", cmd)
        self.assertEqual(cmd[-1], Q)
        self.assertTrue(cmd[cmd.index("-o") + 1].startswith(kw["cwd"]))                   # the answer file sits in the empty folder
        self.assertEqual((cost, engines.extract("codex", raw)[1]), (0.0, ANSWER))

    def test_gemini_cli_json_or_plain_text_both_read(self):
        self.stand_in(json.dumps({"response": ANSWER, "stats": {"models": {}}}))
        raw, _ = engines.ask("gemini_cli", Q)
        self.assertEqual(self.calls[0][0], ["gemini", "-p", Q, "-o", "json"])
        self.assertEqual(engines.extract("gemini_cli", raw)[1], ANSWER)
        self.calls.clear()
        self.stand_in(stdout=ANSWER + "\n")                                                # an older version prints plain text
        raw, _ = engines.ask("gemini_cli", Q)
        self.assertEqual(engines.extract("gemini_cli", raw)[1], ANSWER)

    def test_extra_flags_come_from_the_environment(self):
        os.environ[engines.LOCAL["claude_code"]["env"]] = "--model opus --allowedTools WebSearch"
        os.environ[engines.LOCAL["codex"]["env"]] = "-m o3"
        self.stand_in(json.dumps({"result": ANSWER}), file_text=ANSWER)
        engines.ask("claude_code", Q)
        engines.ask("codex", Q)
        self.assertEqual(self.calls[0][0][-4:], ["--model", "opus", "--allowedTools", "WebSearch"])
        self.assertEqual(self.calls[1][0][-2:], ["-m", "o3"])

    def test_claude_code_starts_clean_when_its_help_lists_the_flags(self):
        self.help.return_value = "Options:\n  --safe-mode   Start with all customizations off\n  --strict-mcp-config   Only the MCP servers given\n"
        self.assertEqual(engines.local_command(Q), ["claude", "-p", Q, "--output-format", "json", "--safe-mode", "--strict-mcp-config"])
        os.environ[engines.LOCAL["claude_code"]["env"]] = "--safe-mode --model opus"
        cmd = engines.local_command(Q)
        self.assertEqual((cmd.count("--safe-mode"), cmd.count("--strict-mcp-config"), cmd[-2:]), (1, 1, ["--model", "opus"]))
        self.assertNotIn("--safe-mode", engines.local_command(Q, "codex") + engines.local_command(Q, "gemini_cli"))
        os.environ.pop(engines.LOCAL["claude_code"]["env"])
        self.help.return_value = "Options:\n  --model <m>   use with --safe-mode\n"          # named in passing, not offered
        self.assertEqual(engines.local_command(Q), ["claude", "-p", Q, "--output-format", "json"])

    def test_help_that_cannot_be_read_means_no_extra_flags(self):
        mock.patch.stopall()
        engines._help_text.cache_clear()
        self.addCleanup(engines._help_text.cache_clear)
        with mock.patch.object(subprocess, "run", side_effect=OSError("no claude")) as ran:
            self.assertEqual(engines._clean_flags("claude", []), [])
            self.assertEqual(engines._clean_flags("claude", []), [])
        self.assertEqual(ran.call_count, 1)                                               # asked once per process

    def only_claude_code(self):
        path = Path(self.dir) / config.CONFIG
        toml = path.read_text(encoding="utf-8")
        path.write_text(toml.replace('engines = ["chatgpt", "gemini", "perplexity", "aimode", "overview", "copilot"]', 'engines = ["claude_code"]', 1), encoding="utf-8")

    def test_coding_agents_with_no_key_are_asked_ungraded_and_priced_on_your_plan(self):
        self.only_claude_code()
        self.stand_in(json.dumps({"result": ANSWER}))
        with mock.patch.object(engines, "local_ready", lambda e="claude_code": True), mock.patch.dict(os.environ, {}, clear=False):
            for key in ("TREG_TOKEN", "OPENROUTER_API_KEY"):
                os.environ.pop(key, None)
            self.assertTrue(config.load(self.dir).judge)
            dry = run("-C", self.dir, "scan", "--sample", "10", "--dry-run")[1]
            self.assertIn("with no Treg cost", dry)
            self.assertNotIn("through Treg", dry)
            doctor = run("-C", self.dir, "doctor")[1]
            self.assertIn("on this machine and your own plan, with no Treg cost", doctor)
            self.assertNotIn("through Treg,", doctor)
            self.assertNotIn("$0.00", doctor)
            code, out = run("-C", self.dir, "scan", "--sample", "10", "--engines", "claude_code")
        self.assertEqual(code, 0, out)
        self.assertIn(cli.NOT_GRADED, out)
        self.assertIn("with no Treg cost", out)
        self.assertTrue(self.calls)

    def test_next_does_not_call_a_coding_agent_first_look_paid(self):
        self.only_claude_code()
        self.conn.execute("delete from answers")
        self.conn.commit()
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("TREG_TOKEN", None)
            step = json.loads(run("-C", self.dir, "next", "--json")[1])
            text = run("-C", self.dir, "next")[1]
        first = (step["next"] if isinstance(step, dict) else step)[0]
        self.assertFalse(first["paid"])
        self.assertIn("on your own plan, with no Treg cost", text)
        self.assertNotIn("(paid", text.split("2. ")[0])

    def test_a_failure_is_an_answer_that_failed_never_a_crash(self):
        for kw in (dict(returncode=1, stderr="not logged in"), dict(stdout=json.dumps({"is_error": True, "result": "x"})),
                   dict(raises=FileNotFoundError("claude")), dict(raises=subprocess.TimeoutExpired("claude", engines.LOCAL_TIMEOUT)), dict(stdout="")):
            for engine in engines.LOCAL:
                self.calls.clear()
                self.stand_in(**kw)
                raw, cost = engines.ask(engine, Q)
                self.assertEqual(cost, 0.0)
                self.assertFalse(engines.extract(engine, raw)[0], (engine, kw))
                self.assertTrue(raw.startswith("{"), (engine, kw))

    def test_a_scan_stores_the_answers_with_no_treg_spend(self):
        self.stand_in(json.dumps({"response": ANSWER}), file_text=ANSWER)
        before = self.conn.execute("select count(*) from answers").fetchone()[0]
        scan.run(self.cfg, self.conn, ["claude_code", "codex", "gemini_cli"], judge=False, n=2, log=lambda *a, **k: None)
        rows = config.rows(self.conn, "select engine, answered, cost, text from answers where engine in ('claude_code', 'codex', 'gemini_cli')")
        self.assertEqual(sorted(r["engine"] for r in rows), ["claude_code", "claude_code", "codex", "codex", "gemini_cli", "gemini_cli"])
        self.assertTrue(all(r["answered"] and r["cost"] == 0 and "Pipedrive" in r["text"] for r in rows))
        self.assertEqual(self.conn.execute("select count(*) from answers").fetchone()[0], before + 6)

    def test_doctor_and_scan_say_which_command_is_missing_and_need_no_key_when_none_is_treg(self):
        path = Path(self.dir) / config.CONFIG
        toml = path.read_text(encoding="utf-8")
        path.write_text(toml.replace('engines = ["chatgpt", "gemini", "perplexity", "aimode", "overview", "copilot"]', 'engines = ["claude_code", "codex"]', 1), encoding="utf-8")
        self.assertEqual(config.load(self.dir).engines, ["claude_code", "codex"])
        with mock.patch.object(engines, "local_ready", lambda e="claude_code": e == "claude_code"):
            code, out = run("-C", self.dir, "doctor", "--json")
            d = json.loads(out)
            self.assertEqual(d["local_engines"], {"claude_code": True, "codex": False})
            self.assertTrue(any("codex" in n and "`codex`" in n for n in d["notes"]))
            with self.assertRaises(SystemExit) as e:
                run("-C", self.dir, "scan", "--sample", "1", "--no-judge")
            self.assertIn("codex (codex)", str(e.exception))
            self.assertNotIn("claude_code", str(e.exception))
        self.stand_in(json.dumps({"result": ANSWER}), file_text=ANSWER)
        with mock.patch.object(engines, "local_ready", lambda e="claude_code": True), mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("TREG_TOKEN", None)
            code, dry = run("-C", self.dir, "scan", "--sample", "1", "--no-judge", "--dry-run")
            self.assertIn("Claude Code and Codex answers run on this machine and use your own plans, not Treg.", dry)
            code, out = run("-C", self.dir, "scan", "--sample", "1", "--no-judge")       # no Treg call anywhere: no key needed
        self.assertEqual(code, 0, out)
        self.assertEqual(len(self.calls), 2)


    def test_a_coding_agent_can_draft_the_project_and_says_why_when_it_cannot(self):
        from marmalade import draft
        site = {"domain": "acmedesk.example", "name": "Acmedesk", "description": "Help desk software for small teams", "ok": True}
        reply = json.dumps({"description": "Help desk software.", "rivals": [["Harborline", "harborline.example"]],
                            "topics": [["inbox", [["which help desk for a team of five", "shortlist"], ["best shared inbox for support", "choosing"]]]]})
        seen = []
        ask = lambda prompt, engine: seen.append((prompt, engine)) or (json.dumps({"is_error": False, "result": reply}), 0.0)
        drafted, cost = draft.draft(site, agent="claude_code", ask_local=ask)
        self.assertEqual((cost, seen[0][1]), (0.0, "claude_code"))
        self.assertIn("its home page, which says: Help desk software for small teams", seen[0][0])
        self.assertEqual([r.name for r in drafted["rivals"]], ["Harborline"])
        self.assertEqual(len(drafted["prompts"]), 2)
        for raw in (json.dumps({"error": "claude exited with 1: Not logged in"}), json.dumps({"is_error": True, "result": "Not logged in"})):
            with self.assertRaises(draft.AgentFailed) as no:
                draft.draft(site, agent="claude_code", ask_local=lambda prompt, engine, raw=raw: (raw, 0.0))
            self.assertIn("Not logged in", str(no.exception))
        self.assertIsNone(engines.local_failure(json.dumps({"result": ANSWER})))
        self.assertIsNone(engines.local_failure("not json"))

    def test_a_scan_of_coding_agents_alone_is_not_billed_through_treg(self):
        self.assertEqual(engines.paid_through(["claude_code"]), "your own plan, not Treg")
        self.assertEqual(engines.paid_through(["claude_code", "chatgpt"]), "Treg")
        self.assertEqual(engines.paid_through(["chatgpt"]), "Treg")


    def test_signed_in_is_read_from_claude_codes_free_check(self):
        out = lambda body: (lambda cmd, **kw: mock.Mock(returncode=0, stdout=body, stderr=""))
        with mock.patch.object(engines, "local_ready", return_value=True), mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("ANTHROPIC_API_KEY", None)
            self.assertIs(engines.local_signed_in("claude_code", run=out('{"loggedIn": false, "authMethod": "none"}')), False)
            self.assertIs(engines.local_signed_in("claude_code", run=out('{"loggedIn": true}')), True)
            self.assertIsNone(engines.local_signed_in("claude_code", run=out("Usage: claude [options]")))     # an older claude: assume ready
            self.assertIsNone(engines.local_signed_in("codex", run=out('{"loggedIn": false}')))               # no free check to call
            os.environ["ANTHROPIC_API_KEY"] = "sk-test"
            self.assertIs(engines.local_signed_in("claude_code", run=out('{"loggedIn": false}')), True)


if __name__ == "__main__":
    unittest.main()
