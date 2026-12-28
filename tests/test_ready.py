"""The AI-readiness score, the checks beyond the first audit, the fix kit, and `robots`, `indexnow` and `audit --batch` (no network)."""
try:
    import tidy  # noqa: F401
except ImportError:
    from tests import tidy  # noqa: F401
import contextlib
import csv
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from marmalade import cli, fixkit, indexnow, kit, ready, research

BODY = "<main><h1>Quillbase</h1><p>" + "A shared inbox for small teams that answer customers all day. " * 30 + "</p></main>"
HOME = ('<html><head><title>Quillbase | Shared inbox</title><meta name="description" content="A shared inbox for small teams.">'
        '<script type="application/ld+json">{"@type": "Organization", "name": "Quillbase", "sameAs": ["https://github.com/quillbase"]}</script>'
        f'</head><body>{BODY}<footer><a href="https://github.com/quillbase">GitHub</a></footer></body></html>')
PAGE = f"<html><head><title>Pricing | Quillbase</title></head><body>{BODY}</body></html>"
SITEMAP = ("<urlset><url><loc>https://q.example/</loc><lastmod>2026-12-01</lastmod></url>"
           "<url><loc>https://q.example/pricing</loc><lastmod>2026-12-20</lastmod></url></urlset>")
GOOD = {"/": HOME, "/pricing": PAGE, "/robots.txt": "User-agent: *\nAllow: /\nSitemap: https://q.example/sitemap.xml\n",
        "/sitemap.xml": SITEMAP, "/llms.txt": "# Quillbase\n\n> A shared inbox.\n\n- [Pricing](https://q.example/pricing)\n",
        "/llms-full.txt": "# Quillbase\n\n" + "Every page as text. " * 30, "/index.md": "# Quillbase\n\nA shared inbox.\n",
        "/pricing.md": "# Pricing\n\nPlans.\n"}


def site(pages):
    def get(url, timeout=20, ua=None, into=None, limit=None):
        path = url.replace("https://q.example", "") or "/"
        return (200, pages[path]) if path in pages else (404, "")
    return get


