"""The site audit judges a site as the large crawlers do: each case here is one the audit used to get wrong."""

import gzip
import io
import unittest
from unittest import mock

try:
    import tidy  # noqa: F401
except ImportError:
    from tests import tidy  # noqa: F401

from marmalade import fix, research, sweep

TEXT = "<p>" + "word " * 200 + "</p>"
HOME = f"<html><head><title>Shop</title></head><body>{TEXT}</body></html>"


def audit(pages, domain="shop.example"):
    """Audit a made-up site: {address: body}, and every other address is a 404."""
    asked = []

    def get(url, **_):
        asked.append(url)
        return (200, pages[url]) if url in pages else (404, "")

    results = research.audit_site(domain, get=get)
    results.asked = asked
    return results


def robots(text, domain="shop.example"):
    return audit({f"https://{domain.rstrip('/')}/": HOME, f"https://{domain.partition('/')[0]}/robots.txt": text}, domain)["robots"]


class RobotsVerdicts(unittest.TestCase):
    def test_a_wildcard_rule_closes_what_it_covers(self):
        self.assertFalse(robots("User-agent: *\nDisallow: /*\n")[0])           # was read as the literal path "/*"

    def test_a_dollar_rule_opens_only_the_home_page(self):
        self.assertTrue(robots("User-agent: *\nDisallow: /\nAllow: /$\n")[0])

    def test_allow_wins_a_tie_in_either_order(self):
        self.assertTrue(robots("User-agent: *\nDisallow: /\nAllow: /\n")[0])   # was: the first line decides

    def test_part_of_a_name_names_no_one(self):
        self.assertTrue(robots("User-agent: Claude\nDisallow: /\n")[0])        # was: matched ClaudeBot and Claude-User

    def test_a_second_group_for_one_bot_counts(self):
        ok, detail = robots("User-agent: OAI-SearchBot\nDisallow: /a\n\nUser-agent: OAI-SearchBot\nDisallow: /\n")
        self.assertEqual((ok, detail), (False, "blocks OAI-SearchBot"))        # was: only the first group was read

    def test_a_byte_order_mark_does_not_hide_the_first_group(self):
        self.assertFalse(robots("\ufeffUser-agent: *\nDisallow: /\n")[0])

    def test_a_folder_site_closed_by_a_wildcard(self):
        self.assertFalse(robots("User-agent: *\nDisallow: /*/tracker/\n", "pages.example/u/tracker")[0])

    def test_every_page_is_held_to_the_same_reading(self):
        robots_txt = "User-agent: *\nDisallow: /*?session=\nDisallow: /*.php$\n"
        urls = ["https://shop.example/a?session=1", "https://shop.example/b.php", "https://shop.example/c"]
        pages = {"https://shop.example/robots.txt": robots_txt, "https://shop.example/": HOME,
                 "https://shop.example/sitemap.xml": "<urlset>" + "".join(f"<url><loc>{u}</loc></url>" for u in urls) + "</urlset>",
                 **{u: HOME for u in urls}}
        found = sweep.sweep("shop.example", get=lambda u: (200, pages[u]) if u in pages else (404, ""))
        self.assertEqual([r["url"] for r in found["pages"] if "robots" in r["findings"]], urls[:2])
    def test_a_draft_that_opens_a_wildcard_path_is_refused(self):
        before = "User-agent: *\nDisallow: /*.pdf$\n"
        after = "User-agent: OAI-SearchBot\nAllow: /\n\n" + before
        self.assertIn("/*.pdf$", fix.robots_problem(before, after))           # was not seen: "*" was read as text


def stub(to, delay=0):
    return (f'<!doctype html><title>Redirecting to: {to}</title><meta http-equiv="refresh" content="{delay};url={to}">'
            f'<meta name="robots" content="noindex"><link rel="canonical" href="{to}"><body><a href="{to}">Go</a></body>')


EN = HOME.replace("<title>Shop</title>", '<title>Shop</title><meta name="description" content="A shop.">'
                  '<script type="application/ld+json">{"@type": "Organization", "name": "Shop"}</script>')


