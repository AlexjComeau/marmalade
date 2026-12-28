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
        self.result = sweep.sweep(SITE, get=self.get)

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
        for path in ("/", "/good", "/gone", "/down", "/thin"):
            self.assertEqual(self.get.asked.count(ROOT + path), 1, path)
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
        rows = {p["url"]: p["own"] for p in sweep.sweep(SITE, get=get)["pages"]}
        own = research.own_text(pages, [home])
        self.assertEqual(rows, {u: research._words(own[u]) for u in pages})

    def test_a_duplicate_does_not_make_the_original_look_thin(self):
        get = Site({"/sitemap.xml": sitemap("/a", "/a-print", "/b"), "/a": page("a"), "/b": page("b"),
                    "/a-print": page("a", head=f'<link rel="canonical" href="{ROOT}/a">')})
        r = sweep.sweep(SITE, get=get)
        self.assertEqual(found(r, "/a"), {})


class OwnWords(unittest.TestCase):
    def test_a_list_page_that_reprints_every_post_does_not_make_the_posts_thin(self):
        posts = [f"/post{i}" for i in range(30)]
        everything = "".join(f"<p>{words(f'post{i}x')}</p>" for i in range(30))
        get = Site({"/sitemap.xml": sitemap("/all", "/bare", *posts), "/": page("home", extra=f"<p>{words('post0x')}</p>"),
                    "/all": page("all", extra=everything), "/bare": page("bare", 30),
                    **{p: page(p[1:] + "x") for p in posts}})
        r = sweep.sweep(SITE, get=get)
        self.assertEqual([p["url"] for p in r["pages"] if "thin" in p["findings"]], [ROOT + "/bare"])      # the menu still counts for nothing


class Listing(unittest.TestCase):
    def test_a_sitemap_index_is_followed_to_all_its_sitemaps(self):
        get = Site({"/robots.txt": f"Sitemap: {ROOT}/maps.xml", "/maps.xml": index(*[f"/s{i}.xml" for i in range(12)]),
                    **{f"/s{i}.xml": sitemap(f"/p{i}") for i in range(12)}, **{f"/p{i}": page(f"p{i}") for i in range(12)}})
        r = sweep.sweep(SITE, get=get)
        self.assertEqual((r["listed"], r["read"], r["fine"]), (12, 12, 12))

    def test_every_sitemap_robots_names_is_read_and_a_failed_one_is_said(self):
        get = Site({"/robots.txt": f"Sitemap: {ROOT}/one.xml\nSitemap: {ROOT}/two.xml\nSitemap: {ROOT}/three.xml.gz",
                    "/one.xml": sitemap("/a"), "/two.xml": sitemap("/b", "/a"), "/a": page("a"), "/b": page("b")})
        r = sweep.sweep(SITE, get=get)
        self.assertEqual(r["listed"], 2)
        self.assertIn("1 sitemap file could not be read", " ".join(r["notes"]))

    def test_the_cap_cuts_the_list_and_says_so(self):
        get = Site({"/sitemap.xml": sitemap(*[f"/p{i}" for i in range(9)]), **{f"/p{i}": page(f"p{i}") for i in range(9)}})
        r = sweep.sweep(SITE, limit=4, get=get)
        self.assertEqual((r["listed"], r["read"], r["cut"]), (9, 4, True))
        self.assertIn("Read 4 of the 9 pages listed: raise --pages to read more.", sweep.text(r, SITE))

    def test_no_sitemap_follows_links_from_the_home_page(self):
        link = lambda *p: "".join(f'<a href="{x}">{x}</a>' for x in p)
        get = Site({"/": page("home", extra=link("/a", "b/", "/a#top", "http://[bad", "/logo.png", "https://other.example/x", "/cdn-cgi/l/email-protection")),
                    "/a": page("a", extra=link("/c", "/")), "/b/": page("b", extra=link("/d")), "/c": page("c"), "/d": page("d")})
        r = sweep.sweep(SITE, get=get)
        self.assertEqual(r["source"], "links")
        self.assertEqual([p["url"] for p in r["pages"]], [ROOT + p for p in ("/", "/a", "/b/", "/c", "/d")])
        self.assertIn("following links from the home page", sweep.text(r, SITE))
        self.assertEqual(get.asked.count(ROOT + "/"), 1)
        cut = sweep.sweep(SITE, limit=2, get=get)
        self.assertEqual((cut["read"], cut["cut"]), (2, True))
        self.assertIn("raise --pages", sweep.text(cut, SITE))

    def test_pages_on_another_host_or_outside_the_folder_are_left_out(self):
        get = Site({"/sitemap.xml": sitemap("/a", "https://other.example/b", f"https://www.{SITE}/c"), "/a": page("a"),
                    f"https://www.{SITE}/c": page("c")})
        r = sweep.sweep(SITE, get=get)
        self.assertEqual(r["listed"], 2)
        self.assertNotIn("https://other.example/b", get.asked)
        self.assertIn("1 address on another host was left out", " ".join(r["notes"]))
        folder = Site({"/docs/sitemap.xml": sitemap("/docs/a", "/elsewhere"), "/docs/a": page("a")})
        self.assertEqual([p["url"] for p in sweep.sweep(SITE + "/docs/", get=folder)["pages"]], [ROOT + "/docs/a"])

    def test_non_ascii_addresses(self):
        url = f"{ROOT}/ガイド"
        get = Site({"/sitemap.xml": sitemap("/ガイド"), url: (200, page("guide"), {":url": research._ascii(url)})})
        r = sweep.sweep(SITE, get=get)
        self.assertEqual(r["pages"][0]["findings"], {})


