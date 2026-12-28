"""`marmalade fix`: the drafts put into a site's own code. A made-up site, temporary git repositories, no network."""
import contextlib
import io
import json
import os
import shlex
import shutil
import subprocess
import tempfile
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
    return subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@quillbase.example", "-c", "commit.gpgsign=false", *args],
                          cwd=root, check=True, capture_output=True, text=True).stdout


def repo(files, commit=True):
    root = Path(tempfile.mkdtemp()).resolve()
    put(root, files)
    if commit:
        git(root, "init", "-q", "-b", "main")
        git(root, "config", "core.autocrlf", "false")
        git(root, "add", "-A")
        git(root, "commit", "-q", "-m", "first", "--allow-empty")
    return root


def tree(root):
    """Every file and link under `root` with what it holds, .git included, to show that nothing at all changed."""
    out = {}
    for folder, dirs, files in os.walk(root):
        for name in files + [d for d in dirs if os.path.islink(os.path.join(folder, d))]:
            p = Path(folder) / name
            out[p.relative_to(root).as_posix()] = os.readlink(p) if p.is_symlink() else p.read_bytes()
    return out


def run(root, get=None, **kw):
    return fix.run(SITE, root, get=get or site(), **kw)


def paths(result):
    return {w["path"] for w in result["written"]}


def left(result):
    return {x["what"]: x for x in result["left"]}


def key_files(result):
    return {p for p in paths(result) if p.endswith(f"{result['indexnow_key']}.txt")}


NEXT = {"package.json": '{"dependencies": {"next": "15"}}', "public/favicon.ico": "x", "app/layout.tsx": "export default function L() {}"}
HUGO = {"hugo.toml": 'baseURL = "https://quillbase.example/"\n', "static/favicon.ico": "x",
        "layouts/_default/baseof.html": '<!doctype html>\n<html>\n<head>\n  <title>{{ .Title }}</title>\n</head>\n<body></body>\n</html>\n'}
JEKYLL = {"_config.yml": "title: Quillbase\n", "_includes/head.html": "<head>\n  <title>{{ page.title }}</title>\n</head>\n",
          "_layouts/default.html": "<html>{% include head.html %}<body>{{ content }}</body></html>\n"}
ASTRO = {"package.json": '{"dependencies": {"astro": "5"}}', "public/favicon.ico": "x", "src/layouts/Base.astro": "<head></head>"}
PLAIN = {"index.html": INDEX}


@unittest.skipIf(GIT is None, "git is not installed, so fix's branch cannot be tried")
class Frameworks(unittest.TestCase):
    def test_plain_html(self):
        root = repo(PLAIN)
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

    def test_eleventy_needs_public_copied_to_the_root(self):
        package = {"package.json": '{"devDependencies": {"@11ty/eleventy": "3"}}'}
        r = run(repo(package))
        self.assertEqual(paths(r), {".github/workflows/marmalade-gate.yml"})
        self.assertIn("llms.txt", left(r))
        for copy in ('"public"', '{"./public/": "static"}'):
            r = run(repo({**package, "eleventy.config.js": f"export default c => c.addPassthroughCopy({copy});"}))
            self.assertNotIn("public/llms.txt", paths(r), copy)
        config = 'export default c => c.addPassthroughCopy({"./public/": "/"});'
        r = run(repo({**package, "eleventy.config.js": config, "_includes/base.njk": "<head>\n</head>\n"}))
        self.assertLessEqual({"public/llms.txt", "public/robots.txt", "_includes/base.njk"}, paths(r))

    def test_every_framework_has_a_plain_answer(self):
        for name, key in (("docusaurus", "@docusaurus/core"), ("nuxt", "nuxt"), ("sveltekit", "@sveltejs/kit"), ("gatsby", "gatsby")):
            r = run(repo({"package.json": json.dumps({"dependencies": {key: "1"}})}))
            self.assertEqual(r["framework"], name)
            self.assertIn("identity JSON-LD", left(r), name)
            self.assertTrue(any(p.endswith("llms.txt") for p in paths(r)), name)
        r = run(repo({"package.json": '{"devDependencies": {"vite": "7"}}', **PLAIN}))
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

    def test_replaced_not_repeated_and_crlf_kept(self):
        one, why = fix.with_identity("<head>\r\n  <title>x</title>\r\n</head>\r\n", '{"a": 1}')
        self.assertIsNone(why)
        two, _ = fix.with_identity(one, '{"a": 2}')
        self.assertEqual(two.count(fix.START), 1)
        self.assertIn('"a": 2', two)
        self.assertNotIn("\n", two.replace("\r\n", ""))
        self.assertEqual(fix.with_identity(two, '{"a": 2}')[0], two)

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
        self.assertIn("Delete these files", "\n".join(r["undo"]))

    def test_no_branch_in_a_dirty_tree_never_suggests_losing_the_edits(self):
        root = repo(PLAIN)
        put(root, {"index.html": INDEX.replace("Hello", "my uncommitted words")})
        r = run(root, no_branch=True)
        self.assertEqual(git(root, "branch", "--show-current").strip(), "main")
        self.assertIn("my uncommitted words", (root / "index.html").read_text(encoding="utf-8"))
        self.assertFalse([x for x in r["undo"] if "restore -- index.html" in x])
        self.assertIn("by hand", "\n".join(r["undo"]))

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

    def test_hooks_do_not_run(self):
        root = repo(PLAIN)
        hook = root / ".git" / "hooks" / "post-checkout"
        hook.parent.mkdir(exist_ok=True)
        hook.write_text("#!/bin/sh\ntouch hook-ran\n")
        hook.chmod(0o755)
        run(root)
        self.assertFalse((root / "hook-ran").exists())

    def test_symlinked_targets_are_not_written_through(self):
        outside = Path(tempfile.mkdtemp()).resolve()
        put(outside, {"robots.txt": BLOCKING, "page.html": INDEX})
        root = repo({"package.json": NEXT["package.json"]})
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
        for bad in (root / ".." / "x", root.parent / "x", root / ".git" / "config", root / "a" / ".." / ".." / "x", root):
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
        with self.assertRaisesRegex(fix.FixError, "not a git work tree"):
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

    def test_the_undo_commands_put_the_tree_back(self):
        root = repo({**PLAIN, "robots.txt": BLOCKING})
        before = tree(root)
        r = run(root)
        for command in r["undo"]:
            words = shlex.split(command)
            self.assertEqual(words[:3], ["git", "-C", str(root)])
            git(root, *words[3:])
        self.assertEqual(git(root, "status", "--porcelain"), "")
        self.assertEqual(git(root, "branch", "--list", fix.BRANCH), "")
        self.assertEqual({k: v for k, v in tree(root).items() if not k.startswith(".git/")},
                         {k: v for k, v in before.items() if not k.startswith(".git/")})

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

    def test_errors_end_with_a_sentence(self):
        with self.assertRaises(SystemExit) as caught:
            self.call("fix", SITE, "--repo", str(repo({})))
        self.assertIn("Could not tell", str(caught.exception.code))
        with self.assertRaises(SystemExit) as caught:
            self.call("fix", SITE, "--branch", "x", "--no-branch")
        self.assertIn("--no-branch", str(caught.exception.code))


if __name__ == "__main__":
    unittest.main()