class Forward(unittest.TestCase):
    def test_a_home_page_that_only_forwards_is_judged_where_it_lands(self):
        found = audit({"https://shop.example/": stub("/en/"), "https://shop.example/en/": EN})
        self.assertEqual(found["renders"], (True, "201 words readable without JavaScript, on /en/, where the home page forwards"))
        for key in ("indexable", "snippets", "schema", "identity", "description"):       # was: the stub's noindex and no text
            with self.subTest(key):
                self.assertTrue(found[key][0], found[key])

    def test_the_landing_page_may_name_the_front_address_as_its_own(self):
        canonical = EN.replace("<title>", '<link rel="canonical" href="https://shop.example/"><title>')
        found = audit({"https://shop.example/": stub("/en/"), "https://shop.example/en/": canonical})
        self.assertTrue(found["indexable"][0], found["indexable"])

    def test_noindex_where_it_lands_still_counts(self):
        hidden = EN.replace("<title>", '<meta name="robots" content="noindex"><title>')
        found = audit({"https://shop.example/": stub("/en/"), "https://shop.example/en/": hidden})
        self.assertEqual(found["indexable"], (False, "noindex on the home page"))

    def test_robots_txt_over_the_landing_page_counts(self):
        found = audit({"https://shop.example/": stub("/en/"), "https://shop.example/en/": EN,
                       "https://shop.example/robots.txt": "User-agent: *\nDisallow: /en/\n"})
        self.assertFalse(found["robots"][0])

    def test_a_folder_site_forwards_inside_its_folder(self):
        at = "https://pages.example/tracker/"
        found = audit({at: stub("en/"), at + "en/": EN}, "pages.example/tracker")
        self.assertIn("on /tracker/en/", found["renders"][1])

    def test_what_is_not_followed(self):
        other = {"another site": stub("https://other.example/"), "a slow refresh": stub("/en/", 30),
                 "a reload": '<meta http-equiv="refresh" content="0">', "itself": stub("/"),
                 "a page with its own text": HOME.replace("<title>", '<meta http-equiv="refresh" content="0;url=/en/"><title>')}
        for name, home in other.items():
            with self.subTest(name):
                found = audit({"https://shop.example/": home, "https://shop.example/en/": EN, "https://other.example/": EN})
                self.assertNotIn("https://other.example/", found.asked)
                self.assertNotIn("forwards", found["renders"][1])
        found = audit({"https://pages.example/tracker/": stub("/elsewhere/"), "https://pages.example/elsewhere/": EN},
                      "pages.example/tracker")
        self.assertNotIn("forwards", found["renders"][1])

    def test_one_hop_only(self):
        found = audit({"https://shop.example/": stub("/a/"), "https://shop.example/a/": stub("/b/"), "https://shop.example/b/": EN})
        self.assertNotIn("https://shop.example/b/", found.asked)
        self.assertFalse(found["renders"][0])

    def test_a_forward_to_nothing_leaves_the_home_page_as_it_is(self):
        found = audit({"https://shop.example/": stub("/gone/")})
        self.assertEqual(found["renders"][0], False)
        self.assertNotIn("forwards", found["renders"][1])

    def test_every_page_lists_the_front_address_as_a_redirect(self):
        for listed in (["https://shop.example/", "https://shop.example/en/"], []):
            pages = {"https://shop.example/": stub("/en/"), "https://shop.example/en/": EN}
            if listed:
                pages["https://shop.example/sitemap.xml"] = "<urlset>" + "".join(f"<loc>{u}</loc>" for u in listed) + "</urlset>"
            with self.subTest(listed=bool(listed)):
                found = sweep.sweep("shop.example", get=lambda u, site=pages: (200, site[u]) if u in site else (404, ""))
                front, en = found["pages"][:2]
                self.assertEqual(front["findings"], {"redirect": "goes to https://shop.example/en/"})
                self.assertEqual((en["url"], en["findings"]), ("https://shop.example/en/", {}))
                self.assertGreater(en["own"], 100)