class Robots(unittest.TestCase):
    ROBOTS = ("User-agent: *\nDisallow: /private\n\nUser-agent: OAI-SearchBot\nDisallow: /blog\nDisallow: /private\n\n"
              "User-agent: GPTBot\nDisallow: /\n\nUser-agent: PerplexityBot\nAllow: /\n")

    def test_rules_are_read_for_each_page_and_each_bot(self):
        get = Site({"/robots.txt": self.ROBOTS, "/sitemap.xml": sitemap("/a", "/blog/b", "/private/c"), "/a": page("a"), "/blog/b": page("b")})
        r = sweep.sweep(SITE, get=get)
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
        r = sweep.sweep(SITE, get=get)
        self.assertEqual((r["read"], r["with_a_problem"], r["not_judged"]), (0, 0, 1))
        self.assertNotIn(ROOT + "/a", get.asked)

    def test_an_unreadable_robots_is_said(self):
        get = Site({"/robots.txt": (503, ""), "/sitemap.xml": sitemap("/a"), "/a": page("a")})
        self.assertIn("robots.txt answered 503", " ".join(sweep.sweep(SITE, get=get)["notes"]))


class Bounds(unittest.TestCase):
    def test_a_file_that_is_not_a_page_and_a_page_cut_short_are_not_judged(self):
        get = Site({"/sitemap.xml": sitemap("/paper", "/huge"), "/paper": (200, "%PDF-1.7", {"content-type": "application/pdf"}),
                    "/huge": "<html><head><style>" + "a{}" * 400_000})
        r = sweep.sweep(SITE, get=get)
        self.assertEqual((r["with_a_problem"], r["not_judged"]), (0, 2))

    def test_it_stops_when_nothing_answers(self):
        get = Site({"/sitemap.xml": sitemap(*[f"/p{i}" for i in range(400)]), **{f"/p{i}": (429, "") for i in range(400)}})
        r = sweep.sweep(SITE, get=get)
        self.assertLess(r["read"], 100)
        self.assertTrue(r["cut"])
        self.assertIn("Stopped early", " ".join(r["notes"]))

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

        sweep.sweep(SITE, get=get)
        self.assertLessEqual(most[0], 4)
        self.assertGreater(most[0], 1)

    def test_three_thousand_pages_finish(self):
        get = Site({"/sitemap.xml": sitemap(*[f"/p{i}" for i in range(3000)]), **{f"/p{i}": page(f"p{i}x") for i in range(3000)}})
        start = time.monotonic()
        r = sweep.sweep(SITE, limit=5000, get=get)
        self.assertEqual((r["read"], r["fine"]), (3000, 3000))
        self.assertLess(time.monotonic() - start, 30)


class Command(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        old = os.getcwd()
        os.chdir(self.tmp.name)
        self.addCleanup(os.chdir, old)
        self.get = Site({"/sitemap.xml": sitemap("/a", "/b", "/c"), "/": page("home"), "/a": page("a"),
                         "/b": page("b", title="=HYPERLINK(1)", head='<meta name="robots" content="noindex">'), "/robots.txt": "User-agent: *\nAllow: /\n"})

    def run_cli(self, *argv):
        out = io.StringIO()
        audit, stand_in = research.audit_site, lambda url, **kw: self.get(url)[:2]
        with mock.patch.object(research, "audit_site", lambda site: audit(site, get=stand_in)), mock.patch.object(research, "_get", stand_in), \
                mock.patch.object(research, "_get_page", lambda url, **kw: (*self.get(url), {})[:3]), contextlib.redirect_stdout(out):
            code = cli.main(["-C", self.tmp.name, *argv])
        return code, out.getvalue()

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
