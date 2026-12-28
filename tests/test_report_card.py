"""`marmalade report --json` and the MCP tool get_report: the report as one page plus a card an agent can show beside it."""
try:
    import tidy  # noqa: F401  (the run's temporary folders are removed when it ends)
except ImportError:
    from tests import tidy  # noqa: F401
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from marmalade import cli, mcp


def run(*argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = cli.main(list(argv))
    return code, out.getvalue(), err.getvalue()


class ReportCard(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.assertEqual(run("-C", self.dir, "demo")[0], 0)
        self.project = next(Path(self.dir).glob("marmalade-demo")).as_posix()

    def test_report_json_prints_the_card_and_nothing_else(self):
        code, out, err = run("-C", self.project, "report", "--json", "--md")
        self.assertEqual(code, 0)
        card = json.loads(out)                                  # stdout is the card alone
        self.assertIn("marmalade-report.md", err)                # the read-out moved aside
        page = Path(card["report"])
        self.assertTrue(page.is_file() and page.name == "marmalade-report.html")
        self.assertEqual(card["bytes"], page.stat().st_size)
        self.assertIn("artifact", card["how_to_show"])
        self.assertTrue(card["headline"].startswith("AI named"))
        self.assertEqual(len(card["lines"]), 6)
        self.assertTrue(card["board"] and card["me"]["answers"] == card["answers"] > 0)
        self.assertTrue(card["next"] and all({"command", "step", "why"} <= set(step) for step in card["next"]))
        self.assertIn("stability", card)
        plain = run("-C", self.project, "report")
        self.assertEqual(plain[0], 0)
        self.assertIn("visibility", plain[1])

    def test_get_report_hands_the_agent_the_page_and_the_card(self):
        def call(args):
            reply = mcp.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "get_report", "arguments": args}}, self.project)
            self.assertFalse(reply["result"]["isError"], reply)
            return json.loads(reply["result"]["content"][-2:][0]["text"])
        full = call({})                                 # the page stays in its file, asked for or not
        self.assertNotIn("html", full)
        self.assertTrue(Path(full["report"]).read_text(encoding="utf-8").startswith("<!doctype html"))
        self.assertIn(full["report"], call({"html": True})["page_not_sent"])
        self.assertEqual(full["days"], 30)
        self.assertIn("show", mcp.TOOLS["get_report"][0])
        card = call({"days": 7})
        self.assertNotIn("html", card)
        self.assertEqual(card["days"], 7)
        self.assertTrue(card["headline"].startswith("AI named") and card["answers"] < full["answers"])   # a shorter period


if __name__ == "__main__":
    unittest.main()
