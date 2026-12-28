"""The site audit judges a site as the large crawlers do: each case here is one the audit used to get wrong."""

import unittest

try:
    import tidy  # noqa: F401
except ImportError:
    from tests import tidy  # noqa: F401

from marmalade import research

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


if __name__ == "__main__":
    unittest.main()
