"""The features that match the hosted trackers and make setup easy for agents: AI search volume, how the
engines describe you, the CDN check, question import, rivals, agent settings, JSON output and the new
MCP tools. No network, no spend."""
try:
    import tidy  # noqa: F401  (the run's temporary folders are removed when it ends)
except ImportError:                     # run as tests.test_x from the top folder
    from tests import tidy  # noqa: F401
import contextlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path

from marmalade import cli, config, connect, demand, demo, mcp, metrics, report, research, schedule

ROOT = Path(__file__).resolve().parent.parent


def run(*argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
        code = cli.main(list(argv))
    return code, out.getvalue()


def volume_reply(keywords, volumes):
    items = [{"keyword": k.lower(), "ai_search_volume": volumes.get(k.lower(), 0),
              "ai_monthly_searches": [{"year": 2026, "month": 10, "ai_search_volume": volumes.get(k.lower(), 0)},
                                      {"year": 2026, "month": 9, "ai_search_volume": 7}]} for k in keywords]
    return json.dumps({"tasks": [{"result": [{"items": items}]}]})


class Demand(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.cfg, self.conn = demo.build(self.dir)
        self.addCleanup(self.conn.close)

    def fetch(self, volumes):
        sent = []

        def call(tool, payload, method, tag, max_cost):
            sent.append(payload)
            return volume_reply(payload[0]["keywords"], volumes), 0.0114
        rows, cost = demand.fetch(self.cfg, call=call)
        return rows, cost, sent

    def test_one_call_covers_topics_brands_and_questions(self):
        topic = self.cfg.prompts[0]["topic"]
        rows, cost, sent = self.fetch({topic.lower(): 900, "lumen": 120})
        self.assertEqual(len(sent), 1)
        self.assertEqual((sent[0][0]["location_code"], sent[0][0]["language_code"]), (2840, "en"))
        kinds = {r["kind"] for r in rows}
        self.assertEqual(kinds, {"topic", "brand", "question"})
        self.assertEqual(cost, 0.0114)
        demand.save(self.conn, rows, "US")
        d = demand.stored(self.conn)
        self.assertEqual((d["topics"][topic.lower()], d["brands"]["lumen"]), (900, 120))
        self.assertEqual(d["rows"][0]["monthly"][0][0], "2026-09")                  # oldest month first
        self.assertIn("normal; the topics carry the signal", demand.text(d, self.cfg))

    def test_demand_lifts_page_actions_and_shows_in_the_report(self):
        before = {a["id"]: a for a in research.find(self.conn, self.cfg) if a["kind"] == "write"}
        topics = {p["topic"] for p in self.cfg.prompts}
        rows, _, _ = self.fetch({t.lower(): 5000 for t in topics})
        demand.save(self.conn, rows, "US")
        after = {a["id"]: a for a in research.find(self.conn, self.cfg) if a["kind"] == "write"}
        some = next(iter(after))
        self.assertGreater(after[some]["score"], before[some]["score"])
        self.assertIn("People ask AI tools about", after[some]["why"])
        page = report.render(metrics.compute(self.conn, self.cfg, 30), research.plan(self.conn), [])
        self.assertIn("Asked in AI / month", page)
        self.assertIn("5,000", page)

    def test_unknown_country_and_a_bad_reply_say_so(self):
        self.cfg.country = "ZZ"
        with self.assertRaises(SystemExit):
            demand.fetch(self.cfg, call=lambda *a, **k: ("{}", 0.0))
        self.cfg.country = "US"
        with self.assertRaises(Exception) as e:
            demand.fetch(self.cfg, call=lambda *a, **k: ('{"tasks": []}', 0.01))
        self.assertIn("expected shape", str(e.exception))

    def test_no_volume_yet_is_not_an_error(self):
        self.assertIsNone(demand.stored(self.conn))
        self.assertIn("marmalade volume", demand.text(None, self.cfg))


class Profile(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.cfg, self.conn = demo.build(self.dir)
        self.addCleanup(self.conn.close)

    def test_each_engine_gets_one_sentence_and_the_tone_mix(self):
        m = metrics.compute(self.conn, self.cfg, 30)
        p = m["profile"]
        self.assertGreater(p["named"], 0)
        self.assertEqual(len({q["engine"] for q in p["quotes"]}), len(p["quotes"]))
        self.assertTrue(all("Lumen" in q["sentence"] for q in p["quotes"]))
        self.assertGreater(p["toned"], 0)
        page = report.render(m, research.plan(self.conn), [])
        self.assertIn("How the engines describe Lumen", page)
        self.assertIn("How the engines describe Lumen", report.markdown(m, research.plan(self.conn)))


class SiteCheck(unittest.TestCase):
    PAGE = "<html><body>" + "<p>Plenty of words about the product here. </p>" * 40 + "</body></html>"

    def audit(self, bot):
        get = lambda url: (200, self.PAGE) if url.endswith("/") else (404, "")
        return research.audit_site("x.example", get=get, as_bot=bot)

    def test_a_cdn_that_turns_ai_crawlers_away_is_named(self):
        res = self.audit(lambda url, ua: (403, "") if "OAI-SearchBot" in ua or "GPTBot" in ua else (200, self.PAGE))
        self.assertFalse(res["bots"][0])
        self.assertIn("GPTBot (403), OAI-SearchBot (403)", res["bots"][1])
        training = self.audit(lambda url, ua: (403, "") if "GPTBot" in ua or "ClaudeBot" in ua else (200, self.PAGE))
        self.assertTrue(training["bots"][0], "a CDN that turns away only the bots that collect training data blocks no answer")
        self.assertEqual(training["bots"][1], "a request that says it is OAI-SearchBot or PerplexityBot gets the page; GPTBot (403) and ClaudeBot (403) "
                                              "collect training data and are turned away, which is your choice")
        one = self.audit(lambda url, ua: (403, "") if "ClaudeBot" in ua else (200, self.PAGE))
        self.assertTrue(one["bots"][1].endswith("gets the page; ClaudeBot (403) collects training data and is turned away, which is your choice"))
        challenge = self.audit(lambda url, ua: (200, "<title>Just a moment...</title>"))
        self.assertFalse(challenge["bots"][0])
        fine = self.audit(lambda url, ua: (200, self.PAGE))
        self.assertTrue(fine["bots"][0])
        self.assertIn("bots", research.TECH)

    def test_a_home_page_too_big_to_reach_its_text_is_not_judged(self):
        huge = "<html><head><style>" + "a{color:red}" * (research.HOME_LIMIT // 12 + 1)
        res = research.audit_site("x.example", get=lambda url: (200, huge) if url.endswith("/") else (404, ""))
        self.assertIsNone(res["renders"][0])
        self.assertIn("could not check", res["renders"][1])

    def test_discover_reads_comma_series_and_skips_languages(self):
        from marmalade import score
        text = "For SaaS teams, I'd shortlist PostHog, LogRocket, FullStory, and Sentry. SDKs exist for Python, React, Node.js and iOS."
        self.assertEqual(score.names_in_lists(text), {"PostHog", "LogRocket", "FullStory", "Sentry"})
        self.assertEqual(score.names_in_lists("Pricing, features, and support matter."), set())

    def test_a_dropped_connection_is_turned_away_after_one_more_try(self):
        tries = []
        res = self.audit(lambda url, ua: tries.append(ua) or (0, ""))
        self.assertFalse(res["bots"][0])
        self.assertIn("GPTBot (no answer)", res["bots"][1])
        self.assertEqual(len(tries), 2 * len(research.BOT_UAS))
        flaky = iter([(0, "")] + [(200, self.PAGE)] * 10)
        self.assertTrue(self.audit(lambda url, ua: next(flaky))["bots"][0])

    def test_a_captcha_or_bot_script_on_the_page_does_not_hide_the_check(self):
        page = self.PAGE.replace("<body>", '<body><script src="/cdn-cgi/challenge-platform/scripts/jsd/main.js"></script>'
                                           '<div class="g-recaptcha">captcha</div>')
        res = research.audit_site("x.example", get=lambda url: (200, page) if url.endswith("/") else (404, ""), as_bot=lambda url, ua: (403, ""))
        self.assertFalse(res["bots"][0])
        shown = lambda url: (200, "<html><title>Just a moment...</title></html>") if url.endswith("/") else (404, "")
        challenged = research.audit_site("x.example", get=shown, as_bot=lambda url, ua: (403, ""))
        self.assertIsNone(challenged["bots"][0])
        self.assertIn("could not check", challenged["bots"][1])

    def test_series_without_openers_days_or_a_last_comma(self):
        from marmalade import score
        self.assertEqual(score.names_in_lists("Overall, HubSpot, Pipedrive, and Zoho are the safest picks."), {"HubSpot", "Pipedrive", "Zoho"})
        self.assertEqual(score.names_in_lists("Popular picks are HubSpot, Pipedrive, Zoho and Salesforce."),
                         {"HubSpot", "Pipedrive", "Zoho", "Salesforce"})
        self.assertEqual(score.names_in_lists("Support is open Monday, Tuesday, and Friday."), set())
        import time
        start = time.time()
        score.names_in_lists("\n" * 200000 + "x")
        self.assertLess(time.time() - start, 1.0)               # runs of blank lines once took seconds

    def test_with_a_stand_in_and_no_bot_fetcher_the_check_is_left_out(self):
        res = research.audit_site("x.example", get=lambda url: (200, self.PAGE) if url.endswith("/") else (404, ""))
        self.assertNotIn("bots", res)


class FreeAudit(unittest.TestCase):
    """`marmalade audit SITE` works with no project and no key: the free first step."""
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.real, self.resolve = research.audit_site, research._resolve
        self.addCleanup(setattr, research, "audit_site", self.real)
        self.addCleanup(setattr, research, "_resolve", self.resolve)
        def resolve(host, port, **kw):           # like the system resolver, offline: an address stays itself
            ip = host if host.replace(".", "").isdigit() else "127.0.0.1" if "home" in host else "93.184.215.14"
            return [(2, 1, 6, "", (ip, port))]
        research._resolve = resolve

    def fake(self, res):
        seen = []
        research.audit_site = lambda domain: seen.append(domain) or res
        return seen

    def test_a_site_needs_no_project(self):
        seen = self.fake({"robots": (False, "blocks GPTBot"), "sitemap": (True, "12 URLs listed"), "schema": (None, "could not check: x")})
        code, out = run("-C", self.dir, "audit", "https://www.Example.com/pricing?ref=1#top")
        self.assertEqual((code, seen), (0, ["www.example.com"]))           # the host as typed: www. can be a different site
        self.assertIn("Can AI bots read www.example.com?", out)
        self.assertIn("-> Let AI bots read the site", out)
        self.assertIn("1 to fix. 1 could not be checked.", out)
        self.assertIn("Step 2 of 3", out)
        self.assertIn("`marmalade start www.example.com`", out)             # the host as typed: it may answer only on www.
        self.assertFalse((Path(self.dir) / "marmalade.toml").exists())
        self.assertEqual(json.loads(run("-C", self.dir, "audit", "example.com", "--json")[1])["checks"]["robots"]["ok"], False)
        seen = self.fake({"robots": (True, "AI bots are allowed")})
        code, out = run("-C", self.dir, "audit", "pages.example/tracker/")  # a folder with a slash at its end: the site lives there
        self.assertEqual((code, seen), (0, ["pages.example/tracker"]))
        self.assertIn("Can AI bots read pages.example/tracker?", out)

    def test_a_site_that_turns_the_check_away_is_not_judged(self):
        self.fake({k: (None, "could not check: https://example.com/ answered 403") for k in ("robots", "sitemap")})
        out = run("-C", self.dir, "audit", "example.com")[1]
        self.assertIn("Could not check example.com", out)
        self.assertNotIn("Nothing to fix", out)

    def test_private_addresses_are_refused_before_any_request(self):
        seen = self.fake({})
        for site in ("home.example", "127.0.0.1", "192.168.1.1", "printer.local"):
            with self.assertRaises(SystemExit) as e:
                run("-C", self.dir, "audit", site)
            self.assertIn("private or local", str(e.exception))
        self.assertEqual(seen, [])

    def test_no_site_and_no_project_says_what_to_type(self):
        with self.assertRaises(SystemExit) as e:
            run("-C", self.dir, "audit")
        self.assertIn("marmalade audit yoursite.com", str(e.exception))


class Facts(unittest.TestCase):
    """An answer is never graded against the template's placeholders: an unfilled facts.md raised false
    "contradicts facts.md" alerts on a real scan."""
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.assertEqual(run("-C", str(self.dir), "init", "--example", "saas", "--category", "CRM", "--no-agents")[0], 0)

    def facts(self, text=None):
        if text is not None:
            (self.dir / "facts.md").write_text(text, encoding="utf-8")
        return config.load(self.dir).facts_text()

    def test_the_unfilled_template_counts_as_no_facts(self):
        self.assertEqual(self.facts(), "")
        self.assertEqual(self.facts("# Facts about Acme\n\n"), "")
        code, out = run("-C", str(self.dir), "doctor")
        self.assertIn("facts.md: missing, empty or still the template", out)

    def test_real_facts_are_kept_and_the_placeholders_dropped(self):
        text = config.FACTS_TEMPLATE.replace("- What it is, in one sentence.", "- Acme is a CRM for florists.")
        got = self.facts(text + "- Plans: Solo $9 a month.\n")
        self.assertIn("Acme is a CRM for florists.", got)
        self.assertIn("Solo $9", got)
        self.assertNotIn("Pricing: plan names and prices.", got)
        self.assertNotIn("Free trial: length and limits.", got)


class Questions(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        cfg, conn = demo.build(self.dir)
        conn.close()

    def write(self, name, text):
        p = Path(self.dir) / name
        p.write_text(text, encoding="utf-8")
        return str(p)

    def test_a_tracker_export_comes_in_with_topics_and_intents(self):
        f = self.write("export.csv", 'Prompt,Topic,Intent\n"which crm has a mobile app, for field sales",Mobile,Comparing\n'
                                     "best crm for a five person agency,Agencies,exploring\n,Empty,\n")
        code, out = run("-C", self.dir, "add-prompt", "--from", f)
        self.assertIn("tracking 1 new question", out)                         # one new, one already tracked, one blank
        added = [p for p in config.load(self.dir).prompts if p["text"].startswith("which crm has a mobile app")][0]
        self.assertEqual((added["topic"], added["intent"]), ("Mobile", "versus"))

    def test_plain_lines_with_commas_are_questions_not_columns(self):
        f = self.write("list.txt", "# my questions\nwhich crm, if any, works offline\nhow do we, as a team, share a pipeline\n")
        run("-C", self.dir, "add-prompt", "--from", f, "--topic", "Teams")
        texts = {p["text"]: p["topic"] for p in config.load(self.dir).prompts}
        self.assertEqual(texts.get("which crm, if any, works offline"), "Teams")
        self.assertIn("how do we, as a team, share a pipeline", texts)
        with self.assertRaises(SystemExit):
            cli.main(["-C", self.dir, "add-prompt"])

    def test_a_header_row_is_never_a_question(self):
        one = self.write("one.csv", 'Prompt\nbest crm for a florist\n"crm with offline mode, for vans"\n')
        self.assertEqual([r["text"] for r in config.read_questions(one)], ["best crm for a florist", "crm with offline mode, for vans"])
        named = self.write("named.csv", 'Prompt Text,Topic\n"best crm, for agencies",CRM\n')
        self.assertEqual([(r["text"], r["topic"]) for r in config.read_questions(named)], [("best crm, for agencies", "CRM")])
        with self.assertRaises(SystemExit) as e:
            config.read_questions(self.write("bad.csv", "Search phrase,Topic\nbest crm,CRM\n"))
        self.assertIn("no column of questions", str(e.exception))

    def test_a_list_takes_the_persona_intent_and_audience_given(self):
        f = self.write("list.txt", "crm that works for a team of plumbers\n")
        self.assertEqual(run("-C", self.dir, "add-prompt", "--from", f, "--persona", "shopper", "--intent", "choosing", "--audience", "trades")[0], 0)
        p = config.load(self.dir).prompts[-1]
        self.assertEqual((p["persona"], p.get("intent"), p.get("audience")), ("shopper", "choosing", "trades"))

    def test_a_short_or_numeric_alias_is_refused(self):
        for alias in ("1", "AI", "#2"):
            with self.assertRaises(SystemExit):
                config.add_competitor(self.dir, "Quillo", "quillo.example", [alias])
        self.assertTrue(config.add_competitor(self.dir, "Quillo", "quillo.example", ["Quillo CRM"]))

    def test_a_nan_cap_is_refused(self):
        import re
        p = Path(self.dir) / "marmalade.toml"
        p.write_text(re.sub(r"(?m)^max_cost = .*$", "max_cost = nan", p.read_text(encoding="utf-8")), encoding="utf-8")
        with self.assertRaises(SystemExit) as e:
            config.load(self.dir)
        self.assertIn("ordinary number", str(e.exception))

    def test_an_unreadable_log_says_what_to_do(self):
        if os.name == "nt" or os.geteuid() == 0:
            self.skipTest("file permissions do not stop this user")
        f = Path(self.write("locked.log", "x\n"))
        f.chmod(0)
        self.addCleanup(f.chmod, 0o644)
        with self.assertRaises(SystemExit) as e:
            run("-C", self.dir, "traffic", str(f))
        self.assertIn("sudo cp", str(e.exception))

    def test_a_rival_is_added_once_and_the_history_is_reread(self):
        code, out = run("-C", self.dir, "add-competitor", "Tallyrow Two", "--domain", "https://www.tallyrow2.example/x", "--alias", "Tallyrow 2")
        self.assertIn("tracking Tallyrow Two", out)
        rival = [b for b in config.load(self.dir).competitors if b.name == "Tallyrow Two"][0]
        self.assertEqual((rival.domain, rival.aliases), ("tallyrow2.example", ["Tallyrow 2"]))
        self.assertIn("already tracked", run("-C", self.dir, "add-competitor", "tallyrow two")[1])


class Agents(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        cfg, conn = demo.build(self.dir)
        conn.close()

    def test_init_connects_claude_code_cursor_and_vs_code(self):
        d = tempfile.mkdtemp()
        run("-C", d, "init")
        claude = json.loads((Path(d) / ".mcp.json").read_text(encoding="utf-8"))["mcpServers"]["marmalade"]
        self.assertEqual(claude["args"][-3:], ["-C", str(Path(d).resolve()), "mcp"])
        self.assertTrue(os.path.isabs(claude["command"]))
        self.assertIn("marmalade", json.loads((Path(d) / ".vscode/mcp.json").read_text(encoding="utf-8"))["servers"])
        self.assertIn("marmalade", json.loads((Path(d) / ".cursor/mcp.json").read_text(encoding="utf-8"))["mcpServers"])
        self.assertIn("## Money", (Path(d) / "AGENTS.md").read_text(encoding="utf-8"))
        self.assertIn(".mcp.json", (Path(d) / ".gitignore").read_text(encoding="utf-8"))
        bare = tempfile.mkdtemp()
        run("-C", bare, "init", "--no-agents")
        self.assertFalse((Path(bare) / ".mcp.json").exists())

    def test_connect_keeps_other_servers_and_leaves_bad_files_alone(self):
        (Path(self.dir) / ".mcp.json").write_text(json.dumps({"mcpServers": {"other": {"command": "x"}}}), encoding="utf-8")
        (Path(self.dir) / ".cursor").mkdir()
        (Path(self.dir) / ".cursor/mcp.json").write_text("{not json", encoding="utf-8")
        (Path(self.dir) / "AGENTS.md").write_text("mine", encoding="utf-8")
        done = dict(connect.write(self.dir))
        self.assertEqual(set(json.loads((Path(self.dir) / ".mcp.json").read_text(encoding="utf-8"))["mcpServers"]), {"other", "marmalade"})
        self.assertEqual(done[".mcp.json"], "added to")
        self.assertIn("not valid JSON", done[".cursor/mcp.json"])
        self.assertEqual((Path(self.dir) / "AGENTS.md").read_text(encoding="utf-8"), "mine")
        self.assertEqual(dict(connect.write(self.dir))[".mcp.json"], "already set")

    def test_connect_keeps_what_was_added_by_hand_and_doctor_looks_for_the_entry(self):
        root = Path(self.dir)
        connect.write(root)
        p = root / ".mcp.json"
        d = json.loads(p.read_text(encoding="utf-8"))
        d["mcpServers"]["marmalade"]["env"] = {"TREG_ORG": "acme"}
        p.write_text(json.dumps(d), encoding="utf-8")
        connect.write(root)
        self.assertEqual(json.loads(p.read_text(encoding="utf-8"))["mcpServers"]["marmalade"]["env"], {"TREG_ORG": "acme"})
        (root / ".vscode/mcp.json").write_text('{"servers": {}}', encoding="utf-8")
        self.assertNotIn(".vscode/mcp.json", connect.connected(root))
        (root / ".vscode/mcp.json").write_text('// mine\n{"servers": {"marmalade": {"command": "marmalade"}}}', encoding="utf-8")
        self.assertIn(".vscode/mcp.json", connect.connected(root))

    def test_mcp_refuses_values_that_are_not_text_and_outlives_deep_nesting(self):
        call = lambda name, args: mcp.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": name, "arguments": args}}, self.dir)["result"]
        for name, args in (("add_competitor", {"name": "Zed", "aliases": [None, 1]}), ("add_competitor", {"name": "Zed", "aliases": ["1"]}),
                           ("add_competitor", {"name": 5}), ("add_question", {"text": 123}), ("price_scan", {"sample": "nan"}),
                           ("price_scan", {"engines": ["chatgpt", 3]})):
            self.assertTrue(call(name, args)["isError"], (name, args))
        self.assertEqual(len(config.load(self.dir).competitors), 4)
        out = io.StringIO()
        mcp.serve(self.dir, io.StringIO("[" * 100000 + "\n" + json.dumps({"jsonrpc": "2.0", "id": 7, "method": "ping"}) + "\n"), out)
        replies = [json.loads(x) for x in out.getvalue().splitlines()]
        self.assertEqual((replies[0]["error"]["code"], replies[1]["id"]), (-32700, 7))

    def test_json_output_parses_for_every_agent_facing_command(self):
        for argv in (["doctor"], ["status"], ["next"], ["plan"], ["scan", "--dry-run"], ["volume", "--dry-run"], ["traffic"]):
            code, out = run("-C", self.dir, *argv, "--json")
            self.assertEqual(code, 0, argv)
            json.loads(out)
        self.assertEqual(json.loads(run("cost", "--json")[1])["per_scan"], 1.125)
        doc = json.loads(run("-C", self.dir, "doctor", "--json")[1])
        self.assertEqual(doc["first_look"]["command"], "marmalade scan --sample 10 --engines chatgpt,overview,perplexity")
        self.assertIn("notes", doc)

    def test_the_new_mcp_tools(self):
        call = lambda name, args=None: mcp.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": name, "arguments": args or {}}}, self.dir)["result"]
        out = lambda name, args=None: json.loads(call(name, args)["content"][-2:][0]["text"])
        self.assertIn("scan", out("get_status"))
        price = out("price_scan", {"engines": "chatgpt,overview", "sample": 3})
        self.assertEqual((price["answers"], price["paid"]), (6, True))
        self.assertEqual(price["command"], "marmalade scan --engines chatgpt,overview --sample 3")
        self.assertTrue(out("add_question", {"text": "which crm works on a phone with no signal", "intent": "Has a problem"})["added"])
        self.assertEqual(config.load(self.dir).prompts[-1]["intent"], "problem")
        rival = out("add_competitor", {"name": "Quillo", "domain": "quillo.example", "aliases": ["Quillo CRM"]})
        self.assertTrue(rival["added"])
        self.assertTrue(call("add_competitor", {"name": "Quillo", "aliases": "not a list"})["isError"])
        self.assertIn("quotes", out("get_brand_facts"))
        self.assertIn("note", out("get_search_volume"))
        self.assertIn("bot_hits", out("get_ai_traffic"))
        real = research.audit_site
        research.audit_site = lambda domain: {"llms_txt": (False, "not found")}
        try:
            checked = out("run_site_check")
            self.assertEqual(checked["llms_txt"], {"ok": False, "detail": "not found"})
            self.assertEqual((checked["readiness"]["score"], checked["readiness"]["failed"]), (0, 1))
            self.assertTrue(checked["readiness"]["fix"]["llms_txt"].startswith("marmalade llms-txt "))
            self.assertEqual(set(checked) - {"benchmark"}, {"llms_txt", "readiness"})
        finally:
            research.audit_site = real
        names = [t["name"] for t in mcp.handle({"jsonrpc": "2.0", "id": 2, "method": "tools/list"}, self.dir)["result"]["tools"]]
        self.assertEqual(len(names), 35)
        self.assertIn("get_report", names)
        self.assertIn("draft_llms_txt", names)


class Files(unittest.TestCase):
    def test_the_repo_carries_notes_for_agents_and_people(self):
        for f in ("AGENTS.md", "CLAUDE.md", "llms.txt", "RELEASING.md", "docs/traffic.md", "docs/pypi.md",
                  ".github/ISSUE_TEMPLATE/bug.yml", ".github/workflows/release.yml"):
            self.assertTrue((ROOT / f).is_file(), f)
        self.assertEqual((ROOT / "CLAUDE.md").read_text(encoding="utf-8").strip(), "@AGENTS.md")
        for line in (ROOT / "llms.txt").read_text(encoding="utf-8").splitlines():
            if line.startswith("- ["):
                path = line.split("/main/")[1].split(")")[0]
                self.assertTrue((ROOT / path).is_file(), path)

    def test_the_workflow_reads_either_slack_secret(self):
        flow = schedule.github_workflow()
        self.assertIn("secrets.MARMALADE_SLACK_WEBHOOK || secrets.SLACK_WEBHOOK", flow)
        self.assertIn("TREG_ORG: ${{ secrets.TREG_ORG }}", flow)


if __name__ == "__main__":
    unittest.main()
