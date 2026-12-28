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

from marmalade import __version__, auditpage, benchmark, cli, compare, config, ready, report, research, services, sweep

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


MARK = '<zz"\'&>'                 # raw anywhere in a page means one escape is missing


def swept_as(pages=(), notes=(), **counts):
    """A `--all` result with these rows, without reading anything."""
    rows = [{"url": f"{ROOT}/{i}", "status": 200, "title": "", "words": 100, "own": 100, "findings": {}, "not_judged": "", **row} for i, row in enumerate(pages)]
    bad = sum(bool(r["findings"]) for r in rows)
    return {"source": "sitemap", "listed": len(rows), "read": len(rows), "fine": len(rows) - bad, "with_a_problem": bad, "unread": 0, "not_judged": 0,
            "limit": 500, "cut": False, "stopped": False, "partial": False, "notes": list(notes), "pages": rows, **counts}


def res_with(*failed, **details):
    """Every check passing except those named."""
    return {k: (k not in failed, details.get(k, "x")) for k in ready.CHECKS}


class Escaping(unittest.TestCase):
    """One case for each place the page writes text from outside: taking that one escape out puts the mark in raw."""

    def made(self, site=SITE, res=None, command="marmalade audit", **kw):
        return auditpage.page(site, res or res_with("robots"), command, today=DAY, **kw)

    def beside(self, mine=SITE, other="rival.example", why=None):
        results = {mine: res_with("robots"), other: {} if why else res_with("llms_txt")}
        return compare.build([mine, other], results, {other: why} if why else {})

    def places(self):
        one = lambda **row: self.made(swept=swept_as([row]))
        return {
            "an address, as the link's target and its title": lambda: auditpage._address("https://a.example/" + MARK, "name"),
            "an address, as the link's words": lambda: auditpage._address("https://a.example/", MARK),
            "an address that is not a web address": lambda: auditpage._address("javascript:x", MARK),
            "the site, in the heading and the browser tab": lambda: self.made(site=MARK),
            "the site, in a fix command": lambda: auditpage._checks(MARK, res_with("robots")),
            "the site, in the last line of the checks": lambda: "".join(auditpage._said(x) for x in services.audit_closing(MARK, res_with("robots"))),
            "a check the score does not know": lambda: auditpage._checks(SITE, {MARK: (False, "x")}),
            "a check's detail": lambda: self.made(res=res_with(robots=MARK)),
            "a project's lines about cited pages": lambda: self.made(extra=MARK),
            "a note under --vs": lambda: self.made(made=self.beside(), notes=[MARK]),
            "how the page was made": lambda: self.made(command=MARK),
            "your site, over the table and in the fix command": lambda: auditpage._table(self.beside(mine=MARK)),
            "a rival, in the table head and the lists": lambda: auditpage._table(self.beside(other=MARK)),
            "why a rival was not read": lambda: auditpage._table(self.beside(why=MARK)),
            "a page's address": lambda: one(url="https://a.example/" + MARK, findings={"noindex": "x"}),
            "a page's short name": lambda: auditpage._listed([("https://a.example/", MARK, "x")], True),
            "why a page is listed": lambda: auditpage._listed([("https://a.example/", "name", MARK)], False),
            "a reason every page shares": lambda: self.made(swept=swept_as([{"findings": {"noindex": MARK}}] * 2)),
            "the site, over every page": lambda: auditpage._every_page(swept_as(), MARK),
            "a note from reading every page": lambda: self.made(swept=swept_as(notes=[MARK])),
            "why a page was not judged": lambda: one(not_judged=f"not a web page ({MARK})"),
            "why a page could not be read": lambda: one(not_judged=sweep.UNREAD + MARK),
        }

    def test_every_place_is_escaped(self):
        for place, make in self.places().items():
            with self.subTest(place=place):
                page = make()
                self.assertIn("&lt;zz", page)
                self.assertNotIn("<zz", page)
                self.assertNotIn('zz"', page)

    def test_only_a_web_address_becomes_a_link(self):
        for url in ("javascript:alert(1)", "JavaScript:alert(1)", " javascript:alert(1)", "\tjavascript:alert(1)", "\x01javascript:alert(1)",
                    "java\nscript:alert(1)", "data:text/html,x", "DATA:text/html,x", "vbscript:x", "VbScript:x", "//evil.example/x", "/\\evil.example",
                    " https://space.example/", "\x00https://nul.example/", "ftp://a.example/", "https:/one.example", ""):
            with self.subTest(url=url):
                self.assertNotIn("<a ", auditpage._address(url, "name"))
                self.assertNotIn("<a ", self.made(swept=swept_as([{"url": url, "findings": {"noindex": "x"}}])).split("Every page of")[1].split("<footer>")[0])
        for url in ("http://a.example/", "HTTPS://a.example/caps"):
            self.assertIn(f'<a href="{url}"', auditpage._address(url, "name"))

    def test_characters_that_reorder_or_break_a_line_are_taken_out(self):
        for code in (0x061C, 0x200E, 0x200F, 0x2028, 0x2029, *range(0x202A, 0x202F), *range(0x2066, 0x206A)):
            with self.subTest(code=hex(code)):
                self.assertEqual(auditpage.e(f"a{chr(code)}b"), "ab")


