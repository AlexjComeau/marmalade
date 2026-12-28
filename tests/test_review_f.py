"""The review of the audit's accuracy rules: each case here is a verdict it got wrong, or a rule no test held."""

import gzip
import io
import time
import tracemalloc
import unittest
from unittest import mock

try:
    import tidy  # noqa: F401
except ImportError:
    from tests import tidy  # noqa: F401

from marmalade import identity, ready, research, robotstxt, sweep

B = "https://s.example"
WORDS = "<p>" + "word " * 200 + "</p>"
HOME = f"<html><head><title>Shop</title></head><body>{WORDS}</body></html>"
NOINDEX = '<meta name="robots" content="noindex">'
ORG = '<script type="application/ld+json">{"@type": "Organization", "name": "Shop"}</script>'
ROBOTS = B + "/robots.txt"


def site(pages):
    """A stand-in `get` over {address: body or (status, body)}; every other address is a 404."""
    asked = []

    def get(url, **_):
        asked.append(url)
        got = pages.get(url, (404, ""))
        return got if isinstance(got, tuple) else (200, got)

    get.asked = asked
    return get


def audit(pages, domain="s.example", **kw):
    get = site(pages)
    results = research.audit_site(domain, get=get, **kw)
    results.asked = get.asked
    return results


def urlset(*paths, dated=False):
    date = "<lastmod><![CDATA[2026-12-01T00:00:00+00:00]]></lastmod>" if dated else ""
    return "<urlset>" + "".join(f"<url><loc><![CDATA[{B}{p}]]></loc>{date}</url>" for p in paths) + "</urlset>"


def index(*urls):
    return "<sitemapindex>" + "".join(f"<sitemap><loc>{u}</loc></sitemap>" for u in urls) + "</sitemapindex>"


class CdataDates(unittest.TestCase):                    # must fix 1
    def test_a_date_in_cdata_is_a_date(self):
        ok, detail = audit({B + "/": HOME, B + "/sitemap.xml": urlset("/a", "/b", dated=True)})["lastmod"]
        self.assertEqual((ok, detail), (True, "2 of 2 entries carry a date, the newest 2026-12-01"))

    def test_an_index_in_cdata_is_followed(self):
        found = audit({B + "/": HOME, B + "/sitemap.xml": index(f"<![CDATA[{B}/p.xml]]>"), B + "/p.xml": urlset("/a", dated=True)})
        self.assertTrue(found["lastmod"][0], found["lastmod"])

    def test_the_sweep_reads_the_same_wrapping(self):
        found = sweep.sweep("s.example", get=site({B + "/": HOME, B + "/sitemap.xml": urlset("/a b", "/c"), B + "/a%20b": HOME, B + "/c": HOME}))
        self.assertEqual(found["listed"], 2, found)

    def test_wrappers_that_never_close_cost_nothing(self):
        body = "<![CDATA[" * 60_000
        started = time.monotonic()
        self.assertEqual(research._plain_xml(body), body)
        self.assertEqual(research._plain_xml("<![CDATA[ a ]]>b<![CDATA[c"), "ab<![CDATA[c")
        self.assertLess(time.monotonic() - started, 2)


