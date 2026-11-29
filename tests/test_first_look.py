"""What a first look shows and suggests when the project is thin: no rivals tracked yet, the template's placeholder
question still in, a plan with nothing on it, or a scan still running. Also the words the plan and `why` use, and
how `discover` counts. Built from the demo project and made-up names. No network, no spend."""
try:
    import tidy  # noqa: F401  (the run's temporary folders are removed when it ends)
except ImportError:                     # run as tests.test_x from the top folder
    from tests import tidy  # noqa: F401
import contextlib
import datetime
import io
import json
import os
import re
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from marmalade import build, cli, config, demo, draft, metrics, report, research, scan

LONG = "For a small agency, teams pick Lumen or Harborline: both are quick to set up and cheap to run for a handful of people."
SITE = {"domain": "acmedesk.example", "name": "Acmedesk", "description": "Help desk software for small teams", "ok": True}


def run(*argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = cli.main(list(argv))
    return code, out.getvalue(), err.getvalue()


def no_rivals(root):
    """The demo project with its rivals taken out of marmalade.toml, and the answers re-read."""
    path = Path(root) / config.CONFIG
    path.write_text(re.sub(r"\[\[competitor\]\]\n(?:(?!\[).*\n?)*", "", path.read_text(encoding="utf-8")), encoding="utf-8")
    cfg = config.load(root)
    conn = config.db(root)
    scan.rescore(conn, cfg)
    return cfg, conn


class Thin(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        demo.build(self.dir)[1].close()
        env = mock.patch.dict(os.environ, TREG_TOKEN="trg_test_12345")
        env.start()
        self.addCleanup(env.stop)

    def conn(self, cfg=None):
        c = config.db(self.dir)
        self.addCleanup(c.close)
        return cfg or config.load(self.dir), c

    # ---- next and status never send you round in circles, or to a paid scan of a made-up question
    def test_a_placeholder_project_is_told_to_draft_not_to_scan(self):
        folder = Path(tempfile.mkdtemp())
        draft.write_project(folder, SITE, None)                                    # what `init --no-draft` writes
        cfg, conn = config.load(folder), config.db(folder)
        self.addCleanup(conn.close)
        step = build.next_steps(conn, cfg)[0]
        self.assertEqual(step["step"], "Draft your questions and competitors")
        self.assertEqual((step["command"], step["paid"], step["cost"]), ("marmalade init --site acmedesk.example", True, build.DRAFT_COST))
        self.assertIn("marmalade suggest", step["why"])                             # the free way too
        self.assertEqual(cli.status_data(cfg, conn)["next"]["command"], "marmalade init --site acmedesk.example")
        (folder / config.CONFIG).write_text(config.TEMPLATE, encoding="utf-8")
        self.assertIn("own name and site", build.next_steps(conn, config.load(folder))[0]["step"])

    def test_an_empty_plan_is_explained_and_a_stale_one_is_updated(self):
        cfg, conn = self.conn()
        conn.execute("update answers set brands = '[\"Lumen\"]' where answered = 1")   # named everywhere: nothing to do
        conn.commit()
        self.assertEqual(research.write_plan(conn, cfg)["proposed"], len([a for a in research.find(conn, cfg) if a["kind"] != "write"]))
        conn.execute("delete from actions")
        conn.execute("delete from site")
        conn.commit()
        research.write_plan(conn, cfg)
        if not research.plan(conn):
            steps = [s["step"] for s in build.next_steps(conn, cfg)]
            self.assertIn("Nothing on the plan yet", steps)
            self.assertNotIn("Write the plan", steps)                               # research already ran: no loop
        config.add_competitor(self.dir, "Northpeak CRM", "northpeak.example")
        cfg = config.load(self.dir)
        self.assertIn("Update the plan", [s["step"] for s in build.next_steps(conn, cfg)])   # the roster changed since
        research.write_plan(conn, cfg)
        self.assertNotIn("Update the plan", [s["step"] for s in build.next_steps(conn, cfg)])

    def test_with_no_rivals_the_first_steps_name_who_to_track(self):
        cfg, conn = no_rivals(self.dir)
        self.addCleanup(conn.close)
        research.write_plan(conn, cfg)
        steps = build.next_steps(conn, cfg)
        self.assertEqual(steps[0]["step"], "Track the competitors AI names")
        self.assertIn("Harborline (", steps[0]["why"])
        self.assertEqual(steps[0]["command"], "marmalade discover")

    # ---- the plan from a first look with no rivals
    def test_a_first_look_with_no_rivals_still_has_a_plan(self):
        cfg, conn = no_rivals(self.dir)
        self.addCleanup(conn.close)
        research.write_plan(conn, cfg)
        pages = [a for a in research.plan(conn) if a["kind"] == "write"]
        self.assertTrue(pages)
        self.assertIn("(not tracked) is named in", pages[0]["why"])
        b = build.brief(conn, cfg, pages[0]["id"], fetch=False)
        self.assertIn("You track none of them yet.", build.brief_markdown(b))
        self.assertIn("not tracked yet", next(n["label"] for n in b["needs"] if n["id"] == "competitor"))

    def test_the_report_gives_no_rank_of_one_when_you_track_no_rivals(self):
        cfg, conn = no_rivals(self.dir)
        self.addCleanup(conn.close)
        m = metrics.compute(conn, cfg, 30)
        page = report.render(m, research.plan(conn), [])
        self.assertNotIn("<th class=\"n\">Your rank</th>", page)
        self.assertIn("Named most, not tracked", page)
        self.assertIn('<div class="k">Named most after you</div><div class="v">Harborline</div>', page)
        self.assertIn("You track no competitors yet, so this shows only you.", page)
        self.assertNotIn("that named any tracked brand", page)
        out = Path(tempfile.mkdtemp())
        report.export_csv(m, research.plan(conn), out)
        rows = (out / "topics.csv").read_text(encoding="utf-8").splitlines()[1:]
        self.assertTrue(all(r.split(",")[1] == "" and r.split(",")[3] == "" for r in rows))   # no rank, no leader
        self.assertIn("- (no competitor tracked)", report.markdown(m, research.plan(conn)))
        cfg, conn2 = self.conn(config.load(demo.build(tempfile.mkdtemp())[0].root))      # with rivals: the rank is back
        self.assertIn("<th class=\"n\">Your rank</th>", report.render(metrics.compute(conn2, cfg, 30), [], []))

    def test_an_empty_plan_says_why_in_the_report(self):
        cfg, conn = self.conn()
        m = metrics.compute(conn, cfg, 30)
        page = report.render(m, [], [])
        self.assertIn("Nothing on the plan yet.", page)
        self.assertNotIn("0 actions, highest impact first", page)
        self.assertIn("Nothing on the plan yet.", report.markdown(m, []))
        self.assertIn("What the engines cite", page)

    # ---- a scan says how far it got, and status says the numbers are partial while it runs
    def test_progress_and_a_running_scan(self):
        cfg, conn = self.conn()
        conn.execute("delete from answers")
        conn.commit()
        cfg.max_cost = 10
        seen = []
        ask = lambda engine, prompt, country, tag, **kw: (json.dumps({"result": {"text": LONG, "sources": []}}), 0.001)
        scan.run(cfg, conn, only=["chatgpt"], ask=ask, grade=lambda *a, **k: (None, 0.0), workers=1, log=lambda s: None, n=3,
                 progress=lambda *a: seen.append(a))
        self.assertEqual([s[0] for s in seen], [1, 2, 3])
        self.assertEqual(seen[-1][:3], (3, 3, 3))
        self.assertIsNone(scan.running(conn))                                       # it ended, and said so
        self.assertEqual(conn.execute("select count(*) from scans where finished is not null").fetchone()[0], 1)
        now = datetime.datetime.now(datetime.timezone.utc)
        conn.execute("insert into scans (day, started, updated, planned, saved, cost, pid) values (?, ?, ?, 30, 10, 0.017, ?)",
                     (now.date().isoformat(), now.isoformat(), now.isoformat(), os.getpid()))
        conn.commit()
        self.assertEqual(scan.running(conn)["saved"], 10)
        d = cli.status_data(cfg, conn)
        self.assertTrue(d["partial"])
        self.assertEqual(d["next"]["step"], "Wait for the scan to finish")
        with contextlib.redirect_stdout(io.StringIO()) as out:
            cli._status(cfg, conn)
        self.assertIn("A scan is under way: 10 of 30 answers saved", out.getvalue())
        old = (now - datetime.timedelta(seconds=scan.QUIET + 60)).isoformat()
        conn.execute("update scans set updated = ? where finished is null", (old,))
        conn.commit()
        self.assertIsNone(scan.running(conn))                                       # quiet for 15 minutes: it stopped

    def test_the_scan_command_prints_progress_where_an_agent_can_see_it(self):
        conn = config.db(self.dir)
        conn.execute("delete from answers where day = ?", (datetime.date.today().isoformat(),))
        conn.commit()
        conn.close()
        real = scan.run
        ask = lambda engine, prompt, country, tag, **kw: (json.dumps({"result": {"text": LONG, "sources": []}}), 0.001)
        with mock.patch.object(scan, "run", lambda cfg, conn, only=None, judge=False, **kw: real(cfg, conn, only, judge, ask=ask, grade=lambda *a, **k: (None, 0.0),
                                                                                                  workers=1, **kw)):
            code, out, err = run("-C", self.dir, "scan", "--engines", "chatgpt", "--sample", "2", "--json")
        self.assertEqual(code, 0)
        self.assertIn("2 of 2 asked, 2 answered", err)                             # on stderr: stdout stays the JSON result
        self.assertEqual(json.loads(out)["asked"], 2)

    # ---- the words: what the answers list is not what the engines read, and no rule is invented
    def test_why_says_what_was_cited_and_what_was_read(self):
        cfg, conn = self.conn()
        target = next(a for a in research.plan(conn) if a["kind"] == "write")
        prompt = target["prompts"][0]
        urls = ["https://harborline.example/features", "https://crmroundup.example/best-crm", "https://www.g2.com/x", "https://a.example/1", "https://b.example/2"]
        conn.execute("update answers set urls = ? where prompt = ?", (json.dumps(urls), prompt))
        conn.commit()
        page = "<html><body><h1>CRMs</h1><p>" + "Harborline is good. " * 50 + "</p></body></html>"
        w = research.why(conn, cfg, prompt, get=lambda url, timeout=20: (200, page))
        first = w["gaps"][0]
        self.assertRegex(first, r"^None of the [\d,]+ answers cites a page of yours\. They list 5 other pages as sources; Marmalade read the 3 cited most\.$")
        self.assertNotIn("engines read", " ".join(w["gaps"]))
        silent = next(g for g in w["gaps"] if "none mention" in g)
        self.assertTrue(silent.startswith("2 of the 3 cited pages"))               # Harborline's own page is not one of them
        self.assertIn(research.CAVEAT, research.why_text(w, cfg))

    def test_the_plan_prompts_stay_inside_what_you_asked_for(self):
        cfg, conn = self.conn()
        rows = metrics.scored(metrics.window(conn, 30), cfg)                        # answers the plan reads
        rival_only = [r["id"] for r in rows if r["brands"] and "Lumen" not in r["brands"]][:6]
        urls = ["https://listicle.example/", "https://papers.example/crm-guide.pdf", "https://www.linkedin.com/posts/harborlinehq_crm-post-123",
                "https://www.linkedin.com/posts/someone_crm-question-456"]
        conn.executemany("update answers set urls = ? where id = ?", [(json.dumps(urls), i) for i in rival_only])
        conn.commit()
        found = research.find(conn, cfg)
        targets = {a["target"]: a for a in found}
        self.assertNotIn("https://listicle.example/", targets)                     # a home page has no list to be put on
        self.assertNotIn("https://www.linkedin.com/posts/harborlinehq_crm-post-123", targets)   # Harborline's own post
        self.assertIn("https://www.linkedin.com/posts/someone_crm-question-456", targets)
        pdf = targets["https://papers.example/crm-guide.pdf"]
        self.assertIn("It is a PDF", pdf["why"])
        for a in found:
            self.assertNotIn("open a pull request.", a["handoff"])
            self.assertNotIn("you work on it", a["handoff"])
        page = next(a for a in found if a["kind"] == "write")
        self.assertIn("Do not publish it or open a pull request unless I ask.", page["handoff"])
        thread = targets["https://www.linkedin.com/posts/someone_crm-question-456"]
        self.assertIn("never imply one", thread["handoff"])

    def test_the_brief_line_counts_requirements_and_suggestions(self):
        cfg, conn = self.conn()
        target = next(a for a in research.plan(conn) if a["kind"] == "write")
        code, out, _ = run("-C", self.dir, "brief", target["id"], "--no-fetch")
        self.assertEqual(code, 0)
        self.assertRegex(out, r"2 requirements and \d+ suggestions\.")

    # ---- discover counts a name the way tracking will
    def test_discover_counts_the_way_tracking_will(self):
        rows = ([{"text": "1. **Quill Data** - fast\n2. **Northpeak CRM** - simple", "engine": e, "urls": ["https://northpeakcrm.example/pricing"]}
                 for e in ("chatgpt", "gemini")]
                + [{"text": "Northpeak CRM is the simple pick, and Quill Data the fast one.", "engine": "perplexity", "urls": []}]
                + [{"text": "**Quill** works too.", "engine": "chatgpt", "urls": []}])
        cfg = config.load(self.dir)
        found = {u["name"]: u for u in metrics.untracked(rows, cfg)}
        self.assertEqual((found["Northpeak CRM"]["answers"], found["Northpeak CRM"]["listed"]), (3, 2))    # the prose mention counts too
        self.assertEqual(found["Northpeak CRM"]["site"], "northpeakcrm.example")
        self.assertNotIn("Quill", found)                                            # a short form of Quill Data, counted with it
        cfg2, conn = no_rivals(self.dir)
        self.addCleanup(conn.close)
        code, out, _ = run("-C", self.dir, "discover")
        self.assertIn("marmalade add-competitor Harborline --domain harborline.example", out)
        harbor = next(u for u in metrics.untracked(metrics.window(conn, 30), cfg2) if u["name"] == "Harborline")
        config.add_competitor(self.dir, "Harborline", "harborline.example")
        scan.rescore(conn, config.load(self.dir))
        named = sum(1 for r in config.rows(conn, "select brands from answers where answered = 1 and day >= ?",
                                           ((datetime.date.today() - datetime.timedelta(days=29)).isoformat(),)) if "Harborline" in r["brands"])
        self.assertEqual(harbor["answers"], named)                                  # discover said what tracking now counts


if __name__ == "__main__":
    unittest.main()
