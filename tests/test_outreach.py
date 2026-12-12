"""Outreach: cited third-party sites, who their answers name, the move for each, the map and the CSV."""
try:
    import tidy  # noqa: F401
except ImportError:
    from tests import tidy  # noqa: F401
import contextlib
import csv
import io
import json
import tempfile
import unittest
from pathlib import Path

from marmalade import cli, demo, metrics, outreach, report


class Outreach(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg, conn = demo.build(Path(tempfile.mkdtemp()) / "demo")
        cls.m = metrics.compute(conn, cls.cfg, 30)
        conn.close()
        cls.rows = outreach.targets(cls.m)

    def test_third_party_sites_only_with_targets_first(self):
        kinds = {r["kind"] for r in self.rows}
        self.assertFalse(kinds & {"own", "competitor"})
        flags = [r["target"] for r in self.rows]
        self.assertEqual(flags, sorted(flags, reverse=True))           # every target before every other site
        reddit = next(r for r in self.rows if r["domain"] == "reddit.com")
        self.assertTrue(reddit["target"])
        self.assertIn("thread", reddit["move"])
        self.assertGreater(reddit["leader_count"], reddit["you"])

    def test_map_and_report(self):
        svg = outreach.map_svg(self.m, self.rows)
        self.assertIn("<path", svg)
        self.assertIn('stroke="var(--accent)"', svg)                   # your lines in colour
        page = report.render(self.m, [], None)
        self.assertIn("Who the cited sites point to", page)
        self.assertEqual(outreach.map_svg(dict(self.m, board=self.m["board"][:1]), self.rows), "")

    def test_command_and_csv(self):
        out_csv = Path(tempfile.mkdtemp()) / "o.csv"
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            self.assertEqual(cli.main(["-C", str(self.cfg.root), "outreach", "--csv", str(out_csv)]), 0)
        self.assertIn("citations", buf.getvalue())
        with open(out_csv, encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        self.assertTrue(rows and rows[0]["work_first"] == "yes")
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            cli.main(["-C", str(self.cfg.root), "outreach", "--json"])
        self.assertIsInstance(json.loads(buf.getvalue()), list)

    def test_nothing_cited(self):
        self.assertIn("No third-party site", outreach.text([], "Lumen"))


if __name__ == "__main__":
    unittest.main()