class Footer(unittest.TestCase):
    def footer(self, res):
        return text_of(auditpage.page(SITE, res, "marmalade audit", today=DAY).split("<footer>")[1])

    def test_a_capped_site_is_told_the_score_is_not_the_share(self):
        res = res_with("robots")
        s = ready.score(res)
        self.assertEqual((s["score"], s["capped_by"]), (30, "robots"))
        said_ = self.footer(res)
        self.assertIn('Here "robots.txt" did: without that limit the score would be higher.', said_)
        self.assertNotIn("No such fault", said_)

    def test_an_uncapped_site_is_told_none_applied(self):
        for res in (res_with("llms_txt"), {**res_with(*ready.CHECKS), "lastmod": (True, "x")}):     # the second fails the capping checks, far below the caps
            self.assertIsNone(ready.score(res)["capped_by"])
            self.assertIn("No such fault lowered the score here.", self.footer(res))

    def test_it_says_what_the_number_is_and_is_not(self):
        for res in (res_with("robots"), res_with("llms_txt")):
            said_ = self.footer(res)
            self.assertIn("the weight of the checks that passed, out of the weight of those that could be judged", said_)
            self.assertIn("A few faults hold it down whatever else passes", said_)
            self.assertIn("It is about whether AI bots can read the site. It says nothing about whether AI recommends anyone.", said_)


