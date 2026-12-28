"""`marmalade connect --client`: each agent's settings file is written in its own format with everything else in it
kept, an agent that keeps its settings elsewhere gets lines printed and nothing written, and plain `connect`
does what it did before."""
import contextlib
import io
import json
import shlex
import tempfile
import tomllib
import unittest
from pathlib import Path
from unittest import mock

from marmalade import cli, connect, demo, schedule
from tests import tidy  # noqa: F401  (sends temporary folders to one place and removes them)

PROGRAM = ["/opt/tools/marmalade"]
NEXT = "Next: open this folder in Claude Code, Cursor or VS Code and ask what to do next for your AI visibility. Any other agent can read AGENTS.md.\n"
# client -> (file, the path to its servers)
JSON_CLIENTS = {
    "copilot": (".mcp.json", ["mcpServers"]),
    "gemini": (".gemini/settings.json", ["mcpServers"]),
    "opencode": ("opencode.json", ["mcp"]),
    "zed": (".zed/settings.json", ["context_servers"]),
    "kiro": (".kiro/settings/mcp.json", ["mcpServers"]),
    "devin": (".devin/mcp_config.local.json", ["mcpServers"]),
    "antigravity": (".agents/mcp_config.json", ["mcpServers"]),
    "amp": (".amp/settings.json", ["amp.mcpServers"]),
}


def run(*argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        code = cli.main(list(argv))
    return code, out.getvalue()


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp()).resolve()
        self.root = self.tmp / "a b $(touch x) 'q'"
        _, conn = demo.build(self.root)
        conn.close()
        self.home = self.tmp / "home"
        self.home.mkdir()
        for patch in (mock.patch.object(schedule, "program", lambda: list(PROGRAM)), mock.patch.object(Path, "home", lambda: self.home),
                      mock.patch.dict("os.environ", {"HOME": str(self.home), "USERPROFILE": str(self.home)})):
            patch.start()
            self.addCleanup(patch.stop)
        self.args = ["-C", str(self.root), "mcp"]

    def connect(self, *extra):
        code, out = run("-C", str(self.root), "connect", *extra)
        self.assertEqual(code, 0, out)
        return out

    def read(self, name):
        return (self.root / name).read_bytes().decode("utf-8")

    def put(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode("utf-8"))

    def only_inserted(self, before, after):
        """`after` is `before` with one run of characters put into it."""
        head = 0
        while head < len(before) and before[head] == after[head]:
            head += 1
        self.assertTrue(after.endswith(before[head:]), f"bytes outside the new entry changed:\n{before!r}\n{after!r}")

    def entry(self, client):
        if client == "opencode":
            return {"type": "local", "command": PROGRAM + self.args, "enabled": True}
        extra = {"type": "stdio"} if client == "copilot" else {}
        return {**extra, "command": PROGRAM[0], "args": self.args}


