"""What an agent sees: MCP prompts and resources, stable alert codes, and `marmalade schema`."""
try:
    import tidy  # noqa: F401
except ImportError:
    from tests import tidy  # noqa: F401
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from marmalade import cli, demo, mcp, metrics
from marmalade.agency import demo as agency_demo

ROOT = Path(__file__).resolve().parent.parent


def rpc(root, method, **params):
    return mcp.handle({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}, str(root))


class Prompts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base = Path(tempfile.mkdtemp())
        cls.project, conn = demo.build(base / "brand")
        conn.close()
        cls.project = cls.project.root
        cls.agency = base / "agency"
        agency_demo.build(cls.agency)

    def test_the_package_prompts_are_the_plugin_commands(self):
        mine = {p.name: p.read_text(encoding="utf-8") for p in (ROOT / "marmalade" / "prompts").glob("*.md")}
        theirs = {p.name: p.read_text(encoding="utf-8") for p in (ROOT / "plugin" / "commands").glob("*.md")}
        self.assertEqual(mine, theirs)
        self.assertEqual(set(n.removesuffix(".md") for n in mine), set(mcp.PROJECT_PROMPTS) | set(mcp.AGENCY_PROMPTS))

    def test_initialize_says_prompts_and_resources(self):
        caps = rpc(self.project, "initialize")["result"]["capabilities"]
        self.assertEqual(set(caps), {"tools", "prompts", "resources"})

    def test_a_project_gets_its_prompts_and_an_agency_its_own(self):
        names = lambda root: [p["name"] for p in rpc(root, "prompts/list")["result"]["prompts"]]
        self.assertEqual(names(self.project), list(mcp.PROJECT_PROMPTS))
        self.assertEqual(names(self.agency), list(mcp.AGENCY_PROMPTS))
        got = rpc(self.agency, "prompts/get", name="pitch", arguments={"arguments": "acme.example --vs bolt.example"})["result"]
        text = got["messages"][0]["content"]["text"]
        self.assertIn("marmalade agency pitch acme.example --vs bolt.example --no-input", text)
        self.assertNotIn("$ARGUMENTS", text)
        self.assertFalse(text.startswith("---"))
        err = rpc(self.project, "prompts/get", name="monday")
        self.assertIn("prompts/list", err["error"]["message"])

    def test_resources_read_what_the_folder_holds(self):
        listed = {r["uri"]: r for r in rpc(self.project, "resources/list")["result"]["resources"]}
        self.assertEqual(set(listed), set(mcp.PROJECT_RESOURCES))
        for uri, r in listed.items():
            content = rpc(self.project, "resources/read", uri=uri)["result"]["contents"][0]
            self.assertEqual(content["mimeType"], r["mimeType"])
            self.assertTrue(content["text"], uri)
            if r["mimeType"] == "application/json":
                json.loads(content["text"])
        hq = rpc(self.agency, "resources/read", uri="marmalade://agency/hq")["result"]["contents"][0]["text"]
        self.assertEqual(json.loads(hq)["totals"]["active"], 7)
        self.assertIn("error", rpc(self.agency, "resources/read", uri="marmalade://project/plan"))
        self.assertIn("error", rpc(self.project, "resources/read", uri="file:///etc/passwd"))


class AlertCodes(unittest.TestCase):
    def test_each_kind_of_alert_has_a_stable_code(self):
        cases = {'Lost "best crm" on 4 engines since 3 December.': "question_lost",
                 "Visibility fell from 40% to 20% between the last two scans, more than the normal swing between scans.": "visibility_fell",
                 "Favourable mentions fell from 70% to 40% of graded mentions against the period before, more than the normal swing.": "tone_fell",
                 "3 answers in the latest scan say something about Lumen that contradicts facts.md.": "wrong_fact",
                 "ChatGPT failed on 5 of 10 questions in the latest scan.": "engine_failing",
                 "Something new.": "other"}
        for text, code in cases.items():
            self.assertEqual(metrics.alert_code(text), code, text)

    def test_the_codes_reach_the_json(self):
        cfg, conn = demo.build(Path(tempfile.mkdtemp()) / "p")
        try:
            m = metrics.compute(conn, cfg, 30)
            self.assertEqual([a["text"] for a in m["alert_items"]], m["alerts"])
            changes = mcp.call_tool("get_changes", {}, str(cfg.root))
            self.assertIn("alert_items", changes)
        finally:
            conn.close()


class Schema(unittest.TestCase):
    def test_every_command_is_described_and_the_paid_ones_say_so(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(cli.main(["schema"]), 0)
        d = json.loads(out.getvalue())
        self.assertEqual(d["schema_version"], cli.SCHEMA_VERSION)
        names = [c["name"] for c in d["commands"]]
        self.assertEqual(names, [n for _, cmds in cli.COMMANDS for n, _, _ in cmds])
        self.assertTrue(set(cli.SPENDS) <= set(names))
        by = {c["name"]: c for c in d["commands"]}
        self.assertTrue(by["scan"]["spends"])
        self.assertIsNone(by["report"]["spends"])
        self.assertTrue(by["status"]["json"])
        self.assertTrue(by["start"]["no_input"])
        self.assertIn("get_hq", d["mcp"]["agency"]["tools"])
        self.assertIn("marmalade://project/plan", d["mcp"]["project"]["resources"])
        self.assertEqual(d["alert_codes"], [c for _, c in metrics.ALERT_CODES])

    def test_one_command_and_an_unknown_one(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            cli.main(["schema", "scan"])
        self.assertEqual([c["name"] for c in json.loads(out.getvalue())["commands"]], ["scan"])
        with self.assertRaises(SystemExit):
            cli.main(["schema", "nope"])


if __name__ == "__main__":
    unittest.main()
