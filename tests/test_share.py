"""Win cards and the moving share chart: drawn from stored answers, and honest when a tool is missing."""
try:
    import tidy  # noqa: F401
except ImportError:
    from tests import tidy  # noqa: F401
import contextlib
import io
import re
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from marmalade import cli, demo, metrics, share


def run(*argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
        code = cli.main([str(a) for a in argv])
    return code, out.getvalue()


class Share(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = Path(tempfile.mkdtemp()) / "p"
        cls.cfg, cls.conn = demo.build(cls.root)
        cls.m = metrics.compute(cls.conn, cls.cfg, 90)

    def test_wins_come_from_the_latest_scan_and_quote_the_brand(self):
        found = share.wins(self.conn, self.cfg)
        self.assertTrue(found)
        self.assertEqual(len({d["day"] for d in found}), 1)
        svg, alt = share.win_svg(found[0], self.cfg)
        self.assertIn("Answers vary", svg)
        self.assertIn(" named ", svg)
        self.assertIn(f'fill="{share.ORANGE}">{self.cfg.brand.name}</tspan>', svg)
        self.assertIn("did not name", alt)

    def test_the_brand_is_marked_only_as_a_whole_word(self):
        out = share._marked("Lumenate is not Lumen, but lumen counts", "Lumen")
        self.assertEqual(out.count("<tspan"), 2)
        self.assertTrue(out.startswith("Lumenate"))

    def test_the_chart_samples_at_most_twelve_scans_and_keeps_the_ends(self):
        days, names, s = share.series(self.m, self.cfg)
        trend = [r["day"] for r in self.m["trend"]]
        self.assertLessEqual(len(days), share.MAX_SCANS)
        self.assertEqual((days[0], days[-1]), (trend[0], trend[-1]))
        self.assertEqual(names[0], self.cfg.brand.name)
        self.assertTrue(all(len(v) == len(days) for v in s.values()))

    def test_the_animated_chart_has_one_timeline_for_every_bar(self):
        svg, alt = share.chart_svg(self.m, self.cfg, "Share")
        days, names, _ = share.series(self.m, self.cfg)
        widths = re.findall(r'attributeName="width" values="([^"]+)" keyTimes="([^"]+)"', svg)
        self.assertEqual(len(widths), len(names))
        for values, times in widths:
            self.assertEqual(len(values.split(";")), len(times.split(";")))
            self.assertEqual(times.split(";")[-1], "1.0000")
        self.assertIn(self.cfg.brand.name, alt)

    def test_frames_cover_every_move_and_hold_the_end(self):
        stills = share.frames(self.m, self.cfg)
        days = share.series(self.m, self.cfg)[0]
        self.assertEqual(len(stills), 1 + (len(days) - 1) * share.TWEEN)
        self.assertEqual(stills[-1][1], days[-1])
        self.assertGreaterEqual(stills[-1][2], share.END)

    def test_no_video_without_chrome_or_ffmpeg_says_which_is_missing(self):
        with mock.patch.object(share.monthly, "browser", return_value=None), mock.patch.object(share.shutil, "which", return_value=None):
            made, why = share.video(self.m, self.cfg, "Share", self.root / "x")
        self.assertEqual(made, [])
        self.assertIn("ffmpeg", why)
        self.assertIn("Chrome", why)

    def test_the_commands_write_their_pages(self):
        with mock.patch.object(share.monthly, "browser", return_value=None), mock.patch.object(share.shutil, "which", return_value=None):
            code, out = run("-C", self.root, "card", "--wins")
            self.assertEqual(code, 0, out)
            self.assertIn("SVG only", out)
            self.assertTrue(list((self.root / "marmalade-wins").glob("*/index.html")))
            code, out = run("-C", self.root, "card", "--animate", "--out", "chart")
            self.assertEqual(code, 0, out)
            self.assertIn("No video:", out)
            self.assertTrue((self.root / "chart.html").exists() and (self.root / "chart.svg").exists())


if __name__ == "__main__":
    unittest.main()
