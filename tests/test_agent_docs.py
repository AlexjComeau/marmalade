"""The docs check in the site audit: a site with docs should offer them as Markdown that coding agents can read, as
/llms-full.txt or as a .md version of each docs page. A site with no docs gets no check, and the check makes at most
three requests. A made-up site served by a stand-in. No network, no spend."""
try:
    import tidy  # noqa: F401  (the run's temporary folders are removed when it ends)
except ImportError:                     # run as tests.test_x from the top folder
    from tests import tidy  # noqa: F401
import tempfile
import unittest
from unittest import mock

from marmalade import cli, config, demo, metrics, report, research

BASE = "https://lumen.example"
HOME = "<html><head><title>Lumen - the CRM for small agencies</title></head><body>" + "<p>Plenty of words about the product here. </p>" * 40 + "</body></html>"
FULL = "# Lumen docs\n\n" + "How to set up Lumen, connect your inbox and use each feature, step by step. " * 8
MD = "# Getting started\n\nInstall Lumen, then connect your inbox.\n"


def site(paths=("/", "/pricing", "/docs", "/docs/start", "/blog/hello"), **extra):
    """The site's pages by path (or by whole address, for another host). The sitemap lists `paths`."""
    pages = {"/": (200, HOME), "/robots.txt": (200, "User-agent: *\nAllow: /\n"),
             "/sitemap.xml": (200, "<urlset>" + "".join(f"<url><loc>{p if '//' in p else BASE + p}</loc></url>" for p in paths) + "</urlset>")}
    pages.update(extra)
    return pages


def docs_page(links):
    return "<html><head><title>Docs - Lumen</title></head><body><nav>" + "".join(f'<a href="{h}">{h}</a>' for h in links) + "</nav></body></html>"