class NamedSitemaps(unittest.TestCase):                 # must fix 2 and should fix 8
    def pages(self, *named, **extra):
        return {B + "/": HOME, ROBOTS: "User-agent: *\n" + "".join(f"Sitemap: {B}/{n}\n" for n in named),
                **{f"{B}/{k}.xml": v for k, v in extra.items()}}

    def test_the_next_named_one_is_tried_past_an_empty_one(self):
        found = audit(self.pages("news.xml", "gone.xml", "all.xml", news="<urlset></urlset>", all=urlset("/a")))
        self.assertEqual(found["sitemap"], (True, "1 URL listed, at /all.xml"))
        self.assertEqual(found.found["sitemap"], B + "/all.xml")

    def test_the_first_is_used_when_it_has_entries(self):
        found = audit(self.pages("a.xml", "b.xml", a=urlset("/a"), b=urlset("/b")))
        self.assertEqual(found["sitemap"], (True, "1 URL listed, at /a.xml"))
        self.assertNotIn(B + "/b.xml", found.asked)

    def test_at_most_five_are_asked(self):
        found = audit(self.pages(*(f"{i}.xml" for i in range(8))))
        self.assertEqual([u for u in found.asked if u.endswith(".xml")], [f"{B}/{i}.xml" for i in range(5)])
        self.assertEqual(found["sitemap"], (False, "not found"))

    def test_a_refusal_among_them_is_not_called_missing(self):
        found = audit({**self.pages("a.xml", "b.xml"), B + "/b.xml": (503, "")})
        self.assertIsNone(found["sitemap"][0], found["sitemap"])
        self.assertIn("503", found["sitemap"][1])

    def test_a_later_one_counts_only_when_it_is_a_sitemap(self):
        found = audit(self.pages("a.xml", "b.xml", a="<urlset></urlset>", b="<html><body>Home</body></html>"))
        self.assertEqual(found["sitemap"], (False, "not found"))
        self.assertEqual(found.found["sitemap"], "")

    def test_every_spelling_of_the_line_is_read_by_the_audit_and_the_score(self):
        for text in ("  Sitemap: %s/a.xml", "Sitemap : %s/a.xml", "\ufeffSitemap: %s/a.xml", "User-agent: *\rSitemap: %s/a.xml\r"):
            with self.subTest(text):
                found = audit({B + "/": HOME, ROBOTS: text % B, B + "/a.xml": urlset("/a")})
                self.assertTrue(found["sitemap"][0], found["sitemap"])
                self.assertEqual(found["sitemap_named"], (True, "robots.txt names the sitemap"))
                swept = sweep.sweep("s.example", get=site({B + "/": HOME, ROBOTS: text % B, B + "/a.xml": urlset("/z"), B + "/z": HOME}))
                self.assertEqual(swept["listed"], 1, swept)

    def test_many_blank_lines_do_not_stall_the_readers_of_robots_txt(self):
        started = time.monotonic()
        audit({B + "/": HOME, ROBOTS: "User-agent: *\n" + "\n" * 400_000, B + "/sitemap.xml": urlset("/a")})
        self.assertLess(time.monotonic() - started, 5)


class Memory(unittest.TestCase):                        # must fix 3
    """A file of the largest size read: parsing and asking cost what the file holds, not names times rules."""

    def cost(self, text):
        tracemalloc.start()
        try:
            started = time.monotonic()
            rules = robotstxt.parse(text)
            for name in research.AI_BOTS + ("a", "nobody"):
                rules.allowed(name, B + "/x/y")
            return time.monotonic() - started, tracemalloc.get_traced_memory()[1]
        finally:
            tracemalloc.stop()

    def full(self, block):
        out, n, size = [], 0, 0
        while size < robotstxt.LIMIT:
            out.append(block(n))
            size += len(out[-1])
            n += 1
        return "".join(out)[:robotstxt.LIMIT]

    def check(self, text):
        self.assertGreater(len(text), robotstxt.LIMIT - 100)
        seconds, peak = self.cost(text)
        self.assertLess(peak, 80_000_000)
        self.assertLess(seconds, 30)

    def test_many_groups_of_many_agents(self):
        import itertools
        import string
        names = ["".join(c) for c in itertools.islice(itertools.product(string.ascii_lowercase, repeat=3), 200)]
        self.check(self.full(lambda n: "".join(f"User-agent:{a}\n" for a in names) + "Disallow:/\n" * 200))

    def test_many_rules_in_one_group(self):
        self.check("User-agent:*\n" + self.full(lambda n: "Allow:/\n"))

    def test_one_name_repeated_before_many_rules(self):
        self.check("User-agent:a\n" * 20_000 + "Disallow:/\n" * 20_000 + self.full(lambda n: "#\n")[:100_000])

    def test_the_deciding_line_still_names_the_group_asked_about(self):
        rules = robotstxt.parse("User-agent: a\nUser-agent: GPTBot\nDisallow: /\n")
        self.assertEqual(str(rules.rule("GPTBot", B + "/")), "Disallow: / (line 3, in the group for gptbot)")
        self.assertEqual(rules.rule("a", B + "/").group, "a")

    def test_groups_of_one_name_are_still_weighed_together(self):
        rules = robotstxt.parse("User-agent: a\nDisallow: /x\n\nUser-agent: a\nUser-agent: b\nAllow: /x/y\n\nUser-agent: a\nDisallow: /x/y\n")
        self.assertTrue(rules.allowed("a", B + "/x/y"))       # Allow wins the tie across groups
        self.assertFalse(rules.allowed("a", B + "/x/z"))
        self.assertTrue(rules.allowed("b", B + "/x/z"))


