"""Agency Mode: the workspace, adding clients, the spend caps, HQ, the prospect snapshot and the agency's brand on
client reports. No network and no spend: every call out is stubbed, and the demo agency is fictional."""
try:
    import tidy  # noqa: F401  (the run's temporary folders are removed when it ends)
except ImportError:
    from tests import tidy  # noqa: F401
import contextlib
import datetime
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from marmalade import cli, config, draft, engines, mcp, notify, report, research, scan, score, services
from marmalade.agency import commands, demo, hq, pitch, workspace

DAY = datetime.date.today()                 # the reports read the last 30 days up to today, so the demo is built to today
NEXT = DAY + datetime.timedelta(days=1)     # a scan planned for tomorrow has every question still to ask
SITE = lambda d: {"domain": d, "name": d.split(".")[0].title(), "description": "A fictional business", "ok": True}
DRAFTED = {"description": "A fictional business.",
           "rivals": [config.Brand("Harborline", "harborline.example"), config.Brand("Pipewell", "pipewell.example")],
           "audiences": ["owners"],
           "prompts": [{"text": f"best shop for item number {n}", "topic": "Shops", "persona": "shopper", "intent": "shortlist", "audience": None}
                       for n in range(2, 14)]}
NO_AGENT = {v: "" for v in (*cli.AGENT_MARKERS, "OPENCODE_TERMINAL")}


def run(*argv, env=None):
    out = io.StringIO()
    with mock.patch.dict(os.environ, {**NO_AGENT, **(env or {})}), contextlib.redirect_stdout(out):
        code = cli.main(list(argv))
    return code, out.getvalue()


class Workspace(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())

    def test_init_writes_the_workspace_and_load_reads_it(self):
        code, out = run("-C", str(self.root), "agency", "init", "Bright Agency")
        self.assertEqual(code, 0)
        for name in ("agency.toml", "AGENTS.md", "clients", "pitches", ".gitignore"):
            self.assertTrue((self.root / name).exists(), name)
        self.assertIn("**/.env", (self.root / ".gitignore").read_text(encoding="utf-8"))
        a = workspace.load(self.root)
        self.assertEqual((a.name, a.monthly_cap, a.per_client_cap, a.whitelabel, a.clients), ("Bright Agency", 100.0, 10.0, False, []))
        with self.assertRaises(SystemExit):                          # never over an agency already here
            workspace.init(self.root, "Again")

    def test_a_mistake_in_agency_toml_stops_with_the_line_to_fix(self):
        workspace.init(self.root, "Bright")
        base = (self.root / "agency.toml").read_text(encoding="utf-8")
        cases = [('colour = ""', 'colour = "orange"', "hex colour"),
                 ("monthly_cap = 100.00", "monthly_cap = -1", "0 or more")]
        for old, new, says in cases:
            (self.root / "agency.toml").write_text(base.replace(old, new, 1), encoding="utf-8")
            with self.assertRaises(SystemExit) as err:
                workspace.load(self.root)
            self.assertIn(says, str(err.exception))
        client = '\n[[client]]\nfolder = "{f}"\nname = "A"\nstatus = "{s}"\nrenews = "{r}"\n'
        for f, s, r, says in [("../elsewhere", "active", "", "inside this workspace"), ("clients/a", "gone", "", "must be one of"),
                              ("clients/a", "active", "soon", "YYYY-MM-DD")]:
            (self.root / "agency.toml").write_text(base + client.format(f=f, s=s, r=r), encoding="utf-8")
            with self.assertRaises(SystemExit) as err:
                workspace.load(self.root)
            self.assertIn(says, str(err.exception))
        (self.root / "agency.toml").write_text(base + client.format(f="clients/a", s="active", r="") * 2, encoding="utf-8")
        with self.assertRaises(SystemExit) as err:
            workspace.load(self.root)
        self.assertIn("twice", str(err.exception))

    def test_commands_outside_a_workspace_point_at_init_or_at_the_workspace_above(self):
        with self.assertRaises(SystemExit) as err:
            run("-C", str(self.root), "agency", "hq")
        self.assertIn("agency init", str(err.exception))
        workspace.init(self.root, "Bright")
        (self.root / "clients" / "x").mkdir()
        with self.assertRaises(SystemExit) as err:
            run("-C", str(self.root / "clients" / "x"), "agency", "hq")
        self.assertIn(str(self.root.resolve()), str(err.exception))

    def test_the_logo_is_inlined_only_when_it_is_a_small_image_inside_the_workspace(self):
        workspace.init(self.root, "Bright")
        a = workspace.load(self.root)
        a.logo = "logo.png"
        self.assertEqual(workspace.logo_uri(a), "")                    # not there yet
        (self.root / "logo.png").write_bytes(b"\x89PNG\r\n\x1a\n" + b"0" * 64)
        self.assertTrue(workspace.logo_uri(a).startswith("data:image/png;base64,"))
        a.logo = "../logo.png"
        self.assertEqual(workspace.logo_uri(a), "")
        a.logo = "notes.txt"
        (self.root / "notes.txt").write_text("hi", encoding="utf-8")
        self.assertEqual(workspace.logo_uri(a), "")


