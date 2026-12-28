"""`audit --all`: every page of a site, what is wrong with each, and the list in text, CSV and JSON (no network)."""
try:
    import tidy  # noqa: F401
except ImportError:
    from tests import tidy  # noqa: F401
import contextlib
import csv
import io
import json
import os
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

from marmalade import cli, config, research, sweep

SITE = "quillbase.example"
ROOT = f"https://{SITE}"
MENU = "<nav><p>Quillbase shared inbox for small support teams</p><p>Pricing Docs Blog About Contact Sign in</p></nav>"
FOOT = "<footer><p>Quillbase is made in a small office by people who answer their own support mail</p></footer>"


def swept(site, **kw):
    """The sweep with no real waiting."""
    return sweep.sweep(site, **{"wait": lambda seconds: None, **kw})


def said(result):
    return " ".join(result["notes"])


def row(result, path):
    return next(p for p in result["pages"] if p["url"] == ROOT + path)


def words(seed, n=80):
    return " ".join(f"{seed}{i}" for i in range(n))


def page(seed="home", n=80, head="", extra="", title=None):
    return (f"<html><head><title>{title or seed.title()} | Quillbase</title>{head}</head><body>{MENU}<main><p>{words(seed, n)}</p>{extra}</main>"
            f"{FOOT}</body></html>")


def sitemap(*paths):
    return "<urlset>" + "".join(f"<url><loc>{p if '://' in p else ROOT + p}</loc></url>" for p in paths) + "</urlset>"


def index(*paths):
    return "<sitemapindex>" + "".join(f"<sitemap><loc>{ROOT + p}</loc></sitemap>" for p in paths) + "</sitemapindex>"


class Site:
    """A stand-in for research._get: {path or full address: (status, text) or (status, text, headers)}; anything else is 404."""

    def __init__(self, pages):
        self.pages = {(k if "://" in k else ROOT + k): v for k, v in pages.items()}
        self.asked = []
        self.lock = threading.Lock()

    def __call__(self, url):
        with self.lock:
            self.asked.append(url)
        got = self.pages.get(url, (404, ""))
        return (200, got) if isinstance(got, str) else got


def found(result, path):
    return next(p for p in result["pages"] if p["url"] == ROOT + path)["findings"]


class Findings(unittest.TestCase):
    def setUp(self):
        paths = ["/", "/good", "/gone", "/down", "/wall", "/hidden", "/header", "/copy", "/own", "/empty", "/quiet", "/quiet-header",
                 "/thin", "/moved", "/away"]
        self.get = Site({
            "/sitemap.xml": sitemap(*paths),
            "/": page("home"),
            "/good": page("good"),
            "/down": (0, ""),
            "/wall": page("wall", title="Just a moment..."),
            "/hidden": page("hidden", head='<meta name="robots" content="noindex, follow">'),
            "/header": (200, page("header"), {"x-robots-tag": "noindex"}),
            "/copy": page("copy", head=f'<link rel="canonical" href="{ROOT}/good">'),
            "/own": page("own", head=f'<link rel="canonical" href="https://www.{SITE}/own/">'),
            "/empty": "<html><head><title>App</title></head><body><div id='root'></div></body></html>",
            "/quiet": page("quiet", head='<meta name="robots" content="nosnippet">'),
            "/quiet-header": (200, page("quietheader"), {"x-robots-tag": "max-snippet:0"}),
            "/thin": page("thin", 55),
            "/moved": (200, page("good"), {":url": ROOT + "/good"}),
            "/away": (200, "<html><body>sign in</body></html>", {":url": "https://login.example/start"}),
        })
        self.result = swept(SITE, get=self.get)

    def test_each_problem_is_named_for_its_page(self):
        r = self.result
        self.assertEqual(found(r, "/good"), {})
        self.assertEqual(found(r, "/"), {})
        self.assertEqual(found(r, "/own"), {})                         # its own address, written another way
        self.assertEqual(found(r, "/gone"), {"status": "answers 404"})
        self.assertEqual(found(r, "/down"), {"status": "no answer"})
        self.assertEqual(found(r, "/wall"), {"status": "a challenge page"})
        self.assertEqual(found(r, "/hidden"), {"noindex": "noindex in a meta tag"})
        self.assertEqual(found(r, "/header"), {"noindex": "noindex in the X-Robots-Tag header"})
        self.assertEqual(found(r, "/copy"), {"canonical": f"canonical names {ROOT}/good"})
        self.assertIn("words before JavaScript", found(r, "/empty")["empty"])
        self.assertIn("nosnippet", found(r, "/quiet")["quote"])
        self.assertIn("nosnippet", found(r, "/quiet-header")["quote"])
        self.assertIn("words of its own", found(r, "/thin")["thin"])
        self.assertEqual(found(r, "/moved"), {"redirect": f"goes to {ROOT}/good"})
        self.assertEqual(found(r, "/away"), {"redirect": "goes to https://login.example/start"})

    def test_counts_and_one_request_per_page(self):
        r = self.result
        self.assertEqual((r["source"], r["listed"], r["read"], r["cut"]), ("sitemap", 15, 15, False))
        self.assertEqual(r["fine"], 3)                                  # /, /good, /own
        self.assertEqual(r["with_a_problem"], 12)
        for path in ("/", "/good", "/gone", "/thin"):
            self.assertEqual(self.get.asked.count(ROOT + path), 1, path)
        self.assertEqual(self.get.asked.count(ROOT + "/down"), 2)        # no answer: asked once more
        self.assertEqual(self.get.asked.count(ROOT + "/robots.txt"), 1)

    def test_the_text_groups_them_worst_first(self):
        text = sweep.text(self.result, SITE)
        self.assertIn("15 pages listed in the sitemap, 15 read. 3 are fine, 12 have a problem.", text)
        self.assertLess(text.index("Do not answer (3)"), text.index("Marked noindex (2)"))
        self.assertLess(text.index("Marked noindex (2)"), text.index("May not be quoted (2)"))
        self.assertLess(text.index("May not be quoted (2)"), text.index("Little text of their own"))
        self.assertIn("answers 404", text)
        self.assertNotIn(chr(0x2014), text)

    def test_own_words_are_counted_as_the_audit_counts_them(self):
        pages = {ROOT + p: page(p.strip("/"), extra="<p>A line two of these pages share</p>") for p in ("/a", "/b")}
        pages[ROOT + "/c"] = page("c", 30)
        home = page("home", extra=f"<p>{words('c', 30)}</p>")
        get = Site({"/sitemap.xml": sitemap("/a", "/b", "/c"), "/": home, **pages})
        rows = {p["url"]: p["own"] for p in swept(SITE, get=get)["pages"]}
        own = research.own_text(pages, [home])
        self.assertEqual(rows, {u: research._words(own[u]) for u in pages})

    def test_a_duplicate_does_not_make_the_original_look_thin(self):
        get = Site({"/sitemap.xml": sitemap("/a", "/a-print", "/b"), "/a": page("a"), "/b": page("b"),
                    "/a-print": page("a", head=f'<link rel="canonical" href="{ROOT}/a">')})
        r = swept(SITE, get=get)
        self.assertEqual(found(r, "/a"), {})


