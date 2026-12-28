"""The corrected robots.txt: who it lets in, and what it leaves alone."""

import unittest

try:
    import tidy  # noqa: F401
except ImportError:
    from tests import tidy  # noqa: F401

from marmalade import robots, robotstxt
from marmalade.research import AI_BOTS, TRAINING_BOTS

SHARED = "User-agent: GPTBot\nUser-agent: OAI-SearchBot\nDisallow: /\n"
FIXTURES = {
    "star": "User-agent: *\nDisallow: /\n",
    "own": "User-agent: OAI-SearchBot\nDisallow: /\nDisallow: /drafts\n\nUser-agent: *\nDisallow: /admin\n",
    "shared": SHARED,
    "paths": "User-agent: *\nDisallow: /\nDisallow: /private\nAllow: /private/press\n",
    "admin": "User-agent: *\nDisallow: /admin\n",
    "allow_first": "User-agent: *\nAllow: /\nDisallow: /\n",
    "disallow_first": "User-agent: *\nDisallow: /\nAllow: /\n",
    "wildcards": "User-agent: *\nDisallow: /\nDisallow: /*.pdf$\nDisallow: /search*q=\n",
    "comments": "# Shop rules\n\n# everyone\nUser-agent: *   # all\nDisallow: /   # closed\n\n# end\n",
    "crlf": "User-agent: ClaudeBot\r\nUser-agent: Claude-User\r\nDisallow: /\r\n",
    "bom": "\ufeffUser-agent: *\nDisallow: /\n",
    "case": "USER-AGENT: chatgpt-user\nDISALLOW: /\n",
    "empty": "",
    "partial": "User-agent: Claude\nDisallow: /\n",
    "shadowed": "User-agent: bot\nDisallow: /\n\nUser-agent: OAI-SearchBot\nAllow: /\n",
    "gap": "User-agent: GPTBot\n\nDisallow: /\n",
    "with_star": "User-agent: *\nUser-agent: ChatGPT-User\nDisallow: /\n",
    "gap_star": "User-agent: *\nDisallow: /\n\nUser-agent: OAI-SearchBot\n\nDisallow: /x\n",
    "gap_inside": "User-agent: ClaudeBot\nDisallow: /\n\nDisallow: /a\n\nUser-agent: *\nDisallow: /\n",
    "behind_partial": "User-agent: bot\nDisallow: /\nUser-agent: OAI-SearchBot\nDisallow: /\n",
    "two_groups": "User-agent: Claude-User\nDisallow: /a\n\nUser-agent: Claude-User\nDisallow: /\n",
    "no_newline": "User-agent: OAI-SearchBot\nDisallow: /",
    "comment_only": "# nothing here yet\n",
}


def may(robots_txt: str, bot: str, path: str = "/") -> bool:
    return robotstxt.parse(robots_txt).allowed(bot, "https://shop.example" + path)


