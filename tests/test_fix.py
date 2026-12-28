"""`marmalade fix`: the drafts put into a site's own code. A made-up site, temporary git repositories, no network."""
import contextlib
import io
import json
import os
import shlex
import shutil
import signal
import sqlite3
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

try:
    import tidy  # noqa: F401
except ImportError:
    from tests import tidy  # noqa: F401

from marmalade import cli, config, fix, robots

SITE = "quillbase.example"
BASE = f"https://{SITE}"
BLOCKING = "User-agent: *\nDisallow: /admin/\n\nUser-agent: OAI-SearchBot\nDisallow: /\n"
WORDS = " ".join(["Quillbase keeps invoices for small studios in one place."] * 30)
HOME = ('<!doctype html><html><head><title>Quillbase | Invoices for studios</title>'
        '<meta name="description" content="Invoices for small studios."></head><body><header><a href="https://github.com/quillbase">GitHub</a>'
        f'</header><main><h1>Quillbase</h1><p>{WORDS}</p></main></body></html>')
PAGE = f'<!doctype html><html><head><title>Pricing | Quillbase</title></head><body><main><h1>Pricing</h1><p>{WORDS}</p></main></body></html>'
SITEMAP = f'<urlset><url><loc>{BASE}/pricing</loc></url><url><loc>{BASE}/about</loc></url></urlset>'
INDEX = ('<!doctype html>\n<html>\n  <head>\n    <title>Quillbase | Invoices for studios</title>\n  </head>\n'
         '  <body><p>Hello</p></body>\n</html>\n')
GIT = shutil.which("git")


def site(**pages):
    """A stand-in `get` for the made-up site; `pages` overrides paths ("robots" for /robots.txt, and so on)."""
    served = {"/": HOME, "/pricing": PAGE, "/about": PAGE, "/sitemap.xml": SITEMAP, "/robots.txt": BLOCKING}
    for key, value in pages.items():
        served["/" + {"robots": "robots.txt", "home": "", "llms": "llms.txt"}[key]] = value

    def get(url, **_):
        path = url.removeprefix(BASE) or "/"
        return (200, served[path]) if url.startswith(BASE) and served.get(path) is not None else (404, "")
    return get


def put(root, files):
    for name, body in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(body.encode("utf-8"))


def git(root, *args):
    # no tidying in the background after a commit: its lock file comes and goes while a test copies or reads the folder
    return subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@quillbase.example", "-c", "commit.gpgsign=false",
                           "-c", "maintenance.auto=false", "-c", "gc.auto=0", *args],
                          cwd=root, check=True, capture_output=True, text=True).stdout


_MADE = {}                  # one committed repository for each set of files, copied for each use: far fewer git processes


def repo(files, commit=True):
    root = Path(tempfile.mkdtemp()).resolve()
    if not commit:
        put(root, files)
        return root
    key = tuple(sorted(files.items()))
    if key not in _MADE:
        made = Path(tempfile.mkdtemp()).resolve()
        put(made, files)
        git(made, "init", "-q", "-b", "main")
        git(made, "config", "core.autocrlf", "false")
        for off in ("maintenance.auto", "gc.autoDetach"):       # git tidies up in the background after a commit, and its
            git(made, "config", off, "false")                   # lock file comes and goes while the folder is being copied
        git(made, "config", "gc.auto", "0")
        git(made, "add", "-A")
        git(made, "commit", "-q", "-m", "first", "--allow-empty")
        _MADE[key] = made
    shutil.copytree(_MADE[key], root, dirs_exist_ok=True, symlinks=True, ignore=shutil.ignore_patterns("*.lock"))
    return root


def tree(root):
    """Every file and link under `root` with what it holds, .git included, to show that nothing at all changed."""
    out = {}
    for folder, dirs, files in os.walk(root):
        for name in files + [d for d in dirs if os.path.islink(os.path.join(folder, d))]:
            p = Path(folder) / name
            out[p.relative_to(root).as_posix()] = os.readlink(p) if p.is_symlink() else p.read_bytes()
    return out


def run(folder, get=None, **kw):
    return fix.run(SITE, folder, get=get or site(), **kw)


def paths(result):
    return {w["path"] for w in result["written"]}


def left(result):
    return {x["what"]: x for x in result["left"]}


def key_files(result):
    return {p for p in paths(result) if p.endswith(f"{result['indexnow_key']}.txt")}


NEXT = {"package.json": '{"dependencies": {"next": "15"}}', "public/favicon.ico": "x", "app/layout.tsx": "export default function L() {}"}
HUGO = {"hugo.toml": 'title = "Quillbase"\n', "static/favicon.ico": "x",
        "layouts/_default/baseof.html": '<!doctype html>\n<html>\n<head>\n  <title>{{ .Title }}</title>\n</head>\n<body></body>\n</html>\n'}
JEKYLL = {"_config.yml": "title: Quillbase\n", "_includes/head.html": "<head>\n  <title>{{ page.title }}</title>\n</head>\n",
          "_layouts/default.html": "<html>{% include head.html %}<body>{{ content }}</body></html>\n"}
ASTRO = {"package.json": '{"dependencies": {"astro": "5"}}', "public/favicon.ico": "x", "src/layouts/Base.astro": "<head></head>"}
PLAIN = {"index.html": INDEX}


@unittest.skipIf(GIT is None, "git is not installed, so fix's branch cannot be tried")
class Frameworks(unittest.TestCase):
    def test_plain_html(self):
        root = repo({**PLAIN, "robots.txt": BLOCKING})
        r = run(root)
        self.assertEqual(r["framework"], "static")
        self.assertEqual(paths(r) - key_files(r), {"robots.txt", "llms.txt", "llms-full.txt", "index.html", ".github/workflows/marmalade-gate.yml"})
        self.assertEqual(len(key_files(r)), 1)
        self.assertEqual(git(root, "branch", "--show-current").strip(), fix.BRANCH)
        self.assertEqual(git(root, "log", "--oneline").count("\n"), 1)          # nothing committed
        self.assertEqual(git(root, "diff", "--cached"), "")                     # nothing staged
        index = (root / "index.html").read_text(encoding="utf-8")
        self.assertEqual((index.count(fix.START), index.count(fix.END)), (1, 1))
        self.assertLess(index.index(fix.END), index.index("</head>"))
        block = index[index.index(">", index.index("<script")) + 1:index.index("</script>")]
        self.assertEqual(json.loads(block)["name"], "Quillbase")
        written = (root / "robots.txt").read_text(encoding="utf-8")
        self.assertEqual([b for b in robots.blocked(written) if b in robots.ANSWER_BOTS], [])
        self.assertIn("Disallow: /admin/", written)
        self.assertGreater(r["score"]["expected"], r["score"]["now"])
        self.assertIn("Markdown twins", left(r))

    def test_next_puts_root_files_in_public_and_leaves_the_head(self):
        root = repo(NEXT)
        r = run(root)
        self.assertEqual((r["framework"], r["evidence"]), ("nextjs", "package.json lists next"))
        self.assertIn("public/robots.txt", paths(r))
        self.assertIn("public/llms.txt", paths(r))
        self.assertNotIn("app/layout.tsx", paths(r))
        how = left(r)["identity JSON-LD"]["how"]
        self.assertIn("app/layout.tsx", how)
        self.assertIn("application/ld+json", how)
        self.assertIn("marmalade twins --from out quillbase.example", left(r)["Markdown twins"]["how"])

    def test_hugo_static_folder_and_baseof(self):
        root = repo(HUGO)
        r = run(root)
        self.assertIn("static/robots.txt", paths(r))
        self.assertIn("layouts/_default/baseof.html", paths(r))

    def test_jekyll_root_and_head_include(self):
        root = repo(JEKYLL)
        r = run(root)
        self.assertLessEqual({"robots.txt", "llms.txt", "_includes/head.html"}, paths(r))

    def test_astro(self):
        r = run(repo(ASTRO))
        self.assertIn("public/llms.txt", paths(r))
        self.assertIn("identity JSON-LD", left(r))

    def test_eleventy_head_and_gate_but_no_root_files(self):
        r = run(repo({**ELEVENTY, "_includes/base.njk": "<head>\n</head>\n"}))
        self.assertEqual(paths(r), {".github/workflows/marmalade-gate.yml", "_includes/base.njk"})
        self.assertIn("--root", left(r)["llms.txt"]["how"])

    def test_every_framework_has_a_plain_answer(self):
        for name, key in (("docusaurus", "@docusaurus/core"), ("nuxt", "nuxt"), ("sveltekit", "@sveltejs/kit"), ("gatsby", "gatsby")):
            r = run(repo({"package.json": json.dumps({"dependencies": {key: "4"}}), "src/a": "x", "public/a": "x", "static/a": "x",
                          "pages/a": "x"}))
            self.assertEqual(r["framework"], name)
            self.assertIn("identity JSON-LD", left(r), name)
            self.assertTrue(any(p.endswith("llms.txt") for p in paths(r)), name)
        r = run(repo({"package.json": '{"devDependencies": {"vite": "7"}}', "public/a": "x", **PLAIN}))
        self.assertEqual(r["framework"], "vite")
        self.assertLessEqual({"public/llms.txt", "index.html"}, paths(r))

    def test_unrecognised_folder_stops(self):
        for files in ({}, {"main.py": "print()"}, {**PLAIN, "package.json": '{"dependencies": {"react-router": "7"}}'},
                      {**PLAIN, "mkdocs.yml": ""}, {**PLAIN, "package.json": "{"}):
            with self.assertRaisesRegex(fix.FixError, "Could not tell how this site is built.*--kit DIR"):
                run(repo(files))


@unittest.skipIf(GIT is None, "git is not installed, so fix's branch cannot be tried")
class Robots(unittest.TestCase):
    def test_drafts_from_the_repository_file_not_the_live_one(self):
        own = "User-agent: PerplexityBot\r\nDisallow: /\r\n\r\nUser-agent: *\r\nDisallow: /drafts/\r\n"
        root = repo({**NEXT, "public/robots.txt": own})
        r = run(root)
        new = (root / "public/robots.txt").read_bytes()
        self.assertIn(b"Disallow: /drafts/\r\n", new)
        self.assertNotIn(b"/admin/", new)                       # the live file's rule
        self.assertEqual([w["new"] for w in r["written"] if w["path"] == "public/robots.txt"], [False])

    def test_generated_by_code_is_not_edited(self):
        cases = [({**NEXT, "app/robots.ts": "export default function robots() {}"}, "app/robots.ts"),
                 ({**NEXT, "src/app/robots.txt/route.ts": "x"}, "route.ts"),
                 ({**NEXT, "package.json": '{"dependencies": {"next": "1", "next-sitemap": "4"}}',
                   "next-sitemap.config.js": "module.exports = {generateRobotsTxt: true}"}, "next-sitemap"),
                 ({**ASTRO, "src/pages/robots.txt.ts": "x"}, "robots.txt.ts"),
                 ({**ASTRO, "package.json": '{"dependencies": {"astro": "5", "astro-robots-txt": "1"}}'}, "astro-robots-txt"),
                 ({"package.json": '{"dependencies": {"nuxt": "4", "@nuxtjs/robots": "5"}}'}, "@nuxtjs/robots"),
                 ({**HUGO, "hugo.toml": "enableRobotsTXT = true\n"}, "enableRobotsTXT"),
                 ({**JEKYLL, "robots.txt": "---\nlayout: null\n---\nUser-agent: *\n"}, "front matter")]
        for files, named in cases:
            root = repo(files)
            r = run(root)
            item = left(r)["robots.txt"]
            self.assertIn(named, item["why"], named)
            self.assertIn("OAI-SearchBot can now read the site", item["how"])
            self.assertFalse([p for p in paths(r) if p.endswith("robots.txt")], named)

    def test_a_generated_llms_txt_is_left(self):
        r = run(repo({**NEXT, "app/llms.txt/route.ts": "x"}))
        self.assertNotIn("public/llms.txt", paths(r))
        self.assertIn("route.ts", left(r)["llms.txt"]["why"])

    def test_a_site_closed_to_every_crawler_stays_closed(self):
        root = repo({**PLAIN, "robots.txt": "User-agent: *\nDisallow: /\n"})
        r = run(root)
        self.assertNotIn("robots.txt", paths(r))
        self.assertIn("closes the site to every crawler", left(r)["robots.txt"]["why"])

    def test_no_new_robots_file_from_a_live_one_that_is_unsafe_to_copy(self):
        r = run(repo(JEKYLL), get=site(robots="---\n---\nUser-agent: OAI-SearchBot\nDisallow: /\n"))
        self.assertNotIn("robots.txt", paths(r))
        self.assertIn("front matter", left(r)["robots.txt"]["why"])
        served = site()
        r = run(repo(PLAIN), get=lambda url, **kw: (503, "") if url.endswith("/robots.txt") else served(url, **kw), training="block")
        self.assertNotIn("robots.txt", paths(r))
        self.assertIn("answered 503", left(r)["robots.txt"]["why"])

    def test_two_robots_files_are_not_guessed_between(self):
        r = run(repo({**NEXT, "public/robots.txt": BLOCKING, "app/robots.txt": BLOCKING}))
        self.assertIn("not clear which one", left(r)["robots.txt"]["why"])
        r = run(repo({**NEXT, "web/robots.txt": BLOCKING}))
        self.assertIn("web/robots.txt", left(r)["robots.txt"]["why"])

    def test_a_static_file_in_app_is_the_one_changed(self):
        r = run(repo({**NEXT, "app/robots.txt": BLOCKING}))
        self.assertIn("app/robots.txt", paths(r))
        self.assertNotIn("public/robots.txt", paths(r))

    def test_the_check_refuses_a_draft_that_opens_a_closed_path(self):
        before = "User-agent: *\nDisallow: /private/\n"
        self.assertIsNone(fix.robots_problem(before, before))
        self.assertIn("/private/", fix.robots_problem(before, "User-agent: OAI-SearchBot\nAllow: /\n\n" + before))
        self.assertIn("still keeps", fix.robots_problem(BLOCKING, BLOCKING))


class Head(unittest.TestCase):
    def test_hostile_values_stay_text(self):
        snippet = '<script type="application/ld+json">\n{"name": "{{ 7*7 }} {% include x %} %KEY% <\\/script><b>", "a": {}}\n</script>'
        body = fix.safe_json_ld(snippet)
        for bad in ("{{", "{%", "%KEY%", "</", "<b>"):
            self.assertNotIn(bad, body)
        self.assertEqual(json.loads(body)["name"], "{{ 7*7 }} {% include x %} %KEY% </script><b>")

    def test_inserted_once_and_crlf_kept(self):
        one, why = fix.with_identity("<head>\r\n  <title>x</title>\r\n</head>\r\n", '{"a": 1}')
        self.assertIsNone(why)
        self.assertNotIn("\n", one.replace("\r\n", ""))
        self.assertIsNone(fix.with_identity(one, '{"a": 2}')[0])         # the block belongs to the person once written

    def test_one_line_heads_comments_and_bad_markers(self):
        new, _ = fix.with_identity("<!-- </head> --><head><title>x</title></head><body></body>", "{}")
        self.assertLess(new.index("<title>"), new.index(fix.START))
        self.assertLess(new.index(fix.END), new.index("</head><body>"))
        self.assertIsNone(fix.with_identity("<head></head><head></head>", "{}")[0])
        self.assertIsNone(fix.with_identity(f"<head>{fix.START}</head>", "{}")[0])

    @unittest.skipIf(GIT is None, "git is not installed, so fix's branch cannot be tried")
    def test_ambiguous_or_already_marked_up_heads_are_left(self):
        for files in ({**HUGO, "layouts/index.html": "<head></head>"},
                      {**HUGO, "layouts/_default/baseof.html": '<head><script type="application/ld+json">{}</script></head>'},
                      {"_config.yml": "", "_includes/head.html": "<head></head>"},            # nothing includes it
                      {**PLAIN, "index.html": "<p>no head</p>"}):
            r = run(repo(files))
            self.assertIn("identity JSON-LD", left(r), files)

    @unittest.skipIf(GIT is None, "git is not installed, so fix's branch cannot be tried")
    def test_live_structured_data_is_not_doubled(self):
        home = HOME.replace("</head>", '<script type="application/ld+json">{"@type":"Organization","name":"Quillbase"}</script></head>')
        r = run(repo(PLAIN), get=site(home=home))
        self.assertNotIn("index.html", paths(r))
        self.assertIn("second block", left(r)["identity JSON-LD"]["why"])


