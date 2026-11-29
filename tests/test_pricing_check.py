"""The price check: the prices in facts.md, looked for on your pricing page the way a crawler that runs no JavaScript
reads it. A page that shows them passes; a page that shows them only through JavaScript goes on the plan. With no
prices in facts.md, or no pricing page, there is nothing to check. Built from the demo project (facts.md gives $12 and
$29), with a stand-in for the web. No network, no spend."""
try:
    import tidy  # noqa: F401  (the run's temporary folders are removed when it ends)
except ImportError:                     # run as tests.test_x from the top folder
    from tests import tidy  # noqa: F401
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from marmalade import cli, config, demo, mcp, metrics, report, research

PRICING = "https://lumen.example/pricing"        # cited by the demo's answers, and the site's /pricing too


def page(body):
    return f"<html><head><title>Pricing - Lumen</title></head><body><main>{body}</main></body></html>"


def run(*argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = cli.main(list(argv))
    return code, out.getvalue()


class PricingCheck(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.cfg, self.conn = demo.build(self.dir)
        self.addCleanup(self.conn.close)
        self.asked = []

    def web(self, pages):
        """A stand-in for the web: each address answers (status, page); one not listed answers 404. Every address asked for is kept."""
        def get(url, timeout=20, **kw):
            self.asked.append(url)
            return pages.get(url, (404, ""))
        return get

    def row(self):
        return config.rows(self.conn, "select ok, detail from site where key = 'pricing'")

    def stand_in(self, pages, reached=True):
        """The site audit and `_get` replaced, as in a project audit that reached the site unless `reached` is false."""
        res = research.Audit({"llms_txt": (False, "not found")})
        if reached:
            res.found = {"urls": [], "pages": []}
        for name, value in (("audit_site", lambda domain: res), ("_get", self.web(pages)),
                            ("_resolve", lambda host, port, **kw: [(2, 1, 6, "", ("93.184.215.14", port))])):
            patch = mock.patch.object(research, name, value)
            patch.start()
            self.addCleanup(patch.stop)

    def test_prices_in_the_html_pass(self):
        shown = page("<h2>Solo</h2><p><span>$</span> <b>12</b> a month</p><h2>Team</h2><p>$29.00 a user a month</p>")
        got = research.check_pricing(self.conn, self.cfg, get=self.web({PRICING: (200, shown)}))
        self.assertEqual(got, (True, "2 of the 2 prices in facts.md appear on lumen.example/pricing without JavaScript"))
        self.assertEqual(self.row(), [{"ok": 1, "detail": got[1]}])
        self.assertNotIn(research._aid("setup", "pricing"), {a["id"] for a in research.find(self.conn, self.cfg)})
        one = research.check_pricing(self.conn, self.cfg, get=self.web({PRICING: (200, page("<p>Team: 29 USD a user a month</p>"))}))
        self.assertEqual(one, (True, "1 of the 2 prices in facts.md appears on lumen.example/pricing without JavaScript"))

    def test_prices_that_need_javascript_fail_and_go_on_the_plan(self):
        shell = page('<div id="plans"></div><script>render({"Solo": "$12", "Team": "$29"})</script><noscript>Turn on JavaScript.</noscript>')
        got = research.check_pricing(self.conn, self.cfg, get=self.web({PRICING: (200, shell)}))
        self.assertEqual(got, (False, "none of the prices in facts.md ($12, $29) appear on lumen.example/pricing without JavaScript"))
        self.assertEqual(self.row(), [{"ok": 0, "detail": got[1]}])
        fix = next(a for a in research.find(self.conn, self.cfg) if a["id"] == research._aid("setup", "pricing"))
        self.assertEqual((fix["kind"], fix["title"], fix["score"], fix["prompts"]), ("setup", "Show your prices without JavaScript", 60.0, []))
        self.assertEqual(fix["why"], f"Crawlers that skip JavaScript, and the AI engines that quote them, see no price: {got[1]}.")
        for words in (f"The site audit found that {got[1]}.", "each plan's name and price in the HTML the server sends", "exactly as facts.md gives them", "Show the diff."):
            self.assertIn(words, fix["handoff"])
        changed = research.check_pricing(self.conn, self.cfg, get=self.web({PRICING: (200, page("<p>Solo $15</p><p>Team $35</p>"))}))
        self.assertFalse(changed[0])                                            # other prices than facts.md are no match
        site = config.rows(self.conn, "select * from site order by ok, key")
        self.assertIn("Prices without JavaScript", report.render(metrics.compute(self.conn, self.cfg, 30), research.plan(self.conn), site))

    def test_the_prices_it_reads(self):
        self.assertEqual(list(research._prices("Solo $12, Pro $12.00, Team $ 29.50, €29, £9, 49 USD, 1,200 EUR, free at $0")),
                         [("$", "12"), ("$", "29.5"), ("€", "29"), ("£", "9"), ("$", "49"), ("€", "1200")])
        self.assertEqual(research._prices("Solo $12, then 29 USD")[("$", "12")], "$12")    # as written, for the detail

    def test_prices_written_with_the_sign_after_or_the_code_first_are_read_too(self):
        self.assertEqual(list(research._prices("Team 29 \u20ac, Pro 49,99\u20ac, Max USD 99, also 12 $")),
                         [("\u20ac", "29"), ("\u20ac", "49.99"), ("$", "99"), ("$", "12")])

    def test_an_old_result_goes_when_there_is_nothing_left_to_check_but_stays_through_an_outage(self):
        research.save_audit(self.conn, {"pricing": (False, "an old result")})
        self.assertIsNone(research.check_pricing(self.conn, self.cfg, get=self.web({PRICING: (503, "")})))
        self.assertEqual(len(self.row()), 1)                                  # a server error is not an answer: keep it
        self.assertIsNone(research.check_pricing(self.conn, self.cfg, get=self.web({PRICING: (404, "")})))
        self.assertEqual(self.row(), [])                                      # the site says it has no pricing page
        research.save_audit(self.conn, {"pricing": (False, "an old result")})
        (Path(self.dir) / "facts.md").write_text("# Facts\n\n- Ask us for a quote.\n", encoding="utf-8")
        self.assertIsNone(research.check_pricing(self.conn, self.cfg, get=self.web({})))
        self.assertEqual(self.row(), [])                                      # no prices in facts.md: nothing to check

    def test_no_prices_in_facts_md_or_no_facts_md_is_no_check(self):
        facts = Path(self.dir) / "facts.md"
        anyway = self.web({PRICING: (200, page("<p>$12</p>"))})
        for text in ("# Facts about Lumen\n\n- Lumen is a CRM for small agencies.\n- Ask us for a quote.\n", config.FACTS_TEMPLATE):
            facts.write_text(text, encoding="utf-8")
            self.assertIsNone(research.check_pricing(self.conn, self.cfg, get=anyway))
        facts.unlink()
        self.assertIsNone(research.check_pricing(self.conn, self.cfg, get=anyway))
        self.assertEqual((self.asked, self.row()), ([], []))

    def test_no_pricing_page_that_answers_is_no_check(self):
        self.assertIsNone(research.check_pricing(self.conn, self.cfg, get=self.web({PRICING: (503, "")})))
        self.assertEqual(self.asked, [PRICING])                                 # the cited /pricing is the site's /pricing: asked once
        self.assertEqual(self.row(), [])

    def test_the_pricing_page_is_found_by_its_path(self):
        self.conn.execute("update answers set urls = '[]'")                    # no cited page of yours: the sitemap decides
        config.set_meta(self.conn, "sitemap", {"checked": "2026-11-20", "urls": ["https://lumen.example/", "https://lumen.example/blog/how-agencies-choose-plans",
                                                                                "https://lumen.example/plans/"]})
        self.conn.commit()
        self.assertIsNone(research.check_pricing(self.conn, self.cfg, get=self.web({})))
        self.assertEqual(self.asked, ["https://lumen.example/plans/", PRICING])  # the shortest path with "plans", then the site's /pricing
        self.asked.clear()
        config.set_meta(self.conn, "sitemap", {"checked": "2026-11-20", "urls": ["https://lumen.example/pricing/enterprise", "https://lumen.example/pricing/",
                                                                                "https://lumen.example/plans/"]})
        self.conn.commit()
        got = research.check_pricing(self.conn, self.cfg, get=self.web({"https://lumen.example/pricing/": (200, page("<p>Solo $12</p>"))}))
        self.assertEqual((got[0], self.asked), (True, ["https://lumen.example/pricing/"]))    # the path /pricing comes first

    def test_the_audit_runs_it_in_a_project_even_before_the_first_answer(self):
        self.conn.execute("delete from answers")
        self.conn.commit()
        self.stand_in({PRICING: (200, page("<p>Solo $12 a month</p>"))})
        detail = "1 of the 2 prices in facts.md appears on lumen.example/pricing without JavaScript"
        code, out = run("-C", self.dir, "audit")
        self.assertEqual(code, 0)
        self.assertRegex(out, r"ok    prices without JavaScript\s+" + detail)
        self.assertEqual(json.loads(run("-C", self.dir, "audit", "--json")[1])["checks"]["pricing"], {"ok": True, "detail": detail})
        self.assertEqual(mcp.call_tool("run_site_check", {}, self.dir)["pricing"], {"ok": True, "detail": detail})
        self.conn.execute("delete from site")                                  # stale: `run` and `start` audit again, and check the prices too
        self.conn.commit()
        with contextlib.redirect_stdout(io.StringIO()):
            cli._audit_if_stale(self.cfg, self.conn)
        self.assertEqual(self.row(), [{"ok": 1, "detail": detail}])

    def test_no_check_when_the_audit_did_not_reach_the_site(self):
        self.stand_in({PRICING: (200, page("<p>Solo $12 a month</p>"))}, reached=False)
        self.assertNotIn("pricing", json.loads(run("-C", self.dir, "audit", "--json")[1])["checks"])
        self.assertNotIn("pricing", mcp.call_tool("run_site_check", {}, self.dir))
        self.assertEqual((self.asked, self.row()), ([], []))


if __name__ == "__main__":
    unittest.main()