class ProjectFiles(Base):
    def test_each_file_keeps_what_it_held_and_a_second_run_changes_nothing(self):
        for client, (name, keys) in JSON_CLIENTS.items():
            with self.subTest(client):
                key = json.dumps(keys[0])
                before = ('{\r\n    "theme": "Ünï \\u00e9",\r\n    "list": [1,2,   3],\r\n'
                          f'    {key}: {{\r\n        "other": {{"command": "x",  "args": []}}\r\n    }},\r\n    "last": 1.50\r\n}}\r\n')
                self.put(name, before)
                self.connect("--client", client)
                after = self.read(name)
                self.only_inserted(before, after)
                servers = json.loads(after)[keys[0]]
                self.assertEqual(servers["other"], {"command": "x", "args": []})
                self.assertEqual(servers["marmalade"], self.entry(client))
                self.assertIn("already set", self.connect("--client", client))
                self.assertEqual(self.read(name), after)
                self.assertEqual(after.count('"marmalade": {'), 1)
                (self.root / name).unlink()

    def test_each_file_is_made_when_missing_and_filled_when_it_lacks_the_key(self):
        for client, (name, keys) in JSON_CLIENTS.items():
            for before in (None, "", "{}\n", '{"a": {"b": 1}}', '{\n  "a": 1\n}\n', f'{{{json.dumps(keys[0])}: {{}}}}', "\ufeff{\n\t\"a\": 1\n}"):
                with self.subTest(client=client, before=before):
                    (self.root / name).unlink(missing_ok=True)
                    if before is not None:
                        self.put(name, before)
                    self.connect("--client", client)
                    data = json.loads(self.read(name).lstrip("\ufeff"))
                    for k, v in json.loads((before or "").lstrip("\ufeff") or "{}").items():
                        if k != keys[0]:
                            self.assertEqual(data[k], v)
                    self.assertEqual(data[keys[0]], {"marmalade": self.entry(client)})
                    self.assertEqual(self.read(name).startswith("\ufeff"), (before or "").startswith("\ufeff"))
            (self.root / name).unlink()

    def test_an_entry_that_moved_is_updated_and_keeps_what_was_added_by_hand(self):
        before = '{"mcpServers": {"marmalade": {"command": "/old", "args": [], "env": {"A": "1"}}, "z": {}}, "k": 2}\n'
        self.put(".gemini/settings.json", before)
        self.assertIn("updated", self.connect("--client", "gemini"))
        after = self.read(".gemini/settings.json")
        self.assertEqual(json.loads(after)["mcpServers"]["marmalade"], {**self.entry("gemini"), "env": {"A": "1"}})
        self.assertTrue(after.startswith('{"mcpServers": {"marmalade": {'))
        self.assertTrue(after.endswith(', "z": {}}, "k": 2}\n'))

    def test_a_file_with_comments_is_left_as_it_is_and_the_lines_are_printed(self):
        for client, (name, keys) in JSON_CLIENTS.items():
            if client == "copilot":
                continue
            with self.subTest(client):
                before = "// mine\n{\n}\n"
                self.put(name, before)
                out = self.connect("--client", client)
                self.assertEqual(self.read(name), before)
                self.assertIn("left alone", out)
                lines = out.split(f"Lines for {name}:\n")[1]
                self.assertEqual(json.JSONDecoder().raw_decode(lines)[0][keys[0]]["marmalade"], self.entry(client))
                (self.root / name).unlink()

    def test_a_key_of_the_wrong_type_is_not_replaced(self):
        self.put(".zed/settings.json", '{"context_servers": []}')
        self.assertIn("left alone", self.connect("--client", "zed"))
        self.assertEqual(self.read(".zed/settings.json"), '{"context_servers": []}')

    def test_opencode_and_amp_use_the_file_and_layout_already_there(self):
        self.put("opencode.jsonc", '{"mcp": {"servers": {"other": {"type": "local", "command": ["x"]}}}}')
        self.put(".amp/settings.jsonc", "{}")
        self.connect("--client", "opencode", "--client", "amp")
        self.assertFalse((self.root / "opencode.json").exists())
        self.assertFalse((self.root / ".amp/settings.json").exists())
        servers = json.loads(self.read("opencode.jsonc"))["mcp"]["servers"]
        self.assertEqual(servers["marmalade"], {"type": "local", "command": PROGRAM + self.args})
        self.assertIn("other", servers)
        self.assertIn("marmalade", json.loads(self.read(".amp/settings.jsonc"))["amp.mcpServers"])

    def test_codex_gets_a_new_file_and_an_existing_one_is_never_rewritten(self):
        self.connect("--client", "codex")
        table = tomllib.loads(self.read(".codex/config.toml"))["mcp_servers"]["marmalade"]
        self.assertEqual(table, {"command": PROGRAM[0], "args": self.args})
        self.assertIn("already set", self.connect("--client", "codex"))
        before = '# mine\nmodel = "m"\n\n[mcp_servers.other]\ncommand = "x"\n'
        self.put(".codex/config.toml", before)
        for _ in range(2):
            out = self.connect("--client", "codex")
            self.assertEqual(self.read(".codex/config.toml"), before)
        lines = out.split("Lines for .codex/config.toml:\n")[1].split("\n.codex/config.toml:")[0]
        both = tomllib.loads(before + "\n" + lines)
        self.assertEqual(both["mcp_servers"]["marmalade"]["args"], self.args)
        self.assertEqual(both["mcp_servers"]["other"], {"command": "x"})

    def test_nothing_new_is_written_when_the_project_is_the_home_folder(self):
        with mock.patch.object(Path, "home", lambda: self.root):
            done = connect.connect(self.root, clients=["gemini", "codex", "opencode"])
        self.assertEqual([f["result"].split(":")[0] for f in done["files"]], ["left alone"] * 3)
        self.assertTrue(all("marmalade" in f["add"] for f in done["files"]))
        for name in (".gemini", ".codex", "opencode.json"):
            self.assertFalse((self.root / name).exists(), name)

    def test_written_files_are_kept_out_of_git_and_others_are_not_listed(self):
        self.put(".codex/config.toml", 'model = "m"\n')
        self.connect("--client", "gemini", "--client", "codex")
        ignored = self.read(".gitignore").split()
        self.assertIn(".gemini/settings.json", ignored)
        self.assertNotIn(".codex/config.toml", ignored)
        self.assertNotIn(".mcp.json", ignored)

    def test_all_writes_every_file_once(self):
        out = self.connect("--client", "all")
        for name in [f[1] for f in connect.FILES.values()]:
            self.assertTrue((self.root / name).is_file(), name)
            self.assertIn(name, self.read(".gitignore").split())
        self.assertEqual(out.count(" .mcp.json\n"), 1)
        self.assertIn("once you trust the folder", out)