class Comments(unittest.TestCase):                      # must fix 4
    def test_a_commented_noindex_is_not_there(self):
        for page in (f"<head><!-- {NOINDEX} --></head>", f"<head><!--[if IE]>{NOINDEX}<![endif]--></head>", f"<body><!--\n{NOINDEX}\n--!></body>",
                     f"<head><!-- <body> {NOINDEX} --></head>"):
            with self.subTest(page):
                self.assertEqual(research._noindex(page, {}), "")

    def test_a_real_one_beside_a_comment_still_counts(self):
        for page in (f"<head><!-- a -->{NOINDEX}</head>", f"<head><!-->{NOINDEX}</head>", f"<head><!--->{NOINDEX}</head>",
                     f'<head><script>var a = "<!--";</script>{NOINDEX}</head>', f'<head><meta content="<!--">{NOINDEX}</head>',
                     f"<head><style>/* <!-- */</style>{NOINDEX}</head>", f"<!DOCTYPE html><head><?xml ?><title><!--</title>{NOINDEX}</head>",
                     f"<head><!--[if !IE]><!-->{NOINDEX}<!--<![endif]--></head>", f"<head><!-- <script> -->{NOINDEX}</head>", f"<head><!-- a --!>{NOINDEX}</head>"):
            with self.subTest(page):
                self.assertEqual(research._noindex(page, {}), "meta")

    def test_a_comment_that_never_closes_takes_the_rest_as_a_browser_does(self):
        self.assertEqual(research._noindex(f"<head>{NOINDEX}<!-- left open", {}), "meta")
        self.assertEqual(research._noindex(f"<head><!-- left open {NOINDEX}</head>", {}), "")

    def test_commented_refresh_canonical_and_quoting_limit(self):
        ie = '<head><!--[if lt IE 9]><meta http-equiv="refresh" content="0; url=/ie.html"><![endif]--></head><body><div id=root></div></body>'
        self.assertEqual(research._forwards_to(ie, B + "/", B), "")
        self.assertEqual(research._canonical_href(B + "/", f'<head><!-- <link rel="canonical" href="{B}/old"> --></head>'), "")
        self.assertTrue(ready._snippets({B + "/": ('<head><!-- <meta name="robots" content="nosnippet"> --></head>', {})})[0])

    def test_a_canonical_in_the_body_is_not_read(self):
        self.assertEqual(research._canonical_href(B + "/", f'<head></head><body><link rel="canonical" href="{B}/a"></body>'), "")

    def test_commented_structured_data_and_links_are_not_on_the_page(self):
        found = audit({B + "/": HOME.replace("</head>", f"<!-- {ORG} --></head>")})
        self.assertFalse(found["schema"][0], found["schema"])
        self.assertFalse(found["identity"][0], found["identity"])
        self.assertEqual(identity.profiles_on('<footer><!-- <a href="https://github.com/shop">code</a> --></footer>', B), [])

    def test_commented_text_is_not_read(self):
        self.assertEqual(research._visible_words("<body>one <!-- <p>two three</p> --> four</body>"), 2)
        self.assertEqual(research._blocks("<body><p>one</p><!-- <p>two</p> --></body>"), ["one"])

    def test_the_reading_stays_quick_on_a_hostile_page(self):
        for page in ("<!--" * 100_000, "<!---->" * 100_000, "<a " * 100_000, '<a b="' * 50_000, "<a" + " =" * 200_000, "<script>" * 50_000,
                     "<a " + '="x" ' * 100_000, "</" * 200_000, "<!x" * 100_000, '<a x=">"' * 60_000):
            started = time.monotonic()
            research._noindex(page, {})
            research._uncomment(page)
            self.assertLess(time.monotonic() - started, 3, page[:10])


class TrainingBotHeader(unittest.TestCase):             # should fix 5
    def test_a_line_for_a_training_bot_is_the_owners_choice(self):
        for bot in ("gptbot", "ccbot", "claudebot", "google-extended"):
            with self.subTest(bot):
                self.assertTrue(ready._indexable({B + "/": ("<head></head>", {"x-robots-tag": f"{bot}: noindex, nosnippet"})})[0])
                self.assertTrue(ready._snippets({B + "/": ("<head></head>", {"x-robots-tag": f"{bot}: nosnippet"})})[0])

    def test_a_line_for_a_bot_that_answers_still_counts(self):
        for bot in ("googlebot", "bingbot", "oai-searchbot", "claude-searchbot", "perplexitybot", "chatgpt-user"):
            with self.subTest(bot):
                self.assertEqual(research._noindex("", {"x-robots-tag": f"{bot}: noindex"}), "header")