class Parts(unittest.TestCase):
    def test_the_two_lists_hold_their_own_checks_and_commands(self):
        res = {SITE: res_with("robots"), "rival.example": res_with("sitemap")}
        page = auditpage._table(compare.build([SITE, "rival.example"], res))
        theirs, yours = page.split("They pass and you fail</h3>")[1].split("You pass and they fail</h3>")
        self.assertIn("<b>robots.txt</b>: rival.example", theirs)
        self.assertIn(f'<code class="cmd">marmalade robots {SITE}</code>', theirs)
        self.assertIn("<b>sitemap</b>: rival.example", yours)
        self.assertNotIn("<code", yours)

    def test_the_notes_about_rivals_left_out_are_on_the_page(self):
        made = compare.build([SITE, "rival.example"], {SITE: res_with(), "rival.example": res_with()})
        page = auditpage.page(SITE, res_with(), "marmalade audit", today=DAY, made=made, notes=["Left out: Quietbox."])
        self.assertIn('<p class="note">Left out: Quietbox.</p>', page)

    def test_pages_not_read_or_not_judged_are_said(self):
        swept = swept_as([{"not_judged": sweep.UNREAD + "no answer"}, {"not_judged": "not a web page (application/pdf)"}], unread=1, not_judged=1)
        page = auditpage.page(SITE, res_with(), "marmalade audit", today=DAY, swept=swept)
        seen = text_of(page)
        self.assertIn(sweep.UNREAD_TITLE, seen)
        self.assertIn(f'href="{ROOT}/0"', page)
        self.assertIn("no answer", seen)
        self.assertIn(sweep.not_judged(swept)[0], seen)

    def test_more_pages_with_a_problem_than_were_read_are_explained(self):
        closed = {"status": None, "words": None, "own": None, "findings": {"robots": "robots.txt keeps out every bot that answers questions"}}
        cut = {"not_judged": sweep.UNREAD + "it did not arrive in full in time", "findings": {"redirect": "goes to " + ROOT + "/x"}}
        for rows, words in (([closed], "1 page with a problem was not read in full, so it is not counted as read."),
                            ([closed, cut], "2 pages with a problem were not read in full, so they are not counted as read.")):
            swept = swept_as(rows, read=0)
            self.assertIn(words, " ".join(sweep.text(swept, SITE).split()))
            self.assertIn(words, text_of(auditpage.page(SITE, res_with(), "marmalade audit", today=DAY, swept=swept)))
        self.assertNotIn("not counted as read", sweep.text(swept_as([{"findings": {"noindex": "x"}}]), SITE))

    def test_the_score_compared_leaves_out_the_price_check(self):
        page = auditpage.page(SITE, res_with("pricing", "llms_txt"), "marmalade audit", today=DAY)
        self.assertIn("Without the price check, which none of those sites had, this site scores", text_of(page))

    def test_a_check_that_passes_offers_nothing_and_one_not_checked_says_so(self):
        self.assertNotIn('class="cmd"', auditpage._checks(SITE, res_with()))
        checks = auditpage._checks(SITE, {"robots": (None, "could not check: it did not answer")})
        self.assertIn('<span class="chip">not checked</span>', checks)
        self.assertNotIn(">pass<", checks)

    def test_no_lists_when_no_rival_could_be_read(self):
        made = compare.build([SITE, "rival.example"], {SITE: res_with(), "rival.example": {}})
        table = auditpage._table(made)
        self.assertIn(compare.nothing_to_compare(made), html.unescape(table))
        self.assertNotIn("They pass and you fail", table)

    def test_links_give_the_other_site_nothing_about_the_page(self):
        self.assertIn('rel="noopener noreferrer"', auditpage._address("https://a.example/", "name"))

    def test_the_table_scrolls_from_the_keyboard_and_writes_under_one_percent_safely(self):
        made = compare.build([SITE, "rival.example"], {SITE: res_with(), "rival.example": res_with()})
        with mock.patch.object(compare, "_higher", lambda col: "<1%"):
            table = auditpage._table(made)
        self.assertIn('<div class="scroll" tabindex="0" role="region" aria-label="Sites side by side">', table)
        self.assertIn("<td>&lt;1%</td>", table)

    def test_a_flag_in_the_footer_command_is_not_broken(self):
        page = auditpage.page(SITE, res_with(), "marmalade audit x --all --html", today=DAY)
        self.assertIn('<span class="nw">--all</span>', page.split("<footer>")[1])

    def test_folded_pages_are_printed(self):
        printed = auditpage.EXTRA.split("@media print{")[1]
        self.assertIn("details::details-content{content-visibility:visible;display:block}", printed)

    def test_code_in_the_footer_can_be_read_in_both_schemes(self):
        rule = re.search(r"footer code\{color:var\((--[a-z0-9]+)\)", auditpage.EXTRA)
        self.assertTrue(rule)
        schemes = [dict(re.findall(r"(--[a-z0-9]+):(#[0-9a-f]{6})", block)) for block in re.findall(r":root\{([^}]*)\}", report.CSS)[:2]]

        def light(colour):
            parts = [int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5)]
            return sum(w * (c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4) for w, c in zip((0.2126, 0.7152, 0.0722), parts))

        for named in schemes:
            high, low = sorted((light(named[rule[1]]), light(named["--chip"])), reverse=True)
            self.assertGreaterEqual((high + 0.05) / (low + 0.05), 4.5)