class OwnWords(unittest.TestCase):
    def test_a_list_page_that_reprints_every_post_does_not_make_the_posts_thin(self):
        posts = [f"/post{i}" for i in range(30)]
        everything = "".join(f"<p>{words(f'post{i}x')}</p>" for i in range(30))
        get = Site({"/sitemap.xml": sitemap("/all", "/bare", *posts), "/": page("home", extra=f"<p>{words('post0x')}</p>"),
                    "/all": page("all", extra=everything), "/bare": page("bare", 30),
                    **{p: page(p[1:] + "x") for p in posts}})
        r = swept(SITE, get=get)
        self.assertEqual([p["url"] for p in r["pages"] if "thin" in p["findings"]], [ROOT + "/bare"])      # the menu still counts for nothing


class Listing(unittest.TestCase):
    def test_a_sitemap_index_is_followed_to_all_its_sitemaps(self):
        get = Site({"/robots.txt": f"Sitemap: {ROOT}/maps.xml", "/maps.xml": index(*[f"/s{i}.xml" for i in range(12)]),
                    **{f"/s{i}.xml": sitemap(f"/p{i}") for i in range(12)}, **{f"/p{i}": page(f"p{i}") for i in range(12)}})
        r = swept(SITE, get=get)
        self.assertEqual((r["listed"], r["read"], r["fine"]), (12, 12, 12))

    def test_every_sitemap_robots_names_is_read_and_a_failed_one_is_said(self):
        get = Site({"/robots.txt": f"Sitemap: {ROOT}/one.xml\nSitemap: {ROOT}/two.xml\nSitemap: {ROOT}/three.xml.gz",
                    "/one.xml": sitemap("/a"), "/two.xml": sitemap("/b", "/a"), "/a": page("a"), "/b": page("b")})
        r = swept(SITE, get=get)
        self.assertEqual(r["listed"], 2)
        self.assertIn("1 sitemap file could not be read", " ".join(r["notes"]))

    def test_the_cap_cuts_the_list_and_says_so(self):
        get = Site({"/sitemap.xml": sitemap(*[f"/p{i}" for i in range(9)]), **{f"/p{i}": page(f"p{i}") for i in range(9)}})
        r = swept(SITE, limit=4, get=get)
        self.assertEqual((r["listed"], r["read"], r["cut"]), (9, 4, True))
        self.assertIn("Read 4 of the 9 pages listed: raise --pages to read more.", sweep.text(r, SITE))

    def test_no_sitemap_follows_links_from_the_home_page(self):
        link = lambda *p: "".join(f'<a href="{x}">{x}</a>' for x in p)
        get = Site({"/": page("home", extra=link("/a", "b/", "/a#top", "http://[bad", "/logo.png", "https://other.example/x", "/cdn-cgi/l/email-protection")),
                    "/a": page("a", extra=link("/c", "/")), "/b/": page("b", extra=link("/d")), "/c": page("c"), "/d": page("d")})
        r = swept(SITE, get=get)
        self.assertEqual(r["source"], "links")
        self.assertEqual([p["url"] for p in r["pages"]], [ROOT + p for p in ("/", "/a", "/b/", "/c", "/d")])
        self.assertIn("following links from the home page", sweep.text(r, SITE))
        self.assertEqual(get.asked.count(ROOT + "/"), 1)
        cut = swept(SITE, limit=2, get=get)
        self.assertEqual((cut["read"], cut["cut"]), (2, True))
        self.assertIn("raise --pages", sweep.text(cut, SITE))

    def test_pages_on_another_host_or_outside_the_folder_are_left_out(self):
        get = Site({"/sitemap.xml": sitemap("/a", "https://other.example/b", f"https://www.{SITE}/c"), "/a": page("a"),
                    f"https://www.{SITE}/c": page("c")})
        r = swept(SITE, get=get)
        self.assertEqual(r["listed"], 2)
        self.assertNotIn("https://other.example/b", get.asked)
        self.assertIn("1 address on another host was left out", " ".join(r["notes"]))
        folder = Site({"/docs/sitemap.xml": sitemap("/docs/a", "/elsewhere"), "/docs/a": page("a")})
        self.assertEqual([p["url"] for p in swept(SITE + "/docs/", get=folder)["pages"]], [ROOT + "/docs/a"])

    def test_non_ascii_addresses(self):
        url = f"{ROOT}/ガイド"
        get = Site({"/sitemap.xml": sitemap("/ガイド"), url: (200, page("guide"), {":url": research._ascii(url)})})
        r = swept(SITE, get=get)
        self.assertEqual(r["pages"][0]["findings"], {})


