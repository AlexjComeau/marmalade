"""The rival board: each rival's share, the questions it owns, its cited pages, and the noise band."""
try:
    import tidy  # noqa: F401
except ImportError:
    from tests import tidy  # noqa: F401
import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from marmalade import cli, demo, metrics, report, rivals


class Rivals(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg, conn = demo.build(Path(tempfile.mkdtemp()) / "demo")
        cls.m = metrics.compute(conn, cls.cfg, 30)
        conn.close()
        cls.rows = rivals.board(cls.m, cls.cfg)

    def test_rivals_by_share_with_what_they_own(self):
        order = [b["brand"] for b in self.m["board"] if b["brand"] != "Lumen"]
        self.assertEqual([r["brand"] for r in self.rows], sorted((r["brand"] for r in self.rows), key=order.index))
        self.assertLessEqual(len(self.rows), 3)
        top = self.rows[0]
        self.assertEqual(top["side"], "ahead")
        self.assertTrue(top["owns"])
        self.assertTrue(all(o["share"] - o["you"] >= rivals.OWN_GAP for o in top["owns"]))
        self.assertTrue(all("harborline.example" in p["url"] for p in top["pages"]))
        self.assertEqual(rivals.board(self.m), self.rows)                 # the report's path, from metrics alone

    def test_within_the_noise_is_even(self):
        m = dict(self.m, board=[dict(b, visibility=self.m["me"]["visibility"] + 0.001) if b["brand"] == "Pipewell" else b for b in self.m["board"]])
        self.assertEqual(next(r for r in rivals.board(m, self.cfg) if r["brand"] == "Pipewell")["side"], "even")

    def test_report_and_command(self):
        self.assertIn("Rival board", report.render(self.m, [], None))
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(cli.main(["-C", str(self.cfg.root), "rivals"]), 0)
        self.assertIn("Take first", out.getvalue())


if __name__ == "__main__":
    unittest.main()