class Where(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)

    def test_a_name_too_long_to_save_is_said_in_one_line(self):
        for name in ("x" * 300 + ".html", "x" * 300 + "/page.html"):
            why = auditpage.blocked(str(self.dir / name))
            self.assertIn("Cannot write", why)
            self.assertNotIn("\n", why)

    def test_only_a_file_that_starts_as_the_page_does_is_replaced(self):
        at = self.dir / "a.html"
        for text, ours in ((f"<!DOCTYPE html>\n{auditpage.MARKER}\n<html>", True), (f"<!DOCTYPE html>\r\n{auditpage.MARKER}\r\n<html>", True),
                           (f"<p>mine, about {auditpage.MARKER}</p>", False), (f"{auditpage.MARKER}\nmine", False),
                           (f"<!DOCTYPE html>\n<html>\n{auditpage.MARKER}", False)):
            at.write_bytes(text.encode())
            self.assertEqual(auditpage.blocked(str(at)) == "", ours, text)

    def test_the_ending_may_be_in_capitals(self):
        self.assertEqual(auditpage.blocked(str(self.dir / "PAGE.HTML")), "")

    def test_writing_looks_at_the_path_again(self):
        at = self.dir / "a.html"
        self.assertEqual(auditpage.blocked(str(at)), "")
        at.write_text("mine", encoding="utf-8")                    # appeared while the pages were being read
        self.assertIn("did not write", auditpage.write(str(at), "the page"))
        self.assertEqual(at.read_text(encoding="utf-8"), "mine")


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
        self.assertIn('<head>\n<meta charset="utf-8">\n<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; '
                      'style-src \'unsafe-inline\'; img-src data:">\n', page)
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
        focused = " ".join(re.findall(r"([^{}]*:focus-visible[^{}]*)\{", css))
        for target in ("a:focus-visible", "summary:focus-visible", ".scroll:focus-visible"):
            self.assertIn(target, focused)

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

    def test_with_the_kit_the_page_does_not_tell_you_to_write_it(self):
        self.get = Site({SITE: POOR})
        self.assertIn("--kit DIR", text_of(self.made()[0]))
        self.assertNotIn("--kit DIR", text_of(self.made("--kit", str(self.dir / "kit"))[0]))

    def test_made_with_keeps_the_page_cap(self):
        page, _ = self.made("--all", "--pages", "5")
        self.assertIn(f"marmalade audit {SITE} --all --pages 5 --html", text_of(page))

    def test_one_file_for_the_csv_and_the_page_is_refused_before_anything_is_read(self):
        self.get = mock.Mock(side_effect=AssertionError("a page was read"))
        with self.assertRaises(SystemExit) as stop:
            self.run_cli("audit", SITE, "--all", "--csv", "p.html", "--html", "p.html")
        self.assertIn("name the same file", str(stop.exception))

    def test_a_csv_that_cannot_be_written_ends_the_run_after_the_page(self):
        with mock.patch.object(sweep, "write_csv", side_effect=OSError(28, "No space left on device")), self.assertRaises(SystemExit) as stop:
            self.run_cli("audit", SITE, "--all", "--csv", "out.csv", "--html")
        self.assertIn("Could not write out.csv", str(stop.exception))
        self.assertTrue((self.dir / "marmalade-audit.html").exists())

    def test_open_with_no_screen_says_so(self):
        err = io.StringIO()
        with mock.patch.object(cli, "_open_report", return_value=False), contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
            self.assertEqual(cli.main(["-C", str(self.dir), "audit", SITE, "--html", "--open"]), 0)
        self.assertIn("No screen here to open it on: open marmalade-audit.html in a browser.", err.getvalue())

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
