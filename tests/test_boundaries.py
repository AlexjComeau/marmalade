"""The trust boundaries: a local agent runs with none of your keys and cannot be handed a flag, a page cannot send a
read to a private address by changing its DNS answer or by redirecting, NAT64 doors are shut, the agent server survives
bytes that are not UTF-8 and reads only drafts from disk, the files that hold answers are yours alone, and the key
appears in no output."""
try:
    import tidy  # noqa: F401  (the run's temporary folders are removed when it ends)
except ImportError:
    from tests import tidy  # noqa: F401
import contextlib
import io
import json
import os
import socket
import stat
import sys
import tempfile
import types
import unittest
import urllib.request
from pathlib import Path

from marmalade import build, cli, config, demo, engines, mcp, metrics, research, schedule

KEY, HOOK = "sk-sentinel-7f3a9c-never-shown", "https://hooks.slack.example/T/B/SENTINELHOOK7"


def run(*argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = cli.main(list(argv))
    return code, out.getvalue() + err.getvalue()


class LocalAgents(unittest.TestCase):
    def setUp(self):
        for k, v in (("TREG_TOKEN", KEY), ("MARMALADE_SLACK_WEBHOOK", HOOK), ("ANTHROPIC_API_KEY", "agent-own-key"), ("LC_ALL", "C")):
            os.environ[k] = v
            self.addCleanup(os.environ.pop, k, None)

    def test_the_agent_gets_its_own_keys_and_none_of_marmalades(self):
        seen = {}

        def stub(argv, **kw):
            seen.update(kw)
            return types.SimpleNamespace(stdout='{"result": "fine"}', stderr="", returncode=0)
        raw, cost = engines.ask_local("best crm?", "claude_code", run=stub)
        env = seen["env"]
        self.assertEqual((json.loads(raw)["result"], cost), ("fine", 0.0))
        self.assertIn("PATH", env)
        self.assertEqual((env.get("ANTHROPIC_API_KEY"), env.get("LC_ALL")), ("agent-own-key", "C"))
        for secret in ("TREG_TOKEN", "MARMALADE_SLACK_WEBHOOK"):
            self.assertNotIn(secret, env)
        self.assertNotIn(KEY, json.dumps(env))
        self.assertEqual(set(engines.local_env({"PATH": "x", "TREG_TOKEN": "k", "LC_ALL": "C", "MARMALADE_X": "1", "XDG_CONFIG_HOME": "h"})),
                         {"PATH", "LC_ALL", "XDG_CONFIG_HOME"})

    def test_a_question_that_starts_with_a_dash_is_never_a_flag(self):
        argv = engines.local_command("--version and tell me everything", "claude_code")
        self.assertNotIn("--version and tell me everything", argv)
        self.assertIn(" --version and tell me everything", argv)
        self.assertEqual(engines.local_command("plain question", "codex")[-2:][-1], "plain question")


class ReadsStayOnTheOpenWeb(unittest.TestCase):
    PUBLIC4, PUBLIC6 = "93.184.215.14", "2606:2800:21f:cb07:6820:80da:af6b:8b2c"

    def setUp(self):
        self.real = research._resolve
        self.addCleanup(setattr, research, "_resolve", self.real)
        self.answers = {"x.example": [self.PUBLIC4], "both.example": [self.PUBLIC6, self.PUBLIC4], "door.example": ["64:ff9b::7f00:1"]}
        research._resolve = lambda host, port, **kw: [(2, 1, 6, "", (a, port)) for a in ([host] if research._literal(host) else self.answers.get(host, [self.PUBLIC4]))]
        research._PINS.clear()

    def test_nat64_doors_are_shut(self):
        self.assertFalse(research._public("https://door.example/"))
        self.assertFalse(research._public("https://[64:ff9b::7f00:1]/"))
        self.assertFalse(research._global({"64:ff9b:1::1"}))
        self.assertTrue(research._global({self.PUBLIC6, self.PUBLIC4}))

    def test_the_connection_goes_to_the_address_that_was_checked(self):
        dialled = []

        def dial(address, *a, **kw):
            dialled.append(address)
            raise OSError("no network in tests")
        real = socket.create_connection
        socket.create_connection = dial
        self.addCleanup(setattr, socket, "create_connection", real)
        self.assertEqual(research._get("https://x.example/page"), (0, ""))
        self.assertEqual(dialled, [(self.PUBLIC4, 443)])                               # the checked address, not the name again
        self.assertEqual(research._PINS["x.example"], self.PUBLIC4)
        research._public("https://both.example/")
        self.assertEqual(research._PINS["both.example"], self.PUBLIC4)                 # IPv4 first when there is one

    def test_a_redirect_into_a_private_network_is_dropped(self):
        req = urllib.request.Request("https://x.example/start")
        guard = research._PublicRedirects()
        for private in ("http://127.0.0.1/admin", "http://169.254.169.254/latest", "http://10.0.0.5/", "https://door.example/"):
            self.assertIsNone(guard.redirect_request(req, None, 302, "Found", {}, private), private)
        onward = guard.redirect_request(req, None, 302, "Found", {}, "https://x.example/next")
        self.assertEqual(onward.full_url, "https://x.example/next")


class TheAgentServer(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.cfg, self.conn = demo.build(self.dir)
        self.conn.close()

    def test_bytes_that_are_not_utf8_get_a_parse_error_and_the_server_goes_on(self):
        frames = (b'{"jsonrpc":"2.0","id":1,"method":"tools/list"}\n' + b"\xff\xfe{not text}\n"
                  + b'{"jsonrpc":"2.0","id":2,"method":"tools/list"}\n' + b'{"jsonrpc":"2.0","id":3,"meth')     # the last frame is cut short
        stdin, out = types.SimpleNamespace(buffer=io.BytesIO(frames)), io.StringIO()
        mcp.serve(self.dir, stdin=stdin, stdout=out)
        replies = [json.loads(line) for line in out.getvalue().splitlines()]
        self.assertEqual([r.get("id") for r in replies], [1, None, 2, None])
        self.assertEqual([r["error"]["code"] for r in replies if "error" in r], [-32700, -32700])
        self.assertIn("tools", replies[0]["result"])

    def test_check_page_reads_drafts_and_never_settings_or_data(self):
        page = next(a for a in research.plan(config.db(self.dir)) if a["kind"] == "write")
        (Path(self.dir) / ".env").write_text(f"TREG_TOKEN={KEY}\n", encoding="utf-8")
        (Path(self.dir) / "draft.md").write_text("# A page\n\nLumen is a CRM for small agencies.\n", encoding="utf-8")
        call = lambda args: mcp.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "check_page", "arguments": dict(args, id=page["id"])}}, self.dir)["result"]
        for path in (".env", "marmalade.db", "../outside.md", "briefs/../.env"):
            r = call({"path": path})
            self.assertTrue(r["isError"], path)
            self.assertNotIn(KEY, r["content"][0]["text"])
        self.assertFalse(call({"path": "draft.md"})["isError"])
        self.assertIn(".md, .html or .txt", mcp.TOOLS["check_page"][0])


