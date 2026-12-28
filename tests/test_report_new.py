"""The report shows what tonight's features find: where the audit's score sits, the pages `audit --all` flagged, the
packages AI answers install, and the last `marmalade watch`. Made-up brands, packages and pages: no network."""
try:
    import tidy  # noqa: F401
except ImportError:
    from tests import tidy  # noqa: F401
import contextlib
import datetime
import html
import io
import re
import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path
from unittest import mock

from marmalade import benchmark, cli, config, demo, i18n, mcp, metrics, picks, ready, report, research, services, sweep, ui, watch

try:
    import test_sweep
    import test_watch
except ImportError:
    from tests import test_sweep, test_watch

ALL = ("es", "fr", "de", "pt", "ja", "zh")
AGENCY = {"name": "Northlight Growth", "contact": "hello@northlight.example", "whitelabel": True}
# What each language puts between the items of a list, and between the parts of a sentence that hold one.
JOINS = {"en": (", ", "; "), "es": (", ", "; "), "fr": (", ", " ; "), "de": (", ", "; "), "pt": (", ", "; "), "ja": ("、", "；"), "zh": ("、", "；")}
# The pages a list leaves off, said without a plural: the sentence for one page is the sentence for two.
NOT_LISTED = {"en": "Not listed here: {n}.", "es": "Páginas que no se muestran aquí: {n}.", "fr": "Pages non listées ici : {n}.",
              "de": "Hier nicht aufgeführt: {n}.", "pt": "Páginas não listadas aqui: {n}.", "ja": "ここに載せていないページ：{n}件。",
              "zh": "未在此列出的页面：{n} 个。"}


def section(page, id_):
    """One section of a page: from its heading to the next heading of the same level, or the end of its group."""
    start = page.index(f'<h2 id="{id_}">')
    rest = page[start + 4:]
    end = re.search(r"<h2 id=|</details>\s*<details class=\"fold\"|<footer>|<nav ", rest)
    return page[start:start + 4 + end.start()] if end else page[start:]


class Nesting(HTMLParser):
    """Whether every tag that opens is closed in its turn: `wrong` holds the end tags that close nothing, `open` what is left."""
    def __init__(self, text):
        super().__init__()
        self.open, self.wrong = [], []
        self.feed(text)
        self.close()

    def handle_starttag(self, tag, attrs):
        if tag not in ("br", "img", "input", "meta", "hr"):
            self.open.append(tag)

    def handle_endtag(self, tag):
        if self.open and self.open[-1] == tag:
            self.open.pop()
        else:
            self.wrong.append(tag)


def listed_under(text, heading):
    """The addresses under one kind of problem, in the order the page lists them, the folded ones included."""
    block = re.split(r"<p><b>|<h3 ", text.split(f"<b>{heading}</b>", 1)[1], maxsplit=1)[0]
    return re.findall(r'<a href="([^"]+)">', block)


