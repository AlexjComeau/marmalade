try:
    import tidy  # noqa: F401  (the run's temporary folders are removed when it ends)
except ImportError:                     # run as tests.test_x from the top folder
    from tests import tidy  # noqa: F401
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from marmalade import badge, cli, config, demo, metrics, schedule


def run(*argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = cli.main(list(argv))
    return code, out.getvalue()


class Badge(unittest.TestCase):
    """`marmalade badge`: a shields.io badge that says how often AI names you. Built from the demo project; no network."""

    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.cfg, self.conn = demo.build(self.dir)
        self.addCleanup(self.conn.close)

    def test_the_file_is_what_shields_reads_and_the_snippets_match_it(self):
        code, out = run("-C", self.dir, "badge")
        self.assertEqual(code, 0)
        d = json.loads((Path(self.dir) / badge.FILE).read_text(encoding="utf-8"))
        m = metrics.compute(self.conn, self.cfg, 30)
        pct = round(m["me"]["visibility"] * 100)
        self.assertEqual(d, {"schemaVersion": 1, "label": "named by AI", "message": f"{pct}% of answers", "color": "b85a00", "cacheSeconds": 3600})
        self.assertIn(f"https://img.shields.io/badge/named%20by%20AI-{pct}%25%20of%20answers-b85a00", out)     # the static badge
        self.assertIn("https://img.shields.io/endpoint?url=PUBLIC-ADDRESS-OF-marmalade-badge.json", out)       # the live one, address to fill in
        self.assertIn("](https://github.com/AlexjComeau/marmalade)", out)                                     # a click leads back here

    def test_the_live_address_comes_from_the_report_url_and_the_label_and_link_can_change(self):
        path = Path(self.dir) / config.CONFIG
        path.write_text(path.read_text(encoding="utf-8") + '\n[report]\nurl = "https://acme.github.io/ai/marmalade-report.html"\n', encoding="utf-8")
        code, out = run("-C", self.dir, "badge", "--label", "AI visibility", "--link", "https://acme.example/report", "--out", "out/badge.json")
        self.assertEqual(code, 0)
        self.assertIn("url=https%3A%2F%2Facme.github.io%2Fai%2Fmarmalade-badge.json", out)
        self.assertIn("](https://acme.example/report)", out)
        self.assertNotIn("PUBLIC-ADDRESS", out)
        self.assertEqual(json.loads((Path(self.dir) / "out" / "badge.json").read_text(encoding="utf-8"))["label"], "AI visibility")

    def test_dashes_and_underscores_survive_a_static_address(self):
        m = {"answers": 5, "me": {"visibility": 0.5}}
        self.assertEqual(badge.static_url(m, "AI-named_us"), "https://img.shields.io/badge/AI--named__us-50%25%20of%20answers-b85a00")
        self.assertEqual(badge.message({"answers": 0}), "no answers yet")

    def test_no_answers_means_no_badge_and_a_bad_name_is_refused(self):
        empty = tempfile.mkdtemp()
        run("-C", empty, "init", "--no-agents")
        with self.assertRaises(SystemExit):
            run("-C", empty, "badge")
        with self.assertRaises(SystemExit):
            run("-C", self.dir, "badge", "--out", "badge.svg")

    def test_the_scheduled_scan_writes_and_publishes_the_badge(self):
        text = schedule.github_workflow()
        self.assertIn("marmalade badge", text)
        self.assertIn("marmalade-badge.json", text.split("Keep the history")[1])
        self.assertIn("marmalade-badge.json", text.split("upload-artifact")[1])


if __name__ == "__main__":
    unittest.main()