class Score(unittest.TestCase):
    def test_a_site_with_everything_scores_100_and_each_gap_costs_its_weight(self):
        res = research.audit_site("q.example", get=site(GOOD))
        s = ready.score(res)
        self.assertEqual((s["score"], s["failed"], s["capped_by"]), (100, 0, None), {k: v for k, v in res.items() if v[0] is False})
        bare = dict(GOOD)
        for gone in ("/llms.txt", "/llms-full.txt", "/index.md", "/pricing.md"):
            del bare[gone]
        res = research.audit_site("q.example", get=site(bare))
        s = ready.score(res)
        self.assertEqual({k for k, v in res.items() if v[0] is False}, {"llms_txt", "llms_full", "twins"})
        weight = lambda keys: sum(ready.CHECKS[k][2] for k in keys)
        judged = [k for k, v in res.items() if v[0] is not None]
        self.assertEqual(s["score"], round(100 * (weight(judged) - weight(["llms_txt", "llms_full", "twins"])) / weight(judged)))

    def test_blocking_the_answer_bots_caps_the_score_and_training_bots_cost_nothing(self):
        shut = dict(GOOD, **{"/robots.txt": "User-agent: OAI-SearchBot\nDisallow: /\n"})
        s = ready.score(research.audit_site("q.example", get=site(shut)))
        self.assertEqual((s["score"], s["capped_by"]), (30, "robots"))
        training = dict(GOOD, **{"/robots.txt": "User-agent: GPTBot\nDisallow: /\n\nUser-agent: *\nAllow: /\nSitemap: https://q.example/sitemap.xml\n"})
        self.assertEqual(ready.score(research.audit_site("q.example", get=site(training)))["score"], 100)

    def test_results_read_back_from_the_store_score_the_same(self):
        self.assertEqual(ready.score({"robots": (0, "blocks OAI-SearchBot"), "llms_txt": (1, "found")}),
                         ready.score({"robots": (False, "blocks OAI-SearchBot"), "llms_txt": (True, "found")}))
        self.assertEqual(ready.score({"robots": (0, "blocks OAI-SearchBot"), "renders": (1, "")})["capped_by"], "robots")

    def test_a_check_that_could_not_run_counts_for_neither_side(self):
        self.assertIsNone(ready.score({"robots": (None, "could not check")}))
        s = ready.score({"robots": (True, ""), "bots": (None, "could not check"), "llms_txt": (False, "")})
        self.assertEqual((s["checks"], s["skipped"]), (2, 1))
        self.assertEqual(s["score"], round(100 * 95 / (95 + 22)))

    def test_every_fault_that_holds_the_score_down_is_named(self):
        res = lambda *failed: {k: (k not in failed, "") for k in ready.CHECKS}
        self.assertEqual(ready.held_line(ready.score(res("llms_txt"))), "")
        self.assertEqual(ready.held_line(ready.score(res("robots"))), 'The score is held at 30 until "robots.txt" is fixed')
        two = ready.score(res("robots", "bots"))                       # fixing one of two faults with the same limit frees nothing
        self.assertEqual((two["score"], two["held"]), (30, [[30, "robots"], [30, "bots"]]))
        self.assertEqual(ready.held_line(two), 'The score is held at 30 until "robots.txt" and "CDN or firewall" are fixed')
        self.assertEqual(ready.held_line(ready.score(res("robots", "bots", "renders")), who="a.example"),
                         'a.example is held at 30 until "robots.txt" and "CDN or firewall" are fixed, then at 50 until "text without JavaScript" is')
        low = ready.score({"robots": (False, ""), "llms_txt": (False, ""), "sitemap": (True, "")})     # the checks earn less than the limit
        self.assertEqual((low["capped_by"], low["held"], ready.held_line(low)), (None, [], ""))
        from marmalade import services
        self.assertIn('The score is held at 30 until "robots.txt" and "CDN or firewall" are fixed: nothing else helps before that.',
                      services.audit_closing("a.example", res("robots", "bots")))

    def test_quoting_limits_noindex_and_signals_are_found(self):
        quiet = HOME.replace("<title>", '<meta name="robots" content="max-snippet:0"><title>')
        hidden = PAGE.replace("<title>", '<meta name="robots" content="noindex"><title>')
        pages = dict(GOOD, **{"/": quiet, "/pricing": hidden,
                              "/robots.txt": "User-agent: *\nContent-Signal: search=yes, ai-input=no, ai-train=no\nAllow: /\n"})
        res = research.audit_site("q.example", get=site(pages))
        self.assertEqual((res["snippets"][0], res["indexable"][0], res["signals"][0], res["sitemap_named"][0]), (False, False, False, False))
        self.assertIn("ai-input=no", res["signals"][1])
        self.assertIn("noindex on q.example/pricing", res["indexable"][1])
        only_training = "User-agent: *\nContent-Signal: ai-train=no\nAllow: /\n"
        self.assertTrue(ready._signals(only_training)[0])

    def test_a_home_page_kept_out_of_the_index_or_out_of_answers_holds_the_score_down(self):
        marked = lambda page, value: page.replace("<title>", f'<meta name="robots" content="{value}"><title>')
        for name, pages, cap, by in (
                ("noindex at home", {"/": marked(HOME, "noindex")}, 30, "indexable"),
                ("no quoting at home", {"/": marked(HOME, "nosnippet")}, 40, "snippets"),
                ("signal against answers", {"/robots.txt": GOOD["/robots.txt"] + "Content-Signal: ai-input=no\n"}, 40, "signals")):
            with self.subTest(name):
                s = ready.score(research.audit_site("q.example", get=site(dict(GOOD, **pages))))
                self.assertEqual((s["score"], s["capped_by"]), (cap, by))
        inner = ready.score(research.audit_site("q.example", get=site(dict(GOOD, **{"/pricing": marked(PAGE, "noindex")}))))
        self.assertEqual((inner["failed"], inner["capped_by"]), (1, None))
        self.assertGreater(inner["score"], 80)

    def test_a_site_in_a_folder_keeps_its_slash_in_every_command(self):
        self.assertEqual(ready.fix("llms_txt", "pages.example/tracker"), "marmalade llms-txt pages.example/tracker/")
        self.assertEqual(ready.fix("llms_txt", "q.example"), "marmalade llms-txt q.example")
        out = cli._audit_text("pages.example/tracker", {"llms_txt": (False, "not found"), "robots": (True, "AI bots allowed")}, project=False)
        self.assertIn("`marmalade audit pages.example/tracker/ --kit DIR`", out)
        files = [{"name": "robots.txt", "what": "the corrected file", "goes": "root"}, {"name": "llms.txt", "what": "an index", "goes": "root"},
                 {"name": "twins/", "what": "copies", "goes": "build"}]
        steps = kit.checklist("static", files, "pages.example/tracker")
        self.assertIn("`robots.txt` only counts at https://pages.example/robots.txt", steps)
        self.assertIn("so it is served at https://pages.example/tracker/llms.txt", steps)
        self.assertIn("`marmalade twins --from . pages.example/tracker/`", steps)
        self.assertIn("run `marmalade audit pages.example/tracker/`", steps)
        self.assertNotIn("## The head", steps)

    def test_a_project_page_is_a_site_in_a_folder_however_it_is_typed(self):
        from marmalade import services
        with mock.patch.object(research, "_public", lambda url: True):
            for typed in ("quill.github.io/tracker", "quill.github.io/tracker/", "https://quill.github.io/tracker/docs/start.html"):
                self.assertEqual(services.site_arg(typed, "audit"), "quill.github.io/tracker", typed)
            self.assertEqual(services.site_arg("quill.github.io/index.html", "audit"), "quill.github.io")
            self.assertEqual(services.site_arg("site.example/pricing?ref=1", "audit"), "site.example", "a pasted page address is still the site")
            self.assertEqual(services.site_arg("site.example/docs/", "audit"), "site.example/docs")
            self.assertEqual(services.site_arg("Quill.GitHub.io/MyTracker", "audit"), "quill.github.io/MyTracker", "the path keeps its capitals")

    def test_a_built_app_is_told_from_plain_html(self):
        page = '<html><head><script type="module" crossorigin src="/assets/index-B1x9QzAb.js"></script></head><body><div id="root"></div></body></html>'
        self.assertEqual(kit.detect(html=page)["framework"], "vite")
        self.assertEqual(kit.detect(html='<script src="/assets/site.js"></script>')["framework"], "static")

    def test_the_audit_reads_as_groups_with_the_fix_beside_each_failure(self):
        bare = {k: v for k, v in GOOD.items() if k not in ("/llms.txt", "/index.md", "/pricing.md", "/llms-full.txt")}
        out = cli._audit_text("q.example", research.audit_site("q.example", get=site(bare)), project=False)
        self.assertIn("AI-readiness: ", out)
        self.assertIn("Can agents read it as plain text?", out)
        self.assertIn("-> Add an llms.txt: `marmalade llms-txt q.example`", out)
        self.assertIn("`marmalade audit q.example --kit DIR` writes every fix", out)
        self.assertLess(out.index("FIX   llms.txt"), out.index("Can your pages be found?"))


