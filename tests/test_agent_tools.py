"""The agent tools for every page, rivals, picks, the watch and the fix: what they return, and that none of them
spends, posts or writes outside the project. No network: the pages are made up."""
try:
    import tidy  # noqa: F401
except ImportError:
    from tests import tidy  # noqa: F401
import contextlib
import datetime
import io
import json
import os
import re
import shlex
import shutil
import sqlite3
import subprocess
import tempfile
import threading
import unittest
import urllib.request
from pathlib import Path
from unittest import mock

from marmalade import cli, compare, config, engines, fix, mcp, metrics, notify, ready, research, services, sweep, watch

HOME = "https://lumen.example"
TOML = """[brand]
name = "Lumen"
domain = "lumen.example"
packages = ["lumen-sdk"]

[[competitor]]
name = "Bolt"
domain = "bolt.example"
packages = ["bolt-sdk"]

[[competitor]]
name = "Nosite"
"""
# what a shell would act on if a command were built without quoting: each `touch` would leave a file behind
SHELL = "a b;`touch RAN1`$(touch RAN2)'q\""
KEY = "0123456789abcdef0123456789abcdef"


def page(title, words=80, extra=""):
    return f"<html><head><title>{title}</title>{extra}</head><body><p>{' '.join([title] * words)}</p></body></html>"


def web(overrides=None):
    """A stand-in for research._get and _get_page: two made-up sites; anything else is 404."""
    pages = {HOME + "/": page("home"), HOME + "/robots.txt": "User-agent: *\nAllow: /\n",
             HOME + "/sitemap.xml": f"<urlset><url><loc>{HOME}/</loc></url><url><loc>{HOME}/about</loc></url>"
                                    f"<url><loc>{HOME}/hidden</loc></url></urlset>",
             HOME + "/about": page("about"), HOME + "/hidden": page("hidden", extra='<meta name="robots" content="noindex">'),
             "https://bolt.example/": page("bolt"), "https://bolt.example/llms.txt": "# Bolt\n\n- [a](https://bolt.example/a)\n"}
    pages.update(overrides or {})

    def get(url, timeout=20, local=False, ua=None, limit=None, into=None):
        text = pages.get(url)
        return (200, text) if text is not None else (404, "")
    return get


def tree(folder):
    return {p.relative_to(folder).as_posix(): p.read_bytes() for p in sorted(Path(folder).rglob("*"))
            if p.is_file() and not p.name.endswith(("-wal", "-shm"))}              # SQLite's side files: reading one leaves them behind


def texts(value):
    """Every text in a reply, however deep."""
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for v in value.values():
            yield from texts(v)
    elif isinstance(value, list):
        for v in value:
            yield from texts(v)


class Project(unittest.TestCase):
    """A project in a temp folder with the network replaced and a made-up home folder. Every way to spend, post or leave
    the machine is a stand-in that writes the call down, and each test ends by checking that none was made: a stand-in
    that only raised would be swallowed by code that carries on after a failed post."""

    def setUp(self):
        self.base = Path(tempfile.mkdtemp()).resolve()
        self.dir, self.home = self.base / "project", self.base / "home"
        self.dir.mkdir()
        self.home.mkdir()
        (self.dir / config.CONFIG).write_text(TOML, encoding="utf-8")
        env = mock.patch.dict(os.environ, {"HOME": str(self.home), "USERPROFILE": str(self.home)})
        env.start()
        self.addCleanup(env.stop)
        self.serve()
        self.outside = []
        self.patch(research, "_public", lambda url: True)
        for target, name in ((engines, "ask"), (notify, "post"), (notify, "post_all"), (watch, "deliver"), (urllib.request, "urlopen")):
            self.patch(target, name, self.written_down(f"{target.__name__}.{name}"))
        self.addCleanup(lambda: self.assertEqual(self.outside, [], "a tool spent, posted or left this machine"))

    def written_down(self, what):
        def stand_in(*a, **k):
            self.outside.append(what)
            raise OSError(f"{what} was called")
        return stand_in

    def patch(self, target, name, new):
        p = mock.patch.object(target, name, new)
        p.start()
        self.addCleanup(p.stop)

    def serve(self, overrides=None, get=None):
        """Point the audit and the every-page read at the made-up sites."""
        get = get or web(overrides)
        self.get = get
        audit, every = REAL_AUDIT, REAL_SWEEP
        for target, name, new in ((research, "_get", get), (research, "_get_page", lambda url, **k: (*get(url), {})),
                                  (research, "audit_site", lambda domain, **k: audit(domain, get=get)),
                                  (sweep, "sweep", lambda site, **k: every(site, get=get, wait=lambda s: None, **k))):
            self.patch(target, name, new)

    def call(self, name, **args):
        r = mcp.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": name, "arguments": args}}, str(self.dir))["result"]
        text = r["content"][-2:][0]["text"]
        return text if r["isError"] else json.loads(text)

    def meta(self, key):
        conn = config.db(self.dir)
        try:
            return config.get_meta(conn, key)
        finally:
            conn.close()

    def set_meta(self, key, value):
        conn = config.db(self.dir)
        config.set_meta(conn, key, value)
        conn.commit()
        conn.close()

    def no_file_named(self, *names):
        """Nothing a shell would have made is anywhere in the test's folders."""
        self.assertEqual([p.name for p in self.base.rglob("*") if p.name in names], [])

    def in_a_shell(self, command):
        """Run a returned command in a real shell, with `marmalade` replaced by a function that prints its arguments ->
        those arguments, or None on a machine with no `sh`. Whatever else the shell found in the text would run too."""
        if os.name == "nt" or not shutil.which("sh"):
            return None
        done = subprocess.run(["sh", "-c", 'marmalade() { for a in "$@"; do printf "%s\\n" "$a"; done; }\n' + command],
                              cwd=self.base, capture_output=True, text=True, timeout=60)
        self.assertEqual((done.returncode, done.stderr), (0, ""), command)
        return done.stdout.splitlines()


REAL_AUDIT, REAL_SWEEP = research.audit_site, sweep.sweep


