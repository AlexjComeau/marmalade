"""`audit --html`: the audit as one page to hand to someone. Made-up sites through a stand-in `get`: no network, no DNS.
The pages are held to the report's rules (contrast, one heading, table headers, no script, nothing fetched)."""
try:
    import tidy  # noqa: F401
except ImportError:
    from tests import tidy  # noqa: F401
import contextlib
import datetime
import html
import io
import json
import os
import re
import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path
from unittest import mock

from marmalade import __version__, auditpage, benchmark, cli, compare, config, ready, research, services, sweep

SITE = "quillbase.example"
ROOT = f"https://{SITE}"
DAY = datetime.date(2026, 12, 27)
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}
BAD = '<script>alert(1)</script>"\'><img src=x onerror=alert(1)>'
BODY = "<main><h1>Quillbase</h1><p>" + "A shared inbox for small teams that answer customers all day. " * 30 + "</p></main>"


def home(title="Quillbase | Shared inbox", head="", body=BODY):
    return f'<html><head><title>{title}</title><meta name="description" content="A shared inbox for small teams.">{head}</head><body>{body}</body></html>'


def sitemap(*paths):
    return "<urlset>" + "".join(f"<url><loc>{p if '://' in p else ROOT + p}</loc></url>" for p in paths) + "</urlset>"


class Site:
    """A stand-in for research._get over {host: {path: body or (status, body)}}; anything else is 404."""

    def __init__(self, hosts):
        self.hosts = hosts

    def __call__(self, url, timeout=20, ua=None, into=None, limit=None, local=False):
        host, _, path = url.removeprefix("https://").partition("/")
        got = self.hosts.get(host, {}).get("/" + path, (404, ""))
        return (200, got) if isinstance(got, str) else got


GOOD = {"/": home(), "/robots.txt": "User-agent: *\nAllow: /\nSitemap: https://quillbase.example/sitemap.xml\n",
        "/llms.txt": "# Quillbase\n\n> A shared inbox.\n", "/sitemap.xml": sitemap("/", "/a"), "/a": home("A")}
POOR = {"/": home(body="<main><p>Loading</p></main>"), "/robots.txt": "User-agent: *\nDisallow: /\n"}


class Nesting(HTMLParser):
    """Every tag that opens closes, in order. Also every tag with its attributes, for the checks below."""

    def __init__(self, page):
        super().__init__()
        self.open, self.tags, self.wrong = [], [], []
        self.feed(page)
        self.close()

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))
        if tag not in VOID:
            self.open.append(tag)

    def handle_startendtag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))

    def handle_endtag(self, tag):
        if not self.open or self.open.pop() != tag:
            self.wrong.append(tag)


def text_of(page):
    """The words a reader sees: no styles, no tags, entities decoded, one space between."""
    body = re.sub(r"<style>.*?</style>|<svg.*?</svg>", " ", page, flags=re.S)
    return " ".join(html.unescape(re.sub(r"<[^>]+>", "", re.sub(r"</(p|li|h\d|td|th|div|summary|tr)>|<br>", " ", body))).split())


def said(text):
    """Terminal text with its wrapping and backticks taken out, to look for in the page."""
    return " ".join(text.replace("`", "").split())