class ProjectPages(unittest.TestCase):
    """A project page (name.github.io/project) set up as a project: its folder is read and kept."""
    PAGE = '<html><head><title>Tracker | free and open</title><meta name="description" content="Tracks things."></head><body></body></html>'

    def get(self, url, **kw):
        return (200, self.PAGE) if url == "https://quill.github.io/Tracker/" else (404, "")

    def test_the_page_is_read_where_it_lives_and_its_folder_is_written(self):
        from marmalade import config, draft
        site = draft.read_site("quill.github.io/Tracker", get=self.get)
        self.assertEqual((site["domain"], site["path"], site["name"], site["ok"]), ("quill.github.io", "/Tracker", "Tracker", True))
        root = Path(tempfile.mkdtemp())
        draft.write_project(root, site)
        self.assertIn('path = "/Tracker"', (root / config.CONFIG).read_text(encoding="utf-8"))
        self.assertEqual(config.load(root).brand.domain, "quill.github.io/tracker")
        missing = draft.read_site("quill.github.io/Gone", get=self.get)
        self.assertEqual((missing["name"], missing["ok"]), ("Gone", False), "the folder names it, not the host")
        whole = draft.read_site("https://www.site.example/pricing/", get=lambda url, **kw: (200, "<title>Site</title>"))
        self.assertEqual((whole["domain"], whole["path"]), ("site.example", ""), "any other site is set up whole")

    def test_init_and_start_keep_the_folder(self):
        from marmalade import config
        here = os.getcwd()
        root = Path(tempfile.mkdtemp())
        os.chdir(root)
        self.addCleanup(os.chdir, here)
        out = io.StringIO()
        with mock.patch.object(research, "_get", self.get), mock.patch.object(research, "_public", lambda url: True), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            cli.main(["init", "--site", "quill.github.io/Tracker", "--no-draft", "--no-agents"])
            self.assertEqual(services_site("quill.github.io/Tracker", "start"), "quill.github.io/Tracker")
            self.assertEqual(services_site("site.example/pricing/", "start"), "site.example")
        self.assertIn("Read quill.github.io/Tracker: Tracker", out.getvalue())
        self.assertEqual(config.load(root).brand.domain, "quill.github.io/tracker")

    def test_start_names_the_project_page_with_its_folder_in_what_it_prints(self):
        here = os.getcwd()
        root = Path(tempfile.mkdtemp())
        os.chdir(root)
        self.addCleanup(os.chdir, here)
        out = io.StringIO()
        with mock.patch.object(research, "_get", self.get), mock.patch.object(research, "_public", lambda url: True), \
                mock.patch.dict(os.environ), contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            os.environ.pop("TREG_TOKEN", None)
            cli.main(["start", "quill.github.io/Tracker", "--no-input", "--no-agents"])
        said = out.getvalue()
        self.assertIn("set up tracking for quill.github.io/Tracker", said)
        self.assertIn("`marmalade audit quill.github.io/Tracker`", said)
        self.assertNotIn("init --site quill.github.io ", said + " ")
        self.assertNotIn("start quill.github.io\n", said)


