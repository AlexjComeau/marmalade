"""Your own pages: which of them fit a question, how much text each has of its own apart from the menu and footer
it shares with the rest of the site, and the site check that finds thin ones. Also what a scan covers: the
questions it asks before it spends, the market, and your niche. A made-up site served by a stand-in. No network."""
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
from unittest import mock

from marmalade import build, cli, config, demo, draft, metrics, report, research, scan

BASE = "https://lumen.example"
NAV = ("<header><nav><ul><li><a href='/'>Lumen</a></li><li>Features</li><li>Pricing</li><li>About</li></ul>"
       "<p>The CRM for small agencies that live in their inbox.</p></nav></header>")
FOOT = "<footer><p>Lumen, made for small agencies.</p><p>Contact us at hello@lumen.example</p></footer>"


def page(title, body):
    return f"<html><head><title>{title} - Lumen</title></head><body>{NAV}<main><h1>{title}</h1>{body}</main>{FOOT}</body></html>"


LONG = "".join(f"<p>In year {n}, Lumen grew from a tool for one agency that kept losing client work in email threads into a CRM for many.</p>" for n in range(1, 9))
SITE = {
    "/": (200, page("Lumen", "<p>Lumen is a CRM for small agencies.</p>")),
    "/robots.txt": (200, "User-agent: *\nAllow: /\nSitemap: https://lumen.example/sitemap_index.xml\n"),
    "/sitemap_index.xml": (200, "<sitemapindex><sitemap><loc>https://lumen.example/page-sitemap.xml</loc></sitemap>"
                                "<sitemap><loc>https://lumen.example/feature-sitemap.xml</loc></sitemap></sitemapindex>"),
    "/page-sitemap.xml": (200, "<urlset>" + "".join(f"<url><loc>{BASE}{p}</loc></url>" for p in ("/", "/about/", "/pricing/", "/logo.png")) + "</urlset>"),
    "/feature-sitemap.xml": (200, "<urlset>" + "".join(f"<url><loc>{BASE}{p}</loc></url>" for p in
                                                       ("/features/gmail-inbox/", "/features/pipeline/", "/features/reports/", "/features/api/")) + "</urlset>"),
    "/about/": (200, page("About", LONG)),
    "/pricing/": (200, page("Pricing", "".join(f"<p>Plan {n}: everything a small agency needs to track its clients, deals and the inbox, billed monthly.</p>" for n in range(6)))),
    "/features/gmail-inbox/": (200, page("Gmail inbox CRM", "<p>Track deals without leaving Gmail.</p>")),
    "/features/pipeline/": (200, page("Pipeline", "<p>See every deal on one board.</p>")),
    "/features/reports/": (200, page("Reports", "<p>Weekly numbers for each client.</p>")),
    "/features/api/": (200, page("API", "<p>Connect Lumen to your own tools.</p>")),
}


def get(url, timeout=20):
    path = url.replace(BASE, "") or "/"
    return SITE.get(path, (404, "") if path.startswith("/") else (200, page("Elsewhere", "<p>" + "A long third-party review of agency CRMs. " * 40 + "</p>")))