class AddClients(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        workspace.init(self.root, "Bright")
        self.read = mock.patch.object(draft, "read_site", side_effect=SITE).start()
        self.addCleanup(mock.patch.stopall)

    def test_with_no_key_and_no_agent_a_client_is_set_up_from_its_home_page_free(self):
        with mock.patch.object(draft, "draft") as drafting:
            code, out = run("-C", str(self.root), "agency", "add", "acme.example", "--name", "Acme Co", "--owner", "sam", "--retainer", "2500",
                            "--renews", "2027-01-20", env={"TREG_TOKEN": ""})
        self.assertEqual(code, 0, out)
        drafting.assert_not_called()
        c = workspace.load(self.root).clients[0]
        self.assertEqual((c.folder, c.name, c.owner, c.retainer, c.renews), ("clients/acme-example", "Acme Co", "sam", 2500.0, datetime.date(2027, 1, 20)))
        self.assertTrue(config.has_placeholders(config.load(c.path)))
        code, out = run("-C", str(self.root), "agency", "add", "acme.example", env={"TREG_TOKEN": ""})
        self.assertIn("already a client", out)
        self.assertEqual(len(workspace.load(self.root).clients), 1)

    def test_drafting_through_treg_waits_for_a_yes_and_a_csv_carries_each_clients_details(self):
        csv_file = self.root / "book.csv"
        csv_file.write_text("Domain,Name,Owner,Retainer,Renews\nacme.example,Acme Ltd,maya,4000,2027-02-01\nbolt.example,,jo,,not a date\n", encoding="utf-8")
        with mock.patch.object(draft, "draft", return_value=(DRAFTED, 0.004)) as drafting:
            code, out = run("-C", str(self.root), "agency", "add", str(csv_file), env={"TREG_TOKEN": "trg_test"})
            self.assertEqual(code, 0)
            drafting.assert_not_called()                               # an agent or a script spends nothing without --yes
            self.assertIn("--yes", out)
            self.assertEqual(workspace.load(self.root).clients, [])
            code, out = run("-C", str(self.root), "agency", "add", str(csv_file), "--yes", env={"TREG_TOKEN": "trg_test"})
        self.assertEqual(code, 0, out)
        self.assertEqual(drafting.call_count, 2)
        acme, bolt = workspace.load(self.root).clients
        self.assertEqual((acme.name, acme.owner, acme.retainer, acme.renews), ("Acme Ltd", "maya", 4000.0, datetime.date(2027, 2, 1)))
        self.assertEqual((bolt.name, bolt.renews), ("Bolt", None))
        self.assertIn("not YYYY-MM-DD", out)
        cfg = config.load(acme.path)
        self.assertEqual(len(cfg.prompts), 12)
        self.assertFalse(config.has_placeholders(cfg))


class Caps(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp()) / "agency"
        self.agency = demo.build(self.root, today=DAY)

    def plan(self, **caps):
        for k, v in caps.items():
            setattr(self.agency, k, v)
        with mock.patch.dict(os.environ, {"TREG_TOKEN": "trg_test"}):
            rows, total = commands._plan_run(self.root, self.agency, today=NEXT)
        return {r["client"].name: r for r in rows}, total

    def test_only_active_clients_are_planned_and_each_keeps_its_cap(self):
        rows, total = self.plan()
        self.assertNotIn("Meridian Freight", rows)                     # paused
        self.assertEqual(rows["Tidepool Legal"]["skip"], "")               # never scanned, nothing spent: planned
        self.assertEqual(rows["Tidepool Legal"]["spent"], 0)
        go = [r for r in rows.values() if not r["skip"]]
        self.assertTrue(go)
        self.assertAlmostEqual(total, sum(r["est"] for r in go))
        rows, _ = self.plan(per_client_cap=0.05)
        self.assertTrue(all("over its cap" in r["skip"] for r in rows.values() if r["est"] > 0.05))

    def test_the_monthly_cap_stops_the_run_before_it_is_passed(self):
        rows, total = self.plan(monthly_cap=commands._agency_spend(self.agency, NEXT) + 0.30)
        self.assertLessEqual(total, 0.30 + 1e-9)
        self.assertTrue(any("monthly cap" in r["skip"] for r in rows.values()))

    def test_without_a_key_nothing_is_planned_and_without_yes_nothing_runs(self):
        with mock.patch.dict(os.environ, {"TREG_TOKEN": ""}):
            rows, total = commands._plan_run(self.root, self.agency, today=NEXT)
        self.assertEqual(total, 0)
        self.assertTrue(all("TREG_TOKEN" in r["skip"] or r["skip"] for r in rows))
        with mock.patch.object(scan, "run") as asking:
            code, out = run("-C", str(self.root), "agency", "run", env={"TREG_TOKEN": "trg_test"})
        asking.assert_not_called()
        self.assertEqual(code, 0)
        self.assertIn("to scan", out)
        self.assertIn("Nothing was spent", out)


class HQ(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = Path(tempfile.mkdtemp()) / "agency"
        cls.agency = demo.build(cls.root, today=DAY)
        cls.data = hq.collect(cls.agency, today=DAY)

    def kinds(self, name):
        return {r["kind"] for c in self.data["clients"] if c["name"] == name for r in c["reasons"]}

    def test_each_demo_client_shows_its_situation(self):
        self.assertIn("drop", self.kinds("Northpine Outfitters"))
        self.assertIn("renewal", self.kinds("Northpine Outfitters"))
        self.assertIn("alert", self.kinds("Kestrel Payroll"))
        self.assertIn("no_shipped", self.kinds("Lumafold Studio"))
        self.assertIn("stale", self.kinds("Corvid Analytics"))
        self.assertEqual(self.kinds("Tidepool Legal"), {"no_scan"})
        self.assertEqual(self.kinds("Meridian Freight"), set())        # paused: not chased
        self.assertEqual(self.kinds("Harbor & Hearth"), set())          # names with "&" are found in answers
        names = [a["name"] for a in self.data["attention"]]
        self.assertEqual(names[0], "Northpine Outfitters")              # the heaviest reasons first
        self.assertNotIn("Harbor & Hearth", names)

    def test_one_drop_is_said_once_and_lost_questions_are_one_line(self):
        texts = [r["text"] for c in self.data["clients"] if c["name"] == "Northpine Outfitters" for r in c["reasons"]]
        self.assertFalse(any(t.startswith("Visibility fell") for t in texts))
        self.assertLessEqual(sum(t.startswith("Lost ") for t in texts), 1)

    def test_totals_count_active_clients_and_stay_on_this_machine(self):
        t = self.data["totals"]
        self.assertEqual((t["clients"], t["active"]), (8, 7))
        self.assertEqual(t["revenue_month"], sum(c.retainer for c in self.agency.clients if c.status == "active"))
        self.assertAlmostEqual(t["margin_month"], t["revenue_month"] - t["spend_month"], places=2)
        self.assertEqual(self.data["pitches"][0]["name"], "Fernhollow Cycles")

    def test_urgent_before_watch_with_the_book_by_owner_and_renewals(self):
        sev = {a["name"]: a["severity"] for a in self.data["attention"]}
        self.assertEqual(sev["Northpine Outfitters"], "urgent")                  # a real drop and a flat renewal
        self.assertEqual(sev["Kestrel Payroll"], "urgent")                       # a wrong fact
        self.assertEqual(sev["Lumafold Studio"], "watch")
        self.assertEqual(sev["Tidepool Legal"], "watch")
        order = [a["severity"] for a in self.data["attention"]]
        self.assertEqual(order, sorted(order, key=lambda x: x != "urgent"))
        t = self.data["totals"]
        self.assertEqual((t["urgent"], t["watch"]), (2, 3))
        self.assertEqual(t["scanned"], 6)
        self.assertEqual(sum(o["clients"] for o in self.data["owners"]), 7)
        self.assertEqual([r["name"] for r in self.data["renewals"]][:1], ["Northpine Outfitters"])
        self.assertTrue(self.data["renewals"][0]["at_risk"])
        self.assertIn("chatgpt", self.data["engines"])
        north = next(c for c in self.data["clients"] if c["name"] == "Northpine Outfitters")
        self.assertEqual(len(north["series_days"]), len(north["series"]))
        self.assertGreater(len(north["series"]), 10)
        self.assertLess(north["series"][-1], north["series"][-2])                 # the drop shows on the trend line
        self.assertEqual(set(north["by_engine"]), set(demo.ENGINES6))

    def test_the_page_and_the_json(self):
        path = hq.write(self.agency, self.data)
        page = path.read_text(encoding="utf-8")
        self.assertIn("Northlight Growth", page)
        for words in ("Visibility over time", "Against the top rival", "Needs attention", "Coverage by engine", "Budget", "Renewals", "Pipeline",
                      "Team", "Portfolio", "Economics", '<svg class="spark"', 'class="sort"', 'data-f="attn"', '<polyline class="md"', 'class="pt urgent"'):
            self.assertIn(words, page)
        self.assertIn("2 of them urgent", page)
        self.assertNotIn('class="bar', page)                                       # the report's own .bar would hide HQ's meters
        self.assertIn("answers &quot;Easiest payroll app for restaurants&quot;", page)   # the drafted question, as a person writes it
        self.assertIn('href="clients/northpine-example/marmalade-report.html"', page)     # forward slashes on Windows too
        self.assertIn('href="pitches/fernhollowcycles-example/snapshot.html"', page)
        self.assertNotIn("\\", "".join(c["report_link"] for c in self.data["clients"]))
        self.assertNotIn("\u2014", page)
        back = json.loads((self.root / "hq.json").read_text(encoding="utf-8"))
        self.assertEqual(back["totals"]["need_attention"], len(back["attention"]))
        code, out = run("-C", str(self.root), "agency", "hq", "--json")
        self.assertEqual(json.loads(out)["totals"]["active"], 7)

    def test_doctor(self):
        code, out = run("-C", str(self.root), "agency", "doctor", "--json")
        d = json.loads(out)
        self.assertEqual((d["clients"], d["active"]), (8, 7))
        self.assertEqual((code, d["problems"]), (0, []))
        (self.root / "clients" / "tidepoollegal-example" / config.CONFIG).rename(self.root / "moved.toml")
        try:
            code, out = run("-C", str(self.root), "agency", "doctor")
            self.assertEqual(code, 1)
            self.assertIn("Tidepool Legal: no marmalade.toml", out)
        finally:
            (self.root / "moved.toml").rename(self.root / "clients" / "tidepoollegal-example" / config.CONFIG)


class Pitch(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        workspace.init(self.root, "Bright Agency")
        text = (self.root / "agency.toml").read_text(encoding="utf-8").replace('contact = ""', 'contact = "hi@bright.example"', 1)
        (self.root / "agency.toml").write_text(text, encoding="utf-8")
        mock.patch.object(draft, "read_site", side_effect=SITE).start()
        mock.patch.object(research, "audit_site", return_value={"robots": (True, "AI bots allowed"), "llms_txt": (False, "not found")}).start()
        self.addCleanup(mock.patch.stopall)

    @staticmethod
    def answer(cfg, conn, only=None, judge=False, n=None, **kw):
        """Stands in for the scan: the prospect is named in one answer, Harborline in all of them."""
        day = datetime.date.today().isoformat()
        for i, p in enumerate(cfg.prompts[:n]):
            for engine in only or cfg.engines:
                names = ["Harborline"] + ([cfg.brand.name] if i == 0 and engine == "chatgpt" else [])
                text = "People pick " + " and ".join(names) + "."
                conn.execute("insert into answers (day, prompt, country, topic, persona, engine, answered, text, brands, urls, cost) values (?,?,?,?,?,?,?,?,?,?,?)",
                             (day, p["text"], p["country"], p["topic"], p["persona"], engine, 1, text, json.dumps(score.brands_in(text, cfg.brands)), "[]", 0.001))
        conn.commit()

    def test_a_snapshot_waits_for_a_yes_then_asks_and_writes_the_page(self):
        env = {"TREG_TOKEN": "trg_test"}
        with mock.patch.object(draft, "draft", return_value=(DRAFTED, 0.004)) as drafting, mock.patch.object(scan, "run", side_effect=self.answer) as asking:
            code, out = run("-C", str(self.root), "agency", "pitch", "fern.example", env=env)
            self.assertEqual(code, 0)
            drafting.assert_not_called()
            asking.assert_not_called()
            self.assertIn("agency pitch fern.example --yes", out)
            code, out = run("-C", str(self.root), "agency", "pitch", "fern.example", "--vs", "gearhaus.example", "--yes", env=env)
        self.assertEqual(code, 0, out)
        self.assertEqual(asking.call_args.kwargs["n"], pitch.QUESTIONS)
        folder = self.root / "pitches" / "fern-example"
        data = json.loads((folder / "snapshot.json").read_text(encoding="utf-8"))
        self.assertEqual((data["name"], data["leader"]), ("Fern", "Harborline"))
        self.assertEqual(data["named"], 1)
        self.assertIn("gearhaus.example", (folder / config.CONFIG).read_text(encoding="utf-8"))
        page = (folder / "snapshot.html").read_text(encoding="utf-8")
        self.assertIn("Best shop for item number 2", page)                      # drafted questions are lower case; the page writes them as a person would
        self.assertNotIn(">best shop for", page)
        for words in ("Bright Agency", "Prepared for Fern", "Who AI recommends instead", "hi@bright.example", "Made with"):
            self.assertIn(words, page)
        self.assertNotIn("\u2014", page)
        with mock.patch.object(draft, "draft") as drafting, mock.patch.object(scan, "run") as asking:   # again: rebuilt, free
            code, out = run("-C", str(self.root), "agency", "pitch", "fern.example", env=env)
        drafting.assert_not_called()
        asking.assert_not_called()
        self.assertIn("free", out)

    def test_with_no_way_to_ask_it_says_how(self):
        with self.assertRaises(SystemExit) as err:
            run("-C", str(self.root), "agency", "pitch", "fern.example", env={"TREG_TOKEN": ""})
        self.assertIn("--engine claude_code", str(err.exception))


class Brand(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        workspace.init(self.root, "Bright Agency")
        self.text = (self.root / "agency.toml").read_text(encoding="utf-8").replace('colour = ""', 'colour = "#d9480f"', 1).replace(
            'contact = ""', 'contact = "hi@bright.example"', 1)
        (self.root / "agency.toml").write_text(self.text, encoding="utf-8")
        from marmalade import demo as core_demo
        self.cfg, self.conn = core_demo.build(self.root / "clients" / "lumen")
        self.addCleanup(self.conn.close)

    def page(self):
        path, _ = services.write_report(self.cfg, self.conn, 30)
        return path.read_text(encoding="utf-8")

    def test_a_client_report_carries_the_agency_brand_and_no_call_cost(self):
        self.assertEqual(workspace.brand_for(self.root / "clients" / "lumen")["name"], "Bright Agency")
        page = self.page()
        self.assertIn('<div class="brand agency">Bright Agency</div>', page)
        self.assertNotIn('aria-label="Marmalade"', page)
        self.assertIn(":root{--accent:#d9480f}", page)
        self.assertIn("hi@bright.example", page)
        self.assertIn("Made with", page)
        self.assertNotIn("in calls", page)
        self.assertIn("@media print", page)

    def test_white_label_drops_the_made_with_line(self):
        (self.root / "agency.toml").write_text(self.text.replace("whitelabel = false", "whitelabel = true", 1), encoding="utf-8")
        page = self.page()
        self.assertNotIn("Made with", page)
        self.assertNotIn("github.com/AlexjComeau/marmalade", page)

    def test_outside_an_agency_the_report_is_marmalades_and_a_broken_agency_toml_changes_nothing(self):
        (self.root / "agency.toml").write_text("not = [toml\n", encoding="utf-8")
        page = self.page()
        self.assertIn('aria-label="Marmalade"', page)
        self.assertIn("in calls", page)


class Footer(unittest.TestCase):
    def test_the_treg_sentence_shows_only_when_an_answer_came_through_treg(self):
        self.assertTrue(report.through_treg({"engines": [{"engine": "chatgpt"}, {"engine": "claude_code"}]}))
        self.assertFalse(report.through_treg({"engines": [{"engine": "claude_code"}, {"engine": "codex"}]}))
        self.assertFalse(report.through_treg({"engines": []}))


class AsWritten(unittest.TestCase):
    def test_a_drafted_question_reads_as_a_person_writes_it(self):
        for text, want in [("which tool should i use", "Which tool should I use"), ("i'm a founder, what crm", "I'm a founder, what crm"),
                           ('Write the page that answers "best crm for i.e. agencies"', 'Write the page that answers "Best crm for i.e. agencies"'),
                           ("wi-fi for a cafe", "Wi-fi for a cafe"), ("", "")]:
            self.assertEqual(report.as_written(text), want)


class Setup(unittest.TestCase):
    """`agency setup`: the guided start. Run by an agent it spends nothing and prints the next command."""

    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        mock.patch.object(draft, "read_site", side_effect=SITE).start()
        mock.patch.object(research, "audit_site", return_value={"robots": (True, "AI bots allowed")}).start()
        mock.patch.object(engines, "local_ready", return_value=True).start()
        mock.patch.object(engines, "local_signed_in", return_value=True).start()
        self.addCleanup(mock.patch.stopall)

    def test_run_by_an_agent_it_writes_the_brand_and_prints_the_paid_step(self):
        logo = self.root.parent / f"{self.root.name}-logo.png"
        logo.write_bytes(b"\x89PNG\r\n\x1a\n" + b"0" * 32)
        with mock.patch.object(draft, "draft") as drafting:
            code, out = run("-C", str(self.root), "agency", "setup", "Bright Agency", "--clients", "acme.example,bolt.example",
                            "--contact", "hi@bright.example", "--colour", "#d9480f", "--logo", str(logo), env={"TREG_TOKEN": "", "CLAUDECODE": "1"})
        self.assertEqual(code, 0)
        drafting.assert_not_called()
        a = workspace.load(self.root)
        self.assertEqual((a.name, a.contact, a.colour, a.logo), ("Bright Agency", "hi@bright.example", "#d9480f", "logo.png"))
        self.assertTrue((self.root / "logo.png").is_file())
        self.assertTrue((self.root / ".mcp.json").is_file())                  # the agent settings come with the workspace
        self.assertEqual(a.clients, [])
        self.assertIn("marmalade agency add acme.example,bolt.example --engine claude_code --yes", out)
        self.assertIn("marmalade agency setup --clients acme.example,bolt.example --engine claude_code --yes", out)

    def test_with_a_yes_it_drafts_and_writes_hq_and_leaves_the_scan_for_after_a_read(self):
        with mock.patch.object(draft, "draft", return_value=(DRAFTED, 0)) as drafting, mock.patch.object(scan, "run", side_effect=Pitch.answer) as asking:
            code, out = run("-C", str(self.root), "agency", "setup", "Bright Agency", "--clients", "acme.example,bolt.example",
                            "--engine", "claude_code", "--yes", "--no-open", env={"TREG_TOKEN": "", "CLAUDECODE": "1"})
        self.assertEqual(code, 0, out)
        self.assertEqual(drafting.call_count, 2)
        self.assertEqual(drafting.call_args.kwargs.get("agent"), "claude_code")
        asking.assert_not_called()                                              # the person reads the drafted questions before a scan
        self.assertIn("marmalade agency run --yes", out)
        a = workspace.load(self.root)
        self.assertEqual([c.name for c in a.clients], ["Acme", "Bolt"])
        self.assertEqual(config.load(a.clients[0].path).engines, ["claude_code"])   # free: the coding agent asks
        self.assertTrue((self.root / "hq.html").is_file())
        self.assertIn("agency schedule", out)

    def test_run_again_it_keeps_the_brand(self):
        workspace.init(self.root, "Bright Agency")
        code, out = run("-C", str(self.root), "agency", "setup", "--clients", "", env={"TREG_TOKEN": "", "CLAUDECODE": "1"})
        self.assertEqual(code, 0)
        self.assertIn("already set up here", out)
        self.assertEqual(workspace.load(self.root).name, "Bright Agency")

    def test_a_wrong_colour_is_reported_and_the_rest_goes_on(self):
        code, out = run("-C", str(self.root), "agency", "setup", "Bright", "--colour", "orange", "--clients", "", env={"TREG_TOKEN": "", "CLAUDECODE": "1"})
        self.assertEqual(code, 0)
        self.assertIn("is not a hex colour", out)
        self.assertEqual(workspace.load(self.root).colour, "")


class Schedule(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp()) / "agency"
        demo.build(self.root)

    def test_a_cron_line_runs_every_client_each_monday_with_notify(self):
        code, out = run("-C", str(self.root), "agency", "schedule", "--at", "06:30", env={"TREG_TOKEN": "trg_test"})
        self.assertEqual(code, 0)
        self.assertIn("30 6 * * 1", out)
        self.assertIn("agency run --yes --notify", out)
        self.assertIn("monthly_cap", out)

    def test_the_github_workflow_runs_the_agency_and_never_publishes_hq(self):
        code, out = run("-C", str(self.root), "agency", "schedule", "--github", env={"TREG_TOKEN": "trg_test"})
        w = (self.root / ".github" / "workflows" / "marmalade.yml").read_text(encoding="utf-8")
        self.assertIn("marmalade agency run --yes --notify", w)
        self.assertIn("clients/*/marmalade.db", w)
        self.assertNotIn("deploy-pages", w)
        self.assertNotIn("marmalade run ", w)

    def test_notify_posts_the_hq_summary_to_each_webhook(self):
        sent = []
        with mock.patch.dict(os.environ, {"MARMALADE_SLACK_WEBHOOK": "https://hooks.example/x"}), \
                mock.patch.object(notify, "post", side_effect=lambda url, body, kind="slack": sent.append((url, body))):
            from marmalade.agency import commands
            commands._notify(hq.collect(workspace.load(self.root)))
        self.assertEqual(len(sent), 1)
        self.assertIn("Northlight Growth", sent[0][1])


class AgencyTools(unittest.TestCase):
    """The MCP server, started in an agency workspace."""

    @classmethod
    def setUpClass(cls):
        cls.root = Path(tempfile.mkdtemp()) / "agency"
        demo.build(cls.root)

    def call(self, name, **args):
        r = mcp.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": name, "arguments": args}}, str(self.root))
        return r["result"]["isError"], r["result"]["content"][-2:][0]["text"]

    def test_the_agency_tools_are_listed_and_project_tools_take_a_client(self):
        listed = {t["name"]: t for t in mcp.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/list"}, str(self.root))["result"]["tools"]}
        for name in ("get_hq", "list_clients", "price_agency_run"):
            self.assertIn(name, listed)
        self.assertIn("client", listed["read_actions"]["inputSchema"]["required"])
        plain = mcp.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/list"}, str(workspace.load(self.root).clients[0].path))["result"]["tools"]
        self.assertNotIn("get_hq", [t["name"] for t in plain])

    def test_a_client_is_named_by_name_or_folder(self):
        err, text = self.call("list_clients")
        self.assertFalse(err)
        self.assertEqual(len(json.loads(text)["clients"]), 8)
        for who in ("Kestrel Payroll", "clients/kestrelpayroll-example", "kestrelpayroll-example"):
            err, text = self.call("get_overview", client=who)
            self.assertFalse(err, text)
            self.assertEqual(json.loads(text)["brand"], "Kestrel Payroll")
        err, text = self.call("get_overview", client="Nobody")
        self.assertTrue(err)
        self.assertIn("list_clients", text)
        err, text = self.call("get_overview")
        self.assertTrue(err)

    def test_hq_and_the_run_price(self):
        err, text = self.call("get_hq")
        self.assertFalse(err)
        self.assertEqual(json.loads(text)["totals"]["active"], 7)
        err, text = self.call("price_agency_run")
        d = json.loads(text)
        self.assertEqual(d["command"], "marmalade agency run --yes")
        self.assertEqual(d["monthly_cap"], 100.0)


class AmpersandNames(unittest.TestCase):
    def test_a_name_with_and_or_an_ampersand_is_found_however_it_is_written(self):
        brands = [config.Brand("Harbor & Hearth"), config.Brand("Stern and Vale"), config.Brand("AT&T"), config.Brand("Linen Lane")]
        for text, want in [("Try Linen Lane or Harbor & Hearth.", ["Linen Lane", "Harbor & Hearth"]), ("Harbor and Hearth", ["Harbor & Hearth"]),
                           ("Harbor &amp; Hearth", ["Harbor & Hearth"]), ("Stern & Vale", ["Stern and Vale"]), ("AT&T and others", ["AT&T"]),
                           ("a harbor, a hearth", [])]:
            self.assertEqual(score.brands_in(text, brands), want, text)


if __name__ == "__main__":
    unittest.main()