class Printed(Base):
    def test_each_names_the_folder_quoted_for_a_shell_and_writes_nothing(self):
        line = shlex.join(PROGRAM + self.args)
        self.assertIn(shlex.quote(str(self.root)), line)
        for client in connect.PRINTED:
            with self.subTest(client):
                before = sorted(self.tmp.rglob("*"))
                out = self.connect("--client", client)
                self.assertIn(f"To try the server yourself: {line}\n", out)
                made = {p.relative_to(self.root).as_posix() for p in set(self.tmp.rglob("*")) - set(before)}
                self.assertLessEqual(made, {"AGENTS.md", ".gitignore"})
                self.assertEqual(list(self.home.iterdir()), [])
                self.assertEqual(shlex.split(line)[-2], str(self.root))

    def test_the_cline_command_and_the_printed_settings_carry_the_same_server(self):
        out = self.connect("--client", "cline")
        command = next(x for x in out.splitlines() if x.startswith("cline mcp add "))
        self.assertEqual(shlex.split(command), ["cline", "mcp", "add", "marmalade", "--yes", "--", *PROGRAM, *self.args])
        for client in ("cline", "lmstudio", "claude-desktop"):
            text = connect.printed(client, PROGRAM[0], self.args)["text"]
            self.assertEqual(json.loads(text[text.index("{\n"):])["mcpServers"]["marmalade"], {"command": PROGRAM[0], "args": self.args})
        goose = connect.printed("goose", PROGRAM[0], self.args)["text"]
        self.assertIn(f"    cmd: {json.dumps(PROGRAM[0])}\n    args: {json.dumps(self.args)}\n", goose)


class Command(Base):
    def test_plain_connect_writes_and_prints_what_it_did_before(self):
        out = self.connect()
        self.assertEqual(out, "wrote      .mcp.json\nwrote      .cursor/mcp.json\nwrote      .vscode/mcp.json\nwrote      AGENTS.md\n" + NEXT)
        for name, key, extra in ((".mcp.json", "mcpServers", {"type": "stdio"}), (".cursor/mcp.json", "mcpServers", {}),
                                 (".vscode/mcp.json", "servers", {"type": "stdio"})):
            self.assertEqual(self.read(name), json.dumps({key: {"marmalade": {**extra, "command": PROGRAM[0], "args": self.args}}}, indent=2) + "\n")
        self.assertIn("\n- The MCP server (`marmalade mcp`) is already set up for Claude Code, Cursor and VS Code in this folder.\n", self.read("AGENTS.md"))
        self.assertEqual(self.read(".gitignore"), ".env\nmarmalade.log\n.mcp.json\n.cursor/mcp.json\n.vscode/mcp.json\n")
        self.assertEqual(sorted(p.name for p in self.root.iterdir() if p.name.startswith(".")), [".cursor", ".gitignore", ".mcp.json", ".vscode"])

    def test_agents_md_names_only_what_was_set_up(self):
        self.connect("--client", "gemini")
        self.assertIn("already set up for Gemini CLI in this folder.", self.read("AGENTS.md"))
        (self.root / "AGENTS.md").unlink()
        self.connect("--client", "goose")
        self.assertNotIn("already set up", self.read("AGENTS.md"))

    def test_uvx_runs_the_published_package_with_the_folder_before_the_subcommand(self):
        with mock.patch("shutil.which", lambda name: None):
            self.connect("--uvx")
        entry = json.loads(self.read(".mcp.json"))["mcpServers"]["marmalade"]
        self.assertEqual((entry["command"], entry["args"]), ("uvx", ["marmalade-ai", *self.args]))
        parsed = cli.build_parser().parse_args(entry["args"][1:])
        self.assertEqual((parsed.cmd, parsed.dir), ("mcp", str(self.root)))
        scripts = tomllib.loads((Path(__file__).resolve().parent.parent / "pyproject.toml").read_text(encoding="utf-8"))["project"]["scripts"]
        self.assertEqual(scripts[entry["args"][0]], scripts["marmalade"])

    def test_list_names_every_client_and_needs_no_project(self):
        bare = tempfile.mkdtemp()
        code, out = run("-C", bare, "connect", "--list")
        self.assertEqual(code, 0, out)
        self.assertEqual([x.split()[0] for x in out.splitlines()], list(connect.CLIENTS))
        rows = json.loads(run("-C", bare, "connect", "--list", "--json")[1])
        self.assertEqual({r["client"]: r["writes"] for r in rows}, {c: c in connect.FILES for c in connect.CLIENTS})
        self.assertTrue(all(r["where"] for r in rows))
        self.assertEqual(list(Path(bare).iterdir()), [])

    def test_json_holds_what_the_text_says(self):
        done = json.loads(self.connect("--client", "kiro", "--client", "goose", "--json"))
        self.assertEqual(done["project"], str(self.root))
        self.assertEqual([(f["file"], f["result"]) for f in done["files"]], [(".kiro/settings/mcp.json", "wrote")])
        self.assertEqual([p["client"] for p in done["print"]], ["goose"])


if __name__ == "__main__":
    unittest.main()
