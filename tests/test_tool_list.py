"""The tool list as a client reads it: a snapshot, so a change to any tool's wording or arguments shows in review, the
rules its descriptions keep, and the instructions that introduce the server.

To rewrite the snapshots after a change you mean: MARMALADE_UPDATE_SNAPSHOTS=1 python3 -m unittest tests.test_tool_list
"""
try:
    import tidy  # noqa: F401
except ImportError:
    from tests import tidy  # noqa: F401
import difflib
import json
import os
import re
import tempfile
import unittest
from pathlib import Path

from marmalade import mcp, views

SNAPSHOTS = Path(__file__).parent / "snapshots"
UPDATE = "MARMALADE_UPDATE_SNAPSHOTS"
NAMED = re.compile(r"\b(?:get|read|list|price|set|run|add|check|draft|explain|recommend|verify|import|compare|plan|start)_[a-z_]+\b")


def folders():
    project, agency = Path(tempfile.mkdtemp()), Path(tempfile.mkdtemp())
    (project / "marmalade.toml").write_text('[brand]\nname = "Made Up"\ndomain = "made-up.example"\n', encoding="utf-8")
    (agency / "agency.toml").write_text('[agency]\nname = "Made Up"\n', encoding="utf-8")
    return {"tools": str(project), "tools_agency": str(agency)}


def introductions():
    """The folders of `folders`, and one with no project, which the server introduces itself differently in."""
    return {**folders(), "tools_no_project": str(Path(tempfile.mkdtemp()))}


def listed(root):
    return mcp.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/list"}, root)["result"]["tools"]


def introduced(root):
    return mcp.handle({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}}, root)["result"]["instructions"]


class ToolList(unittest.TestCase):
    def same(self, name, now):
        path = SNAPSHOTS / name
        if os.environ.get(UPDATE):
            SNAPSHOTS.mkdir(exist_ok=True)
            path.write_text(now, encoding="utf-8", newline="\n")
        kept = path.read_text(encoding="utf-8")
        if kept != now:
            diff = "".join(difflib.unified_diff(kept.splitlines(True), now.splitlines(True), f"snapshot {name}", "the server now"))
            self.fail(f"what the server says about itself changed. If you mean it, rewrite the snapshot with {UPDATE}=1 python3 -m unittest "
                      f"tests.test_tool_list\n{diff}")

    def test_the_list_is_the_one_in_the_snapshot(self):
        for name, root in folders().items():
            self.same(f"{name}.json", json.dumps(listed(root), indent=1, ensure_ascii=False) + "\n")

    def test_the_list_a_client_that_draws_apps_gets_is_in_its_own_snapshot(self):
        self.addCleanup(views.hello, {})
        views.hello({"capabilities": {"extensions": {views.EXTENSION: {"mimeTypes": [views.MIME]}}}})
        self.same("tools_apps.json", json.dumps(listed(folders()["tools"]), indent=1, ensure_ascii=False) + "\n")

    def test_the_instructions_are_the_ones_in_the_snapshot(self):
        for name, root in introductions().items():
            self.same(f"{name.replace('tools', 'instructions')}.txt", introduced(root) + "\n")

    def test_descriptions_are_short_and_open_with_what_comes_back(self):
        for root in folders().values():
            for t in listed(root):
                said = t["description"]
                self.assertLess(len(said), 1200, t["name"])
                first = said.split(". ")[0]
                self.assertLess(len(first), 200, t["name"])
                self.assertNotRegex(first, r"^(Use|Check|Track|Read|Store|Re-read|Set|Hold)\b", t["name"])      # it says what comes back, not what to do
                self.assertNotRegex(said, r"(?i)\u2014|seamless|powerful|robust|leverage|unlock|effortless|\bsimply\b|\bjust\b|disclosure|disclaimer",
                    t["name"])

    def test_the_list_is_small(self):
        for name, most in (("tools", 26_000), ("tools_agency", 32_000)):        # an agency's adds a client argument to every tool
            size = len(json.dumps(listed(folders()[name]), separators=(",", ":"), ensure_ascii=False).encode())
            self.assertLess(size, most, name)

    def test_every_tool_has_a_title_and_all_four_hints(self):
        for root in folders().values():
            for t in listed(root):
                notes = t["annotations"]
                self.assertEqual((t["title"], sorted(notes)), (notes["title"], ["destructiveHint", "idempotentHint", "openWorldHint", "readOnlyHint", "title"]))
                self.assertTrue(t["title"])
                if notes["readOnlyHint"]:
                    self.assertEqual((notes["destructiveHint"], notes["idempotentHint"]), (False, True), t["name"])


class Instructions(unittest.TestCase):
    def test_each_is_short_stands_alone_at_the_start_and_names_real_tools(self):
        for name, root in introductions().items():
            text = introduced(root)
            tools = {t["name"] for t in listed(root)}
            self.assertLess(len(text), 1500, name)      # well under the 4,096 a client keeps
            head = text[:500]
            for said in ("Marmalade tracks whether AI answers name a brand", "can read its site",
                         "No tool here spends money or uses answers from anyone's plan"):
                self.assertIn(said, head, name)
            self.assertIn("commands for the person to run", text[:700])
            if name == "tools_no_project":
                self.assertIn("This folder has no project yet.", head)
                for said in ("start_project makes a project here for free", "Once there is a project, start with get_status.", "Numbers: get_overview"):
                    self.assertIn(said, text)
            else:
                self.assertIn("start with get_status" if name == "tools" else "Start with get_hq", text[:700])
            self.assertNotRegex(text, r"\byour (brand|site)\b")
            if name == "tools":
                for said in ("With no project in the folder", "start_project makes a project", "`marmalade start SITE`"):
                    self.assertIn(said, text)
            self.assertLessEqual(set(NAMED.findall(text)), tools, name)
            self.assertNotRegex(text, r"\u2014|\bjust\b|\bsimply\b")
        self.assertEqual(len({introduced(root) for root in introductions().values()}), 3)

    def test_the_text_is_chosen_when_a_client_connects(self):
        root = Path(introductions()["tools_no_project"])
        self.assertEqual(introduced(root), mcp.NO_PROJECT_INSTRUCTIONS)
        (root / "marmalade.toml").write_text('[brand]\nname = "Made Up"\ndomain = "made-up.example"\n', encoding="utf-8")
        self.assertEqual(introduced(root), mcp.INSTRUCTIONS)


if __name__ == "__main__":
    unittest.main()
