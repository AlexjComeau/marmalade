"""What must hold when things go wrong: an odd reply, a dropped connection, a mistake in the config,
a hostile page. Each test here came from a bug found in review."""
try:
    import tidy  # noqa: F401  (the run's temporary folders are removed when it ends)
except ImportError:                     # run as tests.test_x from the top folder
    from tests import tidy  # noqa: F401
import contextlib
import datetime
import http.client
import io
import json
import os
import tempfile
import shutil
import socket
import sys
import time
import unittest
from pathlib import Path
from unittest import mock

from marmalade import build, cli, config, demo, draft, engines, mcp, metrics, notify, report, research, scan, schedule, score

LONG = "People usually pick Harborline or Lumen CRM for this, and both have a free tier to try before you commit."
GOOD = json.dumps({"result": {"text": LONG, "sources": [{"url": "https://crmroundup.example/best"}]}})


def run(*argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = cli.main(list(argv))
    return code, out.getvalue() + err.getvalue()


def project(text):
    d = tempfile.mkdtemp()
    (Path(d) / config.CONFIG).write_text(text, encoding="utf-8")
    return d


class ScanSurvives(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.cfg, self.conn = demo.build(self.dir)
        self.addCleanup(self.conn.close)
        self.conn.execute("delete from answers")
        self.conn.commit()
        self.cfg.max_cost = 10
        self.stored = lambda: self.conn.execute("select count(*) from answers").fetchone()[0]

    def test_answers_are_stored_before_a_refused_key_stops_the_scan(self):
        calls = []

        def ask(engine, prompt, country, tag, **kw):
            calls.append(prompt)
            if len(calls) == 4:
                raise engines.TregError("Treg refused the key (401).")
            return GOOD, 0.001
        with self.assertRaises(engines.TregError):
            scan.run(self.cfg, self.conn, only=["chatgpt"], ask=ask, workers=1, log=lambda s: None)
        self.assertEqual(self.stored(), 3)                      # paid for, so kept
        self.assertEqual(len(calls), 4)                         # and nothing more was asked after the refusal

    def test_one_reply_that_raises_does_not_stop_the_scan(self):
        def ask(engine, prompt, country, tag, **kw):
            if "retry_wait" not in kw and prompt == self.cfg.prompts[0]["text"]:
                raise RuntimeError("boom")
            return GOOD, 0.001
        out = scan.run(self.cfg, self.conn, only=["chatgpt"], ask=ask, workers=2, log=lambda s: None)
        self.assertEqual(out["asked"], len([p for p in self.cfg.prompts if not p.get("paused")]))
        self.assertEqual(out["answered"], out["asked"])         # the one that failed got its second try

    def test_the_cap_holds_with_several_workers(self):
        self.cfg.max_cost = 0.01                                # ChatGPT is estimated at $0.0028: three fit, a fourth does not
        asked = []

        def ask(engine, prompt, country, tag, **kw):
            asked.append(kw.get("max_cost"))
            time.sleep(0.02)
            return GOOD, 0.0028
        out = scan.run(self.cfg, self.conn, only=["chatgpt"], ask=ask, workers=4, log=lambda s: None)
        self.assertEqual(out["asked"], 3)
        self.assertLessEqual(out["cost"], 0.01)
        self.assertEqual(set(asked), {0.01})                    # no single call may cost more than the whole cap

    def test_a_billed_short_reply_is_not_asked_twice(self):
        calls = []

        def ask(engine, prompt, country, tag, **kw):
            calls.append(prompt)
            return json.dumps({"result": {"text": "Too short."}}), 0.003
        out = scan.run(self.cfg, self.conn, only=["chatgpt"], ask=ask, workers=1, log=lambda s: None, n=3)
        self.assertEqual((len(calls), out["answered"]), (3, 0))

    def test_an_engine_that_is_down_is_left_alone(self):
        calls, said = [], []

        def ask(engine, prompt, country, tag, **kw):
            calls.append(engine)
            return ("", 0.0) if engine == "gemini" else (GOOD, 0.001)
        out = scan.run(self.cfg, self.conn, only=["chatgpt", "gemini"], ask=ask, workers=1, log=said.append, n=8)
        self.assertEqual(calls.count("gemini"), 2 * scan.DOWN)  # three misses in a row, three calm second tries, then it is left alone
        self.assertEqual(calls.count("chatgpt"), 8)             # the other engine carries on
        self.assertEqual((out["left_alone"], out["asked"]), (8 - scan.DOWN, 8 + scan.DOWN))
        rows = config.rows(self.conn, "select grade from answers where engine = 'gemini'")
        self.assertEqual(len(rows), 8)                          # every one stored as a failure, so a rerun today asks them again
        self.assertIn("kept failing", said[-1])

    def test_a_blip_at_the_start_does_not_make_the_scan_crawl(self):
        import threading
        lock, state = threading.Lock(), {"gemini": 0, "now": 0, "most": 0}

        def ask(engine, prompt, country, tag, **kw):
            with lock:
                if engine == "gemini":
                    state["gemini"] += 1
                    if state["gemini"] <= scan.DOWN:                # benched by a blip, then fine again
                        return "", 0.0
                state["now"] += 1
                if "retry_wait" in kw:
                    state["most"] = max(state["most"], state["now"])
            time.sleep(0.02)
            with lock:
                state["now"] -= 1
            return GOOD, 0.001
        out = scan.run(self.cfg, self.conn, only=["chatgpt", "gemini"], ask=ask, workers=4, log=lambda s: None)
        self.assertEqual(out["answered"], out["asked"])             # every benched question got its second try
        self.assertGreater(state["most"], 1)                        # and the second tries ran side by side

    def test_odd_bodies_count_as_no_answer(self):
        for body in ("null", "[]", '"Internal Server Error"', '{"result": "plain"}', '{"output": "text"}', '{"result": {"text": 5}}',
                     '{"result": {"text": "x", "sources": [5, {"url": 7}]}}', "not json", ""):
            for engine in engines.ENGINES:
                self.assertEqual(engines.extract(engine, body)[0], False, (engine, body))
        ok, text, urls = engines.extract("chatgpt", json.dumps({"result": {"text": LONG + " Open http://[your-server-ip]:3000/setup and **https://lumen.example/pricing**; see https://g2.example/crm!"}}))
        self.assertTrue(ok)
        self.assertEqual(urls, ["https://lumen.example/pricing", "https://g2.example/crm"])
        self.assertEqual(engines.queries("chatgpt", '{"result": "x"}'), [])

    def test_a_dropped_connection_is_a_failed_call_not_a_crash(self):
        os.environ["TREG_TOKEN"] = "test-key"
        try:
            for err in (http.client.RemoteDisconnected("closed"), ConnectionResetError("reset"), TimeoutError("slow")):
                def opener(req, timeout=0, err=err):
                    raise err
                raw, cost = engines.call("x.tool", {}, opener=opener)
                self.assertEqual((engines.extract("chatgpt", raw)[0], cost), (False, 0.0))
        finally:
            os.environ.pop("TREG_TOKEN", None)

    def test_a_partial_scan_is_not_reported_as_a_fall(self):
        qs = [p for p in self.cfg.prompts if score.why_left_out(p["text"], p["persona"], self.cfg) is None][:6]
        day1, day2 = datetime.date(2026, 11, 1), datetime.date(2026, 11, 2)
        named = lambda p: GOOD if p == qs[0]["text"] else json.dumps({"result": {"text": "Most teams go with Harborline here because the setup is quick and the price is fair for what you get."}})
        ask = lambda engine, prompt, country, tag, **kw: (named(prompt), 0.001)
        scan.run(self.cfg, self.conn, only=["chatgpt"], ask=ask, workers=1, log=lambda s: None, today=day1)
        self.cfg.prompts = qs[1:3]                              # the next day only two questions are asked, and neither names us
        scan.run(self.cfg, self.conn, only=["chatgpt"], ask=ask, workers=1, log=lambda s: None, today=day2)
        c = metrics.changes(self.conn, self.cfg)
        self.assertEqual((c["visibility"], c["visibility_before"], c["lost"]), (0.0, 0.0, []))


class OldDatabases(unittest.TestCase):
    def test_a_failed_upgrade_leaves_the_history_where_it_was(self):
        import sqlite3
        d = tempfile.mkdtemp()
        old = sqlite3.connect(str(Path(d) / config.DB))       # a layout too old to upgrade: no engine column
        old.executescript("""create table answers (id integer primary key, day text, prompt text, topic text, persona text,
            answered int, text text, brands text, urls text, cost real default 0, unique (day, prompt));
            insert into answers (day, prompt, answered, text) values ('2026-11-01', 'q', 1, 'hello');""")
        old.commit()
        old.close()
        for _ in range(2):                                      # twice: the second try must not find an empty table
            with self.assertRaises(SystemExit) as e:
                config.db(d)
            self.assertIn("left as it was", str(e.exception))
        check = sqlite3.connect(str(Path(d) / config.DB))
        self.addCleanup(check.close)
        self.assertEqual(check.execute("select count(*) from answers").fetchone()[0], 1)
        self.assertEqual(check.execute("select count(*) from sqlite_master where name in ('answers_v1', 'answers_old')").fetchone()[0], 0)
        self.assertNotIn("country", {r[1] for r in check.execute("pragma table_info(answers)")})


class ConfigMistakes(unittest.TestCase):
    BASE = '[brand]\nname = "Acme"\ndomain = "https://www.Acme.com:443/pricing"\n'

    def test_each_mistake_ends_in_one_plain_sentence(self):
        for text, needle in ((self.BASE + '[competitor]\nname = "Rival"\n', "double brackets"),
                             (self.BASE + '[[competitor]]\ndomain = "r.example"\n', "needs a name"),
                             (self.BASE + '[[prompt]]\ntopic = "x"\n', "needs a text"),
                             (self.BASE + '[scan]\nmax_cost = "one dollar"\n', "number without quotes"),
                             (self.BASE + '[scan]\nrepeats = "three"\n', "number without quotes"),
                             (self.BASE + 'aliases = "AcmeCo"\n', "list in square brackets"),
                             ('[brand]\nname = "Acme"\ndomain = 5\n', "text in quotes"),
                             ('[[brand]]\nname = "Acme"\n', "single brackets"),
                             ('[brand\nname = "Acme"\n', "has a mistake in it")):
            with self.assertRaises(SystemExit) as e:
                config.load(project(text))
            self.assertIn(needle, str(e.exception), text)

    def test_what_is_typed_loosely_is_read_sensibly(self):
        d = project("﻿" + self.BASE + 'aliases = ["", " AcmeCo "]\n')
        cfg = config.load(d)
        self.assertEqual((cfg.brand.domain, cfg.brand.aliases, cfg.max_cost), ("acme.com", ["AcmeCo"], 2.0))
        self.assertTrue(score.cites(["https://acme.com:443/pricing?x=1"], cfg.brand.domain))
        self.assertEqual(score.domain("http://[your-server]/x"), "")
        (Path(d) / config.CONFIG).write_bytes("[brand]\nname = \"Caf\xe9\"\n".encode("cp1252"))
        with self.assertRaises(SystemExit) as e:
            config.load(d)
        self.assertIn("not saved as UTF-8", str(e.exception))

    def test_add_prompt_never_damages_the_file(self):
        d = project(self.BASE + '[[prompt]]\ntext = "best café pos"\n')
        before = (Path(d) / config.CONFIG).read_bytes()
        with self.assertRaises(SystemExit):
            config.add_prompt(d, "caf\udce9 pos system")       # bytes the terminal could not decode
        self.assertEqual((Path(d) / config.CONFIG).read_bytes(), before)
        self.assertTrue(config.add_prompt(d, "which pos works offline → and syncs later"))
        self.assertIn("→", (Path(d) / config.CONFIG).read_text(encoding="utf-8"))
        self.assertEqual(len(config.load(d).prompts), 2)
        self.assertFalse((Path(d) / (config.CONFIG + ".tmp")).exists())


class HostileInput(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.cfg, self.conn = demo.build(self.dir)
        self.addCleanup(self.conn.close)

    def test_a_name_cannot_break_out_of_the_report_script(self):
        m = metrics.compute(self.conn, self.cfg, 30)
        m["trend_names"] = [n + "</script><img src=x onerror=alert(1)>" for n in m["trend_names"]]
        m["trend"] = [{k if k == "day" else k + "</script><img src=x onerror=alert(1)>": v for k, v in row.items()} for row in m["trend"]]
        page = report.render(m, research.plan(self.conn), [])
        self.assertNotIn("</script><img", page)

    def test_the_mcp_server_outlives_bad_requests(self):
        call = lambda name, args: mcp.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": name, "arguments": args}}, self.dir)
        for args in ({"days": None}, {"days": 99999999}, {"days": "30"}, {"days": {"a": 1}}):
            reply = call("get_overview", args)
            self.assertIn("result", reply, args)
        for args in ("x", [1], [], 0):                      # arguments that are not an object are the protocol's mistake
            self.assertEqual(call("get_overview", args)["error"]["code"], -32602, args)
        self.assertTrue(call("get_overview", {"days": {"a": 1}})["result"]["isError"])
        self.assertFalse(call("get_overview", {"days": None})["result"]["isError"])
        self.assertEqual(mcp.handle([1, 2], self.dir)["error"]["code"], -32600)
        self.assertEqual(mcp.handle({"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": "x"}, self.dir)["error"]["code"], -32602)

    def test_page_reads_work_where_dns_is_restricted(self):
        """An agent's sandbox often has no DNS, or points every name at its own proxy. A plain name is then allowed, so
        the page can be read through that proxy. An address written out, a name the sandbox resolves differently, and
        every name on a machine whose DNS works stay judged as before."""
        real = research._resolve
        try:
            def no_dns(host, port, **kw):
                raise socket.gaierror("no DNS here")
            research._resolve = no_dns
            self.assertTrue(research._public("https://example.org/page"))
            for url in ("http://127.1/", "http://10.0.0.5/", "http://0x7f.0.0.1/", "http://[::1]/", "http://localhost/", "http://exa mple.com/", "http://nodots/"):
                self.assertFalse(research._public(url), url)
            research._resolve = lambda host, port, **kw: [(2, 1, 6, "", ("10.1.1.1", port))]            # every name goes to the proxy
            self.assertTrue(research._public("https://example.org/"))
            self.assertFalse(research._public("http://10.1.1.1/"))
            research._resolve = lambda host, port, **kw: [(2, 1, 6, "", ("10.1.1.1" if host == research._SENTINEL else "10.2.2.2", port))]
            self.assertFalse(research._public("https://intranet.corp/"))        # resolved differently: a private host
            research._resolve = lambda host, port, **kw: [(2, 1, 6, "", ("93.184.215.14" if host == research._SENTINEL else "10.2.2.2", port))]
            self.assertFalse(research._public("https://intranet.corp/"))        # DNS works here, and this name is private
        finally:
            research._resolve = real

    def test_page_reads_stay_on_the_open_web_and_stay_fast(self):
        for url in ("file:///etc/passwd", "http://localhost/x", "http://127.0.0.1:8080/", "http://169.254.169.254/latest", "http://10.0.0.5/", "ftp://example.com/x", "http://exa mple.com/"):
            self.assertEqual(research._get(url), (0, ""), url)
        real = research._resolve
        try:
            research._resolve = lambda host, port, **kw: [(2, 1, 6, "", ("93.184.215.14", port))]
            self.assertTrue(research._public("https://example.com/page"))
            research._resolve = lambda host, port, **kw: [(2, 1, 6, "", ("93.184.215.14" if host == research._SENTINEL else "127.0.0.1", port))]
            self.assertFalse(research._public("https://localtest.me/"))          # a name that points home, where DNS works
        finally:
            research._resolve = real
        for url in ("http://127.1/", "http://0x7f.0.0.1/", "http://2130706433/"):  # home, written another way
            self.assertFalse(research._public(url), url)
        page = "<h1>Best CRM</h1>" + "<script>var a = 1;" * 20000 + "<h1>unclosed" * 2000
        start = time.time()
        facts = research.page_facts("https://x.example/", self.cfg, get=lambda url: (200, page))
        self.assertLess(time.time() - start, 2)
        self.assertEqual(facts["headings"], ["Best CRM"])
        self.assertEqual(research._strip("a<script>x</script>b<style>y</style>c<svg><path/></svg>d").split(), ["a", "b", "c", "d"])
        for page in ("<" * 300_000, "dateModified" * 50_000, "<h1" * 100_000):
            start = time.time()
            research.page_facts("https://x.example/", self.cfg, get=lambda url, page=page: (200, page))
            self.assertLess(time.time() - start, 2, page[:12])

    def test_a_repository_pages_frame_is_not_a_section_to_copy(self):
        repo = ("<h2>Navigation Menu</h2><h2><span>About</span></h2><h2>History</h2><h2>Folders and files</h2><h2>Repository files navigation</h2>"
                "<h1>Widgetry</h1><h2><a href='#install'>Install</a></h2><h2><span>Releases</span></h2><h2><span>Used by</span></h2>"
                "<h2><span>Contributors</span></h2><h2><span>Languages</span></h2><h2>Footer</h2>")
        facts = research.page_facts("https://code.example/acme/widgetry", self.cfg, get=lambda url: (200, repo))
        self.assertEqual(facts["headings"], ["Widgetry", "Install"])

    def test_the_site_check_does_not_guess(self):
        shell = "<!doctype html><html><body><div id=app></div></body></html>"
        spa = research.audit_site("x.example", get=lambda url: (200, shell))
        self.assertEqual((spa["llms_txt"][0], spa["robots"][1]), (False, "no robots.txt, nothing blocked"))
        down = research.audit_site("x.example", get=lambda url: (403, ""))
        self.assertTrue(all(ok is None for ok, _ in down.values()))
        self.conn.execute("delete from site")
        research.save_audit(self.conn, down)
        self.assertEqual(config.rows(self.conn, "select * from site"), [])      # nothing judged, so no action is written

    def test_slack_text_is_escaped(self):
        m = metrics.compute(self.conn, self.cfg, 30)
        m["brand"] = "Lumen <!channel>"
        body = notify.payload(m, [], "javascript:alert(1)")
        self.assertNotIn("<!channel>", body["text"])            # the header block is plain text, which Slack never parses
        self.assertNotIn("Open the report", json.dumps(body))
        self.assertIn("<https://x.example/r?a=1&amp;b=2|Open the report>", json.dumps(notify.payload(m, [], "https://x.example/r?a=1&b=2")))


class CommandLine(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.cfg, self.conn = demo.build(self.dir)
        self.addCleanup(self.conn.close)
        self.key = os.environ.get("TREG_TOKEN")                 # a fake key, so a paid command gets past the key check here
        os.environ["TREG_TOKEN"] = "test-key"
        self.addCleanup(lambda: os.environ.update({"TREG_TOKEN": self.key}) if self.key else os.environ.pop("TREG_TOKEN", None))
        os.environ.pop(notify.ENV, None)
        self.sent, self.real_post = [], notify.post
        notify.post = lambda url, body, opener=None, kind="slack": self.sent.append(url) or 200

    def tearDown(self):
        notify.post = self.real_post
        os.environ.pop(notify.ENV, None)

    def test_a_scan_states_its_price_before_it_asks(self):
        seen, real = [], scan.run
        scan.run = lambda cfg, conn, only=None, judge=False, **kw: seen.append(only) or {}
        self.assertIn("Nothing new to ask", cli._price(self.cfg, 0, 0.0))  # a second run the same day says so
        self.conn.execute("delete from answers")
        self.conn.commit()
        try:
            code, out = run("-C", self.dir, "scan", "--sample", "2", "--engines", "chatgpt, perplexity,chatgpt")
        finally:
            scan.run = real
        self.assertEqual((code, seen), (0, [["chatgpt", "perplexity"]]))        # spaces and repeats in the list are fine
        self.assertIn("Asking for 4 answers, about $0.01 through Treg (cap $", out)
        self.cfg.max_cost = 0.5
        self.assertIn("To run all of it set max_cost = ", cli._price(self.cfg, 300, 1.275))
        self.assertIn("Nothing was asked", run("-C", self.dir, "scan", "--dry-run")[1])

    def test_bad_arguments_are_refused_plainly(self):
        for argv in (["scan", "--sample", "0"], ["discover", "--days", "999999999"], ["report", "--days", "12"]):
            with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
                cli.main(["-C", self.dir] + argv)
        for argv, needle in ((["-C", str(Path(self.dir) / "nowhere"), "status"], "There is no folder"),
                             (["-C", self.dir, "init", "--city", "Leeds"], "--example"),
                             (["-C", self.dir, "init", "--no-draft"], "--site"),
                             (["-C", self.dir, "action", "x", "--url", "https://a.example"], "--status shipped")):
            with self.assertRaises(SystemExit) as e:
                cli.main(argv)
            self.assertIn(needle, str(e.exception))
        bad = Path(self.dir) / "draft.md"
        bad.write_bytes("caf\xe9".encode("cp1252"))
        page = research.plan(self.conn, kind="write")[0]["id"]
        with self.assertRaises(SystemExit) as e:
            cli.main(["-C", self.dir, "check", str(bad), "--for", page])
        self.assertIn("UTF-8", str(e.exception))

    def test_reading_never_posts_and_slack_trouble_never_fails_a_run(self):
        os.environ[notify.ENV] = "https://hooks.slack.example/T/B/x"
        run("-C", self.dir, "changes")
        self.assertEqual(self.sent, [])
        run("-C", self.dir, "changes", "--slack-webhook", "https://hooks.slack.example/T/B/y")
        self.assertEqual(self.sent, ["https://hooks.slack.example/T/B/y"])

        def refuse(url, body, opener=None, kind="slack"):
            raise SystemExit("Slack refused the message (404).")
        notify.post, real_run, real_audit = refuse, scan.run, research.audit_site
        scan.run, research.audit_site = (lambda *a, **k: {}), (lambda domain: {})
        try:
            code, out = run("-C", self.dir, "run")
        finally:
            scan.run, research.audit_site = real_run, real_audit
        self.assertEqual(code, 0)
        self.assertIn("Not posted to Slack.", out)

    def test_export_includes_every_answer(self):
        code, out = run("-C", self.dir, "export", "--out", "csv")
        self.assertIn("answers.csv", out)
        lines = (Path(self.dir) / "csv" / "answers.csv").read_text(encoding="utf-8").splitlines()
        self.assertTrue(lines[0].startswith("day,engine,question"))
        self.assertGreater(len(lines), 100)

    def test_the_key_file_is_ignored_in_a_folder_that_already_has_a_gitignore(self):
        d = tempfile.mkdtemp()
        (Path(d) / ".gitignore").write_text("node_modules/", encoding="utf-8")
        run("-C", d, "init")
        self.assertEqual((Path(d) / ".gitignore").read_text(encoding="utf-8").splitlines(), ["node_modules/", ".env", ".mcp.json", ".cursor/mcp.json", ".vscode/mcp.json"])
        run("-C", d, "init")
        self.assertEqual((Path(d) / ".gitignore").read_text(encoding="utf-8").count(".env"), 1)
        self.assertIn("still has the template's placeholders", run("-C", d, "doctor")[1])
        new = Path(d) / "made" / "for-me"
        self.assertEqual(run("-C", str(new), "init")[0], 0)                     # init makes the folder it is pointed at
        self.assertTrue((new / config.CONFIG).exists())

    def test_paid_steps_are_marked_for_agents(self):
        self.conn.execute("delete from answers")
        self.conn.commit()
        first = build.next_steps(self.conn, self.cfg)[0]
        self.assertEqual((first["paid"], first["command"]), (True, "marmalade scan --sample 10 --engines chatgpt,overview,perplexity"))
        self.assertGreater(first["cost"], 0)
        self.assertIn("(paid: about $", build.next_text([first]))
        self.assertIn("spends the user's money", mcp.TOOLS["recommend_next_steps"][0])

    def test_schedules_survive_folders_with_spaces_and_failed_steps(self):
        d = Path(tempfile.mkdtemp()) / "my project"
        d.mkdir()
        self.assertIn(f"cd '{d.resolve()}' && ", schedule.cron_line(d))
        self.assertIsInstance(schedule.program(), list)
        flow = schedule.github_workflow()
        self.assertEqual(flow.count("if: always()"), 2)
        self.assertIn('if [ -f "$f" ]; then git add -f "$f"; fi', flow)

    def test_the_install_that_is_running_is_the_one_written_down(self):
        venv = Path(tempfile.mkdtemp())
        for name in ("marmalade", "python"):
            (venv / name).write_text("#!/bin/sh\n")
            (venv / name).chmod(0o755)
        older = mock.patch.object(shutil, "which", return_value="/usr/local/bin/marmalade")
        with older, mock.patch.object(sys, "argv", [str(venv / "marmalade")]):
            self.assertEqual(schedule.program(), [str(venv / "marmalade")])
        with older, mock.patch.object(sys, "argv", ["-m"]), mock.patch.object(sys, "executable", str(venv / "python")):
            self.assertEqual(schedule.program(), [str(venv / "marmalade")])
        (venv / "marmalade").unlink()
        with older, mock.patch.object(sys, "argv", ["-m"]), mock.patch.object(sys, "executable", str(venv / "python")):
            self.assertEqual(schedule.program(), [os.path.abspath("/usr/local/bin/marmalade")])

    def test_the_first_real_question_replaces_the_placeholder(self):
        d = tempfile.mkdtemp()
        run("-C", d, "init", "--no-agents")
        path = Path(d) / config.CONFIG
        self.assertIn(config.PLACEHOLDER, path.read_text(encoding="utf-8"))
        before = path.read_text(encoding="utf-8").split("[[prompt]]")[0]
        out = run("-C", d, "add-prompt", "help desk for a small team")[1]
        self.assertIn("Removed the template's placeholder question.", out)
        self.assertEqual([p["text"] for p in config.load(d).prompts], ["help desk for a small team"])
        self.assertTrue(path.read_text(encoding="utf-8").startswith(before))
        self.assertNotIn("Removed", run("-C", d, "add-prompt", "help desk that works offline")[1])

    def test_the_demo_says_where_to_go_next(self):
        d = tempfile.mkdtemp()
        self.assertIn("marmalade next", run("-C", d, "demo")[1])
        self.assertIn("all of it paid to Treg", run("cost")[1])
        self.assertTrue(cli.overview().startswith("Marmalade: "))
        self.assertNotIn("?.", cli.reference_markdown())


if __name__ == "__main__":
    unittest.main()
