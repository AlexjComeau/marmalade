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


def run(*argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = cli.main(list(argv))
    return code, out.getvalue()


class ClaudeCode(unittest.TestCase):
    """The Claude Code on this machine as an engine: asked through `claude -p`, nothing billed through Treg. The command is
    replaced by a stand-in here, so no test runs Claude Code or spends anything."""

    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.cfg, self.conn = demo.build(self.dir)
        self.addCleanup(self.conn.close)
        self.calls = []
        os.environ.pop(engines.LOCAL_ARGS, None)
        self.addCleanup(os.environ.pop, engines.LOCAL_ARGS, None)

    def stand_in(self, result="Try Pipedrive (https://pipedrive.com/) or Copper. Both suit a five person agency: pipelines, email sync and a free trial.",
                 returncode=0, is_error=False, stderr="", raises=None):
        def fake(cmd, **kw):
            self.calls.append((cmd, kw))
            if raises:
                raise raises
            out = json.dumps({"type": "result", "subtype": "success", "is_error": is_error, "result": result, "total_cost_usd": 0.18})
            return subprocess.CompletedProcess(cmd, returncode, stdout=out if not returncode else "", stderr=stderr)
        patch = mock.patch.object(engines, "_RUNNER", fake)
        patch.start()
        self.addCleanup(patch.stop)

    def test_the_claude_command_is_asked_in_an_empty_folder_and_costs_nothing_through_treg(self):
        self.stand_in()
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

    def test_extra_flags_come_from_the_environment(self):
        os.environ[engines.LOCAL_ARGS] = "--model opus --allowedTools WebSearch"
        self.stand_in()
        engines.ask("claude_code", Q)
        self.assertEqual(self.calls[0][0][-4:], ["--model", "opus", "--allowedTools", "WebSearch"])

    def test_a_failure_is_an_answer_that_failed_never_a_crash(self):
        for kw in (dict(returncode=1, stderr="not logged in"), dict(is_error=True), dict(raises=FileNotFoundError("claude")),
                   dict(raises=subprocess.TimeoutExpired("claude", engines.LOCAL_TIMEOUT))):
            self.calls.clear()
            self.stand_in(**kw)
            raw, cost = engines.ask("claude_code", Q)
            self.assertEqual(cost, 0.0)
            self.assertEqual(engines.extract("claude_code", raw)[0], False, kw)
            self.assertTrue(raw.startswith("{"), kw)

    def test_a_scan_stores_its_answers_with_no_treg_spend(self):
        self.stand_in()
        before = self.conn.execute("select count(*) from answers").fetchone()[0]
        scan.run(self.cfg, self.conn, ["claude_code"], judge=False, n=3, log=lambda *a, **k: None)
        rows = config.rows(self.conn, "select engine, answered, cost, text from answers where engine = 'claude_code'")
        self.assertEqual(len(rows), 3)
        self.assertTrue(all(r["answered"] and r["cost"] == 0 and "Pipedrive" in r["text"] for r in rows))
        self.assertEqual(self.conn.execute("select count(*) from answers").fetchone()[0], before + 3)

    def test_doctor_and_scan_say_when_the_command_is_missing_and_need_no_key_when_it_is_there(self):
        path = Path(self.dir) / config.CONFIG
        toml = path.read_text(encoding="utf-8")
        path.write_text(toml.replace('engines = ["chatgpt", "gemini", "perplexity", "aimode", "overview", "copilot"]', 'engines = ["claude_code"]', 1), encoding="utf-8")
        self.assertEqual(config.load(self.dir).engines, ["claude_code"])
        with mock.patch.object(engines, "local_ready", lambda: False):
            code, out = run("-C", self.dir, "doctor", "--json")
            d = json.loads(out)
            self.assertIs(d["claude_cli"], False)
            self.assertTrue(any("claude_code" in n for n in d["notes"]))
            with self.assertRaises(SystemExit) as e:
                run("-C", self.dir, "scan", "--sample", "1", "--no-judge")
            self.assertIn("claude", str(e.exception))
        self.stand_in()
        with mock.patch.object(engines, "local_ready", lambda: True), mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("TREG_TOKEN", None)
            code, out = run("-C", self.dir, "scan", "--sample", "1", "--no-judge")           # no Treg call anywhere: no key needed
        self.assertEqual(code, 0, out)
        self.assertIn("use your Claude plan, not Treg", out)
        self.assertEqual(len(self.calls), 1)


if __name__ == "__main__":
    unittest.main()
