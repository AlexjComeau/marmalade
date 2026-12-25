"""The split by who is asking: one row per persona among the scored answers, newcomer first, and a section in the
report only when the answers hold two or more personas. Built from the demo project. No network, no spend."""
try:
    import tidy  # noqa: F401  (the run's temporary folders are removed when it ends)
except ImportError:                     # run as tests.test_x from the top folder
    from tests import tidy  # noqa: F401
import tempfile
import unittest

from marmalade import config, demo, metrics, report, scan

NEWCOMER, SHOPPER, EXPERT = "Newcomer (new to the category)", "Shopper (comparing options)", "Expert"


class WhoIsAsking(unittest.TestCase):
    def setUp(self):
        self.cfg, self.conn = demo.build(tempfile.mkdtemp())
        self.addCleanup(self.conn.close)

    def counted(self, brand="Lumen"):
        """Scored answers per persona over the last 30 days, and how many of them name `brand`, read straight from the database."""
        lo, hi = metrics._since(30)
        rows = self.conn.execute("select persona, count(*), sum(brands like ?) from answers where answered = 1 and day between ? and ? "
                                 "and persona not in ('names_competitor', 'names_you') group by persona", (f'%"{brand}"%', lo, hi)).fetchall()
        return {p: (n, named) for p, n, named in rows}

    def test_two_personas_give_a_row_each_with_the_right_counts(self):
        self.conn.execute("update answers set persona = 'shopper' where persona = 'expert'")
        self.conn.commit()
        m = metrics.compute(self.conn, self.cfg, 30)
        want = self.counted()
        self.assertEqual(sorted(want), ["newcomer", "shopper"])
        self.assertEqual([(s["label"], s["answers"], s["named"]) for s in m["segments"]["persona"]],
                         [(NEWCOMER, *want["newcomer"]), (SHOPPER, *want["shopper"])])
        self.assertEqual(sum(s["answers"] for s in m["segments"]["persona"]), m["answers"])     # every scored answer, once
        page, md = report.render(m, [], []), report.markdown(m, [])
        self.assertIn(f'<h2 id="by-persona">By who is asking</h2><p class="note">{report.WHO_NOTE}</p>', page)
        self.assertIn("<th>Who is asking</th>", page)
        new = m["segments"]["persona"][0]
        self.assertIn(f'<tr><td>{NEWCOMER}</td><td class="n">{report.pct(new["visibility"])}</td>', page)
        self.assertNotIn("By who is asking", md)                           # the Markdown keeps only the engine split, as for intent and audience
        self.assertLess(page.index(">By engine</h2>"), page.index(">By who is asking</h2>"))
        self.assertNotIn(chr(0x2014), report.WHO_NOTE)                     # house style: no em dashes

    def test_the_demo_has_three_in_order_and_never_the_unscored_types(self):
        m = metrics.compute(self.conn, self.cfg, 30)
        self.assertTrue({"names_competitor", "names_you"} & {p["persona"] for p in self.cfg.prompts})    # asked, but never scored
        self.assertEqual([s["label"] for s in m["segments"]["persona"]], [NEWCOMER, SHOPPER, EXPERT])
        self.assertEqual(set(metrics.PERSONA_LABELS), set(config.PERSONAS) - set(config.UNSCORED))

    def test_one_persona_alone_shows_no_section(self):
        self.conn.execute("update answers set persona = 'newcomer' where persona in ('shopper', 'expert')")
        self.conn.commit()
        m = metrics.compute(self.conn, self.cfg, 30)
        self.assertEqual([s["label"] for s in m["segments"]["persona"]], [NEWCOMER])           # still computed, not shown
        page, md = report.render(m, [], []), report.markdown(m, [])
        for text in (page, md):
            self.assertNotIn("By who is asking", text)
            self.assertNotIn(report.WHO_NOTE, text)

    def test_named_by_nobody_folds_into_one_line(self):
        self.cfg.brand = config.Brand("Zorblax", "zorblax.example", own=True)
        scan.rescore(self.conn, self.cfg)
        m = metrics.compute(self.conn, self.cfg, 30)
        want = self.counted("Zorblax")
        line = (f"<h2 id=\"by-persona\">By who is asking</h2><p class=\"note\">No answer named you, whoever was asking. Answers: newcomer (new to the category) "
                f"{want['newcomer'][0]}, shopper (comparing options) {want['shopper'][0]}, expert {want['expert'][0]}.</p>")
        self.assertIn(line, report.render(m, [], []))


if __name__ == "__main__":
    unittest.main()
