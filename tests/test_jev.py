"""Grading with Jev: on by default, the model it used is kept, a namesake is not counted as a mention, the names an
answer lists are sorted into rivals and the rest, the report maps the competitors and says who graded it. No network."""
try:
    import tidy  # noqa: F401  (the run's temporary folders are removed when it ends)
except ImportError:                     # run as tests.test_x from the top folder
    from tests import tidy  # noqa: F401
import argparse
import json
import tempfile
import unittest

from marmalade import cli, config, demo, engines, metrics, report, research, scan, score


def answer(choices):
    return json.dumps({"model": "typesafe/jev-1.14-20261014", "answers": choices, "usage": {"cost": 0.00009}})


class Jev(unittest.TestCase):
    def setUp(self):
        self.cfg, self.conn = demo.build(tempfile.mkdtemp())
        self.addCleanup(self.conn.close)
        self.real = engines.call
        self.addCleanup(setattr, engines, "call", self.real)

    def test_grading_is_on_unless_switched_off(self):
        self.assertIn("judge = true", config.TEMPLATE)
        self.assertTrue(self.cfg.judge)
        ns = lambda **kw: argparse.Namespace(**dict({"judge": False, "no_judge": False}, **kw))
        self.assertTrue(cli._judge(ns(), self.cfg))
        self.assertFalse(cli._judge(ns(no_judge=True), self.cfg))
        self.cfg.judge = False
        self.assertFalse(cli._judge(ns(), self.cfg))
        self.assertTrue(cli._judge(ns(judge=True), self.cfg))
        self.assertGreater(scan.estimate(self.cfg, ["chatgpt"], 2, judge=True)[1], scan.estimate(self.cfg, ["chatgpt"], 2, judge=False)[1])

    def test_one_call_asks_everything_and_keeps_the_model(self):
        seen = {}

        def call(tool, payload, method, tag, **kw):
            seen.update(payload=payload)
            return answer({"mention_0": {"noul": 0.04}, "tone_0": {"choice": "neutral"}, "mention_1": {"noul": 0.98}, "tone_1": {"choice": "positive"},
                           "pick": {"choice": "b1"}, "other_0": {"choice": "rival"}, "other_1": {"choice": "partner"}, "other_2": {"choice": "banana"}}), 0.00009
        engines.call = call
        g, cost = engines.judge("Lumen", "", "Try Lumen or Harborline. **Northpeak CRM** syncs with **Gmail**.", named=["Lumen", "Harborline"],
                                question="best crm for a five person agency", domains={"Lumen": "lumen.example", "Harborline": "harborline.example"},
                                others=["Northpeak CRM", "Gmail", "Zed"])
        p = seen["payload"]
        self.assertEqual(p["model"], engines.JUDGE_MODEL)
        self.assertEqual(set(p["questions"]), {"mention_0", "tone_0", "mention_1", "tone_1", "pick", "other_0", "other_1", "other_2"})
        self.assertIn("<question>best crm for a five person agency</question>", p["state"])
        self.assertIn("- Lumen (lumen.example) (the brand this report is for)", p["state"])
        self.assertIn("an ordinary word, or a different company or product that happens to share the name", p["questions"]["mention_0"]["instructions"])
        self.assertEqual(g["model"], "typesafe/jev-1.14-20261014")
        self.assertEqual(g["mention"], {"Lumen": 0.04, "Harborline": 0.98})
        self.assertEqual(g["others"], {"Northpeak CRM": "rival", "Gmail": "partner"})            # a label it was not offered is dropped
        self.assertEqual(g["recommended"], "Harborline")
        engines.call = lambda *a, **k: (answer({"other_0": {"choice": "rival"}}), 0.00002)
        g, _ = engines.judge("Lumen", "", "Try **Northpeak CRM**.", named=[], others=["Northpeak CRM"])   # no tracked brand: only the names
        self.assertEqual(g, {"model": "typesafe/jev-1.14-20261014", "others": {"Northpeak CRM": "rival"}})
        self.assertEqual(engines.judge("Lumen", "", "Nothing here.", named=[], others=[]), (None, 0.0))   # nothing to ask, no call

    def test_a_namesake_is_not_a_mention(self):
        odds = {"mention": {"Lumen": 0.05, "Harborline": 0.9}}
        self.assertEqual(scan.meant(["Lumen", "Harborline"], odds, [], self.cfg), ["Harborline"])
        own = f"https://{self.cfg.brand.domain}/pricing"
        self.assertEqual(scan.meant(["Lumen", "Harborline"], odds, [own], self.cfg), ["Lumen", "Harborline"])   # it cites your site: it means you
        self.assertEqual(scan.meant(["Lumen"], {}, [], self.cfg), ["Lumen"])                                   # not graded: the name counts
        row = config.rows(self.conn, "select id, text from answers where brands like '%Lumen%' and answered = 1 order by day desc limit 1")[0]
        self.conn.execute("update answers set grade = ?, urls = '[]' where id = ?", (json.dumps(odds), row["id"]))
        self.conn.commit()
        scan.rescore(self.conn, self.cfg)                                   # a rescore keeps Jev's verdict
        brands = config.rows(self.conn, "select brands from answers where id = ?", (row["id"],))[0]["brands"]
        self.assertNotIn("Lumen", brands)
        m = metrics.compute(self.conn, self.cfg, 30)
        self.assertEqual(m["jev"]["namesakes"], {"Lumen": 1})
        self.assertIn("where a tracked name meant something else", report.render(m, research.plan(self.conn), []))

    def test_what_jev_left_out_does_not_sink_the_rest(self):
        engines.call = lambda *a, **k: (answer({"mention_0": {"noul": 0.9}, "tone_0": {"type": "refusal"}, "wrong_fact": {"noul": "maybe"}}), 0.00005)
        g, _ = engines.judge("Lumen", "Lumen costs $12.", "Lumen is fine.", named=["Lumen"])
        self.assertEqual(g["mention"], {"Lumen": 0.9})                     # kept, though tone and pick did not come back
        self.assertEqual(g["tones"], {})
        self.assertNotIn("recommended", g)
        self.assertNotIn("wrong_fact", g)

    def test_a_namesake_adds_nothing_to_tone_recommended_or_accuracy(self):
        stats = lambda answers: metrics._brand_stats(answers, self.cfg.brand)
        g = {"tones": {"Lumen": "positive"}, "recommended": "Lumen", "tone": "positive", "wrong_fact": 0.95, "mention": {"Lumen": 0.05}}
        ruled_out = {"brands": [], "urls": [], "grade": g}
        counted = {"brands": ["Lumen"], "urls": [], "grade": dict(g, mention={"Lumen": 0.99})}
        self.assertEqual((stats([ruled_out])["recommended"], stats([ruled_out])["positive"]), (0.0, None))
        self.assertEqual((stats([counted])["recommended"], stats([counted])["positive"]), (1.0, 1.0))
        row = config.rows(self.conn, "select id from answers where brands like '%Lumen%' and answered = 1 order by day desc limit 1")[0]
        self.conn.execute("update answers set brands = '[]', urls = '[]', grade = ? where id = ?", (json.dumps(g), row["id"]))
        self.conn.commit()
        flags = metrics.compute(self.conn, self.cfg, 30)["accuracy"]["flags"]
        self.assertNotIn(row["id"], [f["id"] for f in flags])               # not about you, so not your wrong fact

    def test_jev_grades_what_it_reads(self):
        long = "Harborline is a solid pick. " + "Filler about pipelines and inboxes. " * 200 + "Tallyrow also exists."
        seen = []
        grade = lambda brand, facts, text, tag, named=None, others=(), **kw: (seen.append(named), (None, 0.0))[1]
        ask = lambda engine, prompt, country, tag, **kw: (json.dumps({"result": {"text": long, "sources": []}}), 0.001)
        self.conn.execute("delete from answers")
        self.cfg.max_cost = 10
        scan.run(self.cfg, self.conn, only=["chatgpt"], judge=True, ask=ask, grade=grade, workers=1, log=lambda s: None, n=1)
        self.assertEqual(seen, [["Harborline"]])                            # Tallyrow comes after the part Jev reads
        self.assertIn("Tallyrow", config.rows(self.conn, "select brands from answers")[0]["brands"])   # and still counts

    def test_only_rivals_reach_the_also_named_list(self):
        text = "Top picks:\n1. **Northpeak CRM** - simple\n2. **Gmail** - for email"
        self.assertEqual(score.untracked_in(text, self.cfg.brands), ["Northpeak CRM", "Gmail"])
        rows = [{"text": text, "engine": e, "grade": {"others": {"Northpeak CRM": "rival", "Gmail": "partner"}}} for e in ("chatgpt", "gemini", "perplexity")]
        self.assertEqual([u["name"] for u in metrics.untracked(rows, self.cfg)], ["Northpeak CRM"])
        rows = [dict(r, grade=None) for r in rows]                          # not graded: every listed name counts, as before
        self.assertEqual([u["name"] for u in metrics.untracked(rows, self.cfg)], ["Gmail", "Northpeak CRM"])

    def test_the_first_report_maps_the_competitors(self):
        self.conn.execute("delete from answers where day < (select max(day) from answers)")      # a first look: one scan
        self.conn.commit()
        m = metrics.compute(self.conn, self.cfg, 30)
        cm = m["map"]
        self.assertGreaterEqual(len(cm["topics"]), 2)
        self.assertEqual([r["brand"] for r in cm["rows"] if r["own"]], ["Lumen"])
        self.assertTrue(all(0 <= v <= 1 for r in cm["rows"] for v in r["share"].values()))
        page = report.render(m, research.plan(self.conn), [])
        self.assertIn('<h2 id="map">Competitor map</h2>', page)
        self.assertIn('<table class="map">', page)
        self.assertIn("color-mix(in srgb,var(--s1)", page)                  # your row shaded in your colour
        md = report.markdown(m, research.plan(self.conn))
        self.assertIn("## Competitor map", md)
        self.assertIn("| Lumen (you) |", md)

    def test_the_docs_quote_what_jev_is_asked(self):
        from pathlib import Path
        doc = (Path(__file__).resolve().parent.parent / "docs" / "judging.md").read_text(encoding="utf-8")
        seen = {}
        engines.call = lambda tool, payload, method, tag, **kw: (seen.update(payload), ("{}", 0.0))[1]
        engines.judge("Lumen", "", "Try Lumen. **Northpeak CRM** too.", named=["Lumen"], others=["Northpeak CRM"])
        asked = seen["questions"]
        self.assertIn(f"`{engines.JUDGE_MODEL}`", doc)
        quote = "Answer no only when the word means something else there: an ordinary word, or a different company or product that happens to share the name."
        self.assertIn(quote, doc)
        self.assertIn(quote, asked["mention_0"]["instructions"])
        partner = "an integration, add-on, data source, marketplace or sales channel"
        self.assertIn(partner, doc)
        self.assertIn(partner, asked["other_0"]["criteria"]["partner"])
        self.assertIn(f"Under {int(engines.MENTION_MIN * 100)}%", doc)

    def test_the_report_says_jev_graded_it(self):
        m = metrics.compute(self.conn, self.cfg, 30)
        self.assertEqual(m["jev"]["model"], engines.JUDGE_MODEL)
        page = report.render(m, research.plan(self.conn), [])
        self.assertIn("graded by Jev 1.14", page)                 # the footer
        self.assertIn("Jev is a model from TypeSafe that grades every answer naming a tracked brand", page)  # the accuracy note
        self.assertIn("Recommended and Favourable come from", page)
        self.assertEqual(report._jev("typesafe/jev-1.13"), "Jev 1.13")
        self.assertEqual(report._jev(None), "Jev")


if __name__ == "__main__":
    unittest.main()
