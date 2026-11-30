"""Review and reference pages (G2, Capterra, GitHub, Wikipedia and the like) that answers naming you cite: AI engines
repeat what those pages say about you, so the plan asks you to check each against facts.md. The demo project with
answers written here, so every count is known. No network, no spend."""
try:
    import tidy  # noqa: F401  (the run's temporary folders are removed when it ends)
except ImportError:                     # run as tests.test_x from the top folder
    from tests import tidy  # noqa: F401
import datetime
import json
import tempfile
import unittest

from marmalade import build, demo, metrics, research

G2, CAPTERRA = "https://www.g2.com/products/lumen/reviews", "https://www.capterra.com/p/1234/lumen"
GITHUB, WIKI = "https://github.com/lumen-example/lumen-api", "https://en.wikipedia.org/wiki/Lumen_(software)"
ROUNDUP = "https://crmroundup.example/best-crm-2026"        # an "other" site: not a profile
P1, P2, P3 = "best crm for a five person agency", "crm that syncs with gmail", "crm with a good api"


class Profiles(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.cfg, self.conn = demo.build(self.dir)
        self.addCleanup(self.conn.close)
        self.conn.execute("delete from answers")
        self.n = 0

    def answer(self, prompt, brands, urls):
        """One made-up answer from today; each gets its own repeat number, so none replaces another."""
        self.n += 1
        self.conn.execute("insert into answers (day, prompt, country, topic, persona, engine, rep, answered, text, brands, urls, cost) values (?,?,?,?,?,?,?,?,?,?,?,?)",
                          (datetime.date.today().isoformat(), prompt, "US", "CRM", "newcomer", "chatgpt", self.n, 1, "An answer.", json.dumps(brands), json.dumps(urls), 0.003))
        self.conn.commit()

    def profiles(self):
        return [a for a in research.find(self.conn, self.cfg) if a["id"].startswith("fi_") and a["title"].startswith("Check what")]

    def test_a_review_page_that_three_answers_naming_you_cite_gets_an_action(self):
        for prompt in (P1, P2, P1):
            self.answer(prompt, ["Lumen", "Harborline"], [G2, ROUNDUP])
        self.answer(P3, ["Harborline"], [G2])                     # it does not name you, so it does not count
        found = self.profiles()
        self.assertEqual(len(found), 1)
        fix = found[0]
        scored = len(metrics.scored(metrics.window(self.conn, 30), self.cfg))
        self.assertEqual((fix["id"], fix["kind"], fix["target"], fix["prompts"]), (research._aid("fix", "profile|" + G2), "fix", G2, []))
        self.assertEqual(fix["title"], "Check what g2.com/products/lumen/reviews says about you")
        self.assertEqual(fix["why"], "3 answers that name Lumen cite this page. AI engines repeat what it says, so it should match facts.md.")
        self.assertAlmostEqual(fix["score"], round(0.8 * 100.0 * 3 / scored, 2), places=2)
        self.assertEqual(len(fix["evidence"]["answers"]), 3)
        for words in (f"Open {G2}.", f"cite it for {P1}; {P2}.", "Compare what it says about Lumen with facts.md", "List every difference.",
                      "draft the corrected text", "draft a short correction request to the page's owner",
                      "Show me what you drafted before you change or send anything."):
            self.assertIn(words, fix["handoff"])
        research.write_plan(self.conn, self.cfg)
        self.assertNotIn("question", build.brief(self.conn, self.cfg, fix["id"], fetch=False))   # no page brief: the instructions are the work

    def test_fewer_than_three_answers_or_another_kind_of_page_get_none(self):
        for prompt in (P1, P2):
            self.answer(prompt, ["Lumen"], [CAPTERRA, ROUNDUP])
        for prompt in (P1, P2, P3):
            self.answer(prompt, ["Lumen"], [ROUNDUP])            # cited enough, but not a review or reference page
            self.answer(prompt, ["Pipewell"], [CAPTERRA])        # cited enough, but by answers that leave you out
        self.assertEqual(self.profiles(), [])
        self.answer(P3, ["Lumen"], [CAPTERRA])                   # the third answer that names you
        self.assertEqual([a["target"] for a in self.profiles()], [CAPTERRA])

    def test_reference_pages_count_and_at_most_three_most_cited_first(self):
        for url, n in ((WIKI, 3), (G2, 6), (GITHUB, 5), (CAPTERRA, 4)):
            for i in range(n):
                self.answer((P1, P2, P3)[i % 3], ["Lumen"], [url, url])   # the same page twice in one answer counts once
        self.assertEqual([a["target"] for a in sorted(self.profiles(), key=lambda a: -a["score"])], [G2, GITHUB, CAPTERRA])
        self.assertTrue(self.profiles()[0]["why"].startswith("6 answers that name Lumen cite this page."))


    def test_one_action_per_page_a_profile_check_or_get_onto_it(self):
        for prompt in (P1, P2, P3):
            self.answer(prompt, ["Lumen"], [G2])
            self.answer(prompt, ["Pipewell"], [G2, CAPTERRA])
            self.answer(prompt, ["Harborline"], [CAPTERRA])
        self.answer(P1, ["Lumen"], [CAPTERRA, CAPTERRA])
        self.answer(P2, ["Lumen"], [CAPTERRA])
        self.answer(P3, ["Lumen"], [CAPTERRA])
        plan = research.find(self.conn, self.cfg)
        on = lambda url: sorted(a["title"].split(" ")[0] for a in plan if a["target"] == url)
        self.assertEqual(on(G2), ["Check"])                      # 3 answers name you, 3 leave you out: you are on it, check it
        self.assertEqual(on(CAPTERRA), ["Get"])                  # 3 name you, 6 leave you out: get onto it

    def test_the_demo_shows_no_page_twice(self):
        cfg, conn = demo.build(tempfile.mkdtemp())
        self.addCleanup(conn.close)
        targets = [a["target"] for a in research.find(conn, cfg) if a["title"].startswith(("Get onto", "Check what"))]
        self.assertTrue(targets)
        self.assertEqual(len(targets), len(set(targets)))                    # never both "Get onto" and "Check what" for one page

if __name__ == "__main__":
    unittest.main()
