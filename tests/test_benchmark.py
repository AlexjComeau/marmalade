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

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("benchmark_script", ROOT / "scripts" / "benchmark.py")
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
        blocked = ready.row("cap.example", {k: (k != "robots", "") for k in ready.CHECKS})
        self.assertEqual(blocked["capped_by"], "robots")
        self.made([*rows(), blocked])
        with self.assertRaises(SystemExit) as stop:
            self.made([*rows(), {**blocked, "score": 31}])       # held at 30 by that cap, so 31 is not from these weights
        self.assertIn("under today's weights", str(stop.exception))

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
        self.assertEqual(benchmark.common(res), "Most sites pass these where it could be checked, and this site does not: sitemap (100%), robots.txt (95%), llms.txt (80%)")
        self.assertEqual(benchmark.common({"llms_txt": (False, "")}), "Most sites pass this where it could be checked, and this site does not: llms.txt (80%)")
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
        self.assertTrue(out[3].startswith("Most sites pass"), out[3])
        self.assertEqual(out[5], "", "the long line is wrapped onto a second one")
        said = benchmark.as_json(res)
        self.assertEqual((said["sites"], said["made"], said["source"]), (200, "2026-12-27", "Made-up sites."))
        self.assertEqual(said["pass_share"], {"llms_txt": 80, "sitemap": 100})

    def test_a_project_score_that_holds_the_price_check_says_which_score_is_compared(self):
        res = {"robots": (True, ""), "sitemap": (True, ""), "llms_txt": (False, ""), "pricing": (False, "")}
        shown, compared = ready.score(res)["score"], benchmark.score_of(res)
        self.assertNotEqual(shown, compared)
        said = " ".join(services.audit_text("q.example", res, project=True).split("\n\n")[0].splitlines()[1:])
        self.assertIn(f"AI-readiness: {shown} of 100 Without the price check, which none of those sites had, this site scores {compared}: "
                      f"{benchmark.place(compared)[0].lower()}{benchmark.place(compared)[1:]}", said)
        self.assertEqual(benchmark.as_json(res)["compared_score"], compared)
        self.assertEqual(benchmark.as_json(res)["higher_than"], benchmark.percent(benchmark.higher_than(compared)))
        passing = {**res, "llms_txt": (True, ""), "pricing": (True, "")}     # the price check that changes nothing
        self.assertEqual(benchmark.lines(passing)[0], benchmark.place(100))
        self.assertNotIn("Without the price check", " ".join(benchmark.lines(passing)))

    def test_no_line_under_the_score_is_over_99_characters(self):
        res = dict.fromkeys(ready.CHECKS, (False, ""))
        res["renders"] = (True, "")
        with mock.patch.object(benchmark, "pass_share", lambda key: 0.9):
            got = benchmark.lines(res)
        self.assertGreater(len(got), 2)
        self.assertEqual([x for x in got if len(x) > 99], [])

    def test_most_means_three_in_four_and_at_most_four_are_named(self):
        res = dict.fromkeys(("robots", "llms_txt", "sitemap", "description", "snippets", "schema"), (False, ""))
        with mock.patch.object(benchmark, "pass_share", {"robots": 0.75, "llms_txt": 0.7499}.get):
            self.assertEqual(benchmark.common(res).rsplit(": ", 1)[1], "robots.txt (75%)")
        with mock.patch.object(benchmark, "pass_share", lambda key: 0.9):
            self.assertEqual(benchmark.common(res).count("(90%)"), 4)

    def test_under_one_percent_is_said_as_such(self):
        few = [row("low.example", robots=True, llms_txt=False, sitemap=False, description=False)]
        many = [row(f"m{i}.example", robots=True, llms_txt=True, sitemap=False, description=False) for i in range(150)]
        self.made(few + many)
        benchmark.load.cache_clear()
        self.assertEqual(benchmark.place(int(many[0]["score"])), "Higher than fewer than 1% of the 151 startup sites scored in December 2026.")

    def test_a_damaged_file_costs_the_comparison_and_nothing_else(self):
        good = json.loads(self.data.read_text(encoding="utf-8"))
        res = {"robots": (True, ""), "llms_txt": (False, ""), "sitemap": (False, "")}
        over = [*good["scores"]]
        over[0], over[1] = over[0] - 3, over[1] + 3             # still adds up, with a negative count
        tools = good["industries"]["Tools"]
        damaged = {
            "a check that is a number": {"checks": {"sitemap": 5}}, "text counts": {"checks": {"sitemap": {"pass": "9", "fail": "1"}}},
            "a negative count": {"checks": {"sitemap": {"pass": 500, "fail": -400}}}, "a fraction": {"checks": {"sitemap": {"pass": 1.5, "fail": 1}}},
            "more judged than scored": {"checks": {"sitemap": {"pass": 200, "fail": 1}}}, "half a check": {"checks": {"sitemap": {"pass": 3}}},
            "checks as a list": {"checks": []}, "no checks": {"checks": None}, "scored as a fraction": {"scored": 200.0},
            "nothing scored": {"scored": 0, "scores": [0] * 101, "checks": {}}, "listed under scored": {"listed": 5}, "listed as text": {"listed": "205"},
            "a negative score count": {"scores": over}, "a score short": {"scores": good["scores"][:-1]}, "scores as text": {"scores": "x" * 101},
            "a huge count": {"listed": 10**400, "scored": 10**400, "scores": [10**400] + [0] * 100},
            "true for a version": {"version": True}, "another format": {"version": 2}, "no source": {"source": None}, "no version that scored": {"scored_with": 21},
            "a month 13": {"made": "2026-13-01"}, "a date as a number": {"made": 20261227}, "a short date": {"made": "20261227"},
            "industries as a list": {"industries": []}, "an industry that is text": {"industries": {"x": "y"}},
            "an industry that does not add up": {"industries": {"Tools": {**tools, "sites": 7}}},
            "an industry over the whole": {"industries": {"Tools": {**tools, "listed": 9999}}},
        }
        texts = {name: json.dumps({**good, **change}) for name, change in damaged.items()}
        texts |= {"no source key": json.dumps({k: v for k, v in good.items() if k != "source"}), "very deep": "[" * 200_000,
                  "very big": json.dumps({**good, "extra": "x" * 300_000}), "a number": "7", "NaN": '{"version": NaN}', "empty": ""}
        for name, text in texts.items():
            self.data.write_text(text, encoding="utf-8")
            benchmark.load.cache_clear()
            with self.subTest(name):
                self.assertIsNone(benchmark.load())
                self.assertEqual((benchmark.lines(res), benchmark.as_json(res)), ([], None))
                self.assertIn("AI-readiness: ", services.audit_text("q.example", res, project=True))
        self.data.write_bytes(b"\xff\xfe\x00")
        benchmark.load.cache_clear()
        self.assertIsNone(benchmark.load())

    def test_two_results_for_one_site_stop_the_script(self):
        with self.assertRaises(SystemExit) as stop:
            self.made([row("a.example", robots=True), row("z.example", robots=True), row("a.example", robots=False)])
        self.assertIn("two different results in these CSVs: 1.", str(stop.exception))
        self.assertNotIn("a.example", str(stop.exception))
        down = ready.row("a.example", {"robots": (None, "could not check")})
        for some in ([down, row("z.example", robots=True), row("a.example", robots=True)], [row("a.example", robots=True), row("z.example", robots=True), down]):
            self.made(some)             # a scored row beats an unscored one, whichever file comes first
            self.assertEqual(json.loads(self.data.read_text(encoding="utf-8"))["scored"], 2)

    def test_an_industry_keeps_its_listed_count_and_the_file_is_sorted(self):
        down = ready.row("a999.example", {"robots": (None, "could not check")})
        many = [row(f"z{i}.example", robots=True) for i in range(100)]
        self.made([*rows(), *many, down], listed=305)
        data = json.loads(self.data.read_text(encoding="utf-8"))
        self.assertEqual({k: (v["listed"], v["sites"]) for k, v in data["industries"].items()}, {"Tools": (151, 150), "Toys": (150, 150)})
        text = self.data.read_text(encoding="utf-8")
        self.assertLess(text.index('"Tools"'), text.index('"Toys"'))
        self.assertLess(text.index('"llms_txt"'), text.index('"robots"'))
        benchmark.load.cache_clear()
        self.assertIsNotNone(benchmark.load())

    def test_describe_prints_every_figure(self):
        out = self.made([*rows(), ready.row("down.example", {"robots": (None, "could not check")})], extra=("--describe", "--scored-with", "9.9.9"))
        self.assertIn("Scored with Marmalade 9.9.9 on 27 December 2026.", out)
        low, mid, high = sorted({int(r["score"]) for r in rows()})
        self.assertIn(f"| All | 205 | 200 | 5 | 2.4% | {low} | {mid} | {high} | {high} | {high} |", out)
        self.assertIn(f"| Tools | 150 | 150 | 0 | 0.0% | {high} | {high} | {high} | {high} | {high} |", out)
        scores = [0] * 101
        for n in (10, 20, 30, 40):
            scores[n] = 1
        self.assertEqual([script.at(scores, p) for p in (0, 0.25, 0.5, 0.75, 1)], [10, 10, 20, 30, 40])

    def test_the_list_of_sites_keeps_what_the_doc_says(self):
        def company(website, status="Active", industry="B2B"):
            return {"website": website, "status": status, "industry": industry}
        got = script.sites([company("https://www.One.example/x"), company("one.example"), company("two.example", "Public", ""), company("gone.example", "Inactive"),
                            company("https://github.com/some/thing"), company("app.vercel.app"), company("nodot"), company("caf\u00e9.example"),
                            company(""), company("http://[bad")])
        self.assertEqual(sorted(got), [("one.example", "B2B"), ("two.example", "Unspecified")])
        doc = (ROOT / "docs" / "benchmark.md").read_text(encoding="utf-8")
        self.assertEqual([h for h in script.NOT_OWN if f"`{h}`" not in doc], [], "the doc names every host the filter leaves out")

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

    def test_the_doc_states_the_figures_of_the_shipped_file(self):
        if not benchmark.PATH.exists():
            self.skipTest("no benchmark.json: the audit prints no comparison")
        data = json.loads(benchmark.PATH.read_text(encoding="utf-8"))
        doc = (ROOT / "docs" / "benchmark.md").read_text(encoding="utf-8")
        before, rest = doc.split("<!-- figures", 1)
        block, after = rest.split("<!-- /figures -->", 1)
        self.assertEqual(block.split("-->\n", 1)[1].strip(), script.describe(data), "docs/benchmark.md is behind marmalade/benchmark.json: "
                         "run scripts/benchmark.py with --describe and paste what it prints between the two figures comments.")
        for figure in (data["listed"], data["scored"]):
            if figure != data["listed"] or "--listed" not in after:         # the command that makes it again names the list's size
                self.assertNotIn(f"{figure:,}", before + after, "each figure appears once, in the block")


if __name__ == "__main__":
    unittest.main()
