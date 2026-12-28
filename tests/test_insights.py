try:
    import tidy  # noqa: F401  (the run's temporary folders are removed when it ends)
except ImportError:                     # run as tests.test_x from the top folder
    from tests import tidy  # noqa: F401
import datetime
import io
import json
import math
import sqlite3
import tempfile
import unittest
from pathlib import Path

from marmalade import cli, config, demo, engines, mcp, metrics, notify, report, research, scan

LONG = "People usually pick Harborline or Lumen CRM for this, and both have a free tier to try before you commit."


def chatgpt(text=LONG, searched=None, url="https://crmroundup.example/best-crm-2026"):
    return json.dumps({"result": {"text": text, "sources": [{"url": url}], "searchQueries": searched or []}})


class Insights(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.cfg, self.conn = demo.build(self.dir)
        self.addCleanup(self.conn.close)

    # ---- storage
    def test_old_databases_are_upgraded_in_place(self):
        d = tempfile.mkdtemp()
        old = sqlite3.connect(str(Path(d) / config.DB))
        old.executescript("""create table answers (id integer primary key, day text, prompt text, topic text, persona text, engine text,
            answered int, text text, brands text, urls text, cost real default 0, grade text, unique (day, prompt, engine));
            insert into answers (day, prompt, topic, persona, engine, answered, text, brands, urls) values ('2026-11-01', 'q', 't', 'shopper', 'chatgpt', 1, 'hello', '["Lumen"]', '[]');""")
        old.commit(); old.close()
        conn = config.db(d)
        self.addCleanup(conn.close)
        row = config.rows(conn, "select * from answers")[0]
        self.assertEqual((row["prompt"], row["rep"], row["queries"], row["brands"]), ("q", 0, None, ["Lumen"]))
        config.db(d).close()                                                    # opening twice is harmless

    # ---- what ChatGPT searched for
    def test_search_queries_are_kept_counted_and_shown(self):
        self.assertEqual(engines.queries("chatgpt", chatgpt(searched=["Best CRM  2026", {"query": "crm for agencies"}, "Best CRM  2026", ""])), ["Best CRM 2026", "crm for agencies"])
        self.assertEqual(engines.queries("gemini", chatgpt(searched=["x"])), [])
        self.assertEqual(engines.queries("chatgpt", "not json"), [])
        self.assertNotIn("searchQueries", engines.request("chatgpt", "q")[2]["include"])              # off unless asked for: it costs extra
        self.assertTrue(engines.request("chatgpt", "q", search_queries=True)[2]["include"]["searchQueries"])
        self.assertFalse(self.cfg.search_queries)
        quiet = metrics.compute(self.conn, self.cfg, 30)
        self.assertEqual(quiet["searches"], [])
        self.assertNotIn("What ChatGPT searched for", report.render(quiet, [], []))                  # no section when nothing was reported
        p = self.cfg.prompts[0]
        scan.record(self.conn, self.cfg, datetime.date.today().isoformat(), p, "chatgpt", chatgpt(searched=["agency crm comparison"]), 0, rep=1)
        self.conn.commit()
        self.assertEqual(config.rows(self.conn, "select queries from answers where rep = 1")[0]["queries"], ["agency crm comparison"])
        top = metrics.searches([{"prompt": "a", "queries": ["Agency CRM", "x"]}, {"prompt": "b", "queries": ["agency crm"]}, {"prompt": "c"}])
        self.assertEqual(top[0], {"query": "agency crm", "answers": 2, "prompts": ["a", "b"]})
        self.conn.execute("update answers set queries = ? where engine = 'chatgpt'", (json.dumps(["agency crm comparison", "best crm 2026"]),))
        m = metrics.compute(self.conn, self.cfg, 30)
        self.assertGreater(m["searches"][0]["answers"], 1)
        page = report.render(m, research.plan(self.conn), [])
        self.assertIn("What ChatGPT searched for", page)
        first = next(a for a in research.find(self.conn, self.cfg) if a["kind"] == "write")
        self.assertIn("ChatGPT searched for", first["handoff"])
        self.assertTrue(first["evidence"]["searches"])

    # ---- recommended and tone for every brand
    def test_judge_grades_every_named_brand(self):
        seen = {}

        def call(tool, payload, method, tag, **kw):
            seen.update(tool=tool, payload=payload)
            return json.dumps({"answers": {"tone_0": {"choice": "positive"}, "tone_1": {"choice": "mixed"}, "pick": {"choice": "b0"},
                                           "wrong_product": {"noul": 0.02}, "wrong_fact": {"noul": 0.91}}}), 0.00004
        real = engines.call
        engines.call = call
        try:
            g, cost = engines.judge("Lumen", "Lumen costs $12.", LONG, named=["Harborline", "Lumen"])
            q = seen["payload"]["questions"]
            self.assertEqual(set(q), {"mention_0", "mention_1", "tone_0", "tone_1", "pick", "wrong_product", "wrong_fact", "fact_0"})      # and one question per line of facts
            self.assertEqual(seen["payload"]["model"], "typesafe/jev-1.14")
            self.assertEqual(set(q["pick"]["criteria"]), {"b0", "b1", "other", "none"})
            self.assertIn("Harborline", q["tone_0"]["instructions"])
            self.assertEqual((g["tones"], g["recommended"], g["pick"], g["tone"]), ({"Harborline": "positive", "Lumen": "mixed"}, "Harborline", "other", "mixed"))
            self.assertTrue(metrics._yes(g["wrong_fact"]))
            g, _ = engines.judge("Lumen", "", LONG, named=["Harborline"])           # a rival-only answer still gets a tone
            self.assertNotIn("wrong_fact", seen["payload"]["questions"])
            self.assertNotIn("<facts>", seen["payload"]["state"])
            engines.call = lambda *a, **k: ("broken", 0.0)
            self.assertEqual(engines.judge("Lumen", "", LONG, named=["Lumen"]), (None, 0.0))
        finally:
            engines.call = real

    def test_scan_with_judge_feeds_the_leaderboard(self):
        self.conn.execute("delete from answers")
        graded = []

        def grade(brand, facts, text, tag, named=None, **kw):
            graded.append(named)
            return {"tones": {n: "positive" if n == "Harborline" else "neutral" for n in named}, "recommended": "Harborline", "pick": "other"}, 0.0
        ask = lambda engine, prompt, country, tag, **kw: (chatgpt(), 0.001)
        self.cfg.max_cost = 10
        scan.run(self.cfg, self.conn, only=["chatgpt"], judge=True, ask=ask, grade=grade, workers=1, log=lambda s: None, n=3)
        self.assertEqual(graded, [["Harborline", "Lumen"]] * 3)
        m = metrics.compute(self.conn, self.cfg, 30)
        board = {s["brand"]: s for s in m["board"]}
        self.assertEqual((board["Harborline"]["recommended"], board["Harborline"]["positive"]), (1.0, 1.0))
        self.assertEqual((board["Lumen"]["recommended"], board["Lumen"]["positive"]), (0.0, 0.0))
        self.assertIsNone(board["Tallyrow"]["positive"])
        page = report.render(m, [], [])
        self.assertIn("Recommended</th>", page)
        self.assertNotIn("Recommended</th>", report.render(dict(m, board=[dict(s, judged=0) for s in m["board"]]), [], []))

    # ---- why they win
    def test_why_compares_cited_pages_with_yours(self):
        rival = ("<html><head><script type='application/ld+json'>{\"@type\": \"FAQPage\", \"dateModified\": \"2026-10-02\"}</script></head><body><h1>Best CRM for agencies</h1>"
                 "<h2>How we compared</h2><table><tr><td>Harborline</td><td>$19</td></tr></table>" + "<p>Harborline suits agencies well.</p>" * 120 + "</body></html>")
        ours = "<html><body><h1>Lumen for agencies</h1><p>Lumen is a CRM.</p></body></html>"
        target = next(a for a in research.plan(self.conn) if a["kind"] == "write")
        prompt = target["prompts"][0]
        self.conn.execute("update answers set urls = ? where prompt = ?", (json.dumps(["https://crmroundup.example/best-crm-2026", "https://lumen.example/agencies"]), prompt))
        get = lambda url, timeout=20: (200, ours if "lumen.example" in url else rival)
        w = research.why(self.conn, self.cfg, prompt, get=get)
        page = w["pages"][0]
        self.assertEqual((page["table"], page["faq"], page["pricing"], page["updated"], page["names"]), (True, True, True, "2026-10-02", ["Harborline"]))
        self.assertEqual(page["headings"][:2], ["Best CRM for agencies", "How we compared"])
        joined = " ".join(w["gaps"])
        for needle in ("comparison table", "yours does not", "counting their menus and footers; yours has 7", "does not mention Lumen", "outreach work", "FAQPage"):
            self.assertIn(needle, joined)
        text = research.why_text(w, self.cfg)
        self.assertIn("How the cited pages differ:", text)
        self.assertIn("not why an engine chose them", text)
        self.assertIn("crmroundup.example", text)
        with self.assertRaises(KeyError):
            research.why(self.conn, self.cfg, "a question nobody tracks", get=get)
        real = research._get
        research._get = get
        try:
            self.assertEqual(cli.main(["-C", self.dir, "why", target["id"]]), 0)
            res = mcp.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "explain_question", "arguments": {"question": prompt}}}, self.dir)
            self.assertFalse(res["result"]["isError"])
        finally:
            research._get = real
        dead = research.page_facts("https://gone.example/x", self.cfg, get=lambda url, timeout=20: (0, ""))
        self.assertFalse(dead["ok"])

    # ---- repeats and the noise band
    def test_repeats_are_stored_counted_once_and_measured(self):
        self.conn.execute("delete from answers")
        self.cfg.max_cost = 10
        n = [0]

        def ask(engine, prompt, country, tag, **kw):
            n[0] += 1
            return chatgpt("People usually pick Harborline for this." + (" Lumen CRM is the other common pick, with a free tier." if n[0] % 3 else " Nothing else comes close for small teams today.")), 0.001
        self.assertEqual(len(scan.planned(self.cfg, ["chatgpt"], n=2, repeats=3)), 6)
        self.assertAlmostEqual(scan.estimate(self.cfg, ["chatgpt"], 2, 3)[1], 6 * (engines.ENGINES["chatgpt"]["est"] + engines.JUDGE_EST))
        self.assertAlmostEqual(scan.estimate(self.cfg, ["chatgpt"], 2, 3, judge=False)[1], 6 * engines.ENGINES["chatgpt"]["est"])
        out = scan.run(self.cfg, self.conn, only=["chatgpt"], ask=ask, workers=1, log=lambda s: None, n=2, repeats=3)
        self.assertEqual(out["asked"], 6)
        self.assertEqual(scan.run(self.cfg, self.conn, only=["chatgpt"], ask=ask, workers=1, log=lambda s: None, n=2, repeats=3)["asked"], 0)
        self.assertEqual([r["rep"] for r in config.rows(self.conn, "select rep from answers order by id")], [0, 1, 2, 0, 1, 2])
        m = metrics.compute(self.conn, self.cfg, 30)
        self.assertEqual((m["stability"]["groups"], m["stability"]["agree"]), (2, 0.0))   # each question: named twice, missed once
        self.assertAlmostEqual(m["me"]["visibility"], 4 / 6)
        self.assertAlmostEqual(m["me"]["margin"], metrics.margin(4 / 6, 6))
        self.assertIn("asked more than once", report.render(m, [], []))

    def test_small_moves_are_called_noise(self):
        self.assertIn("within the normal swing", report._delta(0.42, 0.40, noise=0.05))
        self.assertNotIn("within noise", report._delta(0.52, 0.40, noise=0.05))
        self.assertIsNone(metrics.margin(0.5, 0))

    def test_answers_to_the_same_question_count_as_fewer_draws(self):
        split = [(6, 6), (6, 6), (0, 6), (0, 6)]                             # each question always or never names you
        self.assertAlmostEqual(metrics.margin(0.5, 24, split), metrics.margin(0.5, 4))
        even = [(3, 6)] * 4                                                  # every question names you half the time
        self.assertAlmostEqual(metrics.margin(0.5, 24, even), metrics.margin(0.5, 24))
        self.assertGreater(metrics.margin(0.5, 24, [(5, 6), (4, 6), (2, 6), (1, 6)]), metrics.margin(0.5, 24))
        self.assertEqual(metrics.effective(0.0, 24, split), 24)              # a share of 0 has no spread to measure
        self.assertEqual(metrics.effective(0.5, 24, [(12, 24)]), 24)          # one question: nothing to compare
        me = metrics.compute(self.conn, self.cfg, 30)["me"]
        self.assertGreaterEqual(me["range"], me["margin"])                    # shown: the range; compared: the run-to-run margin
        self.assertEqual(metrics.band(me), me["range"])

    def test_the_noise_band_is_never_zero_and_keeps_a_fall_to_zero_honest(self):
        self.assertAlmostEqual(metrics.margin(0, 12), 0.243, places=3)       # none of 12 is not proof of never
        self.assertAlmostEqual(metrics.margin(1, 12), metrics.margin(0, 12))
        self.assertGreater(metrics.margin(0, 118), 0)
        self.assertAlmostEqual(metrics.margin(0.43, 118), 0.090, places=3)  # the documented example holds
        fall = 4 / 12                                                       # 4 of 12 answers, then 0 of 12: Fisher's p is about 0.09
        self.assertLess(fall, math.hypot(metrics.margin(4 / 12, 12), metrics.margin(0, 12)))
        m = metrics.compute(self.conn, self.cfg, 30)
        self.assertIn("plus or minus", report.render(m, [], []))
        self.assertGreater(m["changes"]["noise"], 0)

    # ---- reading the answers, and alerts
    def test_report_lets_you_read_the_answers(self):
        m = metrics.compute(self.conn, self.cfg, 30)
        self.assertEqual(m["latest"]["day"], m["changes"]["day"])
        page = report.render(m, research.plan(self.conn), [])
        self.assertIn("Read the", page)
        self.assertIn('<mark class="me">Lumen</mark>', page)
        self.assertIn("<mark>Harborline</mark>", page)
        self.assertEqual(report._marked("Try <b>Lumen CRM</b> & Folio Desk", m["roster"]), 'Try &lt;b&gt;<mark class="me">Lumen CRM</mark>&lt;/b&gt; &amp; <mark>Folio Desk</mark>')

    def test_alerts_reach_the_digest_slack_and_the_exit_code(self):
        day = config.rows(self.conn, "select max(day) d from answers")[0]["d"]
        before = config.rows(self.conn, "select distinct day from answers where day < ? order by day desc limit 1", (day,))[0]["day"]
        prompt = "best crm for a five person agency"
        self.conn.execute("update answers set brands = '[\"Lumen\"]' where prompt = ? and day = ?", (prompt, before))
        self.conn.execute("update answers set brands = '[\"Harborline\"]' where prompt = ? and day = ?", (prompt, day))
        self.conn.execute("update answers set answered = 0, grade = ? where engine = 'copilot' and day = ?", (json.dumps({"error": "rate_limited"}), day))
        self.conn.execute("update answers set answered = 0, grade = ? where engine = 'overview' and day = ?", (json.dumps({"error": "no AI answer shown"}), day))
        self.conn.commit()
        m = metrics.compute(self.conn, self.cfg, 30)
        text = " | ".join(m["alerts"])
        self.assertIn(f'Lost "{prompt}" on', text)
        self.assertIn("Copilot (Bing) failed on", text)
        self.assertNotIn("Google AI Overviews failed", text)                    # Google showing no AI answer is not an outage
        self.assertIn("ALERT: Lost", metrics.digest(m))
        self.assertIn("Needs a look", report.render(m, [], []))
        self.assertEqual(cli.main(["-C", self.dir, "changes", "--fail-on-alert"]), 2)
        self.assertEqual(cli.main(["-C", self.dir, "changes"]), 0)
        sent = {}

        class Reply(io.BytesIO):
            status = 200
            def __enter__(self): return self
            def __exit__(self, *a): return False

        def opener(req, timeout=0):
            sent.update(url=req.full_url, body=json.loads(req.data))
            return Reply(b"ok")
        self.assertEqual(notify.post("https://hooks.slack.example/T/B/x", "hello", opener=opener), 200)
        self.assertEqual(sent["body"], {"text": "hello"})
        with self.assertRaises(SystemExit):
            notify.post("http://plain.example", "hello", opener=opener)

    def test_new_mcp_tools_answer(self):
        tools = mcp.handle({"jsonrpc": "2.0", "id": 2, "method": "tools/list"}, self.dir)["result"]["tools"]
        self.assertTrue({"read_search_queries", "explain_question"} <= {t["name"] for t in tools})
        res = mcp.handle({"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "read_search_queries", "arguments": {}}}, self.dir)
        self.assertEqual(json.loads(res["result"]["content"][-2:][0]["text"])["queries"], [])
        res = mcp.handle({"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "get_changes", "arguments": {}}}, self.dir)
        self.assertIn("alerts", json.loads(res["result"]["content"][-2:][0]["text"]))


if __name__ == "__main__":
    unittest.main()
