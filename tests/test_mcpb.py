"""The desktop bundle: its manifest fits the format's schema, it holds the package and nothing else, two builds are the same
bytes, and the server starts from the unpacked bundle with nothing else on the path."""
try:
    import tidy  # noqa: F401
except ImportError:
    from tests import tidy  # noqa: F401
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import tomllib
import unittest
import zipfile
from pathlib import Path
from unittest import mock

import marmalade

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("mcpb_script", ROOT / "scripts" / "mcpb.py")
mcpb = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mcpb)

# schemas/mcpb-manifest-v0.4.schema.json of github.com/modelcontextprotocol/mcpb as read on 27 December 2026, cut to the fields
# Marmalade writes. Any other key fails, as additionalProperties: false does there.
STR = {"type": str}
STRINGS = {"type": list, "items": STR}
SCHEMA = {"type": dict, "required": ["name", "version", "description", "author", "server"], "keys": {
    "manifest_version": {"type": str, "enum": ["0.4"]}, "name": STR, "display_name": STR, "version": STR, "description": STR,
    "long_description": STR, "homepage": STR, "documentation": STR, "support": STR, "license": STR, "keywords": STRINGS,
    "author": {"type": dict, "required": ["name"], "keys": {"name": STR, "email": STR, "url": STR}},
    "repository": {"type": dict, "required": ["type", "url"], "keys": {"type": STR, "url": STR}},
    "server": {"type": dict, "required": ["type", "entry_point", "mcp_config"], "keys": {
        "type": {"type": str, "enum": ["python", "node", "binary", "uv"]}, "entry_point": STR,
        "mcp_config": {"type": dict, "required": ["command"], "keys": {"command": STR, "args": STRINGS}}}},
    "tools": {"type": list, "items": {"type": dict, "required": ["name"], "keys": {"name": STR, "description": STR}}},
    "tools_generated": {"type": bool}, "prompts_generated": {"type": bool},
    "compatibility": {"type": dict, "required": [], "keys": {
        "platforms": {"type": list, "items": {"type": str, "enum": ["darwin", "win32", "linux"]}},
        "runtimes": {"type": dict, "required": [], "keys": {"python": STR, "node": STR}}}},
    "user_config": {"type": dict, "required": [], "values": {"type": dict, "required": ["type", "title", "description"], "keys": {
        "type": {"type": str, "enum": ["string", "number", "boolean", "directory", "file"]}, "title": STR, "description": STR,
        "required": {"type": bool}}}}}}


def misfits(value, rule, at="manifest"):
    if not isinstance(value, rule["type"]):
        return [f"{at} is not {rule['type'].__name__}"]
    out = [f"{at} is not one of {rule['enum']}"] if "enum" in rule and value not in rule["enum"] else []
    if "items" in rule:
        out += [m for i, v in enumerate(value) for m in misfits(v, rule["items"], f"{at}[{i}]")]
    if rule["type"] is dict:
        out += [f"{at}.{k} is required" for k in rule["required"] if k not in value]
        for key, v in value.items():
            sub = rule.get("values") or rule["keys"].get(key)
            out += misfits(v, sub, f"{at}.{key}") if sub else [f"{at}.{key} is not in the schema"]
    return out