class FirstLook(unittest.TestCase):
    """With no key and a coding agent on the machine, the first look is offered on the agent."""

    def test_next_status_and_doctor_offer_the_agent_first(self):
        from marmalade import build, config, draft
        here = os.getcwd()
        root = Path(tempfile.mkdtemp())
        draft.write_project(root, {"domain": "quillbase.example", "name": "Quillbase", "description": "A shared inbox."})
        config.add_prompt(root, "best shared inbox for a small team", "General")
        config.drop_placeholder(root)
        os.chdir(root)
        self.addCleanup(os.chdir, here)

        def run(*argv):
            out = io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
                cli.main(list(argv))
            return out.getvalue()
        with mock.patch.dict(os.environ), mock.patch.object(build, "_agents_here", lambda: ["claude_code"]):
            os.environ.pop("TREG_TOKEN", None)
            self.assertIn("Run: marmalade scan --sample 10 --engines claude_code   (on your own plan, with no Treg cost)", run("next"))
            self.assertIn("`marmalade scan --sample 10 --engines claude_code` asks up to ten of your questions on Claude Code here, on your own plan, with no Treg key", run("status"))
            self.assertIn("TREG_TOKEN: not set. A first look runs on Claude Code here without one.", run("doctor"))
            self.assertFalse(json.loads(run("next", "--json"))[0]["paid"])
            os.environ["TREG_TOKEN"] = "test-key-not-real"
            self.assertIn("--engines chatgpt,overview,perplexity", run("next"), "with a key the first look is on the apps buyers use")
        with mock.patch.dict(os.environ):
            os.environ.pop("TREG_TOKEN", None)
            self.assertIn("--engines chatgpt,overview,perplexity", run("next"), "with no agent here it is the paid one, priced")


