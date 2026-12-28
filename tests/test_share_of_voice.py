"""Share of voice: each tracked brand's part of all the times a tracked brand is named, so the board adds up to 100%.
Visibility is a share of answers; this is a share of mentions. Built from the demo project. No network, no spend."""
try:
    import tidy  # noqa: F401  (the run's temporary folders are removed when it ends)
except ImportError:                     # run as tests.test_x from the top folder
    from tests import tidy  # noqa: F401
import csv
import json
import re
import tempfile
import unittest
from pathlib import Path

from marmalade import config, demo, mcp, metrics, report, scan


class ShareOfVoice(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.cfg, self.conn = demo.build(self.dir)
        self.addCleanup(self.conn.close)

    def test_the_shares_add_up_to_100_percent(self):
        m = metrics.compute(self.conn, self.cfg, 30)
        scored = metrics.scored(metrics.window(self.conn, 30), self.cfg)
        mentions = sum(len(a["brands"]) for a in scored)                  # every time an answer names a tracked brand
        for s in m["board"]:
            self.assertAlmostEqual(s["sov"], sum(s["brand"] in a["brands"] for a in scored) / mentions, places=9)
        self.assertAlmostEqual(sum(s["sov"] for s in m["board"]), 1.0, places=9)
        self.assertGreater(sum(s["visibility"] for s in m["board"]), 1.0)  # answers name several brands, so visibility does not add up
        reply = mcp.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "get_overview", "arguments": {}}}, self.dir)
        board = json.loads(reply["result"]["content"][-2:][0]["text"])["board"]
        self.assertEqual([round(s["sov"], 9) for s in board], [round(s["sov"], 9) for s in m["board"]])    # the agent gets it too

    def test_no_brand_named_is_zero_for_everyone(self):
        self.assertEqual(metrics.share_of_voice([]), [])
        self.assertEqual([s["sov"] for s in metrics.share_of_voice([{"named": 0}, {"named": 0}])], [0.0, 0.0])
        self.conn.execute("update answers set brands = '[]'")
        self.conn.commit()
        m = metrics.compute(self.conn, self.cfg, 30)
        self.assertEqual([s["sov"] for s in m["board"]], [0.0] * len(self.cfg.brands))
        self.assertIn('<td class="n">0%</td>', report.render(m, [], []))
        self.assertIn("| 0% | 0% |", report.markdown(m, []))

    def test_the_report_shows_the_column_after_visibility(self):
        m = metrics.compute(self.conn, self.cfg, 30)
        page, md = report.render(m, [], []), report.markdown(m, [])
        self.assertIn('<th class="n">Visibility</th><th class="n">Share of voice</th><th class="n">Citation share</th>', page)
        self.assertIn(report.SOV_NOTE, page)
        self.assertIn("| # | Brand | Visibility | Share of voice | Citation share | Avg position |", md)
        self.assertIn(report.SOV_NOTE, md)
        for s in m["board"]:
            self.assertIn(f'<td class="n">{report.pct(s["visibility"])}</td><td class="n">{report.pct(s["sov"])}</td>', page)
            self.assertIn(f" | {report.pct(s['visibility'])} | {report.pct(s['sov'])} | ", md)
        self.assertIn("share of voice", report.SOV_NOTE.lower())
        self.assertNotIn(chr(0x2014), report.SOV_NOTE)                    # house style: no em dashes
        out = Path(tempfile.mkdtemp())
        report.export_csv(m, [], out)
        with open(out / "leaderboard.csv", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(list(rows[0])[:3], ["brand", "visibility", "share_of_voice"])
        self.assertAlmostEqual(sum(float(r["share_of_voice"]) for r in rows), 1.0, places=3)

    def test_with_no_competitor_tracked_it_shows_a_dash(self):
        path = Path(self.dir) / config.CONFIG                              # the demo with its competitors taken out
        path.write_text(re.sub(r"\[\[competitor\]\]\n(?:(?!\[).*\n?)*", "", path.read_text(encoding="utf-8")), encoding="utf-8")
        cfg = config.load(self.dir)
        scan.rescore(self.conn, cfg)
        m = metrics.compute(self.conn, cfg, 30)
        self.assertEqual([(s["brand"], s["sov"]) for s in m["board"]], [("Lumen", 1.0)])     # true, but it says nothing
        page, md = report.render(m, [], []), report.markdown(m, [])
        self.assertIn(f'<td class="n">{report.pct(m["me"]["visibility"])}</td><td class="n">-</td>', page)
        self.assertNotIn(report.SOV_NOTE, page)
        self.assertIn(f"| {report.pct(m['me']['visibility'])} | - |", md)
        self.assertNotIn(report.SOV_NOTE, md)
        out = Path(tempfile.mkdtemp())
        report.export_csv(m, [], out)
        with open(out / "leaderboard.csv", encoding="utf-8") as f:
            self.assertEqual(next(csv.DictReader(f))["share_of_voice"], "")


if __name__ == "__main__":
    unittest.main()