class SiteCheck(Project):
    def test_the_benchmark_comes_with_the_score(self):
        out = self.call("run_site_check")
        self.assertIn("readiness", out)
        self.assertEqual(set(out["benchmark"]) >= {"higher_than", "sites", "made", "source", "pass_share"}, True, out["benchmark"])
        self.assertNotIn("pages_read", out)

    def test_all_pages_names_the_pages_with_a_problem(self):
        out = self.call("run_site_check", all_pages=True)
        got = out["pages_read"]
        self.assertEqual((got["listed"], got["with_a_problem"]), (3, 1))
        self.assertEqual([p["url"] for p in got["pages"]], [HOME + "/hidden"])
        self.assertIn("noindex", got["pages"][0]["findings"]["noindex"])
        self.assertEqual((got["pages_left_out"], got["stopped"], got["partial"]), (0, False, False))
        conn = config.db(self.dir)
        self.addCleanup(conn.close)
        self.assertIn(HOME + "/about", [r[0] for r in conn.execute("select url from pages")])

    def test_pages_caps_the_read_and_a_long_list_is_cut(self):
        got = self.call("run_site_check", all_pages=True, pages=1)["pages_read"]
        self.assertEqual((got["cut"], got["limit"]), (True, 1))
        self.patch(mcp, "PAGE_ROWS", 0)
        got = self.call("run_site_check", all_pages=True)["pages_read"]
        self.assertEqual((got["pages"], got["pages_left_out"]), ([], 1))

    def test_the_tool_reads_fewer_pages_than_the_command_and_a_larger_number_is_held_to_the_most(self):
        asked = []
        self.patch(sweep, "sweep", lambda site, **k: asked.append(k) or REAL_SWEEP(site, get=self.get, wait=lambda s: None, **k))
        for pages, limit in ((None, 100), (10 ** 9, 500), (500, 500), (501, 500), (7, 7), (0, 1), (-3, 1)):
            asked.clear()
            got = self.call("run_site_check", all_pages=True, **({} if pages is None else {"pages": pages}))["pages_read"]
            self.assertEqual((asked[0]["limit"], got["limit"]), (limit, limit), pages)
        self.assertEqual((mcp.PAGES, mcp.MOST_PAGES), (100, 500))
        listed = mcp.TOOLS["run_site_check"]
        self.assertIn("100 unless told, 500 at most", listed[0])
        self.assertEqual((listed[1]["pages"]["default"], listed[1]["pages"]["description"]), (100, "with all_pages: the most pages to read, 1 to 500"))
        self.assertEqual((sweep.DEFAULT_PAGES, sweep.MOST_PAGES), (500, 5000))      # the command keeps its own

    def test_bad_arguments_are_refused(self):
        self.assertIn("all_pages", self.call("run_site_check", pages=10))
        self.assertIn("true or false", self.call("run_site_check", all_pages="yes"))
        self.assertIn("whole number", self.call("run_site_check", all_pages=True, pages="many"))

    def test_a_site_that_cannot_be_read_lists_no_pages(self):
        self.patch(research, "audit_site", lambda domain: {"llms_txt": (None, "could not check: no answer")})
        self.assertIsNone(self.call("run_site_check", all_pages=True)["pages_read"])

    def test_the_report_holds_the_same_list_after_the_command_and_after_the_tool(self):
        def kept():
            found = self.meta("pages_read")
            conn = config.db(self.dir)
            shown = metrics.compute(conn, config.load(self.dir), 30).get("swept")       # what the report draws its section from
            conn.execute("delete from meta where key = 'pages_read'")
            conn.commit()
            conn.close()
            self.assertEqual(shown, found)
            return found
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(cli.main(["-C", str(self.dir), "audit", "--all"]), 0)
        by_command = kept()
        self.assertIsNone(self.meta("pages_read"))
        self.call("run_site_check", all_pages=True)
        by_tool = kept()
        self.assertEqual(by_tool, by_command)
        self.assertEqual((by_tool["site"], by_tool["counts"], [p["url"] for p in by_tool["pages"]]), ("lumen.example", {"noindex": 1}, [HOME + "/hidden"]))
        self.assertIn("In a project it saves what it read", mcp.TOOLS["run_site_check"][0])


class Clock:
    """Time that is counted and never slept: a stand-in page moves it on."""

    def __init__(self):
        self.now, self.asked, self.lock = 0.0, [], threading.Lock()

    def __call__(self):
        return self.now

    def spend(self, seconds, url):
        with self.lock:
            self.asked.append((self.now, url))
            self.now += seconds


def big_site(n):
    pages = {f"{HOME}/p{i}": page(f"p{i}") for i in range(n)}
    return pages, {**pages, HOME + "/sitemap.xml": "<urlset>" + "".join(f"<url><loc>{u}</loc></url>" for u in pages) + "</urlset>"}


