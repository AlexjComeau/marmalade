"""`marmalade audit --vs`: your site beside others, check by check (made-up sites, no network)."""
try:
    import tidy  # noqa: F401
except ImportError:
    from tests import tidy  # noqa: F401
import _thread
import contextlib
import io
import json
import os
import signal
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

from marmalade import benchmark, cli, compare, config, ready, research

BODY = "<main><h1>Quillbase</h1><p>" + "A shared inbox for small teams that answer customers all day. " * 30 + "</p></main>"
HOME = ('<html><head><title>Quillbase | Shared inbox</title><meta name="description" content="A shared inbox for small teams.">'
        f"</head><body>{BODY}</body></html>")


def get(url, timeout=20, ua=None, into=None, limit=None, local=False):
    """mine.example has a sitemap and no llms.txt; the rivals have llms.txt and no sitemap; shut.example turns everyone away."""
    host, _, path = url.removeprefix("https://").partition("/")
    if host == "gone.example":
        return 404, ""
    if host == "shut.example":
        return 403, ""
    if path == "":
        return 200, HOME
    if path == "robots.txt":
        return 200, "User-agent: *\nAllow: /\n"
    if path == "llms.txt" and host != "mine.example":
        return 200, "# Rival\n\n> A shared inbox for teams.\n"
    if path == "sitemap.xml" and host == "mine.example":
        return 200, "<urlset><url><loc>https://mine.example/</loc></url></urlset>"
    return 404, ""


