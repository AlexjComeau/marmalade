"""More from the answers already stored, with nothing asked again: the mood line, where each engine gets its answers,
the closest misses, fading and rival pages since the last scan, the shape and age of the winning answers, the pages
the engines lean on, and a draft llms.txt."""
try:
    import tidy  # noqa: F401  (the run's temporary folders are removed when it ends)
except ImportError:
    from tests import tidy  # noqa: F401
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from marmalade import build, cli, config, demo, i18n, mcp, metrics, report, research


def run(*argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = cli.main(list(argv))
    return code, out.getvalue(), err.getvalue()


class FromTheDemo(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.cfg, self.conn = demo.build(self.dir)
        self.addCleanup(self.conn.close)
        self.m = metrics.compute(self.conn, self.cfg, 30)
        self.page = report.render(self.m, research.plan(self.conn), None, demo=True)

    def test_the_mood_line_follows_the_graded_mentions(self):
        rows = self.m["tone_trend"]
        self.assertGreaterEqual(len(rows), 2)
        for r in rows:
            self.assertTrue(set(r) - {"day"} <= set(self.m["trend_names"]))
            self.assertTrue(all(0 <= v <= 1 for k, v in r.items() if k != "day"))
        for needle in ('<svg id="trend"', '<svg id="mood"', 'id="trend-cross"', 'id="mood-cross"', "Favourable mentions over time"):
            self.assertIn(needle, self.page)
        self.assertEqual(self.page.count("getElementById(d.id)"), 2)      # each chart drives its own tooltip

    def test_a_brand_with_no_graded_mention_leaves_a_gap_in_its_line(self):
        rows = [{"day": "2026-11-01", "A": 0.5, "B": 0.4}, {"day": "2026-11-02", "A": 0.6}, {"day": "2026-11-03", "A": 0.7, "B": 0.5}]
        svg = report._trend({"tone_trend": rows, "trend_names": ["A", "B"]}, key="tone_trend", id_="mood")
        self.assertEqual(svg.count("<polyline"), 1)                          # A is one line; B has no two days in a row
        self.assertEqual(svg.count('r="2.5"'), 2)                            # B's two lone days are dots
        self.assertIn("r[n]==null?'-'", svg)

    def test_each_engine_says_where_its_answers_come_from(self):
        for s in self.m["engines"]:
            self.assertAlmostEqual(sum(x["share"] for x in s["sources"]), 1.0)
            self.assertEqual(sum(x["answers"] for x in s["sources"]), sum(k["answers"] for k in s["sources"]))
        self.assertIn("Where each engine gets its answers", self.page)
        self.assertIn("Pages the engines lean on, and who they name", self.page)
        third = [p for p in self.m["sources"]["pages"] if p["kind"] != "own"]
        self.assertTrue(third and all(isinstance(p["names"], dict) for p in third))
        self.assertTrue(all(v <= p["answers"] for p in third for v in p["names"].values()))

    def test_closest_misses_are_listed_cheapest_first(self):
        rows = [
            {"prompt": "far", "country": "US", "topic": "t", "answers": 10, "visibility": 0.1, "citation": 0.0, "winner": "Rival", "winner_visibility": 0.8},
            {"prompt": "close", "country": "US", "topic": "t", "answers": 10, "visibility": 0.5, "citation": 0.1, "winner": "Rival", "winner_visibility": 0.7},
            {"prompt": "cited", "country": "US", "topic": "t", "answers": 10, "visibility": 0.0, "citation": 0.3, "winner": "Rival", "winner_visibility": 0.9},
            {"prompt": "won", "country": "US", "topic": "t", "answers": 10, "visibility": 0.6, "citation": 0.2, "winner": "Me", "winner_visibility": 0.6},
            {"prompt": "nobody", "country": "US", "topic": "t", "answers": 10, "visibility": 0.0, "citation": 0.0, "winner": None, "winner_visibility": 0.0},
        ]
        got = metrics.closest_misses(rows, "Me")
        self.assertEqual([(r["prompt"], r["reason"]) for r in got], [("cited", "cited"), ("close", "close")])
        self.assertEqual(set(got[0]), {"prompt", "country", "topic", "answers", "visibility", "citation", "winner", "winner_visibility", "reason"})
        self.assertTrue(self.m["misses"])
        self.assertIn("Closest misses", self.page)
        self.assertIn(" of the answers, you in ", self.page)

    def test_fading_and_rival_pages_since_the_last_scan(self):
        now, was = [r[0] for r in self.conn.execute("select distinct day from answers where answered = 1 order by day desc limit 2")]
        gone, fresh = "https://lumen.example/docs/api", "https://harborline.example/compare/new-page"
        raw = sum(1 for r in config.rows(self.conn, "select urls from answers where answered = 1 and day = ?", (was,)) if gone in r["urls"])
        self.assertGreaterEqual(raw, 2)
        latest = config.rows(self.conn, "select id, urls from answers where answered = 1 and day = ?", (now,))
        for i, r in enumerate(latest):
            urls = [u for u in r["urls"] if u != gone] + ([fresh] if i < 2 else [])
            self.conn.execute("update answers set urls = ? where id = ?", (json.dumps(urls), r["id"]))
        c = metrics.changes(self.conn, self.cfg)
        before = c["fading_pages"][0]["before"]
        self.assertEqual(c["fading_pages"][0], {"url": gone, "before": before, "now": 0})
        self.assertTrue(2 <= before <= raw)                                   # scored answers to the questions both scans asked
        self.assertEqual(c["new_rival_pages"], [{"url": fresh, "brand": "Harborline", "answers": 2}])
        self.assertNotIn(fresh, [s["url"] for s in c["new_sources"]])        # a rival's page is not a "new source"
        m = metrics.compute(self.conn, self.cfg, 30)
        text = metrics.digest(m)
        self.assertIn(f"{gone} (was {before}, now 0)", text)
        self.assertIn(f"Competitor pages cited for the first time: {fresh} (Harborline)", text)
        page = report.render(m, research.plan(self.conn), None, demo=True)
        for needle in ('>Fading<', '>Rival page<', "cited by 0 answers, was", "Harborline, 2 answers", "Rival page is a competitor page cited for the first time"):
            self.assertIn(needle, page)

    def test_the_mood_alert_needs_a_real_fall(self):
        base = {"changes": None, "accuracy": {"flags": []}, "health": [], "to": "2026-12-01", "brand": "Lumen"}
        me = lambda p, n: {"positive": p, "toned": n}
        self.assertEqual(metrics.alerts({**base, "me": me(0.55, 20), "before": me(0.9, 20)}),
                         ["Favourable mentions fell from 90% to 55% of graded mentions against the period before, more than the normal swing."])
        self.assertEqual(metrics.alerts({**base, "me": me(0.55, 3), "before": me(0.9, 20)}), [])     # too few graded mentions to say
        self.assertEqual(metrics.alerts({**base, "me": me(0.85, 20), "before": me(0.9, 20)}), [])    # within the swing
        self.assertEqual(metrics.alerts({**base, "me": me(0.9, 20), "before": None}), [])
        shown = report.render(dict(self.m, alerts=["Favourable mentions fell."]), [], None, demo=True)
        self.assertIn("favourable mentions fall by more than 10 points against the period before", shown)

    def test_every_new_text_reads_in_every_language(self):
        for lang in ("es", "fr", "de", "pt", "ja", "zh"):
            page = report.render(self.m, research.plan(self.conn), None, demo=True, lang=lang)
            L = i18n.Lang(lang)
            for text in ("Favourable mentions over time", "Closest misses", "Why it is close", "Pages the engines lean on, and who they name"):
                self.assertNotEqual(L(text), text, f"{lang}: {text}")
                self.assertIn(L(text), page)
                self.assertNotIn(f">{text}<", page)


class ShapeAndAge(unittest.TestCase):
    PAGE = ('<html><head><title>Best CRM for agencies</title><meta property="article:modified_time" content="2026-10-02T10:00:00Z"></head>'
            '<body><h1>Best CRM for agencies</h1><table><tr><td>Lumen</td><td>$12</td></tr></table><p>' + "Agencies compare tools. " * 80 + '</p></body></html>')

    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.cfg, self.conn = demo.build(self.dir)
        self.addCleanup(self.conn.close)
        self.get = lambda url, timeout=20: (200, self.PAGE)

    def test_an_answer_is_a_table_a_list_or_prose(self):
        self.assertEqual(research.answer_shape("| Tool | Price |\n| - | - |\n| A | $1 |\n| B | $2 |"), "table")
        self.assertEqual(research.answer_shape("<table><tr><td>A</td></tr></table>"), "table")
        self.assertEqual(research.answer_shape("Three picks:\n- A, cheap\n- B, fast\n- C, both"), "list")
        self.assertEqual(research.answer_shape("1. A\n2) B\n3. C"), "list")
        self.assertEqual(research.answer_shape("A and B are the usual picks. Try both."), "prose")
        self.assertEqual(research.answer_shape(""), "prose")
        self.assertEqual(research.shape_text({"table": 7, "list": 2}), "The engines laid out 7 of the 9 answers with a table, 2 as a list.")
        self.assertEqual(research.shape_text({"prose": 1}), "The engines laid out 1 of the 1 answer in prose.")
        self.assertEqual(research.age_text({"dated": 2, "read": 3, "oldest": "2025-03-01", "newest": "2026-10-02"}),
                         "Dates on the cited pages: 2 of 3 show one, from 2025-03-01 to 2026-10-02.")
        self.assertEqual(research.age_text({"dated": 1, "read": 3, "oldest": "2026-10-02", "newest": "2026-10-02"}), "Dates on the cited pages: 1 of 3 show one, 2026-10-02.")

    def test_why_and_the_brief_carry_the_shape_and_the_age(self):
        prompt = metrics.compute(self.conn, self.cfg, 30)["prompts"][0]["prompt"]
        w = research.why(self.conn, self.cfg, prompt, get=self.get, fits=False)
        self.assertEqual(sum(w["shape"].values()), w["answers"])
        self.assertEqual(w["age"]["newest"], "2026-10-02")
        text = research.why_text(w, self.cfg)
        self.assertIn("The engines laid out", text)
        self.assertIn("Dates on the cited pages:", text)
        page = next(a for a in research.plan(self.conn) if a["kind"] == "write")
        b = build.brief(self.conn, self.cfg, page["id"], get=self.get)
        self.assertEqual(b["shape"], w["shape"] if b["question"] == prompt else b["shape"])
        self.assertTrue(b["shape"] and b["age"])
        md = build.brief_markdown(b)
        self.assertIn("## How the engines lay out the answer", md)
        self.assertIn("Give the page the same shape.", md)

    def test_answers_that_are_tables_ask_the_page_for_one(self):
        prompt = metrics.compute(self.conn, self.cfg, 30)["prompts"][0]["prompt"]
        table = "| Tool | Price |\n| - | - |\n| Harborline | $20 |\n| Pipewell | $15 |\n"
        self.conn.execute("update answers set text = ? || text where prompt = ?", (table, prompt))
        w = research.why(self.conn, self.cfg, prompt, get=lambda url, timeout=20: (200, self.PAGE.replace("<table>", "<div>").replace("</table>", "</div>")), fits=False)
        self.assertEqual(w["shape"], {"table": w["answers"]})
        self.assertTrue(any("laid out as a comparison table" in g for g in w["gaps"]))


SITE = {
    "https://acme.example/": (200, '<html><head><title>Acme - CRM for agencies</title><meta name="description" content="Acme is a CRM that lives in Gmail."></head>'
                                   '<body><a href="/pricing">Pricing</a> <a href="/docs/setup">Docs</a> <a href="https://other.example/x">Out</a> <a href="/logo.png">img</a> <a href="/#top">top</a></body></html>'),
    "https://acme.example/robots.txt": (200, "User-agent: *\nAllow: /\nSitemap: https://acme.example/sitemap.xml\n"),
    "https://acme.example/sitemap.xml": (200, "<urlset>" + "".join(f"<loc>https://acme.example{p}</loc>" for p in ("/", "/pricing", "/about", "/docs/setup", "/docs/api", "/blog/one", "/blog/two", "/gone")) + "</urlset>"),
    "https://acme.example/pricing": (200, '<title>Pricing - Acme</title><meta name="description" content="Plans from $12 a month. &amp; a free trial.">'),
    "https://acme.example/about": (200, "<title>About Acme</title>"),
    "https://acme.example/docs/setup": (200, '<title>Set up Acme</title><meta content="Install in five minutes." name="description">'),
    "https://acme.example/docs/api": (200, '<title>Acme API</title><meta property="og:description" content="Every endpoint, with examples.">'),
    "https://acme.example/blog/one": (200, "<title>One</title>"),
    "https://acme.example/blog/two": (200, "<html><body>no title</body></html>"),
    "https://acme.example/gone": (404, ""),
}


class LlmsTxtDraft(unittest.TestCase):
    get = staticmethod(lambda url, timeout=20: SITE.get(url, (404, "")))

    def test_a_draft_from_the_sitemap_with_titles_and_descriptions(self):
        text, info = research.llms_txt_draft("acme.example", get=self.get)
        self.assertTrue(text.startswith("# Acme\n\n> Acme is a CRM that lives in Gmail.\n\n## Pages\n"))
        self.assertLess(text.index("## Pages"), text.index("## Docs"))
        self.assertLess(text.index("## Docs"), text.index("## Blog"))
        self.assertIn("- [Pricing - Acme](https://acme.example/pricing): Plans from $12 a month. & a free trial\n", text)
        self.assertIn("- [About Acme](https://acme.example/about)\n", text)                   # no description, no colon
        self.assertIn("- [Acme API](https://acme.example/docs/api): Every endpoint, with examples\n", text)
        self.assertIn("- [Two](https://acme.example/blog/two)\n", text)                       # no title: the path's last part
        self.assertNotIn("/gone", text)
        self.assertNotIn("acme.example/)", text)                                             # the home page is the header, not a line
        self.assertEqual(info, {"pages": 6, "candidates": 7, "source": "sitemap", "sections": ["Pages", "docs", "blog"], "name": "Acme"})

    def test_a_short_draft_takes_a_page_from_every_section(self):
        text, info = research.llms_txt_draft("acme.example", get=self.get, pages=3)
        self.assertEqual(info["pages"], 3)
        self.assertEqual(info["sections"], ["Pages", "docs", "blog"])

    def test_without_a_sitemap_the_home_page_links_are_the_list(self):
        site = {k: v for k, v in SITE.items() if "sitemap" not in k and "robots" not in k}
        text, info = research.llms_txt_draft("acme.example", get=lambda url, timeout=20: site.get(url, (404, "")))
        self.assertEqual((info["source"], info["candidates"], info["pages"]), ("home page", 2, 2))
        self.assertIn("- [Pricing - Acme](https://acme.example/pricing)", text)
        self.assertIn("- [Set up Acme](https://acme.example/docs/setup)", text)

    def test_a_site_in_a_folder_and_a_site_that_says_nothing(self):
        site = {"https://acme.example/tracker/": (200, "<title>Tracker | Acme</title>"),
                "https://acme.example/robots.txt": (200, "Sitemap: https://acme.example/sitemap.xml"),
                "https://acme.example/sitemap.xml": (200, "<urlset><loc>https://acme.example/tracker/pricing</loc><loc>https://acme.example/tracker/docs/a</loc><loc>https://acme.example/other/x</loc></urlset>"),
                "https://acme.example/tracker/pricing": (200, "<title>Prices</title>"), "https://acme.example/tracker/docs/a": (200, "<title>A</title>"),
                "https://acme.example/other/x": (200, "<title>X</title>")}
        text, info = research.llms_txt_draft("acme.example/tracker", get=lambda url, timeout=20: site.get(url, (404, "")))
        self.assertTrue(text.startswith("# Tracker\n\n> One sentence on what this is"))
        self.assertEqual(info["sections"], ["Pages", "docs"])                                # the folder is the site: /other is outside it
        self.assertNotIn("/other/x", text)
        text, info = research.llms_txt_draft("silent.example", get=lambda url, timeout=20: (404, ""))
        self.assertIn("# silent.example\n", text)
        self.assertIn("- [Home](https://silent.example/)", text)
        self.assertEqual(info["pages"], 0)


class LlmsTxtCommand(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.real, self.resolve = research.llms_txt_draft, research._resolve
        self.addCleanup(setattr, research, "llms_txt_draft", self.real)
        self.addCleanup(setattr, research, "_resolve", self.resolve)
        research._resolve = lambda host, port, **kw: [(2, 1, 6, "", (host if host.replace(".", "").isdigit() else "93.184.215.14", port))]
        self.seen = []
        research.llms_txt_draft = lambda site, pages=40, get=None: self.seen.append((site, pages)) or ("# X\n\n> About X.\n", {"pages": 1, "candidates": 1, "source": "sitemap", "sections": ["Pages"], "name": "X"})

    def test_a_site_needs_no_project(self):
        code, out, err = run("-C", self.dir, "llms-txt", "https://www.Example.com/pricing?x=1", "--pages", "12")
        self.assertEqual((code, out, self.seen), (0, "# X\n\n> About X.\n\n", [("www.example.com", 12)]))
        self.assertIn("A draft from 1 page read from the sitemap, 1 section. Read every line", err)
        self.assertIn("publish it as plain text at https://www.example.com/llms.txt", err)
        code, out, err = run("-C", self.dir, "llms-txt", "example.com", "--json")
        self.assertEqual(json.loads(out)["text"], "# X\n\n> About X.\n")
        self.assertEqual(json.loads(out)["site"], "example.com")
        with self.assertRaises(SystemExit) as e:
            run("-C", self.dir, "llms-txt")
        self.assertIn("marmalade llms-txt yoursite.com", str(e.exception))

    def test_in_a_project_the_brand_site_is_the_default_and_out_writes_a_file(self):
        demo.build(self.dir)[1].close()
        out_file = Path(self.dir) / "llms.txt"
        code, out, err = run("-C", self.dir, "llms-txt", "--out", str(out_file))
        self.assertEqual((code, self.seen[-1][0]), (0, "lumen.example"))
        self.assertEqual(out_file.read_text(encoding="utf-8"), "# X\n\n> About X.\n")
        self.assertIn(f"Wrote {out_file}.", out)
        self.assertIn("marmalade llms-txt", cli.reference_markdown())                       # the command is in the reference

    def test_the_mcp_tool_drafts_it_too(self):
        demo.build(self.dir)[1].close()
        call = lambda args: mcp.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "draft_llms_txt", "arguments": args}}, self.dir)["result"]
        got = json.loads(call({"pages": 7})["content"][-2:][0]["text"])
        self.assertEqual((got["site"], got["text"], self.seen[-1]), ("lumen.example", "# X\n\n> About X.\n", ("lumen.example", 7)))
        got = json.loads(call({"site": "https://Other.example/docs/"})["content"][-2:][0]["text"])
        self.assertEqual(got["site"], "other.example/docs")
        bad = call({"site": "127.0.0.1"})
        self.assertTrue(bad["isError"])
        self.assertIn("private or local", bad["content"][-2:][0]["text"])


if __name__ == "__main__":
    unittest.main()