def real(pages, cut=(), how="time"):
    """The audit with the page reader replaced, as the real one reports a page: `cut` names those that stopped early."""
    def fake(url, timeout=20, local=False, ua=None, limit=600_000, into=None):
        got = pages.get(url, (404, ""))
        if into is not None and url in cut:
            into[":cut"] = how
        return got if isinstance(got, tuple) else (200, got)
    with mock.patch.object(research, "_get", fake):
        return research.audit_site("s.example", get=fake, as_bot=lambda u, ua: fake(u))


STUB = '<head><meta http-equiv="refresh" content="0;url={}"></head>'


class Forwarded(unittest.TestCase):                     # should fix 6, breakage 3, small
    def test_a_target_that_did_not_arrive_in_time_is_not_judged(self):
        found = real({B + "/": STUB.format("/en/"), B + "/en/": "<body>" + "word " * 60}, cut=[B + "/en/"])
        self.assertEqual(found["renders"], (None, "could not check: the page the home page forwards to did not arrive in full in time"))

    def test_a_damaged_gzip_home_page_is_not_judged(self):
        found = real({B + "/": "<body>" + "word " * 60}, cut=[B + "/"], how="damaged")
        self.assertIsNone(found["renders"][0], found["renders"])

    def test_a_slow_stub_does_not_excuse_a_target_that_arrived(self):
        found = real({B + "/": STUB.format("/en/"), B + "/en/": "<body>" + "word " * 60}, cut=[B + "/"])
        self.assertFalse(found["renders"][0], found["renders"])

    def test_a_challenge_page_is_not_followed_to(self):
        found = audit({B + "/": STUB.format("/en/"), B + "/en/": "<title>Just a moment...</title>" + WORDS})
        self.assertEqual(found["renders"], (False, "0 words readable without JavaScript"))

    def test_a_target_that_lands_on_another_site_is_not_followed_to(self):
        def fake(url, timeout=20, local=False, ua=None, limit=600_000, into=None):
            if url == B + "/en/":
                into[":url"] = "https://other.example/en/"
            return (200, STUB.format("/en/") if url == B + "/" else HOME) if url in (B + "/", B + "/en/") else (404, "")
        with mock.patch.object(research, "_get", fake):
            self.assertEqual(research._read_forward(STUB.format("/en/"), B + "/", B, fake)[:2], ("", ""))

    def test_a_space_separates_the_delay_as_well(self):
        self.assertEqual(research._forwards_to(STUB.replace(";", " ").format("/en/"), B + "/", B), B + "/en/")
        self.assertEqual(research._forwards_to('<head><meta http-equiv="refresh" content="30"></head>', B + "/", B), "")


