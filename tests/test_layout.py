"""Answers laid out to read: each engine's shape comes out as paragraphs, items, lists and tables, every word
kept and escaped. The samples are cut-down copies of real stored answers, with made-up brand names."""
try:
    import tidy  # noqa: F401  (the run's temporary folders are removed when it ends)
except ImportError:                     # run as tests.test_x from the top folder
    from tests import tidy  # noqa: F401
import html
import re
import unittest

from marmalade import layout

ROSTER = [{"name": n, "aliases": [], "own": n == "Lumen"} for n in ("Lumen", "Harborline", "Folio Desk", "Tallyrow", "Pipewell")]


def plain(out):
    """The words a reader sees."""
    return html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"</?(?:mark|strong|em)[^>]*>", "", out)))


def words(text):
    return sorted(w.lower().strip(".,:;()") for w in re.findall(r"[A-Za-z0-9][\w'$/.,-]*", text.replace("*", " ")) if w.strip(".,:;()"))


CHATGPT = """For most small teams, I'd recommend Lumen, Harborline, or Tallyrow.

Best tools for small teams

1. Lumen

Best overall

Free plan for up to 2 users.

Contact management and deal tracking.

Lumen website

2. Harborline

Best for sales teams

Excellent visual pipeline.

Harborline website

3. Tallyrow

Cheap and simple.

Very little setup.

Tallyrow website

Prices are approximate.

My recommendation

Your situation

My pick

General customer management

Lumen

Sales team managing deals

Harborline

Tight budget

Tallyrow

If you tell me your team size, I can narrow it down."""

GEMINI = """The best tool depends on your workflow.

Tool
Best For
Why Teams Use It
Starting Price
Lumen
All-in-one growth
A generous free tier that syncs email and marketing without any extra setup at all.
~$15 / user / mo
Harborline
Visual sales teams
Drag-and-drop deal pipelines that prompt the next call so deals keep moving forward.
~$14 / user / mo
Folio Desk
Budget teams
Deep customisation and ecosystem integrations for teams that want to tune everything.
~$12 / user / mo

Top Picks by Workflow

Lumen (Best Overall): If you want one system for contacts and email, Lumen is the standard."""

PERPLEXITY = """**For most small teams, start with Lumen.** It is a practical default.

Other options to shortlist:

| Option | Why consider it |
|---|---|
| **Harborline** | Strong recent uptime records. |
| **Tallyrow** | Lowest price for a small list. |

**Quick rule:** Lumen for a free all-rounder; Harborline for pipelines."""

GOOGLE = ("Shared For most small teams, I would start with [Highlight start] Lumen [Highlight end] if you want a free tier. "
          "The best choice depends on whether you need marketing. Top Picks by Team Need   "
          "RedditBest and inexpensive tool for small business - RedditHarborline is a recommended tool, offering predictable pri...  "
          "Best Overall & Free Tier: Lumen. It offers a polished dashboard. Trade-off: Paid tiers get expensive. "
          "Best for Sales Teams: Harborline. Built around a clean pipeline.  Forbes10 Best Tools Of 2026 | ForbesJuly 22, 2026 - "
          "Top picks by category")