class Robots(unittest.TestCase):
    ROBOTS = ("User-agent: *\nDisallow: /private\n\nUser-agent: OAI-SearchBot\nDisallow: /blog\nDisallow: /private\n\n"
              "User-agent: GPTBot\nDisallow: /\n\nUser-agent: PerplexityBot\nAllow: /\n")

    def test_rules_are_read_for_each_page_and_each_bot(self):
        get = Site({"/robots.txt": self.ROBOTS, "/sitemap.xml": sitemap("/a", "/blog/b", "/private/c"), "/a": page("a"), "/blog/b": page("b")})
        r = swept(SITE, get=get)
        self.assertEqual(found(r, "/a"), {})                                        # only a training bot is kept out: the owner's choice
        self.assertEqual(found(r, "/blog/b"), {"robots": "robots.txt keeps out OAI-SearchBot"})
        kept = found(r, "/private/c")["robots"]
        self.assertIn("OAI-SearchBot", kept)
        self.assertNotIn("PerplexityBot", kept)
        self.assertNotIn(ROOT + "/private/c", get.asked)
        self.assertEqual((r["listed"], r["read"]), (3, 2))

    def test_closed_to_unnamed_crawlers_only_is_not_opened_and_not_a_problem(self):
        robots = "User-agent: *\nDisallow: /\n\n" + "".join(f"User-agent: {b}\nAllow: /\n\n" for b in research.AI_BOTS)
        get = Site({"/robots.txt": robots, "/sitemap.xml": sitemap("/a"), "/a": page("a")})
        r = swept(SITE, get=get)
        self.assertEqual((r["read"], r["with_a_problem"], r["not_judged"]), (0, 0, 1))
        self.assertNotIn(ROOT + "/a", get.asked)

    def test_an_unreadable_robots_is_said(self):
        get = Site({"/robots.txt": (503, ""), "/sitemap.xml": sitemap("/a"), "/a": page("a")})
        self.assertIn("robots.txt answered 503", " ".join(swept(SITE, get=get)["notes"]))


class Bounds(unittest.TestCase):
    def test_a_file_that_is_not_a_page_and_a_page_cut_short_are_not_judged(self):
        get = Site({"/sitemap.xml": sitemap("/paper", "/huge"), "/paper": (200, "%PDF-1.7", {"content-type": "application/pdf"}),
                    "/huge": (200, "<html><head><style>a{}", {":cut": "size"})})
        r = swept(SITE, get=get)
        self.assertEqual((r["with_a_problem"], r["not_judged"]), (0, 2))

    def test_it_stops_when_nothing_answers(self):
        get = Site({"/sitemap.xml": sitemap(*[f"/p{i}" for i in range(400)]), **{f"/p{i}": (429, "") for i in range(400)}})
        r = swept(SITE, get=get)
        self.assertLess(r["read"], 100)
        self.assertTrue(r["cut"])
        self.assertIn("Stopped after", said(r))

    def test_no_more_than_four_requests_at_once(self):
        now, most, lock = [0], [0], threading.Lock()
        inner = Site({"/sitemap.xml": sitemap(*[f"/p{i}" for i in range(20)]), **{f"/p{i}": page(f"p{i}") for i in range(20)}})

        def get(url):
            with lock:
                now[0] += 1
                most[0] = max(most[0], now[0])
            time.sleep(0.005)
            with lock:
                now[0] -= 1
            return inner(url)

        swept(SITE, get=get)
        self.assertLessEqual(most[0], 4)
        self.assertGreater(most[0], 1)

    def test_three_thousand_pages_finish(self):
        get = Site({"/sitemap.xml": sitemap(*[f"/p{i}" for i in range(3000)]), **{f"/p{i}": page(f"p{i}x") for i in range(3000)}})
        start = time.monotonic()
        r = swept(SITE, limit=5000, get=get)
        self.assertEqual((r["read"], r["fine"]), (3000, 3000))
        self.assertLess(time.monotonic() - start, 30)


