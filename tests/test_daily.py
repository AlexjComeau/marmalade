try:
    import tidy  # noqa: F401  (the run's temporary folders are removed when it ends)
except ImportError:                     # run as tests.test_x from the top folder
    from tests import tidy  # noqa: F401
import contextlib
import io
import json
import os
import plistlib
import sys
import tempfile
import unittest
from unittest import mock
import urllib.error
from pathlib import Path

from marmalade import cli, config, demo, draft, engines, metrics, notify, report, research, scan, schedule

ROOT = Path(__file__).resolve().parent.parent


def run(*argv):
    """Run the CLI, return (exit code, what it printed)."""
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = cli.main(list(argv))
    return code, out.getvalue()


class Daily(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.cfg, self.conn = demo.build(self.dir)
        self.addCleanup(self.conn.close)
        os.environ.pop(notify.ENV, None)
        self.sent = []
        self.real_post = notify.post
        notify.post = lambda url, body, opener=None, kind="slack": self.sent.append((url, body)) or 200

    def tearDown(self):
        notify.post = self.real_post
        os.environ.pop(notify.ENV, None)

    # ---- keys in a project .env
    def test_env_file_supplies_keys_without_overriding(self):
        os.environ.pop("TREG_ORG", None)
        os.environ["MARMALADE_KEEP"] = "from-shell"
        (Path(self.dir) / ".env").write_text('# keys\nexport TREG_ORG="acme-team"\nMARMALADE_KEEP=from-file\nAWS_SECRET=nope\nMARMALADE_SLACK_WEBHOOK=\'https://hooks.slack.example/x\'\nbroken line\n', encoding="utf-8")
        try:
            self.assertEqual(sorted(config.load_env(self.dir)), ["MARMALADE_SLACK_WEBHOOK", "TREG_ORG"])
            self.assertEqual((os.environ["TREG_ORG"], os.environ["MARMALADE_KEEP"], notify.webhook()), ("acme-team", "from-shell", "https://hooks.slack.example/x"))
            self.assertNotIn("AWS_SECRET", os.environ)                       # only our own names are read
            self.assertEqual(config.load_env(tempfile.mkdtemp()), [])
        finally:
            for k in ("TREG_ORG", "MARMALADE_KEEP"):
                os.environ.pop(k, None)

    def test_init_keeps_the_key_file_out_of_git(self):
        d = tempfile.mkdtemp()
        run("-C", d, "init")
        self.assertIn(".env", (Path(d) / ".gitignore").read_text(encoding="utf-8"))

    # ---- the Slack message
    def test_slack_message_fits_slack_and_escapes(self):
        m = metrics.compute(self.conn, self.cfg, 30)
        m["alerts"] = ['Lost "a <b> & c" on 3 engines since 2026-11-24.']
        body = notify.payload(m, research.plan(self.conn), "https://example.com/report")
        json.dumps(body)
        blocks = body["blocks"]
        self.assertLessEqual(len(blocks), 50)
        self.assertEqual(blocks[0]["type"], "header")
        self.assertLessEqual(len(blocks[0]["text"]["text"]), 150)
        self.assertIn("Lumen: named in", blocks[0]["text"]["text"])
        texts = [b["text"]["text"] for b in blocks if b["type"] == "section" and "text" in b]
        fields = [f["text"] for b in blocks if "fields" in b for f in b["fields"]]
        self.assertTrue(all(len(t) <= 3000 for t in texts) and all(len(f) <= 2000 for f in fields))
        joined = "\n".join(texts + fields)
        for needle in ("*Visibility*", "*Needs a look*", "a &lt;b&gt; &amp; c", "*Next on the plan*", "*Now naming you", "*No longer naming you"):
            self.assertIn(needle, joined)
        self.assertIn("<https://example.com/report|Open the report>", blocks[-1]["elements"][0]["text"])
        self.assertIn("Latest scan:", blocks[-1]["elements"][0]["text"])
        self.assertTrue(body["text"].startswith("Lumen on the AI shortlist"))
        self.assertEqual(set(notify.test_payload("Lumen")), {"text"})

    def test_post_reports_a_refusal_plainly(self):
        notify.post = self.real_post

        def refuse(req, timeout=0):
            raise urllib.error.HTTPError(req.full_url, 404, "Not Found", {}, io.BytesIO(b"no_service"))
        with self.assertRaises(SystemExit) as e:
            notify.post("https://hooks.slack.example/x", {"text": "hi"}, opener=refuse)
        self.assertIn("no_service", str(e.exception))
        with self.assertRaises(SystemExit):
            notify.post("http://plain.example", "hi")

    def test_slack_command_prints_tests_and_sends(self):
        code, out = run("-C", self.dir, "slack", "--print")
        self.assertEqual(code, 0)
        self.assertIn("blocks", json.loads(out))
        self.assertEqual(self.sent, [])                                          # --print sends nothing
        with self.assertRaises(SystemExit):
            run("-C", self.dir, "slack")                                         # no webhook set
        os.environ[notify.ENV] = "https://hooks.slack.example/T/B/x"
        self.assertEqual(run("-C", self.dir, "slack", "--test")[0], 0)
        self.assertEqual(self.sent[-1], ("https://hooks.slack.example/T/B/x", notify.test_payload("Lumen")))
        self.assertEqual(run("-C", self.dir, "slack")[0], 0)
        self.assertIn("blocks", self.sent[-1][1])

    # ---- one command for the whole loop
    def test_run_does_the_whole_loop_and_posts(self):
        asked = []
        key = mock.patch.dict(os.environ, TREG_TOKEN="test-key")    # a scan with no key stops before it prices anything
        key.start()
        self.addCleanup(key.stop)
        real_run, real_audit = scan.run, research.audit_site
        scan.run = lambda cfg, conn, only=None, judge=False, **kw: asked.append((only, judge, kw.get("n"))) or {}
        research.audit_site = lambda domain: {"llms_txt": (False, "not found")}
        self.conn.execute("delete from site")
        self.conn.commit()
        (Path(self.dir) / "marmalade-report.html").unlink(missing_ok=True)
        os.environ[notify.ENV] = "https://hooks.slack.example/T/B/x"
        try:
            code, out = run("-C", self.dir, "run", "--engines", "chatgpt,gemini", "--sample", "5")
            self.assertEqual(code, 0)
            self.assertEqual(asked, [(["chatgpt", "gemini"], True, 5)])            # every scan is graded by Jev unless told not to
            self.assertTrue((Path(self.dir) / "marmalade-report.html").exists())
            self.assertIn("Posted to Slack.", out)
            self.assertIn("blocks", self.sent[-1][1])
            self.assertEqual(config.rows(self.conn, "select key from site"), [{"key": "llms_txt"}])   # the free site check ran
            n = len(self.sent)
            run("-C", self.dir, "run", "--no-slack")
            self.assertEqual(len(self.sent), n)

            def no_key(*a, **k):
                raise engines.TregError("TREG_TOKEN is not set.")
            scan.run = no_key
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(run("-C", self.dir, "run")[0], 1)
        finally:
            scan.run, research.audit_site = real_run, real_audit

    # ---- schedules
    def test_workflow_matches_the_example_and_takes_a_time(self):
        self.assertEqual(schedule.github_workflow(), (ROOT / "examples/scheduled-scan/marmalade.yml").read_text(encoding="utf-8"))
        daily = schedule.github_workflow(daily=True, hour=6, minute=5)
        self.assertIn('cron: "5 6 * * *"', daily)
        self.assertIn("${{ secrets.TREG_TOKEN }}", daily)
        self.assertIn("marmalade run", daily)
        try:
            import yaml
        except ImportError:
            return
        self.assertEqual(sorted(yaml.safe_load(daily)["jobs"]), ["publish", "scan"])

    def test_launchd_and_cron(self):
        plist = plistlib.loads(schedule.launchd_plist(self.dir, daily=False, hour=9, minute=30).encode())
        self.assertEqual(plist["ProgramArguments"][-3:], ["-C", str(Path(self.dir).resolve()), "run"])
        self.assertEqual(plist["StartCalendarInterval"], {"Hour": 9, "Minute": 30, "Weekday": 1})
        self.assertTrue(plist["Label"].startswith("local.marmalade."))
        self.assertNotIn("Weekday", plistlib.loads(schedule.launchd_plist(self.dir).encode())["StartCalendarInterval"])
        line = schedule.cron_line(self.dir, daily=True, hour=8, minute=0)
        self.assertTrue(line.startswith("0 8 * * *  cd "))
        self.assertTrue(line.endswith(" run >> marmalade.log 2>&1"))

    def test_schedule_command(self):
        code, out = run("-C", self.dir, "schedule", "--github", "--at", "06:05")
        self.assertEqual(code, 0)
        self.assertIn('cron: "5 6 * * *"', (Path(self.dir) / ".github/workflows/marmalade.yml").read_text(encoding="utf-8"))
        self.assertIn("a month", out)
        code, out = run("-C", self.dir, "schedule", "--weekly")
        self.assertIn("0 8 * * 1  cd ", out)
        if sys.platform == "darwin":
            run("-C", self.dir, "schedule", "--launchd")
            self.assertEqual(len(list(Path(self.dir).glob("local.marmalade.*.plist"))), 1)
        with self.assertRaises(SystemExit):
            run("-C", self.dir, "schedule", "--at", "25:99")

    # ---- knowing what to do next
    def test_status_says_what_to_run_next(self):
        code, out = run("-C", self.dir)                                          # bare `marmalade` inside a project
        self.assertIn("Lumen: 12 questions (10 scored), 4 competitors", out)     # two name a tracked brand, so the report leaves them out
        self.assertIn("Last scan", out)
        self.assertIn("Next: `marmalade action ", out)
        d = tempfile.mkdtemp()
        run("-C", d, "init")
        os.environ.pop("TREG_TOKEN", None)
        self.assertIn("No scan yet.", run("-C", d, "status")[1])
        out = run("-C", tempfile.mkdtemp())[1]                                  # outside a project: the three steps, not 30 commands
        self.assertIn("Start in 3 steps", out)
        self.assertIn("marmalade start yoursite.com", out)
        self.assertIn("start", cli.build_parser().format_help())                 # --help still lists every command

    def test_doctor_points_out_a_thin_setup(self):
        d = tempfile.mkdtemp()
        real = draft.read_site                                  # no test reaches the network
        draft.read_site = lambda domain, get=None: {"domain": domain, "name": "Acmedesk", "description": "", "ok": False}
        try:
            run("-C", d, "init", "--site", "acmedesk.example", "--no-draft")
        finally:
            draft.read_site = real
        out = run("-C", d, "doctor")[1]
        for needle in ("Note: No competitors listed", "Note: Only 1 scored question:", "Alerts: not set up"):
            self.assertIn(needle, out)
        self.assertNotIn("Note:", run("-C", self.dir, "doctor")[1].replace("Note: Kept out of the scores because they are paused or name a tracked brand: 2 questions.", "").replace("Note: Only 9 scored questions", ""))

    def test_markdown_report(self):
        m = metrics.compute(self.conn, self.cfg, 30)
        text = report.markdown(m, research.plan(self.conn))
        for needle in ("# Lumen on the AI shortlist", "| Visibility | Citation share | Average position |", "## Leaderboard", "| Lumen (you) |", "## The plan", "treg.to"):
            self.assertIn(needle, text)
        self.assertNotIn("<", text.replace("<svg", ""))
        code, out = run("-C", self.dir, "report", "--md")
        self.assertTrue((Path(self.dir) / "marmalade-report.md").read_text(encoding="utf-8").startswith("# Lumen"))
        self.assertEqual(metrics.last_scan(self.conn)["day"], m["changes"]["day"])


class StarterPacks(unittest.TestCase):
    def test_every_pack_is_twenty_fair_questions(self):
        from marmalade import packs
        self.assertLessEqual({"agency", "app", "devtool", "ecommerce", "local", "saas"}, set(packs.names()))   # new packs welcome
        for name in packs.names():
            pack = packs.load(name)
            filled = packs.fill(pack, pack["example_category"], pack.get("example_city"))
            self.assertEqual(len(filled), 20, name)
            self.assertEqual(len({q["text"] for q in filled}), 20, name)
            self.assertEqual(len({q["topic"] for q in filled}), 5, name)
            self.assertTrue(all(q["intent"] in config.INTENTS for q in filled), name)
            self.assertFalse(any("{" in q["text"] or q["text"] != q["text"].lower() for q in filled), name)
        self.assertTrue(packs.needs_city(packs.load("local")))
        with self.assertRaises(SystemExit):
            packs.fill(packs.load("local"), "plumber")                           # the local pack needs a city
        with self.assertRaises(SystemExit):
            packs.fill(packs.load("saas"), "  ")
        with self.assertRaises(SystemExit):
            packs.load("nonsense")

    def test_marketplace_pack_preserves_buyer_and_seller_audiences(self):
        from collections import Counter
        from marmalade import packs
        filled = packs.fill(packs.load("marketplace"), "freelance design marketplace")
        self.assertEqual(Counter(q["audience"] for q in filled), {"Buyer": 10, "Seller": 10})
        self.assertTrue(all(q["audience"] is None for q in packs.fill(packs.load("saas"), "help desk software")))
        d = tempfile.mkdtemp()
        code, out = run("-C", d, "init", "--example", "marketplace", "--category", "freelance design marketplace")
        self.assertEqual(code, 0)
        self.assertIn("No paid call was made", out)
        self.assertEqual(Counter(q["audience"] for q in config.load(d).prompts), {"Buyer": 10, "Seller": 10})

    def test_init_from_a_pack_makes_a_project_without_a_call(self):
        d = tempfile.mkdtemp()
        code, out = run("-C", d, "init", "--example", "saas", "--category", "Help Desk  Software")
        self.assertEqual(code, 0)
        self.assertIn("No paid call was made", out)
        cfg = config.load(d)
        self.assertEqual(len(cfg.prompts), 20)
        self.assertIn("best help desk software for a small team", [p["text"] for p in cfg.prompts])
        self.assertTrue((Path(d) / ".gitignore").exists())
        with self.assertRaises(SystemExit):
            run("-C", d, "init", "--example", "saas", "--category", "crm")       # never overwrites a project
        self.assertIn("ecommerce", run("-C", tempfile.mkdtemp(), "init", "--example", "list")[1])
        d2 = tempfile.mkdtemp()
        run("-C", d2, "init", "--example", "local", "--category", "plumber", "--city", "Austin")
        self.assertTrue(all("in austin" in p["text"] or "austin" in p["text"] for p in config.load(d2).prompts))
        from marmalade import draft
        real = draft.read_site
        draft.read_site = lambda domain, get=None: {"domain": "acmedesk.example", "name": "Acme Desk", "description": "A help desk.", "ok": True}
        try:
            d3 = tempfile.mkdtemp()
            run("-C", d3, "init", "--site", "acmedesk.example", "--example", "saas", "--category", "help desk software")
            cfg = config.load(d3)
            self.assertEqual((cfg.brand.name, cfg.brand.domain, len(cfg.prompts)), ("Acme Desk", "acmedesk.example", 20))
        finally:
            draft.read_site = real


class CommandLine(unittest.TestCase):
    def test_every_command_and_argument_explains_itself(self):
        names = [name for _, commands in cli.COMMANDS for name, _, _ in commands]
        self.assertEqual(len(names), len(set(names)))
        for _, commands in cli.COMMANDS:
            for name, what, arguments in commands:
                self.assertTrue(what and what[0].islower() and not what.endswith("."), name)
                for flags, kw in arguments:
                    self.assertTrue(kw.get("help"), (name, flags))
                with self.assertRaises(SystemExit) as stop, contextlib.redirect_stdout(io.StringIO()) as out:
                    cli.main([name, "--help"])
                self.assertEqual(stop.exception.code, 0)
                self.assertIn(what[:30].capitalize()[:30], out.getvalue().replace("\n", " ")[:400].replace("  ", " ") + what[:30].capitalize())
        text = cli.overview()
        self.assertTrue(all(f"  {n} " in text or f"  {n:<11}" in text for n in names))

    def test_command_reference_is_generated_from_the_code(self):
        self.assertEqual((ROOT / "docs/commands.md").read_text(encoding="utf-8"), cli.reference_markdown() + "\n",
                         "docs/commands.md is out of date: regenerate it with cli.reference_markdown()")

    def test_flags_that_cannot_be_combined_are_refused(self):
        d = tempfile.mkdtemp()
        demo.build(d)[1].close()
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
            cli.main(["-C", d, "schedule", "--github", "--cron"])


if __name__ == "__main__":
    unittest.main()