class Draft(unittest.TestCase):
    def test_every_fixture_ends_open_to_answer_bots_and_stays_put(self):
        for name, before in FIXTURES.items():
            for training in ("keep", "block", "allow"):
                with self.subTest(name, training=training):
                    after, _ = robots.draft(before, training)
                    shut = robots.blocked(after)
                    self.assertFalse(set(shut) & set(robots.ANSWER_BOTS))
                    if training == "block":
                        self.assertLessEqual(TRAINING_BOTS, set(shut))
                    elif training == "allow":
                        self.assertEqual(shut, [])
                    self.assertEqual(robots.draft(after, training), (after, []))

    def test_who_each_shape_shuts_out(self):
        claude = ["ClaudeBot", "Claude-User"]
        everyone = list(AI_BOTS)
        for name, expected in (("star", everyone), ("allow_first", []), ("disallow_first", []), ("crlf", claude), ("partial", []),
                               ("shadowed", []), ("gap", ["GPTBot"]), ("behind_partial", ["OAI-SearchBot"]), ("two_groups", ["Claude-User"])):
            with self.subTest(name):
                self.assertEqual(robots.blocked(FIXTURES[name]), expected)

    def test_a_group_naming_part_of_a_bot_and_a_tie_need_no_change(self):
        for name in ("partial", "shadowed", "disallow_first"):
            with self.subTest(name):
                self.assertEqual(robots.draft(FIXTURES[name]), (FIXTURES[name], []))

    def test_crawl_delay_does_not_split_a_list_of_agents(self):
        before = "User-agent: OAI-SearchBot\nCrawl-delay: 5\nUser-agent: GPTBot\nDisallow: /\n"
        self.assertEqual(robots.groups(before)[0]["agents"], ["OAI-SearchBot", "GPTBot"])
        after, _ = robots.draft(before)
        self.assertTrue(may(after, "OAI-SearchBot"), after)
        self.assertFalse(may(after, "GPTBot"), after)

    def test_star_block_gets_one_new_group_and_keeps_others_out(self):
        after, changes = robots.draft(FIXTURES["star"])
        self.assertTrue(after.endswith(FIXTURES["star"]))
        self.assertEqual(len(robots.groups(after)), 2)
        self.assertEqual(robots.groups(after)[0]["agents"], list(robots.ANSWER_BOTS))
        self.assertFalse(may(after, "SomeOtherBot"))
        self.assertFalse(may(after, "GPTBot"))
        self.assertIn("closes the site to every crawler", changes[0])
        self.assertIn("OAI-SearchBot", changes[1])

    def test_private_paths_are_copied_and_stay_closed(self):
        after, _ = robots.draft(FIXTURES["paths"])
        self.assertFalse(may(after, "OAI-SearchBot", "/private/keys"))
        self.assertIn(("disallow", "/private"), robots.groups(after)[0]["rules"])
        self.assertIn(("allow", "/private/press"), robots.groups(after)[0]["rules"])

    def test_wildcard_paths_are_copied_verbatim(self):
        after, _ = robots.draft(FIXTURES["wildcards"])
        self.assertEqual(after.count("Disallow: /*.pdf$\n"), 2)
        self.assertEqual(after.count("Disallow: /search*q=\n"), 2)

    def test_own_group_is_edited_where_it_stands(self):
        after, changes = robots.draft(FIXTURES["own"])
        self.assertEqual(after, "User-agent: OAI-SearchBot\nDisallow: /drafts\nDisallow: /admin\nAllow: /\n\n"
                                "User-agent: *\nDisallow: /admin\n")
        self.assertEqual(changes, ["OAI-SearchBot can now read the site: the blanket Disallow in its group is gone. "
                                   "The paths closed to every crawler stay closed to it."])

    def test_shared_group_is_split_so_training_stays_blocked(self):
        after, _ = robots.draft(SHARED, "keep")
        self.assertEqual(after, "User-agent: OAI-SearchBot\nAllow: /\n\nUser-agent: GPTBot\nDisallow: /\n")
        self.assertFalse(may(after, "GPTBot"))

    def test_shared_group_with_training_blocked_or_allowed(self):
        closed, _ = robots.draft(SHARED, "block")
        self.assertFalse(may(closed, "CCBot"))
        self.assertTrue(may(closed, "OAI-SearchBot"))
        opened, _ = robots.draft(SHARED, "allow")
        self.assertEqual(opened, "User-agent: GPTBot\nUser-agent: OAI-SearchBot\nAllow: /\n")

    def test_a_bot_let_back_in_keeps_the_paths_closed_to_every_crawler(self):
        everyone = "User-agent: *\nDisallow: /admin\n\n"
        for name, text in (("its own group", everyone + "User-agent: OAI-SearchBot\nDisallow: /\n"),
                           ("its own rules", "User-agent: OAI-SearchBot\nDisallow: /\nDisallow: /drafts\n\n" + everyone),
                           ("a shared group", everyone + SHARED)):
            with self.subTest(name):
                new, changes = robots.draft(text)
                self.assertTrue(may(new, "OAI-SearchBot"), new)
                self.assertFalse(may(new, "OAI-SearchBot", "/admin/users"), new)
                self.assertIn("stay closed to it", " ".join(changes))
                self.assertFalse(may(new, "Googlebot", "/admin/users"), new)
        own, _ = robots.draft("User-agent: OAI-SearchBot\nDisallow: /\nDisallow: /drafts\n\n" + everyone)
        self.assertFalse(may(own, "OAI-SearchBot", "/drafts/next"), own)

    def test_rules_for_other_crawlers_survive(self):
        before = "User-agent: Googlebot\nUser-agent: OAI-SearchBot\nDisallow: /\n"
        after, _ = robots.draft(before)
        self.assertFalse(may(after, "Googlebot"))
        self.assertTrue(may(after, "OAI-SearchBot"))

    def test_a_file_with_nothing_to_fix_is_returned_as_it_was(self):
        for name in ("admin", "allow_first"):
            with self.subTest(name):
                self.assertEqual(robots.draft(FIXTURES[name]), (FIXTURES[name], []))

    def test_comments_and_blank_lines_stay(self):
        after, _ = robots.draft(FIXTURES["comments"])
        self.assertTrue(after.startswith("# Shop rules\n\n"))
        self.assertTrue(after.endswith("# everyone\nUser-agent: *   # all\nDisallow: /   # closed\n\n# end\n"))

    def test_crlf_stays_crlf(self):
        after, _ = robots.draft(FIXTURES["crlf"])
        self.assertEqual(after.count("\n"), after.count("\r\n"))

    def test_byte_order_mark_is_dropped_only_with_another_change(self):
        after, changes = robots.draft(FIXTURES["bom"])
        self.assertNotIn("\ufeff", after)
        self.assertIn("byte order mark", changes[-1])
        fine = "\ufeff" + FIXTURES["admin"]
        self.assertEqual(robots.draft(fine), (fine, []))

    def test_empty_file(self):
        self.assertEqual(robots.draft("")[0], "User-agent: *\nAllow: /\n")
        after, _ = robots.draft("", "block", "https://shop.example/sitemap.xml")
        self.assertIn("User-agent: GPTBot\n", after)
        self.assertTrue(after.endswith("Sitemap: https://shop.example/sitemap.xml\n"))

    def test_sitemap_is_added_once(self):
        url = "https://shop.example/sitemap.xml"
        after, changes = robots.draft(FIXTURES["admin"], sitemap=url)
        self.assertEqual(after, FIXTURES["admin"] + f"\nSitemap: {url}\n")
        self.assertEqual(len(changes), 1)
        self.assertEqual(robots.draft(after, sitemap=url), (after, []))

    def test_unknown_training_choice(self):
        with self.assertRaises(ValueError):
            robots.draft("", "maybe")


class Reading(unittest.TestCase):
    def test_groups(self):
        got = robots.groups("\ufeff# x\r\nUser-Agent: a\r\n\r\nUSER-AGENT: b # y\r\nNoindex: /n\r\nDisallow: /c # z\r\n"
                            "User-agent: d\r\n")
        self.assertEqual(got, [{"agents": ["a", "b"], "rules": [("noindex", "/n"), ("disallow", "/c")],
                                "start": 1, "end": 5},
                               {"agents": ["d"], "rules": [], "start": 6, "end": 6}])

    def test_printed_output(self):
        self.assertEqual(robots.text("User-agent: *\n", []), "User-agent: *\n\nNothing needed changing.")
        self.assertEqual(robots.text("a\n", ["One.", "Two."]), "a\n\nChanges:\n- One.\n- Two.")


if __name__ == "__main__":
    unittest.main()