class OutOfTime(Project):
    """The page read has 45 seconds in the tool. Each made-up page takes ten on a counted clock, one request at a time, so
    what is asked for and when is exact."""

    def setUp(self):
        super().setUp()
        self.patch(sweep, "AT_ONCE", 1)
        self.clock, self.waits = Clock(), []
        self.pages, served = big_site(60)
        self.serve(served)                                          # the audit before it reads at no cost: only the page read is timed

        def slow(url, **k):
            if url in self.pages:
                self.clock.spend(10, url)
            return self.get(url)
        self.slow, self.sent = slow, {}
        self.patch(sweep, "sweep", lambda site, **k: self.sent.update(k) or REAL_SWEEP(site, get=slow, wait=self.waits.append, clock=self.clock, **k))

    def test_the_tool_stops_asking_at_45_seconds_and_says_how_far_it_got(self):
        got = self.call("run_site_check", all_pages=True)["pages_read"]
        self.assertEqual((mcp.PAGE_SECONDS, self.sent["deadline"]), (45, 45))
        self.assertEqual([t for t, _ in self.clock.asked], [0, 10, 20, 30, 40])        # nothing was asked for once the time was up
        self.assertIs(got["partial"], True)
        self.assertEqual(got["stopped"], "Stopped after 5 of 60 pages: the 45 seconds this read is given ran out. The other 55 were not tried.")
        self.assertEqual((got["listed"], got["read"], got["cut"], got["limit"]), (60, 5, True, 100))
        self.assertIn(got["stopped"], got["notes"])
        self.assertIs(self.meta("pages_read")["whole"], False)                         # the report does not call it the whole site
        for said in ("asks for no more of them once 45 seconds have passed", "partial true and stopped saying how many of the pages found were read",
                     "`marmalade audit --all` in a terminal"):
            self.assertIn(said, " ".join(mcp.TOOLS["run_site_check"][0].split()))

    def test_without_a_deadline_the_read_goes_to_the_end_and_never_looks_at_the_clock(self):
        def no_clock():
            raise AssertionError("the clock was read")
        r = REAL_SWEEP("lumen.example", get=self.slow, wait=self.waits.append, clock=no_clock)
        self.assertEqual((r["read"], r["stopped"], r["cut"], r["partial"]), (60, False, False, False))
        self.assertEqual(self.clock.now, 600)

    def test_a_read_that_ends_as_the_time_does_is_not_called_stopped(self):
        r = REAL_SWEEP("lumen.example", limit=3, get=self.slow, wait=self.waits.append, deadline=30, clock=self.clock)
        self.assertEqual((r["read"], r["stopped"], self.clock.now), (3, False, 30))
        self.assertFalse([n for n in r["notes"] if n.startswith(sweep.STOPPED)])

    def test_no_pause_outlasts_the_time_left(self):
        def busy(url, **k):
            return (429, "") if url in self.pages else self.get(url)

        def wait(seconds):
            self.waits.append(seconds)
            self.clock.now += seconds
        asked = []
        r = REAL_SWEEP("lumen.example", get=lambda url, **k: asked.append((self.clock.now, url)) or busy(url), wait=wait, deadline=15, clock=self.clock)
        self.assertEqual(self.waits, [1, 10, 1, 3])                    # the last pause is cut to the three seconds that were left
        self.assertEqual(self.clock.now, 15)
        self.assertTrue(all(t < 15 for t, _ in asked), asked)
        self.assertTrue(r["stopped"])
        self.assertEqual(len([n for n in r["notes"] if n.startswith(sweep.STOPPED) and "the 15 seconds this read is given ran out" in n]), 1)

    def test_the_sitemaps_stop_at_the_deadline_too(self):
        parts = {f"{HOME}/sitemap-{i}.xml": f"<urlset><url><loc>{HOME}/p{i}</loc></url></urlset>" for i in range(30)}
        index = "<sitemapindex>" + "".join(f"<sitemap><loc>{u}</loc></sitemap>" for u in parts) + "</sitemapindex>"
        get = web({**self.pages, **parts, HOME + "/sitemap.xml": index})

        def slow(url, **k):
            self.clock.spend(10 if "sitemap" in url else 0, url)
            return get(url)
        r = REAL_SWEEP("lumen.example", get=slow, wait=self.waits.append, deadline=45, clock=self.clock)
        # robots.txt, the index and four of its thirty sitemaps: then the time is up, and not even the home page is asked for
        self.assertEqual([t for t, _ in self.clock.asked], [0, 0, 10, 20, 30, 40])
        self.assertEqual((r["listed"], r["read"], r["partial"], r["stopped"]), (4, 0, True, True))
        self.assertIn("The time for this read ran out while the sitemaps were being read, so pages may be missing from this list.", r["notes"])


class Compare(Project):
    def test_the_table_comes_back_as_data(self):
        out = self.call("compare_sites", sites=["bolt.example"])
        self.assertEqual([c["site"] for c in out["sites"]], ["lumen.example", "bolt.example"])
        self.assertTrue(out["sites"][0]["you"])
        self.assertIn("llms_txt", [r["check"] for r in out["they_pass_you_fail"]])
        self.assertIn("price check", " ".join(out["notes"]))
        self.assertNotIn("Not finished", " ".join(out["notes"]))

    def test_without_sites_the_tracked_competitors_are_used_and_one_without_a_site_is_named(self):
        out = self.call("compare_sites")
        self.assertEqual([c["site"] for c in out["sites"]], ["lumen.example", "bolt.example"])
        self.assertIn("Nosite", " ".join(out["notes"]))

    def test_another_first_site_and_a_rival_that_is_no_site(self):
        out = self.call("compare_sites", site="bolt.example", sites=["lumen.example", "rival", "www.bolt.example"])
        self.assertEqual([c["site"] for c in out["sites"]], ["bolt.example", "lumen.example", "rival"])
        self.assertIsNone(out["sites"][2]["score"])
        self.assertIn("not a site name", out["sites"][2]["why"])
        self.assertIn("counted once", " ".join(out["notes"]))

    def test_refusals(self):
        self.assertIn("up to 4", self.call("compare_sites", sites=[f"r{i}.example" for i in range(5)]))
        self.assertIn("list of sites", self.call("compare_sites", sites="bolt.example"))
        self.assertIn("other than your own", self.call("compare_sites", sites=["lumen.example"]))
        self.patch(research, "_public", lambda url: False)
        self.assertIn("private or local", self.call("compare_sites", site="10.0.0.1", sites=["bolt.example"]))

    def test_a_tracked_competitor_on_a_private_address_is_not_read(self):
        asked, get = [], web()
        self.serve(get=lambda url, **k: asked.append(url) or get(url))
        self.patch(research, "_public", lambda url: "bolt.example" not in url)
        out = self.call("compare_sites")
        self.assertTrue([u for u in asked if "lumen.example" in u])
        self.assertEqual([u for u in asked if "bolt.example" in u], [])
        self.assertEqual((out["sites"][1]["site"], out["sites"][1]["score"]), ("bolt.example", None))
        self.assertIn("not a public site", out["sites"][1]["why"])

    def test_it_waits_45_seconds_and_names_the_sites_that_were_not_finished(self):
        sent = {}

        def audit(sites, failed=None, **k):         # compare.audit after its time is up: the first site finished, the others did not
            sent.update(k)
            failed.update({s: f"{compare.SLOW}{k['longest']:g} seconds" for s in sites[1:]})
            return {s: (REAL_AUDIT(s, get=self.get) if s == sites[0] else {}) for s in sites}
        self.patch(compare, "audit", audit)
        out = self.call("compare_sites", sites=["bolt.example", "slow.example"])
        self.assertEqual((mcp.COMPARE_SECONDS, sent["longest"]), (45, 45))
        self.assertEqual([(c["site"], c["score"] is None, c["why"]) for c in out["sites"][1:]],
                         [("bolt.example", True, "it was not finished after 45 seconds"), ("slow.example", True, "it was not finished after 45 seconds")])
        self.assertIn("Not finished after 45 seconds, so not compared: bolt.example, slow.example. In a terminal, `marmalade audit --vs` waits up to 180 seconds.",
                      out["notes"])
        self.assertIn("It waits 45 seconds at most", mcp.TOOLS["compare_sites"][0])

    def test_a_site_still_being_read_at_the_end_gets_the_reason_the_tool_looks_for(self):
        held, failed = threading.Event(), {}
        self.addCleanup(held.set)
        got = REAL_COMPARE(["slow.example"], check=lambda site: held.wait(60) and {}, failed=failed, longest=0)
        self.assertEqual((got, failed), ({"slow.example": {}}, {"slow.example": "it was not finished after 0 seconds"}))
        self.assertTrue(failed["slow.example"].startswith(compare.SLOW))