class Layout(unittest.TestCase):
    def test_chatgpt_items_get_their_notes_and_the_table_comes_back(self):
        out = layout.answer_html(CHATGPT, ROSTER)
        items = re.findall(r'<div class="item">(.*?)</div>', out)
        self.assertEqual(len(items), 3)
        self.assertIn("<li>Best overall</li>", items[0])
        self.assertIn('<li><mark class="me">Lumen</mark> website</li>', items[0])
        self.assertIn("Tallyrow</mark> website</li>", items[2])               # the last item stops where the others did
        self.assertNotIn("Prices are approximate", items[2])
        self.assertIn('<p class="h">Best tools for small teams</p>', out)
        self.assertIn('<p class="h">My recommendation</p><table><tr><th>Your situation</th><th>My pick</th></tr>', out)
        self.assertIn("<tr><td>Tight budget</td><td><mark>Tallyrow</mark></td></tr></table>", out)

    def test_gemini_tables_come_back_as_tables(self):
        out = layout.answer_html(GEMINI, ROSTER)
        self.assertIn("<tr><th>Tool</th><th>Best For</th><th>Why Teams Use It</th><th>Starting Price</th></tr>", out)
        self.assertEqual(out.count("<tr>"), 4)
        self.assertIn('<p class="h">Top Picks by Workflow</p>', out)
        self.assertIn('<strong><mark class="me">Lumen</mark> (Best Overall):</strong> If you want', out)   # a label in bold

    def test_perplexity_markdown(self):
        out = layout.answer_html(PERPLEXITY, ROSTER)
        self.assertIn('<strong>For most small teams, start with <mark class="me">Lumen</mark>.</strong>', out)
        self.assertIn("<tr><th>Option</th><th>Why consider it</th></tr>", out)
        self.assertIn("<tr><td><strong><mark>Harborline</mark></strong></td><td>Strong recent uptime records.</td></tr>", out)
        self.assertNotIn("|", plain(out))
        self.assertNotIn("**", out)

    def test_google_one_line_answers_get_their_sections_back(self):
        out = layout.answer_html(GOOGLE, ROSTER)
        self.assertTrue(out.startswith("<p>For most small teams"))            # the "Shared" button label is not the answer
        self.assertIn('<strong><mark class="me">Lumen</mark></strong> if you want', out)
        self.assertIn('<p class="h">Top Picks by Team Need</p>', out)
        self.assertIn('<p class="snip">RedditBest and inexpensive', out)       # a source card, set apart
        self.assertIn('<p class="snip">Forbes10 Best Tools', out)
        self.assertIn("<p><strong>Best Overall &amp; Free Tier:</strong>", out)
        self.assertIn("<p><strong>Trade-off:</strong> Paid tiers", out)
        self.assertIn("<p><strong>Best for Sales Teams:</strong> <mark>Harborline</mark>.", out)
        self.assertNotIn("[Highlight", out)

    def test_google_item_numbers_go_back_in_front_of_their_item(self):
        text = ("The top options stand out for different use cases: 1. Lumen (LM)  The Vibe Built for owners. 2.  "
                "Harborline  The Vibe Visual and intuitive. 3.  Tallyrow  The Vibe Clean and simple.")
        out = layout.answer_html(text, ROSTER)
        self.assertEqual(re.findall(r'<span class="num">(\d)\.</span>', out), ["1", "2", "3"])
        self.assertIn("use cases:</p>", out)

    def test_every_word_is_kept(self):
        for text in (CHATGPT, GEMINI, PERPLEXITY):
            self.assertEqual(words(plain(layout.answer_html(text, ROSTER))), words(text.replace("|---|---|", "")))
        out = words(plain(layout.answer_html(GOOGLE, ROSTER)))
        self.assertEqual(out, words(re.sub(r"\[Highlight (start|end)\]", "", GOOGLE.replace("Shared ", "", 1))))

    def test_what_the_engine_wrote_stays_text(self):
        out = layout.answer_html('Try <script>alert(1)</script> & <b>Lumen</b>\n\n1. <img src=x onerror=alert(1)>', ROSTER)
        self.assertNotIn("<script>", out)
        self.assertNotIn("<img", out)
        self.assertIn("&lt;script&gt;", out)
        self.assertIn('&lt;b&gt;<mark class="me">Lumen</mark>&lt;/b&gt;', out)

    def test_an_items_notes_make_one_list(self):
        out = layout.answer_html("1) Lumen\n- note one\n- note two\n2) Harborline\n- note three", ROSTER)
        self.assertEqual(out.count("<ul>"), 2)
        self.assertIn("<ul><li>note one</li><li>note two</li></ul>", out)

    def test_a_repeated_name_is_dropped_only_as_googles_logo_text(self):
        self.assertIn("Lumen: Rated 4.5", plain(layout.answer_html("Top picks:  Lumen Lumen : Rated 4.5 on G2.", ROSTER)))
        out = plain(layout.answer_html("Read the Pros Pros list. It was written by Zed Pro Zed Pro fans.", ROSTER))
        self.assertIn("Pros Pros", out)
        self.assertIn("Zed Pro Zed Pro", out)

    def test_an_empty_alias_marks_nothing(self):
        roster = [{"name": "Lumen", "aliases": ["", " "], "own": True}]
        self.assertEqual(layout.answer_html("Pick Lumen.", roster), '<p>Pick <mark class="me">Lumen</mark>.</p>')

    def test_a_list_after_a_colon(self):
        out = layout.answer_html("I'd prioritize:\n\nVery little training.\n\nEasy contact management.\n\nWorks on mobile.\n\nThat is all.", ROSTER)
        self.assertIn("<ul><li>Very little training.</li><li>Easy contact management.</li><li>Works on mobile.</li><li>That is all.</li></ul>", out)

    def test_short_lines_that_are_not_a_table_are_a_list(self):
        out = layout.answer_html("What kind of team is it?\n\nSales representatives\n\nAccount managers\n\nCustomer service\n\nA mixture", ROSTER)
        self.assertIn("<ul><li>Sales representatives</li><li>Account managers</li><li>Customer service</li><li>A mixture</li></ul>", out)

    def test_table_alignment_cues(self):
        cells = ("Comparison|Service|Strength|Main trade-off|Lumen|Release management|Premium pricing|Harborline|Experiments|"
                 "Usage-based costs|Tallyrow|Self-hosting and control|More operational work|Pipewell|Flags and analytics|"
                 "Less extensive ecosystem").split("|")
        before, head, rows, after = layout._grid(cells, ROSTER)
        self.assertEqual((before, head, rows[0], after), (["Comparison"], ["Service", "Strength", "Main trade-off"],
                                                         ["Lumen", "Release management", "Premium pricing"], []))
        no_brand = ("Strategy|How it works|Difficulty|DCA bot|Buys at set intervals|Easy|Grid bot|Buys low and sells high|Easy|"
                    "Signal bot|Trades when signals trigger|Intermediate").split("|")
        self.assertEqual(layout._grid(no_brand, ROSTER)[1], ["Strategy", "How it works", "Difficulty"])
        self.assertIsNone(layout._grid(no_brand[:9], ROSTER))                  # two rows and no brand: too little to go on
        notes = "Best overall|Free starting option|Easy contact management|Tracks leads and sales|Email and automation|Website: Lumen".split("|")
        self.assertIsNone(layout._grid(notes, ROSTER))
        self.assertIsNone(layout._grid(["Sales", "Account managers", "Customer service", "A mixture", "Other"], ROSTER))


if __name__ == "__main__":
    unittest.main()