class Pages(unittest.TestCase):
    def setUp(self):
        here = os.getcwd()
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        os.chdir(self.dir)
        self.addCleanup(os.chdir, here)
        self.get = Site({SITE: GOOD})
        real_audit, real_sweep = research.audit_site, sweep.sweep
        stand_in = lambda url, **kw: self.get(url)
        for target, name, value in ((research, "_public", lambda url: "private" not in url), (research, "_get", stand_in),
                                    (research, "_get_page", lambda url, **kw: (*self.get(url), {})),
                                    (research, "audit_site", lambda site: real_audit(site, get=stand_in)),
                                    (sweep, "sweep", lambda site, **kw: real_sweep(site, **{**kw, "wait": lambda s: None}))):
            patch = mock.patch.object(target, name, value)
            patch.start()
            self.addCleanup(patch.stop)

    def run_cli(self, *argv):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            code = cli.main(["-C", str(self.dir), *argv])
        return code, out.getvalue()

    def made(self, *argv, name="marmalade-audit.html"):
        code, out = self.run_cli("audit", SITE, *argv, "--html")
        self.assertEqual(code, 0)
        return (self.dir / name).read_text(encoding="utf-8"), out

    def sound(self, page):
        """The checks every page must pass."""
        parsed = Nesting(page)
        self.assertEqual((parsed.wrong, parsed.open), ([], []))
        self.assertTrue(page.startswith("<!DOCTYPE html>\n" + auditpage.MARKER))
        self.assertIn('<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'; img-src data:">', page)
        names = [t for t, _ in parsed.tags]
        self.assertNotIn("script", names)
        for bad in ("iframe", "object", "embed", "img", "link", "form", "base", "video", "audio"):
            self.assertNotIn(bad, names)
        for tag, attrs in parsed.tags:
            for key, value in attrs.items():
                self.assertFalse(key.startswith("on"), (tag, key))
                self.assertNotIn(key, ("src", "srcset", "poster", "background", "action", "formaction"))
                if key == "href":
                    self.assertEqual(tag, "a")
                    self.assertRegex(value, r"(?i)^https?://")
        css = " ".join(re.findall(r"<style>(.*?)</style>", page, re.S))
        self.assertNotRegex(css, r"@import|url\(|https?:")
        self.assertEqual(names.count("h1"), 1)
        levels = [int(t[1]) for t in names if re.fullmatch(r"h[1-6]", t)]
        self.assertTrue(all(b - a <= 1 for a, b in zip(levels, levels[1:])), levels)
        self.assertEqual(levels[0], 1)
        for table in re.findall(r"<table.*?</table>", page, re.S):
            self.assertIn("<th", table)
        self.assertTrue(dict(parsed.tags).get("html", {}).get("lang"))
        self.assertIn(("meta", "viewport"), [(t, a.get("name")) for t, a in parsed.tags])
        self.assertIn("prefers-color-scheme:dark", css)
        self.assertIn("@media print", css)
        self.assertIn(":focus-visible", css)

    def test_a_good_site(self):
        page, out = self.made()
        self.sound(page)
        self.assertIn("Wrote marmalade-audit.html", out)
        seen = text_of(page)
        res = research.audit_site(SITE)
        score = ready.score(res)["score"]
        self.assertIn(f"Can AI bots read {SITE}?", seen)
        self.assertIn(f"{score} of 100", seen)
        for title, rows in ready.groups(res):
            self.assertIn(title, seen)
            for key, _, detail in rows:
                self.assertIn(ready.LABELS[key], seen)
                self.assertIn(said(detail), said(seen))
        for line in services.audit_closing(SITE, res):
            self.assertIn(said(line), seen)
        self.assertIn(benchmark.place(benchmark.score_of(res), score), seen)
        self.assertIn(f"marmalade audit {SITE} --html", seen)
        self.assertIn(__version__, seen)
        self.assertIn("https://github.com/AlexjComeau/marmalade", page)

    def test_a_poor_site_is_capped_and_offers_the_commands(self):
        self.get = Site({SITE: POOR})
        page, out = self.made()
        self.sound(page)
        seen = text_of(page)
        cap = next(x for x in services.audit_closing(SITE, research.audit_site(SITE)) if x.startswith("The score is held"))
        self.assertIn(cap, seen)
        self.assertIn(said(cap), said(out))
        self.assertIn(f'<code class="cmd">marmalade robots {SITE}</code>', page)
        self.assertIn("FIX", seen)
        common = benchmark.common(research.audit_site(SITE))
        self.assertTrue(common)
        self.assertIn(common, seen)

    def test_the_page_adds_no_colours_of_its_own(self):
        self.assertNotRegex(auditpage.EXTRA, r"#[0-9a-fA-F]{3,8}\b|rgba?\(")       # tests/test_a11y.py checks the report's colours

    def test_the_date_is_the_day_it_was_made(self):
        page = auditpage.page(SITE, research.audit_site(SITE), "marmalade audit --html", today=DAY)
        self.assertIn("Checked on 27 December 2026", text_of(page))

    def test_no_page_for_a_site_that_could_not_be_read(self):
        self.get = lambda url, **kw: (0, "")
        code, out = self.run_cli("audit", SITE, "--html")
        self.assertEqual(code, 0)
        self.assertIn("No page was written: the site could not be read.", out)
        self.assertIn("Could not check", out)
        self.assertFalse((self.dir / "marmalade-audit.html").exists())
        data = json.loads(self.run_cli("audit", SITE, "--html", "--json", "--open")[1])
        self.assertIsNone(data["html"])

    def test_json_carries_the_path_and_nothing_changes_without_the_flag(self):
        plain = json.loads(self.run_cli("audit", SITE, "--json")[1])
        self.assertNotIn("html", plain)
        data = json.loads(self.run_cli("audit", SITE, "--json", "--html", "page.html")[1])
        self.assertEqual(data.pop("html"), "page.html")
        self.assertEqual(data, plain)
        text = self.run_cli("audit", SITE)[1]
        self.assertEqual(self.run_cli("audit", SITE, "--html", "page.html")[1], text + "\nWrote page.html: this audit as one page you can hand on.\n")

    def test_every_page(self):
        paths = ["/", "/gone", *[f"/hidden{i}" for i in range(14)]]
        pages = {**GOOD, "/sitemap.xml": sitemap(*paths)}
        pages.update({f"/hidden{i}": home(f"Hidden {i}", '<meta name="robots" content="noindex">') for i in range(14)})
        self.get = Site({SITE: pages})
        page, out = self.made("--all")
        self.sound(page)
        seen = text_of(page)
        result = sweep.sweep(SITE)
        for line in sweep.intro(result) + sweep.not_judged(result):
            self.assertIn(said(line), seen)
        self.assertIn("Marked noindex (14)", seen)
        self.assertIn("and 4 more", seen)
        self.assertIn("<details", page)
        for i in range(14):
            self.assertIn(f'href="{ROOT}/hidden{i}"', page)          # every page is there, the rest folded
        self.assertIn(sweep.UNCHANGED, seen)
        self.assertIn("--all --html", seen)

    def test_beside_rivals(self):
        self.get = Site({SITE: POOR, "rival.example": GOOD, "shut.example": {p: (403, "") for p in ("/", "/robots.txt")}})
        code, out = self.run_cli("audit", SITE, "--vs", "rival.example", "shut.example", "--html")
        self.assertEqual(code, 0)
        page = (self.dir / "marmalade-audit.html").read_text(encoding="utf-8")
        self.sound(page)
        seen = text_of(page)
        for word in ("rival.example", "shut.example", "They pass and you fail", "You pass and they fail", "AI-readiness, of 100", "(you)"):
            self.assertIn(word, seen)
        self.assertIn("Could not check shut.example", seen)
        self.assertIn('scope="row"', page)
        self.assertIn('scope="col"', page)
        self.assertIn('<div class="scroll"', page)
        self.assertIn("--vs rival.example shut.example --html", seen)

    def test_no_page_when_your_own_site_cannot_be_read_beside_others(self):
        self.get = Site({"rival.example": GOOD})
        self.get.hosts[SITE] = {}
        real = self.get
        self.get = lambda url, **kw: (0, "") if SITE in url else real(url)
        code, out = self.run_cli("audit", SITE, "--vs", "rival.example", "--html")
        self.assertIn("No page was written", out)
        self.assertFalse((self.dir / "marmalade-audit.html").exists())

    def test_hostile_text_is_escaped_and_bad_addresses_never_become_links(self):
        evil = home(BAD, body="<main><p>" + "words " * 100 + "</p></main>")
        robots = f"User-agent: OAI-SearchBot\nDisallow: /\n# {BAD}\n"
        self.get = Site({SITE: {"/": evil, "/robots.txt": robots, "/sitemap.xml": sitemap("/x%22%3E%3Cscript%3E", "/y"),
                                "/x%22%3E%3Cscript%3E": home(BAD, '<meta name="robots" content="noindex">'),
                                "/y": home("y", '<link rel="canonical" href="javascript:alert(1)">')}})
        page, _ = self.made("--all")
        self.sound(page)
        self.assertNotIn("<script", page)
        self.assertNotIn('href="javascript', page)

    def test_hostile_details_titles_and_addresses_straight_into_the_page(self):
        res = {"robots": (False, BAD), "llms_txt": (True, "javascript:alert(1) `<b>x</b>`"), BAD: (False, BAD)}
        rows = [{"url": u, "status": 200, "title": BAD, "words": 1, "own": 1, "findings": {"noindex": BAD}, "not_judged": ""}
                for u in ("javascript:alert(1)", "data:text/html,x", 'https://quillbase.example/"><script>', "HTTPS://quillbase.example/caps", " https://space.example/")]
        swept = {"source": "sitemap", "listed": 5, "read": 5, "fine": 0, "with_a_problem": 5, "unread": 0, "not_judged": 0, "limit": 500, "cut": False,
                 "stopped": False, "partial": False, "notes": [BAD], "pages": rows}
        page = auditpage.page(BAD, res, f"marmalade audit {BAD}", today=DAY, extra=BAD, swept=swept)
        self.sound(page)
        for bad in ("<script", "<img", "<b>x</b>", 'href="javascript', 'href="data:', 'href=" '):
            self.assertNotIn(bad, page)
        made = compare.build(["mine.example", BAD], {"mine.example": res, BAD: {}}, {BAD: BAD})
        self.sound(auditpage.page("mine.example", res, "marmalade audit", made=made, notes=[BAD], today=DAY))

    def test_control_characters_and_lone_surrogates_do_not_break_the_file(self):
        page = auditpage.page(SITE, {"robots": (False, "a\x00b\x1bc\ud800d")}, "x", today=DAY)
        page.encode("utf-8")
        self.assertNotIn("\x00", page)
        self.assertNotIn("\x1b", page)

    def test_it_only_replaces_a_page_it_wrote(self):
        mine = self.dir / "notes.html"
        mine.write_text("<p>my notes</p>", encoding="utf-8")
        with self.assertRaises(SystemExit) as stop:
            self.run_cli("audit", SITE, "--html", "notes.html")
        self.assertIn("did not write", str(stop.exception))
        self.assertEqual(mine.read_text(encoding="utf-8"), "<p>my notes</p>")
        self.run_cli("audit", SITE, "--html", "page.html")
        self.assertEqual(self.run_cli("audit", SITE, "--html", "page.html")[0], 0)
        (self.dir / "empty.html").touch()
        self.assertEqual(self.run_cli("audit", SITE, "--html", "empty.html")[0], 0)

    def test_places_it_will_not_write(self):
        (self.dir / "dir.html").mkdir()
        refused = ["dir.html", "nowhere/page.html", "yoursite.com", "marmalade.toml", ""]
        if hasattr(os, "symlink"):
            self.run_cli("audit", SITE, "--html", "real.html")
            with contextlib.suppress(OSError):
                os.symlink("real.html", "link.html")
                refused.append("link.html")
        for name in refused:
            with self.subTest(name=name), self.assertRaises(SystemExit):
                self.run_cli("audit", SITE, "--html", name)

    def test_flags_that_do_not_go_together(self):
        (self.dir / "sites.txt").write_text(SITE, encoding="utf-8")
        for argv in (["--batch", "sites.txt", "--html"], [SITE, "--open"], [SITE, "--all", "--csv", "p.html", "--html", "p.html"]):
            with self.subTest(argv=argv), self.assertRaises(SystemExit):
                self.run_cli("audit", *argv)

    def test_open_opens_the_page(self):
        with mock.patch.object(cli, "_open_report") as opened:
            self.run_cli("audit", SITE, "--html", "--open")
        self.assertEqual(opened.call_args.args[0], Path("marmalade-audit.html"))

    def test_in_a_project(self):
        text = f'[brand]\nname = "Quillbase"\ndomain = "{SITE}"\n\n[scan]\n\n[[prompt]]\ntext = "Which shared inbox should a small team use?"\n'
        (self.dir / config.CONFIG).write_text(text, encoding="utf-8")
        with mock.patch.object(cli, "_cited_text", lambda found: "1 page that AI answers cite now returns 404: https://quillbase.example/old."):
            code, out = self.run_cli("audit", "--html")
        self.assertEqual(code, 0)
        page = (self.dir / "marmalade-audit.html").read_text(encoding="utf-8")
        self.sound(page)
        seen = text_of(page)
        self.assertIn("1 page that AI answers cite now returns 404", seen)
        self.assertIn("marmalade audit --html", seen)


if __name__ == "__main__":
    unittest.main()