def site(pages, listed=None):
    """A sitemap of `pages` ({path: what it answers}) beside them."""
    return Site({"/sitemap.xml": sitemap(*(listed or pages)), "/": page("home"), **pages})


class Reading(unittest.TestCase):
    def test_an_address_holding_a_space_is_listed_and_asked_whole(self):
        get = Site({"/sitemap.xml": sitemap("/my page", "/a"), "/my page": page("mine"), "/a": page("a")})
        r = swept(SITE, get=get)
        self.assertEqual([p["url"] for p in r["pages"]], [ROOT + "/my page", ROOT + "/a"])
        self.assertIn(ROOT + "/my page", get.asked)                    # research._ascii sends it as %20 (test_reading)
        linked = Site({"/": page("home", extra='<a href="/no such page.html">x</a>')})
        self.assertEqual(found(swept(SITE, get=linked), "/no such page.html"), {"status": "answers 404"})

    def test_an_address_in_cdata_is_read(self):
        get = Site({"/sitemap.xml": f"<urlset><url><loc>\n <![CDATA[{ROOT}/a]]>\n</loc></url></urlset>", "/a": page("a")})
        r = swept(SITE, get=get)
        self.assertEqual((r["source"], [p["url"] for p in r["pages"]], r["notes"]), ("sitemap", [ROOT + "/a"], []))

    def test_every_sitemap_that_cannot_be_read_is_said(self):
        linked = {"/": page("home", extra='<a href="/a">a</a>'), "/a": page("a")}
        cases = {"gzip that is not": {"/robots.txt": f"Sitemap: {ROOT}/s.xml.gz", "/s.xml.gz": "\x1f\ufffd"},
                 "named, 500": {"/robots.txt": f"Sitemap: {ROOT}/real.xml", "/real.xml": (500, "")},
                 "named, missing": {"/robots.txt": f"Sitemap: {ROOT}/real.xml"},
                 "named, a web page": {"/robots.txt": f"Sitemap: {ROOT}/real.xml", "/real.xml": "<!doctype html><html></html>"},
                 "guessed, 503": {"/sitemap.xml": (503, "")},
                 "guessed, not a sitemap": {"/sitemap.xml": "Internal error"},
                 "entries nobody can read": {"/sitemap.xml": "<urlset><url><loc><b>x</b></loc></url></urlset>"}}
        for name, broken in cases.items():
            r = swept(SITE, get=Site({**linked, **broken}))
            self.assertIn("could not be read", said(r), name)
            self.assertIn("pages may be missing", said(r), name)
            self.assertTrue(r["partial"], name)
            text = " ".join(sweep.text(r, SITE).split())
            self.assertIn("none of those read has a problem", text, name)
            self.assertIn(said(r), text, name)

    def test_a_named_sitemap_that_fails_is_said_when_a_guessed_one_answers(self):
        get = Site({"/robots.txt": f"Sitemap: {ROOT}/real.xml", "/real.xml": (500, ""), "/sitemap.xml": sitemap("/a"), "/a": page("a")})
        r = swept(SITE, get=get)
        self.assertEqual(r["source"], "sitemap")
        self.assertIn("real.xml", said(r))

    def test_a_sitemap_cut_short_is_said(self):
        r = swept(SITE, get=Site({"/sitemap.xml": f"<urlset><url><loc>{ROOT}/a</loc></url><url><loc>{ROOT}/b", "/a": page("a")}))
        self.assertEqual(r["listed"], 1)
        self.assertIn("cut short or damaged", said(r))

    def test_an_app_that_answers_every_address_and_a_missing_guess_are_no_fault(self):
        shell = (200, "<!doctype html><html><body>app</body></html>")

        class App(Site):
            def __call__(self, url):
                got = super().__call__(url)
                return shell if got[0] == 404 and url != ROOT + "/robots.txt" else got
        for get in (App({"/": page("home")}), Site({"/": page("home")})):
            r = swept(SITE, get=get)
            self.assertEqual((r["notes"], r["partial"]), ([], False))
            self.assertIn("none has a problem", sweep.text(r, SITE))

    def test_an_entry_that_is_no_address_is_counted(self):
        r = swept(SITE, get=Site({"/sitemap.xml": sitemap("https://[you].example/x", "/a"), "/a": page("a")}))
        self.assertIn("1 entry", said(r))

    def test_a_redirect_that_never_ends_is_named_as_one(self):
        r = swept(SITE, get=site({"/loop": (301, "")}))
        self.assertIn("redirect that does not end", found(r, "/loop")["status"])

    def test_a_robots_file_with_a_byte_order_mark_and_an_allow_after_a_disallow(self):
        r = swept(SITE, get=Site({"/robots.txt": "\ufeffUser-agent: *\nDisallow: /\nAllow: /a\n", "/sitemap.xml": sitemap("/a", "/b"),
                                  "/a": page("a")}))
        self.assertEqual(found(r, "/a"), {})
        self.assertIn("robots", found(r, "/b"))

    def test_an_index_file_and_a_tracking_tag_are_the_same_page(self):
        get = Site({"/sitemap.xml": sitemap("/d/", "/d/index.html", "/e?utm_source=x", "/e"),
                    "/d/": page("d", head=f'<link rel="canonical" href="{ROOT}/d/index.html">'), "/e?utm_source=x": page("e")})
        r = swept(SITE, get=get)
        self.assertEqual([(p["url"], p["findings"]) for p in r["pages"]], [(ROOT + "/d/", {}), (ROOT + "/e?utm_source=x", {})])

    def test_a_home_link_to_the_index_file_is_not_a_second_page(self):
        r = swept(SITE, get=Site({"/": page("home", extra='<a href="/index.html">home</a>')}))
        self.assertEqual(r["listed"], 1)

    def test_a_canonical_may_name_the_address_the_page_landed_on(self):
        get = site({"/old": (200, page("new", head=f'<link rel="canonical" href="{ROOT}/new">'), {":url": ROOT + "/new"})})
        self.assertEqual(list(found(swept(SITE, get=get), "/old")), ["redirect"])

    def test_a_folder_does_not_take_in_its_neighbours(self):
        get = Site({"/tool/sitemap.xml": sitemap("/tool/a", "/toolbox/b", "/tool"), "/tool/a": page("a")})
        self.assertEqual([p["url"] for p in swept(SITE + "/tool", get=get)["pages"]], [ROOT + "/tool/a", ROOT + "/tool"])

    def test_a_page_closed_to_answer_bots_only_is_still_opened_and_one_closed_to_this_check_is_not(self):
        get = Site({"/robots.txt": "User-agent: OAI-SearchBot\nDisallow: /a\n\nUser-agent: marmalade\nDisallow: /b\n",
                    "/sitemap.xml": sitemap("/a", "/b"), "/a": page("a"), "/b": page("b")})
        r = swept(SITE, get=get)
        self.assertEqual((get.asked.count(ROOT + "/a"), get.asked.count(ROOT + "/b")), (1, 0))
        self.assertIn("asks this check to stay out", sweep.text(r, SITE))

    def test_text_that_did_not_arrive_is_not_judged(self):
        hidden = '<html><head><meta name="robots" content="noindex"></head><body><p>a few words</p>'
        r = swept(SITE, get=site({"/slow": (200, hidden, {":cut": "time"}), "/big": (200, page("big"), {":cut": "size"})}))
        self.assertEqual((list(found(r, "/slow")), row(r, "/slow")["words"]), (["noindex"], None))
        self.assertIn("did not arrive in full", row(r, "/slow")["not_judged"])
        self.assertEqual((row(r, "/big")["not_judged"], found(r, "/big")), ("", {}))         # long enough to judge
        self.assertEqual(swept(SITE, get=site({"/big": (200, "<p>x", {":cut": "size"})}))["not_judged"], 1)

    def test_a_page_in_chinese_is_not_empty(self):
        get = site({"/c": "<html><body><p>" + "这是一个很长的中文文章内容，描述我们的产品和服务。" * 40 + "</p></body></html>"})
        self.assertEqual(found(swept(SITE, get=get), "/c"), {})

    def test_a_page_that_is_not_utf_8_is_read(self):
        r = swept(SITE, get=site({"/latin": page("caf\ufffd")}))
        self.assertEqual(found(r, "/latin"), {})


