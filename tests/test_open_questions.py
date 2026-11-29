"""Open questions: a question with 3 or more answers that name no competitor you track, where you are named in 34% or
fewer, still gets a page to write, ranked a quarter higher because the page has no one to displace. Built from the
demo project with made-up answers. No network, no spend."""
try:
    import tidy  # noqa: F401  (the run's temporary folders are removed when it ends)
except ImportError:                     # run as tests.test_x from the top folder
    from tests import tidy  # noqa: F401
import contextlib
import io
import math
import tempfile
import unittest

from marmalade import build, cli, demand, demo, metrics, research

OPEN = "crm that syncs with gmail"                   # every answer to it is made to name no brand
NAMED = "which crm works inside the gmail inbox"      # as the demo has it: competitors named, Lumen in about 14%
FEW = "free crm with no user limit"                   # cut down to 2 answers that name no brand
QUIET = "Look for two-way sync, a shared inbox and a mobile app, and try the free tier before you pay for anything."


def run(*argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = cli.main(list(argv))
    return code, out.getvalue()


class OpenQuestions(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.cfg, self.conn = demo.build(self.dir)
        self.addCleanup(self.conn.close)
        self.conn.execute("update answers set brands = '[]', text = ? where prompt in (?, ?)", (QUIET, OPEN, FEW))
        self.conn.execute("delete from answers where prompt = ? and id not in "
                          "(select id from answers where prompt = ? and answered = 1 order by day desc, id limit 2)", (FEW, FEW))
        self.conn.commit()

    def pages(self, prompt):
        """The page actions the plan finds for one question."""
        return [a for a in research.find(self.conn, self.cfg) if a["kind"] == "write" and a["prompts"] == [prompt]]

    def test_a_question_that_names_no_tracked_brand_gets_an_open_question_page(self):
        page, = self.pages(OPEN)
        self.assertEqual(page["id"], research._aid("write", OPEN))                    # one id per question, open or not
        self.assertEqual(page["title"], f'Write the page that answers "{OPEN}"')
        self.assertTrue(page["why"].startswith("Lumen is named in 0% of "))
        self.assertIn("No competitor is named in any of them yet, tracked or not, so the page has no one to displace.", page["why"])
        self.assertEqual(set(page["evidence"]), {"answers", "cited_pages", "named", "searches"})   # the usual page action's evidence
        self.assertEqual(page["evidence"]["named"], {})
        self.assertTrue(page["evidence"]["cited_pages"])
        self.assertIn("the pages they cite are the bar to beat: " + page["evidence"]["cited_pages"][0], page["handoff"])
        self.assertIn(f"marmalade why {page['id']}", page["handoff"])
        self.assertNotIn("compares with", page["handoff"])                              # there is no one to compare with
        self.assertIn("Do not publish it or open a pull request unless I ask.", page["handoff"])

    def test_it_ranks_a_quarter_higher_and_takes_the_search_volume_lift(self):
        answers = metrics.scored(metrics.window(self.conn, 30), self.cfg)
        share = 100.0 * sum(a["prompt"] == OPEN for a in answers) / len(answers)     # Lumen is named in none of them
        page, = self.pages(OPEN)
        self.assertAlmostEqual(page["score"], round(share * 1.25, 2), places=2)
        topic = next(p["topic"] for p in self.cfg.prompts if p["text"] == OPEN)
        demand.save(self.conn, [{"phrase": topic, "kind": "topic", "volume": 5000, "monthly": []}], "US")
        lifted, = self.pages(OPEN)
        self.assertIn(f'People ask AI tools about "{topic}" roughly 5,000 times a month.', lifted["why"])
        self.assertAlmostEqual(lifted["score"], round(share * 1.25 * (1 + min(1.0, math.log10(5001) / 4)), 2), places=2)

    def test_with_a_tracked_competitor_named_the_usual_page_comes_and_no_open_one(self):
        page, = self.pages(NAMED)
        self.assertEqual(page["id"], research._aid("write", NAMED))
        self.assertNotIn("No competitor you track", page["why"])
        self.assertTrue(page["evidence"]["named"])
        self.assertIn("compares with", page["handoff"])
        ids = {a["id"] for a in research.find(self.conn, self.cfg)}
        self.assertNotIn(research._aid("write", "open|" + NAMED), ids)
        open_page, = self.pages(OPEN)                                                 # and the open question keeps its one open page
        self.assertIn("No competitor is named", open_page["why"])

    def test_fewer_than_three_answers_or_a_third_naming_you_gets_neither(self):
        self.assertEqual(len([a for a in metrics.window(self.conn, 30) if a["prompt"] == FEW]), 2)
        self.assertEqual(self.pages(FEW), [])
        ids = {a["id"] for a in research.find(self.conn, self.cfg)}
        self.assertFalse({research._aid("write", FEW), research._aid("write", "open|" + FEW)} & ids)
        self.conn.execute("update answers set brands = '[\"Lumen\"]' where prompt = ?", (OPEN,))   # named everywhere, nobody else
        self.conn.commit()
        self.assertEqual(self.pages(OPEN), [])

    def test_the_brief_and_the_action_work_with_no_competitor_to_compare(self):
        research.write_plan(self.conn, self.cfg)
        oid = research._aid("write", OPEN)
        b = build.brief(self.conn, self.cfg, oid, fetch=False)
        self.assertEqual((b["question"], b["leader"], b["named"]), (OPEN, None, {}))
        self.assertNotIn("competitor", [n["id"] for n in b["needs"]])
        self.assertFalse(any("comparison table" in x or "compares with" in x for x in b["outline"]))
        md = build.brief_markdown(b)
        self.assertIn("so the page has no one to displace.", md)
        self.assertNotIn("Named instead", md)
        code, out = run("-C", self.dir, "action", oid)
        self.assertEqual(code, 0)
        self.assertIn(f'Write the page that answers "{OPEN}"\nWrite a page | open | {oid}', out)
        self.assertIn(oid, [a["id"] for a in research.plan(self.conn, kind="write")])


if __name__ == "__main__":
    unittest.main()


class DemoOpenQuestion(unittest.TestCase):
    def test_the_demo_shows_one_open_question_on_its_plan(self):
        cfg, conn = demo.build(tempfile.mkdtemp())
        self.addCleanup(conn.close)
        open_ = [a for a in research.plan(conn) if "no one to displace" in a["why"]]
        self.assertEqual([a["prompts"] for a in open_], [[demo.OPEN[0]]])
        self.assertEqual(open_[0]["kind"], "write")
