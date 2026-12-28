"""robots.txt as crawlers read it: the cases of RFC 9309 and of Google's page about its own reading, restated, and the
shapes real files have."""

import time
import unittest

try:
    import tidy  # noqa: F401
except ImportError:
    from tests import tidy  # noqa: F401

from marmalade import robotstxt

SITE = "https://shop.example"


def may(text, agent, path="/"):
    return robotstxt.parse(text).allowed(agent, SITE + path)


class Groups(unittest.TestCase):
    def test_the_group_that_names_the_bot_beats_the_star_group_wherever_it_stands(self):
        text = "user-agent: googlebot-news\ndisallow: /one\nuser-agent: *\ndisallow: /two\nuser-agent: googlebot\ndisallow: /three\n"
        for agent, closed in (("Googlebot-News", "/one"), ("Googlebot", "/three"), ("GoogleOther", "/two"), ("Otherbot", "/two")):
            with self.subTest(agent):
                self.assertEqual([p for p in ("/one", "/two", "/three") if not may(text, agent, p)], [closed])

    def test_groups_for_one_agent_are_joined_and_the_star_group_is_not_added(self):
        text = "user-agent: googlebot-news\ndisallow: /fish\nuser-agent: *\ndisallow: /carrots\nuser-agent: googlebot-news\ndisallow: /shrimp\n"
        self.assertFalse(may(text, "googlebot-news", "/fish"))
        self.assertFalse(may(text, "googlebot-news", "/shrimp"))
        self.assertTrue(may(text, "googlebot-news", "/carrots"))

    def test_two_star_groups_are_joined_too(self):
        text = "User-agent: *\nDisallow: /a\n\nUser-agent: *\nDisallow: /b\n"
        self.assertEqual([may(text, "GPTBot", p) for p in ("/a", "/b", "/c")], [False, False, True])

    def test_names_compare_without_case(self):
        text = "User-agent: gptbot\nDisallow: /a\nUser-agent: GPTBOT\nDisallow: /b\n"
        self.assertEqual([may(text, "GPTBot", p) for p in ("/a", "/b")], [False, False])

    def test_several_agent_lines_share_one_group(self):
        text = "user-agent: a\ndisallow: /c\nuser-agent: b\ndisallow: /d\nuser-agent: e\nuser-agent: f\ndisallow: /g\nuser-agent: h\n"
        for agent, closed in (("a", ["/c"]), ("b", ["/d"]), ("e", ["/g"]), ("f", ["/g"]), ("h", [])):
            with self.subTest(agent):
                self.assertEqual([p for p in ("/c", "/d", "/g") if not may(text, agent, p)], closed)

    def test_other_lines_and_blank_lines_do_not_end_a_list_of_agents(self):
        for between in ("Sitemap: https://shop.example/s.xml\n", "Crawl-delay: 5\n", "\n\n", "# note\n", "nonsense\n", "Noindex: /x\n"):
            with self.subTest(between):
                text = f"user-agent: a\n{between}user-agent: b\ndisallow: /\n"
                self.assertFalse(may(text, "a"))
                self.assertFalse(may(text, "b"))

    def test_a_blank_line_inside_a_group_does_not_end_it(self):
        self.assertFalse(may("User-agent: GPTBot\n\nDisallow: /\n", "GPTBot"))

    def test_part_of_a_name_is_not_a_match(self):
        for named in ("Claude", "bot", "Search", "SearchBot", "Claude-SearchBot-News"):
            with self.subTest(named):
                self.assertTrue(may(f"User-agent: {named}\nDisallow: /\n", "Claude-SearchBot"))
                self.assertTrue(may(f"User-agent: {named}\nDisallow: /\n", "ClaudeBot"))

    def test_text_after_the_name_is_ignored(self):
        for named in ("GPTBot/1.2", "GPTBot*", "GPTBot (training)"):
            with self.subTest(named):
                self.assertFalse(may(f"User-agent: {named}\nDisallow: /\n", "GPTBot"))

    def test_a_whole_user_agent_string_asks_by_its_first_name(self):
        self.assertFalse(may("User-agent: marmalade\nDisallow: /\n", "marmalade/0.1 site check"))

    def test_no_group_and_rules_before_any_group_mean_no_rules(self):
        self.assertTrue(may("Disallow: /\n", "GPTBot"))
        self.assertTrue(may("User-agent: other\nDisallow: /\n", "GPTBot"))
        self.assertTrue(may("", "GPTBot"))

    def test_a_group_with_no_rules_allows_everything(self):
        self.assertTrue(may("User-agent: *\nDisallow: /\n\nUser-agent: quxbot\n", "quxbot"))