class Refused(unittest.TestCase):                       # should fix 7
    def run_(self, first, as_answer):
        asked = []

        def as_bot(url, ua):
            asked.append((url, ua))
            return as_answer if url == ROBOTS else (200, HOME)
        found = audit({B + "/": HOME, ROBOTS: first, B + "/sitemap.xml": urlset("/a")}, as_bot=as_bot)
        return found["robots"], [ua for url, ua in asked if url == ROBOTS], found

    def test_an_answer_bot_that_gets_the_file_has_its_rules_read(self):
        verdict, asked, found = self.run_((403, ""), (200, f"User-agent: *\nDisallow: /\nSitemap: {B}/sitemap.xml\n"))
        self.assertEqual(verdict[0], False, verdict)
        self.assertEqual(asked, [research.BOT_UAS["OAI-SearchBot"]])
        self.assertTrue(found["sitemap_named"][0])

    def test_a_4xx_means_no_rules(self):
        for first, then in ((403, 403), (401, 401), (403, 404), (429, 403), (500, 400)):
            with self.subTest((first, then)):
                verdict = self.run_((first, ""), (then, ""))[0]
                self.assertEqual(verdict, (True, f"robots.txt answers {then}, and crawlers read that as no rules"))

    def test_anything_else_could_not_be_checked(self):
        for status in (0, 429, 500, 503):
            with self.subTest(status):
                verdict = self.run_((403, ""), (status, ""))[0]
                self.assertEqual(verdict, (None, f"could not check: robots.txt answered {status or 'nothing'}; crawlers read a robots.txt "
                                                 "that keeps failing with a server error as \"keep out\""))

    def test_200_404_and_410_are_not_asked_again(self):
        for status in (200, 404, 410):
            with self.subTest(status):
                self.assertEqual(self.run_((status, ""), (500, ""))[1], [])

    def test_a_stand_in_with_no_bot_reader_is_as_before(self):
        self.assertEqual(audit({B + "/": HOME, ROBOTS: (403, "")})["robots"], (None, "could not check: robots.txt answered 403"))

    def test_the_sweep_follows(self):
        pages = {B + "/": HOME, ROBOTS: (403, ""), B + "/sitemap.xml": urlset("/a"), B + "/a": HOME}
        for then, said, shut in (((200, "User-agent: *\nDisallow: /a\n"), False, 1), ((403, ""), False, 0), ((503, ""), True, 0)):
            reads = site(pages)
            readers = (lambda u, reads=reads: (*reads(u), {}), reads, lambda u, ua, then=then: then)
            with self.subTest(then), mock.patch.object(sweep, "_readers", lambda get, readers=readers: readers):
                found = sweep.sweep("s.example")
                self.assertEqual(any("robots.txt answered" in n for n in found["notes"]), said, found["notes"])
                self.assertEqual(sum("robots" in r["findings"] for r in found["pages"]), shut)


class HtmlRobots(unittest.TestCase):                    # small
    def test_rules_in_a_file_that_opens_like_a_page_count(self):
        self.assertFalse(audit({B + "/": HOME, ROBOTS: "<!-- ours -->\nUser-agent: *\nDisallow: /\n"})["robots"][0])

    def test_a_page_with_no_rules_is_still_no_file(self):
        self.assertEqual(audit({B + "/": HOME, ROBOTS: HOME})["robots"], (True, "no robots.txt, nothing blocked"))


class SweptDamaged(unittest.TestCase):
    def test_a_damaged_page_is_not_called_too_large(self):
        row, _ = sweep._judge(B + "/", None, lambda u: (200, "<body>a</body>", {":cut": "damaged"}), lambda u: True, None)
        self.assertEqual(row["not_judged"], "it arrived damaged")


class Canonical(unittest.TestCase):                     # should fix 9
    def test_naming_the_address_asked_for_is_naming_itself(self):
        h = f'<head><link rel="canonical" href="{B}"></head>'
        self.assertTrue(ready._indexable({B + "/": (h, {":url": B + "/international"})})[0])

    def test_naming_where_it_landed_still_is_too(self):
        h = '<head><link rel="canonical" href="./"></head>'
        self.assertTrue(ready._indexable({B + "/a": (h, {":url": B + "/b/"})})[0])

    def test_another_page_is_still_another(self):
        h = f'<head><link rel="canonical" href="{B}/other"></head>'
        self.assertFalse(ready._indexable({B + "/": (h, {":url": B + "/international"})})[0])


class BodyMeta(unittest.TestCase):                      # should fix 10
    def test_noindex_and_nosnippet_in_the_body_count(self):
        self.assertEqual(research._noindex(f"<head></head><body>{NOINDEX}</body>", {}), "meta")
        self.assertFalse(ready._snippets({B + "/": ('<body><meta name="robots" content="nosnippet"></body>', {})})[0])

    def test_one_that_is_only_written_out_does_not(self):
        for inside in (f"<script>x='{NOINDEX}'</script>", f"<template>{NOINDEX}</template>", f"<noscript>{NOINDEX}</noscript>",
                       f"<textarea>{NOINDEX}</textarea>", f"<div data-code='{NOINDEX}'></div>", f"<!-- {NOINDEX} -->",
                       "&lt;meta name=robots content=noindex&gt;"):
            with self.subTest(inside):
                self.assertEqual(research._noindex(f"<head></head><body>{inside}</body>", {}), "")

    def test_a_greater_than_sign_in_a_value_does_not_cut_the_tag(self):
        self.assertEqual(research._noindex('<head><meta data-a="x > y" name="robots" content="noindex"></head>', {}), "meta")