REAL_COMPARE = compare.audit


def answer(conn, engine, prompt, text, day=None):
    conn.execute("insert into answers (day, prompt, engine, answered, text, brands, urls, queries, country) values (?, ?, ?, 1, ?, '[]', '[]', '[]', '')",
                 (day or datetime.date.today().isoformat(), prompt, engine, text))
    conn.commit()


class Picks(Project):
    def test_the_stored_picks_for_a_period(self):
        conn = config.db(self.dir)
        answer(conn, "claude_code", "how do I send a form", "Run this:\n```bash\npip install bolt-sdk\n```")
        answer(conn, "chatgpt", "how do I send a form", "```bash\npip install oldthing\n```", (datetime.date.today() - datetime.timedelta(days=90)).isoformat())
        conn.close()
        out = self.call("read_picks")
        self.assertEqual(out["days"], 30)
        self.assertEqual([(p["package"], p["owner"]) for p in out["coding_agents"]["packages"]], [("bolt-sdk", "Bolt")])
        self.assertEqual(out["others"]["packages"], [])
        self.assertEqual([p["package"] for p in self.call("read_picks", days=180)["others"]["packages"]], ["oldthing"])

    def test_no_answers_is_not_an_error(self):
        self.assertEqual(self.call("read_picks")["answers"], 0)


BLOCKED = {HOME + "/robots.txt": "User-agent: GPTBot\nUser-agent: OAI-SearchBot\nDisallow: /\n"}
HOOKS = {"SLACK_WEBHOOK_URL": "https://hooks.slack.example/x", "MARMALADE_SLACK_WEBHOOK": "https://hooks.slack.example/y",
         "DISCORD_WEBHOOK_URL": "https://discord.example/api/webhooks/z", "TEAMS_WEBHOOK_URL": "https://teams.example/w"}


class Watched(Project):
    def setUp(self):
        super().setUp()
        self.patch(watch, "WAIT", 0)

    def watched(self):
        """What a `marmalade watch` run leaves in the project today."""
        self.set_meta("watch", watch.run("lumen.example")["state"])


class Changes(Watched):
    def test_a_break_is_reported_and_left_for_the_watch_to_announce(self):
        self.watched()
        before = self.meta("watch")
        self.serve(BLOCKED)
        files = tree(self.base)
        (self.dir / ".env").write_text("".join(f"{k}={v}\n" for k, v in HOOKS.items()), encoding="utf-8")
        with mock.patch.dict(os.environ, HOOKS):
            self.assertTrue(notify.webhooks(), "the project has a webhook, so a post would have somewhere to go")
            out = self.call("check_site_changes")
        self.assertEqual(self.outside, [])                         # nothing was handed to a webhook, and nothing tried to send
        self.assertEqual(([r["key"] for r in out["broke"]], out["alert"], out["posted"], out["recorded"]), (["robots"], True, [], False))
        self.assertNotIn("hooks.slack", json.dumps(out))
        self.assertEqual(self.meta("watch"), before)
        (self.dir / ".env").unlink()
        self.assertEqual(tree(self.base), files)
        self.assertEqual([r["key"] for r in self.call("check_site_changes")["broke"]], ["robots"])

    def test_without_a_watch_it_is_a_first_look_and_none_is_started(self):
        out = self.call("check_site_changes")
        self.assertEqual((out["first"], out["alert"], out["recorded"]), (True, False, False))
        self.assertIn("marmalade watch", out["note"])
        self.assertIsNone(self.meta("watch"))

    def test_the_stand_ins_would_catch_a_post(self):
        with self.assertRaises(OSError):
            notify.post("https://hooks.slack.example/x", {})
        with self.assertRaises(OSError):
            watch.deliver({}, {"slack": "https://hooks.slack.example/x"})
        self.assertEqual(self.outside, ["marmalade.notify.post", "marmalade.watch.deliver"])
        self.outside.clear()


def git(folder, *args):
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t.example", "-c", "commit.gpgsign=false", "-c", "maintenance.auto=false",
                    "-c", "gc.auto=0", *args], cwd=folder, check=True, capture_output=True)


def repository(folder, files):
    folder.mkdir(parents=True)
    for name, text in files.items():
        (folder / name).write_text(text, encoding="utf-8")
    git(folder, "init", "-q")
    git(folder, "add", "-A")
    git(folder, "commit", "-qm", "one")
    return folder


@unittest.skipUnless(shutil.which("git"), "git is not installed")
class Repository(Watched):
    """A project beside the git repository of its site's code."""

    def setUp(self):
        super().setUp()
        self.repo = repository(self.base / "site", {"index.html": page("home")})


