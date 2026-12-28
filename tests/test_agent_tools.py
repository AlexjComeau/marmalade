"""The agent tools for every page, rivals, picks, the watch and the fix: what they return, and that none of them
spends, posts or writes outside the project. No network: the pages are made up."""
try:
    import tidy  # noqa: F401
except ImportError:
    from tests import tidy  # noqa: F401
import datetime
import json
import os
import shlex
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from marmalade import config, engines, fix, mcp, notify, research, sweep, watch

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
    return {p.relative_to(folder).as_posix(): p.read_bytes() for p in sorted(Path(folder).rglob("*")) if p.is_file()}


def paid(*a, **k):
    raise AssertionError("a tool spent or posted")


class Project(unittest.TestCase):
    """A project in a temp folder with the network replaced, and every way to spend or post made to fail the test."""

    def setUp(self):
        self.base = Path(tempfile.mkdtemp())
        self.dir = self.base / "project"
        self.dir.mkdir()
        (self.dir / config.CONFIG).write_text(TOML, encoding="utf-8")
        self.serve()
        for target, name, new in ((research, "_public", lambda url: True), (engines, "ask", paid), (notify, "post", paid)):
            self.patch(target, name, new)

    def patch(self, target, name, new):
        p = mock.patch.object(target, name, new)
        p.start()
        self.addCleanup(p.stop)

    def serve(self, overrides=None):
        """Point the audit and the every-page read at the made-up sites."""
        get = web(overrides)
        self.get = get
        audit, every = REAL_AUDIT, REAL_SWEEP
        for target, name, new in ((research, "_get", get), (research, "_get_page", lambda url, **k: (*get(url), {})),
                                  (research, "audit_site", lambda domain, **k: audit(domain, get=get)),
                                  (sweep, "sweep", lambda site, limit=500, **k: every(site, limit=limit, get=get, wait=lambda s: None))):
            self.patch(target, name, new)

    def call(self, name, **args):
        r = mcp.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": name, "arguments": args}}, str(self.dir))["result"]
        text = r["content"][0]["text"]
        return text if r["isError"] else json.loads(text)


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
        self.assertEqual(got["pages_left_out"], 0)
        conn = config.db(self.dir)
        self.addCleanup(conn.close)
        self.assertIn(HOME + "/about", [r[0] for r in conn.execute("select url from pages")])

    def test_pages_caps_the_read_and_a_long_list_is_cut(self):
        got = self.call("run_site_check", all_pages=True, pages=1)["pages_read"]
        self.assertEqual((got["cut"], got["limit"]), (True, 1))
        self.patch(mcp, "PAGE_ROWS", 0)
        got = self.call("run_site_check", all_pages=True)["pages_read"]
        self.assertEqual((got["pages"], got["pages_left_out"]), ([], 1))

    def test_bad_arguments_are_refused(self):
        self.assertIn("all_pages", self.call("run_site_check", pages=10))
        self.assertIn("true or false", self.call("run_site_check", all_pages="yes"))
        self.assertIn("whole number", self.call("run_site_check", all_pages=True, pages="many"))

    def test_a_site_that_cannot_be_read_lists_no_pages(self):
        self.patch(research, "audit_site", lambda domain: {"llms_txt": (None, "could not check: no answer")})
        self.assertIsNone(self.call("run_site_check", all_pages=True)["pages_read"])


class Compare(Project):
    def test_the_table_comes_back_as_data(self):
        out = self.call("compare_sites", sites=["bolt.example"])
        self.assertEqual([c["site"] for c in out["sites"]], ["lumen.example", "bolt.example"])
        self.assertTrue(out["sites"][0]["you"])
        self.assertIn("llms_txt", [r["check"] for r in out["they_pass_you_fail"]])
        self.assertIn("price check", " ".join(out["notes"]))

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