class OtherHost(unittest.TestCase):                     # should fix 11
    def test_sitemaps_that_were_not_asked_are_not_called_unreadable(self):
        found = audit({B + "/": HOME, B + "/sitemap.xml": index("https://cdn.example/a.xml")})
        self.assertEqual(found["lastmod"], (None, "could not check: the sitemaps in the index are on another host"))
        self.assertEqual(found["thin"], (None, "could not check: the sitemaps in the index are on another host"))
        self.assertNotIn("https://cdn.example/a.xml", found.asked)

    def test_one_that_was_asked_and_failed_is(self):
        found = audit({B + "/": HOME, B + "/sitemap.xml": index("https://cdn.example/a.xml", B + "/b.xml")})
        self.assertEqual(found["lastmod"][1], "could not check: none of the sitemaps in the index could be read")


class Breakages(unittest.TestCase):                     # should fix 12: rules that no test held
    def test_the_end_of_a_rule_is_not_counted_twice(self):
        self.assertFalse(robotstxt.covers("/a*a$", B + "/a"))
        self.assertTrue(robotstxt.covers("/a*a$", B + "/aa"))

    def test_a_star_followed_by_words_is_the_group_for_everyone(self):
        self.assertFalse(robotstxt.parse("User-agent: * everyone\nDisallow: /\n").allowed("GPTBot", B + "/"))
        self.assertEqual(robotstxt.token("*bot"), "")

    def test_only_ref_itself_is_tracking(self):
        self.assertFalse(research._same_page(B + "/p?refid=5", B + "/p?refid=6"))
        self.assertTrue(research._same_page(B + "/p?ref=x", B + "/p?ref=y"))

    def test_a_folder_site_is_asked_about_its_folder(self):
        found = audit({B + "/t/": HOME, ROBOTS: "User-agent: *\nDisallow: /\nAllow: /$\n"}, "s.example/t")
        self.assertFalse(found["robots"][0], found["robots"])
        found = audit({B + "/t/": STUB.format("/t/en/"), B + "/t/en/": HOME, ROBOTS: "User-agent: *\nDisallow: /t/$\n"}, "s.example/t")
        self.assertFalse(found["robots"][0], found["robots"])                  # the folder itself is closed, what it forwards to is not

    def test_a_nested_index_does_not_stand_for_the_dates(self):
        nested = index(B + "/x.xml")
        found = audit({B + "/": HOME, B + "/sitemap.xml": index(B + "/inner.xml", B + "/pages.xml"), B + "/inner.xml": nested,
                       B + "/pages.xml": urlset("/a", dated=True)})
        self.assertEqual(found["lastmod"], (True, "1 of 1 entries carry a date, the newest 2026-12-01 in /pages.xml, "
                                                  "the first sitemap of the index that could be read"))

    def test_thai_consonants_and_leading_vowels_are_letters(self):
        self.assertEqual(research.count_words("\u0e01" * 40), 20)
        self.assertEqual(research.count_words("\u0e40" * 40), 20)

    def test_other_letters_without_spaces(self):
        for letter in ("\u0e81", "\u1000", "\u1780", "\u30a2", "\u3042", "\uac00"):
            with self.subTest(hex(ord(letter))):
                self.assertEqual(research.count_words(letter * 40), 1 if letter == "\uac00" else 20)


class Counting(unittest.TestCase):                      # small
    def test_one_chinese_letter_does_not_change_how_the_rest_is_counted(self):
        self.assertEqual(research.count_words("Home | Docs \u00b7 Blog \u4e2d\u6587"), research.count_words("Home | Docs \u00b7 Blog") + 1)

    def test_punctuation_stuck_to_those_letters_is_no_word(self):
        self.assertEqual(research.count_words("\u4e2d\u6587\u3002\u4e2d\u6587\uff01 GPT\u7248"), 4)


class CutGzip(unittest.TestCase):                       # small
    def test_a_gzip_that_stops_short_is_marked_cut(self):
        whole = gzip.compress(("word " * 5000).encode())
        for data, cut in ((whole, None), (whole[:len(whole) // 2], "damaged"), (whole + whole, None)):
            with self.subTest(len(data)):
                into = {}
                research._read_until(io.BytesIO(data), 600_000, 5, into)
                self.assertEqual(into.get(":cut"), cut)


if __name__ == "__main__":
    unittest.main()