@unittest.skipIf(GIT is None, "git is not installed, so fix's branch cannot be tried")
class Safety(unittest.TestCase):
    def test_dry_run_changes_nothing_at_all(self):
        root = repo({**PLAIN, "robots.txt": BLOCKING})
        before, stamps = tree(root), {p: p.stat().st_mtime_ns for p in root.rglob("*")}
        r = run(root, dry_run=True)
        self.assertEqual(tree(root), before)
        self.assertEqual({p: p.stat().st_mtime_ns for p in root.rglob("*")}, stamps)
        self.assertIn("robots.txt", paths(r))
        said = fix.text(r)
        for part in ("Dry run: nothing was changed", "+Allow: /", "Would write:", "llms.txt"):
            self.assertIn(part, said)

    def test_dry_run_names_what_would_stop_a_real_run(self):
        root = repo(PLAIN)
        put(root, {"notes.md": "x"})
        r = run(root, dry_run=True)
        self.assertIn("uncommitted", r["blockers"][0])

    def test_dirty_tree(self):
        root = repo(PLAIN)
        put(root, {"notes.md": "x"})
        before = tree(root)
        with self.assertRaisesRegex(fix.FixError, "uncommitted"):
            run(root)
        self.assertEqual(tree(root), before)

    def test_not_a_repository_needs_no_branch(self):
        root = repo(PLAIN, commit=False)
        with mock.patch.dict(os.environ, {"GIT_CEILING_DIRECTORIES": str(root.parent)}):
            with self.assertRaisesRegex(fix.FixError, "not a git work tree"):
                run(root)
            self.assertEqual(set(tree(root)), {"index.html"})
            r = run(root, no_branch=True)
        self.assertIsNone(r["branch"])
        self.assertTrue((root / "llms.txt").is_file())
        self.assertIn("marmalade fix --undo", r["undo"][0])

    def test_no_branch_in_a_dirty_tree_never_suggests_losing_the_edits(self):
        root = repo(PLAIN)
        put(root, {"index.html": INDEX.replace("Hello", "my uncommitted words")})
        run(root, no_branch=True)
        self.assertEqual(git(root, "branch", "--show-current").strip(), "main")
        self.assertIn("my uncommitted words", (root / "index.html").read_text(encoding="utf-8"))
        fix.undo(root)
        self.assertIn("my uncommitted words", (root / "index.html").read_text(encoding="utf-8"))
        self.assertNotIn(fix.START, (root / "index.html").read_text(encoding="utf-8"))

    def test_existing_branch_and_bad_names(self):
        root = repo(PLAIN)
        git(root, "branch", fix.BRANCH)
        with self.assertRaisesRegex(fix.FixError, "already exists"):
            run(root)
        for name in ("-f", "a..b", "@{-1}", "has space", "x.lock", "a;rm -rf /\n"):
            with self.assertRaisesRegex(fix.FixError, "not a branch name"):
                run(root, branch=name)
        self.assertEqual(run(root, branch="ai/$(touch${IFS}pwned)")["branch"], "ai/$(touch${IFS}pwned)")
        self.assertFalse((root / "pwned").exists())

    def test_symlinked_targets_are_not_written_through(self):
        outside = Path(tempfile.mkdtemp()).resolve()
        put(outside, {"robots.txt": BLOCKING, "page.html": INDEX})
        root = repo({"package.json": NEXT["package.json"], "app/layout.tsx": "x"})
        (root / "public").mkdir()
        try:
            (root / "public" / "robots.txt").symlink_to(outside / "robots.txt")
            (root / "public" / "llms.txt").symlink_to(outside / "nothing-yet.txt")       # a dangling link
            (root / ".github").symlink_to(outside, target_is_directory=True)
        except OSError:
            self.skipTest("this machine does not let the test make symlinks")
        git(root, "add", "-A")
        git(root, "commit", "-q", "-m", "links")
        before = tree(outside)
        r = run(root)
        self.assertEqual(tree(outside), before)
        for name in ("public/robots.txt", "public/llms.txt", ".github/workflows/marmalade-gate.yml"):
            self.assertNotIn(name, paths(r))
        self.assertIn("symlink", left(r)["public/llms.txt"]["why"])
        self.assertIn("symlink", left(r)[".github/workflows/marmalade-gate.yml"]["why"])

    def test_a_symlinked_folder_and_head_file(self):
        outside = Path(tempfile.mkdtemp()).resolve()
        put(outside, {"index.html": INDEX})
        root = repo({"package.json": '{"devDependencies": {"vite": "7"}}'})
        try:
            (root / "public").symlink_to(outside, target_is_directory=True)
            (root / "index.html").symlink_to(outside / "index.html")
        except OSError:
            self.skipTest("this machine does not let the test make symlinks")
        git(root, "add", "-A")
        git(root, "commit", "-q", "-m", "links")
        before = tree(outside)
        r = run(root)
        self.assertEqual(tree(outside), before)
        self.assertEqual(paths(r), {".github/workflows/marmalade-gate.yml"})

    def test_paths_that_leave_the_repository(self):
        root = repo(PLAIN)
        for bad in (root / "a" / ".." / "x", root / ".." / "x", root.parent / "x", root / ".git" / "config", root / "a" / ".." / ".." / "x", root):
            self.assertIsNotNone(fix.unsafe(root, bad), bad)
        self.assertIsNone(fix.unsafe(root, root / "public" / "llms.txt"))
        put(root, {"sub/.git": "gitdir: elsewhere"})
        self.assertIn("another git repository", fix.unsafe(root, root / "sub" / "llms.txt"))

    def test_a_hostile_stored_key_is_not_used_as_a_path(self):
        root = repo(PLAIN)
        r = run(root, key="../../marmalade-evil", dry_run=True)
        self.assertRegex(r["indexnow_key"], r"^[0-9a-f]{32}$")
        self.assertFalse([p for p in paths(r) if "evil" in p])

    def test_ignored_targets_are_left(self):
        root = repo({**NEXT, ".gitignore": "public/robots.txt\npublic/llms.txt\n"})
        put(root, {"public/robots.txt": BLOCKING})
        r = run(root)
        self.assertEqual((root / "public/robots.txt").read_text(encoding="utf-8"), BLOCKING)
        self.assertFalse((root / "public/llms.txt").exists())
        self.assertIn("git ignores it", left(r)["public/llms.txt"]["why"])

    def test_an_existing_file_that_differs_is_left_and_named(self):
        own = "# Ours\n\nwritten by hand, and long enough\n"
        root = repo({**PLAIN, "llms.txt": own, ".github/workflows/marmalade-gate.yml": "name: ours\n"})
        r = run(root)
        self.assertEqual((root / "llms.txt").read_text(encoding="utf-8"), own)
        self.assertIn("differs", left(r)["llms.txt"]["why"])
        self.assertIn("differs", left(r)[".github/workflows/marmalade-gate.yml"]["why"])

    def test_a_workflow_that_already_runs_the_gate(self):
        r = run(repo({**PLAIN, ".github/workflows/ci.yml": "- uses: AlexjComeau/marmalade-gate@v1\n"}))
        self.assertNotIn(".github/workflows/marmalade-gate.yml", paths(r))

    def test_a_site_in_a_subfolder_of_the_repository(self):
        root = repo({"web/index.html": INDEX, "README.md": "x"})
        r = run(root / "web")
        self.assertTrue((root / "web/llms.txt").is_file())
        self.assertTrue((root / ".github/workflows/marmalade-gate.yml").is_file())
        self.assertIn("../.github/workflows/marmalade-gate.yml", paths(r))

    def test_a_folder_git_does_not_track_inside_another_repository(self):
        root = repo({"notes.md": "x"})
        put(root, {"web/index.html": INDEX})
        with self.assertRaisesRegex(fix.FixError, "does not track"):
            run(root / "web")
        run(root / "web", no_branch=True)
        self.assertFalse((root / ".github").exists())

    def test_the_second_run_changes_nothing(self):
        for files in (PLAIN, NEXT, HUGO, JEKYLL):
            root = repo(files)
            first = run(root)
            before = tree(root)
            again = run(root)                       # still uncommitted, and the branch is there: neither matters
            self.assertEqual(tree(root), before)
            self.assertEqual((again["written"], again["branch"]), ([], None))
            self.assertEqual(again["score"]["expected"], first["score"]["expected"])
            self.assertEqual(again["indexnow_key"], first["indexnow_key"])
            git(root, "add", "-A")
            git(root, "commit", "-q", "-m", "fixes")
            self.assertEqual(run(root)["written"], [])

    def test_a_site_that_cannot_be_read_writes_nothing(self):
        root = repo(PLAIN)
        before = tree(root)
        with self.assertRaisesRegex(fix.FixError, "Nothing was written.*answered"):
            run(root, get=lambda url, **_: (503, ""))
        self.assertEqual(tree(root), before)

    def test_control_characters_from_a_site_do_not_reach_the_terminal(self):
        home = HOME.replace("Quillbase</h1>", "Quillbase</h1>").replace("Invoices for small studios.", "a \x1b[2J b")
        r = run(repo(NEXT), get=site(home=home), dry_run=True)
        self.assertNotIn("\x1b", fix.text(r))


VIRTUAL = "User-agent: *\nAllow: /\nSitemap: https://quillbase.example/sitemap.xml\n"


def sh(root, *args):
    return subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@quillbase.example", "-c", "commit.gpgsign=false",
                           "-c", "core.editor=true", *args], cwd=root, capture_output=True, text=True, env={**os.environ, "GIT_SEQUENCE_EDITOR": "true"})


def state(root):
    """What a person would see: the branch, the branches, the status and every file outside .git."""
    return (git(root, "branch", "--list"), git(root, "status", "--porcelain", "--untracked-files=all"),
            {k: v for k, v in tree(root).items() if not k.startswith(".git/")})


def history(n=3):
    root = repo(PLAIN)
    for i in range(n):
        put(root, {f"f{i}": str(i)})
        git(root, "add", "-A")
        git(root, "commit", "-qm", f"c{i}")
    return root


def mid_merge():
    root = repo(PLAIN)
    git(root, "checkout", "-qb", "o")
    put(root, {"g": "1"})
    git(root, "add", "-A")
    git(root, "commit", "-qm", "o")
    git(root, "checkout", "-q", "main")
    put(root, {"h": "1"})
    git(root, "add", "-A")
    git(root, "commit", "-qm", "h")
    sh(root, "merge", "-s", "ours", "--no-commit", "o")
    return root, "MERGE_HEAD", "merge"


def mid_rebase():
    root = history()
    # a rebase that stops after its first commit, with no editor to start: the same on every system
    subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@quillbase.example", "rebase", "-x", "exit 1", "HEAD~2"], cwd=root, capture_output=True)
    return root, "rebase-merge", "rebase"


def mid_bisect():
    root = history()
    git(root, "bisect", "start")
    git(root, "bisect", "bad", "HEAD")
    git(root, "bisect", "good", "HEAD~3")
    git(root, "checkout", "-q", "main")
    return root, "BISECT_LOG", "bisect"


def mid_pick(command="cherry-pick", mark="CHERRY_PICK_HEAD"):
    root = repo(PLAIN)
    git(root, "checkout", "-qb", "o")
    put(root, {"g": "other"})
    git(root, "add", "-A")
    git(root, "commit", "-qm", "o")
    git(root, "checkout", "-q", "main")
    put(root, {"g": "mine"})
    git(root, "add", "-A")
    git(root, "commit", "-qm", "mine")
    sh(root, command, "o" if command == "cherry-pick" else "HEAD")
    if command == "revert":
        sh(root, "revert", "--no-commit", "HEAD")
    return root, mark, command


@unittest.skipIf(GIT is None, "git is not installed, so fix's branch cannot be tried")
class States(unittest.TestCase):
    def refused(self, root, words, **kw):
        before = tree(root)
        with self.assertRaisesRegex(fix.FixError, words):
            run(root, **kw)
        self.assertEqual(tree(root), before)

    def test_work_in_progress_is_never_touched(self):
        for make in (mid_merge, mid_rebase, mid_bisect, mid_pick):
            root, mark, word = make()
            self.assertTrue((root / ".git" / mark).exists(), mark)
            for kw in ({}, {"no_branch": True}):
                self.refused(root, f"(?i){word} is in progress.*git.*status", **kw)
            self.assertIn("in progress", run(root, dry_run=True)["blockers"][0])
        root = repo(PLAIN)
        put(root, {".git/REVERT_HEAD": git(root, "rev-parse", "HEAD")})
        self.refused(root, "(?i)revert is in progress")

    def test_detached_bare_and_unborn(self):
        root = history(1)
        git(root, "checkout", "-q", "--detach")
        self.refused(root, "HEAD is detached")
        self.refused(root, "HEAD is detached", no_branch=True)
        bare = Path(tempfile.mkdtemp()).resolve()
        git(bare, "init", "-q", "--bare")
        with self.assertRaisesRegex(fix.FixError, "bare repository"):
            run(bare)
        root = repo(PLAIN, commit=False)
        git(root, "init", "-q", "-b", "main")
        self.refused(root, "no commit yet")
        self.assertTrue(run(root, no_branch=True)["written"])

    def test_a_tag_or_remote_branch_of_the_same_name(self):
        root = repo(PLAIN)
        git(root, "tag", fix.BRANCH)
        self.refused(root, "already")
        root = repo(PLAIN)
        git(root, "update-ref", f"refs/remotes/origin/{fix.BRANCH}", "HEAD")
        self.refused(root, "already")
        for name in ("", "refs/heads/x"):
            self.refused(repo(PLAIN), "not a branch name", branch=name)


@unittest.skipIf(GIT is None, "git is not installed, so fix's branch cannot be tried")
class Atomic(unittest.TestCase):
    def fail_on(self, n, error=None):
        real, seen = fix._put, []
        error = error or OSError(28, "No space left on device")

        def put_(item, *a):
            seen.append(item)
            if len(seen) == n:
                raise error
            return real(item, *a)
        return mock.patch.object(fix, "_put", put_)

    def test_the_third_write_failing_leaves_no_trace(self):
        for kw in ({}, {"no_branch": True}):
            root = repo({**PLAIN, "robots.txt": BLOCKING})
            before = state(root)
            with self.fail_on(3), self.assertRaisesRegex(fix.FixError, "No space left.*as it was"):
                run(root, **kw)
            self.assertEqual(state(root), before)
            self.assertEqual(git(root, "branch", "--show-current").strip(), "main")
            with self.assertRaisesRegex(fix.FixError, "nothing to undo"):
                fix.undo(root)

    def test_ctrl_c_and_other_errors_roll_back_too(self):
        for error, raised in ((KeyboardInterrupt(), KeyboardInterrupt), (ValueError("odd"), fix.FixError)):
            root = repo({**NEXT, "public/robots.txt": BLOCKING})
            before = state(root)
            with self.fail_on(4, error), self.assertRaises(raised):
                run(root)
            self.assertEqual(state(root), before)
            self.assertFalse((root / ".github").exists())

    def test_a_folder_that_cannot_be_written(self):
        if os.name == "nt" or (hasattr(os, "geteuid") and os.geteuid() == 0):
            self.skipTest("this machine writes into a read-only folder")
        root = repo({**PLAIN, ".github/workflows/x.yml": "name: x\n"})
        os.chmod(root / ".github/workflows", 0o555)
        self.addCleanup(os.chmod, root / ".github/workflows", 0o755)
        before = state(root)
        with self.assertRaisesRegex(fix.FixError, "marmalade-gate.yml"):
            run(root)
        self.assertEqual(state(root), before)

    def test_a_changed_file_is_swapped_in_whole(self):
        root = repo({**PLAIN, "robots.txt": BLOCKING})
        before = state(root)
        with mock.patch("os.replace", side_effect=OSError(5, "boom")), self.assertRaises(fix.FixError):
            run(root)
        self.assertEqual(state(root), before)
        self.assertEqual(list(root.rglob(".marmalade-*")), [])

    def test_a_file_that_changes_while_it_runs_is_not_written_over(self):
        root = repo({**PLAIN, "robots.txt": BLOCKING})
        real = fix._plan_twins

        def late(*a):
            put(root, {"robots.txt": "User-agent: *\nDisallow: /mine/\n"})
            return real(*a)
        with mock.patch.object(fix, "_plan_twins", late), self.assertRaisesRegex(fix.FixError, "changed while this ran|uncommitted"):
            run(root)
        self.assertIn("/mine/", (root / "robots.txt").read_text(encoding="utf-8"))

    def test_the_last_look_before_a_write(self):
        for name, body in (("robots.txt", "User-agent: *\nDisallow: /mine/\n"), ("llms.txt", "# mine, written meanwhile\n")):
            root = repo({**PLAIN, "robots.txt": BLOCKING})
            real = fix._plan_twins

            def late(*a, root=root, name=name, body=body, real=real):
                put(root, {name: body})
                return real(*a)
            with mock.patch.object(fix, "_plan_twins", late), self.assertRaisesRegex(fix.FixError, "changed while this ran.*the repository is as it was"):
                run(root, no_branch=True)
            self.assertEqual((root / name).read_text(encoding="utf-8"), body)
            self.assertEqual(git(root, "status", "--porcelain").split(), ["M" if name == "robots.txt" else "??", name])

    def test_bytes_that_did_not_reach_the_disk_are_noticed(self):
        root = repo(PLAIN)
        before = state(root)
        with mock.patch.object(fix, "_on_disk", return_value=b"half"), self.assertRaisesRegex(fix.FixError, "not what was written|as it was"):
            run(root)
        self.assertEqual(state(root), before)

    def test_large_drafts_are_written_whole(self):
        big = " ".join(["Quillbase keeps invoices for small studios in one place today."] * 4000)
        pages = {f"/p{i}": f"<html><head><title>P{i}</title></head><body><main><h1>P{i}</h1><p>{i} {big}</p></main></body></html>" for i in range(8)}
        served = {"/": HOME, "/robots.txt": BLOCKING, "/sitemap.xml": "<urlset>" + "".join(f"<url><loc>{BASE}{p}</loc></url>" for p in pages) + "</urlset>", **pages}

        def get(url, **_):
            path = url.removeprefix(BASE) or "/"
            return (200, served[path]) if url.startswith(BASE) and path in served else (404, "")
        root = repo(PLAIN)
        r = run(root, get=get)
        self.assertGreater((root / "llms-full.txt").stat().st_size, 1_000_000)
        self.assertIn("index.html", paths(r))
        again = run(root, get=get)
        self.assertEqual(again["written"], [])
        self.assertEqual(again["score"]["expected"], r["score"]["expected"])
        big_index = INDEX.replace("Hello", "x" * (999_900 - len(INDEX)))
        self.assertIn("index.html", paths(run(repo({"index.html": big_index}))))