class Rules(unittest.TestCase):
    def test_the_rfc_example(self):
        text = ("User-Agent: *\nDisallow: *.gif$\nDisallow: /example/\nAllow: /publications/\n\n"
                "User-Agent: foobot\nDisallow:/\nAllow:/example/page.html\nAllow:/example/allowed.gif\n\n"
                "User-Agent: barbot\nUser-Agent: bazbot\nDisallow: /example/page.html\n\nUser-Agent: quxbot\n\nEOF\n")
        paths = ("/publications/a.gif", "/example/x", "/a.gif", "/a.gif?x", "/example/page.html", "/example/allowed.gif", "/other")
        for agent, open_ in (("anybot", ["/publications/a.gif", "/a.gif?x", "/other"]),
                             ("foobot", ["/example/page.html", "/example/allowed.gif"]),
                             ("barbot", [p for p in paths if p != "/example/page.html"]),
                             ("bazbot", [p for p in paths if p != "/example/page.html"]),
                             ("quxbot", list(paths))):
            with self.subTest(agent):
                self.assertEqual([p for p in paths if may(text, agent, p)], open_)

    def test_the_longest_rule_wins(self):
        text = "User-Agent: foobot\nAllow: /example/page/\nDisallow: /example/page/disallowed.gif\n"
        self.assertFalse(may(text, "foobot", "/example/page/disallowed.gif"))
        self.assertTrue(may(text, "foobot", "/example/page/other.gif"))

    def test_the_samples_of_precedence(self):
        for allow, disallow, path, expected in (("/p", "/", "/page", True), ("/folder", "/folder", "/folder/page", True),
                                                ("/page", "/*.htm", "/page.htm", False), ("/page", "/*.ph", "/page.php5", True),
                                                ("/$", "/", "/", True), ("/$", "/", "/page.htm", False)):
            for text in (f"User-agent: *\nAllow: {allow}\nDisallow: {disallow}\n", f"User-agent: *\nDisallow: {disallow}\nAllow: {allow}\n"):
                with self.subTest(allow=allow, disallow=disallow, path=path, text=text):
                    self.assertEqual(may(text, "bot", path), expected)

    def test_the_samples_of_path_matching(self):
        fish = ["/fish", "/fish.html", "/fish/salmon.html", "/fishheads", "/fishheads/yummy.html", "/fish.php?id=anything"]
        not_fish = ["/Fish.asp", "/catfish", "/?id=fish", "/desert/fish"]
        for pattern, hit, miss in (
                ("/", ["/", "/a/b"], []), ("/*", ["/", "/a/b"], []), ("/$", ["/"], ["/a"]),
                ("/fish", fish, not_fish), ("/fish*", fish, not_fish),
                ("/fish/", ["/fish/", "/fish/?id=anything", "/fish/salmon.htm"], ["/fish", "/fish.html", "/animals/fish/", "/Fish/Salmon.asp"]),
                ("/*.php", ["/index.php", "/filename.php", "/folder/filename.php", "/folder/filename.php?parameters",
                            "/folder/any.php.file.html", "/filename.php/"], ["/", "/windows.PHP"]),
                ("/*.php$", ["/filename.php", "/folder/filename.php"],
                 ["/filename.php?parameters", "/filename.php/", "/filename.php5", "/windows.PHP"]),
                ("/fish*.php", ["/fish.php", "/fishheads/catfish.php?parameters"], ["/Fish.PHP"])):
            text = f"User-agent: *\nDisallow: {pattern}\n"
            for path in hit + miss:
                with self.subTest(pattern=pattern, path=path):
                    self.assertEqual(may(text, "bot", path), path in miss)

    def test_empty_rules_say_nothing(self):
        self.assertTrue(may("User-agent: *\nDisallow:\n", "bot"))
        self.assertFalse(may("User-agent: *\nDisallow:\nDisallow: /\n", "bot"))
        self.assertFalse(may("User-agent: *\nAllow:\nDisallow: /\n", "bot"))

    def test_an_empty_rule_still_ends_the_list_of_agents(self):
        text = "User-agent: a\nDisallow:\nUser-agent: b\nDisallow: /\n"
        self.assertTrue(may(text, "a"))
        self.assertFalse(may(text, "b"))

    def test_encoded_and_plain_forms_compare_equal(self):
        for rule, path in (("/foo/bar/ツ", "/foo/bar/%E3%83%84"), ("/foo/bar/%E3%83%84", "/foo/bar/ツ"),
                           ("/foo/bar/%e3%83%84", "/foo/bar/%E3%83%84"), ("/foo/bar/%62%61%7A", "/foo/bar/baz"),
                           ("/foo/bar/baz", "/foo/bar/%62%61%7A"), ("/foo/bar?baz=quz", "/foo/bar?baz=quz"),
                           ("/a%3cb", "/a<b"), ("/a b", "/a%20b")):
            with self.subTest(rule=rule, path=path):
                self.assertFalse(may(f"User-agent: *\nDisallow: {rule}\n", "bot", path))

    def test_a_reserved_character_and_its_encoding_stay_apart(self):
        self.assertTrue(may("User-agent: *\nDisallow: /a%2Fb\n", "bot", "/a/b"))
        self.assertFalse(may("User-agent: *\nDisallow: /a%2fb\n", "bot", "/a%2Fb"))

    def test_an_encoded_star_or_dollar_means_the_character(self):
        self.assertFalse(may("User-agent: *\nDisallow: /path/file-with-a-%2A.html\n", "bot", "/path/file-with-a-*.html"))
        self.assertTrue(may("User-agent: *\nDisallow: /path/file-with-a-%2A.html\n", "bot", "/path/file-with-a-b.html"))
        self.assertFalse(may("User-agent: *\nDisallow: /path/foo-%24\n", "bot", "/path/foo-$"))
        self.assertFalse(may("User-agent: *\nDisallow: /a$b\n", "bot", "/a$b"))

    def test_robots_txt_itself_is_always_open(self):
        self.assertTrue(may("User-agent: *\nDisallow: /\n", "bot", "/robots.txt"))

    def test_an_address_without_a_path_is_the_home_page_and_a_fragment_is_dropped(self):
        rules = robotstxt.parse("User-agent: *\nDisallow: /$\n")
        for url in ("https://shop.example", "https://shop.example/#top", "/"):
            with self.subTest(url):
                self.assertFalse(rules.allowed("bot", url))
        self.assertTrue(rules.allowed("bot", "https://shop.example?q=1"))

    def test_real_shapes(self):
        opened = "User-agent: *\nDisallow: /\n\nUser-agent: OAI-SearchBot\nAllow: /\n"
        self.assertTrue(may(opened, "OAI-SearchBot"))
        self.assertFalse(may(opened, "Claude-User"))
        self.assertFalse(may("User-agent: *\nDisallow: /*\n", "bot", "/a"))
        self.assertFalse(may("User-agent: *\nDisallow: /*\n", "bot"))
        only_home = "User-agent: *\nDisallow: /\nAllow: /$\n"
        self.assertTrue(may(only_home, "bot"))
        self.assertFalse(may(only_home, "bot", "/a"))
        session = "User-agent: *\nDisallow: /*?session=\nDisallow: /*.pdf$\n"
        self.assertEqual([may(session, "bot", p) for p in ("/a?session=1", "/a?page=1", "/b.pdf", "/b.pdf?x")], [False, True, False, True])