class Fixes(Repository):

    def spy(self):
        """Every real call into fix.run, and every folder walked, from here on."""
        runs, walked, real, walk = [], [], fix.run, os.walk
        self.patch(fix, "run", lambda *a, **k: runs.append((a, k)) or real(*a, **k))
        # on Windows, removing the empty folder fix hands git as its hooks folder is itself a walk: that one reads nobody's code
        def spied(top, **k):
            if "marmalade-no-hooks-" not in str(top):
                walked.append(str(top))
            return walk(top, **k)
        self.patch(os, "walk", spied)
        return runs, walked

    def test_the_plan_is_shown_and_nothing_is_written(self):
        files = tree(self.base)
        runs, _ = self.spy()
        out = self.call("plan_site_fixes", repo=str(self.repo), dry_run=False, no_branch=True, undo=True, branch="main", root="/")
        self.assertEqual([(k["dry_run"], sorted(k)) for _, k in runs], [(True, ["dry_run", "key", "training"])])
        self.assertTrue(out["dry_run"])
        self.assertIn("llms.txt", [w["path"] for w in out["written"]])
        self.assertEqual(shlex.split(out["apply"]), ["marmalade", "-C", str(self.dir), "fix", "--repo", str(self.repo)])
        after = tree(self.base)
        self.assertEqual({k: v for k, v in after.items() if k.startswith("site/")}, {k: v for k, v in files.items() if k.startswith("site/")})
        self.assertEqual(sorted(set(after) - set(files)), [])                            # reading makes no database

    def test_a_dry_run_names_no_commit_no_undo_and_no_branch(self):
        out = self.call("plan_site_fixes", repo=str(self.repo))
        self.assertEqual(sorted(out), ["already", "apply", "blockers", "dry_run", "evidence", "framework", "indexnow_key", "left", "notes", "repo", "score",
                                       "site", "then", "written"])
        self.assertEqual(out["then"], "Show this plan to the person. After their yes, run the command in apply.")
        said = json.dumps(out)
        for word in ("git add", "git commit", "open a pull request", "--undo", fix.BRANCH):
            self.assertNotIn(word, said)
        described = mcp.TOOLS["plan_site_fixes"][0]
        for key in out:
            self.assertRegex(described, rf"\b{key}\b")

    def test_the_command_for_the_projects_own_site_runs_in_the_project_and_writes_the_key_the_plan_showed(self):
        (self.dir / config.CONFIG).write_text(TOML.replace('name = "Lumen"', 'name = "Lumen Co"'), encoding="utf-8")     # "Lumen" alone is the demo
        self.set_meta("indexnow", {"key": KEY, "site": "lumen.example"})
        out = self.call("plan_site_fixes", repo=str(self.repo))
        self.assertEqual(out["indexnow_key"], KEY)
        self.assertIn(f"{KEY}.txt", [w["path"] for w in out["written"]])
        self.assertFalse([n for n in out["notes"] if "IndexNow" in n])
        self.assertEqual(shlex.split(out["apply"]), ["marmalade", "-C", str(self.dir), "fix", "--repo", str(self.repo)])
        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            self.assertEqual(cli.main([*shlex.split(out["apply"])[1:], "--json"]), 0)
        real = json.loads(said.getvalue())
        self.assertFalse(real["dry_run"])
        self.assertEqual(sorted(w["path"] for w in real["written"]), sorted(w["path"] for w in out["written"]))
        self.assertEqual((self.repo / f"{KEY}.txt").read_text(encoding="utf-8").strip(), KEY)
        self.assertEqual(self.meta("indexnow"), {"key": KEY, "site": "lumen.example"})

    def test_a_site_that_is_named_keeps_its_folder_in_the_command_and_gets_a_key_of_its_own(self):
        self.set_meta("indexnow", {"key": KEY, "site": "lumen.example"})
        self.serve({HOME + "/docs/": page("docs"), "https://bolt.example/docs/": page("bolt docs")})
        for typed, site in (("lumen.example/docs/", "lumen.example/docs"), ("https://bolt.example/docs/", "bolt.example/docs")):
            out = self.call("plan_site_fixes", repo=str(self.repo), site=typed, training="block")
            self.assertEqual(out["site"], site)
            words = shlex.split(out["apply"])
            self.assertEqual(words, ["marmalade", "fix", site + "/", "--repo", str(self.repo), "--training", "block"])
            self.assertEqual(services.site_arg(words[2], "fix"), site)                 # `fix` reads the command's site as the one that was planned
            self.assertNotEqual(out["indexnow_key"], KEY)
            self.assertIn("The real run makes its own IndexNow key, so the key file it writes will have another name than the one shown here.", out["notes"])

    def test_a_named_site_that_holds_what_a_shell_acts_on_is_quoted(self):
        get = web()
        self.serve(get=lambda url, **k: (200, page("bolt")) if url.startswith("https://bolt.example/") and url.endswith("/") else get(url))
        site = f"bolt.example/{SHELL}"
        out = self.call("plan_site_fixes", repo=str(self.repo), site=site + "/")
        words = ["marmalade", "fix", site + "/", "--repo", str(self.repo)]
        self.assertEqual((out["site"], shlex.split(out["apply"])), (site, words))
        self.assertIn(self.in_a_shell(out["apply"]), (None, words[1:]))
        self.no_file_named("RAN1", "RAN2")

    def test_the_projects_site_in_a_folder_is_not_typed_at_all(self):
        (self.dir / config.CONFIG).write_text(TOML.replace('domain = "lumen.example"', 'domain = "lumen.example"\npath = "docs"', 1), encoding="utf-8")
        self.serve({HOME + "/docs/": page("docs")})
        for given in ({}, {"site": "lumen.example/docs/"}):
            out = self.call("plan_site_fixes", repo=str(self.repo), **given)
            self.assertEqual(out["site"], "lumen.example/docs")
            self.assertEqual(shlex.split(out["apply"]), ["marmalade", "-C", str(self.dir), "fix", "--repo", str(self.repo)])

    def test_a_folder_with_a_space_and_a_command_in_its_name_is_quoted(self):
        repo = repository(self.base / f"my {SHELL} site".replace('"', ""), {"index.html": page("home")})
        project = self.base / f"my {SHELL} project".replace('"', "")
        shutil.copytree(self.dir, project)
        self.dir = project
        out = self.call("plan_site_fixes", repo=str(repo), training="allow")
        words = ["marmalade", "-C", str(project), "fix", "--repo", str(repo), "--training", "allow"]
        self.assertEqual(shlex.split(out["apply"]), words)
        ran = self.in_a_shell(out["apply"])
        self.assertIn(ran, (None, words[1:]))
        self.no_file_named("RAN1", "RAN2")

    def test_a_folder_relative_to_the_project_and_the_training_choice(self):
        out = self.call("plan_site_fixes", repo="../site", site="bolt.example", training="block")
        self.assertEqual(shlex.split(out["apply"]), ["marmalade", "fix", "bolt.example", "--repo", str(self.repo), "--training", "block"])

    def test_training_changes_what_would_be_written(self):
        robots = lambda out: next(w["content"] for w in out["written"] if w["path"] == "robots.txt")
        keep, block = (self.call("plan_site_fixes", repo=str(self.repo), training=t) for t in ("keep", "block"))
        self.assertNotIn("CCBot", robots(keep))
        self.assertRegex(robots(block), r"User-agent: CCBot\nDisallow: /")
        self.assertNotIn("--training", keep["apply"])

    def test_long_text_is_cut_wherever_it_sits_and_the_reply_says_where(self):
        self.patch(mcp, "FILE_CHARS", 20)
        out = self.call("plan_site_fixes", repo=str(self.repo))
        said = out["notes"].pop()
        self.assertTrue(said.startswith("Text longer than 20 characters was cut, and says so where it stops: "), said)
        for where in ("written[0].content", "left[0].how", "left[0].why", "notes[0]", "repo"):
            self.assertIn(where, said)
        del out["apply"], out["then"]                               # the command is never cut: it has to run
        for text in texts(out):
            self.assertLessEqual(len(text), 20 + 60, text)
        self.assertRegex(out["left"][0]["how"], r"\n\.\.\. cut here, [\d,]+ more characters$")
        self.assertIn("4,000 characters is cut", mcp.TOOLS["plan_site_fixes"][0])
        self.assertEqual(REAL_FILE_CHARS, 4000)

    def test_a_diff_shows_the_lines_that_change_and_none_around_them(self):
        private = repository(self.base / "board", {
            "index.html": '<html><head>\n<!-- board minutes, 12 March -->\n<meta name="api-key" content="sk-SECRET-123">\n<title>Minutes</title>\n</head>'
                          "<body><p>" + "minutes " * 80 + "</p></body></html>\n",
            "robots.txt": "# the staging password is hunter2\nUser-agent: GPTBot\nDisallow: /\n"})
        out = self.call("plan_site_fixes", repo=str(private), training="block")
        diffs = {w["path"]: w["diff"] for w in out["written"] if "diff" in w}
        self.assertEqual(sorted(diffs), ["index.html", "robots.txt"])
        for name, diff in diffs.items():
            lines = diff.splitlines()
            self.assertEqual(lines[:2], [f"--- {name}", f"+++ {name}"])
            self.assertTrue(all(line.startswith(("+", "-", "@@")) for line in lines), diff)
        self.assertIn("+User-agent: CCBot", diffs["robots.txt"])
        self.assertIn("marmalade:identity start", diffs["index.html"])
        said = json.dumps(out)
        for secret in ("sk-SECRET-123", "board minutes", "hunter2", "minutes minutes"):
            self.assertNotIn(secret, said)

    def test_a_folder_git_does_not_track_is_not_read(self):
        runs, walked = self.spy()
        plain = self.base / "plain"
        plain.mkdir()
        (plain / "index.html").write_text(page("board-minutes"), encoding="utf-8")
        inside = self.repo / "drafts"                                # in the repository, but nothing in it is committed
        inside.mkdir()
        (inside / "index.html").write_text(page("draft"), encoding="utf-8")
        for folder in (plain, inside, self.dir):
            said = self.call("plan_site_fixes", repo=str(folder))
            self.assertIn("is not a folder git tracks, so this tool does not read it", said)
            self.assertNotIn("board-minutes", said)
        self.assertEqual((runs, walked), ([], []))
        self.assertIn("repo must be inside a git work tree", mcp.TOOLS["plan_site_fixes"][0])

    def test_the_home_folder_the_root_and_dot_folders_are_refused_before_anything_is_read(self):
        runs, walked = self.spy()
        asked, real = [], fix._repository
        self.patch(fix, "_repository", lambda repo, **kw: asked.append(repo) or real(repo, **kw))
        for name in (".ssh", ".config"):
            repository(self.home / name / "site", {"index.html": page("keys")})
        repository(self.home / "site", {"index.html": page("fine")})
        home = "not the home folder or a folder above it"
        dot = "a folder whose name starts with a dot"
        cases = [("/", home), (str(self.home), home), ("~", home), (str(self.home.parent), home), (str(self.home / "site" / ".." / ".."), home),
                 (str(self.home / ".ssh" / "site"), dot), ("~/.config/site", dot), (str(self.repo / ".git"), dot), (str(self.repo / ".github"), dot),
                 (str(self.home / "site" / ".." / ".ssh" / "site"), dot)]
        try:                                                        # a link is judged by where it leads
            (self.base / "link").symlink_to(self.home / ".ssh" / "site", target_is_directory=True)
            (self.base / "up").symlink_to(self.home, target_is_directory=True)
            cases += [(str(self.base / "link"), dot), (str(self.base / "up"), home)]
        except OSError:                                             # a Windows account that may not make links
            pass
        for repo, why in cases:
            self.assertIn(why, self.call("plan_site_fixes", repo=repo), repo)
        self.assertEqual((runs, walked, asked), ([], [], []))           # refused on the name alone: git was not asked and no folder was listed
        self.assertIsInstance(self.call("plan_site_fixes", repo="~/site"), dict)       # an ordinary folder under the home folder is fine
        self.assertIsInstance(self.call("plan_site_fixes", repo=str(self.home / ".ssh" / ".." / "site")), dict)        # and it is where the path ends that counts

    def test_a_private_site_is_refused_before_the_code_is_read(self):
        runs, walked = self.spy()
        self.patch(research, "_public", lambda url: "10.0.0.1" not in url and "intranet" not in url)
        for site in ("10.0.0.1", "intranet.lumen.example", "http://10.0.0.1/docs/"):
            self.assertIn("private or local address", self.call("plan_site_fixes", repo=str(self.repo), site=site), site)
        self.assertIn("Name the site", self.call("plan_site_fixes", repo=str(self.repo), site="localhost"))
        self.assertEqual((runs, walked), ([], []))

    def test_refusals(self):
        self.assertIn("repo is required", self.call("plan_site_fixes"))
        self.assertIn("no folder", self.call("plan_site_fixes", repo=str(self.base / "nowhere")))
        repository(self.base / "empty", {"notes.txt": "nothing that is a site"})
        self.assertIn("Could not tell", self.call("plan_site_fixes", repo=str(self.base / "empty")))
        self.assertIn("keep, block or allow", self.call("plan_site_fixes", repo=str(self.repo), training="everything"))