class Project(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.cfg, self.conn = demo.build(self.dir)
        self.addCleanup(self.conn.close)

    def rows(self):
        return config.rows(self.conn, "select * from site order by ok, key")

    def numbers(self, days=30):
        """The numbers as the report asks for them."""
        return metrics.compute(self.conn, self.cfg, days, with_picks=True)

    def render(self, site="stored", days=30, **kw):
        return report.render(self.numbers(days), research.plan(self.conn), self.rows() if site == "stored" else site, **kw)

    def pages(self, site="stored", langs=("en", *ALL), **kw):
        """The page in each language, from one reading of the numbers."""
        m, plan, rows = self.numbers(), research.plan(self.conn), self.rows() if site == "stored" else site
        return {lang: report.render(m, plan, rows, lang=lang, **kw) for lang in langs}


def results(failed=(), extra=None):
    """An audit where every check passes but the ones named."""
    out = {k: (k not in failed, "made up") for k in ready.CHECKS if k != "pricing"}
    out.update(extra or {})
    return out


def as_rows(res):
    return [{"key": k, "ok": int(ok), "detail": d} for k, (ok, d) in res.items()]


class Demo(Project):
    def test_the_demo_report_shows_each_new_section_in_every_language(self):
        for lang, page in self.pages().items():
            L = i18n.Lang(lang)
            for text in ('<h2 id="unread-pages">', '<h2 id="installs">', "lumen-sdk"):
                self.assertIn(text, page, lang)
            self.assertIn(L("Picked when yours was not"), html.unescape(page), lang)
            self.assertIn(L("The site watch last looked on {day}. Checks it follows: {n}.", day=L.date(datetime.date.today().isoformat()), n=len(demo.SITE)),
                          html.unescape(page), lang)
            self.assertIn(f"{benchmark.load()['scored']:,}", section(page, "site"), lang)

    def test_the_demo_counts_no_page_it_does_not_hold(self):
        d = config.get_meta(self.conn, "pages_read")
        rows = d["pages"]
        self.assertEqual(d["counts"], {k: n for k in sweep.KINDS if (n := sum(k in r["findings"] for r in rows))})
        self.assertEqual((d["read"], d["with_a_problem"], d["fine"]), (len(rows), len(rows), 0))
        self.assertLessEqual(max(d["counts"].values()), 40)
        self.assertEqual((d["listed"], d["whole"]), (demo.LISTED, False))           # the first 40 of the 212 pages listed
        self.assertTrue(all(r["url"].startswith("https://lumen.example/") for r in rows))
        text = section(self.render(), "unread-pages")
        self.assertNotIn("Not listed here", text)
        self.assertEqual(len(listed_under(text, "robots.txt keeps answer bots out")), 40)
        shown, folded = text[text.index("<b>robots.txt keeps answer bots out</b>"):].split("<details>", 1)
        self.assertEqual(shown.count("<tr><td"), 10)
        self.assertIn("<summary>and 30 more</summary>", folded)

    def test_the_new_sections_nest_their_tags_and_carry_their_headings(self):
        page = self.render()
        for id_, heads in (("unread-pages", [sweep.PARTS[0], sweep.PARTS[2]]), ("installs", ["Coding agents", "Other engines"])):
            text = section(page, id_)
            self.assertEqual(re.findall(r"<h3 [^>]*>([^<]+)</h3>", text), heads)
            tags = Nesting(text)
            self.assertEqual((tags.wrong, tags.open), ([], []), id_)


class Benchmark(Project):
    def site_text(self, res, **kw):
        return html.unescape(section(self.render(as_rows(res), **kw), "site"))

    def test_the_english_lines_are_the_ones_the_terminal_prints(self):
        for failed in ((), ("robots",), ("llms_txt", "sitemap"), tuple(ready.CHECKS)):
            res = results(failed)
            text = self.site_text(res)
            self.assertIn(benchmark.place(benchmark.score_of(res), ready.score(res)["score"]), text, failed)
            common = benchmark.common(res)
            if common:
                for k, label in ready.LABELS.items():       # the report names a check as its own table does
                    common = common.replace(f"{label} (", f"{report.SITE_CHECKS[k]} (")
                self.assertIn(common + "</p>", text, failed)

    def test_every_place_a_score_can_take_reads_as_in_the_terminal(self):
        for score in range(101):
            with mock.patch.object(benchmark, "score_of", lambda _, s=score: s), mock.patch.object(ready, "score", lambda _, s=score: {"score": s, "failed": []}):
                self.assertIn(benchmark.place(score), html.unescape(report._place(results(), i18n.EN)), score)

    def test_a_score_no_site_is_under_is_level_with_the_lowest_in_every_language(self):
        data = benchmark.load()
        low = next(score for score, sites in enumerate(data["scores"]) if sites)
        for lang in ("en", *ALL):
            L = i18n.Lang(lang)
            with mock.patch.object(benchmark, "score_of", lambda _: low), mock.patch.object(ready, "score", lambda _: {"score": low, "failed": []}):
                text = html.unescape(report._place(results(), L))
            said = L("Level with the lowest score among the {n} startup sites scored in {month}.", n=f"{data['scored']:,}", month=L.month(data["made"]))
            self.assertIn(said, text, lang)
            self.assertEqual("Level with the lowest score" in text, lang == "en", lang)
        self.assertTrue(benchmark.place(low).startswith("Level with the lowest score among the "))

    def test_a_price_check_that_moves_the_score_is_said(self):
        res = results(extra={"pricing": (False, "made up")})
        score, shown = benchmark.score_of(res), ready.score(res)["score"]
        self.assertNotEqual(score, shown)
        self.assertIn(benchmark.place(score, shown), self.site_text(res))

    def test_without_a_benchmark_there_is_no_line(self):
        with mock.patch.object(benchmark, "load", lambda: None):
            self.assertNotIn("startup sites", self.site_text(results(("sitemap",))))

    def test_it_speaks_the_report_s_language(self):
        res = results(("sitemap",))
        for lang in ALL:
            text = self.site_text(res, lang=lang)
            self.assertNotIn("startup sites", text, lang)
            self.assertNotIn("Most sites pass", text, lang)
            self.assertIn(f"{benchmark.load()['scored']:,}", text, lang)

    def test_no_more_than_four_checks_are_named(self):
        with mock.patch.object(benchmark, "pass_share", lambda key: 0.9):
            text = self.site_text(results(tuple(ready.CHECKS)))
        named = re.search(r"Most sites pass these where it could be checked, and this site does not: ([^<]+)", text)[1]
        self.assertEqual(named.count("(90%)"), benchmark.NAMED)

    def test_a_list_and_a_percent_are_written_as_each_language_writes_them(self):
        res = as_rows(results(("robots", "sitemap")))
        with mock.patch.object(benchmark, "pass_share", lambda key: {"robots": 0.98, "sitemap": 0.9}.get(key)):
            for lang, page in self.pages(res).items():
                L, gap = i18n.Lang(lang), " " if lang in ("de", "fr") else ""
                self.assertIn(f"{L('robots.txt')} (98{gap}%){JOINS[lang][0]}{L('Sitemap')} (90{gap}%)</p>", page, lang)

    def test_the_japanese_line_is_a_whole_sentence(self):
        with mock.patch.object(benchmark, "pass_share", lambda key: 0.98 if key == "robots" else None):
            text = self.site_text(results(("robots",)), lang="ja")
        self.assertIn("確認できたサイトの多くが合格しているのに、このサイトが不合格の項目があります：robots.txt (98%)", text)

    def test_the_month_is_written_as_each_language_writes_it(self):
        self.assertEqual([i18n.Lang(lang).month("2026-12-27") for lang in ("en", *ALL)],
                         ["December 2026", "diciembre de 2026", "décembre 2026", "Dezember 2026", "dezembro de 2026", "2026年12月", "2026年12月"])
        made = benchmark.load()["made"]
        for lang in ("ja", "zh"):
            self.assertIn(f"{made[:4]}年{int(made[5:7])}月", self.site_text(results(("sitemap",)), lang=lang), lang)


def page_row(path, **findings):
    return {"url": f"https://lumen.example{path}", "status": 200, "words": 12, "own": 3, "title": "made up", "findings": findings, "not_judged": ""}


def swept(rows, **extra):
    """What sweep.sweep returns, for made-up pages."""
    bad = sum(bool(r["findings"]) for r in rows)
    return {"source": "sitemap", "listed": len(rows), "read": len(rows), "fine": len(rows) - bad, "with_a_problem": bad, "not_judged": 0, "unread": 0,
            "limit": 500, "cut": False, "stopped": False, "partial": False, "notes": [], "pages": rows, **extra}


class Unread(Project):
    def keep(self, rows, fresh=True, **extra):
        if fresh:                                                       # as if no read was kept before: the demo's is in the project
            self.conn.execute("delete from meta where key = 'pages_read'")
        sweep.keep(self.conn, "lumen.example", swept(rows, **extra))

    def text(self, **kw):
        return section(self.render(**kw), "unread-pages")

    def texts(self, **kw):
        return {lang: section(page, "unread-pages") for lang, page in self.pages(**kw).items()}

    def test_the_demo_holds_what_a_real_read_of_those_pages_leaves(self):
        made = config.get_meta(self.conn, "pages_read")
        self.keep(demo.pages_read(), listed=demo.LISTED, cut=True)
        self.assertEqual({**config.get_meta(self.conn, "pages_read"), "day": made["day"]}, made)

    def test_nothing_when_every_page_was_never_read(self):
        self.conn.execute("delete from meta where key = 'pages_read'")
        self.assertNotIn("unread-pages", self.render())

    def test_when_it_was_read_the_summary_and_each_kind_with_its_pages(self):
        self.keep([page_row("/a", noindex="noindex in the meta tag"), page_row("/b", thin="3 words of its own"), page_row("/c")])
        text = self.text()
        self.assertIn(i18n.EN.date(datetime.date.today().isoformat()), text)
        self.assertIn("Pages listed in the sitemap: 3; read: 3; fine: 1; with a problem: 2.", text)
        self.assertIn("<b>Marked noindex</b> (1)", text)
        self.assertIn("<b>Little text of their own</b> (1)", text)
        self.assertIn('<a href="https://lumen.example/a">lumen.example/a</a>', text)
        self.assertIn("noindex in the meta tag", text)
        self.assertNotIn("lumen.example/c", text)                   # a fine page is not listed
        self.assertIn("<code>marmalade audit --all</code>", text)

    def test_the_day_is_the_day_the_pages_were_read(self):
        self.keep([page_row("/a", noindex="noindex")])
        config.set_meta(self.conn, "pages_read", {**config.get_meta(self.conn, "pages_read"), "day": "2026-03-04"})
        texts = self.texts(langs=("en", "ja"))
        self.assertIn("on 4 March 2026.", texts["en"])
        self.assertIn("2026年3月4日", texts["ja"])

    def test_what_could_not_be_read_or_judged_is_counted(self):
        self.keep([page_row("/a", noindex="noindex")], unread=3, not_judged=2)
        text = self.text()
        self.assertIn("Could not be read that time: 3.", text)
        self.assertIn("Not judged: 2.", text)
        self.keep([page_row("/a", noindex="noindex")])
        text = self.text()
        self.assertNotIn("Could not be read", text)
        self.assertNotIn("Not judged", text)

    def test_a_page_that_is_not_a_web_page_does_not_make_the_read_partial(self):
        self.keep([page_row("/a")], not_judged=1)                       # every page was reached, and one of them is a PDF
        text = self.text()
        self.assertIn("Not judged: 1.", text)
        self.assertIn("None of the pages read has a problem.", text)
        self.assertNotIn("did not cover the whole site", text)
        for short in ({"cut": True}, {"stopped": True}, {"partial": True}, {"unread": 1}):
            self.keep([page_row("/a")], **short)
            self.assertIn("did not cover the whole site", self.text(), short)

    def test_a_read_that_stopped_short_does_not_replace_a_fuller_one(self):
        full = [page_row(f"/p{i:02}", noindex="noindex") for i in range(30)]
        self.keep(full)
        for short in ({"cut": True}, {"stopped": True}, {"partial": True}):
            self.keep(full[:5], fresh=False, listed=30, **short)        # an agent's short look, or `--pages 5`
            self.assertEqual(config.get_meta(self.conn, "pages_read")["read"], 30, short)
        self.keep(full[:5], fresh=False)                                # the site itself is now five pages: that is news
        self.assertEqual(config.get_meta(self.conn, "pages_read")["read"], 5)
        self.keep(full[:4], fresh=False, unread=1)                      # so is a page that stopped answering
        self.assertEqual(config.get_meta(self.conn, "pages_read")["read"], 4)
        self.keep(full[:9], fresh=False, cut=True, listed=30)           # and a short read that got further than the kept one
        self.assertEqual(config.get_meta(self.conn, "pages_read")["read"], 9)
        sweep.keep(self.conn, "other.example", swept(full[:2], cut=True, listed=9))     # another site's read is its own
        self.assertEqual(config.get_meta(self.conn, "pages_read")["site"], "other.example")

    def test_pages_found_by_following_links_are_not_called_listed(self):
        self.keep([page_row("/a")], source="links")
        text = self.text()
        self.assertIn("Pages found by following links: 1; read: 1; fine: 1; with a problem: 0.", text)
        self.assertNotIn("listed in the sitemap", text)

    def test_ten_pages_show_and_the_rest_fold(self):
        self.keep([page_row(f"/p{i:02}", noindex="noindex") for i in range(25)])
        text = self.text()
        first, folded = text.split("<details>", 1)
        self.assertEqual(first.count("<tr><td"), 10)
        self.assertEqual(folded.split("</details>")[0].count("<tr><td"), 15)
        self.assertIn("<summary>and 15 more</summary>", folded)

    def test_each_kind_lists_its_worst_pages_first_as_audit_all_does(self):
        rows = [{**page_row(f"/p{own}", robots="robots.txt keeps out Claude-User", thin=f"{own} words of its own"), "words": 300, "own": own}
                for own in range(49, 19, -1)]
        rows += [{**page_row(f"/e{words}", empty=f"{words} words before JavaScript runs"), "words": words, "own": None} for words in (40, 7, 22)]
        rows += [page_row(f"/s{i}", status=why) for i, why in enumerate(("no answer", "answers 500", "a challenge page", "answers 404"))]
        result = swept(rows)
        self.keep(rows)
        text = self.text()
        self.assertEqual([u.rsplit("/p", 1)[1] for u in listed_under(text, "Little text of their own")[:10]], [str(own) for own in range(20, 30)])
        self.assertEqual([u.rsplit("/e", 1)[1] for u in listed_under(text, "Almost no text before JavaScript runs")], ["7", "22", "40"])
        printed = {heading.rsplit(" (", 1)[0]: [url for url, _, _ in hit] for _, heading, _, hit in sweep.problems(result, "lumen.example")}
        for heading in ("Do not answer", "Almost no text before JavaScript runs", "Little text of their own"):
            self.assertEqual(listed_under(text, heading), printed[heading], heading)
        # no page under this heading is worse than another, and a project keeps them by turns with the other kinds
        self.assertEqual(sorted(listed_under(text, "robots.txt keeps answer bots out")), sorted(printed["robots.txt keeps answer bots out"]))

    def test_no_more_than_500_pages_are_kept_and_every_kind_keeps_some(self):
        self.keep([page_row(f"/n{i}", noindex="noindex") for i in range(700)] + [page_row("/thin", thin="3 words of its own")])
        kept = config.get_meta(self.conn, "pages_read")
        self.assertEqual(len(kept["pages"]), 500)
        self.assertEqual(kept["counts"], {"noindex": 700, "thin": 1})
        text = self.text()
        self.assertIn("(700)", text)
        self.assertIn("lumen.example/thin", text)
        self.assertIn("Not listed here: 201.", text)

    def test_pages_left_off_a_list_are_counted_the_same_way_for_one_and_for_two(self):
        for n in (1, 2):
            self.keep([page_row(f"/n{i}", noindex="noindex") for i in range(500 + n)])
            for lang, text in self.texts().items():
                self.assertIn(">" + NOT_LISTED[lang].format(n=n) + "</p>", text, (lang, n))

    def test_a_run_that_read_nothing_keeps_the_last_list(self):
        self.keep([page_row("/a", noindex="noindex")])
        self.keep([], fresh=False, read=0, listed=9, with_a_problem=0)
        self.assertIn("lumen.example/a", self.text())

    def test_part_of_the_site_is_never_called_the_whole_of_it(self):
        for how in ({"cut": True, "listed": 900}, {"stopped": True}, {"partial": True}):
            self.keep([page_row("/a")], **how)
            text = self.text()
            self.assertIn("None of the pages read has a problem.", text, how)
            self.assertIn("did not cover the whole site", text, how)
        self.keep([page_row("/a")])
        self.assertIn("No page has a problem.", self.text())

    def test_another_domain_s_list_is_not_shown(self):
        sweep.keep(self.conn, "old.example", swept([page_row("/a", noindex="noindex")]))
        self.assertNotIn("unread-pages", self.render())

    def test_what_the_site_sends_is_escaped_and_only_web_addresses_are_links(self):
        self.keep([{**page_row("/a"), "url": "javascript:alert(1)//<script>", "findings": {"noindex": '"><img src=x onerror=alert(1)>'}},
                   page_row("/b", redirect='goes to https://x.example/"><img src=x>'), page_row("/c", robots="robots.txt keeps out <b>Bot</b>, {0}")])
        for lang, text in self.texts(langs=("en", "de", "ja")).items():
            self.assertNotIn("<script>", text, lang)
            self.assertNotIn("<img", text, lang)
            self.assertNotIn("<b>Bot", text, lang)
            self.assertNotIn('href="javascript', text, lang)
            self.assertIn("&lt;b&gt;Bot&lt;/b&gt;", text, lang)

    def test_an_agency_report_has_no_command(self):
        self.keep([page_row("/a", noindex="noindex")], cut=True)
        self.assertNotIn("<code>", self.text(brand=AGENCY))

    def test_every_heading_the_sweep_can_give_has_all_six_languages(self):
        for text in [*sweep.PARTS, *(k[1] for k in sweep.KINDS.values()), *report.SITE_CHECKS.values()]:
            self.assertEqual(sorted(i18n.STRINGS.get(text, {})), sorted(ALL), text)

    def test_every_reason_the_sweep_gives_is_said_in_the_report_s_language(self):
        """A made-up site with one page for each reason, read by the real `audit --all`."""
        others = "".join(f"User-agent: {bot}\n" for bot in sweep.ANSWERING if bot != "Claude-SearchBot")
        page, root = test_sweep.page, test_sweep.ROOT
        site = test_sweep.Site({
            "/robots.txt": f"User-agent: Claude-SearchBot\nDisallow: /closed\nDisallow: /partly\n\n{others}Disallow: /closed\n",
            "/sitemap.xml": test_sweep.sitemap("/", "/good", "/gone", "/down", "/wall", "/loop", "/hidden", "/header", "/copy", "/empty", "/quiet", "/thin",
                                               "/moved", "/closed", "/partly"),
            "/": page("home"), "/good": page("good"), "/down": (0, ""), "/wall": page("wall", title="Just a moment..."), "/loop": (301, ""),
            "/hidden": page("hidden", head='<meta name="robots" content="noindex, follow">'), "/header": (200, page("header"), {"x-robots-tag": "noindex"}),
            "/copy": page("copy", head=f'<link rel="canonical" href="{root}/good">'),
            "/empty": "<html><head><title>App</title></head><body><div id='root'></div></body></html>",
            "/quiet": page("quiet", head='<meta name="robots" content="nosnippet">'), "/thin": page("thin", 55),
            "/moved": (200, page("good"), {":url": root + "/good"}), "/closed": page("closed"), "/partly": page("partly")})
        result = test_sweep.swept(test_sweep.SITE, get=site)
        reasons = {(kind, why) for row in result["pages"] for kind, why in row["findings"].items()}
        self.assertEqual({kind for kind, _ in reasons}, set(sweep.KINDS))
        for why in ("no answer", "a challenge page", "answers 404", "answers 301, a redirect that does not end or could not be followed",
                    "robots.txt keeps out Claude-SearchBot", "robots.txt keeps out every bot that answers questions", "noindex in a meta tag",
                    "noindex in the X-Robots-Tag header"):
            self.assertIn(why, {why for _, why in reasons})
        self.keep(result["pages"], **{k: v for k, v in result.items() if k != "pages"})
        texts = self.texts()
        for _, why in reasons:
            self.assertIn(f'<td class="note">{html.escape(why)}</td>', texts["en"], why)
            for lang in ALL:
                self.assertNotIn(html.escape(why), texts[lang], (lang, why))
        thin = next(why for kind, why in reasons if kind == "thin").split()[0]
        german = ("antwortet mit 404", "keine Antwort", "eine Seite mit Sicherheitsabfrage", "robots.txt sperrt Claude-SearchBot aus",
                  "robots.txt sperrt alle Antwort-Bots aus", "noindex in einem Meta-Tag", f"Canonical nennt {root}/good", f"führt zu {root}/good",
                  f"{thin} eigene Wörter", "0 Wörter, bevor JavaScript läuft", "nosnippet oder max-snippet:0")
        japanese = ("404を返す", "応答なし", "robots.txtがClaude-SearchBotを締め出している", f"{root}/goodへ転送される", f"独自の本文は{thin}語")
        for lang, cells in (("de", german), ("ja", japanese)):
            for cell in cells:
                self.assertIn(f'<td class="note">{cell}</td>', texts[lang], (lang, cell))

    def test_a_reason_in_no_known_shape_stays_as_it_was_stored(self):
        self.keep([page_row("/a", noindex="noindex somewhere new"), {**page_row("/b", thin="34 words of its own"), "own": 35},
                   {**page_row("/c", thin="1 word of its own"), "own": 1}, page_row("/d", robots="robots.txt keeps out GPTBot, ClaudeBot")])
        texts = self.texts(langs=("en", "fr", "zh"))
        for lang in texts:
            self.assertIn('<td class="note">noindex somewhere new</td>', texts[lang], lang)
            self.assertIn('<td class="note">34 words of its own</td>', texts[lang], lang)        # the count it holds says 35: the text is not said again
        self.assertIn('<td class="note">1 mot propre à la page</td>', texts["fr"])
        self.assertIn('<td class="note">robots.txt 把 GPTBot、ClaudeBot 挡在外面</td>', texts["zh"])
        self.assertIn('<td class="note">robots.txt keeps out GPTBot, ClaudeBot</td>', texts["en"])

    def test_every_reason_the_report_can_say_has_all_six_languages(self):
        said = [text for shapes in report._REASONS.values() for _, text in shapes] + [text for _, *both in report._COUNTED.values() for text in both]
        self.assertEqual(len(said), 15)
        for text in said:
            self.assertEqual(sorted(i18n.STRINGS.get(text, {})), sorted(ALL), text)
            fields = set(re.findall(r"\{(\w+)\}", text))
            for lang in ALL:
                self.assertEqual(set(re.findall(r"\{(\w+)\}", i18n.STRINGS[text][lang])), fields, (lang, text))

    def test_a_note_under_a_table_stands_off_it(self):
        for pages, last in ((501, "</details>"), (3, "</table></div>")):       # under the fold: the pages not listed; under the table: the command
            self.keep([page_row(f"/n{i}", noindex="noindex") for i in range(pages)])
            text = self.text()
            self.assertEqual(re.findall(last + r"<p class=\"note\"([^>]*)>", text), [' style="margin-top:10px"'], pages)
            self.assertEqual(re.findall(r"(?:</table></div>|</details>)<p class=\"note\">", text), [], pages)

    def test_audit_all_in_a_project_keeps_what_it_found(self):
        self.conn.execute("delete from meta where key = 'pages_read'")
        self.conn.commit()
        found = research.Audit(results())
        with mock.patch.object(research, "audit_site", return_value=found), mock.patch.object(sweep, "sweep", return_value=swept([page_row("/a", noindex="noindex")])), \
                mock.patch.object(cli, "_price_check"), mock.patch.object(cli, "_twins_check"), mock.patch.object(cli, "_cited_check", return_value={}), \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(cli.main(["-C", self.dir, "audit", "--all"]), 0)
        self.assertEqual(config.get_meta(self.conn, "pages_read")["counts"], {"noindex": 1})


class Picks(Project):
    def setUp(self):
        super().setUp()
        self.conn.execute("delete from answers")
        self.cfg.brand.packages = ["lumen-sdk"]
        self.cfg.competitors[0].packages = ["harborline-sdk"]

    def answer(self, prompt, engine, text, n=0):
        day = (datetime.date.today() - datetime.timedelta(days=n)).isoformat()
        self.conn.execute("insert into answers (day, prompt, country, topic, persona, engine, answered, text, brands, urls, queries, cost, grade) values (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                          (day, prompt, "US", "SDK", "expert", engine, 1, text, "[]", "[]", None, 0.0, None))

    def text(self, **kw):
        return section(self.render(**kw), "installs")

    def test_nothing_without_a_pick(self):
        self.answer("how to add a crm", "chatgpt", "Use a hosted one.")
        self.assertNotIn('id="installs"', self.render())

    def test_coding_agents_come_first_and_apart(self):
        self.answer("how to add a crm", "claude_code", "Run `pip install harborline-sdk`.")
        self.answer("how to add a crm", "chatgpt", "Run `pip install lumen-sdk`.")
        text = self.text()
        coding, others = re.split(r"<h3[^>]*>Other engines</h3>", text)
        self.assertIn(">Coding agents</h3>", coding)
        self.assertIn("harborline-sdk", coding)
        self.assertNotIn(">lumen-sdk</span>", coding)
        self.assertIn(">lumen-sdk</span>", others)
        self.assertIn('<span class="chip me">you</span>', others)
        self.assertIn(">Harborline</td>", coding)
        self.assertIn("Picked when yours was not", coding)
        self.assertIn("how to add a crm", coding)

    def test_other_engines_say_what_their_answers_are_as_the_terminal_does(self):
        self.answer("how to add a crm", "claude_code", "Run `pip install harborline-sdk`.")
        self.answer("how to add a crm", "chatgpt", "Run `pip install lumen-sdk`.")
        said = "These answers are text about packages, not a record of anything installed."
        self.assertIn(said, picks.text(picks.board(self.cfg, metrics.window(self.conn, 30), 30)).splitlines())
        coding, others = re.split(r"<h3[^>]*>Other engines</h3>", self.text())
        self.assertIn(f"Answers that install or import a package: 1 of 1. {said}</p>", others)
        self.assertNotIn(said, coding)
        for lang, page in self.pages(langs=ALL).items():
            self.assertIn(i18n.Lang(lang)(said), html.unescape(page), lang)
            self.assertNotIn(said, page, lang)

    def test_with_no_coding_agent_answer_it_says_so(self):
        self.answer("how to add a crm", "chatgpt", "Run `pip install lumen-sdk`.")
        text = self.text()
        self.assertIn("No coding agent has been asked", text)
        self.assertIn("<code>marmalade scan --engines claude_code</code>", text)
        agency = self.text(brand=AGENCY)
        self.assertNotIn("<code>", agency)
        self.assertNotIn("marmalade", agency)

    def asked_and_not_counted(self, why):
        """A coding agent was asked: no sentence says it was not, and no command says to ask it."""
        counted = ("No coding agent answer is counted here: the stored ones are older than this period, or their questions already name a tracked brand "
                   "or a listed package.")
        for lang, page in self.pages().items():
            text, L = html.unescape(section(page, "installs")), i18n.Lang(lang)
            self.assertIn(L(counted), text, (why, lang))
            self.assertNotIn(L("No coding agent has been asked, so this does not show what one installs."), text, (why, lang))
            self.assertNotIn("marmalade scan", text, (why, lang))
            self.assertEqual(counted in text, lang == "en", (why, lang))

    def test_a_coding_agent_asked_a_question_that_names_the_brand_is_not_called_unasked(self):
        self.answer("how to add a crm", "chatgpt", "Run `pip install other-thing`.")
        self.answer("is lumen any good", "claude_code", "Yes. Run `pip install lumen-sdk`.")
        self.asked_and_not_counted("the question names the brand")

    def test_a_coding_agent_asked_before_this_period_is_not_called_unasked(self):
        self.answer("how to add a crm", "chatgpt", "Run `pip install other-thing`.")
        self.answer("how to add a crm", "claude_code", "Run `pip install other-thing`.", n=200)
        self.asked_and_not_counted("older than the period")

    def test_it_says_which_questions_are_left_out_and_that_is_what_is_left_out(self):
        self.cfg.brand.packages = ["crmkit-py", "core"]
        self.answer("what does core do in a crm", "chatgpt", "Run `pip install harborline-sdk`.")          # a listed package that is one plain word
        self.answer("how do i install crmkit-py", "chatgpt", "Run `pip install harborline-sdk`.")           # a listed package with a mark in its name
        self.answer("is lumen any good", "chatgpt", "Run `pip install harborline-sdk`.")                    # a tracked brand
        text = self.text()
        self.assertIn("Questions that already name a tracked brand, or a listed package with a mark or a digit in its name, are left out.</p>", text)
        self.assertIn("Answers that install or import a package: 1 of 1.", text)
        self.assertIn("what does core do in a crm", text)
        self.assertNotIn("crmkit-py", text)
        self.assertNotIn("is lumen any good", text)

    def test_without_listed_packages_nothing_is_marked_and_it_says_how(self):
        for b in self.cfg.brands:
            b.packages = []
        self.answer("how to add a crm", "chatgpt", "Run `pip install lumen-sdk`.")
        text = self.text()
        self.assertNotIn(">Whose</th>", text)
        self.assertNotIn("Picked when yours was not", text)
        self.assertIn("<code>packages</code>", text)
        self.assertNotIn("<code>", self.text(brand=AGENCY))

    def test_ten_packages_show(self):
        for i in range(14):
            self.answer(f"question {i}", "chatgpt", f"Run `pip install made-up-{i:02}`.")
        text = self.text()
        self.assertEqual(text.count('class="pkg"'), 10)
        self.assertIn("and 4 more", text)

    def test_a_package_is_counted_by_its_answers_then_its_questions(self):
        for back in range(3):
            self.answer("how to add a crm", "chatgpt", "Run `pip install harborline-sdk`.", n=back)
        self.answer("how to add a crm", "gemini", "Run `npm install pipewell-js`.")
        self.answer("crm with an sdk", "chatgpt", "Run `pip install harborline-sdk`.")
        text = self.text()
        self.assertIn('<th class="n">Answers</th><th class="n">Questions</th>', text)
        self.assertIn('>harborline-sdk</span></td><td>Harborline</td><td class="n">4</td><td class="n">2</td>', text)
        self.assertIn('<td class="wrap">how to add a crm</td><td class="n">4</td><td class="wrap">harborline-sdk (3), pipewell-js (1)</td>', text)

    def test_ten_questions_show_with_six_packages_each(self):
        for i in range(12):
            self.answer(f"question {i:02}", "chatgpt", "Run `pip install harborline-sdk`.")
        self.answer("question 00", "gemini", "Run `pip install " + " ".join(f"made-up-{i}" for i in range(8)) + "`.")
        missed = self.text().split("Picked when yours was not", 1)[1]
        self.assertEqual(missed.count('<tr><td class="wrap">'), 10)
        self.assertIn(">and 2 more</p>", missed)
        row = re.search(r'<td class="wrap">question 00</td><td class="n">2</td><td class="wrap">([^<]+)</td>', missed)[1]
        self.assertEqual(len(row.split(", ")), 6)

    def test_an_answer_from_before_the_period_is_not_counted(self):
        self.answer("how to add a crm", "chatgpt", "Run `pip install harborline-sdk`.")
        self.answer("how to add a crm", "gemini", "Run `pip install oldthing`.", n=100)
        self.assertNotIn("oldthing", self.text())
        self.assertIn("oldthing", self.text(days=365))

    def test_names_and_questions_are_escaped(self):
        self.cfg.competitors[0].name = "<i>Harbor</i>"
        self.answer("<script>alert(1)</script> how to add a crm", "chatgpt", "Run `pip install harborline-sdk`.")
        text = self.text()
        self.assertNotIn("<script>", text)
        self.assertNotIn("<i>", text)
        self.assertIn("&lt;i&gt;Harbor", text)
        m = self.numbers()                                          # no answer can name a package like this one, so it is put in by hand
        for group in (m["picks"]["coding_agents"], m["picks"]["others"]):
            for named in [*group["packages"], *(p for q in group["missed"] for p in q["picked"])]:
                named["package"] = '<img src=x onerror=alert(1)>"'
        text = section(report.render(m, [], None), "installs")
        self.assertNotIn("<img", text)
        self.assertEqual(text.count("&lt;img src=x onerror=alert(1)&gt;&quot;"), 2)        # in the table, and among what was picked

    def test_a_note_under_a_table_stands_off_it(self):
        for b in self.cfg.brands:
            b.packages = []
        for i in range(14):
            self.answer(f"question {i}", "chatgpt", f"Run `pip install made-up-{i:02}`.")
        notes = re.findall(r"</table></div>(<p class=\"note\"[^>]*>)", self.text())
        self.assertEqual(len(notes), 1)                             # "and 4 more"; the note on marking packages follows it
        self.assertEqual(self.text().count('<p class="note" style="margin-top:'), 2)


class OnlyForTheReport(Project):
    """Finding the picks reads every answer's text, so only what shows them asks for them."""

    def test_the_numbers_are_worked_out_without_the_picks_unless_asked(self):
        with mock.patch.object(picks, "board", side_effect=AssertionError("picks.board was called")):
            m = metrics.compute(self.conn, self.cfg, 30)
            mcp._call("get_overview", {}, self.cfg, self.conn)
            mcp._call("read_questions", {}, self.cfg, self.conn)
        self.assertNotIn("picks", m)
        with mock.patch.object(picks, "board", wraps=picks.board) as board:
            asked = metrics.compute(self.conn, self.cfg, 30, with_picks=True)
        self.assertEqual(board.call_count, 1)
        self.assertEqual({k: v for k, v in asked.items() if k != "picks"}, m)

    def test_the_report_the_app_and_the_tool_show_the_same_picks(self):
        want = picks.board(self.cfg, metrics.window(self.conn, 30), 30)
        rows = [(r["package"], f"{r['answers']:,}", f"{r['questions']:,}") for r in want["others"]["packages"][:10]]
        self.assertEqual(sorted(name for name, _, _ in rows), ["harborline-sdk", "lumen-sdk", "pipewell-js"])
        path, m = services.write_report(self.cfg, self.conn, 30, is_demo=True)
        for name, page in (("report", path.read_text(encoding="utf-8")), ("app", ui._page(self.dir, "made-up-token", ""))):
            text = section(page, "installs")
            self.assertEqual(re.findall(r'class="pkg">([^<]+)</span></td><td>.*?</td><td class="n">([\d,]+)</td><td class="n">([\d,]+)</td>', text), rows, name)
            self.assertIn(f"Answers that install or import a package: {want['others']['answers_with_a_pick']:,} of {want['others']['answers']:,}.", text, name)
        got = mcp._call("read_picks", {}, self.cfg, self.conn)
        self.assertEqual({k: got[k] for k in want}, want)          # the tool adds where its page sits
        self.assertEqual({k: v for k, v in m["picks"].items() if k != "agent_answers_stored"}, want)
        self.assertEqual(m["picks"]["agent_answers_stored"], 0)


class Watch(unittest.TestCase):
    """A project on test_watch's made-up site, watched through the real command."""
    def setUp(self):
        self.site, self.dir = test_watch.Site(), tempfile.mkdtemp()
        Path(self.dir, config.CONFIG).write_text('[brand]\nname = "Quillbase"\ndomain = "quill.example"\n\n[[prompt]]\ntext = "shared inbox"\n', encoding="utf-8")
        for p in (mock.patch.object(research, "_get", self.site.get), mock.patch.object(research, "_public", lambda url: True),
                  mock.patch.object(watch.time, "sleep", self.site.sleep)):
            p.start()
            self.addCleanup(p.stop)

    def watch(self):
        with contextlib.redirect_stdout(io.StringIO()):
            return cli.main(["-C", self.dir, "watch", "--no-post"])

    def text(self, **kw):
        cfg, conn = config.load(self.dir), config.db(self.dir)
        try:
            page = report.render(metrics.compute(conn, cfg, 30, with_picks=True), [], config.rows(conn, "select * from site order by ok, key"), **kw)
        finally:
            conn.close()
        return html.unescape(section(page, "site")) if '<h2 id="site">' in page else ""

    def stored(self, key, change):
        """Change what the project holds under `key`, as a later run or another site's run would have left it."""
        conn = config.db(self.dir)
        try:
            config.set_meta(conn, key, change(config.get_meta(conn, key)))
            conn.commit()
        finally:
            conn.close()

    def test_nothing_before_it_has_run(self):
        self.assertEqual(self.text(), "")

    def test_when_it_looked_and_what_it_holds_then_what_changed_last(self):
        self.watch()
        today = i18n.EN.date(datetime.date.today().isoformat())
        first = self.text()
        self.assertIn(f"The site watch last looked on {today}. Checks it follows: ", first)
        self.assertIn("It has recorded no change.", first)
        self.assertNotIn("not been checked yet", first)
        robots = self.site.pages["/robots.txt"]
        self.site.pages["/robots.txt"] = "User-agent: *\nDisallow: /\n"
        self.watch()
        self.assertIn(f"Last change, on {today}: now failing: robots.txt", self.text())
        self.watch()                                    # a quiet run keeps what changed last
        self.assertIn("now failing: robots.txt", self.text())
        self.site.pages["/robots.txt"] = robots
        self.watch()
        self.assertIn("fixed: robots.txt", self.text())

    def test_a_site_that_cannot_be_read_is_said_and_so_is_its_return(self):
        self.watch()
        self.site.down = True
        self.watch()
        self.assertIn("It could not read the site that time.", self.text())
        self.watch()
        self.assertIn("the site could not be read", self.text())
        self.site.down = False
        self.watch()
        self.assertIn("the site could be read again.", self.text())

    def test_a_first_run_that_could_not_read_the_site_says_only_that(self):
        self.site.down = True
        self.watch()
        day = []
        self.stored("watch", lambda state: day.append(state["day"]) or state)       # the day the run itself wrote down
        for lang in ("en", *ALL):
            L = i18n.Lang(lang)
            notes = re.findall(r'<p class="note">([^<]*)</p>', self.text(lang=lang))
            self.assertEqual(notes, [L("The site watch last looked on {day} and could not read the site.", day=L.date(day[0]))], lang)
            self.assertEqual("could not read the site" in notes[0], lang == "en", lang)

    def test_a_check_that_got_worse_is_kept(self):
        self.site.pages["/robots.txt"] = "User-agent: PerplexityBot\nDisallow: /\n" + test_watch.ROBOTS
        self.watch()
        self.site.pages["/robots.txt"] = "User-agent: PerplexityBot\nUser-agent: OAI-SearchBot\nDisallow: /\n" + test_watch.ROBOTS
        self.watch()
        self.assertIn("got worse: robots.txt.", self.text())

    def test_a_score_that_fell_is_kept_with_what_it_was_and_what_it_is(self):
        self.site.pages["/robots.txt"] = "User-agent: PerplexityBot\nDisallow: /\n" + test_watch.ROBOTS       # a site with room above its score
        self.watch()
        score = []
        self.stored("watch", lambda state: score.append(state["score"]) or {**state, "score": state["score"] + 10})
        self.assertLessEqual(score[0] + 10, 100)
        self.watch()
        self.assertIn(f"the score fell from {score[0] + 10} to {score[0]}.", self.text())

    def test_another_site_s_watch_and_another_site_s_change_are_not_shown(self):
        self.watch()
        change = {"site": "other.example", "day": "2026-03-04", "broke": ["robots"], "worse": [], "fixed": [], "fell": None, "down": False, "back": False}
        self.stored("watch_change", lambda _: change)
        text = self.text()
        self.assertIn("It has recorded no change.", text)
        self.assertNotIn("now failing", text)
        self.stored("watch_change", lambda _: {**change, "site": "quill.example"})
        self.assertIn("Last change, on 4 March 2026: now failing: robots.txt.", self.text())
        self.stored("watch", lambda state: {**state, "site": "other.example"})
        self.assertNotIn("site watch", self.text())

    def test_what_changed_is_joined_as_each_language_joins_a_list(self):
        self.watch()
        self.stored("watch_change", lambda _: {"site": "quill.example", "day": "2026-03-04", "broke": ["robots", "sitemap"], "worse": [], "fixed": ["llms_txt"],
                                               "fell": [80, 62], "down": False, "back": False})
        for lang, (comma, semicolon) in JOINS.items():
            L = i18n.Lang(lang)
            what = semicolon.join([L("now failing: {list}", list=comma.join([L("robots.txt"), L("Sitemap")])), L("fixed: {list}", list=L("llms.txt")),
                                   L("the score fell from {was} to {now}", was=80, now=62)])
            self.assertIn(L("Last change, on {day}: {what}.", day=L.date("2026-03-04"), what=what), self.text(lang=lang), lang)
        self.assertIn("now failing: robots.txt, Sitemap; fixed: llms.txt; the score fell from 80 to 62.", self.text())

    def test_it_speaks_the_report_s_language_and_an_agency_sees_no_command(self):
        self.watch()
        self.assertNotIn("site watch", self.text(lang="ja"))
        self.assertNotIn("marmalade watch", self.text(brand=AGENCY))


class Language(unittest.TestCase):
    def test_a_list_its_parts_and_a_percent(self):
        for lang, (comma, semicolon) in JOINS.items():
            L = i18n.Lang(lang)
            self.assertEqual(L.listed(["a", "b", "c"]), f"a{comma}b{comma}c", lang)
            self.assertEqual(L.parts(["a: b", "c"]), f"a: b{semicolon}c", lang)
            self.assertEqual(L.percent(98), "98 %" if lang in ("de", "fr") else "98%", lang)
        self.assertEqual(i18n.EN.listed(x for x in "a"), "a")


if __name__ == "__main__":
    unittest.main()