class SlowDown(unittest.TestCase):
    def run_site(self, pages, **kw):
        self.waits = []
        get = site(pages) if isinstance(pages, dict) else pages
        return swept(SITE, get=get, wait=self.waits.append, **kw), get

    def test_a_429_is_waited_for_and_is_no_problem_of_the_sites(self):
        answered = []

        class Once(Site):
            def __call__(self, url):
                if url == ROOT + "/p3" and url not in answered:
                    answered.append(url)
                    return 429, ""
                return super().__call__(url)
        get = Once({"/sitemap.xml": sitemap(*[f"/p{i}" for i in range(9)]), "/": page("home"), **{f"/p{i}": page(f"p{i}x") for i in range(9)}})
        r, _ = self.run_site(get)
        self.assertEqual((r["read"], r["fine"], r["unread"], r["stopped"]), (9, 9, 0, False))
        self.assertIn("waited and went on one page at a time", said(r))
        self.assertTrue(self.waits)

    def test_after_a_429_requests_go_one_at_a_time(self):
        now, most, seen, lock = [0], [0], [], threading.Lock()
        inner = site({f"/p{i}": page(f"p{i}x") for i in range(60)})

        def get(url):
            with lock:
                now[0] += 1
                if len(seen) > 8:
                    most[0] = max(most[0], now[0])
                if "/p" in url:
                    seen.append(url)
            time.sleep(0.003)
            with lock:
                now[0] -= 1
            return (429, "") if url == ROOT + "/p0" else inner(url)
        r, _ = self.run_site(get)
        self.assertEqual(most[0], 1)
        self.assertEqual((r["read"], r["unread"], r["with_a_problem"]), (59, 1, 0))
        self.assertIn("answered 429", row(r, "/p0")["not_judged"])
        text = sweep.text(r, SITE)
        self.assertIn("Could not be read this time (not counted as problems)", text)
        self.assertIn("1 could not be read this time", " ".join(text.split()))
        self.assertIn("none of those read has a problem", " ".join(text.split()))
        self.assertNotIn("Do not answer", text)

    def test_429_again_and_again_stops_and_says_how_far_it_got(self):
        r, get = self.run_site({f"/p{i}": (429, "") for i in range(100)})
        self.assertTrue(r["stopped"])
        self.assertEqual((len(r["pages"]), r["unread"], r["with_a_problem"], r["read"]), (5, 5, 0, 0))
        self.assertIn("Stopped after 5 of 100 pages: the site kept answering 429 (too many requests). The other 95 were not tried.", said(r))
        self.assertLess(len([u for u in get.asked if "/p" in u]), 16)

    def test_a_stretch_with_no_answer_is_not_a_problem_and_one_page_is(self):
        r, _ = self.run_site({"/a": (0, ""), "/b": page("b"), **{f"/c{i}": (0, "") for i in range(3)}, "/d": page("d")})
        self.assertEqual(found(r, "/a"), {"status": "no answer"})
        self.assertEqual([found(r, f"/c{i}") for i in range(3)], [{}] * 3)
        self.assertEqual((r["unread"], r["with_a_problem"], r["read"]), (3, 1, 3))

    def test_a_short_outage_is_tried_again_after_a_pause(self):
        calls = {}

        class Flaky(Site):
            def __call__(self, url):
                got = super().__call__(url)
                calls[url] = calls.get(url, 0) + 1
                number = int(url.rpartition("/p")[2]) if "/p" in url else 99
                return (0, "") if number < 40 and calls[url] < 2 and number >= 3 else (0, "") if number < 3 and calls[url] < 3 else got
        get = Flaky({"/sitemap.xml": sitemap(*[f"/p{i}" for i in range(60)]), "/": page("home"), **{f"/p{i}": page(f"p{i}x") for i in range(60)}})
        r, _ = self.run_site(get)
        self.assertEqual((r["read"], r["fine"], r["stopped"]), (60, 60, False))
        self.assertIn(sweep.PAUSE, self.waits)

    def test_nothing_answering_stops_after_one_pause(self):
        r, get = self.run_site({f"/p{i}": (0, "") for i in range(200)})
        self.assertEqual((r["stopped"], len(r["pages"]), r["with_a_problem"], r["unread"]), (True, 40, 0, 40))
        self.assertIn("40 pages in a row got no answer, again after a pause. The other 160 were not tried.", said(r))
        self.assertEqual(self.waits.count(sweep.PAUSE), 1)
        text = sweep.text(r, SITE)
        self.assertNotIn("none has a problem", text)
        self.assertNotIn("raise --pages", text)
        self.assertIn("one row for each page looked at", text)

    def test_an_answer_starts_the_count_again(self):
        pages = {f"/p{i}": (0, "") if i % 30 else page(f"p{i}x") for i in range(120)}
        r, _ = self.run_site(pages)
        self.assertEqual((len(r["pages"]), r["stopped"]), (120, False))

    def test_a_sitemap_that_says_too_many_requests_is_asked_again(self):
        asked = []

        class Once(Site):
            def __call__(self, url):
                asked.append(url)
                return (429, "") if url == ROOT + "/sitemap.xml" and asked.count(url) == 1 else super().__call__(url)
        r, _ = self.run_site(Once({"/sitemap.xml": sitemap("/a"), "/": page("home"), "/a": page("a")}))
        self.assertEqual((r["source"], r["notes"]), ("sitemap", []))


