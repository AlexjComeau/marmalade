"""Pages of yours that AI answers cite but that tell search engines not to index them, or that name another page in
their canonical tag: the site audit finds them, says so in a line each, and the plan says what to fix. Built from the
demo project, with a stand-in for the web. No network, no spend."""
try:
    import tidy  # noqa: F401  (the run's temporary folders are removed when it ends)
except ImportError:                     # run as tests.test_x from the top folder
    from tests import tidy  # noqa: F401
import contextlib
import email.message
import io
import json
import tempfile
import unittest
from unittest import mock

from marmalade import cli, config, demo, mcp, metrics, research

PRICING, AGENCIES, API = "https://lumen.example/pricing", "https://lumen.example/agencies", "https://lumen.example/docs/api"   # the demo's own cited pages
PUBLIC = lambda host, port, **kw: [(2, 1, 6, "", ("93.184.215.14", port))]


def page(head="", body="<p>Lumen is a CRM for small agencies.</p>"):
    return f"<html><head><title>Lumen</title>{head}</head><body>{body}</body></html>"


def run(*argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = cli.main(list(argv))
    return code, out.getvalue()


class Indexing(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.cfg, self.conn = demo.build(self.dir)
        self.addCleanup(self.conn.close)
        self.asked = []

    def web(self, pages):
        """A stand-in for the web: each address answers (status, page, headers); one not listed is an empty page."""
        def get(url, timeout=20, **kw):
            self.asked.append(url)
            return pages.get(url, (200, page(), {}))
        return get

    def cites(self, url):
        return sum(url in a["urls"] for a in metrics.window(self.conn, 30))

    def share(self, url):
        return 100.0 * self.cites(url) / len(metrics.scored(metrics.window(self.conn, 30), self.cfg))

    def stand_in(self, pages, reached=True):
        """The site audit and `_get` replaced: the audit answers at once, and reached the site unless `reached` is false."""
        res = research.Audit({"llms_txt": (False, "not found")})
        if reached:
            res.found = {"urls": [], "pages": []}

        def get(url, timeout=20, into=None, **kw):
            self.asked.append(url)
            status, text, headers = pages.get(url, (200, page(), {}))
            if into is not None:
                into.update({k.lower(): v for k, v in headers.items()})
            return status, text
        for name, value in (("audit_site", lambda domain: res), ("_get", get), ("_resolve", PUBLIC)):
            patch = mock.patch.object(research, name, value)
            patch.start()
            self.addCleanup(patch.stop)

    def test_noindex_in_a_meta_tag_or_a_header_goes_on_the_plan_and_holds_back_the_edit(self):
        web = self.web({PRICING: (200, page('<META content="NOINDEX, follow" name="Robots">'), {}),
                        AGENCIES: (200, page(), {"X-Robots-Tag": "noindex, nofollow"}),
                        API: (200, page('<meta name="description" content="noindex is not set here">'), {})})
        self.assertEqual(research.check_cited(self.conn, self.cfg, get=web), [])                # nothing dead: the list it returns is as it was
        stored = config.get_meta(self.conn, "cited_check")
        self.assertEqual(sorted((d["url"], d["where"], d["answers"]) for d in stored["noindex"]),
                         sorted([(PRICING, "meta", self.cites(PRICING)), (AGENCIES, "header", self.cites(AGENCIES))]))
        self.assertEqual((stored["dead"], stored["canonical"]), ([], []))
        found = {a["id"]: a for a in research.find(self.conn, self.cfg)}
        fix = found[research._aid("fix", "noindex|" + PRICING)]
        self.assertEqual((fix["kind"], fix["title"], fix["target"], fix["prompts"]), ("fix", "Let engines index lumen.example/pricing", PRICING, []))
        self.assertEqual(fix["why"], f"{self.cites(PRICING)} answers cite this page, but it tells search engines not to index it, so AI engines can drop it.")
        self.assertAlmostEqual(fix["score"], round(2.0 * self.share(PRICING), 2), places=2)
        self.assertEqual((fix["evidence"]["where"], len(fix["evidence"]["answers"])), ("meta", 12))
        for words in (f"{PRICING} says noindex in its robots meta tag", "Find where noindex is set for this page and remove it",
                      "tell me which page the answers should cite instead", "Show me the change before you make it", "run `marmalade audit` again"):
            self.assertIn(words, fix["handoff"])
        self.assertIn("says noindex in its X-Robots-Tag header", found[research._aid("fix", "noindex|" + AGENCIES)]["handoff"])
        self.assertNotIn(research._aid("fix", PRICING), found)        # no "say who you are" while the page is kept out of search
        self.assertNotIn(research._aid("fix", AGENCIES), found)
        self.assertIn(research._aid("fix", API), found)               # the page that may be indexed keeps its edit
        self.assertFalse([a for a in found.values() if a["target"] == API and a["title"].startswith("Let engines index")])

    def test_which_tags_and_headers_count_as_noindex(self):
        says = lambda head, headers=None: research._noindex(page(head), headers or {})
        self.assertEqual(says('<meta name="googlebot" content="noindex">'), "meta")
        self.assertEqual(says("<meta content='noindex' name='bingbot'>"), "meta")
        self.assertEqual(says('<meta name="robots" content="index, follow">'), "")
        self.assertEqual(says('<meta name="otherbot" content="noindex">'), "")
        self.assertEqual(says("""<script>document.write('<meta name="robots" content="noindex">')</script>"""), "")    # inside a script
        self.assertEqual(research._noindex(page(body='<meta name="robots" content="noindex">'), {}), "meta")              # Google obeys one in the <body> too
        self.assertEqual(says("", {"x-robots-tag": "googlebot: noindex"}), "header")
        self.assertEqual(says("", {"X-Robots-Tag": "noarchive"}), "")

    def test_a_canonical_to_another_page_is_flagged_and_one_to_itself_is_not(self):
        research.check_cited(self.conn, self.cfg, get=self.web({
            PRICING: (200, page('<link rel="canonical" href="https://lumen.example/plans">'), {}),
            AGENCIES: (200, page('<link href="https://www.lumen.example/agencies/" rel="Canonical">'), {}),     # www. and a trailing slash
            API: (200, page('<link rel="canonical" href="/docs/api?ref=nav#top">'), {})}))                     # relative, with a query and a fragment
        self.assertEqual(config.get_meta(self.conn, "cited_check")["canonical"],
                         [{"url": PRICING, "answers": self.cites(PRICING), "canonical": "https://lumen.example/plans"}])
        found = {a["id"]: a for a in research.find(self.conn, self.cfg)}
        fix = found[research._aid("fix", "canonical|" + PRICING)]
        self.assertEqual((fix["kind"], fix["title"], fix["target"], fix["prompts"]), ("fix", "Check the canonical on lumen.example/pricing", PRICING, []))
        self.assertEqual(fix["why"], f"{self.cites(PRICING)} answers cite this page, but its canonical tag names https://lumen.example/plans "
                                     "as the main copy, so AI engines may credit that page instead.")
        self.assertAlmostEqual(fix["score"], round(1.5 * self.share(PRICING), 2), places=2)
        for words in ("make its canonical tag point to itself", "make sure https://lumen.example/plans covers the same thing",
                      f"redirect {PRICING} to it (301)", "Show me the change before you make it", "run `marmalade audit` again"):
            self.assertIn(words, fix["handoff"])
        self.assertIn(research._aid("fix", PRICING), found)           # unlike noindex, the page keeps its edit
        self.assertEqual([a["target"] for a in found.values() if a["title"].startswith("Check the canonical")], [PRICING])
        self.assertEqual(research._canonical_href(API, page('<link rel="canonical" href="../plans">')), "https://lumen.example/plans")
        self.assertTrue(research._same_page("http://www.lumen.example/plans/?a=1#b", "https://lumen.example/plans"))
        self.assertFalse(research._same_page("https://lumen.example/plans//", "https://lumen.example/plans"))   # only one slash is let go

    def test_a_page_a_redirect_lands_on_is_not_another_page(self):
        landed = "https://lumen.example/plans"                        # the cited address now redirects here, which is the fix
        research.check_cited(self.conn, self.cfg, get=self.web({PRICING: (200, page(f'<link rel="canonical" href="{landed}/">'), {":url": landed})}))
        self.assertEqual(config.get_meta(self.conn, "cited_check")["canonical"], [])

    def test_only_a_page_that_answers_is_read(self):
        noindex = page('<meta name="robots" content="noindex, nofollow">')
        research.check_cited(self.conn, self.cfg, get=self.web({PRICING: (200, noindex.replace("<title>Lumen", "<title>Just a moment...")),   # a challenge page
                                                                 AGENCIES: (403, noindex, {}), API: (404, noindex)}))
        stored = config.get_meta(self.conn, "cited_check")
        self.assertEqual((stored["noindex"], [d["url"] for d in stored["dead"]]), ([], [API]))

    def test_the_audit_says_so_in_a_line_each_and_returns_both_lists(self):
        self.stand_in({PRICING: (200, page('<meta name="robots" content="noindex">'), {}),
                       AGENCIES: (200, page('<link rel="canonical" href="https://lumen.example/agency">'), {}),
                       API: (200, page(), {"X-Robots-Tag": "noindex"})})
        code, out = run("-C", self.dir, "audit")
        self.assertEqual(code, 0)
        lines = out.rstrip().splitlines()
        self.assertEqual(lines[-1], f"1 page that AI answers cite names another page in its canonical tag: {AGENCIES} points to https://lumen.example/agency.")
        head, _, listed = lines[-2].partition(": ")
        self.assertEqual((head, sorted(listed.rstrip(".").split(", "))), ("2 pages that AI answers cite tell search engines not to index them", sorted([PRICING, API])))
        data = json.loads(run("-C", self.dir, "audit", "--json")[1])
        self.assertEqual(data["dead_pages"], [])
        self.assertEqual({d["url"]: d["where"] for d in data["noindex_pages"]}, {PRICING: "meta", API: "header"})
        self.assertEqual([(d["url"], d["canonical"]) for d in data["canonical_pages"]], [(AGENCIES, "https://lumen.example/agency")])
        checks = mcp.call_tool("run_site_check", {}, self.dir)
        self.assertEqual(({d["url"] for d in checks["noindex_pages"]}, [d["url"] for d in checks["canonical_pages"]], checks["dead_pages"]),
                         ({PRICING, API}, [AGENCIES], []))
        self.conn.execute("delete from site")                         # stale: `run` and `start` audit again
        self.conn.commit()
        with contextlib.redirect_stdout(io.StringIO()) as shown:
            cli._audit_if_stale(self.cfg, self.conn)
        self.assertIn("tell search engines not to index them", shown.getvalue())
        self.assertIn(f"{AGENCIES} points to https://lumen.example/agency.", shown.getvalue())
        self.assertEqual(cli._cited_text({"dead": [], "noindex": [{"url": u} for u in "abcde"], "canonical": []}),
                         "5 pages that AI answers cite tell search engines not to index them: a, b, c and 2 more.")
        self.assertEqual(cli._cited_text(None), "")

    def test_nothing_is_read_when_the_audit_did_not_reach_the_site(self):
        self.stand_in({PRICING: (200, page('<meta name="robots" content="noindex">'), {})}, reached=False)
        data = json.loads(run("-C", self.dir, "audit", "--json")[1])
        self.assertEqual((data["dead_pages"], data["noindex_pages"], data["canonical_pages"]), (None, None, None))
        self.assertFalse({"dead_pages", "noindex_pages", "canonical_pages"} & set(mcp.call_tool("run_site_check", {}, self.dir)))
        self.assertEqual(self.asked, [])

    def test_get_page_is_get_with_the_reply_headers(self):
        self.assertEqual(research._get_page("file:///etc/passwd"), (0, "", {}))      # the same checks as `_get`, so nothing is fetched

        class Reply:
            status, url, headers = 200, "https://lumen.example/pricing/", email.message.Message()
            __enter__ = lambda self: self
            __exit__ = lambda self, *a: False
            read = lambda self, n: b"<html><head></head></html>"[:n]
        Reply.headers["X-Robots-Tag"] = "googlebot: noindex"
        Reply.headers["X-Robots-Tag"] = "bingbot: noarchive"          # a header can come more than once
        with mock.patch.object(research, "_open", lambda req, timeout: Reply()), mock.patch.object(research, "_resolve", PUBLIC):
            status, text, headers = research._get_page(PRICING, timeout=10, limit=12)
        self.assertEqual((status, text), (200, "<html><head>"))
        self.assertEqual(headers, {"x-robots-tag": "googlebot: noindex\nbingbot: noarchive", ":url": "https://lumen.example/pricing/",
                                   ":cut": "size"})                               # only the first 12 characters were read


if __name__ == "__main__":
    unittest.main()
