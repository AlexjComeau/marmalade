"""Report visuals: the question by engine heatmap and the visibility sparkline."""
try:
    import tidy  # noqa: F401
except ImportError:
    from tests import tidy  # noqa: F401
import re
import tempfile
import unittest
from pathlib import Path

from marmalade import demo, metrics, report


class Visuals(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cfg, conn = demo.build(Path(tempfile.mkdtemp()) / "demo")
        cls.cfg, cls.m = cfg, metrics.compute(conn, cfg, 30)
        cls.page = report.render(cls.m, [], None)
        conn.close()

    def test_grid_counts_every_answer_once(self):
        g = self.m["grid"]
        self.assertEqual(len(g["engines"]), 6)
        self.assertEqual(sum(c["n"] for r in g["rows"] for c in r["cells"].values()), self.m["answers"])
        first = g["rows"][0]
        self.assertEqual(first["prompt"], self.cfg.prompts[0]["text"])        # in marmalade.toml order
        cell = first["cells"]["chatgpt"]
        self.assertAlmostEqual(cell["visibility"], cell["named"] / cell["n"])

    def test_every_heatmap_cell_links_to_a_question_row(self):
        self.assertIn("Where AI names you", self.page)
        targets = set(re.findall(r'<a href="#(q-[0-9a-f]{10})"', self.page))
        rows = set(re.findall(r'<tr class="qr[^"]*" id="(q-[0-9a-f]{10})"', self.page))
        self.assertTrue(targets)
        self.assertLessEqual(targets, rows)

    def test_sparkline_in_the_visibility_tile(self):
        self.assertIn('class="spark"', self.page)
        self.assertEqual(report._spark([0.1, None]), "")
        self.assertIn("polyline", report._spark([0.1, 0.2, 0.15]))

    def test_one_engine_has_no_heatmap(self):
        m = dict(self.m, grid={"engines": ["chatgpt"], "rows": self.m["grid"]["rows"]})
        self.assertEqual(report._grid(m), "")


if __name__ == "__main__":
    unittest.main()