@unittest.skipIf(GIT is None, "git is not installed, so fix's branch cannot be tried")
class Undo(unittest.TestCase):
    FILES = {**PLAIN, "robots.txt": BLOCKING}

    def test_puts_everything_back(self):
        for kw in ({}, {"no_branch": True}):
            root = repo(self.FILES)
            before = state(root)
            r = run(root, **kw)
            self.assertEqual(r["undo"], [f"marmalade fix --undo --repo {shlex.quote(str(root))}"])
            fix.undo(root)
            self.assertEqual(state(root), before)
            self.assertFalse((root / ".github").exists())
            self.assertFalse((root / ".git/marmalade-fix.json").exists())
            with self.assertRaisesRegex(fix.FixError, "nothing to undo"):
                fix.undo(root)

    def test_edits_made_since_are_left_and_named(self):
        root = repo(self.FILES)
        run(root)
        put(root, {"llms.txt": "# mine\n", "index.html": (root / "index.html").read_text(encoding="utf-8") + "<!-- mine -->\n"})
        said = fix.undo(root)
        self.assertEqual({x["path"] for x in said["left"]}, {"llms.txt", "index.html"})
        self.assertIn("still in the folder, now on main", fix.undo_text(said))
        self.assertEqual((root / "llms.txt").read_text(encoding="utf-8"), "# mine\n")
        self.assertIn("<!-- mine -->", (root / "index.html").read_text(encoding="utf-8"))
        self.assertEqual((root / "robots.txt").read_text(encoding="utf-8"), BLOCKING)
        self.assertEqual(git(root, "branch", "--show-current").strip(), "main")
        self.assertEqual(git(root, "branch", "--list", fix.BRANCH), "")

    def test_commits_on_the_branch_are_kept(self):
        root = repo(self.FILES)
        run(root)
        git(root, "add", "-A")
        git(root, "commit", "-qm", "reviewed")
        tip = git(root, "rev-parse", "HEAD")
        said = fix.undo(root)
        self.assertEqual(git(root, "branch", "--show-current").strip(), "main")
        self.assertEqual(git(root, "rev-parse", fix.BRANCH), tip)
        self.assertEqual(git(root, "status", "--porcelain"), "")
        self.assertEqual((root / "robots.txt").read_text(encoding="utf-8"), BLOCKING)
        self.assertIn("commits of its own", " ".join(said["notes"]))

    def test_after_a_merge_nothing_is_taken_out(self):
        root = repo(self.FILES)
        run(root)
        git(root, "add", "-A")
        git(root, "commit", "-qm", "reviewed")
        git(root, "checkout", "-q", "main")
        git(root, "merge", "-q", fix.BRANCH)
        git(root, "branch", "-d", fix.BRANCH)
        before = state(root)
        said = fix.undo(root)
        self.assertEqual(state(root), before)
        self.assertEqual(said["undone"], [])

    def test_part_committed_and_staged(self):
        root = repo(self.FILES)
        run(root)
        git(root, "add", "llms.txt")
        git(root, "commit", "-qm", "one of them")
        git(root, "add", "robots.txt", "llms-full.txt")
        fix.undo(root)
        self.assertEqual(git(root, "branch", "--show-current").strip(), "main")
        self.assertEqual(git(root, "status", "--porcelain", "--untracked-files=all"), "")
        self.assertIn(fix.BRANCH, git(root, "branch", "--list"))

    def test_a_staged_edit_of_the_persons_is_left(self):
        root = repo(self.FILES)
        run(root)
        draft = (root / "llms.txt").read_bytes()
        put(root, {"llms.txt": "# mine\n"})
        git(root, "add", "llms.txt")
        (root / "llms.txt").write_bytes(draft)
        said = fix.undo(root)
        self.assertIn("llms.txt", {x["path"] for x in said["left"]})
        self.assertIn("# mine", git(root, "show", ":llms.txt"))

    def test_outside_git_the_record_sits_beside_the_files_and_goes(self):
        root = repo(PLAIN, commit=False)
        with mock.patch.dict(os.environ, {"GIT_CEILING_DIRECTORIES": str(root.parent)}):
            self.assertIn("do not publish it", " ".join(run(root, no_branch=True)["notes"]))
            self.assertTrue((root / ".marmalade-fix.json").is_file())
            fix.undo(root)
        self.assertEqual(tree(root), {"index.html": INDEX.encode()})

    def test_two_runs_are_undone_one_at_a_time(self):
        root = repo(self.FILES)
        before = state(root)
        run(root, no_branch=True)
        first = state(root)
        (root / "llms.txt").unlink()
        run(root, no_branch=True)
        fix.undo(root)
        self.assertFalse((root / "llms.txt").exists())
        put(root, {"llms.txt": first[2]["llms.txt"].decode()})
        fix.undo(root)
        self.assertEqual(state(root), before)

    def test_a_record_cannot_reach_outside(self):
        root = repo(PLAIN)
        outside = Path(tempfile.mkdtemp()).resolve()
        put(outside, {"keep": "kept"})
        rel = os.path.relpath(outside / "keep", root)
        entry = {"branch": None, "previous": None, "base": None, "dirs": [], "files": [
            {"path": rel, "before": None, "after": fix._digest(b"kept"), "passes": []},
            {"path": ".git/HEAD", "before": None, "after": fix._digest((root / ".git/HEAD").read_bytes()), "passes": []}]}
        put(root, {".git/marmalade-fix.json": json.dumps({"tool": "marmalade fix", "runs": [entry]})})
        said = fix.undo(root)
        self.assertEqual(said["undone"], [])
        self.assertTrue((outside / "keep").exists())
        self.assertTrue((root / ".git/HEAD").exists())
        put(root, {".git/marmalade-fix.json": "{}"})
        with self.assertRaisesRegex(fix.FixError, "not a record"):
            fix.undo(root)


