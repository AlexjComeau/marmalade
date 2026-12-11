"""The gate: a pull request that makes the site worse for AI bots stops, and nothing else does."""
try:
    import tidy  # noqa: F401
except ImportError:
    from tests import tidy  # noqa: F401
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from marmalade import cli, demo, gate, research

GOOD = {"robots": (True, "allows AI bots"), "llms_txt": (True, "found"), "sitemap": (True, "found"), "schema": (False, "no JSON-LD")}


def run(*argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = cli.main(list(argv))
        except SystemExit as e:
            code = e.code if isinstance(e.code, int) else 1
            err.write(str(e))
    return code, out.getvalue(), err.getvalue()


def snap(checks=GOOD, vis=None, wrong=0, margin=0.05):
    m = {"me": {"answers": 40, "visibility": vis, "citation": 0.2, "margin": margin}, "accuracy": {"flags": [{}] * wrong}} if vis is not None else None
    return gate.snapshot("lumen.example", checks, m)


class Compare(unittest.TestCase):
    def test_no_baseline_stops_nothing(self):
        self.assertEqual(gate.compare(None, snap()), [])
        md = gate.markdown(snap(), None, [])
        self.assertTrue(md.startswith(gate.MARK))
        self.assertIn("no baseline yet", md)

    def test_a_check_that_broke_stops_and_one_that_never_passed_does_not(self):
        now = snap(dict(GOOD, robots=(False, "turns away GPTBot"), llms_txt=(None, "could not check")))
        found = gate.compare(snap(), now)
        codes = {f["code"]: f["stop"] for f in found}
        self.assertEqual(codes, {"robots_failed": True, "llms_txt_unchecked": False})
        self.assertTrue(gate.failed(found))
        self.assertIn("turns away GPTBot", found[-1]["text"] if found[-1]["code"] == "robots_failed" else found[0]["text"])
        fixed = gate.compare(snap(), snap(dict(GOOD, schema=(True, "Organization"))))
        self.assertEqual([(f["code"], f["stop"]) for f in fixed], [("schema_fixed", False)])

    def test_visibility_stops_only_past_the_noise_band(self):
        self.assertEqual(gate.compare(snap(vis=0.40), snap(vis=0.37)), [])
        found = gate.compare(snap(vis=0.40), snap(vis=0.30))
        self.assertEqual([(f["code"], f["stop"]) for f in found], [("visibility_fell", True)])
        self.assertEqual([f["code"] for f in gate.compare(snap(vis=0.30), snap(vis=0.40))], ["visibility_rose"])
        self.assertEqual([f["code"] for f in gate.compare(snap(vis=0.4), snap(vis=0.4, wrong=2))], ["wrong_fact"])

    def test_the_comment_shows_before_and_after(self):
        base, now = snap(vis=0.40), snap(dict(GOOD, robots=(False, "turns away GPTBot")), vis=0.40)
        md = gate.markdown(now, base, gate.compare(base, now))
        self.assertIn("something got worse", md)
        self.assertIn("| robots.txt | pass | fails |", md)
        self.assertIn("| Visibility | 40% | 40% (±5) |", md)
        self.assertIn("**Stops the gate.**", md)


class Command(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        patch = mock.patch.object(research, "audit_site", side_effect=lambda site: research.Audit(self.checks))
        patch.start()
        self.addCleanup(patch.stop)
        self.checks = dict(GOOD)
        self.addCleanup(setattr, research, "_resolve", research._resolve)
        research._resolve = lambda host, port, **kw: [(2, 1, 6, "", ("93.184.215.14", port))]

    def test_save_then_hold_a_change_against_it(self):
        code, out, _ = run("-C", self.dir, "gate", "lumen.example", "--save")
        self.assertEqual(code, 0)
        self.assertIn("Wrote", out)
        saved = json.loads((Path(self.dir) / gate.BASELINE).read_text(encoding="utf-8"))
        self.assertEqual(saved["checks"], {"robots": True, "llms_txt": True, "sitemap": True, "schema": False})
        self.assertEqual(run("-C", self.dir, "gate", "lumen.example")[0], 0)
        self.checks["robots"] = (False, "turns away GPTBot")
        md = Path(self.dir) / "comment.md"
        code, out, _ = run("-C", self.dir, "gate", "lumen.example", "--markdown", str(md))
        self.assertEqual(code, 2)
        self.assertIn("something got worse", out)
        self.assertNotIn("**", out)
        self.assertTrue(md.read_text(encoding="utf-8").startswith(gate.MARK))
        code, out, _ = run("-C", self.dir, "gate", "lumen.example", "--json")
        data = json.loads(out)
        self.assertEqual((code, data["passed"], data["findings"][0]["code"]), (2, False, "robots_failed"))

    def test_a_site_it_cannot_read_stops_with_a_reason(self):
        self.checks = {k: (None, "could not check: https://lumen.example/ answered 401") for k in GOOD}
        code, _, err = run("-C", self.dir, "gate", "lumen.example")
        self.assertEqual(code, 1)
        self.assertIn("answered 401", err)
        self.assertIn("behind a login", err)

    def test_no_site_and_no_project_says_what_to_do(self):
        code, _, err = run("-C", self.dir, "gate")
        self.assertEqual(code, 1)
        self.assertIn("Name the site", err)

    def test_in_a_project_it_reads_the_answers_too(self):
        cfg, conn = demo.build(Path(self.dir) / "brand")
        conn.close()
        code, out, _ = run("-C", str(cfg.root), "gate", "--save", "--json")
        self.assertEqual(code, 0)
        data = json.loads(out)
        self.assertEqual(data["site"], "lumen.example")
        self.assertGreater(data["answers"]["answers"], 0)
        self.assertEqual(run("-C", str(cfg.root), "gate")[0], 0)

    def test_a_broken_baseline_says_so(self):
        (Path(self.dir) / gate.BASELINE).write_text("not json", encoding="utf-8")
        code, _, err = run("-C", self.dir, "gate", "lumen.example")
        self.assertEqual(code, 1)
        self.assertIn("gate --save", err)


if __name__ == "__main__":
    unittest.main()