class Text(unittest.TestCase):
    def test_no_line_runs_past_100_columns(self):
        long = "x" * 90
        pages = {f"/{long}{i}": page(f"c{i}", head=f'<link rel="canonical" href="{ROOT}/other/{long}">') for i in range(2)}
        pages[f"/{long}9"] = page("c9", head=f'<link rel="canonical" href="{ROOT}/else/{long}">')
        pages["/closed"] = page("closed")
        robots = "User-agent: OAI-SearchBot\nUser-agent: ChatGPT-User\nUser-agent: PerplexityBot\nUser-agent: Claude-User\nDisallow: /\n"
        get = Site({"/robots.txt": f"Sitemap: {ROOT}/{long}{long}.xml\n{robots}", "/sitemap.xml": sitemap(*pages), **pages})
        text = sweep.text(swept(SITE, get=get), SITE)
        self.assertEqual([line for line in text.splitlines() if len(line) > 100], [])
        self.assertIn("Their canonical names another page", text)

    def test_a_page_cannot_put_control_characters_on_the_screen_or_in_the_file(self):
        get = site({"/a": (200, page("a", title="bad\x1b[31m\ntitle"), {":url": ROOT + "/b\x1b[2J"})})
        r = swept(SITE, get=get)
        self.assertNotIn("\x1b", sweep.text(r, SITE))
        with tempfile.TemporaryDirectory() as tmp:
            sweep.write_csv(r, os.path.join(tmp, "o.csv"))
            self.assertNotIn("\x1b", Path(tmp, "o.csv").read_text(encoding="utf-8"))

    def test_ten_pages_are_shown_and_the_rest_counted(self):
        r = swept(SITE, get=site({f"/g{i}": (404, "") for i in range(13)}))
        text = sweep.text(r, SITE)
        self.assertIn("and 3 more", text)
        self.assertIn("--csv FILE", text)

    def test_progress_is_told_and_the_link_queue_is_capped(self):
        told = []
        with mock.patch.object(sweep, "MOST_LISTED", 5):
            r = swept(SITE, get=Site({"/": page("home", extra="".join(f'<a href="/l{i}">x</a>' for i in range(20)))}), say=lambda *a: told.append(a))
        self.assertEqual(r["listed"], 5)
        self.assertEqual(told[-1], (5, 5))

    def test_a_list_cut_at_the_cap_on_listed_pages_is_said(self):
        with mock.patch.object(sweep, "MOST_LISTED", 3):
            r = swept(SITE, get=site({f"/p{i}": page(f"p{i}x") for i in range(6)}))
        self.assertIn("the count stops there", said(r))
        self.assertTrue(r["partial"])


