"""`marmalade twins`: HTML to Markdown, twins from a build folder or a live sitemap, the setups and the check (no network)."""
try:
    import tidy  # noqa: F401
except ImportError:
    from tests import tidy  # noqa: F401
import contextlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from marmalade import cli, config, research, twins

PAGE = """<!doctype html><html><head><title>Pricing | Quillbase</title><meta name="description" content="Plans for teams of five to fifty."></head>
<body><header><a href="/">Quillbase</a><nav><a href="/pricing">Pricing</a></nav></header>
<div class="cookie-banner">We use cookies <button>OK</button></div>
<main><h1>Simple pricing</h1><p>Every plan includes <strong>unlimited</strong> inboxes and <a href="/sla">SLA timers</a>, for teams that answer
customers all day and want one shared view of every thread, every reply and every promise they made. Seats can be added or removed
at any time, and the bill follows the seats you used that month, with no contract and nothing to cancel.</p>
<ul><li>Starter<ul><li>Email only</li></ul></li><li>Team</li></ul>
<table><tr><th>Plan</th><th>Price</th></tr><tr><td>Team | Pro</td><td>$19</td></tr></table>
<pre><code>quill init --team</code></pre><script>var tracking = 1;</script><aside>Related</aside></main>
<footer>Footer links</footer></body></html>"""
THIN = "<html><head><title>App</title></head><body><div id='root'></div><script src='/app.js'></script></body></html>"


class Convert(unittest.TestCase):
    def test_the_main_text_keeps_its_shape(self):
        md, words, title = twins.to_markdown(PAGE, "https://quillbase.example/pricing")
        self.assertTrue(md.startswith("# Simple pricing\n\n> Plans for teams of five to fifty.\n\n"))
        self.assertIn("**unlimited**", md)
        self.assertIn("[SLA timers](https://quillbase.example/sla)", md)
        self.assertIn("- Starter\n  - Email only\n- Team", md)
        self.assertIn("| Team \\| Pro | $19 |", md)
        self.assertIn("```\nquill init --team\n```", md)
        self.assertTrue(md.rstrip().endswith("Source: https://quillbase.example/pricing"))
        for gone in ("cookies", "tracking", "Related", "Footer links", "nav"):
            self.assertNotIn(gone, md)
        self.assertEqual(title, "Pricing | Quillbase")
        self.assertGreater(words, twins.THIN)

    def test_a_page_without_a_heading_gets_its_title_and_broken_markup_is_survived(self):
        md, _, _ = twins.to_markdown("<title>Notes</title><body><p>Just text.<div><b>bold<p>more</body>", "/notes")
        self.assertTrue(md.startswith("# Notes"))
        self.assertIn("Just text.", md)

    def test_twin_addresses_and_paths_that_would_leave_the_folder(self):
        cases = {"/": "/index.md", "/pricing": "/pricing.md", "/pricing/": "/pricing.md", "/blog/x/index.html": "/blog/x.md", "/a.html": "/a.md"}
        for page, twin in cases.items():
            self.assertEqual(twins.twin_path(page), twin, page)
        self.assertEqual(twins.twin_url("https://q.example/docs/", "q.example/docs"), "https://q.example/docs/index.md")
        self.assertEqual(twins.twin_url("https://q.example/docs/start/", "q.example/docs"), "https://q.example/docs/start.md")
        out = Path(tempfile.mkdtemp())
        self.assertIsNone(twins._safe(out, "/../../etc/passwd.md"))
        self.assertIsNone(twins._safe(out, "/a/..%2f/x:y.md"))
        self.assertEqual(twins._safe(out, "/blog/x.md"), (out / "blog" / "x.md").resolve())


class FromBuild(unittest.TestCase):
    def setUp(self):
        self.dist = Path(tempfile.mkdtemp())
        for rel, body in {"index.html": PAGE, "pricing.html": PAGE, "blog/post/index.html": PAGE, "404.html": PAGE, "app.html": THIN,
                          "_next/static/x.html": PAGE}.items():
            (self.dist / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.dist / rel).write_text(body, encoding="utf-8")

    def test_each_page_gets_its_twin_beside_it_and_shells_are_named(self):
        res = twins.from_build(self.dist, "quillbase.example")
        self.assertEqual(sorted(w["twin"] for w in res["written"]),
                         ["https://quillbase.example/blog/post.md", "https://quillbase.example/index.md", "https://quillbase.example/pricing.md"])
        self.assertTrue((self.dist / "blog" / "post.md").is_file())
        self.assertFalse((self.dist / "404.md").exists())
        self.assertEqual(res["thin"], ["https://quillbase.example/app"])
        self.assertIn("Source: https://quillbase.example/pricing", (self.dist / "pricing.md").read_text(encoding="utf-8"))

    def test_your_own_markdown_is_never_overwritten_but_a_twin_is_refreshed(self):
        (self.dist / "pricing.md").write_text("# My own notes\n", encoding="utf-8")
        res = twins.from_build(self.dist, "quillbase.example")
        self.assertEqual((self.dist / "pricing.md").read_text(encoding="utf-8"), "# My own notes\n")
        self.assertIn("https://quillbase.example/pricing", res["failed"])
        again = twins.from_build(self.dist, "quillbase.example")
        self.assertIn("https://quillbase.example/index.md", [w["twin"] for w in again["written"]])
        self.assertIn("never overwritten", twins.text(res))
        thin = Path(tempfile.mkdtemp())
        (thin / "app.html").write_text(THIN, encoding="utf-8")
        self.assertIn("Skipped 1 with almost no text", twins.text(twins.from_build(thin)))          # no site: paths as they are


