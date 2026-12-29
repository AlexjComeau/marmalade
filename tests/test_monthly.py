"""The monthly client report: the month's window, the written summary, the page, PDF printing and the agency run."""
try:
    import tidy  # noqa: F401
except ImportError:
    from tests import tidy  # noqa: F401
import contextlib
import datetime
import io
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from marmalade import cli, config, demo, monthly
from marmalade.agency import demo as agency_demo


def run(*argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
        code = cli.main([str(a) for a in argv])
    return code, out.getvalue()


class Window(unittest.TestCase):
    def test_last_full_month_and_month_to_date(self):
        self.assertEqual(monthly.month_range(None, datetime.date(2026, 12, 12))[:2], (datetime.date(2026, 11, 1), datetime.date(2026, 11, 30)))
        self.assertEqual(monthly.month_range("2026-12", datetime.date(2026, 12, 12))[1], datetime.date(2026, 12, 12))
        self.assertEqual(monthly.month_range("2026-02", datetime.date(2026, 12, 12))[1], datetime.date(2026, 2, 28))
        self.assertEqual(monthly.month_range(None, datetime.date(2026, 1, 5))[2], "December 2025")
        for bad in ("2026", "nov", "2026-13"):
            with self.assertRaises(SystemExit):
                monthly.month_range(bad, datetime.date(2026, 12, 12))
        with self.assertRaises(SystemExit):
            monthly.month_range("2027-01", datetime.date(2026, 12, 12))


class Page(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg, conn = demo.build(Path(tempfile.mkdtemp()) / "demo")
        cls.d = monthly.build(conn, cls.cfg)
        conn.close()

    def test_the_summary_says_the_month_in_numbers(self):
        story = " ".join(self.d["story"])
        self.assertIn("AI assistants named Lumen in", story)
        self.assertIn(self.d["label"], story)
        self.assertIn("brands tracked", story)
        # the demo's answers reach back about two months, so in a month's last days the month before the last full one has none
        if (self.d["m"].get("before") or {}).get("answers"):
            self.assertRegex(story, r"(up|down) \d+ points from \d+% the month before|, the same as the month before")

    def test_the_change_from_the_month_before_is_said_whatever_the_day(self):
        me = self.d["m"]["me"]["visibility"]
        m = {**self.d["m"], "before": {"answers": 500, "visibility": me - 0.10, "margin": 0.02}}
        self.assertRegex(monthly.narrative(m, "November 2026", [])[0], r", up 10 points from \d+% the month before \(a real change")
        m["before"] = {"answers": 500, "visibility": me + 0.01, "margin": 0.02}
        self.assertRegex(monthly.narrative(m, "November 2026", [])[0], r", down 1 points from \d+% the month before \(a small change")
        m["before"] = {"answers": 500, "visibility": me, "margin": 0.02}
        self.assertIn(", the same as the month before.", monthly.narrative(m, "November 2026", [])[0])
        m["before"] = {"answers": 0}
        self.assertNotIn("the month before", monthly.narrative(m, "November 2026", [])[0])

    def test_two_pages_light_and_branded(self):
        page = monthly.render(self.d, {"name": "Northlight Growth", "contact": "hello@northlight.example", "colour": "#0f766e", "whitelabel": True})
        self.assertIn("Northlight Growth", page)
        self.assertIn("hello@northlight.example", page)
        self.assertIn("--accent:#0f766e", page)
        self.assertNotIn("Made with Marmalade", page)
        self.assertIn('class="page2"', page)
        self.assertIn("@page{size:A4", page)
        self.assertIn("prefers-color-scheme:dark){:root{", page)
        self.assertEqual(page.count("{"), page.count("}"), "unbalanced CSS turns the rules after it off")
        self.assertNotIn('href="#q-', page)                         # printed: no links into a report it does not hold

    def test_pdf_uses_a_local_browser_or_says_none(self):
        with mock.patch.object(monthly, "browser", return_value=None):
            self.assertIsNone(monthly.pdf(Path(tempfile.mkdtemp()) / "x.html"))
        calls = []

        def fake(cmd, **kw):
            calls.append(cmd)
            Path(next(c for c in cmd if c.startswith("--print-to-pdf=")).split("=", 1)[1]).write_bytes(b"%PDF-1.4")
        page = Path(tempfile.mkdtemp()) / "m.html"
        page.write_text("<p>x</p>", encoding="utf-8")
        with mock.patch.object(monthly, "browser", return_value="/bin/chrome"):
            out = monthly.pdf(page, run=fake)
        self.assertEqual(out.suffix, ".pdf")
        self.assertIn("--headless=new", calls[0])
        self.assertTrue(any(c.startswith("--user-data-dir=") for c in calls[0]))

    def test_an_empty_month_says_so(self):
        root = Path(tempfile.mkdtemp())
        (root / "marmalade.toml").write_text('[brand]\nname = "Lumen"\ndomain = "lumen.example"\n\n[[prompt]]\ntext = "q"\n', encoding="utf-8")
        conn = config.db(root)
        d = monthly.build(conn, config.load(root))
        conn.close()
        self.assertEqual(d["story"], [f"No answers were stored for {d['label']}, so there is nothing to report yet."])
        self.assertIn(">-<", monthly.render(d))
        self.assertNotIn('class="page2"', monthly.render(d))


class Commands(unittest.TestCase):
    def test_project_command(self):
        base = Path(tempfile.mkdtemp())
        cfg, conn = demo.build(base / "demo")
        conn.close()
        with mock.patch.object(monthly, "browser", return_value=None):
            code, out = run("-C", cfg.root, "monthly", "--pdf")
        self.assertEqual(code, 0)
        self.assertIn("No Chrome, Edge, Chromium or Brave found", out)
        self.assertTrue(list(Path(cfg.root).glob("marmalade-monthly-*.html")))

    def test_agency_command_writes_every_client(self):
        root = Path(tempfile.mkdtemp())
        agency_demo.build(root)
        code, out = run("-C", root, "agency", "monthly")
        self.assertEqual(code, 0)
        made = list((root / "monthly").glob("*/*.html"))
        self.assertGreaterEqual(len(made), 5)
        self.assertIn("Monthly reports for", out)


if __name__ == "__main__":
    unittest.main()