class ManySitemaps(unittest.TestCase):
    def test_sitemaps_past_the_two_hundredth_are_said_to_be_left_out(self):
        get = Site({"/sitemap.xml": index(*[f"/s{i}.xml" for i in range(205)]), **{f"/s{i}.xml": sitemap(f"/p{i}") for i in range(205)}})
        r = swept(SITE, get=get, limit=1)
        self.assertIn("Only 200 of the sitemaps were read; 5 more were not.", said(r))
        self.assertTrue(r["partial"])


class ThinAcrossManyPages(unittest.TestCase):
    def pages(self, n, sharing):
        """`n` full pages and `sharing` stubs that are one template."""
        template = f"<p>{words('boiler', 100)}</p>"
        pages = {f"/g{i}": page(f"g{i}x") for i in range(n)}
        pages.update({f"/tag{i}": page(f"t{i}", 2, extra=template) for i in range(sharing)})
        return swept(SITE, get=site(pages), limit=5000)

    def test_on_a_large_set_a_block_counts_as_shared_from_five_pages(self):
        for sharing, thin in ((5, True), (4, False)):               # the known gap: docs/audit.md says so
            r = self.pages(20, sharing)
            self.assertEqual("thin" in found(r, "/tag0"), thin, sharing)

    def test_the_home_page_counts_as_one_of_the_five(self):
        notice = f"<p>{words('notice', 100)}</p>"
        pages = {f"/g{i}": page(f"g{i}x") for i in range(20)}
        pages.update({f"/tag{i}": page(f"t{i}", 2, extra=notice) for i in range(4)})
        get = Site({"/sitemap.xml": sitemap(*pages), "/": page("home", extra=notice), **pages})
        self.assertIn("thin", found(swept(SITE, get=get), "/tag0"))