def urlset(n, dated=0):
    return "<urlset>" + "".join(f"<url><loc>https://shop.example/p{i}</loc>{'<lastmod>2026-11-02</lastmod>' if i < dated else ''}</url>"
                                for i in range(n)) + "</urlset>"


def index(*names, date=True):
    stamp = "<lastmod>2026-12-01</lastmod>" if date else ""
    return "<sitemapindex>" + "".join(f"<sitemap><loc>https://shop.example/{n}</loc>{stamp}</sitemap>" for n in names) + "</sitemapindex>"


class Dates(unittest.TestCase):
    def check(self, **files):
        pages = {"https://shop.example/": HOME, **{f"https://shop.example/{k}.xml": v for k, v in files.items()}}
        return audit(pages)

    def test_a_dated_index_over_undated_pages_fails(self):          # was: passed on the dates of the list of sitemaps
        found = self.check(sitemap=index("a.xml"), a=urlset(4))
        self.assertEqual(found["lastmod"], (False, "no entry carries a date in /a.xml, the first sitemap of the index that could be read (4 read)"))

    def test_an_undated_index_over_dated_pages_passes(self):        # was: failed
        found = self.check(sitemap=index("a.xml", date=False), a=urlset(4, 4))
        self.assertEqual(found["lastmod"], (True, "4 of 4 entries carry a date, the newest 2026-11-02 in /a.xml, the first sitemap of "
                                                  "the index that could be read"))

    def test_the_first_that_can_be_read_is_judged_and_read_once(self):
        found = self.check(sitemap=index("gone.xml", "b.xml"), b=urlset(4, 1))
        self.assertIn("1 of 4 entries carry a date in /b.xml", found["lastmod"][1])
        self.assertEqual(found.asked.count("https://shop.example/b.xml"), 1)

    def test_an_index_with_nothing_readable_is_not_judged(self):
        self.assertIsNone(self.check(sitemap=index("gone.xml"))["lastmod"][0])


def served(data, limit=600_000):
    """What the real reader makes of a reply with these bytes."""
    return research._read_until(io.BytesIO(data), limit, 30)


class Gzipped(unittest.TestCase):
    def test_a_gzipped_sitemap_is_read(self):                       # was: garbage, so "not found"
        files = {"https://shop.example/": HOME.encode(), "https://shop.example/robots.txt": b"Sitemap: https://shop.example/s.xml.gz\n",
                 "https://shop.example/s.xml.gz": gzip.compress(urlset(4, 4).encode())}
        found = research.audit_site("shop.example", get=lambda url, **_: (200, served(files[url])) if url in files else (404, ""))
        self.assertEqual(found["sitemap"], (True, "4 URLs listed"))
        self.assertTrue(found["lastmod"][0])

    def test_the_reader_that_fetches_pages_unpacks_it(self):
        reply = io.BytesIO(gzip.compress(b"<urlset></urlset>"))
        reply.status, reply.url, reply.headers = 200, "https://shop.example/s.xml.gz", {}
        with mock.patch.object(research, "_public", lambda url: True), mock.patch.object(research, "_open", lambda req, timeout: reply):
            self.assertEqual(research._get("https://shop.example/s.xml.gz"), (200, "<urlset></urlset>"))

    def test_unpacking_stops_at_the_limit(self):
        bomb = gzip.compress(b"a" * 20_000_000)
        self.assertEqual(served(bomb, 1000), "a" * 1000)
        self.assertEqual(served(gzip.compress(b"a" * 700) * 3, 1000), "a" * 1000)

    def test_parts_damage_and_plain_text(self):
        self.assertEqual(served(gzip.compress(b"one ") + gzip.compress(b"two")), "one two")
        self.assertEqual(served(gzip.compress(b"")*5000 + gzip.compress(b"x")), "")         # empty parts without end are not followed
        self.assertEqual(served(b"\x1f\x8bnot really"), "")
        self.assertTrue("abc".startswith(served(gzip.compress(b"abc")[:-6])))
        self.assertEqual(served("plain é".encode()), "plain é")


if __name__ == "__main__":
    unittest.main()
