"""How the report reads: the brand, a one-sentence headline, what to do first, and a first look that does
not pad itself with empty sections or tables of zeros. Uses the demo project: no network, no spend."""
try:
    import tidy  # noqa: F401  (the run's temporary folders are removed when it ends)
except ImportError:                     # run as tests.test_x from the top folder
    from tests import tidy  # noqa: F401
import contextlib
import io
import json
import os
import re
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from marmalade import cli, config, demo, metrics, report, research, scan


def _contrast(a, b):
    """WCAG contrast ratio of two #rrggbb colours."""
    def lum(x):
        c = [int(x[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        c = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in c]
        return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]
    hi, lo = sorted((lum(a), lum(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


class Look(unittest.TestCase):
    def setUp(self):
        self.cfg, self.conn = demo.build(tempfile.mkdtemp())
        self.addCleanup(self.conn.close)

    def page(self):
        m = metrics.compute(self.conn, self.cfg, 30, with_picks=True)        # as the report asks, so every section is on the page
        return m, report.render(m, research.plan(self.conn), [])

    def first_look(self):
        """Keep only the newest scan day: what a project looks like after `marmalade start`."""
        self.conn.execute("delete from answers where day < (select max(day) from answers)")
        self.conn.commit()

    def nobody_names_you(self):
        self.cfg.brand = config.Brand("Zorblax", "zorblax.example", own=True)
        scan.rescore(self.conn, self.cfg)

    def test_the_brand_and_your_colour(self):
        m, page = self.page()
        self.assertIn('class="brand"', page)
        self.assertIn('aria-label="Marmalade"', page)
        self.assertIn("--s1:#e26f00", page)                                   # you are Marmalade orange in both themes
        self.assertEqual(page.count("--s1:#e26f00"), 3)                         # light, dark, and print (always light)
        light = page[page.index(":root{"):page.index("@media (prefers-color-scheme:dark)")]
        for token in ("s1", "s2", "s3", "s4", "bar"):                          # every chart line and bar is at least 3:1 on the page
            colour = light.split(f"--{token}:")[1][:7]
            self.assertGreaterEqual(_contrast(colour, "#fafafa"), 3.0, (token, colour))
        self.assertIn('tabindex="0"', page)                                    # the trend chart takes the keyboard
        self.assertIn("ArrowLeft", page)
        self.assertIn('class="bar me"', page)
        self.assertNotIn(chr(0x2014), page)                                    # house style: no em dashes

    def test_one_sentence_says_how_you_did(self):
        m, page = self.page()
        line = report.headline(m)
        self.assertRegex(line, r"^AI named Lumen in \d+% of [\d,]+ answers, \d+(st|nd|rd|th) of the \d+ brands you track\.")
        self.assertIn(f'<p class="headline">{line}</p>', page)
        self.assertIn(line, report.markdown(m, research.plan(self.conn)))
        self.nobody_names_you()
        m, _ = self.page()
        self.assertRegex(report.headline(m), r"^AI named Zorblax in none of the [\d,]+ answers\. \S.* was named most, in \d+%\.$")

    def test_ties_and_small_shares_are_said_plainly(self):
        def say(me, rivals, answers=100):
            board = sorted([{"brand": "You", "own": True, "visibility": me / answers}]
                           + [{"brand": n, "own": False, "visibility": v / answers} for n, v in rivals], key=lambda b: -b["visibility"])
            return report.headline({"brand": "You", "board": board, "me": {"answers": answers, "named": me, "visibility": me / answers}})
        self.assertEqual(say(20, [("Harborline", 20), ("Folio", 5)]), "AI named You in 20% of 100 answers, joint 1st of the 3 brands you track. Harborline was named as often.")
        self.assertEqual(say(20, [("Harborline", 30), ("Folio", 20)]), "AI named You in 20% of 100 answers, joint 2nd of the 3 brands you track. Harborline was named most, in 30%.")
        self.assertEqual(say(10, [("Harborline", 30), ("Pipewell", 30)]), "AI named You in 10% of 100 answers, 3rd of the 3 brands you track. Harborline and Pipewell were named most, in 30% each.")
        self.assertEqual(say(1, [("Harborline", 3)], answers=781), "AI named You in under 1% of 781 answers, 2nd of the 2 brands you track. Harborline was named most, in under 1%.")
        self.assertEqual(say(40, [("Harborline", 30)]), "AI named You in 40% of 100 answers, 1st of the 2 brands you track. No competitor you track was named more often.")
        self.assertEqual(say(0, [("Harborline", 0)]), "AI named You in none of the 100 answers.")
        self.assertEqual(say(5, []), "AI named You in 5% of 100 answers.")

    def test_what_to_do_first(self):
        m, page = self.page()
        first = re.search(r'<div class="card first">(.*?)</div>', page, re.S).group(1)
        self.assertEqual(first.count("<li>"), 3)
        self.assertIn('href="#plan"', first)
        self.assertIn('<h2 id="plan">', page)

    def test_a_first_look_has_no_empty_parts(self):
        self.first_look()
        m, page = self.page()
        self.assertNotIn("no earlier period", page)
        self.assertNotIn("Share of answers over time", page)                  # no empty chart box
        self.assertIn("The trend over time starts with your next scan.", page)
        self.assertRegex(page, r"on \d{1,2} [A-Z][a-z]+ \d{4}\.")              # one day, not a 30-day range

    def test_tables_of_zeros_fold_into_a_line(self):
        self.nobody_names_you()
        m, page = self.page()
        self.assertIn("No engine named you or cited your site.", page)
        self.assertNotIn("Failed in last scan</th>", page)
        self.assertIn('<div class="v quiet">not named yet</div>', page)
        self.cfg, self.conn = demo.build(tempfile.mkdtemp())                  # named: the full tables come back
        self.addCleanup(self.conn.close)
        m, page = self.page()
        self.assertIn("Failed in last scan</th>", page)
        self.assertNotIn("No engine named you", page)

    def test_answers_read_full_width_under_their_question(self):
        m, page = self.page()
        self.assertIn('<tr class="arow"><td colspan="5"><details><summary>Read the', page)
        self.assertRegex(page, r'<div class="ans" data-engine="[a-z_]+"><div class="ah"><b>[^<]+</b><span class="chip')
        self.assertIn('<div class="ab"><p>', page)
        self.assertNotIn("white-space:pre-wrap;font-size:13.5px", page)        # the old wall of text

    def test_who_ai_named_shows_the_rivals_that_do_show_up(self):
        day = self.conn.execute("select max(day) from answers").fetchone()[0]
        prompt = "best crm for a five person agency"
        self.conn.execute("update answers set text = text || ' Also consider **Northpeak CRM** for agencies.' where day = ? and prompt = ? "
                          "and answered = 1", (day, prompt))
        self.conn.commit()
        m, page = self.page()
        row = next(p for p in m["prompts"] if p["prompt"] == prompt)
        self.assertTrue(row["named"])
        self.assertEqual(row["named"], sorted(row["named"], key=lambda r: -r["visibility"]))
        self.assertEqual(row["also"], ["Northpeak CRM"])
        self.assertIn("<th>Who AI named</th>", page)
        self.assertIn('<div class="also">also named: Northpeak CRM</div>', page)
        self.assertIn('<span class="note">also names</span><span class="chip x">Northpeak CRM</span>', page)
        mapped, board, engine = page.index(">Competitor map</h2>"), page.index(">Leaderboard</h2>"), page.index(">By engine</h2>")
        self.assertLess(board, mapped)                                         # right under the leaderboard
        self.assertLess(mapped, engine)
        self.assertIn('Northpeak CRM <span class="chip x">not tracked</span>', page)
        self.assertIn('marmalade add-competitor "NAME"', page)
        md = report.markdown(m, research.plan(self.conn))
        self.assertIn("| Question | Visibility | Who AI named |", md)
        self.assertIn("Also named, not tracked yet: Northpeak CRM", md)

    def test_only_web_addresses_become_links(self):
        self.assertNotIn("<a", report._link("javascript:alert(1)"))
        self.assertIn('href="http://x.com/&quot;onmouseover=&quot;a"', report._link('http://x.com/"onmouseover="a'))
        self.assertIn('<a href="HTTPS://Example.com/a"', report._link("HTTPS://Example.com/a"))

    def test_what_the_engines_searched_and_cited_stays_text(self):
        day = self.conn.execute("select max(day) from answers").fetchone()[0]
        self.conn.execute("update answers set urls = ?, queries = ? where day = ? and answered = 1",
                          (json.dumps(["javascript:alert(1)", 'https://e.com/"><script>x()</script>']), json.dumps(["<script>q()</script>"]), day))
        self.conn.commit()
        m, page = self.page()
        self.assertNotIn("<script>x()", page)
        self.assertNotIn("<script>q()", page)
        self.assertNotIn('href="javascript', page)
        self.assertIn("Searched for: &lt;script&gt;q()&lt;/script&gt;", page)

    def test_a_first_look_lists_names_from_fewer_answers(self):
        rows = [{"text": "1. **Northpeak CRM** - simple", "engine": "chatgpt"}] * 2
        self.assertEqual([u["name"] for u in metrics.untracked(rows, self.cfg)], ["Northpeak CRM"])
        rows = [{"text": "1. **Northpeak CRM** - simple", "engine": "chatgpt"}] * 2 + [{"text": "No list here.", "engine": "gemini"}] * 120
        self.assertEqual(metrics.untracked(rows, self.cfg), [])                # a full scan wants 3 answers from 2 engines

    def test_long_answers_are_kept_to_a_line_end(self):
        text = "\n\n".join(f"Line {i} says something useful about the tools." for i in range(400))
        kept, cut = metrics._clip(text)
        self.assertTrue(cut)
        self.assertLessEqual(len(kept), 6000)
        self.assertTrue(kept.endswith("tools."))
        self.assertEqual(metrics._clip("short"), ("short", False))

    def test_counts_read_in_the_singular(self):
        self.assertEqual(report._n(1, "answer"), "1 answer")
        self.assertEqual(report._n(2, "answer"), "2 answers")
        self.assertEqual(research._cite(1, "quote"), "1 answer quotes")
        self.assertEqual(research._cite(3, "cite"), "3 answers cite")
        for a in research.plan(self.conn):
            self.assertNotRegex(a["why"], r"\b1 answers\b")


class AfterAScan(unittest.TestCase):
    """A scan ends by saying where the answers and the report are, with the command that opens the report."""
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        cfg, conn = demo.build(self.dir)
        conn.close()
        self.project = self.dir                                                  # demo.build writes the project right here
        for p in (mock.patch.dict(os.environ, TREG_TOKEN="test-key"),
                  mock.patch.object(scan, "run", lambda cfg, conn, only=None, judge=False, **kw: {"asked": 0, "answered": 0})):
            p.start()
            self.addCleanup(p.stop)

    def cli(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cli.main(list(argv))
        return code, out.getvalue(), err.getvalue()

    def test_the_scan_says_where_everything_is(self):
        (self.project / cli.REPORT).unlink(missing_ok=True)
        code, out, _ = self.cli("-C", str(self.project), "scan", "--engines", "chatgpt")
        self.assertEqual(code, 0)
        self.assertIn(f"Answers saved in {(self.project.resolve() / config.DB).as_posix()}.", out)
        self.assertIn(f"Report: {(self.project.resolve() / cli.REPORT).as_posix()}", out)
        self.assertIn(f"report --open", out)
        self.assertTrue((self.project / cli.REPORT).exists())                  # written by the scan itself

    def test_json_keeps_stdout_to_the_result(self):
        code, out, err = self.cli("-C", str(self.project), "scan", "--engines", "chatgpt", "--json")
        data = json.loads(out)
        self.assertEqual(data["db"], (self.project.resolve() / config.DB).as_posix())
        self.assertEqual(data["report"], (self.project.resolve() / cli.REPORT).as_posix())
        self.assertIn("Answers saved in", err)


if __name__ == "__main__":
    unittest.main()