class Bundle(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.tmp = Path(tmp.name).resolve()
        cls.path = mcpb.build(cls.tmp / "a.mcpb")
        cls.unpacked = cls.tmp / "unpacked"
        with zipfile.ZipFile(cls.path) as z:
            cls.infos = z.infolist()
            z.extractall(cls.unpacked)
        cls.manifest = json.loads((cls.unpacked / "manifest.json").read_text(encoding="utf-8"))

    def test_manifest_fits_the_schema(self):
        self.assertEqual(misfits(self.manifest, SCHEMA), [])
        self.assertEqual((self.manifest["manifest_version"], self.manifest["server"]["type"]), ("0.4", "uv"))
        self.assertEqual(self.manifest["version"], marmalade.__version__)
        setting = self.manifest["user_config"]["project_folder"]
        # not required: the app leaves a bundle switched off after the install while a required setting is empty, and does not ask for it
        self.assertEqual((setting["type"], setting["required"]), ("directory", False))
        self.assertNotIn("default", setting)        # the app hands a default over as written, ${HOME} and all; the server picks the folder
        self.assertTrue((self.unpacked / self.manifest["server"]["entry_point"]).is_file())

    def test_tools_come_from_the_server(self):
        self.assertEqual([t["name"] for t in self.manifest["tools"]], list(mcpb.mcp.TOOLS))
        for tool in self.manifest["tools"]:
            self.assertEqual(tool["description"].count("("), tool["description"].count(")"), tool)

    def test_holds_the_package_and_nothing_else(self):
        package = {p.relative_to(ROOT).as_posix() for p in (ROOT / "marmalade").rglob("*")
                   if p.is_file() and "__pycache__" not in p.parts and not p.name.startswith(".")}
        guides = {f"src/marmalade/docs/{p.name}" for p in (ROOT / "docs").glob("*.md")}       # pyproject.toml maps the docs folder into the package
        want = {"manifest.json", "pyproject.toml", "LICENSE", "src/server.py"} | {f"src/{rel}" for rel in package} | guides
        self.assertEqual(sorted(i.filename for i in self.infos), sorted(want))
        self.assertIn("src/marmalade/docs/audit.md", want)
        self.assertFalse([i.filename for i in self.infos if "/docs/" in i.filename and not i.filename.endswith(".md")], "a picture from docs/ in the bundle")
        for needed in ("src/marmalade/benchmark.json", "src/marmalade/languages/__init__.py", "src/marmalade/agency/__init__.py"):
            self.assertIn(needed, want)

    def test_project_file_has_no_dependencies(self):
        meta = tomllib.loads((self.unpacked / "pyproject.toml").read_text(encoding="utf-8"))["project"]
        self.assertEqual(meta["dependencies"], [])
        self.assertEqual((meta["requires-python"], meta["version"]), (">=3.12", marmalade.__version__))

    def test_same_bytes_from_a_later_checkout(self):
        copy = self.tree()
        for p in copy.rglob("*"):
            os.utime(p, (2_000_000_000, 2_000_000_000))
        with mock.patch.object(mcpb, "ROOT", copy):
            other = mcpb.build(self.tmp / "b.mcpb")
        self.assertEqual(other.read_bytes(), self.path.read_bytes())
        self.assertEqual([i.filename for i in self.infos], sorted(i.filename for i in self.infos))
        self.assertEqual({(i.date_time, i.create_system) for i in self.infos}, {((1980, 1, 1, 0, 0, 0), 3)})

    def test_check_sees_a_file_the_wheel_would_leave_out(self):
        self.assertEqual(mcpb.problems(), [])
        copy = self.tree()
        (copy / "marmalade" / "extra.dat").write_text("x", encoding="utf-8")
        with mock.patch.object(mcpb, "ROOT", copy):
            self.assertIn("marmalade/extra.dat", " ".join(mcpb.problems()))

    def tree(self):
        """A copy of what the script reads."""
        copy = Path(tempfile.mkdtemp(dir=self.tmp))
        for name in ("marmalade", "bundle"):
            shutil.copytree(ROOT / name, copy / name, ignore=shutil.ignore_patterns("__pycache__"))
        for name in ("pyproject.toml", "LICENSE"):
            shutil.copy(ROOT / name, copy / name)
        (copy / "docs").mkdir()
        for guide in (ROOT / "docs").glob("*.md"):
            shutil.copy(guide, copy / "docs" / guide.name)
        return copy

    def start(self, setting, home=None):
        """Run the unpacked bundle the way the manifest says, with Python in place of `uv run`, no site packages (-S) and
        nothing from the environment (-I) -> (replies by id, the home folder it saw)."""
        config = self.manifest["server"]["mcp_config"]
        self.assertEqual((config["command"], config["args"][:3]), ("uv", ["run", "--directory", "${__dirname}"]))
        args = [a.replace("${user_config.project_folder}", setting) for a in config["args"][3:]]
        home = home or Path(tempfile.mkdtemp(dir=self.tmp))
        asks = [{"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}},
                {"jsonrpc": "2.0", "id": 2, "method": "tools/list"}]
        ran = subprocess.run([sys.executable, "-I", "-S", "-B", *args], cwd=self.unpacked, capture_output=True, text=True, timeout=60,
                             input="".join(json.dumps(a) + "\n" for a in asks), env={**os.environ, "HOME": str(home), "USERPROFILE": str(home)})
        self.assertEqual(ran.returncode, 0, ran.stderr)
        self.said = ran.stderr
        return {r["id"]: r["result"] for r in map(json.loads, ran.stdout.splitlines())}, home

    def answers(self, replies):
        self.assertEqual(replies[1]["serverInfo"], {"name": "marmalade", "version": marmalade.__version__})
        self.assertEqual([t["name"] for t in replies[2]["tools"]], [t["name"] for t in self.manifest["tools"]])

    def test_starts_in_an_empty_folder_and_makes_a_missing_one(self):
        empty = Path(tempfile.mkdtemp(dir=self.tmp))
        missing = self.tmp / "not yet" / "caf\u00e9"
        for folder in (empty, missing):
            replies, home = self.start(str(folder))
            self.answers(replies)
            self.assertEqual(list(folder.iterdir()), [])
            self.assertEqual(list(home.iterdir()), [])
            self.assertNotIn("marmalade:", self.said)       # nothing to report when the set folder is used

    def test_with_no_folder_set_it_makes_one_of_its_own_and_nothing_else(self):
        """What the app hands over when the setting is empty: the unfilled ${...}. An empty word and a relative path count the same."""
        before = sorted(self.unpacked.rglob("*"))
        for setting, why in (("", "no project folder is set"), ("${user_config.project_folder}", "no project folder is set"),
                             ("relative/folder", "relative/folder is not a full path")):
            replies, home = self.start(setting)
            self.answers(replies)
            self.assertEqual([p.name for p in home.iterdir()], ["Marmalade"], setting)
            self.assertEqual(list((home / "Marmalade").iterdir()), [], setting)
            self.assertIn(f"{why}, so this one is used: {home / 'Marmalade'}", self.said, setting)
            self.assertEqual(sorted(self.unpacked.rglob("*")), before, setting)

    def test_runs_the_folder_it_was_given(self):
        """A project tool answers from the picked folder: an agency file there changes the tool list."""
        folder = Path(tempfile.mkdtemp(dir=self.tmp))
        (folder / "agency.toml").write_text("", encoding="utf-8")
        replies, home = self.start(str(folder))
        self.assertIn("list_clients", [t["name"] for t in replies[2]["tools"]])
        self.assertEqual(list(home.iterdir()), [])

    def test_with_no_folder_set_it_runs_in_its_own(self):
        home = Path(tempfile.mkdtemp(dir=self.tmp))
        (home / "Marmalade").mkdir()
        (home / "Marmalade" / "agency.toml").write_text("", encoding="utf-8")
        replies, _ = self.start("${user_config.project_folder}", home)
        self.assertIn("list_clients", [t["name"] for t in replies[2]["tools"]])
        self.assertEqual([p.name for p in (home / "Marmalade").iterdir()], ["agency.toml"])

    def test_a_set_folder_it_cannot_use_is_not_swapped_for_its_own(self):
        """A second project could be started there by mistake. It runs in the home folder, where none can be made: an
        agency file there changes the tool list."""
        taken = Path(tempfile.mkdtemp(dir=self.tmp)) / "a file"
        taken.write_text("x", encoding="utf-8")
        home = Path(tempfile.mkdtemp(dir=self.tmp))
        (home / "agency.toml").write_text("", encoding="utf-8")
        replies, _ = self.start(str(taken / "inside"), home)
        self.assertIn("list_clients", [t["name"] for t in replies[2]["tools"]])
        self.assertEqual([p.name for p in home.iterdir()], ["agency.toml"])
        self.assertIn("cannot use the folder", self.said)
        self.assertIn("where no project can be made", self.said)

    def test_with_its_own_folder_taken_by_a_file_it_runs_in_the_home_folder(self):
        home = Path(tempfile.mkdtemp(dir=self.tmp))
        (home / "Marmalade").write_text("x", encoding="utf-8")
        (home / "agency.toml").write_text("", encoding="utf-8")
        replies, _ = self.start("", home)
        self.assertIn("list_clients", [t["name"] for t in replies[2]["tools"]])
        self.assertEqual(sorted((p.name, p.is_file()) for p in home.iterdir()), [("Marmalade", True), ("agency.toml", True)])

    def test_a_system_that_names_no_home_folder(self):
        """The start file read as a module, which starts nothing: with no home folder to find, it runs in the temporary
        folder and makes nothing there."""
        path_before = list(sys.path)
        spec = importlib.util.spec_from_file_location("bundle_server", ROOT / "bundle" / "server.py")
        server = importlib.util.module_from_spec(spec)
        try:
            with mock.patch.object(sys, "dont_write_bytecode", True):
                spec.loader.exec_module(server)
        finally:
            sys.path[:] = path_before
        temp = Path(tempfile.gettempdir())
        self.assertEqual(server.home(), (Path.home(), True))
        for found in ({"side_effect": RuntimeError("no home")}, {"return_value": Path("relative")}):
            with mock.patch.object(Path, "home", **found), mock.patch.object(server, "usable") as made, mock.patch.object(server, "say") as said:
                self.assertEqual(server.home(), (temp, False))
                self.assertEqual(server.folder(""), str(temp))
                made.assert_not_called()
                self.assertIn("no home folder was found", said.call_args[0][0])


if __name__ == "__main__":
    unittest.main()