def services_site(raw, cmd):
    from marmalade import services
    return services.site_arg(raw, cmd)


class Kit(unittest.TestCase):
    def test_the_kit_holds_only_what_failed_plus_the_checklist(self):
        bare = {"/": HOME.replace('<script type="application/ld+json">', "<!--").replace("</script>", "-->"), "/pricing": PAGE,
                "/robots.txt": "User-agent: *\nDisallow: /\n", "/sitemap.xml": SITEMAP}
        get = site(bare)
        res = research.audit_site("q.example", get=get)
        out = Path(tempfile.mkdtemp()) / "kit"
        made = fixkit.write("q.example", res, out, get=get)
        names = {f["name"] for f in made["files"]}
        self.assertLessEqual({"robots.txt", "llms.txt", "identity.html", "twins/", "llms-full.txt", "marmalade-gate.yml"}, names)
        self.assertIn("Allow: /", (out / "robots.txt").read_text(encoding="utf-8"))
        self.assertTrue((out / "twins" / "pricing.md").is_file())
        self.assertIn("# q.example: 2 pages as Markdown", (out / "llms-full.txt").read_text(encoding="utf-8"))
        key = made["indexnow_key"]
        self.assertEqual((out / f"{key}.txt").read_text(encoding="utf-8"), key)
        steps = (out / "CHECKLIST.md").read_text(encoding="utf-8")
        self.assertIn("Open one pull request", steps)
        self.assertIn("site: q.example", (out / "marmalade-gate.yml").read_text(encoding="utf-8"))
        self.assertEqual(fixkit.write("q.example", res, out, get=get)["indexnow_key"], key, "a second run keeps the key")
        self.assertEqual(len(list(out.glob("*.txt"))), 4, "robots.txt, llms.txt, llms-full.txt and one key file")
        good = fixkit.write("q.example", research.audit_site("q.example", get=site(GOOD)), Path(tempfile.mkdtemp()) / "kit", get=site(GOOD))
        self.assertEqual({f["name"] for f in good["files"]}, {f"{good['indexnow_key']}.txt", "marmalade-gate.yml"})
        said = fixkit.text(made, "kit")
        self.assertIn("CHECKLIST.md says where each file goes", said)
        self.assertIn("Check this first: the file closes the site to every crawler", said)
        self.assertNotIn("..", said)


    def test_the_kit_names_what_it_could_not_draft(self):
        res = research.audit_site("q.example", get=site(GOOD))
        res["bots"] = (False, "GPTBot gets status 403 from the CDN")
        res["one_name"] = (False, 'the title says "Quillbase" and the structured data "Quill Base Inc"')
        out = Path(tempfile.mkdtemp()) / "kit"
        made = fixkit.write("q.example", res, out, get=site(GOOD))
        self.assertEqual([m["label"] for m in made["manual"]], ["CDN or firewall", "one name everywhere"])
        said = fixkit.text(made, "kit")
        self.assertIn("No fix could be drafted, so kit/ holds only the two files below", said)
        self.assertIn("No draft for 2 of the failures: they need a change on your side.\n  CDN or firewall: GPTBot gets status 403 from the CDN", said)
        steps = (out / "CHECKLIST.md").read_text(encoding="utf-8")
        self.assertIn("## What no file here fixes", steps)
        self.assertIn("- CDN or firewall: GPTBot gets status 403 from the CDN.", steps)
        self.assertNotIn("twins --from", steps)
        self.assertNotIn("JSON-LD", steps)