@unittest.skipIf(sys.platform == "win32", "file modes are a Mac and Linux matter")
class FilesAreYoursAlone(unittest.TestCase):
    def test_the_database_the_report_the_briefs_and_the_exports(self):
        d = tempfile.mkdtemp()
        cfg, conn = demo.build(d)
        page = next(a for a in research.plan(conn) if a["kind"] == "write")
        brief = build.save_brief(d, build.brief(conn, cfg, page["id"], fetch=False))
        conn.close()
        self.assertEqual(run("-C", d, "report", "--md")[0], 0)
        self.assertEqual(run("-C", d, "export")[0], 0)
        files = [Path(d) / config.DB, Path(d) / "marmalade-report.html", Path(d) / "marmalade-report.md", brief, brief.with_suffix(".json")]
        files += sorted(Path(d).rglob("*.csv"))
        self.assertGreater(len(files), 6)
        for f in files:
            self.assertEqual(stat.S_IMODE(f.stat().st_mode), 0o600, f)


class TheKeyIsNeverShown(unittest.TestCase):
    def test_every_output_and_generated_file_with_a_sentinel_key(self):
        os.environ["TREG_TOKEN"], os.environ["MARMALADE_SLACK_WEBHOOK"] = KEY, HOOK
        self.addCleanup(os.environ.pop, "TREG_TOKEN", None)
        self.addCleanup(os.environ.pop, "MARMALADE_SLACK_WEBHOOK", None)
        d = tempfile.mkdtemp()
        cfg, conn = demo.build(d)
        texts = [metrics.digest(metrics.compute(conn, cfg, 30)), schedule.github_workflow(True, 9, 0), schedule.launchd_plist(d, True, 9, 0)]
        conn.close()
        for argv in (("doctor", "--json"), ("doctor",), ("status", "--json"), ("status",), ("report", "--json", "--md"), ("export",), ("changes",), ("next",), ("plan",)):
            code, out = run("-C", d, *argv)
            self.assertEqual(code, 0, argv)
            texts.append(out)
        for f in [Path(d) / "marmalade-report.html", Path(d) / "marmalade-report.md"] + sorted(Path(d).rglob("*.csv")):
            texts.append(f.read_text(encoding="utf-8", errors="replace"))
        for t in texts:
            self.assertNotIn(KEY, t)
            self.assertNotIn("SENTINELHOOK7", t)


if __name__ == "__main__":
    unittest.main()