class Files(unittest.TestCase):
    def test_byte_order_mark_line_ends_comments_case_and_spaces(self):
        for text in ("\ufeffUser-agent: *\nDisallow: /\n", "User-agent: *\r\nDisallow: /\r\n", "User-agent: *\rDisallow: /\r",
                     "  USER-AGENT :  * # all\n\tdisallow\t: / # shut\n"):
            with self.subTest(text):
                self.assertFalse(may(text, "GPTBot"))

    def test_an_html_page_gives_only_what_reads_as_rules(self):
        self.assertTrue(may("<html><body>Disallow: /</body></html>", "bot"))

    def test_only_the_first_500_kibibytes_are_read(self):
        padding = "# " + "x" * 98 + "\n"
        head = "User-agent: *\nDisallow: /a\n"
        text = head + padding * (robotstxt.LIMIT // len(padding)) + "Disallow: /b\n"
        self.assertFalse(may(text, "bot", "/a"))
        self.assertTrue(may(text, "bot", "/b"))

    def test_a_line_cut_by_the_limit_is_dropped_rather_than_read_short(self):
        head = "User-agent: *\n"
        rule = "Disallow: /private-and-long\n"
        fill = robotstxt.LIMIT - len(head) - len("Disallow: /") - 1        # the cut falls right after the "/"
        text = head + "#" * fill + "\n" + rule
        self.assertTrue(may(text, "bot", "/"))

    def test_the_rule_that_decided_can_be_named(self):
        rules = robotstxt.parse("User-agent: *\nDisallow: /\nAllow: /open\n")
        self.assertEqual(str(rules.rule("bot", SITE + "/x")), "Disallow: / (line 2, in the group for *)")
        self.assertEqual(str(rules.rule("bot", SITE + "/open")), "Allow: /open (line 3, in the group for *)")
        self.assertIsNone(robotstxt.parse("User-agent: *\n").rule("bot", SITE + "/"))

    def test_a_hostile_file_stays_quick(self):
        stars = "User-agent: *\n" + "Disallow: /" + "*" * 100_000 + "z\n" + "Disallow: /" + "*a" * 100_000 + "$\n"
        many = stars + "Disallow: /*a*a*a*a*a*a*a*a*a*a*a*a*b\n" * 5_000
        began = time.monotonic()
        rules = robotstxt.parse(many)
        for n in range(200):
            rules.allowed("bot", f"{SITE}/{'a' * 2_000}/{n}")
        self.assertLess(time.monotonic() - began, 20)


if __name__ == "__main__":
    unittest.main()
