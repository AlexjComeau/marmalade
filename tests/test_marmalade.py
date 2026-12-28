try:
    import tidy  # noqa: F401  (the run's temporary folders are removed when it ends)
except ImportError:                     # run as tests.test_x from the top folder
    from tests import tidy  # noqa: F401
import datetime
import io
import json
import tempfile
import unittest
from pathlib import Path

from marmalade import cli, config, demo, engines, mcp, metrics, report, research, scan, score
from marmalade.config import Brand


class Score(unittest.TestCase):
    brands = [Brand("Lumen", "lumen.example", ["Lumen CRM"], own=True), Brand("Box", "box.example"), Brand("Harborline", "harborline.example")]

    def test_order_and_boundaries(self):
        text = "Try Harborline first, then lumen crm. Illuminate and Harborlines are not brands. A box of tools."
        self.assertEqual(score.brands_in(text, self.brands), ["Harborline", "Lumen"])   # 'box' lower-case is not Box

    def test_short_names_match_case(self):
        self.assertEqual(score.brands_in("Box is fine.", self.brands), ["Box"])

    def test_source_kinds(self):
        cfg, conn = demo.build(tempfile.mkdtemp())
        conn.close()
        kinds = {u: score.kind_of(u, cfg) for u in ("https://www.lumen.example/pricing", "https://blog.harborline.example/x",
                 "https://www.reddit.com/r/crm", "https://www.g2.com/x", "https://docs.other.example/api", "https://news.example/a")}
        self.assertEqual(list(kinds.values()), ["own", "competitor", "community", "review", "docs", "other"])


class Engines(unittest.TestCase):
    long = "This is a long enough answer that names Lumen and Harborline for the question that was asked."

    def test_extract_every_shape(self):
        shapes = {
            "chatgpt": {"result": {"text": self.long, "sources": [{"url": "https://a.example/1"}], "citationPills": [{"url": "https://a.example/2"}]}},
            "gemini": {"result": {"text": self.long, "sources": [{"url": "https://a.example/1"}]}},
            "perplexity": {"output": [{"type": "search_results", "results": [{"id": 1, "url": "https://a.example/1"}, {"id": 2, "url": "https://a.example/2"}]},
                                      {"type": "message", "content": [{"text": self.long + " [web:2]"}]}]},
            "aimode": {"text_blocks": [{"snippet": self.long}], "references": [{"link": "https://a.example/1"}]},
            "overview": {"ai_overview": {"text_blocks": [{"snippet": self.long, "list": [{"title": "More", "snippet": "detail"}]}], "references": [{"link": "https://a.example/1"}]}},
            "copilot": {"header": "Answer", "text_blocks": [{"snippet": self.long}], "references": [{"link": "https://a.example/1"}]},
            "claude": {"tasks": [{"result": [{"items": [{"sections": [{"text": self.long, "annotations": [{"url": "https://a.example/1"}]}]}]}]}]},
            "claude_code": {"type": "result", "is_error": False, "result": self.long + " See https://a.example/1 for details."},
            "codex": {"engine": "codex", "result": self.long + " See https://a.example/1 for details."},
            "gemini_cli": {"response": self.long + " See https://a.example/1 for details.", "result": self.long + " See https://a.example/1 for details."},
        }
        self.assertEqual(set(shapes), set(engines.ENGINES))
        for name, body in shapes.items():
            ok, text, urls = engines.extract(name, json.dumps(body))
            self.assertTrue(ok, name)
            self.assertIn("Lumen", text, name)
            self.assertTrue(urls and urls[0].startswith("https://a.example/"), name)
        self.assertEqual(engines.extract("perplexity", json.dumps(shapes["perplexity"]))[2][0], "https://a.example/2")   # the cited page comes first
        self.assertNotIn("[web:", engines.extract("perplexity", json.dumps(shapes["perplexity"]))[1])

    def test_bad_or_empty_reply_is_not_an_answer(self):
        self.assertEqual(engines.extract("chatgpt", "not json"), (False, "", []))
        self.assertFalse(engines.extract("chatgpt", json.dumps({"result": {"text": "too short"}}))[0])

    def test_call_sends_key_tag_and_cap_and_reads_cost(self):
        seen = {}

        class Reply(io.BytesIO):
            headers = {"x-treg-cost-micro": "3600"}
            def __enter__(self): return self
            def __exit__(self, *a): return False

        def opener(req, timeout=0):
            seen.update(url=req.full_url, headers={k.lower(): v for k, v in req.header_items()}, method=req.get_method(), data=req.data)
            return Reply(b'{"ok":true}')

        import os
        os.environ["TREG_TOKEN"] = "test-token"
        tool, method, payload = engines.request("aimode", "best crm?", "us")
        raw, cost = engines.call(tool, payload, method, tag="acme", max_cost=0.1, opener=opener)
        self.assertEqual((raw, cost), ('{"ok":true}', 0.0036))
        self.assertTrue(seen["url"].startswith("https://treg.to/call/litescrape.google.serp.ai_mode?q=best+crm"))
        self.assertEqual(seen["method"], "GET")
        self.assertEqual(seen["headers"]["x-treg-token"], "test-token")
        self.assertEqual(seen["headers"]["x-treg-meta"], "project=acme")
        self.assertEqual(seen["headers"]["x-treg-route-max-cost"], "0.1")
        self.assertNotIn("x-treg-org", seen["headers"])
        os.environ["TREG_ORG"] = "acme-team"
        tool, method, payload = engines.request("chatgpt", "best crm?")
        engines.call(tool, payload, method, opener=opener)
        del os.environ["TREG_ORG"]
        self.assertEqual(seen["headers"]["x-treg-org"], "acme-team")
        self.assertEqual(seen["method"], "POST")
        self.assertEqual(json.loads(seen["data"])["prompt"], "best crm?")