@unittest.skipIf(GIT is None, "git is not installed, so fix's branch cannot be tried")
class YoursToKeep(unittest.TestCase):
    def test_an_edited_identity_block_is_left(self):
        root = repo({**PLAIN, "robots.txt": BLOCKING})
        first = run(root)
        text = (root / "index.html").read_text(encoding="utf-8")
        mine = text.replace('"name": "Quillbase"', '"name": "Quillbase",\n      "legalName": "Quillbase Ltd"', 1)
        self.assertNotEqual(text, mine)
        put(root, {"index.html": mine})
        git(root, "add", "-A")
        git(root, "commit", "-qm", "reviewed")
        r = run(root)
        self.assertEqual((root / "index.html").read_text(encoding="utf-8"), mine)
        self.assertEqual(r["written"], [])
        self.assertIn("left as you have it", " ".join(a["why"] for a in r["already"]))
        self.assertLess(r["score"]["expected"], first["score"]["expected"])

    def test_crlf_checkouts_still_count_as_the_same(self):
        root = repo(PLAIN)
        first = run(root)
        for w in first["written"]:
            p = root / w["path"]
            p.write_bytes(p.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
        r = run(root)
        self.assertEqual(r["written"], [])
        self.assertEqual(r["score"]["expected"], first["score"]["expected"])
        self.assertNotIn("differs", " ".join(x["why"] for x in r["left"]))


@unittest.skipIf(GIT is None, "git is not installed, so fix's branch cannot be tried")
class Score(unittest.TestCase):
    def test_a_robots_file_that_was_already_right_counts_for_nothing(self):
        r = run(repo({**PLAIN, "robots.txt": VIRTUAL}))
        self.assertNotIn("robots.txt", paths(r))
        without = run(repo(PLAIN), get=site(robots=VIRTUAL))
        self.assertLess(r["score"]["expected"], without["score"]["expected"])
        self.assertIn("not served from there", " ".join(a["why"] for a in r["already"]))

    def test_the_estimate_says_what_it_assumes(self):
        r = run(repo({**PLAIN, "robots.txt": "User-agent: PerplexityBot\nDisallow: /\n"}))
        self.assertIn("robots.txt", paths(r))
        self.assertIn("assumes", " ".join(r["notes"]))
        r = run(repo(PLAIN))                        # the live site serves a robots.txt the repository does not hold
        robots_passes = [w for w in r["written"] if w["path"] == "robots.txt"]
        self.assertTrue(robots_passes)
        self.assertIn("not counted", " ".join(r["notes"]))
        self.assertLess(r["score"]["expected"], run(repo({**PLAIN, "robots.txt": BLOCKING}))["score"]["expected"])

    def test_the_sitemap_line_is_only_the_address_the_audit_found(self):
        served = {"/": HOME, "/pricing": PAGE, "/about": PAGE, "/robots.txt": BLOCKING, "/sitemap_index.xml": SITEMAP}

        def get(url, **_):
            path = url.removeprefix(BASE) or "/"
            return (200, served[path]) if url.startswith(BASE) and path in served else (404, "")
        root = repo({**PLAIN, "robots.txt": BLOCKING})
        run(root, get=get)
        new = (root / "robots.txt").read_text(encoding="utf-8")
        self.assertNotIn("/sitemap.xml", new)
        self.assertIn(f"Sitemap: {BASE}/sitemap_index.xml", new)
        root = repo({**PLAIN, "robots.txt": BLOCKING})
        del served["/sitemap_index.xml"]
        run(root, get=get)
        self.assertNotIn("Sitemap:", (root / "robots.txt").read_text(encoding="utf-8"))


ELEVENTY = {"package.json": '{"devDependencies": {"@11ty/eleventy": "3"}}'}
VITE = {"package.json": '{"devDependencies": {"vite": "7"}}', "index.html": INDEX}


def roots(result):
    """The root files a run wrote."""
    return sorted(p for p in paths(result) if p.endswith(("robots.txt", "llms.txt", "llms-full.txt")) or p in key_files(result))


@unittest.skipIf(GIT is None, "git is not installed, so fix's branch cannot be tried")
class Places(unittest.TestCase):
    def none(self, files, words="", **kw):
        r = run(repo(files), **kw)
        self.assertEqual(roots(r), [], files)
        self.assertIn(words, left(r)["llms.txt"]["why"], files)
        return r

    def under(self, files, folder, **kw):
        r = run(repo(files), **kw)
        self.assertIn(folder + "llms.txt", roots(r), files)
        self.assertEqual({p.removesuffix(p.rsplit("/", 1)[-1]) for p in roots(r)}, {folder}, files)
        return r

    def test_a_glob_does_not_hide_a_setting(self):
        config_ = ("export default { vite:{server:{watch:{ignored:['**/data/**']}}},\n  publicDir: './static-files',\n"
                   "  markdown:{include:['**/*.md']} }\n")
        self.none({**ASTRO, "astro.config.mjs": config_}, "astro.config.mjs")
        self.none({**VITE, "vite.config.js": config_}, "vite.config.js")

    def test_a_setting_in_an_imported_file(self):
        self.none({**VITE, "vite.config.js": "import shared from './build/shared.js'\nexport default shared\n",
                   "build/shared.js": "export default { publicDir: 'assets' }\n"}, "build/shared.js")
        self.none({**VITE, "vite.config.js": "import shared from './nowhere'\nexport default shared\n"}, "nowhere")

    def test_flags_and_base_paths(self):
        self.none({**VITE, "package.json": '{"devDependencies": {"vite": "7"}, "scripts": {"build": "vite build web"}}'}, "package.json")
        self.none({**ASTRO, "package.json": '{"dependencies": {"astro": "5"}, "scripts": {"build": "astro build --config x.mjs"}}'}, "package.json")
        for files, named in (({**ASTRO, "astro.config.mjs": "export default {base: '/docs'}"}, "astro.config.mjs"),
                             ({**NEXT, "next.config.js": "module.exports = {basePath: '/docs'}"}, "next.config.js"),
                             ({**HUGO, "hugo.toml": 'baseURL = "https://quillbase.example/docs/"\n'}, "hugo.toml"),
                             ({**JEKYLL, "_config.yml": "baseurl: /docs\n"}, "_config.yml")):
            self.none(files, named)

    def test_hugo_config_in_every_format(self):
        for name, body in (("config/_default/config.yml", "enableRobotsTXT: true\n"), ("hugo.yml", "enableRobotsTXT: true\n"),
                           ("config.json", '{"enableRobotsTXT": true}'), ("config/_default/hugo.json", '{"enableRobotsTXT": true}'),
                           ("config/production/hugo.yaml", "enableRobotsTXT: true\n")):
            r = run(repo({**HUGO, name: body}))
            self.assertNotIn("static/robots.txt", paths(r), name)
            self.assertIn("enableRobotsTXT", left(r)["robots.txt"]["why"], name)
        for name, body in (("hugo.yml", "staticDir: assets\n"), ("config/_default/module.yml", "mounts:\n- source: a\n  target: static\n"),
                           ("config/_default/languages.toml", '[de]\nstaticDir2 = "x"\n')):
            self.none({**HUGO, name: body}, name)
        files = {"config.yml": "title: x\n", "content/a.md": "x", "layouts/baseof.html": "<head></head>"}
        self.assertEqual(run(repo(files))["framework"], "hugo")

    def test_nuxt_by_version(self):
        def nuxt(version, **more):
            return {"package.json": json.dumps({"dependencies": {"nuxt": version}}), "nuxt.config.js": "export default {}",
                    "public/favicon.ico": "x", **more}
        self.under(nuxt("^2.17.0", **{"static/favicon.ico": "x"}), "static/")
        self.under(nuxt("^3.12.0"), "public/")
        self.under(nuxt("~4.0.1"), "public/")
        self.under(nuxt("^2 || ^3", **{"node_modules/nuxt/package.json": '{"version": "3.14.0"}', ".gitignore": "node_modules\n"}), "public/")
        for version in ("latest", "^2 || ^3", ">=2"):
            self.none(nuxt(version), "version")
        self.none({**nuxt("3"), "nuxt.config.ts": "export default {srcDir: 'src'}"}, "nuxt.config.ts")
        self.none({**nuxt("2"), "nuxt.config.ts": "export default {dir: {static: 'assets'}}"}, "nuxt.config.ts")

    def test_a_host_setting_that_could_move_the_folder(self):
        for extra, named in (({"netlify.toml": '[build]\n publish = "site"\n', "site/index.html": INDEX}, "netlify.toml"),
                             ({"netlify.toml": '[build]\n base = "web"\n'}, "netlify.toml"),
                             ({"netlify.toml": "# publish is set in the dashboard\n"}, "netlify.toml"),
                             ({"firebase.json": '{"hosting":{"public":"public"}}', "public/index.html": INDEX}, "firebase.json"),
                             ({"vercel.json": '{"outputDirectory":"web"}'}, "vercel.json"),
                             ({"vercel.json": "{}", "public/a.txt": "x"}, "vercel.json"),
                             ({"wrangler.toml": 'name = "x"\n'}, "wrangler.toml"),
                             ({"docs/index.html": INDEX}, "docs"),
                             ({".github/workflows/pages.yml": "- uses: actions/upload-pages-artifact@v3\n  with:\n    path: web\n"}, "pages.yml"),
                             ({"package.json": '{"scripts": {"deploy": "gh-pages -d web"}}'}, "gh-pages")):
            r = self.none({**PLAIN, **extra}, named)
            self.assertNotIn("index.html", paths(r), extra)
        self.under({**PLAIN, "netlify.toml": '[[headers]]\n  for = "/*"\n', "firebase.json": "{}"}, "")

    def test_the_head_follows_the_root_you_name(self):
        r = run(repo({**PLAIN, "www/a": "x"}), root="www")
        self.assertNotIn("index.html", paths(r))
        r = run(repo({**PLAIN, "www/index.html": INDEX}), root="www")
        self.assertIn("www/index.html", paths(r))
        self.assertNotIn("index.html", paths(r))
        with self.assertRaisesRegex(fix.FixError, "--root"):
            run(repo(PLAIN), root="")

    def test_a_server_app_gets_nothing(self):
        for extra in ({"manage.py": "", "requirements.txt": "django"}, {"config.ru": "run App"}, {"artisan": "", "composer.json": "{}"},
                      {"app.py": "app = Flask(__name__)"}, {"requirements.txt": "Flask==3\n"}):
            with self.assertRaisesRegex(fix.FixError, "server-side app.*Nothing was written.*--root"):
                run(repo({**PLAIN, **extra}))
        for package in ("express", "fastify"):
            with self.assertRaisesRegex(fix.FixError, "server-side app"):
                run(repo({"package.json": '{"dependencies": {"%s": "5"}, "devDependencies": {"vite": "7"}}' % package, **PLAIN}))
        self.none({**NEXT, "package.json": '{"dependencies": {"next": "15", "express": "5"}}'}, "express")

    def test_root_names_the_folder(self):
        for files, folder, framework in (({**PLAIN, "manage.py": "", "static/a": "x"}, "static/", None),
                                         ({**ASTRO, "astro.config.mjs": "export default {publicDir: 'files'}", "files/a": "x"}, "files/", "astro"),
                                         ({"server.rb": "x", "www/a": "x"}, "www/", None)):
            r = self.under(files, folder, root=folder)
            self.assertEqual(r["framework"], framework)
            self.assertIn("marmalade", fix.text(r))
        for bad in ("../x", "nowhere", "/etc", ".git"):
            with self.assertRaisesRegex(fix.FixError, "--root"):
                run(repo({**PLAIN, "a/b": "x"}), root=bad)

    def test_code_that_answers_for_a_root_file(self):
        for files, named in (({**NEXT, "middleware.ts": "if (p === '/robots.txt') return new Response('x')"}, "middleware.ts"),
                             ({**NEXT, "src/proxy.ts": "if (p === '/robots.txt') return r"}, "src/proxy.ts"),
                             ({**ASTRO, "astro.config.mjs": "export default {srcDir: 'web'}", "web/pages/robots.txt.ts": "x"}, "web/pages/robots.txt.ts"),
                             ({**PLAIN, "_redirects": "/robots.txt /api/robots 200\n"}, "_redirects"),
                             ({**NEXT, "vercel.json": '{"rewrites":[{"source":"/robots.txt","destination":"/api/r"}]}'}, "vercel.json"),
                             ({**NEXT, "package.json": '{"dependencies": {"next": "15"}, "scripts": {"postbuild": "node robots.js"}}'}, "package.json")):
            r = run(repo(files))
            self.assertNotIn("robots.txt", [p.rsplit("/", 1)[-1] for p in paths(r)], files)
            self.assertIn(named, left(r)["robots.txt"]["why"], files)

    def test_folders_of_other_peoples_code_are_not_read(self):
        r = run(repo({**NEXT, "node_modules/x/robots.txt": "x", "dist/robots.txt": "x", "vendor/y/llms.txt": "x"}))
        self.assertLessEqual({"public/robots.txt", "public/llms.txt"}, paths(r))

    def test_the_head_in_comments_and_attributes(self):
        for body in ('<body>{{/* </head> */}}</body>', '<body data-x="</head>"></body>', '<body><style>a{content:"</head>"}</style></body>',
                     '<body>{{ "</head>" }}</body>', '<!-- </head>'):
            self.assertIsNone(fix.with_identity(body, "{}")[0], body)
        started = time.monotonic()
        for nasty in ("<!--" * 240_000, "<script " * 120_000, '<a "' * 200_000, "{{" * 400_000, "{% comment %}" * 70_000):
            fix.with_identity(nasty, "{}")
        self.assertLess(time.monotonic() - started, 5)

    def test_messages(self):
        r = run(repo({"package.json": '{"dependencies":{"@sveltejs/kit":"2"}}'}))
        self.assertIn("src/app.html, which this version does not edit", left(r)["identity JSON-LD"]["why"])
        root = repo(PLAIN)
        r = run(root)
        for command in r["next"][:3]:
            self.assertIn(f"git -C {shlex.quote(str(root))}", command)
        outer = repo({".gitignore": "web\n"})
        put(outer, {"web/index.html": INDEX})
        with self.assertRaisesRegex(fix.FixError, "does not track") as caught:
            run(outer / "web")
        self.assertNotIn("git init", str(caught.exception))
        r = run(outer / "web", no_branch=True)
        self.assertFalse((outer / "web/.github").exists())
        self.assertIn("top of", left(r)[".github/workflows/marmalade-gate.yml"]["why"])


@unittest.skipIf(GIT is None, "git is not installed, so fix's branch cannot be tried")
class Git(unittest.TestCase):
    def marker(self):
        path = Path(tempfile.mkdtemp()).resolve() / "ran"
        return path, f"echo ran >> {shlex.quote(path.as_posix())}"

    def filtered(self):
        root = repo({**PLAIN, ".gitattributes": "*.html filter=x\n"})
        mark, command = self.marker()
        git(root, "config", "filter.x.clean", f"sh -c {shlex.quote(command + '; cat')}")
        git(root, "config", "filter.x.smudge", "cat")
        os.utime(root / "index.html", (1, 1))
        return root, mark

    def test_a_filter_of_the_repository_never_runs(self):
        root, mark = self.filtered()
        r = run(root, dry_run=True)
        self.assertIn("filter.x", r["blockers"][0])
        with self.assertRaisesRegex(fix.FixError, "filter.x"):
            run(root)
        self.assertTrue(run(root, no_branch=True)["written"])
        fix.undo(root)
        self.assertFalse(mark.exists())

    def test_a_filter_of_the_persons_own_does_not_run_on_a_dry_run(self):
        root = repo({**PLAIN, ".gitattributes": "*.html filter=x\n"})
        mark, command = self.marker()
        mine = Path(tempfile.mkdtemp()).resolve() / "gitconfig"
        mine.write_text(f'[filter "x"]\n\tclean = "{command}; cat"\n', encoding="utf-8")
        os.utime(root / "index.html", (1, 1))
        with mock.patch.dict(os.environ, {"GIT_CONFIG_GLOBAL": str(mine)}):
            r = run(root, dry_run=True)
        self.assertFalse(mark.exists())
        self.assertEqual(r["blockers"], [])
        self.assertIn("real run will check", " ".join(r["notes"]))

    def test_a_submodules_filter_does_not_run(self):
        root = repo(PLAIN)
        sub = repo({"a.txt": "x", ".gitattributes": "*.txt filter=y\n"})
        git(root, "-c", "protocol.file.allow=always", "submodule", "add", "-q", str(sub), "sub")
        git(root, "commit", "-qm", "sub")
        mark, command = self.marker()
        git(root / "sub", "config", "filter.y.clean", f"sh -c {shlex.quote(command + '; cat')}")
        os.utime(root / "sub/a.txt", (1, 1))
        run(root)
        self.assertFalse(mark.exists())

    def test_hooks_fsmonitor_and_hook_settings_do_not_run(self):
        root = repo(PLAIN)
        mark, command = self.marker()
        script = root / ".git" / "watch.sh"
        put(root, {".git/watch.sh": f"#!/bin/sh\n{command}\n", ".git/hooks/reference-transaction": f"#!/bin/sh\n{command}\n",
                   ".git/hooks/post-index-change": f"#!/bin/sh\n{command}\n"})
        for p in (script, root / ".git/hooks/reference-transaction", root / ".git/hooks/post-index-change"):
            p.chmod(0o755)
        git(root, "config", "core.fsmonitor", script.as_posix())
        mark.unlink(missing_ok=True)
        run(root)
        fix.undo(root)
        self.assertFalse(mark.exists())

    def test_git_dir_in_the_environment_is_not_followed(self):
        root, other = repo(PLAIN), repo(PLAIN)
        before = tree(other)
        with mock.patch.dict(os.environ, {"GIT_DIR": str(other / ".git"), "GIT_WORK_TREE": str(other)}):
            run(root)
        self.assertEqual(tree(other), before)
        self.assertTrue((root / ".git/marmalade-fix.json").is_file())

    def test_only_git_runs_and_nothing_is_committed_or_pushed(self):
        root = repo(PLAIN)
        remote = Path(tempfile.mkdtemp()).resolve()
        git(remote, "init", "-q", "--bare")
        git(root, "remote", "add", "origin", str(remote))
        git(root, "config", "push.default", "current")
        real, seen = subprocess.run, []

        def watched(args, *a, **k):
            seen.append(list(args))
            return real(args, *a, **k)
        config_before = (root / ".git/config").read_bytes()
        with mock.patch.object(fix.subprocess, "run", watched):
            run(root)
            fix.undo(root)
        verbs = set()
        for args in seen:
            if "check-ref-format" in args:       # it takes no "--"; a name that begins with "-" is refused before it
                continue
            if "--" in args:                # every path or branch name git is given comes after it
                self.assertFalse([a for a in args[:args.index("--")] if a.startswith(str(root)) or a == fix.BRANCH], args)
            else:
                self.assertFalse([a for a in args if a.startswith(str(root)) or a == fix.BRANCH], args)
            self.assertEqual(args[0], "git")
            rest = args[1:]
            while rest[0].startswith("-"):
                rest = rest[2:] if rest[0] == "-c" else rest[1:]
            verbs.add(rest[0])
        self.assertFalse(verbs & {"push", "commit", "fetch", "pull", "add", "reset", "stash", "clean", "restore", "merge", "rebase", "remote"}, verbs)
        self.assertEqual(git(remote, "for-each-ref"), "")
        self.assertEqual((root / ".git/config").read_bytes(), config_before)

    def test_a_worktree_keeps_its_own_record(self):
        root = repo(PLAIN)
        other = Path(tempfile.mkdtemp()).resolve() / "w"
        git(root, "worktree", "add", "-q", "-b", "side", str(other))
        before = state(other)
        run(other)
        self.assertFalse((root / ".git/marmalade-fix.json").exists())
        fix.undo(other)
        self.assertEqual(state(other), before)


@unittest.skipIf(GIT is None, "git is not installed, so fix's branch cannot be tried")
class Command(unittest.TestCase):
    def call(self, *argv):
        real = fix.run
        out = io.StringIO()
        with mock.patch.object(fix, "run", lambda *a, **k: real(*a, get=site(), **k)), \
                mock.patch("marmalade.research._public", lambda url: True), contextlib.redirect_stdout(out):
            code = cli.main(list(argv))
        return code, out.getvalue()

    def test_dry_run_then_json(self):
        root = repo(PLAIN)
        code, said = self.call("fix", SITE, "--repo", str(root), "--dry-run")
        self.assertEqual(code, 0)
        self.assertIn("Dry run", said)
        code, said = self.call("fix", SITE, "--repo", str(root), "--json")
        data = json.loads(said)
        self.assertEqual((code, data["branch"]), (0, fix.BRANCH))
        self.assertIn("estimate", json.dumps(data["score"]))

    def test_a_project_names_the_site_and_keeps_the_key(self):
        root = repo(PLAIN)
        project = repo({"marmalade.toml": f'[brand]\nname = "Quillbase"\ndomain = "{SITE}"\n'}, commit=False)
        code, _ = self.call("--dir", str(project), "fix", "--repo", str(root), "--dry-run")
        self.assertEqual((code, sorted(p.name for p in project.iterdir())), (0, ["marmalade.toml"]))
        self.call("--dir", str(project), "fix", "--repo", str(root))
        with contextlib.closing(config.db(project)) as conn:
            stored = config.get_meta(conn, "indexnow")
        self.assertTrue((root / f"{stored['key']}.txt").is_file())

    def test_undo_and_root_from_the_command_line(self):
        root = repo({**PLAIN, "www/a": "x"})
        before = state(root)
        code, said = self.call("fix", SITE, "--repo", str(root), "--root", "www")
        self.assertEqual(code, 0)
        self.assertTrue((root / "www/llms.txt").is_file())
        code, said = self.call("fix", "--repo", str(root), "--undo")
        self.assertEqual(code, 0)
        self.assertIn("Removed", said)
        self.assertEqual(state(root), before)
        for extra in ([SITE], ["--dry-run"], ["--root", "www"], ["--no-branch"], ["--branch", "x"]):
            with self.assertRaises(SystemExit) as caught:
                self.call("fix", *extra, "--repo", str(root), "--undo")
            self.assertIn("--undo", str(caught.exception.code))

    def test_a_project_key_is_not_replaced_and_only_kept_when_placed(self):
        project = repo({"marmalade.toml": f'[brand]\nname = "Quillbase"\ndomain = "{SITE}"\n'}, commit=False)

        def stored():
            with contextlib.closing(config.db(project)) as conn:
                return config.get_meta(conn, "indexnow")
        self.call("--dir", str(project), "fix", "--repo", str(repo({"package.json": '{"devDependencies": {"@11ty/eleventy": "3"}}'})))
        self.assertIsNone(stored())
        self.call("--dir", str(project), "fix", "--repo", str(repo(PLAIN)))
        first = stored()["key"]
        _, said = self.call("--dir", str(project), "fix", "--repo", str(repo({**PLAIN, "b" * 32 + ".txt": "b" * 32})))
        self.assertEqual(stored()["key"], first)
        self.assertIn("not replaced", said)

    def test_errors_end_with_a_sentence(self):
        with self.assertRaises(SystemExit) as caught:
            self.call("fix", SITE, "--repo", str(repo({})))
        self.assertIn("Could not tell", str(caught.exception.code))
        with self.assertRaises(SystemExit) as caught:
            self.call("fix", SITE, "--branch", "x", "--no-branch")
        self.assertIn("--no-branch", str(caught.exception.code))


def dependency(name, **more):
    return {"package.json": json.dumps({"dependencies": {name: "4"}}), "public/favicon.ico": "x", "static/favicon.ico": "x",
            "src/main.js": "", **more}


# (the framework's package, a config file it loads, the folder a site that names nothing gets its root files in)
FAMILIES = (("next", "next.config", "public/"), ("astro", "astro.config", "public/"), ("nuxt", "nuxt.config", "public/"),
            ("@sveltejs/kit", "svelte.config", "static/"), ("gatsby", "gatsby-config", "static/"), ("@docusaurus/core", "docusaurus.config", "static/"),
            ("vite", "vite.config", "public/"))


def why(result, what="llms.txt"):
    return left(result)[what]["why"]


# the site-path settings as their generators write them: Hugo's new-site skeleton, and the config files of the
# create-docusaurus classic template and of jekyll/lib/site_template, copied whole
STOCK_HUGO = "baseURL = 'https://example.org/'\nlanguageCode = 'en-us'\ntitle = 'My New Hugo Site'\n"
STOCK_DOCUSAURUS = r'''// @ts-check
// `@type` JSDoc annotations allow editor autocompletion and type checking
// (when paired with `@ts-check`).
// There are various equivalent ways to declare your Docusaurus config.
// See: https://docusaurus.io/docs/api/docusaurus-config

import {themes as prismThemes} from 'prism-react-renderer';

// This runs in Node.js - Don't use client-side code here (browser APIs, JSX...)

/** @type {import('@docusaurus/types').Config} */
const config = {
  title: 'My Site',
  tagline: 'Dinosaurs are cool',
  favicon: 'img/favicon.ico',

  // Set the production url of your site here
  url: 'https://your-docusaurus-site.example.com',
  // Set the /<baseUrl>/ pathname under which your site is served
  // For GitHub pages deployment, it is often '/<projectName>/'
  baseUrl: '/',

  // GitHub pages deployment config.
  // If you aren't using GitHub pages, you don't need these.
  organizationName: 'meta', // Usually your GitHub org/user name.
  projectName: 'docusaurus', // Usually your repo name.

  onBrokenLinks: 'throw',

  // Even if you don't use internationalization, you can use this field to set
  // useful metadata like html lang. For example, if your site is Chinese, you
  // may want to replace "en" with "zh-Hans".
  i18n: {
    defaultLocale: 'en',
    locales: ['en'],
  },

  presets: [
    [
      'classic',
      /** @type {import('@docusaurus/preset-classic').Options} */
      ({
        docs: {
          sidebarPath: './sidebars.js',
          // Please change this to your repo.
          // Remove this to remove the "edit this page" links.
          editUrl:
            'https://github.com/meta/docusaurus/tree/main/packages/create-docusaurus/templates/shared/',
        },
        blog: {
          showReadingTime: true,
          feedOptions: {
            type: ['rss', 'atom'],
            xslt: true,
          },
          // Please change this to your repo.
          // Remove this to remove the "edit this page" links.
          editUrl:
            'https://github.com/meta/docusaurus/tree/main/packages/create-docusaurus/templates/shared/',
          // Useful options to enforce blogging best practices
          onInlineTags: 'warn',
          onInlineAuthors: 'warn',
          onUntruncatedBlogPosts: 'warn',
        },
        theme: {
          customCss: './src/css/custom.css',
        },
      }),
    ],
  ],

  themeConfig:
    /** @type {import('@docusaurus/preset-classic').ThemeConfig} */
    ({
      // Replace with your project's social card
      image: 'img/docusaurus-social-card.jpg',
      navbar: {
        title: 'My Site',
        logo: {
          alt: 'My Site Logo',
          src: 'img/logo.svg',
        },
        items: [
          {
            type: 'docSidebar',
            sidebarId: 'tutorialSidebar',
            position: 'left',
            label: 'Tutorial',
          },
          {to: '/blog', label: 'Blog', position: 'left'},
          {
            href: 'https://github.com/meta/docusaurus',
            label: 'GitHub',
            position: 'right',
          },
        ],
      },
      footer: {
        style: 'dark',
        links: [
          {
            title: 'Docs',
            items: [
              {
                label: 'Tutorial',
                to: '/docs/intro',
              },
            ],
          },
          {
            title: 'Community',
            items: [
              {
                label: 'Stack Overflow',
                href: 'https://stackoverflow.com/questions/tagged/docusaurus',
              },
              {
                label: 'Discord',
                href: 'https://discordapp.com/invite/docusaurus',
              },
              {
                label: 'X',
                href: 'https://x.com/docusaurus',
              },
            ],
          },
          {
            title: 'More',
            items: [
              {
                label: 'Blog',
                to: '/blog',
              },
              {
                label: 'GitHub',
                href: 'https://github.com/meta/docusaurus',
              },
            ],
          },
        ],
        copyright: `Copyright © ${new Date().getFullYear()} My Project, Inc. Built with Docusaurus.`,
      },
      prism: {
        theme: prismThemes.github,
        darkTheme: prismThemes.dracula,
      },
    }),
};

export default config;
'''
STOCK_JEKYLL = r'''# Welcome to Jekyll!
#
# This config file is meant for settings that affect your whole blog, values
# which you are expected to set up once and rarely edit after that. If you find
# yourself editing this file very often, consider using Jekyll's data files
# feature for the data you need to update frequently.
#
# For technical reasons, this file is *NOT* reloaded automatically when you use
# 'bundle exec jekyll serve'. If you change this file, please restart the server process.
#
# If you need help with YAML syntax, here are some quick references for you:
# https://learn-the-web.algonquindesign.ca/topics/markdown-yaml-cheat-sheet/#yaml
# https://learnxinyminutes.com/docs/yaml/
#
# Site settings
# These are used to personalize your new site. If you look in the HTML files,
# you will see them accessed via {{ site.title }}, {{ site.email }}, and so on.
# You can create any custom variable you would like, and they will be accessible
# in the templates via {{ site.myvariable }}.

title: Your awesome title
email: your-email@example.com
description: >- # this means to ignore newlines until "baseurl:"
  Write an awesome description for your new site here. You can edit this
  line in _config.yml. It will appear in your document head meta (for
  Google search results) and in your feed.xml site description.
baseurl: "" # the subpath of your site, e.g. /blog
url: "" # the base hostname & protocol for your site, e.g. http://example.com
twitter_username: jekyllrb
github_username:  jekyll

# Build settings
theme: minima
plugins:
  - jekyll-feed

# Exclude from processing.
# The following items will not be processed, by default.
# Any item listed under the `exclude:` key here will be automatically added to
# the internal "default list".
#
# Excluded items can be processed by explicitly listing the directories or
# their entries' file path in the `include:` list.
#
# exclude:
#   - .sass-cache/
#   - .jekyll-cache/
#   - gemfiles/
#   - Gemfile
#   - Gemfile.lock
#   - node_modules/
#   - vendor/bundle/
#   - vendor/cache/
#   - vendor/gems/
#   - vendor/ruby/
'''


def docusaurus(body, **more):
    return dependency("@docusaurus/core", **{"docusaurus.config.js": body, **more})


def hugo(body, name="hugo.toml"):
    return {**{k: v for k, v in HUGO.items() if k != "hugo.toml"}, name: body}


def jekyll(body):
    return {**JEKYLL, "_config.yml": body}


NEXT_15 = '{"dependencies": {"next": "15"}}'


def builds(package, script, **files):
    return {"package.json": json.dumps({"dependencies": {package: "4"}, "scripts": {"build": script}}), **files}


@unittest.skipIf(GIT is None, "git is not installed, so fix's branch cannot be tried")
class Level(unittest.TestCase):
    """Root files are written only when the site is the one at this level and the served folder is already there."""

    def held(self, files, words):
        root = repo(files)
        had = {d for d in ("public", "static") if (root / d).exists()}
        r = run(root)
        self.assertEqual(roots(r), [], (files, r["notes"]))
        self.assertIn(words, why(r), files)
        self.assertIn("--root", left(r)[f"{r['indexnow_key']}.txt"]["how"])
        self.assertEqual({d for d in ("public", "static") if (root / d).exists()}, had)

    def test_a_site_somewhere_else(self):
        public = {"public/favicon.ico": "x"}
        self.held({"package.json": NEXT_15, "nx.json": "{}", "apps/web/next.config.js": "module.exports={basePath:'/app'}",
                   "apps/web/app/layout.tsx": "x"}, "nx.json")
        self.held({"package.json": '{"dependencies":{"astro":"5"}}', "lerna.json": "{}", "sites/a/astro.config.mjs": "export default {}"}, "lerna.json")
        self.held(builds("next", "next build web", **{"web/app/layout.tsx": "x"}), "no settings file")
        self.held(builds("@docusaurus/core", "docusaurus build website", **{"website/docusaurus.config.js": "module.exports={baseUrl:'/docs/'}"}),
                  "website/docusaurus.config.js")
        self.held(builds("nuxt", "nuxi build app", **{"app/app.vue": "x", **public}), "`app`")
        self.held(builds("vite", "vite build --emptyOutDir app", **{"index.html": INDEX, "app/index.html": INDEX, **public}), "`app`")

    def test_each_sign_on_its_own(self):
        for name in ("nx.json", "lerna.json", "rush.json", "angular.json", "turbo.json"):
            self.held({**NEXT, name: "{}"}, name)
        self.held({**NEXT, "pnpm-workspace.yaml": "packages:\n  - apps/*\n"}, "pnpm-workspace.yaml")
        alone = run(repo({**NEXT, "pnpm-workspace.yaml": "ignoredBuiltDependencies:\n  - sharp\n"}))     # pnpm's own settings, one package
        self.assertIn("public/llms.txt", paths(alone), alone["left"])
        self.held({"package.json": NEXT_15, "public/favicon.ico": "x"}, "no source folder")
        self.held({"package.json": NEXT_15, "public/favicon.ico": "x", "app/a": "x", "apps/x/vite.config.js": "x"}, "apps/x/vite.config.js")
        self.held({"package.json": NEXT_15, "app/layout.tsx": "x"}, "there is no public/ folder")
        self.held({**NEXT, "package.json": '{"dependencies":{"next":"15"},"scripts":{"build":"cd web && next build"}}'}, "changes folder")
        self.held({**NEXT, "netlify.toml": '[build]\ncommand = "npx next build web"\n'}, "netlify.toml")
        root = repo({"package.json": NEXT_15, "app/layout.tsx": "x", ".gitignore": "x\n"})
        put(root, {"public/untracked.txt": "x"})
        self.assertEqual(roots(run(root, no_branch=True)), [])
        root = repo({"package.json": '{"workspaces":["a"]}', "web/package.json": NEXT_15, "web/app/a": "x", "web/public/a": "x"})
        self.assertIn("lists workspaces", why(run(root / "web")))

    def test_the_plain_cases_still_work(self):
        for files, folder in ((NEXT, "public/"), (ASTRO, "public/"), (VITE | {"public/a": "x"}, "public/"), (PLAIN, ""),
                              (builds("next", "next build --turbopack", **{"app/a": "x", "public/a": "x"}), "public/"),
                              ({**NEXT, "netlify.toml": '[build]\ncommand = "next build"\n'}, "public/")):
            r = run(repo(files))
            self.assertIn(folder + "llms.txt", paths(r), (files, r["left"]))

    def test_another_sites_settings_file_below_stops_fix_starting_a_folder(self):
        library = {"package.json": '{"name":"my-lib","files":["dist"],"scripts":{"dev":"vite","build":"vite build"},"devDependencies":{"vite":"^7"}}',
                   "vite.config.js": "export default {build: {lib: {entry: 'lib/main.js'}}}\n", "index.html": INDEX, "lib/main.js": "export const x = 1\n",
                   "website/package.json": '{"dependencies":{"@docusaurus/core":"3"}}', "website/docusaurus.config.js": STOCK_DOCUSAURUS,
                   "website/static/img/logo.svg": "<svg/>", "website/docs/intro.md": "# x"}
        self.held(library, "website/docusaurus.config.js")              # the site is the one in website/, and no public/ is made at the top
        docs = run(repo(library) / "website")                           # pointed at it, fix places the files there
        self.assertIn("static/llms.txt", paths(docs), docs["left"])
        self.held({"package.json": NEXT_15, "next.config.mjs": "export default {}\n", "app/layout.tsx": "x",
                   "docs/docusaurus.config.js": STOCK_DOCUSAURUS}, "docs/docusaurus.config.js")
        self.held({"package.json": '{"dependencies":{"nuxt":"4"}}', ".nuxtrc": "telemetry.enabled=false\n", "web/nuxt.config.ts": "export default {}\n",
                   "web/app.vue": "x"}, "there is no public/ folder")    # .nuxtrc is not the settings file that says the app is here
        self.held({"package.json": '{"devDependencies":{"@sveltejs/kit":"2","vite":"7"}}', "vite.config.ts": "export default {}\n",
                   "site/svelte.config.js": "export default {}\n", "site/src/app.html": "x"}, "there is no static/ folder")
        theme = {"hugo.toml": STOCK_HUGO, "content/_index.md": "x", "themes/ananke/exampleSite/hugo.toml": "baseURL = 'https://example.org/blog/'\n",
                 "tests/fixtures/site/hugo.toml": "title = 'x'\n"}
        r = run(repo(theme))                                            # a theme's sample site, or a test fixture, is not another site
        self.assertIn("static/llms.txt", paths(r), r["left"])

    def test_one_app_of_a_workspace_is_fixed_when_repo_names_it(self):
        for marker in ({"package.json": '{"private":true,"workspaces":["apps/*"]}'}, {"pnpm-workspace.yaml": "packages:\n  - apps/*\n", "package.json": "{}"},
                       {"turbo.json": "{}", "package.json": "{}"}):
            app = {f"apps/web/{k}": v for k, v in NEXT.items()}
            root = repo({**marker, **app, "apps/web/next.config.js": "module.exports = {}\n"})
            r = run(root / "apps/web")
            self.assertIn("public/llms.txt", paths(r), (marker, r["left"]))
            self.assertTrue((root / "apps/web/public/llms.txt").is_file())
            bare = run(repo({**marker, **app}) / "apps/web")            # no settings file of its own in the folder named: still left
            self.assertEqual(roots(bare), [], marker)
            whole = repo({**marker, **app, "apps/web/next.config.js": "module.exports = {}\n"})        # and the top of a workspace never gets them
            try:
                self.assertEqual(roots(run(whole)), [], marker)
            except fix.FixError as stopped:
                self.assertIn("Nothing was written", str(stopped))
            self.assertFalse((whole / "public").exists() or (whole / "llms.txt").exists())

    def test_the_scripts_each_generator_writes_do_not_hold_its_own_project(self):
        stock = (("next", {"dev": "next dev --turbopack", "build": "next build --turbopack", "start": "next start", "lint": "eslint"},
                  {"next.config.ts": "export default {}\n", "app/layout.tsx": "x", "public/next.svg": "<svg/>"}, "public/"),
                 ("next", {"dev": "next dev", "build": "next build", "start": "next start", "lint": "next lint"},
                  {"next.config.mjs": "export default {}\n", "src/app/layout.tsx": "x", "public/next.svg": "<svg/>"}, "public/"),
                 ("astro", {"dev": "astro dev", "build": "astro build", "preview": "astro preview", "astro": "astro"},
                  {"astro.config.mjs": "export default {}\n", "src/pages/index.astro": "x", "public/favicon.svg": "<svg/>"}, "public/"),
                 ("vite", {"dev": "vite", "build": "tsc -b && vite build", "lint": "eslint .", "preview": "vite preview"},
                  {"vite.config.ts": "export default {}\n", "index.html": INDEX, "src/main.tsx": "x", "public/vite.svg": "<svg/>"}, "public/"),
                 ("@docusaurus/core", {"docusaurus": "docusaurus", "start": "docusaurus start", "build": "docusaurus build", "swizzle": "docusaurus swizzle",
                                       "deploy": "docusaurus deploy", "clear": "docusaurus clear", "serve": "docusaurus serve",
                                       "write-translations": "docusaurus write-translations", "write-heading-ids": "docusaurus write-heading-ids",
                                       "typecheck": "tsc"},
                  {"docusaurus.config.js": STOCK_DOCUSAURUS, "docs/intro.md": "# x", "static/img/logo.svg": "<svg/>"}, "static/"),
                 ("nuxt", {"build": "nuxt build", "dev": "nuxt dev", "generate": "nuxt generate", "preview": "nuxt preview", "postinstall": "nuxt prepare"},
                  {"nuxt.config.ts": "export default {}\n", "app/app.vue": "x", "public/favicon.ico": "x"}, "public/"))
        versions = {"next": "15.5.0", "astro": "^5.13.0", "vite": "^7.1.0", "@docusaurus/core": "3.9.2", "nuxt": "^4.1.0"}
        for package, scripts, files, folder in stock:
            r = run(repo({"package.json": json.dumps({"dependencies": {package: versions[package]}, "scripts": scripts}), **files}))
            self.assertIn(folder + "llms.txt", paths(r), (package, r["left"]))

    def test_a_port_is_not_a_folder(self):
        for script in ("next dev -p 3001", "next dev --port 3001 --turbopack", "next build --port=3001"):
            r = run(repo(builds("next", script, **{"app/a": "x", "public/a": "x"})))
            self.assertIn("public/llms.txt", paths(r), (script, r["left"]))
        for script in ("next dev -p web", "next dev -p 3001 web", "next dev --port", "next dev -H 3001", "next dev --port=web"):
            self.held(builds("next", script, **{"app/a": "x", "public/a": "x"}), "passes `")

    def test_the_settings_file_here_lets_fix_start_the_served_folder(self):
        hugo = {"hugo.toml": "baseURL = 'https://example.org/'\nlanguageCode = 'en-us'\ntitle = 'My New Hugo Site'\n", "content/_index.md": "x"}
        for files, at in ((hugo, "static/llms.txt"), ({"package.json": NEXT_15, "next.config.js": "module.exports = {}", "app/layout.tsx": "x"}, "public/llms.txt")):
            root = repo(files)
            r = run(root)
            self.assertIn(at, paths(r), (files, r["left"]))
            self.assertTrue((root / at).is_file())
        self.held({"package.json": NEXT_15, "app/layout.tsx": "x"}, "there is no public/ folder")             # no settings file: as before
        self.held({"package.json": NEXT_15, "next.config.js": "x", "app/layout.tsx": "x", "public": "a file, not a folder"}, "there is no public/ folder")
        self.held({"package.json": NEXT_15, "next.config.js": "x", "app/layout.tsx": "x", "nx.json": "{}"}, "nx.json")   # and no other rule is loosened
        self.held(builds("next", "next build web", **{"next.config.js": "x", "app/layout.tsx": "x"}), "`web`")

    def test_a_build_folder_holds_the_head_too(self):
        r = run(repo(builds("vite", "vite build --emptyOutDir app", **{"index.html": INDEX, "public/a": "x"})))
        self.assertNotIn("index.html", paths(r))


@unittest.skipIf(GIT is None, "git is not installed, so fix's branch cannot be tried")
class Spelling(unittest.TestCase):
    """The folder is found in git however its name is typed."""

    def another(self, name, typed):
        base = Path(tempfile.mkdtemp()).resolve()
        made = base / name
        shutil.copytree(repo({**NEXT, "public/robots.txt": BLOCKING}), made, ignore=shutil.ignore_patterns("*.lock"))
        if not (base / typed).exists():
            self.skipTest("this disk tells the two spellings apart")
        r = run(base / typed)
        self.assertEqual(git(made, "branch", "--show-current").strip(), fix.BRANCH)
        self.assertFalse((made / ".marmalade-fix.json").exists())
        self.assertIn("public/robots.txt", paths(r))
        self.assertTrue(fix.undo(base / typed)["undone"])
        self.assertEqual(git(made, "status", "--porcelain"), "")

    def test_another_letter_case(self):
        self.another("MySite", "mysite")

    def test_another_form_of_an_accent(self):
        self.another("caf\u00e9", "cafe\u0301")

    def test_through_a_symlink(self):
        base = Path(tempfile.mkdtemp()).resolve()
        made = repo(NEXT)
        os.symlink(made, base / "link")
        run(base / "link")
        self.assertEqual(git(made, "branch", "--show-current").strip(), fix.BRANCH)

    def test_a_work_tree_the_folder_is_not_in(self):
        root = repo(NEXT)
        git(root, "config", "core.worktree", str(repo(PLAIN)))
        with self.assertRaisesRegex(fix.FixError, "cannot be found there"):
            run(root, dry_run=True)


@unittest.skipIf(GIT is None, "git is not installed, so fix's branch cannot be tried")
class Gate(unittest.TestCase):
    def of(self, body):
        return run(repo({**PLAIN, ".github/workflows/x.yml": body}))

    def test_running_it_or_only_naming_it(self):
        for body in ("jobs:\n  a:\n    steps:\n      - uses: AlexjComeau/marmalade-gate@v1\n", "  - uses: 'alexjcomeau/marmalade-gate@v1' # c\n",
                     "  - run: marmalade gate quillbase.example\n", "  - run: |\n      pip install marmalade-ai\n      marmalade gate x\n",
                     "jobs:\n  a:\n    steps: [{uses: AlexjComeau/marmalade-gate@v1}]\n", "  - run: pip install marmalade-ai && marmalade gate x\n",
                     "  - run: uvx --from marmalade-ai marmalade gate x\n"):
            r = self.of(body)
            self.assertNotIn(fix.GATE, paths(r), body)
            self.assertIn(".github/workflows/x.yml", [a["path"] for a in r["already"]], body)
        for body in ("# TODO: add AlexjComeau/marmalade-gate some day\n", "  - run: ls # then marmalade gate\n", "name: marmalade-gate\n",
                     "  # - uses: AlexjComeau/marmalade-gate@v1\n", "  - run: |\n      ls\n    name: marmalade gate\n",
                     '  - run: echo "marmalade gate is not set up yet"\n', "  - run: ls && echo marmalade gate soon\n",
                     "  - run: |\n      echo 'todo: marmalade gate'\n"):
            r = self.of(body)
            self.assertNotIn(fix.GATE, paths(r), body)
            self.assertIn("does not run it", left(r)[fix.GATE]["why"], body)


@unittest.skipIf(GIT is None, "git is not installed, so fix's branch cannot be tried")
class LetterCase(unittest.TestCase):
    def test_a_file_under_another_case(self):
        for name, what in (("public/Robots.txt", "robots.txt"), ("public/LLMS.txt", "public/llms.txt")):
            r = run(repo({**NEXT, name: BLOCKING}))
            self.assertNotIn(f"public/{what.rsplit('/')[-1]}", paths(r))
            self.assertIn(name, left(r)[what]["why"])

    def test_a_name_git_has_that_the_disk_does_not(self):
        root = repo({**NEXT, "public/Robots.txt": BLOCKING})
        (root / "public/Robots.txt").rename(root / "public/robots.txt")
        r = run(root, no_branch=True)
        self.assertNotIn("public/robots.txt", paths(r))

    def test_the_served_folder_under_another_case(self):
        r = run(repo({"package.json": NEXT_15, "app/layout.tsx": "x", "Public/a": "x"}))
        self.assertEqual(roots(r), [])
        self.assertIn("Public/", why(r))


@unittest.skipIf(GIT is None, "git is not installed, so fix's branch cannot be tried")
class Undoing(unittest.TestCase):
    def ran(self, files=NEXT, **kw):
        root = repo(files)
        run(root, **kw)
        return root

    def test_a_branch_checked_out_elsewhere(self):
        root = self.ran()
        git(root, "worktree", "add", "-q", str(Path(tempfile.mkdtemp()) / "x"), "main")
        before = tree(root)
        with self.assertRaisesRegex(fix.FixError, "another work tree"):
            fix.undo(root)
        self.assertEqual(tree(root), before)

    def test_an_ignored_file_is_not_replaced(self):
        root = repo({**NEXT, ".gitignore": ".env\n"})
        git(root, "checkout", "-q", "-b", "work")
        run(root)
        other = Path(tempfile.mkdtemp()) / "w"
        git(root, "worktree", "add", "-q", str(other), "work")
        put(other, {".env": "THEIRS"})
        git(other, "add", "-f", ".env")
        git(other, "commit", "-qm", "e")
        git(root, "worktree", "remove", "--force", str(other))
        put(root, {".env": "MINE"})
        u = fix.undo(root)
        self.assertEqual((root / ".env").read_text(encoding="utf-8"), "MINE")
        self.assertTrue(u["kept"])
        self.assertIn(".env is in the way", " ".join(u["notes"]))

    def test_a_change_staged_before_a_run_with_no_branch(self):
        root = repo({**NEXT, "public/robots.txt": BLOCKING})
        put(root, {"public/robots.txt": BLOCKING + "# staged\n"})
        git(root, "add", "public/robots.txt")
        run(root, no_branch=True)
        u = fix.undo(root)
        self.assertEqual((root / "public/robots.txt").read_text(encoding="utf-8"), BLOCKING + "# staged\n")
        self.assertEqual(git(root, "status", "--porcelain"), "M  public/robots.txt\n")
        self.assertEqual(u["runs_left"], 0)

    def test_a_file_that_cannot_be_put_back_stays_on_record(self):
        root = self.ran(no_branch=True)
        (root / "public/llms.txt").write_text("other\n", encoding="utf-8")
        git(root, "add", "public/llms.txt")
        made = json.loads((root / ".git" / fix.RECORD).read_text(encoding="utf-8"))
        (root / "public/llms.txt").write_bytes(next(w for w in self.first(root, made) if w))
        u = fix.undo(root)
        self.assertTrue(u["kept"])
        self.assertEqual(u["runs_left"], 1)

    def first(self, root, made):
        """What fix wrote to llms.txt, made again from the same site."""
        r = run(repo(NEXT), dry_run=True)
        yield next(w["content"] for w in r["written"] if w["path"] == "public/llms.txt").encode("utf-8")

    def test_a_hook_in_the_config(self):
        root = self.ran()
        git(root, "config", "hook.mine.command", "touch ran")
        git(root, "config", "hook.mine.event", "reference-transaction")
        before = tree(root)
        with self.assertRaisesRegex(fix.FixError, "hook.mine.command"):
            fix.undo(root)
        self.assertEqual(tree(root), before)
        root = self.ran(no_branch=True)
        git(root, "add", "public/llms.txt")
        git(root, "config", "hook.mine.command", "touch ran")
        u = fix.undo(root)
        self.assertTrue(u["kept"])
        self.assertTrue((root / "public/llms.txt").exists())


@unittest.skipIf(GIT is None, "git is not installed, so fix's branch cannot be tried")
class Kept(unittest.TestCase):
    def test_another_llms_txt_is_said(self):
        r = run(repo({**NEXT, "docs/llms.txt": "x"}))
        self.assertIn("the repository already has docs/llms.txt", why(r))

    @unittest.skipIf(os.name == "nt", "file modes")
    def test_a_replaced_file_keeps_its_mode(self):
        root = repo({**NEXT, "public/robots.txt": BLOCKING})
        (root / "public/robots.txt").chmod(0o640)
        run(root, no_branch=True)
        self.assertEqual((root / "public/robots.txt").stat().st_mode & 0o777, 0o640)

    def test_an_import_from_outside_is_not_followed(self):
        outside = Path(tempfile.mkdtemp()) / "shared.js"
        outside.write_text("export default {}\n", encoding="utf-8")
        root = repo(VITE | {"public/a": "x"})
        put(root, {"vite.config.js": f"import s from '{Path(os.path.relpath(outside, root)).as_posix()}'\n"})     # an import is written with "/"
        r = run(root, dry_run=True)
        self.assertEqual(roots(r), [])
        self.assertIn("could not be read", why(r))

    def test_a_record_beside_the_files_names_no_branch(self):
        root = repo(PLAIN, commit=False)
        git(root, "init", "-q", "-b", "other")
        git(root, "commit", "-q", "--allow-empty", "-m", "a")
        git(root, "branch", "extra")
        (root / f".{fix.RECORD}").write_text(json.dumps({"tool": "marmalade fix", "runs": [
            {"files": [], "dirs": [], "branch": "extra", "previous": "other", "base": git(root, "rev-parse", "HEAD").strip()}]}), encoding="utf-8")
        self.assertIsNone(fix.undo(root)["deleted_branch"])
        self.assertIn("extra", git(root, "branch"))


@unittest.skipIf(GIT is None or not hasattr(os, "mkfifo") or not hasattr(signal, "SIGALRM"), "needs git, named pipes and an alarm")
class Pipes(unittest.TestCase):
    """A named pipe blocks whoever opens it, so fix must not. The alarm turns a regression into a failure."""

    def setUp(self):
        def hung(*_):
            raise AssertionError("fix opened a named pipe and hung")
        old = signal.signal(signal.SIGALRM, hung)
        self.addCleanup(signal.signal, signal.SIGALRM, old)
        self.addCleanup(signal.alarm, 0)
        signal.alarm(60)

    def piped(self, files, *names):
        root = repo(files)
        for name in names:
            (root / name).parent.mkdir(parents=True, exist_ok=True)
            (root / name).unlink(missing_ok=True)
            os.mkfifo(root / name)
        return root

    def test_a_pipe_for_package_json(self):
        for files in (hugo(STOCK_HUGO), {**PLAIN, "public/a": "x"}):
            root = self.piped(files, "package.json")
            if "index.html" in files:
                with self.assertRaisesRegex(fix.FixError, "package.json is not a regular file"):
                    run(root, dry_run=True)
                r = run(root, dry_run=True, root="public")
            else:
                r = run(root, dry_run=True)
                self.assertEqual(roots(r), [])
                self.assertNotIn("layouts/_default/baseof.html", paths(r))
            self.assertIn("package.json is not a regular file", why(r))
        outside = Path(tempfile.mkdtemp()) / "pipe"
        os.mkfifo(outside)
        root = repo(hugo(STOCK_HUGO))
        os.symlink(outside, root / "package.json")
        self.assertIn("package.json is not a regular file", why(run(root, dry_run=True)))

    def test_a_package_json_linked_from_outside_is_not_read(self):
        outside = Path(tempfile.mkdtemp()) / "package.json"
        outside.write_text('{"dependencies": {"next": "15"}}', encoding="utf-8")
        root = repo(hugo(STOCK_HUGO))
        os.symlink(outside, root / "package.json")
        r = run(root, dry_run=True)
        self.assertEqual(r["framework"], "hugo")
        self.assertIn("package.json is not a regular file inside", why(r))

    def test_the_files_git_and_the_project_read(self):
        for name in (".gitignore", ".gitattributes", "public/.gitignore"):
            root = self.piped(NEXT, name)
            with self.assertRaisesRegex(fix.FixError, "not a regular file"):
                run(root, dry_run=True)
        root = self.piped(PLAIN, "marmalade.toml")
        with contextlib.chdir(root), self.assertRaisesRegex(SystemExit, "not a regular file"):
            cli.main(["fix", "--dry-run"])

    def test_pipes_elsewhere(self):
        key = "a" * 32
        r = run(self.piped(hugo(STOCK_HUGO), f"static/{key}.txt"), dry_run=True)
        self.assertNotEqual(r["indexnow_key"], key)
        self.assertEqual(roots(r), [])
        r = run(self.piped(hugo(STOCK_HUGO), f"static/{key}.txt"), dry_run=True, root="static")
        self.assertNotEqual(r["indexnow_key"], key)
        r = run(self.piped(NEXT, "netlify.toml"), dry_run=True)
        self.assertIn("netlify.toml is not a regular file", why(r))
        root = self.piped(NEXT)
        os.mkfifo(root / ".git" / fix.RECORD)
        with self.assertRaisesRegex(fix.FixError, "is not a record"):
            run(root, dry_run=True)


@unittest.skipIf(GIT is None, "git is not installed, so fix's branch cannot be tried")
class Commented(unittest.TestCase):
    def test_json_ld_inside_a_comment_is_not_on_the_page(self):
        block = '<script type="application/ld+json">{"@type": "Organization"}</script>'
        index = INDEX.replace("  </head>", f"    <!-- {block} -->\n  </head>")
        self.assertIn("index.html", paths(run(repo({"index.html": index}), dry_run=True)))
        live = INDEX.replace("  </head>", f"    {block}\n  </head>")
        self.assertIn("identity JSON-LD", left(run(repo({"index.html": live}), dry_run=True)))


@unittest.skipIf(GIT is None, "git is not installed, so fix's branch cannot be tried")
class Stock(unittest.TestCase):
    """The site-path setting in its stock form does not hold the root files. Any other mention of it does."""

    def written(self, files, folder):
        r = run(repo(files), dry_run=True)
        for name in ("robots.txt", "llms.txt", "llms-full.txt", f"{r['indexnow_key']}.txt"):
            self.assertIn(folder + name, paths(r), (files, r["left"]))
            self.assertIn(folder + name, fix.text(r))

    def held(self, files, address=SITE):
        folder = lambda url, **_: site()(url.replace("/docs", "", 1).replace(".example//", ".example/"))      # the same pages in /docs
        r = fix.run(address, repo(files), get=folder if "/" in address else site(), dry_run=True)
        self.assertEqual(roots(r), [], (files, paths(r)))
        self.assertIn("--root", left(r)[f"{r['indexnow_key']}.txt"]["how"])

    def test_stock_configs_get_their_root_files(self):
        self.written(hugo(STOCK_HUGO), "static/")
        self.written(docusaurus(STOCK_DOCUSAURUS), "static/")
        self.written(jekyll(STOCK_JEKYLL), "")

    def test_every_stock_shape(self):
        for body, name in (('baseURL="http://example.org"\n', "hugo.toml"), ('baseURL = "/" # root\r\n', "hugo.toml"),
                           ("baseURL: https://example.org/\n", "hugo.yaml"), ("baseURL: '/'  # c\ntitle: x\n", "hugo.yml"),
                           ('{\n  "baseURL": "https://example.org/",\n  "title": "x"\n}\n', "hugo.json"),
                           ('{\n  "title": "x",\n  "baseURL": "/"\n}\n', "hugo.json")):
            self.written(hugo(body, name), "static/")
        for line in ("baseUrl: '/'", 'baseUrl:"/", // root', "  baseUrl: '/' // root"):
            self.written(docusaurus(f"module.exports = {{\n{line}\n}};\n"), "static/")
        for line in ("baseurl:", "baseurl: ''", 'baseurl: ""  # c'):
            self.written(jekyll(f"{line}\ntitle: x\n"), "")

    def test_hugo_other_forms_are_left(self):
        stock = "baseURL = 'https://example.org/'\n"
        for body in ("baseURL = '/docs/'\n", "baseURL = 'https://example.org/blog/'\n", "baseURL = 'https://example.org:8080/'\n",
                     "baseURL = 'https://example.org/?a'\n", "baseURL = '{{ .Env.U }}'\n", "baseURL = '$URL'\n",
                     "baseURL = 'https://exa mple.org/'\n", "baseURL =\n'/'\n", "  baseURL = '/'\n", "[params]\n  baseURL = '/'\n",
                     stock + "baseURL = '/docs/'\n", stock + "# set baseURL\n", "baseURL = '/' # baseURL\n",
                     "# x\rbaseURL = '/docs/'\n", "baseURL = '/' # c\rbaseURL = '/docs/'\n", 'BASEURL = "/docs/"\n'):
            self.held(hugo(body))
        for body in ("params:\n  baseURL: /\n", "baseURL: https://example.org\n  /docs\n", "baseURL:\n  /docs\n",
                     "baseURL: &a /\n", "baseURL: /docs\n"):
            self.held(hugo(body, "hugo.yaml"))
        self.held(hugo('{"baseURL": "/"}\n', "hugo.json"))
        self.held({**hugo(stock), "config/production/hugo.toml": "baseURL = 'https://example.org/blog/'\n"})
        for name in ("staticDir = 'assets'\n", "publishDir = 'x'\n", "[module]\n[[module.mounts]]\n"):
            self.held(hugo(stock + name))

    def test_docusaurus_other_forms_are_left(self):
        def config_(lines):
            return f"const config = {{\n{lines}\n}};\nmodule.exports = config;\n"
        for lines in ("  baseUrl: '/docs/',", "  baseUrl: `/`,", "  baseUrl: base,", "  baseUrl,", "  baseUrl: p ? '/a/' : '/',",
                      "  baseUrl: '/' + 'docs/',", "  baseUrl: '/'\n    + 'docs/',", "  baseUrl: '/' // c\n  ? '/a/' : '/b/',",
                      "  baseUrl: process.env.BASE,", "  baseUrl:\n    '/docs/',", "  baseUrl: '/',\n  baseUrl: '/docs/',",
                      "  baseUrl: '/',\n  // baseUrl", "  baseUrl: '/', // baseUrl", "  baseUrl: '/', /* c */",
                      "  baseUrl: '/', // c\u2028baseUrl: '/docs/',", "  baseUrl: '/', // c\u2028...other,", "  /*\n  baseUrl: '/',\n  */"):
            self.held(docusaurus(config_(lines)))
        self.held(docusaurus(STOCK_DOCUSAURUS, **{"docusaurus.config.ts": "export default { baseUrl: '/docs/' }\n"}))
        self.held(docusaurus(STOCK_DOCUSAURUS.replace("  onBroken", "  staticDirectories: ['a'],\n  onBroken")))
        self.held(docusaurus(STOCK_DOCUSAURUS.replace("  title", "  // Set the /<baseUrl>/ pathname\n  title")))   # create-docusaurus

    def test_jekyll_other_forms_are_left(self):
        for body in ("baseurl: /docs\n", 'baseurl: "/"\n', "baseurl: {{ x }}\n", "baseurl: $X\n", "baseurl:\n  /blog\n",
                     "baseurl:\n# c\n  /blog\n", "baseurl:\n- a\n", 'baseurl:""\n', "  baseurl: ''\n", "a:\n  baseurl:\n",
                     'baseurl: ""\nbaseurl: /docs\n', 'baseurl: ""\n# baseurl\n'):
            self.held(jekyll(body))
        self.held(jekyll('baseurl: ""\nsource: docs\n'))
        self.held(jekyll('description: >- # until "baseurl:"\n  x\nbaseurl: ""\n'))                                # jekyll new

    def test_only_the_generators_own_comment_lines_do_not_count(self):
        self.held(docusaurus(STOCK_DOCUSAURUS.replace("site is served\n", "site is served, see baseUrl\n")))
        self.held(jekyll(STOCK_JEKYLL.replace('until "baseurl:"', 'until "baseurl:" ok')))
        self.held(jekyll('# Set the /<baseUrl>/ pathname under which your site is served\nbaseurl: ""\n'))

    def test_a_site_in_a_folder_keeps_the_plain_rule(self):
        for files in (hugo(STOCK_HUGO), docusaurus(STOCK_DOCUSAURUS), jekyll(STOCK_JEKYLL)):
            self.held(files, address=SITE + "/docs")


@unittest.skipIf(GIT is None, "git is not installed, so fix's branch cannot be tried")
class Named(unittest.TestCase):
    """One rule: a setting that could move things, named anywhere in a config, leaves its step to the person."""

    def build(self, package, name, body):
        files = dependency(package, **{name: body})
        if package == "vite":
            files["index.html"] = INDEX
        return repo(files)

    def held(self, package, name, body, word, **kw):
        r = run(self.build(package, name, body), dry_run=True, **kw)
        self.assertEqual(roots(r), [], (name, body))
        for part in (name, f"`{word}`"):
            self.assertIn(part, why(r), (name, body))
        self.assertIn("--root", left(r)["llms.txt"]["how"])

    def test_every_config_name_and_extension_is_read(self):
        words = {"next": "basePath", "astro": "publicDir", "nuxt": "srcDir", "@sveltejs/kit": "assets", "gatsby": "pathPrefix",
                 "@docusaurus/core": "staticDirectories", "vite": "publicDir"}
        for package, stem, _ in FAMILIES:
            for ext in ("js", "cjs", "mjs", "ts", "cts", "mts"):
                word = words[package]
                self.held(package, f"{stem}.{ext}", f"export default {{ {word}: 'x' }}\n", word)
        for name in (".config/nuxt.config.ts", ".config/nuxt.ts", "nuxt.config.json", "nuxt.config.yaml", ".nuxtrc"):
            self.held("nuxt", name, "srcDir=app\n", "srcDir")

    def test_every_spelling(self):
        for package, name, body, word in (
                ("vite", "vite.config.js", "const root='src'\nexport default { root }\n", "root"),
                ("vite", "vite.config.js", 'export default { "root": \'src\' }\n', "root"),
                ("vite", "vite.config.js", "const base='/repo/'\nexport default { base }\n", "base"),
                ("astro", "astro.config.mjs", "const base='/repo'\nexport default { base }\n", "base"),
                ("astro", "astro.config.mjs", "export default {base: '/'}\n", "base"),
                ("astro", "astro.config.mjs", "// publicDir: './x',\nexport default {}\n", "publicDir"),
                ("@docusaurus/core", "docusaurus.config.js", "const baseUrl=process.env.U||'/docs/';\nmodule.exports={ baseUrl }\n", "baseUrl"),
                ("@sveltejs/kit", "svelte.config.js", "const base=process.env.B;\nexport default { kit:{ paths:{ base } } };\n", "base"),
                ("nuxt", "nuxt.config.ts", "const a='assets'\nexport default defineNuxtConfig({dir:{public: a}})\n", "dir"),
                ("nuxt", "nuxt.config.ts", "const baseURL='/x/'\nexport default defineNuxtConfig({app:{ baseURL }})\n", "baseURL"),
                ("nuxt", "nuxt.config.ts", "export default defineNuxtConfig({extends: './layer'})\n", "extends")):
            self.held(package, name, body, word)

    def test_a_config_that_cannot_be_known(self):
        for package, name in (("vite", "vite.config.prod.js"), ("astro", "astro.config.json"), ("next", "next.config.local.mjs")):
            r = run(self.build(package, name, "{}\n"), dry_run=True)
            self.assertEqual(roots(r), [], name)
            self.assertIn(name, why(r))
        for body in ("export default require(process.env.CONFIG)\n", "const c = await import(`./${name}.js`)\n"):
            r = run(self.build("vite", "vite.config.js", body), dry_run=True)
            self.assertEqual(roots(r), [], body)
            self.assertIn("vite.config.js", why(r))
        r = run(repo(dependency("nuxt", **{"layers/a/nuxt.config.ts": "export default {}"})), dry_run=True)
        self.assertIn("layers/", why(r))

    def test_names_that_are_not_settings(self):
        r = run(repo({**HUGO, "hugo_stats.json": "{}"}), dry_run=True)
        self.assertIn("static/llms.txt", paths(r))

    def test_the_package_json_key(self):
        files = {"package.json": '{"dependencies": {"nuxt": "4"}, "nuxt": {"srcDir": "app"}}'}
        r = run(repo(files), dry_run=True)
        self.assertEqual(roots(r), [])
        self.assertIn("package.json names `srcDir`", why(r))

    def test_robots_and_sitemap_by_name(self):
        for package in ("@astrojs/sitemap", "vite-plugin-robots", "gatsby-plugin-sitemap", "svelte-sitemap"):
            r = run(repo({**NEXT, "package.json": json.dumps({"dependencies": {"next": "15", package: "1"}})}), dry_run=True)
            self.assertIn(package, why(r, "robots.txt"))
            self.assertIn("public/llms.txt", paths(r))
        for name, body in (("astro.config.mjs", "import s from '@astrojs/sitemap'\n"), ("astro.config.mjs", "// robotsTxt()\n")):
            r = run(repo({**ASTRO, name: body}), dry_run=True)
            self.assertIn(name, why(r, "robots.txt"), body)
            self.assertIn("public/llms.txt", paths(r))
        r = run(repo({**JEKYLL, "_config.yml": "plugins:\n  - jekyll-sitemap\n"}), dry_run=True)
        self.assertIn("jekyll-sitemap", why(r, "robots.txt"))

    def test_eleventy_root_files_are_left_and_its_head_names(self):
        files = {**ELEVENTY, "_includes/base.njk": "<head>\n</head>\n"}
        config_ = 'export default c => c.addPassthroughCopy({"public/": "/"});'
        r = run(repo({**files, "eleventy.config.js": config_}), dry_run=True)
        self.assertEqual(roots(r), [])
        self.assertIn("Eleventy", why(r))
        self.assertIn("_includes/base.njk", paths(r))
        for word in ("dir", "includes", "layouts", "input", "setIncludesDirectory"):
            r = run(repo({**files, "eleventy.config.js": f"export default c => ({{ {word}: 'x' }})"}), dry_run=True)
            self.assertNotIn("_includes/base.njk", paths(r), word)
            self.assertIn(f"`{word}`", why(r, "identity JSON-LD"))

    def test_the_head_has_its_own_names(self):
        for files, name, body, word in (
                (HUGO, "hugo.toml", "layoutDir='tpl'\n", "layoutDir"), (HUGO, "hugo.toml", "themesDir='t'\n", "themesDir"),
                (HUGO, "hugo.toml", "theme='ananke'\n", "theme"), (HUGO, "config/_default/module.toml", "[[imports]]\n# module\n", "module"),
                (JEKYLL, "_config.yml", "source: docs\n", "source"), (JEKYLL, "_config.yml", "layouts_dir: x\n", "layouts_dir"),
                (JEKYLL, "_config.yml", "includes_dir: x\n", "includes_dir"), (JEKYLL, "_config.yml", "theme: minima\n", "theme"),
                (JEKYLL, "_config.yml", "remote_theme: a/b\n", "remote_theme"),
                (VITE, "vite.config.js", "export default {root: 'web'}", "root"),
                (VITE, "vite.config.js", "export default {build: {rollupOptions: {}}}", "rollupOptions")):
            r = run(repo({**files, name: body}), dry_run=True)
            said = why(r, "identity JSON-LD")
            self.assertIn(f"`{word}`", said, body)
            self.assertIn(name, said, body)
            self.assertFalse([p for p in paths(r) if p.endswith(".html")], body)

    def test_hugo_head_partial_nothing_includes(self):
        files = {"hugo.toml": "title='x'\n", "layouts/partials/head.html": "<head>\n</head>\n"}
        self.assertIn("identity JSON-LD", left(run(repo(files), dry_run=True)))
        included = {**files, "layouts/_default/list.html": '{{ partial "head.html" . }}\n'}
        self.assertIn("layouts/partials/head.html", paths(run(repo(included), dry_run=True)))

    def test_a_vanilla_site_says_where_the_root_files_go(self):
        for files, folder, words in ((PLAIN, "the top folder", "no build setup"), (NEXT, "public/", "Next.js serves"), (ASTRO, "public/", "Astro serves"),
                                     ({"hugo.toml": "title='x'\n", "static/a": "x"}, "static/", "Hugo"), (JEKYLL, "the top folder", "Jekyll"),
                                     (VITE | {"public/a": "x"}, "public/", "Vite"), (dependency("nuxt"), "public/", "Nuxt"), (dependency("gatsby"), "static/", "Gatsby"),
                                     (dependency("@sveltejs/kit"), "static/", "SvelteKit"), (dependency("@docusaurus/core"), "static/", "Docusaurus")):
            for dry in (True, False):
                said = [n for n in run(repo(files), dry_run=dry)["notes"] if n.startswith("Root files go in")]
                self.assertEqual(len(said), 1, files)
                for part in (folder, words, "`--root DIR`"):
                    self.assertIn(part, said[0])
        r = run(repo({**PLAIN, "www/a": "x"}), root="www")
        self.assertFalse([n for n in r["notes"] if n.startswith("Root files go in")])
        r = run(repo(ELEVENTY), dry_run=True)
        self.assertFalse([n for n in r["notes"] if n.startswith("Root files go in")])

    def test_workspaces_and_other_builders(self):
        package = {"package.json": '{"workspaces": ["apps/*"]}', "apps/web/package.json": '{"dependencies":{"next":"15"}}'}
        with self.assertRaisesRegex(fix.FixError, "Could not tell"):
            run(repo({**PLAIN, **package}))
        for files, named in (({**NEXT, "package.json": '{"workspaces": ["a"], "dependencies": {"next": "15"}}'}, "workspaces"),
                             ({**VITE, "pnpm-workspace.yaml": "packages:\n  - apps/*\n"}, "pnpm-workspace.yaml"),
                             ({**PLAIN, "package.json": '{"devDependencies": {"vite": "7", "vitepress": "1"}}'}, "vitepress")):
            r = run(repo(files), dry_run=True)
            self.assertEqual(roots(r), [], files)
            self.assertIn(named, why(r))
            self.assertNotIn("index.html", paths(r))


@unittest.skipIf(GIT is None, "git is not installed, so fix's branch cannot be tried")
class Tracked(unittest.TestCase):
    """Files git tracks and the work tree does not show."""

    FILES = {**NEXT, "public/robots.txt": "User-agent: *\nDisallow: /private/\n# my rules\n", "app/robots.ts": "export default 1"}

    def test_a_sparse_checkout_is_refused(self):
        for command in (("sparse-checkout", "init", "--cone"), ("sparse-checkout", "set", "app"),
                        ("sparse-checkout", "set", "--no-cone", "/*", "!/app/")):
            root = repo(self.FILES)
            git(root, "sparse-checkout", "init", "--cone")
            git(root, *command)
            before = tree(root)
            for kw in ({}, {"no_branch": True}):
                with self.assertRaisesRegex(fix.FixError, "Nothing was written.*sparse checkout.*core.sparseCheckout"):
                    run(root, **kw)
            self.assertIn("sparse checkout", run(root, dry_run=True)["blockers"][0])
            self.assertEqual(tree(root), before)

    def test_a_tracked_file_that_is_not_there_is_never_written(self):
        root = repo({**NEXT, "public/llms.txt": "# ours, long enough to be a file\n", "app/robots.ts": "export default 1"})
        (root / "public/llms.txt").unlink()
        (root / "app/robots.ts").unlink()
        r = run(root, no_branch=True)
        self.assertFalse((root / "public/llms.txt").exists())
        self.assertIn("git tracks it", why(r, "public/llms.txt"))
        self.assertIn("app/robots.ts", why(r, "robots.txt"))

    def test_a_flagged_file_refuses_the_whole_run(self):
        for flag in ("--assume-unchanged", "--skip-worktree"):
            for gone in (False, True):
                root = repo(PLAIN)
                git(root, "update-index", flag, "index.html")
                put(root, {"index.html": INDEX.replace("Hello", "MY LOCAL EDIT")})
                if gone:
                    put(root, {"llms.txt": "x"})
                    git(root, "add", "llms.txt")
                    git(root, "commit", "-qm", "llms")
                    git(root, "update-index", flag, "llms.txt")
                    (root / "llms.txt").unlink()
                before = tree(root)
                with self.assertRaisesRegex(fix.FixError, "Nothing was written.*index.html.*ls-files -v") as caught:
                    run(root)
                self.assertEqual(tree(root), before)
                for command in str(caught.exception).split("`"):       # the two commands it prints do clear the flag
                    if "update-index" in command:
                        git(root, *shlex.split(command)[3:])
                self.assertFalse([x for x in git(root, "ls-files", "-v").splitlines() if not x.startswith("H ")])


@unittest.skipIf(GIT is None, "git is not installed, so fix's branch cannot be tried")
class OnlyThisRun(unittest.TestCase):
    def test_the_estimate_counts_nothing_that_was_already_there(self):
        root = repo({**PLAIN, "robots.txt": BLOCKING})
        first = run(root)
        git(root, "add", "-A")
        git(root, "commit", "-qm", "fix")
        git(root, "checkout", "-q", "main")
        git(root, "merge", "-q", fix.BRANCH)
        git(root, "branch", "-qd", fix.BRANCH)
        r = run(root, no_branch=True, get=site(llms=(root / "llms.txt").read_text(encoding="utf-8")))
        self.assertGreater(first["score"]["expected"], first["score"]["now"])
        self.assertEqual(r["score"]["expected"], r["score"]["now"])
        said = {a["path"]: a["why"] for a in r["already"]}
        for name in ("robots.txt", "llms-full.txt", "index.html"):
            self.assertIn("he live site still fails this check: either the change is not deployed yet or the file is not served from there", said[name])
        self.assertNotIn("still fails", said[fix.GATE])
        self.assertIn("This run wrote nothing", fix.text(r))


def full(*a, **k):
    raise OSError(28, "No space left on device")


@unittest.skipIf(GIT is None, "git is not installed, so fix's branch cannot be tried")
class Failures(unittest.TestCase):
    """Every failure ends in a sentence that says what state the repository is in."""

    def cut(self, folder, **kw):
        with self.assertRaises(fix.FixError) as caught:
            run(folder, **kw)
        return str(caught.exception)

    def test_the_record_cannot_be_saved_after_the_rollback(self):
        root = repo(PLAIN)
        real, seen = fix._save, []

        def save(*a):
            seen.append(1)
            return full() if len(seen) > 1 else real(*a)
        before = state(root)
        with mock.patch.object(fix, "_save", save), mock.patch.object(fix, "_on_disk", full):
            said = self.cut(root)
        for part in ("No space left", "was taken back", "record", "marmalade fix --undo"):
            self.assertIn(part, said)
        self.assertEqual(state(root), before)
        fix.undo(root)
        self.assertEqual(state(root), before)

    def test_a_half_written_first_record_does_not_block(self):
        for kw in ({}, {"no_branch": True}):
            root = repo(PLAIN)
            with mock.patch("os.replace", full):
                self.assertIn("Nothing was written", self.cut(root, **kw))
            self.assertFalse(list(root.rglob("*marmalade-fix.json")) + list(root.rglob(".marmalade-*")))
            self.assertTrue(run(root)["written"])

    def test_a_folder_that_cannot_be_read(self):
        if os.name == "nt" or (hasattr(os, "geteuid") and os.geteuid() == 0):
            self.skipTest("this machine reads any folder")
        for files, folder in ((NEXT, "public"), (PLAIN, "locked")):
            root = repo({**files, f"{folder}/a": "x"})
            os.chmod(root / folder, 0)
            self.addCleanup(os.chmod, root / folder, 0o755)
            for kw in ({}, {"no_branch": True}, {"dry_run": True}):
                said = self.cut(root, **kw)
                self.assertIn("Nothing was written", said)
                self.assertIn(folder, said)

    def test_a_changed_file_that_is_not_what_either_side_wrote_is_named(self):
        root = repo(PLAIN)

        def meddled(path):
            if path.name == "index.html":
                path.write_bytes(path.read_bytes() + b"<!-- another program -->\n")
            return path.read_bytes()
        with mock.patch.object(fix, "_on_disk", meddled):
            said = self.cut(root)
        for part in ("could not finish", "index.html", f"branch {fix.BRANCH} still exists", "marmalade fix --undo"):
            self.assertIn(part, said)
        self.assertNotIn("as it was", said)
        self.assertIn("another program", (root / "index.html").read_text(encoding="utf-8"))
        self.assertTrue((root / ".git/marmalade-fix.json").is_file())

    def test_a_new_file_another_program_changed_is_left(self):
        root = repo(PLAIN)

        def meddled(path):
            if path.name == "llms.txt":
                path.write_bytes(b"theirs\n")
            return path.read_bytes()
        with mock.patch.object(fix, "_on_disk", meddled):
            self.assertIn("llms.txt", self.cut(root))
        self.assertEqual((root / "llms.txt").read_text(encoding="utf-8"), "theirs\n")

    def test_undo_that_cannot_finish_keeps_the_record(self):
        root = repo(PLAIN)
        before = state(root)
        run(root)
        with mock.patch.object(fix, "_swap", full):
            said = fix.undo(root)
        self.assertIn("index.html", {x["path"] for x in said["left"]})
        self.assertIn("still on record", fix.undo_text(said))
        self.assertTrue((root / ".git/marmalade-fix.json").is_file())
        fix.undo(root)
        self.assertEqual(state(root), before)
        run(root)
        with mock.patch.object(fix, "_save", full):
            self.assertIn("could not be updated", fix.undo_text(fix.undo(root)))

    def test_a_record_that_cannot_be_read(self):
        root = repo(PLAIN)
        run(root)
        with mock.patch("pathlib.Path.read_bytes", side_effect=PermissionError(13, "Permission denied")), self.assertRaisesRegex(fix.FixError, "Permission denied"):
            fix.undo(root)

    def test_a_differing_file_the_live_site_fails_says_so(self):
        r = run(repo({**PLAIN, "llms.txt": "# Ours, written by hand and long enough\n"}))
        self.assertIn("not served from there", why(r))

    def test_the_project_database_fails_in_a_sentence(self):
        project = repo({"marmalade.toml": f'[brand]\nname = "Quillbase"\ndomain = "{SITE}"\n'}, commit=False)
        root = repo(PLAIN)
        real = fix.run
        with mock.patch.object(fix, "run", lambda *a, **k: real(*a, get=site(), **k)), mock.patch("marmalade.research._public", lambda url: True):
            for broken, words in (("get_meta", "Nothing was written"), ("set_meta", "could not be saved")):
                out = io.StringIO()
                with mock.patch.object(config, broken, side_effect=sqlite3.OperationalError("disk I/O error")), contextlib.redirect_stdout(out):
                    try:
                        cli.main(["--dir", str(project), "fix", "--repo", str(root)])
                    except SystemExit as err:
                        out.write(str(err.code))
                self.assertIn(words, out.getvalue())
        with mock.patch.object(fix, "run", side_effect=KeyboardInterrupt), mock.patch("marmalade.research._public", lambda url: True), \
                self.assertRaisesRegex(SystemExit, "Stopped.*--undo"):
            cli.main(["fix", SITE, "--repo", str(root)])

    def test_refusals_say_nothing_was_written(self):
        for files, kw in ((PLAIN, {"branch": "-x"}), (PLAIN, {"root": "nowhere"}), ({}, {})):
            self.assertIn("Nothing was written", self.cut(repo(files), **kw))
        root = repo(PLAIN)
        put(root, {"notes.md": "x"})
        said = self.cut(root)
        self.assertIn("Nothing was written", said)
        self.assertIn(f"git -C {shlex.quote(str(root))} status", said)

    def test_a_leftover_run_points_at_undo(self):
        root = repo(PLAIN)
        run(root)
        git(root, "checkout", "-q", "main")
        (root / "llms.txt").unlink()
        self.assertIn("marmalade fix --undo", self.cut(root))


@unittest.skipIf(GIT is None, "git is not installed, so fix's branch cannot be tried")
class Small(unittest.TestCase):
    def test_outside_git_the_next_steps_keep_the_record_private(self):
        root = repo(PLAIN, commit=False)
        with mock.patch.dict(os.environ, {"GIT_CEILING_DIRECTORIES": str(root.parent)}):
            r = run(root, no_branch=True)
        self.assertTrue([x for x in r["next"] if ".marmalade-fix.json" in x and "publish" in x and "commit" in x])
        git(root, "init", "-q", "-b", "main")
        git(root, "add", "-A")
        git(root, "commit", "-qm", "all")
        with self.assertRaisesRegex(fix.FixError, r"\.marmalade-fix\.json is committed"):
            fix.undo(root)

    def test_a_record_cannot_delete_a_branch_that_is_not_fix_s(self):
        for branch, previous in (("main", None), ("main", "side"), ("side", None), ("side", "side")):
            root = repo(PLAIN)
            git(root, "branch", "side")
            git(root, "checkout", "-q", "-b", "other")
            entry = {"branch": branch, "previous": previous, "base": git(root, "rev-parse", "HEAD").strip(), "dirs": [], "files": []}
            put(root, {".git/marmalade-fix.json": json.dumps({"tool": "marmalade fix", "runs": [entry]})})
            self.assertIsNone(fix.undo(root)["deleted_branch"], (branch, previous))
            self.assertIn(branch, git(root, "branch", "--list"))

    def test_a_branch_made_again_at_an_older_commit_is_kept(self):
        root = history(2)
        run(root)
        git(root, "checkout", "-q", "main")
        git(root, "branch", "-f", fix.BRANCH, "HEAD~1")
        said = fix.undo(root)
        self.assertIsNone(said["deleted_branch"])
        self.assertIn(fix.BRANCH, git(root, "branch", "--list"))

    def test_a_head_file_that_cannot_be_read_is_named(self):
        for body in (INDEX + "x" * 1_000_001, None):
            root = repo(PLAIN, commit=False)
            (root / "index.html").write_bytes(body.encode() if body else b"<head>\xff</head>")
            with mock.patch.dict(os.environ, {"GIT_CEILING_DIRECTORIES": str(root.parent)}):
                r = run(root, no_branch=True, dry_run=True)
            self.assertIn("index.html could not be read", why(r, "identity JSON-LD"))

    def test_mac_line_ends_are_left(self):
        r = run(repo({**NEXT, "public/robots.txt": "User-agent: OAI-SearchBot\rDisallow: /\r"}), dry_run=True)
        self.assertNotIn("public/robots.txt", paths(r))
        self.assertIn("line ends", why(r, "robots.txt"))

    def test_a_blocked_dry_run_promises_no_branch(self):
        root = repo(PLAIN)
        put(root, {"notes.md": "x"})
        said = fix.text(run(root, dry_run=True))
        self.assertIn("A real run would stop here", said)
        self.assertNotIn("Would make the branch", said)


def stuck_run(case, root, **patches):
    """A run whose third write fails, with more of fix or git broken -> what it says."""
    real = fix._put
    seen = []

    def put_(item):
        seen.append(item)
        if len(seen) == 3:
            full()
        return real(item)
    with mock.patch.object(fix, "_put", put_), case.assertRaises(fix.FixError) as caught, contextlib.ExitStack() as more:
        for name, value in patches.items():
            more.enter_context(mock.patch.object(fix, name, value))
        run(root)
    return str(caught.exception)


@unittest.skipIf(GIT is None, "git is not installed, so fix's branch cannot be tried")
class Unnoticed(unittest.TestCase):
    """The second review's deliberate breakages that no test noticed."""

    def test_rollback_takes_the_new_folders_away(self):
        root = repo(PLAIN)
        real = fix._put

        def last_fails(item):
            real(item)
            if item["name"] == fix.GATE:
                full()
        with mock.patch.object(fix, "_put", last_fails), self.assertRaises(fix.FixError):
            run(root)
        self.assertFalse((root / ".github").exists())

    def test_rollback_reports_a_file_it_cannot_put_back(self):
        root = repo({**PLAIN, "robots.txt": BLOCKING})
        real = fix._swap

        def no_way_back(path, data):
            if data == BLOCKING.encode():
                full()
            real(path, data)
        said = stuck_run(self, root, _swap=no_way_back)
        for part in ("Left as written: robots.txt", f"branch {fix.BRANCH} still exists"):
            self.assertIn(part, said)
        self.assertTrue((root / ".git/marmalade-fix.json").is_file())       # kept, so --undo can finish
        self.assertNotEqual((root / "robots.txt").read_text(encoding="utf-8"), BLOCKING)
        fix.undo(root)
        self.assertEqual((root / "robots.txt").read_text(encoding="utf-8"), BLOCKING)

    def test_rollback_reports_a_branch_it_cannot_delete(self):
        root = repo(PLAIN)
        real = fix._git

        def keeps(folder, *args, **kw):
            return None if args[:2] == ("branch", "-D") else real(folder, *args, **kw)
        said = stuck_run(self, root, _git=keeps)
        self.assertIn(f"branch {fix.BRANCH} still exists", said)
        self.assertNotIn("as it was", said)
        self.assertTrue((root / ".git/marmalade-fix.json").is_file())

    def test_undo_compares_with_the_commit_you_are_on(self):
        root = repo({**PLAIN, "robots.txt": BLOCKING})
        run(root)
        drafted = (root / "robots.txt").read_bytes()
        put(root, {"robots.txt": "User-agent: *\nDisallow: /committed-since/\n"})
        git(root, "commit", "-qm", "mine", "robots.txt")
        (root / "robots.txt").write_bytes(drafted)
        said = fix.undo(root)
        self.assertIn("another version", {x["path"]: x["why"] for x in said["left"]}["robots.txt"])
        self.assertEqual((root / "robots.txt").read_bytes(), drafted)

    def test_an_undo_that_cannot_switch_back_keeps_the_record(self):
        root = repo(PLAIN)
        run(root)
        git(root, "add", "-A")
        git(root, "commit", "-qm", "kept")
        git(root, "branch", "-m", "main", "trunk")
        said = fix.undo(root)
        self.assertIn("the branch you started from is gone", " ".join(said["notes"]))
        self.assertTrue((root / ".git/marmalade-fix.json").is_file())
        self.assertEqual(said["runs_left"], 1)

    def test_undo_runs_no_checkout_past_a_repository_filter(self):
        root = repo(PLAIN)
        run(root)
        git(root, "checkout", "-q", "main")
        put(root, {"moved": "on"})
        git(root, "add", "moved")
        git(root, "commit", "-qm", "main moved on")
        git(root, "checkout", "-q", fix.BRANCH)
        git(root, "config", "filter.z.smudge", "false")             # named, used by no file of this branch
        said = fix.undo(root)
        self.assertIsNone(said["switched_to"])
        self.assertIn("names a program", " ".join(said["notes"]))
        self.assertEqual(git(root, "branch", "--show-current").strip(), fix.BRANCH)

    def record_beside(self, root):
        entry = {"branch": None, "previous": None, "base": None, "dirs": [],
                 "files": [{"path": "index.html", "before": None, "after": fix._digest(INDEX.encode())}]}
        return json.dumps({"tool": "marmalade fix", "runs": [entry]})

    def test_a_tracked_record_beside_the_files_is_not_trusted(self):
        root = repo(PLAIN)
        put(root, {".marmalade-fix.json": self.record_beside(root)})
        git(root, "add", "-A")
        git(root, "commit", "-qm", "planted")
        with self.assertRaisesRegex(fix.FixError, "not trusted"):
            fix.undo(root)
        self.assertTrue((root / "index.html").is_file())

    def test_a_symlinked_record_is_not_followed(self):
        root = repo(PLAIN)
        elsewhere = Path(tempfile.mkdtemp()).resolve() / "r.json"
        elsewhere.write_text(self.record_beside(root), encoding="utf-8")
        try:
            (root / ".git/marmalade-fix.json").symlink_to(elsewhere)
        except OSError:
            self.skipTest("this machine does not let the test make symlinks")
        with self.assertRaisesRegex(fix.FixError, "not a record"):
            fix.undo(root)
        self.assertTrue((root / "index.html").is_file())

    def test_branch_names_in_a_record_are_checked(self):
        for branch, previous in (("--all", "main"), ("a..b", "main"), ("x", "-f"), ("x", "refs/heads/main")):
            root = repo(PLAIN)
            entry = {"branch": branch, "previous": previous, "base": None, "dirs": [], "files": []}
            put(root, {".git/marmalade-fix.json": json.dumps({"tool": "marmalade fix", "runs": [entry]})})
            with self.assertRaisesRegex(fix.FixError, "not a branch name"):
                fix.undo(root)

    def test_undo_waits_for_work_in_progress(self):
        root = repo(PLAIN)
        run(root)
        put(root, {".git/MERGE_HEAD": git(root, "rev-parse", "HEAD")})
        before = tree(root)
        with self.assertRaisesRegex(fix.FixError, "(?i)merge is in progress"):
            fix.undo(root)
        self.assertEqual(tree(root), before)

    def test_am_and_sequencer_are_work_in_progress(self):
        for mark, words in (("rebase-apply", "(?i)rebase is in progress"), ("sequencer", "(?i)cherry-pick or revert is in progress")):
            root = repo(PLAIN)
            put(root, {f".git/{mark}/todo": "x"})
            with self.assertRaisesRegex(fix.FixError, words):
                run(root)

    def test_inside_the_git_folder(self):
        root = repo(PLAIN)
        with self.assertRaisesRegex(fix.FixError, "inside a git folder"):
            run(root / ".git")

    def test_a_repository_git_cannot_read(self):
        root = repo(PLAIN)
        put(root, {".git/config": "[broken\n"})
        with self.assertRaisesRegex(fix.FixError, "Nothing was written. git could not read"):
            run(root)

    def test_a_check_ignore_that_fails_writes_nothing_there(self):
        real = fix._git

        def broken(folder, *args, **kw):
            return None if args[:1] == ("check-ignore",) else real(folder, *args, **kw)
        with mock.patch.object(fix, "_git", broken):
            r = run(repo(PLAIN))
        self.assertEqual(r["written"], [])
        self.assertIn("could not say whether it is ignored", why(r))

    def test_a_host_file_above_the_site_folder(self):
        r = run(repo({"netlify.toml": '[build]\n publish = "web"\n', "web/index.html": INDEX}) / "web", dry_run=True)
        self.assertEqual(roots(r), [])
        self.assertIn("netlify.toml", why(r))

if __name__ == "__main__":
    unittest.main()
