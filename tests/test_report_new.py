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
from pathlib import Path
from unittest import mock

from marmalade import benchmark, cli, config, demo, i18n, metrics, ready, report, research, sweep, watch

try:
    import test_watch
except ImportError:
    from tests import test_watch

ALL = ("es", "fr", "de", "pt", "ja", "zh")
AGENCY = {"name": "Northlight Growth", "contact": "hello@northlight.example", "whitelabel": True}


def section(page, id_):
    """One section of a page: from its heading to the next heading of the same level, or the end of its group."""
    start = page.index(f'<h2 id="{id_}">')
    rest = page[start + 4:]
    end = re.search(r"<h2 id=|</details>\s*<details class=\"fold\"|<footer>|<nav ", rest)
    return page[start:start + 4 + end.start()] if end else page[start:]


class Project(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.cfg, self.conn = demo.build(self.dir)
        self.addCleanup(self.conn.close)

    def rows(self):
        return config.rows(self.conn, "select * from site order by ok, key")

    def render(self, site="stored", **kw):
        m = metrics.compute(self.conn, self.cfg, 30)
        return report.render(m, research.plan(self.conn), self.rows() if site == "stored" else site, **kw)


def results(failed=(), extra=None):
    """An audit where every check passes but the ones named."""
    out = {k: (k not in failed, "made up") for k in ready.CHECKS if k != "pricing"}
    out.update(extra or {})
    return out


def as_rows(res):
    return [{"key": k, "ok": int(ok), "detail": d} for k, (ok, d) in res.items()]


class Demo(Project):
    def test_the_demo_report_shows_each_new_section_in_every_language(self):
        for lang in ("en", *ALL):
            L = i18n.Lang(lang)
            page = self.render(lang=lang)
            for text in ('<h2 id="unread-pages">', '<h2 id="installs">', "lumen-sdk"):
                self.assertIn(text, page, lang)
            self.assertIn(L("Picked when yours was not"), html.unescape(page), lang)
            self.assertIn(L("The site watch last looked on {day}. Checks it follows: {n}.", day=L.date(datetime.date.today().isoformat()), n=len(demo.SITE)),
                          html.unescape(page), lang)
            self.assertIn(f"{benchmark.load()['scored']:,}", section(page, "site"), lang)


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
                self.assertIn(common, text, failed)

    def test_every_place_a_score_can_take_reads_as_in_the_terminal(self):
        for score in range(101):
            with mock.patch.object(benchmark, "score_of", lambda _, s=score: s), mock.patch.object(ready, "score", lambda _, s=score: {"score": s, "failed": []}):
                self.assertIn(benchmark.place(score), html.unescape(report._place(results(), i18n.EN)), score)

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


def page_row(path, **findings):
    return {"url": f"https://lumen.example{path}", "status": 200, "words": 12, "own": 3, "title": "made up", "findings": findings, "not_judged": ""}


def swept(rows, **extra):
    """What sweep.sweep returns, for made-up pages."""
    bad = sum(bool(r["findings"]) for r in rows)
    return {"source": "sitemap", "listed": len(rows), "read": len(rows), "fine": len(rows) - bad, "with_a_problem": bad, "not_judged": 0, "unread": 0,
            "limit": 500, "cut": False, "stopped": False, "partial": False, "notes": [], "pages": rows, **extra}


class Unread(Project):
    def keep(self, rows, **extra):
        cli._keep_swept(self.conn, "lumen.example", swept(rows, **extra))

    def text(self, **kw):
        return section(self.render(**kw), "unread-pages")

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

    def test_ten_pages_show_and_the_rest_fold(self):
        self.keep([page_row(f"/p{i:02}", noindex="noindex") for i in range(25)])
        text = self.text()
        first, folded = text.split("<details>", 1)
        self.assertEqual(first.count("<tr><td"), 10)
        self.assertEqual(folded.split("</details>")[0].count("<tr><td"), 15)
        self.assertIn("<summary>and 15 more</summary>", folded)

    def test_no_more_than_500_pages_are_kept_and_every_kind_keeps_some(self):
        self.keep([page_row(f"/n{i}", noindex="noindex") for i in range(700)] + [page_row("/thin", thin="3 words of its own")])
        kept = config.get_meta(self.conn, "pages_read")
        self.assertEqual(len(kept["pages"]), 500)
        self.assertEqual(kept["counts"], {"noindex": 700, "thin": 1})
        text = self.text()
        self.assertIn("(700)", text)
        self.assertIn("lumen.example/thin", text)
        self.assertIn("201 more are not listed here.", text)

    def test_a_run_that_read_nothing_keeps_the_last_list(self):
        self.keep([page_row("/a", noindex="noindex")])
        self.keep([], read=0, listed=9, with_a_problem=0)
        self.assertIn("lumen.example/a", self.text())

    def test_part_of_the_site_is_never_called_the_whole_of_it(self):
        self.keep([page_row("/a")], cut=True, listed=900)
        text = self.text()
        self.assertIn("None of the pages read has a problem.", text)
        self.assertIn("did not cover the whole site", text)
        self.keep([page_row("/a")])
        self.assertIn("No page has a problem.", self.text())

    def test_another_domain_s_list_is_not_shown(self):
        cli._keep_swept(self.conn, "old.example", swept([page_row("/a", noindex="noindex")]))
        self.assertNotIn("unread-pages", self.render())

    def test_what_the_site_sends_is_escaped_and_only_web_addresses_are_links(self):
        self.keep([{**page_row("/a"), "url": "javascript:alert(1)//<script>", "findings": {"noindex": '"><img src=x onerror=alert(1)>'}}])
        text = self.text()
        self.assertNotIn("<script>", text)
        self.assertNotIn("<img", text)
        self.assertNotIn('href="javascript', text)

    def test_an_agency_report_has_no_command(self):
        self.keep([page_row("/a", noindex="noindex")], cut=True)
        self.assertNotIn("<code>", self.text(brand=AGENCY))

    def test_every_heading_the_sweep_can_give_has_all_six_languages(self):
        for text in [*sweep.PARTS, *(k[1] for k in sweep.KINDS.values()), *report.SITE_CHECKS.values()]:
            self.assertEqual(sorted(i18n.STRINGS.get(text, {})), sorted(ALL), text)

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

    def test_with_no_coding_agent_answer_it_says_so(self):
        self.answer("how to add a crm", "chatgpt", "Run `pip install lumen-sdk`.")
        text = self.text()
        self.assertIn("No coding agent has been asked", text)
        self.assertIn("<code>marmalade scan --engines claude_code</code>", text)
        agency = self.text(brand=AGENCY)
        self.assertNotIn("<code>", agency)
        self.assertNotIn("marmalade", agency)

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

    def test_names_and_questions_are_escaped(self):
        self.cfg.competitors[0].name = "<i>Harbor</i>"
        self.answer("<script>alert(1)</script> how to add a crm", "chatgpt", "Run `pip install harborline-sdk`.")
        text = self.text()
        self.assertNotIn("<script>", text)
        self.assertNotIn("<i>", text)
        self.assertIn("&lt;i&gt;Harbor", text)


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
            page = report.render(metrics.compute(conn, cfg, 30), [], config.rows(conn, "select * from site order by ok, key"), **kw)
        finally:
            conn.close()
        return html.unescape(section(page, "site")) if '<h2 id="site">' in page else ""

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

    def test_a_site_that_cannot_be_read_is_said(self):
        self.watch()
        self.site.down = True
        self.watch()
        self.assertIn("It could not read the site that time.", self.text())
        self.watch()
        self.assertIn("the site could not be read", self.text())

    def test_it_speaks_the_report_s_language_and_an_agency_sees_no_command(self):
        self.watch()
        self.assertNotIn("site watch", self.text(lang="ja"))
        self.assertNotIn("marmalade watch", self.text(brand=AGENCY))


if __name__ == "__main__":
    unittest.main()