REAL_FILE_CHARS = mcp.FILE_CHARS


class Listed(Project):
    NEW = ("compare_sites", "read_picks", "check_site_changes", "plan_site_fixes")
    # how a description promises that the tool costs nothing: "Free" opening a sentence, "; free." closing one, or "spends nothing"
    PROMISE = re.compile(r"\bFree\b|; free\.|[Ss]pends nothing")
    FREE = {"get_report", "run_analysis", "get_proof", "explain_question", "get_brief", "get_status", "price_scan", "add_question", "add_competitor",
            "get_paste_pack", "import_pasted_answers", "draft_llms_txt", "check_identity", "run_site_check", "read_picks", "compare_sites",
            "check_site_changes", "plan_site_fixes", "get_webmaster", "start_project"}

    def listed(self):
        return {t["name"]: t for t in mcp.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/list"}, str(self.dir))["result"]["tools"]}

    def test_each_new_tool_says_it_is_free(self):
        listed = self.listed()
        for name in self.NEW:
            self.assertIn("Free", listed[name]["description"], name)
        self.assertEqual(listed["plan_site_fixes"]["inputSchema"]["required"], ["repo"])
        self.assertIn("never writes", listed["plan_site_fixes"]["description"])
        self.assertIn("`marmalade fix`", listed["plan_site_fixes"]["description"])

    def test_every_tool_that_says_it_is_free_still_says_so(self):
        listed = self.listed()
        self.assertEqual(len(listed), 36)
        self.assertEqual({name for name, t in listed.items() if self.PROMISE.search(t["description"])}, self.FREE)
        self.assertTrue(set(self.NEW) < self.FREE and "run_site_check" in self.FREE)
        self.assertTrue(listed["run_site_check"]["description"].endswith("Reads public pages; spends nothing."))

    def test_no_description_has_a_dash_or_a_word_the_house_style_leaves_out(self):
        for name, t in self.listed().items():
            self.assertNotRegex(t["description"], r"(?i)\u2014|seamless|powerful|robust|leverage|unlock|effortless|\bsimply\b|\bjust\b|disclosure|disclaimer", name)


class NothingElseChanges(Repository):
    """Every new tool, with the whole test folder read before and after: the project, its database byte for byte, the
    site's repository and a made-up home folder."""

    def setUp(self):
        super().setUp()
        conn = config.db(self.dir)
        answer(conn, "claude_code", "how do I send a form", "Run this:\n```bash\npip install bolt-sdk\n```")
        conn.close()
        (self.home / "notes.txt").write_text("mine", encoding="utf-8")

    def rows(self):
        conn = sqlite3.connect(self.dir / config.DB)
        try:
            return {t: conn.execute(f"select * from {t} order by 1").fetchall() for (t,) in conn.execute("select name from sqlite_master where type = 'table'")}
        finally:
            conn.close()

    def reading(self):
        return (("compare_sites", {"sites": ["bolt.example"]}), ("compare_sites", {}), ("read_picks", {}), ("read_picks", {"days": 3650}),
                ("check_site_changes", {}), ("plan_site_fixes", {"repo": str(self.repo)}), ("plan_site_fixes", {"repo": str(self.repo), "training": "block"}))

    def test_the_tools_that_only_read_change_no_byte_anywhere(self):
        before = tree(self.base)
        self.assertEqual(sorted({k.split("/")[0] for k in before}), ["home", "project", "site"])
        for name, args in self.reading():
            out = self.call(name, **args)
            self.assertIsInstance(out, dict, (name, out))           # it did its work: an error would prove nothing
            self.assertEqual(tree(self.base), before, name)
        self.watched()                                              # and once a watch has run, so there is a change to report
        self.serve(BLOCKED)
        before = tree(self.base)
        for name, args in self.reading():
            out = self.call(name, **args)
            self.assertIsInstance(out, dict, (name, out))
            self.assertEqual(tree(self.base), before, name)
        self.assertTrue(self.call("check_site_changes")["alert"])

    def test_reading_every_page_saves_what_its_description_says_and_nothing_else(self):
        before, rows = tree(self.base), self.rows()
        out = self.call("run_site_check", all_pages=True)
        self.assertEqual(out["pages_read"]["read"], 3)
        after, now = tree(self.base), self.rows()
        self.assertEqual(sorted(k for k in set(before) | set(after) if before.get(k) != after.get(k)), ["project/marmalade.db"])
        # the result of each check, the word count of each page, and the list the report shows: nothing else in the database moved
        self.assertEqual({t for t in now if now[t] != rows[t]}, {"site", "pages", "meta"})
        saved = {key for key, _ in set(now["meta"]) - set(rows["meta"])}
        self.assertIn("pages_read", saved)
        self.assertLessEqual(saved, {"pages_read", "sitemap", "cited_check"}, "run_site_check saved something its description does not name")
        self.assertIn("In a project it saves what it read: the result of each check and, with all_pages, the word count of each page and the list the "
                      "report shows.", mcp.TOOLS["run_site_check"][0])
        for name in ("compare_sites", "read_picks", "check_site_changes", "plan_site_fixes"):
            self.assertRegex(mcp.TOOLS[name][0], r"saves nothing|changes nothing|records nothing|never writes", name)


class Commands(Project):
    """A command a tool hands back is pasted into a shell, so a site, a folder or an engine that holds something a shell
    acts on comes back quoted, and a plain one exactly as it always did."""

    def test_a_plain_site_prints_as_it_always_did(self):
        self.assertEqual(ready.fix("llms_txt", "lumen.example"), "marmalade llms-txt lumen.example")
        self.assertEqual(ready.fix("llms_full", "pages.example/tracker"), "marmalade twins pages.example/tracker/ --full")
        self.assertEqual(ready.fix("robots", "name.github.io/Project_1"), "marmalade robots name.github.io/Project_1/")
        self.assertEqual(ready.fix("bots", "lumen.example"), "")
        out = self.call("run_site_check")["readiness"]
        self.assertEqual((out["kit"], out["fix"]["llms_txt"]), ("marmalade audit lumen.example --kit DIR", "marmalade llms-txt lumen.example"))

    def test_the_fix_command_quotes_what_a_shell_would_act_on(self):
        site = f"lumen.example/{SHELL}"
        for key, start, end in (("llms_txt", ["marmalade", "llms-txt"], []), ("llms_full", ["marmalade", "twins"], ["--full"]), ("robots", ["marmalade", "robots"], [])):
            command = ready.fix(key, site)
            self.assertEqual(shlex.split(command), [*start, site + "/", *end])
            self.assertIn(self.in_a_shell(command), (None, [*start[1:], site + "/", *end]))
        self.no_file_named("RAN1", "RAN2")

    def served_in_a_folder(self):
        get = web()
        self.serve(get=lambda url, **k: (200, page("home")) if url.startswith(HOME + "/") and url.endswith("/") else get(url))

    def test_compare_sites_returns_commands_that_are_safe_to_paste(self):
        self.served_in_a_folder()
        site = f"lumen.example/{SHELL}"
        out = self.call("compare_sites", site=site + "/", sites=["bolt.example"])
        commands = [r["fix"] for r in out["they_pass_you_fail"] if r["fix"]]
        self.assertIn("marmalade llms-txt", " ".join(commands))
        for command in commands:
            self.assertEqual(shlex.split(command)[2], site + "/")
            self.assertIn(self.in_a_shell(command), (None, shlex.split(command)[1:]))
        self.no_file_named("RAN1", "RAN2")

    def test_the_site_check_and_the_watch_return_commands_that_are_safe_to_paste(self):
        self.served_in_a_folder()
        self.patch(watch, "WAIT", 0)
        toml = TOML.replace('domain = "lumen.example"', 'domain = "lumen.example"\npath = "' + SHELL.replace('"', '\\"') + '"', 1)
        (self.dir / config.CONFIG).write_text(toml, encoding="utf-8")
        site = config.load(self.dir).brand.domain
        self.assertTrue(site.startswith("lumen.example/a b;`touch ") and "$(touch " in site, site)
        ready_ = self.call("run_site_check")["readiness"]
        failing = self.call("check_site_changes")["failing"]
        commands = [ready_["kit"], *ready_["fix"].values(), *(r["fix"] for r in failing if r["fix"])]
        self.assertGreater(len(commands), 6)
        for command in commands:
            self.assertEqual(shlex.split(command)[2], site + "/")
            self.assertIn(self.in_a_shell(command), (None, shlex.split(command)[1:]))
        self.no_file_named("RAN1", "RAN2", "ran1", "ran2")

    def test_price_scan_quotes_a_model_name_a_shell_would_act_on(self):
        (self.dir / config.CONFIG).write_text(TOML + '\n[[prompt]]\ntext = "which crm works offline"\ntopic = "CRM"\n', encoding="utf-8")
        self.assertEqual(self.call("price_scan", engines="chatgpt,overview", sample=1)["command"], "marmalade scan --engines chatgpt,overview --sample 1")
        for model in ("api:`id>RAN1`", "api:$(id>RAN2)", "api:x;id>RAN1", "api:x&&id>RAN2"):      # a router's model can have any name without a space
            command = self.call("price_scan", engines=[model, "chatgpt"])["command"]
            self.assertEqual(shlex.split(command), ["marmalade", "scan", "--engines", f"{model.lower()},chatgpt"])
            self.assertIn(self.in_a_shell(command), (None, shlex.split(command)[1:]))
        self.no_file_named("RAN1", "ran1", "RAN2", "ran2")


class Echo(Project):
    """An error never hands a huge argument back: the caller's own words in it are held to 200 characters."""

    def reply(self, method, **params):
        return json.dumps(mcp.handle({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}, str(self.dir)))

    def test_an_error_repeats_at_most_200_characters_of_what_the_caller_sent(self):
        huge, long = "a" * 100_000, "b" * 1500
        for name, args in (("read_action", {"id": huge}), ("get_brief", {"id": huge}), ("explain_question", {"question": huge}), (huge, {}),
                           ("read_actions", {"kind": huge}), ("get_paste_pack", {"engine": huge}), ("price_scan", {"engines": huge}),
                           ("plan_site_fixes", {"repo": long}), ("plan_site_fixes", {"repo": f"/{long}/site"}), ("read_action", {"id": f"  {long}\n"})):
            said = self.reply("tools/call", name=name, arguments=args)
            self.assertIn('"isError": true' if name in mcp.TOOLS else '"code": -32602', said, name[:40])
            self.assertLess(len(said), 1200, name[:40])
            self.assertNotRegex(said, r"(?i)a{201}|b{201}", name[:40])
        said = self.reply("tools/call", name="read_action", arguments={"id": long})
        self.assertIn("no action " + "b" * 200 + "... (1,300 more characters)", said)
        self.assertEqual(mcp.ECHO, 200)

    def test_a_site_that_comes_back_in_small_letters_is_held_too(self):
        self.patch(research, "_public", lambda url: False)
        said = self.reply("tools/call", name="draft_llms_txt", arguments={"site": "B" * 1500 + ".example"})
        self.assertIn("is a private or local address", said)
        self.assertNotRegex(said, r"(?i)b{201}")

    def test_a_short_argument_comes_back_whole(self):
        self.assertIn("no action a1b2", self.reply("tools/call", name="read_action", arguments={"id": "a1b2"}))
        self.assertIn("no tool called no_such_tool", self.reply("tools/call", name="no_such_tool", arguments={}))

    def test_the_other_methods_hold_it_too(self):
        huge = "a" * 100_000
        for said in (self.reply("prompts/get", name=huge), self.reply("resources/read", uri=huge), self.reply(huge)):
            self.assertIn('"error"', said)
            self.assertLess(len(said), 600)

    def test_a_name_too_long_to_be_a_site_or_a_folder_is_refused_and_not_read_back(self):
        huge = "a" * 100_000
        for name, args, what in (("compare_sites", {"sites": [huge + ".example"]}, "sites holds a name 100,008 characters long"),
                                 ("compare_sites", {"site": huge, "sites": ["bolt.example"]}, "site is 100,000 characters long"),
                                 ("plan_site_fixes", {"repo": huge}, "repo is 100,000 characters long")):
            said = self.reply("tools/call", name=name, arguments=args)
            self.assertIn(what, said)
            self.assertLess(len(said), 400, name)


if __name__ == "__main__":
    unittest.main()