class Project(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.mkdtemp()
        cls.cfg, cls.conn = demo.build(cls.dir)
        cls.addClassCleanup(cls.conn.close)

    def test_metrics_add_up(self):
        m = metrics.compute(self.conn, self.cfg, 30)
        self.assertEqual(m["me"]["brand"], "Lumen")
        self.assertTrue(0 < m["me"]["visibility"] < 1)
        self.assertEqual(m["me"]["named"], sum(1 for a in metrics.window(self.conn, 30) if a["persona"] not in config.UNSCORED and "Lumen" in a["brands"]))
        self.assertEqual([s["brand"] for s in m["board"]], [s["brand"] for s in sorted(m["board"], key=lambda s: (-s["visibility"], s["brand"]))])
        self.assertNotIn("is lumen crm any good", [p["prompt"] for p in m["prompts"]])        # names you: asked, not scored
        self.assertAlmostEqual(sum(k["share"] for k in m["sources"]["kinds"]), 1.0, places=6)
        self.assertIsNotNone(m["before"])

    def test_plan_has_all_five_kinds_and_keeps_status(self):
        kinds = {a["kind"] for a in research.plan(self.conn)}
        self.assertEqual(kinds, set(research.KINDS))
        first = research.plan(self.conn)[0]
        self.assertEqual(first["kind"], "setup")                                          # a blocked crawler outranks everything
        self.assertIn("Claude-SearchBot", first["handoff"])
        target = next(a for a in research.plan(self.conn) if a["kind"] == "write")
        research.set_status(self.conn, self.cfg, target["id"], "doing")
        research.write_plan(self.conn, self.cfg)
        self.assertEqual(config.rows(self.conn, "select status from actions where id = ?", (target["id"],))[0]["status"], "doing")

    def test_done_then_verified_when_answers_move(self):
        today = datetime.date.today()
        target = next(a for a in research.plan(self.conn) if a["kind"] == "write")
        past = today - datetime.timedelta(days=6)
        done = research.set_status(self.conn, self.cfg, target["id"], "shipped", today=past)
        self.assertEqual(done["baseline"]["day"], past.isoformat())
        self.conn.execute("update answers set brands = ? where prompt = ? and day > ?", (json.dumps(["Lumen"]), target["prompts"][0], past.isoformat()))
        res = [v for v in research.verify(self.conn, self.cfg, today=today) if v["id"] == target["id"]][0]
        self.assertEqual(res["result"], "worked")
        self.assertGreater(res["after"], res["before"])

    def test_report_and_csv(self):
        m = metrics.compute(self.conn, self.cfg, 30)
        page = report.render(m, research.plan(self.conn), config.rows(self.conn, "select * from site"), demo=True)
        for needle in ("Lumen on the AI shortlist", "Leaderboard", "The plan", "treg.to", "Demo data", "<svg id=\"trend\""):
            self.assertIn(needle, page)
        self.assertNotIn("<script src", page)
        files = report.export_csv(m, research.plan(self.conn), str(Path(self.dir) / "export"))
        self.assertEqual(len(files), 5)

    def test_scan_records_answers_stops_at_cap_and_skips_done(self):
        d = tempfile.mkdtemp()
        cfg, conn = demo.build(d)
        self.addCleanup(conn.close)
        conn.execute("delete from answers")
        cfg.max_cost = 0.05
        calls = []

        def ask(engine, prompt, country, tag, **kw):
            calls.append((engine, prompt))
            return json.dumps({"result": {"text": f"For {prompt} people pick Harborline and Lumen CRM because they fit small teams well.", "sources": [{"url": "https://lumen.example/pricing"}]}}), 0.01

        out = scan.run(cfg, conn, only=["chatgpt"], ask=ask, workers=1, log=lambda s: None)
        self.assertEqual(out["asked"], 5)                                                       # $0.05 cap at $0.01 a call
        self.assertEqual(out["named"], 5)
        self.assertGreater(out["skipped"], 0)
        row = config.rows(conn, "select * from answers limit 1")[0]
        self.assertEqual(row["brands"], ["Harborline", "Lumen"])
        cfg.max_cost = 10
        scan.run(cfg, conn, only=["chatgpt"], ask=ask, workers=1, log=lambda s: None)
        self.assertEqual(len(calls), len(cfg.prompts))                                          # nothing asked twice in a day

    def test_mcp_handshake_tools_and_errors(self):
        init = mcp.handle({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}}, self.dir)
        self.assertEqual(init["result"]["serverInfo"]["name"], "marmalade")
        self.assertIsNone(mcp.handle({"jsonrpc": "2.0", "method": "notifications/initialized"}, self.dir))
        tools = mcp.handle({"jsonrpc": "2.0", "id": 2, "method": "tools/list"}, self.dir)["result"]["tools"]
        self.assertEqual({t["name"] for t in tools}, set(mcp.TOOLS))
        res = mcp.handle({"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "read_actions", "arguments": {"kind": "setup"}}}, self.dir)
        self.assertFalse(res["result"]["isError"])
        self.assertTrue(all(a["kind"] == "setup" for a in json.loads(res["result"]["content"][-2:][0]["text"])["actions"]))
        bad = mcp.handle({"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "read_action", "arguments": {"id": "nope"}}}, self.dir)
        self.assertTrue(bad["result"]["isError"])
        out = io.StringIO()
        mcp.serve(self.dir, stdin=io.StringIO('{"jsonrpc":"2.0","id":9,"method":"ping"}\nnot json\n'), stdout=out)
        lines = [json.loads(x) for x in out.getvalue().splitlines()]
        self.assertEqual(lines[0]["result"], {})
        self.assertEqual(lines[1]["error"]["code"], -32700)

    def test_site_check(self):
        pages = {"/robots.txt": (200, "User-agent: GPTBot\nDisallow: /\n\nUser-agent: *\nAllow: /\nSitemap: https://x.example/map.xml"),
                 "/llms.txt": (404, ""), "/map.xml": (200, "<urlset><url><loc>https://x.example/</loc></url></urlset>"),
                 "/": (200, "<html><head><script type='application/ld+json'>{}</script></head><body>" + "word " * 200 + "</body></html>")}
        res = research.audit_site("x.example", get=lambda url, timeout=20: pages.get(url.replace("https://x.example", ""), (404, "")))
        first = ("robots", "llms_txt", "sitemap", "renders", "schema", "thin")
        self.assertEqual({k: res[k][0] for k in first}, {"robots": True, "llms_txt": False, "sitemap": True, "renders": True, "schema": True,
                                                        "thin": None})        # too few pages listed to judge
        self.assertEqual((res["sitemap_named"][0], res["signals"][0], res["llms_full"][0]), (True, True, False))
        self.assertIn("only bots that collect pages for training (GPTBot)", res["robots"][1])   # answers can still read it
        self.assertEqual(res["llms_txt"], (False, "not found"))
        pages["/robots.txt"] = (200, "User-agent: OAI-SearchBot\nDisallow: /\n")
        res = research.audit_site("x.example", get=lambda url, timeout=20: pages.get(url.replace("https://x.example", ""), (404, "")))
        self.assertEqual(res["robots"], (False, "blocks OAI-SearchBot"))
        for status in (403, 429, 503, 0):                    # an unreachable robots.txt is never a pass
            pages["/robots.txt"] = (status, "")
            res = research.audit_site("x.example", get=lambda url, timeout=20: pages.get(url.replace("https://x.example", ""), (404, "")))
            self.assertIsNone(res["robots"][0], status)

    def test_cli_demo_and_plan(self):
        d = tempfile.mkdtemp()
        self.assertEqual(cli.main(["-C", d, "demo"]), 0)
        self.assertTrue((Path(d) / "marmalade-demo" / "marmalade-report.html").exists())
        self.assertEqual(cli.main(["-C", str(Path(d) / "marmalade-demo"), "plan", "--kind", "setup"]), 0)
        self.assertEqual(cli.main(["-C", d, "init"]), 0)
        self.assertEqual(config.load(d).brand.name, "Your Product")


class Additions(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.cfg, self.conn = demo.build(self.dir)
        self.addCleanup(self.conn.close)

    def test_prompts_that_name_a_brand_are_never_scored(self):
        self.assertEqual(score.why_left_out("is Lumen CRM any good", "newcomer", self.cfg), "names_your_brand")
        self.assertEqual(score.why_left_out("harborline vs pipewell", "shopper", self.cfg), "names_a_competitor")
        self.assertIsNone(score.why_left_out("best crm for agencies", "shopper", self.cfg))
        scored = {a["prompt"] for a in metrics.scored(metrics.window(self.conn, 30), self.cfg)}
        self.assertNotIn("harborline alternatives", scored)
        self.assertNotIn("is lumen crm any good", scored)

    def test_namesake_answers_are_not_mentions(self):
        self.cfg.namesakes = [{"name": "Lumen Lighting", "domain": "lumenlights.example", "terms": ["smart bulbs"]}]
        raw = lambda text, url: json.dumps({"result": {"text": text, "sources": [{"url": url}]}})
        p = self.cfg.prompts[0]
        ok, brands, _ = scan.record(self.conn, self.cfg, "2030-01-01", p, "chatgpt", raw("Lumen is known for smart bulbs and lamps for the home, sold in most hardware shops.", "https://shop.example/x"), 0)
        self.assertEqual(brands, [])
        self.assertEqual(config.rows(self.conn, "select grade from answers where day = '2030-01-01'")[0]["grade"]["confused_with"], "Lumen Lighting")
        ok, brands, _ = scan.record(self.conn, self.cfg, "2030-01-02", p, "chatgpt", raw("Lumen is a CRM for small agencies with smart bulbs of ideas, according to its own site.", "https://lumen.example/pricing"), 0)
        self.assertEqual(brands, ["Lumen"])                       # it cites our own site, so it is about us

    def test_cited_urls_lose_tracking_but_keep_meaning(self):
        self.assertEqual(engines.clean_url("https://a.example/p?utm_source=chatgpt.com&id=7&srsltid=abc#:~:text=hello"), "https://a.example/p?id=7")
        self.assertEqual(engines.clean_url("https://a.example/p#pricing"), "https://a.example/p#pricing")
        _, _, urls = engines.extract("chatgpt", json.dumps({"result": {"text": "x" * 80, "sources": [{"url": "https://a.example/p?utm_source=openai"}, {"url": "https://a.example/p"}]}}))
        self.assertEqual(urls, ["https://a.example/p"])

    def test_changes_health_and_digest(self):
        m = metrics.compute(self.conn, self.cfg, 30)
        c = m["changes"]
        self.assertGreater(c["day"], c["previous"])
        last = {(a["prompt"], a["engine"]): a for a in metrics.scored(config.rows(self.conn, "select * from answers where day = ?", (c["day"],)), self.cfg)}
        for g in c["gained"]:
            self.assertIn("Lumen", last[(g["prompt"], g["engine"])]["brands"])
        for g in c["lost"]:
            self.assertNotIn("Lumen", last[(g["prompt"], g["engine"])]["brands"])
        self.conn.execute("update answers set answered = 0 where engine = 'copilot' and day = ?", (c["day"],))
        h = {x["engine"]: x for x in metrics.health(self.conn)}
        self.assertTrue(h["copilot"]["degraded"])
        self.assertFalse(h["chatgpt"]["degraded"])
        text = metrics.digest(metrics.compute(self.conn, self.cfg, 30))
        self.assertIn("mostly failed", text)
        self.assertIn("Lumen on the AI shortlist", text)

    def test_untracked_names_come_from_lists_and_bold(self):
        text = "Top picks:\n1. **Northpeak CRM** - simple\n2. Lumen - for agencies\n- Quillbase: cheap\n\n**Pricing** varies. **Best** for teams."
        self.assertEqual(score.names_in_lists(text), {"Northpeak CRM", "Lumen", "Quillbase"})
        rows = [{"text": text, "engine": e} for e in ("chatgpt", "gemini", "perplexity")]
        self.assertEqual([u["name"] for u in metrics.untracked(rows, self.cfg)], ["Northpeak CRM", "Quillbase"])

    def test_done_with_a_url_is_verified_when_the_page_gets_cited(self):
        today = datetime.date.today()
        past = today - datetime.timedelta(days=6)
        target = next(a for a in research.plan(self.conn) if a["kind"] == "write")
        research.set_status(self.conn, self.cfg, target["id"], "shipped", today=past, url="https://lumen.example/new-page/")
        row = config.rows(self.conn, "select id, urls from answers where prompt = ? and day > ? limit 1", (target["prompts"][0], past.isoformat()))[0]
        self.conn.execute("update answers set brands = '[]' where prompt = ? and day > ?", (target["prompts"][0], past.isoformat()))
        self.conn.execute("update answers set urls = ? where id = ?", (json.dumps(row["urls"] + ["https://lumen.example/new-page"]), row["id"]))
        res = [v for v in research.verify(self.conn, self.cfg, today=today) if v["id"] == target["id"]][0]
        self.assertEqual((res["result"], res["cited_since"]), ("waiting", 1))           # once could be luck
        status = config.rows(self.conn, "select status from actions where id = ?", (target["id"],))[0]["status"]
        self.assertEqual(status, "shipped")
        other = config.rows(self.conn, "select id, urls from answers where day > ? and id != ? limit 1", (past.isoformat(), row["id"]))[0]
        self.conn.execute("update answers set urls = ? where id = ?", (json.dumps(other["urls"] + ["https://lumen.example/new-page"]), other["id"]))
        res = [v for v in research.verify(self.conn, self.cfg, today=today) if v["id"] == target["id"]][0]
        self.assertEqual((res["result"], res["cited_since"]), ("worked", 2))

    def test_no_answers_before_shipping_means_waiting_not_worked(self):
        today = datetime.date.today()
        past = today - datetime.timedelta(days=6)
        target = next(a for a in research.plan(self.conn) if a["kind"] == "write")
        research.set_status(self.conn, self.cfg, target["id"], "shipped", today=past)
        self.conn.execute("update actions set baseline = ? where id = ?", (json.dumps({"day": past.isoformat(), "visibility": None, "answers": 0, "url": None}), target["id"]))
        self.conn.execute("update answers set brands = ? where prompt = ? and day > ?", (json.dumps(["Lumen"]), target["prompts"][0], past.isoformat()))
        res = [v for v in research.verify(self.conn, self.cfg, today=today) if v["id"] == target["id"]][0]
        self.assertEqual(res["result"], "waiting")
        self.assertIn("no answers from before", res["why"])

    def test_paused_prompts_are_not_asked(self):
        n = len(scan.planned(self.cfg, ["chatgpt"]))
        self.cfg.prompts[0]["paused"] = True
        self.assertEqual(len(scan.planned(self.cfg, ["chatgpt"])), n - 1)

    def test_quick_check_spreads_across_topics(self):
        jobs = scan.planned(self.cfg, ["chatgpt"], n=4)
        self.assertEqual(len(jobs), 4)
        self.assertEqual(len({p["topic"] for p, *_ in jobs}), 4)
        self.assertTrue(all(score.why_left_out(p["text"], p["persona"], self.cfg) is None for p, *_ in jobs))
        n, est = scan.estimate(self.cfg, ["chatgpt", "overview", "perplexity"], 10)
        self.assertEqual(n, 30)                                    # the demo has 10 scored questions
        self.assertLess(est, 0.10)

    def test_add_prompt_and_segments(self):
        self.assertTrue(config.add_prompt(self.dir, 'what "crm" do tiny agencies use', "CRM for agencies", "shopper", "shortlist", "Agency owner"))
        self.assertFalse(config.add_prompt(self.dir, 'What "CRM" do tiny agencies use'))
        cfg = config.load(self.dir)
        added = cfg.prompts[-1]
        self.assertEqual((added["intent"], added["audience"]), ("shortlist", "Agency owner"))
        scan.record(self.conn, cfg, datetime.date.today().isoformat(), added, "chatgpt", json.dumps({"result": {"text": "Small agencies often pick Lumen or Harborline for client work because both are simple to set up."}}), 0)
        self.conn.commit()
        m = metrics.compute(self.conn, cfg, 30)
        self.assertEqual([(s_["label"], s_["answers"]) for s_ in m["segments"]["intent"]], [("Making a shortlist", 1)])
        self.assertEqual(m["segments"]["audience"][0]["label"], "Agency owner")
        self.assertGreaterEqual(m["me"]["named_any"], m["me"]["named"])
        self.assertIn("By buyer intent", report.render(m, [], []))

    def test_suggest_brief_names_the_recipe_and_spends_nothing(self):
        brief = cli.suggest_brief(self.cfg)
        for needle in ("Lumen", "Harborline", "marmalade add-prompt", "five wordings per topic", "Name the niche", "best crm for a five person agency"):
            self.assertIn(needle, brief)


    def test_failed_answers_are_retried_once_and_keep_their_reason(self):
        self.conn.execute("delete from answers")
        calls = {}

        def ask(engine, prompt, country, tag, **kw):
            calls[(engine, prompt)] = calls.get((engine, prompt), 0) + 1
            if engine == "chatgpt" and calls[(engine, prompt)] == 1:
                return json.dumps({"error": "rate_limited"}), 0.0
            if engine == "overview":
                return json.dumps({"search_metadata": {"status": "Success"}}), 0.0
            return json.dumps({"result": {"text": "People usually pick Harborline or Pipewell for this, and both have a free tier to try first."}}), 0.001

        self.cfg.max_cost = 10
        out = scan.run(self.cfg, self.conn, only=["chatgpt", "overview"], ask=ask, workers=1, log=lambda s: None, n=3)
        self.assertEqual((out["asked"], out["answered"]), (6, 3))            # ChatGPT recovered on the second try
        self.assertTrue(all(calls[k] == 2 for k in calls if k[0] == "chatgpt"))
        self.assertTrue(all(calls[k] == 1 for k in calls if k[0] == "overview"))   # a quiet Google result is not retried
        h = {x["engine"]: x for x in metrics.health(self.conn)}
        self.assertEqual(h["overview"]["reasons"], {"no AI answer shown": 3})
        self.assertEqual(scan.failure("chatgpt", '{"error": "rate_limited"}'), "rate_limited")

    def test_one_word_names_ignore_the_ordinary_word(self):
        b = [Brand("Linear", "linear.app", own=True), Brand("Jira", "atlassian.com"), Brand("monday.com", "monday.com")]
        self.assertEqual(score.brands_in("A linear process works. Teams on JIRA also like Linear, and monday.com too.", b), ["Jira", "Linear", "monday.com"])
        self.assertEqual(score.brands_in("Keep the workflow linear and simple.", b), [])

    def test_rescore_updates_history_without_asking(self):
        before = config.rows(self.conn, "select count(*) n from answers where brands like '%Tallyrow%'")[0]["n"]
        self.assertGreater(before, 0)
        self.cfg.competitors = [c for c in self.cfg.competitors if c.name != "Tallyrow"]
        self.assertGreater(scan.rescore(self.conn, self.cfg), 0)
        self.assertEqual(config.rows(self.conn, "select count(*) n from answers where brands like '%Tallyrow%'")[0]["n"], 0)
        self.assertEqual(scan.rescore(self.conn, self.cfg), 0)

    def test_language_and_country_reach_google(self):
        _, _, payload = engines.request("aimode", "meilleur crm", "FR", "fr")
        self.assertEqual((payload["hl"], payload["gl"]), ("fr", "fr"))


if __name__ == "__main__":
    unittest.main()
