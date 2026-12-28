"""The report's sections: every heading has an anchor, the bar at the top links to each group and section that is on
the page, groups fold, and the plan is cards. Uses the demo project: no network, no spend."""
try:
    import tidy  # noqa: F401  (the run's temporary folders are removed when it ends)
except ImportError:                     # run as tests.test_x from the top folder
    from tests import tidy  # noqa: F401
import collections
import re
import tempfile
import unittest

from marmalade import demo, metrics, report, research


class Nav(unittest.TestCase):
    def setUp(self):
        self.cfg, self.conn = demo.build(tempfile.mkdtemp())
        self.addCleanup(self.conn.close)

    def page(self, **kw):
        m = metrics.compute(self.conn, self.cfg, 30, with_picks=True)        # as the report asks, so every section is on the page
        return report.render(m, research.plan(self.conn), kw.pop("site", []), **kw)

    def first_look(self):
        """Keep only the newest scan day: what a project looks like after its first scan."""
        day = self.conn.execute("select max(day) from answers").fetchone()[0]
        self.conn.execute("delete from answers where day < ?", (day,))
        self.conn.execute("delete from actions")
        self.conn.commit()

    def test_every_heading_has_its_own_anchor_and_no_id_is_used_twice(self):
        page = self.page()
        self.assertEqual(re.findall(r"<h2(?! id=)", page), [])
        ids = re.findall(r'\sid="([^"]+)"', page)
        self.assertEqual([i for i, n in collections.Counter(ids).items() if n > 1], [])
        for anchor in ("leaderboard", "questions", "plan"):
            self.assertIn(anchor, ids)
        self.assertIn('<h2 id="site">', self.page(site=[{"key": "robots", "ok": 1, "detail": "allows AI bots"}]))

    def test_the_bar_links_to_every_group_and_section_on_the_page_and_to_nothing_else(self):
        page = self.page()
        nav = re.search(r'<nav class="toc".*?</nav>', page, re.S).group(0)
        ids = set(re.findall(r'\sid="([^"]+)"', page))
        targets = re.findall(r'href="#([^"]+)"', nav)
        self.assertEqual([t for t in targets if t != "top" and t not in ids], [])
        headings = re.findall(r'<h2 id="([^"]+)"', page)
        self.assertEqual([t for t in targets if t in headings], headings)                        # each section once, in page order
        groups = re.findall(r'<(?:details class="fold"|section class="solo") id="(g-[a-z]+)" data-g', page)
        row = re.findall(r'href="#([^"]+)"', re.search(r'<div class="toc-row">.*?</div>', nav, re.S).group(0))
        self.assertEqual(row, ["top"] + groups)
        self.assertEqual(groups[0], "g-changes")
        self.assertEqual(groups[-1], "g-plan")
        self.assertIn('aria-label="Back to top"', nav)

    def test_a_group_folds_under_its_name_and_a_group_of_one_section_has_no_name_above_its_heading(self):
        page = self.page()
        rivals = re.search(r'<details class="fold" id="g-rivals" data-g open><summary>(.*?)</summary>(.*?)</details>\s*<details class="fold"', page, re.S)
        self.assertEqual(rivals.group(1), f'Rivals <span class="note">{rivals.group(2).count("<h2 id=")} sections</span>')
        self.assertIn('<section class="solo" id="g-plan" data-g><h2 id="plan">', page)       # "Plan" over "The plan" would say it twice

    def test_a_report_under_an_agencys_name_shows_its_client_no_commands_and_no_prices(self):
        page = self.page(brand={"name": "Northlight Growth", "contact": "hello@northlight.example", "whitelabel": True})
        plan = page[page.index('<h2 id="plan">'):page.index("<footer>")].split("<script>")[0]
        for word in ('class="cmds"', "marmalade brief", "marmalade draft", "marmalade action", "marmalade verify", "Treg", "$0.03"):
            self.assertNotIn(word, plan)
        self.assertIn("highest impact first. Open one for the instructions to hand to your agent.", plan)
        self.assertIn("marmalade brief", self.page())                 # your own report keeps them

    def test_a_first_look_has_no_empty_group_in_the_bar_or_on_the_page(self):
        self.first_look()
        page = self.page()
        self.assertNotIn('id="g-changes"', page)                    # one scan: nothing has changed yet
        self.assertNotIn('href="#g-changes"', page)
        self.assertIn("The trend over time starts with your next scan.", page)
        self.assertIn('<h2 id="plan">', page)                       # "Nothing on the plan yet" still has its place
        nav = re.search(r'<nav class="toc".*?</nav>', page, re.S).group(0)
        ids = set(re.findall(r'\sid="([^"]+)"', page))
        self.assertEqual([t for t in re.findall(r'href="#([^"]+)"', nav) if t != "top" and t not in ids], [])

    def test_the_page_is_still_one_file_with_nothing_fetched(self):
        page = self.page()
        self.assertNotIn("<script src", page)
        self.assertNotIn("<link", page)
        self.assertEqual(re.findall(r'(?:src|href)="(?:https?:)?//(?!treg\.to|github\.com/AlexjComeau/marmalade|lumen\.example|[a-z.]*\.example)[^"]+"', page.split("<main>")[0]), [])

    def test_the_plan_is_a_card_for_each_action(self):
        actions = research.plan(self.conn)
        page = self.page()
        plan = page[page.index('<h2 id="plan">'):]
        self.assertEqual(plan.count('<li class="card act"'), len(actions))
        self.assertNotIn("<table", plan.split("<footer>")[0])
        self.assertIn(f"{len(actions)} actions, highest impact first.", plan)
        for a in actions[:3]:
            self.assertIn(f'id="a-{a["id"]}"', plan)
        self.assertIn("Instructions for your agent", plan)

    def test_an_email_draft_from_outside_shows_on_its_card_only(self):
        actions = research.plan(self.conn)
        listing = next(a for a in actions if a["kind"] == "listing")
        page = self.page(letter_for=lambda a: {"subject": "Lumen for your roundup", "body": "Hello from Lumen.", "to": "editor@roundup.example"} if a["id"] == listing["id"] else None)
        self.assertEqual(page.count(">Copy email<"), 1)
        card = page[page.index(f'id="a-{listing["id"]}"'):].split('<li class="card act"')[0]
        self.assertIn("Hello from Lumen.", card)
        self.assertIn("To: editor@roundup.example", card)
        self.assertNotIn(">Copy email<", self.page())

    def test_the_bar_and_the_groups_speak_the_reports_language(self):
        page = self.page(lang="de")
        nav = re.search(r'<nav class="toc".*?</nav>', page, re.S).group(0)
        for english in (">Summary<", ">Changes<", ">Contents<", "Back to top"):
            self.assertNotIn(english, nav)


if __name__ == "__main__":
    unittest.main()