class Vs(unittest.TestCase):
    def setUp(self):
        here = os.getcwd()
        self.dir = Path(tempfile.mkdtemp())
        os.chdir(self.dir)
        self.addCleanup(os.chdir, here)
        self.asked = []
        real = research.audit_site

        def audit(domain):
            self.asked.append(domain)
            return real(domain, get=get)
        for target, name, value in ((research, "_public", lambda url: "private" not in url), (research, "audit_site", audit)):
            patch = mock.patch.object(target, name, value)
            patch.start()
            self.addCleanup(patch.stop)

    def run_cli(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cli.main(list(argv))
        return code, out.getvalue()

    def project(self, *competitors):
        text = '[brand]\nname = "Mine"\ndomain = "mine.example"\n\n[scan]\n'
        for name, domain in competitors:
            text += f'\n[[competitor]]\nname = "{name}"\ndomain = "{domain}"\n'
        (self.dir / "marmalade.toml").write_text(text + '\n[[prompt]]\ntext = "Which shared inbox should a small team use?"\n', encoding="utf-8")

    def test_a_table_and_the_two_lists(self):
        code, out = self.run_cli("audit", "mine.example", "--vs", "rival.example", "shut.example")
        self.assertEqual(code, 0)
        self.assertIn("  mine.example (you)\n  rival.example\n  shut.example\n", out)
        llms = next(line for line in out.splitlines() if line.startswith("  llms.txt "))
        self.assertEqual(llms.split(), ["llms.txt", "FIX", "pass", "-"])
        theirs, yours = out.split("They pass and you fail:")[1].split("You pass and they fail:")
        self.assertIn("llms.txt: rival.example", theirs)
        self.assertIn("fix: `marmalade llms-txt mine.example`", theirs)
        self.assertIn("sitemap: rival.example", yours)
        self.assertNotIn("shut.example", theirs + yours)
        self.assertIn("Could not check shut.example: https://shut.example/ answered 403.", out)
        self.assertEqual(sorted(self.asked), ["mine.example", "rival.example", "shut.example"])

    def test_no_line_is_over_99_characters_with_five_long_names(self):
        names = [f"a-very-long-product-name-{i}.example" for i in range(5)]
        code, out = self.run_cli("audit", names[0], "--vs", *names[1:])
        self.assertEqual([x for x in out.splitlines() if len(x) > 99], [])
        header = out.split("AI-readiness")[0].splitlines()[-1].split()
        self.assertEqual(header[0], "you")
        self.assertEqual(len(set(header)), 5, header)

    def test_the_json_carries_every_site(self):
        code, out = self.run_cli("audit", "mine.example", "--vs", "rival.example", "shut.example", "private.example", "--json")
        data = json.loads(out)
        self.assertEqual([c["site"] for c in data["sites"]], ["mine.example", "rival.example", "shut.example", "private.example"])
        self.assertEqual([c["score"] is None for c in data["sites"]], [False, False, True, True])
        self.assertIn("does not resolve", data["sites"][3]["why"])
        self.assertNotIn("private.example", self.asked, "an address that is not public is never asked")
        self.assertIn("llms_txt", [x["check"] for x in data["they_pass_you_fail"]])

    def test_your_own_site_unread_leaves_the_lists_out(self):
        code, out = self.run_cli("audit", "shut.example", "--vs", "rival.example")
        self.assertIn("Your site could not be checked", out)
        self.assertNotIn("They pass", out)

    def test_in_a_project_the_tracked_competitors_are_the_rivals(self):
        self.project(("Rival", "rival.example"), ("Nameless", ""), *[(f"R{i}", f"r{i}.example") for i in range(4)])
        code, out = self.run_cli("audit", "--vs")
        self.assertEqual(code, 0)
        self.assertIn("mine.example (you)", out)
        self.assertIn("Left out, because marmalade.toml gives no site: Nameless.", out)
        self.assertIn("Left out, because 4 sites is the most for one table: r3.example.", out)
        self.assertNotIn("r3.example", self.asked)
        self.asked.clear()
        self.run_cli("audit", "--vs", "other.example")
        self.assertEqual(sorted(self.asked), ["mine.example", "other.example"])

    def test_the_plain_audit_json_gains_one_key_only(self):
        with mock.patch.object(benchmark, "as_json", lambda results: None):
            without = json.loads(self.run_cli("audit", "mine.example", "--json")[1])
        with mock.patch.object(benchmark, "as_json", lambda results: {"sites": 3}):
            data = json.loads(self.run_cli("audit", "mine.example", "--json")[1])
        self.assertEqual(data.pop("benchmark"), {"sites": 3})
        self.assertEqual(data, without)

    def test_what_is_refused(self):
        for argv, said in ((("audit", "--vs", "rival.example"), "Name your own site"),
                           (("audit", "mine.example", "--vs"), "Name the sites to compare with"),
                           (("audit", "mine.example", "--vs", "www.mine.example"), "other than your own"),
                           (("audit", "mine.example", "--vs", "a.example", "b.example", "c.example", "d.example", "e.example"), "up to 4 sites"),
                           (("audit", "mine.example", "--vs", "a.example", "--kit", "k"), "without --kit"),
                           (("audit", "mine.example", "--vs", "a.example", "--batch", "s.txt"), "without --batch"),
                           (("audit", "mine.example", "--vs", "a.example", "--badge"), "without --badge")):
            with self.assertRaises(SystemExit) as stop:
                self.run_cli(*argv)
            self.assertIn(said, str(stop.exception), argv)
        self.project(("Nameless", ""))
        with self.assertRaises(SystemExit) as stop:
            self.run_cli("audit", "--vs")
        self.assertIn("No competitor in marmalade.toml has a site", str(stop.exception))
        self.assertEqual(self.asked, [])

    def test_a_project_reads_each_site_at_the_folder_the_config_gives(self):
        (self.dir / "marmalade.toml").write_text(
            '[brand]\nname = "Mine"\ndomain = "bigco.example"\npath = "/products/mine"\n\n[scan]\n'
            '\n[[competitor]]\nname = "R"\ndomain = "vendor.example"\npath = "/products/x"\n'
            '\n[[competitor]]\nname = "S"\ndomain = "vendor.example"\npath = "/products/y"\n'
            '\n[[prompt]]\ntext = "Which shared inbox should a small team use?"\n', encoding="utf-8")
        self.run_cli("audit")
        plain, self.asked[:] = list(self.asked), []
        out = self.run_cli("audit", "--vs")[1]
        self.assertEqual(plain, ["bigco.example/products/mine"])
        self.assertEqual(sorted(self.asked), sorted([*plain, "vendor.example/products/x", "vendor.example/products/y"]))
        self.assertIn("  vendor.example/products/y\n", out)
        self.asked.clear()
        self.run_cli("audit", "--vs", "other.example/shop/")       # typed with a slash, a folder is kept, as for a plain audit
        self.assertEqual(sorted(self.asked), [*plain, "other.example/shop"])

    def test_a_competitor_that_cannot_be_asked_gets_a_column_and_a_reason(self):
        self.project(("Hidden", "private.example"), ("Typo", "nodot"), ("Rival", "rival.example"))
        data = json.loads(self.run_cli("audit", "--vs", "--json")[1])
        self.assertEqual(sorted(self.asked), ["mine.example", "rival.example"])
        why = {c["site"]: c["why"] for c in data["sites"]}
        self.assertIn("does not resolve", why["private.example"])
        self.assertIn("not a site name", why["nodot"])

    def test_nothing_is_saved_to_the_project(self):
        self.project(("Rival", "rival.example"))
        before = (self.dir / "marmalade.toml").read_bytes()
        self.run_cli("audit", "--vs")
        self.assertEqual(sorted(p.name for p in self.dir.iterdir()), ["marmalade.toml"])     # not even an empty database
        conn = config.db(self.dir)
        self.addCleanup(conn.close)
        tables = [r[0] for r in conn.execute("select name from sqlite_master where type = 'table' and name not like 'sqlite_%'")]
        self.assertTrue(tables)
        self.assertEqual({t: n for t in tables if (n := conn.execute(f"select count(*) from {t}").fetchone()[0])}, {})
        self.assertEqual((self.dir / "marmalade.toml").read_bytes(), before)
        self.run_cli("audit")           # the plain audit does save, so the count above would have caught it
        self.assertTrue(any(conn.execute(f"select count(*) from {t}").fetchone()[0] for t in tables))

    def test_a_site_that_cannot_be_read_has_no_verdicts_and_no_path_hint(self):
        out = self.run_cli("audit", "mine.example", "--vs", "gone.example", "shut.example")[1]
        rows = [x for x in out.split("Could not check")[0].splitlines() if x.startswith("  ") and x.split()[-1] in ("pass", "FIX", "-")]
        self.assertGreater(len(rows), 5)
        self.assertEqual({x.split()[-1] for x in rows} | {x.split()[-2] for x in rows}, {"-"})
        self.assertNotIn("marmalade.toml", out)
        self.assertIn("None of the other sites could be checked", out)
        self.assertNotIn("They pass", out)

    def test_the_table_and_its_notes_say_where_each_score_sits_and_what_holds_it(self):
        out = self.run_cli("audit", "mine.example", "--vs", "rival.example")[1]
        ranked = next(x for x in out.splitlines() if x.startswith("Higher than, of startups"))
        self.assertEqual(len([w for w in ranked.split() if w.endswith("%")]), 2, ranked)
        self.assertIn("Higher than: the share of", out)
        blocked = {**dict.fromkeys(ready.CHECKS, (True, "")), "robots": (False, "blocks")}
        said = compare.text(compare.build(["a.example", "b.example"], {"a.example": blocked, "b.example": {"robots": (True, "")}}))
        self.assertIn('a.example is held at 30 until "robots.txt" is fixed.', said)

    def test_under_one_percent_is_not_shown_as_none(self):
        made = compare.build(["a.example", "b.example"], {s: {"robots": (True, ""), "llms_txt": (False, "")} for s in ("a.example", "b.example")})
        with mock.patch.object(benchmark, "higher_than", lambda score: 0.001):
            self.assertIn("<1%", compare.text(made))

    def test_long_names_and_commands_stay_under_100_characters(self):
        mine = "a-rather-long-organisation-name.github.io/and-a-rather-long-project-name"
        others = [f"{mine[:-2]}-{i}" for i in range(4)]
        fails = dict.fromkeys(ready.CHECKS, (False, ""))
        passes = dict.fromkeys(ready.CHECKS, (True, ""))
        out = compare.text(compare.build([mine, *others], {mine: fails, **dict.fromkeys(others, passes)}))
        self.assertEqual([x for x in out.splitlines() if len(x) > 99], [])
        self.assertIn(f"  marmalade twins {mine}/ --full\n", out, "a command is whole, so it can be pasted")
        self.assertTrue(out.startswith(f"{mine} beside 4 other sites,\n    checked the same way\n"), out[:200])

    def test_a_cut_header_shows_two_dots_and_a_few_sites_get_wider_columns(self):
        one = {"robots": (True, "")}
        sites = [f"s{i}.example" for i in range(4)] + ["quillbase.net.example"]
        header = lambda names: compare.text(compare.build(names, dict.fromkeys(names, one))).split("AI-readiness")[0].splitlines()[-1].split()
        self.assertIn("quillbase..", header(sites))
        self.assertIn("quillbase.net.example", header([sites[0], "quillbase.net.example"]))

    def test_a_site_named_twice_is_said_to_be_counted_once(self):
        out = self.run_cli("audit", "mine.example", "--vs", "rival.example", "WWW.rival.example", "www.mine.example")[1]
        self.assertEqual(sorted(self.asked), ["mine.example", "rival.example"])
        self.assertIn("counted once: www.rival.example, www.mine.example.", out)

    def test_each_site_is_named_as_it_finishes(self):
        err = io.StringIO()
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
            cli.main(["audit", "mine.example", "--vs", "rival.example"])
        self.assertIn("Finished rival.example (", err.getvalue())
        self.assertIn(" of 2).", err.getvalue())

    def test_every_other_flag_of_the_audit_is_refused(self):
        for flags in (["--csv", "x.csv"], ["--csv", ""], ["--repo", "r"], ["--training", "block"], ["--all"], ["--pages", "5"], ["--pages", "0"]):
            with self.subTest(flags), self.assertRaises(SystemExit) as stop:
                self.run_cli("audit", "mine.example", "--vs", "rival.example", *flags)
            self.assertIn(f"without {flags[0]}", str(stop.exception))
        self.assertEqual(self.asked, [])

    def test_in_a_project_it_says_the_price_check_is_left_out(self):
        self.project(("Rival", "rival.example"))
        self.assertIn("The price check is left out here", self.run_cli("audit", "--vs")[1])


class Workers(unittest.TestCase):
    def test_two_folders_of_one_host_are_read_one_at_a_time(self):
        running, most = [], []

        def check(site):
            running.append(site)
            time.sleep(0.05)
            most.append(len(running))
            running.remove(site)
            return {}
        self.assertEqual(list(compare.audit(["h.example/a", "www.h.example/b", "h.example"], check)), ["h.example/a", "www.h.example/b", "h.example"])
        self.assertEqual(max(most), 1)

    def test_different_hosts_are_read_at_once(self):
        together = threading.Barrier(5, timeout=5)

        def check(site):
            together.wait()                     # breaks, and is reported, unless all five are running together
            return {"robots": (True, site)}
        failed, finished = {}, []
        got = compare.audit([f"{i}.example" for i in range(5)], check, failed=failed, done=lambda site, n: finished.append(n))
        self.assertEqual(failed, {})
        self.assertEqual(finished, [1, 2, 3, 4, 5])
        self.assertEqual(got["3.example"], {"robots": (True, "3.example")})

    def test_one_site_that_raises_does_not_lose_the_others(self):
        def check(site):
            if site == "b.example":
                raise ValueError("odd page")
            return {"robots": (True, "")}
        failed = {}
        got = compare.audit(["a.example", "b.example"], check, failed=failed)
        self.assertEqual(got, {"a.example": {"robots": (True, "")}, "b.example": {}})
        self.assertEqual(failed, {"b.example": "the check stopped with an error (ValueError: odd page)"})
        made = compare.build(["a.example", "b.example"], got, failed)
        self.assertEqual(made["sites"][1]["why"], failed["b.example"])

    def test_a_slow_site_is_left_after_the_deadline(self):
        stop = threading.Event()
        self.addCleanup(stop.set)
        failed, began = {}, time.monotonic()
        got = compare.audit(["a.example", "b.example"], lambda s: stop.wait(10 if s == "b.example" else 0) and {} or {"robots": (True, "")},
                            failed=failed, longest=0.5)
        self.assertLess(time.monotonic() - began, 5)
        self.assertEqual(got["b.example"], {})
        self.assertEqual(failed, {"b.example": "it was not finished after 0.5 seconds"})

    def test_ctrl_c_stops_without_waiting_for_the_sites(self):
        if signal.getsignal(signal.SIGINT) is not signal.default_int_handler:
            self.skipTest("Ctrl-C is switched off for this process (a shell does that to a job it starts in the background)")
        stop = threading.Event()
        self.addCleanup(stop.set)
        press = threading.Timer(0.3, _thread.interrupt_main)
        self.addCleanup(press.cancel)
        began = time.monotonic()
        press.start()
        with self.assertRaises(KeyboardInterrupt):
            compare.audit(["a.example", "b.example"], lambda s: stop.wait(10) and {})
        self.assertLess(time.monotonic() - began, 5)


if __name__ == "__main__":
    unittest.main()
