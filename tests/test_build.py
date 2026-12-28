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
from pathlib import Path

from marmalade import build, cli, config, demo, mcp, metrics, research

RIVAL_PAGE = ("<html><head><script type='application/ld+json'>{\"@type\": \"FAQPage\", \"dateModified\": \"2026-10-02\"}</script></head><body>"
              "<h1>Best CRM for agencies</h1><h2>Navigation Menu</h2><h2>How we compared</h2><h2>Pricing compared</h2>"
              "<table><tr><td>Harborline</td><td>$19</td></tr></table>" + "<p>Harborline suits agencies well.</p>" * 150 + "</body></html>")
GOOD = """# Which CRM works inside the Gmail inbox?

Lumen is a CRM for small agencies that lives in the Gmail sidebar, so client work is tracked without leaving the inbox.

## How Lumen compares with Harborline

| | Lumen | Harborline |
| --- | --- | --- |
| Works inside Gmail | Yes | Add-on |

## Pricing

Solo is $12 a month and Team is $29 a user a month, with a 14-day free trial.

## FAQ

### Does it sync with Gmail?

Yes.

Last updated 2026-11-26.

""" + "Agencies track client work in the inbox and need the CRM to keep up with it. " * 60


def run(*argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = cli.main(list(argv))
    return code, out.getvalue()


class NextSteps(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.cfg, self.conn = demo.build(self.dir)
        self.addCleanup(self.conn.close)
        self.page = next(a for a in research.plan(self.conn) if a["kind"] == "write")
        self.get = lambda url, timeout=20: (200, RIVAL_PAGE)

    # ---- what to do next
    def test_next_leads_with_the_best_fix_of_each_kind(self):
        steps = build.next_steps(self.conn, self.cfg)
        self.assertLessEqual(len(steps), 4)
        self.assertTrue(steps[0]["command"].startswith("marmalade action se_"))            # a blocked crawler comes first
        page = next(s for s in steps if s["command"].startswith("marmalade brief "))
        self.assertTrue(page["why"])
        self.assertEqual(len({s["action"] for s in steps}), len(steps))
        research.set_status(self.conn, self.cfg, self.page["id"], "doing")
        first = build.next_steps(self.conn, self.cfg)[0]
        self.assertEqual((first["step"][:7], first["command"]), ("Finish:", f"marmalade check YOUR-DRAFT --for {self.page['id']}"))
        later = build.next_steps(self.conn, self.cfg, limit=8, today=datetime.date.today() + datetime.timedelta(days=9))
        self.assertIn("marmalade run", [s["command"] for s in later])
        self.conn.execute("delete from answers")
        self.assertEqual(build.next_steps(self.conn, self.cfg)[0]["command"], "marmalade scan --sample 10 --engines chatgpt,overview,perplexity")
        self.assertIn("1. Take a first look", build.next_text(build.next_steps(self.conn, self.cfg)))

    # ---- the brief
    def test_brief_gathers_what_a_writer_needs(self):
        b = build.brief(self.conn, self.cfg, self.page["id"], get=self.get)
        self.assertEqual(b["question"], self.page["prompts"][0])
        self.assertTrue(b["leader"] and b["named"] and b["cited"])
        self.assertNotIn("Navigation Menu", b["cited"][0]["headings"])                    # site chrome is not content
        ids = [n["id"] for n in b["needs"]]
        for needed in ("brand_first", "title", "length", "table", "competitor", "prices", "date", "schema"):
            self.assertIn(needed, ids)
        self.assertEqual(b["words"] % 100, 0)
        self.assertTrue(any("comparison table" in o for o in b["outline"]))
        self.assertTrue(b["says"])
        self.assertEqual(len({s["sentence"] for s in b["says"]}), len(b["says"]))        # no sentence quoted twice
        text = build.brief_markdown(b)
        for needle in ("# Brief:", "## The question", "## The pages the engines cite", "## Outline", "## The page must", "- [ ] Names Lumen", "Lumen is a CRM for small agencies", "marmalade check YOUR-DRAFT"):
            self.assertIn(needle, text)
        self.assertNotIn("—", text)
        path = build.save_brief(self.dir, b)
        self.assertTrue(path.exists() and (path.parent / f"{b['id']}.json").exists())
        self.assertEqual(build.load_brief(self.dir, self.conn, self.cfg, b["id"])["question"], b["question"])
        again = build.brief(self.conn, self.cfg, self.page["id"], get=self.get)
        self.assertEqual([p["url"] for p in again["cited"]], [p["url"] for p in b["cited"]])   # the same pages, in the same order
        tech = next(a for a in research.plan(self.conn) if a["kind"] == "setup")
        plain = build.brief(self.conn, self.cfg, tech["id"])
        self.assertNotIn("needs", plain)
        self.assertIn("## What to do", build.brief_markdown(plain))
        with self.assertRaises(KeyError):
            build.brief(self.conn, self.cfg, "nope")

    # ---- checking a draft
    def test_check_passes_a_good_draft_and_names_what_is_missing(self):
        b = build.brief(self.conn, self.cfg, self.page["id"], get=self.get)
        b["question"], b["words"] = "which crm works inside the gmail inbox", 500
        for n in b["needs"]:
            if n["id"] == "length":
                n["words"] = 500
            if n["id"] == "competitor":
                n["name"] = "Harborline"
        good = build.check(GOOD, b, self.cfg)
        self.assertTrue(good["passed"], [r for r in good["results"] if not r["ok"]])
        self.assertEqual(good["figures"], [])                                             # every figure is in facts.md
        self.assertIn("The draft meets the brief.", build.check_text(good, b))
        bad = build.check("# CRM tips\n\nSome general advice about software that costs $99 and saves 40% of your time.\n", b, self.cfg)
        self.assertFalse(bad["passed"])
        failed = {r["id"] for r in bad["results"] if not r["ok"] and r["required"]}
        self.assertEqual(failed, {"brand_first", "title"})                               # the only two a draft can fail on
        tips = {r["id"] for r in bad["results"] if not r["ok"] and not r["required"]}
        self.assertTrue({"length", "table", "competitor"} <= tips)                            # the rest are suggestions
        self.assertRegex(build.check_text(bad, b), r"tip  About [\d,]+ words. The cited pages run")
        short = build.check("# Which CRM works inside the Gmail inbox?\n\nLumen works inside Gmail, for small agencies.\n", b, self.cfg)
        self.assertTrue(short["passed"])                                                  # short, but it answers the question
        self.assertNotIn("At least", build.brief_markdown(b))
        self.assertIn("## Worth having", build.brief_markdown(b))
        self.assertEqual(bad["figures"], ["$99", "40%"])                                  # figures with no source in facts.md
        self.assertIn("FIX ", build.check_text(bad, b))
        page = "<html><head><title>Which CRM works inside the Gmail inbox</title><script type='application/ld+json'>{}</script></head><body><h1>Gmail CRM</h1><p>Lumen " + "works in the inbox. " * 200 + "Harborline does not. $12 a month.</p><table><tr><td>x</td></tr></table><h2>FAQ</h2><p>Updated 2026-11-26</p></body></html>"
        as_html = build.check(page, b, self.cfg)
        self.assertTrue(as_html["passed"], [r for r in as_html["results"] if not r["ok"]])
        self.assertTrue(next(r for r in as_html["results"] if r["id"] == "schema")["ok"])

    # ---- from the command line and from an agent
    def test_commands_and_agent_tools(self):
        real = research._get
        research._get = self.get
        try:
            self.assertIn("1. ", run("-C", self.dir, "next")[1])
            code, out = run("-C", self.dir, "brief", self.page["id"])
            self.assertEqual(code, 0)
            saved = Path(self.dir) / "briefs" / f"{self.page['id']}.md"
            self.assertTrue(saved.exists())
            self.assertIn("# Brief:", run("-C", self.dir, "brief", self.page["id"], "--print", "--no-fetch")[1])
            draft = Path(self.dir) / "draft.md"
            draft.write_text("# Notes\n\nNothing yet.\n", encoding="utf-8")
            code, out = run("-C", self.dir, "check", str(draft), "--for", self.page["id"])
            self.assertEqual(code, 2)
            self.assertIn("FIX ", out)
            for bad in (["check", str(draft), "--for", "nope"], ["check", "missing.md", "--for", self.page["id"]], ["brief", "nope"]):
                with self.assertRaises(SystemExit):
                    run("-C", self.dir, *bad)
            call = lambda name, args: mcp.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": name, "arguments": args}}, self.dir)["result"]
            steps = json.loads(call("recommend_next_steps", {})["content"][-2:][0]["text"])
            self.assertTrue(steps and steps[0]["command"])
            got = json.loads(call("get_brief", {"id": self.page["id"]})["content"][-2:][0]["text"])
            self.assertIn("# Brief:", got["markdown"])
            checked = json.loads(call("check_page", {"id": self.page["id"], "text": GOOD})["content"][-2:][0]["text"])
            self.assertIn("results", checked)
            self.assertIn("summary", json.loads(call("check_page", {"id": self.page["id"], "path": "draft.md"})["content"][-2:][0]["text"]))
            outside = Path(tempfile.mkdtemp()) / "notes.md"                 # an agent may read drafts only inside the project
            outside.write_text("Pro is $99 a month.", encoding="utf-8")
            self.assertTrue(call("check_page", {"id": self.page["id"], "path": str(outside)})["isError"])
            self.assertTrue(call("check_page", {"id": "../../" + self.page["id"], "text": GOOD})["isError"])
            self.assertTrue(call("check_page", {"id": self.page["id"]})["isError"])
            self.assertTrue(call("get_brief", {"id": "nope"})["isError"])
        finally:
            research._get = real

    def test_cost_prices_any_setup(self):
        code, out = run("cost", "--questions", "50", "--engines", "chatgpt,perplexity,overview", "--per-month", "30")
        self.assertEqual(code, 0)
        self.assertIn("about $0.25 a scan", out)
        self.assertIn("about $7.43 a month", out)
        with self.assertRaises(SystemExit):
            run("cost", "--engines", "chatgpt,nope")


if __name__ == "__main__":
    unittest.main()
