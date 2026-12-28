"""Pages of yours that AI answers cite but that now return 404 or 410: the site audit finds them, says so in one line,
and the plan says to bring each one back. Built from the demo project, with a stand-in for the web. No network, no spend."""
try:
    import tidy  # noqa: F401  (the run's temporary folders are removed when it ends)
except ImportError:                     # run as tests.test_x from the top folder
    from tests import tidy  # noqa: F401
import contextlib
import datetime
import io
import json
import tempfile
import unittest
from unittest import mock

from marmalade import build, cli, config, demo, mcp, metrics, research, score

PRICING, AGENCIES, API = "https://lumen.example/pricing", "https://lumen.example/agencies", "https://lumen.example/docs/api"   # the demo's own cited pages


def run(*argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = cli.main(list(argv))
    return code, out.getvalue()


class DeadPages(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.cfg, self.conn = demo.build(self.dir)
        self.addCleanup(self.conn.close)
        self.asked, self.waits = [], []

    def web(self, statuses):
        """A stand-in for the web: each address answers with its status (200 when not listed). Every address asked for is kept."""
        def get(url, timeout=20, **kw):
            self.asked.append(url)
            self.waits.append(timeout)
            return statuses.get(url, 200), ""
        return get

    def cites(self, url):
        return sum(url in a["urls"] for a in metrics.window(self.conn, 30))

    def stand_in(self, statuses, reached=True):
        """The site audit and the web replaced: the audit answers at once, and reached the site unless `reached` is false."""
        res = research.Audit({"llms_txt": (False, "not found")})
        if reached:
            res.found = {"urls": [], "pages": []}
        for name, value in (("audit_site", lambda domain: res), ("_get", self.web(statuses)),
                            ("_resolve", lambda host, port, **kw: [(2, 1, 6, "", ("93.184.215.14", port))])):
            patch = mock.patch.object(research, name, value)
            patch.start()
            self.addCleanup(patch.stop)

    def test_only_the_page_that_returns_404_is_stored_and_put_on_the_plan(self):
        self.assertIn(research._aid("fix", PRICING), {a["id"] for a in research.find(self.conn, self.cfg)})   # before: "say who you are"
        dead = research.check_cited(self.conn, self.cfg, get=self.web({PRICING: 404, AGENCIES: 200}))
        n = self.cites(PRICING)
        self.assertEqual(dead, [{"url": PRICING, "status": 404, "answers": n}])
        self.assertEqual(config.get_meta(self.conn, "cited_check"), {"checked": datetime.date.today().isoformat(), "dead": dead, "noindex": [], "canonical": []})
        found = research.find(self.conn, self.cfg)
        back = [a for a in found if a["title"].startswith("Bring back")]
        self.assertEqual(len(back), 1)
        fix = back[0]
        self.assertEqual((fix["id"], fix["kind"], fix["target"], fix["prompts"]), (research._aid("fix", "dead|" + PRICING), "fix", PRICING, []))
        self.assertEqual(fix["title"], "Bring back lumen.example/pricing")
        self.assertEqual(fix["why"], f"{n} answers cite this page, and it now returns 404 (not found).")
        self.assertAlmostEqual(fix["score"], round(2.0 * 100.0 * n / len(metrics.scored(metrics.window(self.conn, 30), self.cfg)), 2), places=2)
        for words in ("Restore the page at that address", "redirect it (301) to the page that now covers the same thing", "run `marmalade audit` again"):
            self.assertIn(words, fix["handoff"])
        self.assertEqual((fix["evidence"]["status"], len(fix["evidence"]["answers"])), (404, 12))
        self.assertNotIn(research._aid("fix", PRICING), {a["id"] for a in found})     # a missing page is brought back, not edited
        self.assertIn(research._aid("fix", AGENCIES), {a["id"] for a in found})       # the page that answers keeps its edit
        research.write_plan(self.conn, self.cfg)
        self.assertNotIn("question", build.brief(self.conn, self.cfg, fix["id"], fetch=False))   # no page brief: the instructions are the work

    def test_next_sends_a_started_dead_page_to_shipped_not_to_a_draft_check(self):
        research.check_cited(self.conn, self.cfg, get=self.web({PRICING: 404}))
        research.write_plan(self.conn, self.cfg)
        aid = research._aid("fix", "dead|" + PRICING)
        research.set_status(self.conn, self.cfg, aid, "doing")
        step = next(s for s in build.next_steps(self.conn, self.cfg) if s["action"] == aid)
        self.assertEqual(step["command"], f"marmalade action {aid} --status shipped")     # no draft to check, and its page is cited already

    def test_only_404_and_410_count_as_dead(self):
        for status in (200, 301, 403, 500, 503, 0):
            self.assertEqual(research.check_cited(self.conn, self.cfg, get=self.web({PRICING: status, AGENCIES: status, API: status})), [], status)
        self.assertEqual(config.get_meta(self.conn, "cited_check")["dead"], [])
        self.assertFalse([a for a in research.find(self.conn, self.cfg) if a["title"].startswith("Bring back")])
        dead = research.check_cited(self.conn, self.cfg, get=self.web({PRICING: 500, API: 410}))
        self.assertEqual([(d["url"], d["status"]) for d in dead], [(API, 410)])
        self.assertIn("it now returns 410 (gone).", next(a for a in research.find(self.conn, self.cfg) if a["title"].startswith("Bring back"))["why"])

    def test_pages_on_other_sites_are_never_fetched_and_the_most_cited_come_first(self):
        research.check_cited(self.conn, self.cfg, get=self.web({}))
        self.assertEqual(sorted(self.asked), sorted([PRICING, AGENCIES, API]))
        other = {u for a in metrics.window(self.conn, 30) for u in a["urls"] if score.kind_of(u, self.cfg) != "own"}
        self.assertTrue(other)                                                         # the answers cite plenty of other sites
        self.assertFalse(other & set(self.asked))
        self.asked.clear()
        research.check_cited(self.conn, self.cfg, get=self.web({}), cap=1)
        self.assertEqual(self.asked, [max((PRICING, AGENCIES, API), key=self.cites)])

    def test_the_audit_runs_the_check_and_says_what_it_found_in_one_line(self):
        self.stand_in({PRICING: 404, API: 410})
        code, out = run("-C", self.dir, "audit")
        self.assertEqual(code, 0)
        self.assertTrue(out.rstrip().endswith("\n2 pages that AI answers cite now return 404 or 410: "
                                              f"{PRICING} (404), {API} (410)."))
        self.assertTrue(self.waits and max(self.waits) <= 10)                          # a short wait for each page
        data = json.loads(run("-C", self.dir, "audit", "--json")[1])
        self.assertEqual([(d["url"], d["status"]) for d in data["dead_pages"]], [(PRICING, 404), (API, 410)])
        tool = mcp.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "run_site_check", "arguments": {}}}, self.dir)
        checks = json.loads(tool["result"]["content"][-2:][0]["text"])
        self.assertEqual(checks["llms_txt"], {"ok": False, "detail": "not found"})
        self.assertEqual([d["url"] for d in checks["dead_pages"]], [PRICING, API])
        self.conn.execute("delete from site")                                          # stale: `run` and `start` audit again
        self.conn.commit()
        with contextlib.redirect_stdout(io.StringIO()) as shown:
            cli._audit_if_stale(self.cfg, self.conn)
        self.assertIn(f"now return 404 or 410: {PRICING} (404), {API} (410).", shown.getvalue())
        self.assertEqual(cli._dead_text([{"url": PRICING, "status": 404, "answers": 3}]), f"1 page that AI answers cite now returns 404: {PRICING}.")
        self.assertEqual(cli._dead_text([]), "")

    def test_no_check_when_the_audit_did_not_reach_the_site_or_there_is_no_project(self):
        research.check_cited(self.conn, self.cfg, get=self.web({PRICING: 404}))
        self.asked.clear()
        self.stand_in({}, reached=False)                                               # down, or it turned the audit away
        out = run("-C", self.dir, "audit")[1]
        self.assertNotIn("AI answers cite", out)
        self.assertIsNone(json.loads(run("-C", self.dir, "audit", "--json")[1])["dead_pages"])
        self.assertNotIn("dead_pages", mcp.call_tool("run_site_check", {}, self.dir))
        self.assertEqual(self.asked, [])
        self.assertEqual([d["url"] for d in config.get_meta(self.conn, "cited_check")["dead"]], [PRICING])   # the last result stands
        bare = tempfile.mkdtemp()
        code, out = run("-C", bare, "audit", "lumen.example")                         # no project: the audit as it always was
        self.assertEqual(code, 0)
        self.assertIn("Step 2 of 3", out)
        self.assertNotIn("AI answers cite", out)
        self.assertEqual(self.asked, [])

    def test_no_check_in_a_project_with_no_answers(self):
        self.conn.execute("delete from answers")
        self.conn.commit()
        self.stand_in({PRICING: 404})
        out = run("-C", self.dir, "audit")[1]
        self.assertNotIn("AI answers cite", out)
        self.assertEqual(self.asked, [PRICING])                                       # the price check alone: it needs facts.md, not answers
        self.assertIsNone(config.get_meta(self.conn, "cited_check"))


if __name__ == "__main__":
    unittest.main()