class Changes(Project):
    BLOCKED = {HOME + "/robots.txt": "User-agent: GPTBot\nUser-agent: OAI-SearchBot\nDisallow: /\n"}

    def setUp(self):
        super().setUp()
        self.patch(watch, "WAIT", 0)

    def watched(self):
        """What a `marmalade watch` run leaves in the project today."""
        conn = config.db(self.dir)
        config.set_meta(conn, "watch", watch.run("lumen.example")["state"])
        conn.commit()
        conn.close()

    def stored(self):
        conn = config.db(self.dir)
        self.addCleanup(conn.close)
        return config.get_meta(conn, "watch")

    def test_a_break_is_reported_and_left_for_the_watch_to_announce(self):
        self.watched()
        before = self.stored()
        self.serve(self.BLOCKED)
        files = sorted(tree(self.base))
        with mock.patch.dict(os.environ, {"SLACK_WEBHOOK_URL": "https://hooks.slack.example/x"}):
            out = self.call("check_site_changes")
        self.assertEqual(([r["key"] for r in out["broke"]], out["alert"], out["posted"], out["recorded"]), (["robots"], True, [], False))
        self.assertNotIn("hooks.slack", json.dumps(out))
        self.assertEqual(self.stored(), before)
        self.assertEqual(sorted(tree(self.base)), files)
        self.assertEqual([r["key"] for r in self.call("check_site_changes")["broke"]], ["robots"])

    def test_without_a_watch_it_is_a_first_look_and_none_is_started(self):
        out = self.call("check_site_changes")
        self.assertEqual((out["first"], out["alert"], out["recorded"]), (True, False, False))
        self.assertIn("marmalade watch", out["note"])
        self.assertIsNone(self.stored())


def git(folder, *args):
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t.example", *args], cwd=folder, check=True, capture_output=True)


@unittest.skipUnless(shutil.which("git"), "git is not installed")
class Fixes(Project):
    def setUp(self):
        super().setUp()
        self.repo = self.base / "site"
        self.repo.mkdir()
        (self.repo / "index.html").write_text(page("home"), encoding="utf-8")
        git(self.repo, "init", "-q")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-qm", "one")

    def test_the_plan_is_shown_and_nothing_is_written(self):
        files = tree(self.base)
        real, asked = fix.run, []
        self.patch(fix, "run", lambda *a, **k: asked.append(k) or real(*a, **k))
        out = self.call("plan_site_fixes", repo=str(self.repo), dry_run=False, no_branch=True)
        self.assertEqual([k["dry_run"] for k in asked], [True])
        self.assertTrue(out["dry_run"])
        self.assertIn("llms.txt", [w["path"] for w in out["written"]])
        self.assertEqual(out["apply"], f"marmalade fix lumen.example --repo {shlex.quote(str(self.repo.resolve()))}")
        after = tree(self.base)
        self.assertEqual({k: v for k, v in after.items() if k.startswith("site/")}, {k: v for k, v in files.items() if k.startswith("site/")})
        self.assertEqual(sorted(set(after) - set(files)), ["project/marmalade.db"])      # the project's own database, made by any tool

    def test_a_folder_relative_to_the_project_and_the_training_choice(self):
        out = self.call("plan_site_fixes", repo="../site", site="bolt.example", training="block")
        self.assertIn("marmalade fix bolt.example --repo", out["apply"])
        self.assertTrue(out["apply"].endswith("--training block"), out["apply"])

    def test_a_long_file_is_cut_and_says_so(self):
        self.patch(mcp, "FILE_CHARS", 20)
        for w in self.call("plan_site_fixes", repo=str(self.repo))["written"]:
            body = w.get("content", w.get("diff"))
            self.assertLessEqual(len(body), 20 + 60, w["path"])

    def test_refusals(self):
        self.assertIn("repo is required", self.call("plan_site_fixes"))
        self.assertIn("no folder", self.call("plan_site_fixes", repo=str(self.base / "nowhere")))
        (self.base / "empty").mkdir()
        self.assertIn("Could not tell", self.call("plan_site_fixes", repo=str(self.base / "empty")))
        self.assertIn("keep, block or allow", self.call("plan_site_fixes", repo=str(self.repo), training="everything"))


class Listed(Project):
    NEW = ("compare_sites", "read_picks", "check_site_changes", "plan_site_fixes")

    def test_each_new_tool_says_it_is_free(self):
        listed = {t["name"]: t for t in mcp.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/list"}, str(self.dir))["result"]["tools"]}
        for name in self.NEW:
            self.assertIn("Free", listed[name]["description"], name)
        self.assertEqual(listed["plan_site_fixes"]["inputSchema"]["required"], ["repo"])
        self.assertIn("never writes", listed["plan_site_fixes"]["description"])
        self.assertIn("`marmalade fix`", listed["plan_site_fixes"]["description"])


if __name__ == "__main__":
    unittest.main()