class Command(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        old = os.getcwd()
        os.chdir(self.tmp.name)
        self.addCleanup(os.chdir, old)
        public = mock.patch.object(research, "_public", lambda url: True)      # the made-up site has no address to look up
        public.start()
        self.addCleanup(public.stop)
        self.get = Site({"/sitemap.xml": sitemap("/a", "/b", "/c"), "/": page("home"), "/a": page("a"),
                         "/b": page("b", title="=HYPERLINK(1)", head='<meta name="robots" content="noindex">'), "/robots.txt": "User-agent: *\nAllow: /\n"})

    def run_cli(self, *argv):
        out = io.StringIO()
        return self.run_cli_to(out, *argv), out.getvalue()

    def run_cli_to(self, out, *argv):
        audit, stand_in = research.audit_site, lambda url, **kw: self.get(url)[:2]
        with mock.patch.object(research, "audit_site", lambda site: audit(site, get=stand_in)), mock.patch.object(research, "_get", stand_in), \
                mock.patch.object(research, "_get_page", lambda url, **kw: (*self.get(url), {})[:3]), contextlib.redirect_stdout(out):
            return cli.main(["-C", self.tmp.name, *argv])

    def test_without_all_nothing_changes(self):
        _, out = self.run_cli("audit", SITE, "--json")
        self.assertNotIn("pages_read", json.loads(out))

    def test_text_json_and_csv(self):
        plain = json.loads(self.run_cli("audit", SITE, "--json")[1])
        code, out = self.run_cli("audit", SITE, "--all", "--csv", "pages.csv")
        self.assertEqual(code, 0)
        self.assertIn(f"Can AI bots read {SITE}?", out)
        self.assertIn("3 pages listed in the sitemap, 3 read. 1 is fine, 2 have a problem.", out)
        self.assertIn("Wrote pages.csv", out)
        with open("pages.csv", newline="", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(list(rows[0]), ["address", "status", "words", "words_of_its_own", "title", "not_answering", "robots_txt", "noindex", "no_text",
                                         "canonical", "quoting", "thin", "redirect", "not_judged"])
        self.assertEqual([(r["address"], r["status"]) for r in rows], [(ROOT + "/a", "200"), (ROOT + "/b", "200"), (ROOT + "/c", "404")])
        self.assertTrue(rows[1]["title"].startswith("'="))              # a spreadsheet must not run a page's title
        self.assertEqual(rows[2]["not_answering"], "answers 404")
        data = json.loads(self.run_cli("audit", SITE, "--all", "--json")[1])
        self.assertEqual(data["score"], plain["score"])
        self.assertEqual(data["checks"], plain["checks"])
        read = data["pages_read"]
        self.assertEqual((read["listed"], read["read"], read["limit"], len(read["pages"])), (3, 3, 500, 3))
        self.assertEqual(set(read["pages"][0]), {"url", "status", "words", "own", "title", "findings", "not_judged"})

    def test_a_csv_that_cannot_be_written_is_found_out_before_any_page_is_read(self):
        asked = []
        self.get.asked = asked
        Path("ro.csv").write_text("", encoding="utf-8")
        real = open

        def no_write(file, mode="r", *a, **kw):
            if str(file) == "ro.csv" and mode != "r":
                raise PermissionError(13, "Permission denied")
            return real(file, mode, *a, **kw)
        with mock.patch("builtins.open", no_write), self.assertRaises(SystemExit) as stop:
            self.run_cli("audit", SITE, "--all", "--csv", "ro.csv")
        self.assertIn("Could not write ro.csv: Permission denied", str(stop.exception))
        self.assertEqual(asked, [])
        self.run_cli("audit", SITE, "--all", "--csv", "new.csv")
        self.run_cli("audit", SITE, "--all", "--csv", "new.csv")          # its own file may be written again

    def test_a_csv_name_the_disk_cannot_hold_gets_a_sentence(self):
        for bad in ("a" * 300 + ".csv", "a\0b.csv"):
            why = sweep.check_csv(bad)
            self.assertTrue(why.startswith("Could not write a"), why)
            self.assertLess(len(why), 220)

    def test_a_csv_that_fails_at_the_end_still_prints_everything(self):
        out = io.StringIO()
        with mock.patch.object(sweep, "write_csv", side_effect=OSError(28, "No space left on device")), self.assertRaises(SystemExit) as stop:
            with mock.patch("sys.stdout", out):
                self.run_cli_to(out, "audit", SITE, "--all", "--csv", "pages.csv")
        self.assertIn("No space left", str(stop.exception))
        self.assertIn("Every page of", out.getvalue())
        self.assertNotIn("Wrote pages.csv", out.getvalue())

    def test_a_file_of_your_own_is_not_replaced(self):
        Path("keep.txt").write_text("my notes\n", encoding="utf-8")
        with self.assertRaises(SystemExit) as stop:
            self.run_cli("audit", SITE, "--all", "--csv", "keep.txt")
        self.assertIn("did not write", str(stop.exception))
        self.assertEqual(Path("keep.txt").read_text(encoding="utf-8"), "my notes\n")

    def test_the_check_of_the_csv_leaves_no_file_behind(self):
        self.assertEqual(sweep.check_csv("fresh.csv"), "")
        self.assertFalse(os.path.exists("fresh.csv"))

    def test_all_with_a_kit(self):
        _, out = self.run_cli("audit", SITE, "--all", "--kit", "kit")
        self.assertIn("Every page of", out)
        self.assertTrue(os.path.isdir("kit"))

    def test_refusals(self):
        for argv, said in ((("--all", "--batch", "s.txt"), "leave out `--batch`"), (("--pages", "9"), "add `--all`"), (("--all", "--pages", "0"), "1 to 5000"),
                           (("--all", "--pages", "5001"), "1 to 5000"), (("--csv", "x.csv"), "add `--batch FILE`"),
                           (("--all", "--csv", "no/such/folder.csv"), "no folder")):
            with self.assertRaises(SystemExit) as stop:
                self.run_cli("audit", SITE, *argv)
            self.assertIn(said, str(stop.exception), argv)

    def test_a_site_that_cannot_be_read_is_not_swept(self):
        self.get.pages = {}
        _, out = self.run_cli("audit", SITE, "--all")
        self.assertIn("No other pages were read", out)
        _, out = self.run_cli("audit", SITE, "--all", "--csv", "none.csv")
        self.assertIn("No CSV file was written", out)

    def test_a_project_keeps_the_rows(self):
        Path("marmalade.toml").write_text(config.TEMPLATE, encoding="utf-8")
        cfg = config.load(self.tmp.name)
        text = Path("marmalade.toml").read_text(encoding="utf-8").replace(f'"{cfg.brand.domain}"', f'"{SITE}"')
        Path("marmalade.toml").write_text(text, encoding="utf-8")
        self.run_cli("audit", "--all")
        conn = config.db(self.tmp.name)
        self.addCleanup(conn.close)
        kept = {r["url"]: r["own"] for r in config.rows(conn, "select url, own from pages")}
        self.assertEqual(set(kept), {ROOT + "/a", ROOT + "/b"})


if __name__ == "__main__":
    unittest.main()