class Commands(unittest.TestCase):
    def setUp(self):
        here = os.getcwd()
        self.dir = Path(tempfile.mkdtemp())
        os.chdir(self.dir)
        self.addCleanup(os.chdir, here)
        self.pages = dict(GOOD)
        real = research.audit_site
        for target, name, value in ((research, "_resolve", lambda host, port, **kw: [(2, 1, 6, "", ("93.184.215.14", port))]),
                                    (research, "_get", lambda url, **kw: site(self.pages)(url)),
                                    (research, "audit_site", lambda domain: real(domain, get=site(self.pages)))):
            patch = mock.patch.object(target, name, value)
            patch.start()
            self.addCleanup(patch.stop)

    def run_cli(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cli.main(list(argv))
        return code, out.getvalue()

    def test_robots_prints_the_corrected_file_and_what_changed(self):
        self.pages["/robots.txt"] = "User-agent: *\nDisallow: /admin\n\nUser-agent: OAI-SearchBot\nDisallow: /\n"
        code, out = self.run_cli("robots", "q.example")
        self.assertEqual(code, 0)
        self.assertIn("Disallow: /admin", out)
        self.assertIn("OAI-SearchBot", out)
        self.assertIn("Sitemap: https://q.example/sitemap.xml", out)
        self.pages["/robots.txt"] = GOOD["/robots.txt"]
        code, out = self.run_cli("robots", "q.example", "--json")
        self.assertEqual(json.loads(out)["changes"], [])

    def test_indexnow_makes_a_key_then_needs_it_live_before_it_sends(self):
        code, out = self.run_cli("indexnow", "--site", "q.example", "--new-key", "--json")
        key = json.loads(out)["key"]
        self.assertTrue((self.dir / f"{key}.txt").is_file())
        with self.assertRaises(SystemExit) as stop:
            self.run_cli("indexnow", "--site", "q.example", "--key", key, "https://q.example/pricing")
        self.assertIn("Upload the key file first", str(stop.exception))
        self.pages[f"/{key}.txt"] = key
        sent = []
        with mock.patch.object(indexnow, "_post", lambda url, body, headers: sent.append(json.loads(body)) or (200, "")):
            code, out = self.run_cli("indexnow", "--site", "q.example", "--key", key, "https://q.example/pricing")
        self.assertEqual((code, sent[0]["urlList"], sent[0]["key"]), (0, ["https://q.example/pricing"], key))

    def test_a_batch_scores_each_site_once_and_picks_up_where_it_stopped(self):
        (self.dir / "sites.txt").write_text("q.example\n# a note\nnot a site\nq.example\n", encoding="utf-8")
        code, out = self.run_cli("audit", "--batch", "sites.txt", "--csv", "out.csv")
        self.assertEqual(code, 0)
        with open(self.dir / "out.csv", newline="", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual([(r["site"], r["score"]) for r in rows], [("q.example", "100"), ("not a site", "")])
        self.assertIn("1 of 2 sites scored; 1 could not be checked.", out)
        asked = []
        with mock.patch.object(research, "audit_site", lambda site: asked.append(site) or research.Audit()):
            self.run_cli("audit", "--batch", "sites.txt", "--csv", "out.csv")
        self.assertEqual(asked, [], "a scored site is not asked again; one that is no site at all is never asked")

    def test_a_batch_asks_again_the_sites_it_could_not_check_and_refuses_a_file_it_did_not_write(self):
        (self.dir / "sites.txt").write_text("q.example\r\n", encoding="utf-8")
        with mock.patch.object(research, "audit_site", lambda site: research.Audit({"robots": (None, "could not check: timed out")})):
            self.run_cli("audit", "--batch", "sites.txt", "--csv", "out.csv")
        code, out = self.run_cli("audit", "--batch", "sites.txt", "--csv", "out.csv", "--json")
        self.assertEqual([(r["site"], r["score"]) for r in json.loads(out)["rows"]], [("q.example", 100)])
        with open(self.dir / "out.csv", newline="", encoding="utf-8") as f:
            self.assertEqual([r["score"] for r in csv.DictReader(f)], ["100"])
        (self.dir / "mine.csv").write_text("name,site\nQuill,q.example\n", encoding="utf-8")
        with self.assertRaises(SystemExit) as stop:
            self.run_cli("audit", "--batch", "sites.txt", "--csv", "mine.csv")
        self.assertIn("mine.csv is not a file this command wrote", str(stop.exception))
        self.assertEqual((self.dir / "mine.csv").read_text(encoding="utf-8"), "name,site\nQuill,q.example\n")
        for argv, said in ((("audit", "q.example", "--csv", "x.csv"), "add `--batch FILE`"), (("audit", "q.example", "--training", "block"), "add `--kit DIR`"),
                           (("audit", "q.example", "--batch", "sites.txt"), "leave out the site")):
            with self.assertRaises(SystemExit) as stop:
                self.run_cli(*argv)
            self.assertIn(said, str(stop.exception))

    def test_twins_full_writes_every_page_as_one_file(self):
        code, out = self.run_cli("twins", "q.example", "--out", "tw", "--full")
        self.assertEqual(code, 0)
        self.assertIn("pages as Markdown", (self.dir / "tw" / "llms-full.txt").read_text(encoding="utf-8"))
        self.assertIn("It belongs at https://q.example/llms-full.txt.", out)

    def test_twins_full_from_a_build_folder_holds_your_own_markdown_too(self):
        dist = self.dir / "dist"
        dist.mkdir()
        (dist / "index.html").write_text(HOME, encoding="utf-8")
        (dist / "pricing.html").write_text(PAGE, encoding="utf-8")
        (dist / "pricing.md").write_text("# My own pricing notes\n", encoding="utf-8")
        self.run_cli("twins", "--from", "dist", "--full", "q.example")
        whole = (dist / "llms-full.txt").read_text(encoding="utf-8")
        self.assertIn("# q.example: 2 pages as Markdown", whole)
        self.assertIn("# My own pricing notes", whole)
        self.assertEqual((dist / "pricing.md").read_text(encoding="utf-8"), "# My own pricing notes\n")

    def test_a_batch_names_the_check_that_caps_a_score(self):
        self.pages["/robots.txt"] = "User-agent: OAI-SearchBot\nDisallow: /\n"
        (self.dir / "sites.txt").write_text("q.example\n", encoding="utf-8")
        self.run_cli("audit", "--batch", "sites.txt", "--csv", "out.csv")
        with open(self.dir / "out.csv", newline="", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual((rows[0]["score"], rows[0]["capped_by"], rows[0]["robots"]), ("30", "robots", "fix"))

    def test_audit_json_carries_the_score_and_the_kit(self):
        code, out = self.run_cli("audit", "q.example", "--kit", "kit", "--json")
        data = json.loads(out)
        self.assertEqual(data["score"]["score"], 100)
        self.assertTrue((self.dir / "kit" / "CHECKLIST.md").is_file())
        code, out = self.run_cli("audit", "q.example", "--badge", "--json")
        self.assertEqual(json.loads(out)["badge"], "[![AI-readiness: 100 of 100](https://img.shields.io/badge/AI--readiness-100%2F100-b85a00)]"
                                                   "(https://github.com/AlexjComeau/marmalade/blob/main/docs/audit.md)")
        self.assertNotIn("badge", json.loads(self.run_cli("audit", "q.example", "--json")[1]))
        code, out = self.run_cli("audit", "q.example", "--kit", "kit")
        self.assertIn(f"`marmalade indexnow --site q.example --key {data['kit']['indexnow_key']} URL` tells IndexNow", out)


if __name__ == "__main__":
    unittest.main()
