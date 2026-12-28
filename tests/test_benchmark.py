"""The benchmark line under the score, its data file and `scripts/benchmark.py` (no network)."""
try:
    import tidy  # noqa: F401
except ImportError:
    from tests import tidy  # noqa: F401
import contextlib
import csv
import importlib.util
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from marmalade import benchmark, ready, services

spec = importlib.util.spec_from_file_location("benchmark_script", Path(__file__).resolve().parents[1] / "scripts" / "benchmark.py")
script = importlib.util.module_from_spec(spec)
spec.loader.exec_module(script)


def row(site, **checks):
    """A batch CSV row for a site whose named checks are True (pass) or False (fix)."""
    return ready.row(site, {k: (v, "") for k, v in checks.items()})


def rows():
    """200 made-up sites: 150 with everything, 40 with no llms.txt, 10 that turn the answer bots away."""
    every = dict.fromkeys(("robots", "llms_txt", "sitemap", "description"), True)
    out = [row(f"a{i}.example", **every) for i in range(150)]
    out += [row(f"b{i}.example", **{**every, "llms_txt": False}) for i in range(40)]
    out += [row(f"c{i}.example", **{**every, "robots": False}) for i in range(10)]
    return out


class Made(unittest.TestCase):
    """A data file written by the script, loaded in place of the shipped one."""

    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.data = self.dir / "benchmark.json"
        self.made(rows() + [ready.row("down.example", {"robots": (None, "could not check")})])
        patch = mock.patch.object(benchmark, "PATH", self.data)
        patch.start()
        self.addCleanup(patch.stop)
        self.addCleanup(benchmark.load.cache_clear)
        benchmark.load.cache_clear()

    def made(self, some, listed=205, extra=()):
        paths = []
        for n, part in enumerate((some[::2], some[1::2])):
            paths.append(self.dir / f"scores-{n}.csv")
            with open(paths[-1], "w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=ready.COLUMNS)
                w.writeheader()
                w.writerows(part)
        with open(self.dir / "industry.csv", "w", newline="", encoding="utf-8") as f:
            csv.writer(f).writerows([("site", "industry")] + [(r["site"], "Tools" if r["site"].startswith("a") else "Toys") for r in some])
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            script.main([*map(str, paths), "--industry", str(self.dir / "industry.csv"), "--listed", str(listed), "--source", "Made-up sites.",
                         "--made", "2026-12-27", "--out", str(self.data), *extra])
        return out.getvalue()

    def test_the_file_holds_counts_and_no_site(self):
        text = self.data.read_text(encoding="utf-8")
        data = json.loads(text)
        self.assertNotIn(".example", text)
        self.assertEqual((data["listed"], data["scored"], sum(data["scores"]), len(data["scores"])), (205, 200, 200, 101))
        self.assertEqual(data["checks"]["llms_txt"], {"pass": 160, "fail": 40})
        self.assertEqual(data["weights"], benchmark.weights_hash())
        self.assertEqual(list(data["industries"]), ["Tools"], "only an industry with 100 scored sites or more")
        self.assertEqual(data["industries"]["Tools"]["sites"], 150)
        self.made(list(reversed(rows())) + [ready.row("down.example", {"robots": (None, "could not check")})])
        self.assertEqual(self.data.read_text(encoding="utf-8"), text, "the order of the rows does not change the file")

    def test_a_line_cut_off_mid_run_is_skipped(self):
        path = self.dir / "scores-0.csv"
        with open(path, "a", encoding="utf-8") as f:
            f.write("half.example,9")
        got, short = script.read([path])
        self.assertEqual(short, 1)
        self.assertNotIn("half.example", [r["site"] for r in got])

    def test_scores_made_under_other_weights_are_refused(self):
        wrong = rows()
        wrong[160]["score"] = wrong[160]["score"] - 1
        with self.assertRaises(SystemExit) as stop:
            self.made(wrong)
        self.assertIn("under today's weights", str(stop.exception))
        self.assertNotIn(".example", str(stop.exception))
        with self.assertRaises(SystemExit):
            self.made(rows(), listed=10)

    def test_the_sentence_rounds_down_and_claims_no_more_than_the_counts(self):
        low, mid = sorted({int(r["score"]) for r in rows()})[:2]
        self.assertEqual(benchmark.place(low - 1), "Lower than all 200 startup sites scored in December 2026.")
        self.assertEqual(benchmark.place(low), "Higher than none of the 200 startup sites scored in December 2026.")
        self.assertEqual(benchmark.place(mid), "Higher than 5% of the 200 startup sites scored in December 2026.")
        self.assertEqual(benchmark.place(100), "Higher than 25% of the 200 startup sites scored in December 2026.")
        self.assertEqual(benchmark.higher_than(mid), 0.05)
        self.assertEqual(benchmark.percent(1.0), 99)
        self.assertEqual(benchmark.percent(0.419), 41)
        self.assertEqual(benchmark.place(None), "")

    def test_common_checks_are_named_most_common_first(self):
        res = {"llms_txt": (False, ""), "robots": (False, ""), "sitemap": (False, ""), "description": (True, ""), "twins": (False, "")}
        self.assertEqual(benchmark.common(res), "Most of them pass these, and this site does not: sitemap (100%), robots.txt (95%), llms.txt (80%)")
        self.assertEqual(benchmark.common({"llms_txt": (False, "")}), "Most of them pass this, and this site does not: llms.txt (80%)")
        self.assertEqual(benchmark.common({"llms_txt": (True, ""), "robots": (None, "")}), "")

    def test_the_price_check_is_left_out_of_the_comparison(self):
        res = {"robots": (True, ""), "llms_txt": (False, "")}
        self.assertEqual(benchmark.score_of({**res, "pricing": (False, "")}), benchmark.score_of(res))
        self.assertIsNone(benchmark.pass_share("pricing"))

    def test_the_audit_text_and_json_carry_it_under_the_score(self):
        res = {"robots": (True, "AI bots are allowed"), "llms_txt": (False, "not found"), "sitemap": (False, "not found")}
        out = services.audit_text("q.example", res, project=True).splitlines()
        self.assertTrue(out[1].startswith("AI-readiness: "))
        self.assertTrue(out[2].startswith("Higher than ") or out[2].startswith("Lower than "), out[2])
        self.assertTrue(out[3].startswith("Most of them pass"), out[3])
        self.assertEqual(out[4], "")
        said = benchmark.as_json(res)
        self.assertEqual((said["sites"], said["made"], said["source"]), (200, "2026-12-27", "Made-up sites."))
        self.assertEqual(said["pass_share"], {"llms_txt": 80, "sitemap": 100})

    def test_without_a_usable_file_nothing_is_said(self):
        res = {"robots": (True, ""), "llms_txt": (False, "")}
        good = json.loads(self.data.read_text(encoding="utf-8"))
        for bad in (None, "not json", "[]", json.dumps({**good, "weights": "old"}), json.dumps({**good, "scored": 7})):
            if bad is None:
                self.data.unlink()
            else:
                self.data.write_text(bad, encoding="utf-8")
            benchmark.load.cache_clear()
            self.assertIsNone(benchmark.load(), bad)
            self.assertEqual((benchmark.lines(res), benchmark.as_json(res), benchmark.higher_than(50), benchmark.pass_share("robots")), ([], None, None, None))

    def test_a_changed_weight_or_cap_makes_the_file_stale(self):
        with mock.patch.dict(ready.CHECKS, {"llms_txt": (*ready.CHECKS["llms_txt"][:2], 23, ready.CHECKS["llms_txt"][3])}):
            benchmark.load.cache_clear()
            self.assertIsNone(benchmark.load())
        with mock.patch.object(ready, "CAPS", (("robots", 31), *ready.CAPS[1:])):
            benchmark.load.cache_clear()
            self.assertIsNone(benchmark.load())


class Shipped(unittest.TestCase):
    def test_the_shipped_file_matches_the_weights(self):
        if not benchmark.PATH.exists():
            self.skipTest("no benchmark.json: the audit prints no comparison")
        data = json.loads(benchmark.PATH.read_text(encoding="utf-8"))
        self.assertEqual(data["weights"], benchmark.weights_hash(), "ready.CHECKS weights or caps changed: score the sites again and run "
                         "scripts/benchmark.py (see docs/benchmark.md), or delete marmalade/benchmark.json.")
        benchmark.load.cache_clear()
        self.assertIsNotNone(benchmark.load(), "benchmark.json is unreadable: run scripts/benchmark.py again or delete the file")


if __name__ == "__main__":
    unittest.main()
