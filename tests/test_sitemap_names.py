"""A sitemap under another usual name is found, and a stored IndexNow key that is not a key never names a file (no network)."""
try:
    import tidy  # noqa: F401
except ImportError:
    from tests import tidy  # noqa: F401
import tempfile
import unittest
from pathlib import Path

from marmalade import fixkit, ready, research, robots, twins

BODY = "<main><h1>Tidewell</h1><p>" + "Booking software for small dental practices that still use the phone. " * 30 + "</p></main>"
HOME = f"<html><head><title>Tidewell</title></head><body>{BODY}</body></html>"
PAGES = "".join(f"<url><loc>https://t.example/p{i}</loc></url>" for i in range(4))
INDEX = "<sitemapindex><sitemap><loc>https://t.example/sitemap-0.xml</loc></sitemap></sitemapindex>"
SITE = {"/": HOME, "/sitemap-0.xml": f"<urlset>{PAGES}</urlset>", **{f"/p{i}": HOME.replace("Tidewell", f"Page {i}") for i in range(4)}}


def site(pages, asked=None, host="https://t.example"):
    def get(url, timeout=20, ua=None, into=None, limit=None):
        path = url.replace(host, "") or "/"
        if asked is not None:
            asked.append(path)
        got = pages.get(path, (404, ""))
        return got if isinstance(got, tuple) else (200, got)
    return get


class Names(unittest.TestCase):
    def test_an_index_under_either_usual_name_is_the_sitemap(self):
        for name in ("/sitemap-index.xml", "/sitemap_index.xml"):
            res = research.audit_site("t.example", get=site({**SITE, name: INDEX}))
            self.assertEqual(res["sitemap"], (True, f"a sitemap index of 1 sitemap, at {name}"))
            self.assertEqual(res.found["sitemap"], "https://t.example" + name)
            self.assertEqual(len(res.found["urls"]), 4)                 # its pages are read, so the checks that need them run
            self.assertEqual(res["sitemap_named"][0], False)            # a crawler does not guess that name: robots.txt should say it

    def test_sitemap_xml_is_asked_first_and_wins(self):
        asked = []
        res = research.audit_site("t.example", get=site({**SITE, "/sitemap.xml": f"<urlset>{PAGES}</urlset>", "/sitemap-index.xml": INDEX}, asked))
        self.assertEqual(res["sitemap"], (True, "4 URLs listed"))
        self.assertNotIn("/sitemap-index.xml", asked)

    def test_a_site_with_none_is_judged_as_before(self):
        asked = []
        res = research.audit_site("t.example", get=site(SITE, asked))
        self.assertEqual(res["sitemap"], (False, "not found"))
        self.assertEqual([p for p in asked if "sitemap" in p], ["/sitemap.xml", "/sitemap-index.xml", "/sitemap_index.xml"])
        self.assertEqual(res.found["sitemap"], "")

    def test_a_refusal_is_not_asked_around(self):
        asked = []
        res = research.audit_site("t.example", get=site({**SITE, "/sitemap.xml": (403, ""), "/sitemap-index.xml": INDEX}, asked))
        self.assertEqual(res["sitemap"], (None, "could not check: the sitemap answered 403"))
        self.assertNotIn("/sitemap-index.xml", asked)

    def test_a_page_that_answers_every_address_is_not_a_sitemap(self):
        shell = {**SITE, "/sitemap.xml": HOME, "/sitemap-index.xml": HOME, "/sitemap_index.xml": HOME}
        self.assertEqual(research.audit_site("t.example", get=site(shell))["sitemap"], (False, "not found"))

    def test_the_line_in_robots_txt_decides_it(self):
        asked = []
        pages = {**SITE, "/robots.txt": "User-agent: *\nAllow: /\nSitemap: https://t.example/maps/all.xml\n", "/maps/all.xml": f"<urlset>{PAGES}</urlset>",
                 "/sitemap-index.xml": INDEX}
        res = research.audit_site("t.example", get=site(pages, asked))
        self.assertEqual(res["sitemap"], (True, "4 URLs listed"))
        self.assertEqual([p for p in asked if "sitemap" in p or "maps" in p], ["/maps/all.xml"])

    def test_a_site_in_a_folder_looks_under_it_and_then_at_the_root(self):
        at = "https://t.example/shop/sitemap-index.xml"
        self.assertEqual(research.find_sitemap("https://t.example/shop", "https://t.example", "", site({"/shop/sitemap-index.xml": INDEX}))[2], at)
        asked = []
        got = research.find_sitemap("https://t.example/shop", "https://t.example", "", site({"/sitemap_index.xml": INDEX}, asked))
        self.assertEqual(got, (200, INDEX, "https://t.example/sitemap_index.xml"))
        self.assertEqual(asked, ["/shop/sitemap.xml", "/sitemap.xml", "/shop/sitemap-index.xml", "/shop/sitemap_index.xml", "/sitemap-index.xml",
                                 "/sitemap_index.xml"])

    def test_the_drafts_use_the_sitemap_that_was_found(self):
        pages = {**SITE, "/sitemap-index.xml": INDEX}
        get = site(pages)
        self.assertEqual(twins.page_urls("t.example", get=get), ([f"https://t.example{p}" for p in ("/", "/p0", "/p1", "/p2", "/p3")], "sitemap"))
        self.assertEqual(research.llms_txt_draft("t.example", get=get)[1]["source"], "sitemap")
        res = research.audit_site("t.example", get=get)
        with tempfile.TemporaryDirectory() as tmp:
            fixkit.write("t.example", res, tmp, get=get)
            drafted = (Path(tmp) / "robots.txt").read_text(encoding="utf-8")
        self.assertIn("Sitemap: https://t.example/sitemap-index.xml", drafted)
        self.assertNotIn("/sitemap.xml", drafted)
        self.assertEqual(robots.draft("", sitemap="https://t.example/sitemap-index.xml")[0].count("Sitemap:"), 1)

    def test_the_score_counts_the_checks_a_found_sitemap_opens(self):
        without = ready.score(research.audit_site("t.example", get=site(SITE)))
        found = ready.score(research.audit_site("t.example", get=site({**SITE, "/sitemap-index.xml": INDEX})))
        self.assertGreater(found["checks"], without["checks"])


class Key(unittest.TestCase):
    def test_a_stored_key_that_is_not_a_key_never_names_a_file(self):
        get = site(SITE)
        res = research.audit_site("t.example", get=get)
        for bad in ("../../outside", "a/b", "..", "x" * 200, "short", "ok key with spaces", ""):
            with tempfile.TemporaryDirectory() as tmp:
                out = Path(tmp) / "kit"
                made = fixkit.write("t.example", res, out, get=get, key=bad)
                self.assertNotEqual(made["indexnow_key"], bad)
                self.assertRegex(made["indexnow_key"], r"^[0-9a-f]{32}$")
                self.assertTrue((out / f"{made['indexnow_key']}.txt").is_file())
                self.assertEqual(sorted(p.name for p in Path(tmp).iterdir()), ["kit"])      # nothing was written beside the kit

    def test_a_good_key_is_kept(self):
        get = site(SITE)
        res = research.audit_site("t.example", get=get)
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(fixkit.write("t.example", res, tmp, get=get, key="abcdef0123456789")["indexnow_key"], "abcdef0123456789")


if __name__ == "__main__":
    unittest.main()