class AgentDocs(unittest.TestCase):
    def audit(self, pages):
        """The site audit against `pages` -> (results, every address asked for)."""
        asked = []

        def get(url):
            asked.append(url)
            return pages.get(url.replace(BASE, "") or "/", pages.get(url, (404, "")))
        return research.audit_site("lumen.example", get=get), asked

    def test_llms_full_txt_or_markdown_pages_pass(self):
        res, asked = self.audit(site(**{"/llms-full.txt": (200, FULL), "/docs/start.md": (200, MD)}))
        self.assertEqual(res["agent_docs"], (True, "found lumen.example/llms-full.txt and a Markdown version of lumen.example/docs/start"))
        self.assertIn(BASE + "/docs/start.md", asked)
        self.assertNotIn(BASE + "/docs.md", asked)                        # a page below /docs is tried, not /docs itself
        self.assertEqual(self.audit(site(**{"/llms-full.txt": (200, FULL)}))[0]["agent_docs"], (True, "found lumen.example/llms-full.txt"))
        self.assertEqual(self.audit(site(**{"/docs/start.md": (200, MD)}))[0]["agent_docs"], (True, "found a Markdown version of lumen.example/docs/start"))

    def test_docs_without_either_fail_and_go_on_the_plan(self):
        stub, shell = (200, "# Lumen\n- [Start](/docs/start)\n"), (200, HOME)       # a stub of a file, and the app's HTML at the .md address
        res, _ = self.audit(site(**{"/llms-full.txt": stub, "/docs/start.md": shell}))
        detail = "no lumen.example/llms-full.txt, and lumen.example/docs/start has no .md version"
        self.assertEqual(res["agent_docs"], (False, detail))
        self.assertIn("docs for coding agents", cli._audit_text("lumen.example", res, project=False))
        self.assertIn("-> Make your docs easy for coding agents to read", cli._audit_text("lumen.example", res, project=False))
        cfg, conn = demo.build(tempfile.mkdtemp())
        self.addCleanup(conn.close)
        research.save_audit(conn, {"agent_docs": res["agent_docs"]})
        fix = next(a for a in research.find(conn, cfg) if a["id"] == research._aid("setup", "agent_docs"))
        self.assertEqual((fix["kind"], fix["title"], fix["score"]), ("setup", "Make your docs easy for coding agents to read", 15.0))
        self.assertEqual(fix["why"], f"Coding agents read docs most easily as plain Markdown, and the audit found none for yours: {detail}.")
        for words in ("Publish /llms-full.txt for the docs on lumen.example: all of the docs in one Markdown file.",
                      "Serve each docs page as Markdown at its own address plus .md", "Show me the change before you make it."):
            self.assertIn(words, fix["handoff"])
        rows = config.rows(conn, "select * from site order by ok, key")
        self.assertIn("Docs for coding agents", report.render(metrics.compute(conn, cfg, 30), research.plan(conn), rows))

    def test_no_docs_section_adds_no_check(self):
        plain = ("/", "/pricing", "/blog/hello", "/docsearch-tips")
        for docs in ((404, ""), (200, HOME), (200, "<html><head><title>Page not found - Lumen</title></head><body></body></html>")):
            res, asked = self.audit(site(plain, **{"/docs": docs, "/llms-full.txt": (200, FULL)}))   # missing, the home page again, a "not found" page
            self.assertNotIn("agent_docs", res, docs[1][:40])
            self.assertEqual(asked.count(BASE + "/docs"), 1)                 # the docs are looked for once, then left alone
        first = {"robots", "llms_txt", "sitemap", "renders", "schema", "thin"}
        self.assertEqual(set(self.audit(site(plain))[0]) & (first | {"agent_docs"}), first)

    def test_with_no_docs_in_the_sitemap_it_tries_docs_in_three_requests_at_most(self):
        front = docs_page(["/docs/", "/blog/hello", "/docs/getting-started?from=nav", "/docs/api"])
        pages = site(("/", "/pricing"), **{"/docs": (200, front), "/docs/getting-started.md": (200, MD)})
        res, _ = self.audit(pages)
        self.assertEqual(res["agent_docs"], (True, "found a Markdown version of lumen.example/docs/getting-started"))
        asked = []
        research._agent_docs(BASE, [BASE + "/", BASE + "/pricing"], "", lambda url: asked.append(url) or pages.get(url.replace(BASE, ""), (404, "")), HOME)
        self.assertEqual(asked, [BASE + "/docs", BASE + "/llms-full.txt", BASE + "/docs/getting-started.md"])
        asked.clear()
        research._agent_docs(BASE, [BASE + "/docs", BASE + "/docs/start"], "", lambda url: asked.append(url) or (404, ""), HOME)
        self.assertEqual(asked, [BASE + "/llms-full.txt", BASE + "/docs/start.md"])          # docs in the sitemap: two

    def test_a_docs_host_in_the_sitemap_is_checked_on_that_host(self):
        docs = "https://docs.lumen.example"
        pages = site(("/", "https://docs.other.example/guide", docs + "/", docs + "/guide/setup"),
                     **{docs + "/llms-full.txt": (200, FULL), docs + "/guide/setup.md": (200, MD)})
        res, asked = self.audit(pages)
        self.assertEqual(res["agent_docs"], (True, "found docs.lumen.example/llms-full.txt and a Markdown version of docs.lumen.example/guide/setup"))
        self.assertFalse([u for u in asked if "other.example" in u])     # another site's docs are not yours

    def test_a_redirect_from_docs_to_a_docs_host_is_followed(self):
        docs = "https://docs.lumen.example"
        pages = site(("/", "/pricing"), **{docs + "/llms-full.txt": (200, FULL)})
        asked = []

        def get(url, timeout=20, local=False, ua=None, limit=600_000, into=None):     # stands in for `_get`, redirects included
            asked.append(url)
            if url == BASE + "/docs":
                if into is not None:
                    into[":url"] = docs + "/"
                return 200, docs_page(["/guide/setup", "https://lumen.example/pricing"])
            return pages.get(url.replace(BASE, "") or "/", pages.get(url, (404, "")))
        with mock.patch.object(research, "_get", get):
            res = research.audit_site("lumen.example", get=research._get)
        self.assertEqual(res["agent_docs"], (True, "found docs.lumen.example/llms-full.txt"))
        self.assertIn(docs + "/guide/setup.md", asked)


if __name__ == "__main__":
    unittest.main()