SITEMAP = """<urlset><url><loc>https://q.example/docs/</loc></url><url><loc>https://q.example/docs/start/</loc></url>
<url><loc>https://q.example/docs/app</loc></url><url><loc>https://q.example/blog/</loc></url><url><loc>https://q.example/docs/logo.png</loc></url></urlset>"""


def fake_get(url, timeout=20, ua=None, into=None, **kw):
    pages = {"https://q.example/docs/": PAGE, "https://q.example/docs/start/": PAGE, "https://q.example/docs/app": THIN,
             "https://q.example/robots.txt": "Sitemap: https://q.example/sitemap.xml\n", "https://q.example/sitemap.xml": SITEMAP}
    md = {"https://q.example/docs/index.md": ("text/markdown; charset=utf-8", "# Docs\n"),
          "https://q.example/docs/start.md": ("text/html", "<html>not a twin</html>")}
    if url in md:
        if into is not None:
            into["content-type"] = md[url][0]
        return 200, md[url][1]
    return (200, pages[url]) if url in pages else (404, "")


class FromSite(unittest.TestCase):
    def test_a_site_in_a_folder_writes_twins_relative_to_it(self):
        out = Path(tempfile.mkdtemp())
        res = twins.from_site("q.example/docs", out, get=fake_get)
        self.assertEqual(res["source"], "sitemap")
        self.assertEqual(sorted(w["twin"] for w in res["written"]), ["https://q.example/docs/index.md", "https://q.example/docs/start.md"])
        self.assertTrue((out / "index.md").is_file() and (out / "start.md").is_file())
        self.assertEqual(res["thin"], ["https://q.example/docs/app"])

    def test_the_check_wants_text_not_a_web_page_or_a_404(self):
        ok, detail = twins.check(["https://q.example/docs/index.md"], get=fake_get)
        self.assertEqual((ok, detail), (True, "GPTBot gets 1 of 1 twins as text"))
        ok, detail = twins.check(["https://q.example/docs/index.md", "https://q.example/docs/start.md", "https://q.example/docs/gone.md"], get=fake_get)
        self.assertFalse(ok)
        self.assertIn("comes back as a web page", detail)
        self.assertIn("answers 404", detail)
        self.assertEqual(twins.check([], get=fake_get), (None, "no twins to check"))

    def test_every_host_has_a_setup_with_the_link_tag(self):
        for host in twins.HOSTS:
            self.assertIn('rel="alternate" type="text/markdown"', twins.setup_text(host), host)
        self.assertIn(".nojekyll", twins.setup_text("github"))
        self.assertIn("env.ASSETS.fetch", twins.setup_text("cloudflare"))
        self.assertIn("default_type \"text/markdown", twins.setup_text("nginx"))


class Command(unittest.TestCase):
    def setUp(self):
        here = os.getcwd()
        self.dir = Path(tempfile.mkdtemp())
        os.chdir(self.dir)
        self.addCleanup(os.chdir, here)
        for target, name, value in ((research, "_resolve", lambda host, port, **kw: [(2, 1, 6, "", ("93.184.215.14", port))]),
                                    (research, "_get", fake_get)):
            patch = mock.patch.object(target, name, value)
            patch.start()
            self.addCleanup(patch.stop)

    def run_cli(self, *argv):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = cli.main(list(argv))
        return code, buf.getvalue()

    def test_from_a_build_folder_with_no_project(self):
        (self.dir / "dist").mkdir()
        (self.dir / "dist" / "index.html").write_text(PAGE, encoding="utf-8")
        code, out = self.run_cli("twins", "--from", "dist", "--host", "netlify")
        self.assertEqual(code, 0)
        self.assertIn("Wrote 1 twin from the build folder, each beside its page.", out)
        self.assertIn("netlify.toml", out)
        self.assertTrue((self.dir / "dist" / "index.md").is_file())

    def test_a_live_site_then_the_check(self):
        code, out = self.run_cli("twins", "q.example/docs/", "--out", "tw", "--json")
        self.assertEqual(code, 0)
        self.assertEqual(len(json.loads(out)["written"]), 2)
        code, out = self.run_cli("twins", "q.example/docs/", "--check")
        self.assertEqual(code, 1)
        self.assertIn("FIX   Markdown twins  1 of 3 twins", out)

    def test_in_a_project_the_audit_repeats_the_check(self):
        (self.dir / config.CONFIG).write_text('[brand]\nname = "Quillbase"\ndomain = "q.example"\n\n[[prompt]]\ntext = "best inbox"\n', encoding="utf-8")
        cfg = config.load(self.dir)
        conn = config.db(self.dir)
        self.addCleanup(conn.close)
        config.set_meta(conn, "twins", {"site": "q.example", "urls": ["https://q.example/docs/index.md"]})

        class Found(dict):
            found = {"urls": [], "pages": []}
        res = Found()
        cli._twins_check(cfg, conn, res)
        self.assertEqual(res["twins"], (True, "GPTBot gets 1 of 1 twins as text"))
        self.assertEqual(conn.execute("select ok from site where key = 'twins'").fetchone()[0], 1)


if __name__ == "__main__":
    unittest.main()