def run(*argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
        code = cli.main(list(argv))
    return code, out.getvalue()


class OwnPages(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.cfg, self.conn = demo.build(self.dir)
        self.addCleanup(self.conn.close)

    def test_own_words_leave_out_the_menu_and_footer(self):
        pages = {BASE + p: SITE[p][1] for p in ("/features/gmail-inbox/", "/features/pipeline/", "/about/")}
        own = research.own_text(pages, [SITE["/"][1]])
        self.assertEqual(own[BASE + "/features/gmail-inbox/"], ["Gmail inbox CRM", "Track deals without leaving Gmail."])
        self.assertNotIn("The CRM for small agencies that live in their inbox.", sum(own.values(), []))
        self.assertGreater(research._words(own[BASE + "/about/"]), research.THIN)

    def test_pages_are_matched_by_the_words_in_their_address(self):
        urls = [BASE + p for p in ("/features/gmail-inbox/", "/features/pipeline/", "/features/reports/", "/features/api/", "/about/", "/")]
        self.assertEqual(research.fitting("which crm works inside the gmail inbox", urls), [BASE + "/features/gmail-inbox/"])
        self.assertEqual(research.fitting("best features for a small team", urls), [])   # "features" is in most addresses
        self.assertEqual(research.keys("scheduling schedules costs costing"), {"schedul", "cost"})

    def test_the_site_check_finds_thin_pages(self):
        res = research.audit_site("lumen.example", get=get)
        ok, detail = res["thin"]
        self.assertFalse(ok)
        self.assertRegex(detail, r"^4 of the 6 pages checked have under 60 words of their own, such as /features/")
        self.assertEqual(len(res.found["urls"]), 7)                                  # the home page counts; the logo does not
        self.assertEqual({r["url"] for r in res.found["pages"]} >= {BASE + "/about/", BASE + "/features/api/"}, True)
        research.save_audit(self.conn, res)
        self.assertEqual(len(config.get_meta(self.conn, "sitemap")["urls"]), 7)
        self.assertEqual(self.conn.execute("select own from pages where url = ?", (BASE + "/features/api/",)).fetchone()[0], 7)
        self.assertIn("thin", research.TECH)
        self.assertIn("pages with their own text", cli._audit_text("lumen.example", res, project=True))
        shell = (200, "<html><head><title>Lumen</title></head><body><div id='root'></div><script>app()</script></body></html>")
        app = {k: (shell if not k.endswith((".txt", ".xml")) else v) for k, v in SITE.items()}
        res = research.audit_site("lumen.example", get=lambda url, timeout=20: app.get(url.replace(BASE, "") or "/", (404, "")))
        self.assertEqual(res["thin"][0], None)                                       # a JavaScript app: every page looks empty

    def test_why_finds_the_page_of_yours_that_fits(self):
        target = next(a for a in research.plan(self.conn) if a["kind"] == "write")
        prompt = target["prompts"][0]
        self.conn.execute("update answers set urls = ? where prompt = ?", (json.dumps(["https://reviews.example/agency-crms"]), prompt))
        self.conn.execute("update answers set urls = '[]' where urls like '%lumen.example%'")
        self.conn.commit()
        with mock.patch.object(research, "fitting", side_effect=lambda q, urls, n=5: [BASE + "/features/gmail-inbox/"]):
            w = research.why(self.conn, self.cfg, prompt, get=get)
        self.assertEqual([f["url"] for f in w["fits"]], [BASE + "/features/gmail-inbox/"])
        self.assertTrue(w["fits"][0]["thin"])
        self.assertTrue(any(g.startswith("Your pages that fit this question best: /features/gmail-inbox/ (") and "It is thin" in g for g in w["gaps"]))
        self.assertIn("fits this question (thin)", research.why_text(w, self.cfg))
        b = build.brief(self.conn, self.cfg, target["id"], get=get)
        md = build.brief_markdown(b)
        self.assertIn("## Your pages that fit this question", md)
        self.assertTrue(b["outline"][0].startswith(f"Start from your page {BASE}/features/gmail-inbox/"))

    def test_the_plan_points_at_pages_of_yours_to_expand(self):
        config.set_meta(self.conn, "sitemap", {"checked": "2026-11-27", "urls": [BASE + "/features/gmail-inbox/", BASE + "/about/"]})
        research.save_pages(self.conn, [{"url": BASE + "/features/gmail-inbox/", "title": "Gmail inbox CRM", "words": 40, "own": 9}])
        self.conn.commit()
        page = next(a for a in research.find(self.conn, self.cfg) if a["kind"] == "write" and "gmail inbox" in a["prompts"][0])
        self.assertIn(f"check whether one of these pages of ours already covers this and could be expanded instead: {BASE}/features/gmail-inbox/ (9 words of its own)",
                      page["handoff"])


class Covers(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.cfg, self.conn = demo.build(self.dir)
        self.addCleanup(self.conn.close)

    def test_a_dry_run_lists_what_it_will_ask(self):
        self.conn.execute("delete from answers where day = (select max(day) from answers)")   # nothing asked yet today
        self.conn.commit()
        code, out = run("-C", self.dir, "scan", "--sample", "4", "--engines", "chatgpt,perplexity", "--dry-run")
        self.assertEqual(code, 0)
        self.assertRegex(out, r"It asks 4 of your \d+ questions, on ChatGPT and Perplexity, as a buyer in the US, in English, once each:")
        self.assertIn("  1. ", out)
        self.assertIn("Another market?", out)
        code, out = run("-C", self.dir, "scan", "--sample", "4", "--engines", "chatgpt", "--dry-run", "--json")
        d = json.loads(out)
        self.assertEqual((len(d["questions"]), d["engines"], d["country"], d["language"]), (4, ["chatgpt"], "US", "en"))

    def test_the_report_says_what_the_answers_cover(self):
        m = metrics.compute(self.conn, self.cfg, 30)
        self.assertEqual(report.covers(m), "Every question was asked as a buyer in the US, in English.")
        m["coverage"] = dict(m["coverage"], asked=10, questions=25, engines=3, engines_set=6)
        self.assertTrue(report.covers(m).startswith("These answers cover 10 of your 25 questions on 3 of your 6 engines, asked as a buyer in the US"))
        self.assertIn(report.covers(m), report.render(m, [], []))
        self.assertIn(report.covers(m), report.markdown(m, []))
        self.assertEqual(metrics.market("CA", "fr"), "a buyer in Canada, in French")

    def test_your_niche_and_the_rest(self):
        config.set_brand(self.dir, "niche", '"gmail"')                              # a plain string works too
        cfg = config.load(self.dir)
        self.assertEqual(cfg.niche, ["gmail"])
        m = metrics.compute(self.conn, cfg, 30)
        n = m["niche"]
        self.assertFalse(n["detected"])
        self.assertEqual(n["in"]["answers"] + n["out"]["answers"], m["answers"])
        page = report.render(m, [], [])
        self.assertIn('<h2 id="niche">Your niche and the rest</h2>', page)
        self.assertIn("<td>Questions that name gmail</td>", page)
        self.assertIn("| Questions that name gmail |", report.markdown(m, []))
        cfg.niche = []
        cfg.prompts = [{"text": t, "topic": "x", "persona": "shopper"} for t in
                       ("Which agency CRM works with Shopify stores?", "What should a Shopify agency use to track clients?",
                        "Best CRM for a Shopify partner?", "How do agencies track client work?", "Which CRM is cheapest for five people?")]
        self.assertEqual(metrics.niche_terms(cfg), (["Shopify"], True))           # in 3 of 5 questions, capitalised
        cfg.prompts = cfg.prompts[3:] * 2
        self.assertEqual(metrics.niche_terms(cfg), ([], False))


class Market(unittest.TestCase):
    def test_the_home_page_says_where_it_sells(self):
        canada = '<html lang="en-CA"><head><title>Acmedesk</title></head><body><script type="application/ld+json">{"addressCountry": "CA"}</script></body></html>'
        site = draft.read_site("acmedesk.example", get=lambda url: (200, canada))
        self.assertEqual((site["country"], site["language"]), ("CA", "en"))
        self.assertEqual(draft.market('<html lang="fr-FR">', "x.example"), ("FR", "fr"))
        self.assertEqual(draft.market("<html>", "shop.example.co.uk"), ("GB", ""))
        self.assertEqual(draft.market("<html>", "x.example"), ("", ""))
        folder = Path(tempfile.mkdtemp())
        drafted = {"description": "Help desk software.", "rivals": [], "niche": ["Shopify"],
                   "prompts": [{"text": "best help desk for a shopify store", "topic": "Fit", "persona": "shopper", "intent": "shortlist", "audience": None}]}
        draft.write_project(folder, site, drafted)
        cfg = config.load(folder)
        self.assertEqual((cfg.country, cfg.language, cfg.niche), ("CA", "en", ["Shopify"]))

    def test_the_draft_keeps_a_niche_and_fill_adds_it(self):
        reply = json.dumps({"description": "Help desk software", "niche": ["Shopify", "Acmedesk"], "rivals": [["Harborline", "harborline.example"]],
                            "questions": [["which help desk should a five person shopify store use", "Fit", "shortlist"]]})
        call = lambda tool, payload, method, tag, **kw: (json.dumps({"output": [{"type": "message", "content": [{"text": reply}]}]}), 0.003)
        d, _ = draft.draft({"domain": "acmedesk.example", "name": "Acmedesk", "description": ""}, call=call)
        self.assertEqual(d["niche"], ["Shopify"])                                    # a niche that names the brand is dropped
        folder = Path(tempfile.mkdtemp())
        draft.write_project(folder, {"domain": "acmedesk.example", "name": "Acmedesk", "description": ""}, None)
        draft.fill(folder, d)
        self.assertEqual(config.load(folder).niche, ["Shopify"])

    def test_start_shows_the_market_and_the_questions_before_the_first_look(self):
        folder = Path(tempfile.mkdtemp())
        draft.write_project(folder, {"domain": "acmedesk.example", "name": "Acmedesk", "description": ""},
                            {"description": "", "rivals": [config.Brand("Harborline", "harborline.example")],
                             "prompts": [{"text": f"best help desk for {n} people", "topic": "Size", "persona": "shopper", "intent": None, "audience": None} for n in range(2, 8)]})
        with mock.patch.dict(os.environ, TREG_TOKEN="trg_test_12345", MARMALADE_NO_INPUT="1"):
            code, out = run("-C", str(folder), "start", "--no-input")
        self.assertIn("as a buyer in the US, in English, once each:", out)
        self.assertIn("1. best help desk for 2 people", out)
        self.assertIn("Another market? Set country and language under [scan]", out)
        conn = config.db(folder)
        self.addCleanup(conn.close)
        d = cli.doctor_data(config.load(folder), conn)
        self.assertEqual((d["country"], d["language"], d["niche"]), ("US", "en", []))


class Polish(unittest.TestCase):
    """The small fixes from the same test: a rival narrowed to part of a vendor's site, a site that refuses a
    request naming no client, and prices that match what answers really cost."""
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.cfg, self.conn = demo.build(self.dir)
        self.addCleanup(self.conn.close)

    def test_a_rival_can_be_one_part_of_a_vendors_site(self):
        code, _ = run("-C", self.dir, "add-competitor", "Viewpoint", "--domain", "https://www.Trimble.example/", "--path", "/en/products/Viewpoint/")
        self.assertEqual(code, 0)
        self.assertIn('path = "/en/products/viewpoint"', (Path(self.dir) / config.CONFIG).read_text(encoding="utf-8"))
        cfg = config.load(self.dir)
        rival = next(c for c in cfg.competitors if c.name == "Viewpoint")
        self.assertEqual(rival.domain, "trimble.example/en/products/viewpoint")
        from marmalade import score
        self.assertEqual(score.kind_of("https://www.trimble.example/en/products/viewpoint/vista", cfg), "competitor")
        self.assertEqual(score.kind_of("https://www.trimble.example/en/solutions/finance", cfg), "other")   # another product of the vendor
        self.assertTrue(score.cites(["https://trimble.example/en/products/viewpoint"], rival.domain))
        self.assertFalse(score.cites(["https://trimble.example/en/products/viewpointer"], rival.domain))
        config.add_competitor(self.dir, "Vista Ops", "trimble.example")
        config.add_competitor(self.dir, "Field Ops", "trimble.example")
        notes = cli.doctor_data(config.load(self.dir), self.conn)["notes"]
        self.assertTrue(any(n.startswith("Vista Ops and Field Ops share the site trimble.example") for n in notes))

    def test_the_site_check_notes_a_site_that_refuses_plain_requests(self):
        page = "<html><head><script type='application/ld+json'>{}</script></head><body>" + "<p>Plenty of words about the product here.</p>" * 40 + "</body></html>"
        get = lambda url, timeout=20: (200, page) if url.endswith("/") else (404, "")
        plain = lambda url, ua: (403, "") if ua == research.PLAIN_UA else (200, page)
        ok, detail = research.audit_site("x.example", get=get, as_bot=plain)["bots"]
        self.assertTrue(ok)                                                          # AI crawlers still get in
        self.assertIn("a plain request with no bot name (Python's own) got 403", detail)
        ok, detail = research.audit_site("x.example", get=get, as_bot=lambda url, ua: (200, page))["bots"]
        self.assertNotIn("names no client", detail)

    def test_the_first_look_is_priced_at_what_answers_cost(self):
        from marmalade import engines
        self.assertEqual(engines.ENGINES["perplexity"]["est"], 0.002)              # measured 0.0016 to 0.00195 an answer
        n, est = scan.estimate(self.cfg, ["chatgpt", "overview", "perplexity"], 10, judge=False)
        self.assertEqual(round(est / (n / 3), 5), 0.00495)                          # a question on the three first-look engines
        self.assertIn("about $0.05", cli.start_screen())


if __name__ == "__main__":
    unittest.main()
