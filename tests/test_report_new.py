"""The report shows what tonight's features find: where the audit's score sits, the pages `audit --all` flagged, the
packages AI answers install, and the last `marmalade watch`. Made-up brands, packages and pages: no network."""
try:
    import tidy  # noqa: F401
except ImportError:
    from tests import tidy  # noqa: F401
import html
import re
import tempfile
import unittest
from unittest import mock

from marmalade import benchmark, config, demo, i18n, metrics, ready, report, research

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
            with mock.patch.object(benchmark, "score_of", lambda _: score), mock.patch.object(ready, "score", lambda _: {"score": score, "failed": []}):
                self.assertIn(benchmark.place(score), self.site_text(results()), score)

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


if __name__ == "__main__":
    unittest.main()
