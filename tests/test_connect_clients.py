"""`marmalade connect --client`: each agent's settings file is written in its own format with everything else in it
kept, an agent that keeps its settings elsewhere gets lines printed and nothing written, and plain `connect`
does what it did before."""
import contextlib
import io
import json
import os
import shlex
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path
from unittest import mock

from marmalade import cli, connect, demo, mcp, schedule
from marmalade.agency import demo as agency_demo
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

    def test_only_files_this_run_made_go_in_gitignore_and_a_changed_one_is_named(self):
        self.put("opencode.json", '{"instructions": ["a.md"]}')
        self.put(".zed/settings.json", '{"context_servers": {"marmalade": {"command": "old"}}}')
        self.put(".codex/config.toml", "")
        out = self.connect("--client", "gemini", "--client", "opencode", "--client", "zed", "--client", "codex")
        ignored = self.read(".gitignore").split()
        self.assertIn(".gemini/settings.json", ignored)
        for name in ("opencode.json", ".zed/settings.json", ".codex/config.toml", ".mcp.json"):
            self.assertNotIn(name, ignored)
        for name in ("opencode.json", ".zed/settings.json", ".codex/config.toml"):
            self.assertIn(f"\n{name} now holds this machine's paths. Keep that change out of a commit you share.\n", out)
        self.assertNotIn(".gemini/settings.json now holds", out)

    def test_vscode_alone_is_told_about_the_newer_file(self):
        out = self.connect("--client", "vscode")
        self.assertIn("Newer VS Code reads .mcp.json in the project instead. Plain `marmalade connect` writes both.", out)
        self.assertFalse((self.root / ".mcp.json").exists())
        self.assertNotIn("Newer VS Code", self.connect("--client", "vscode", "--client", "claude-code"))
        self.assertEqual(connect.label(".devin/mcp_config.local.json"), "Devin CLI")

    def test_all_writes_every_file_once(self):
        out = self.connect("--client", "all")
        for name in [f[1] for f in connect.FILES.values()]:
            self.assertTrue((self.root / name).is_file(), name)
            self.assertIn(name, self.read(".gitignore").split())
        self.assertEqual(out.count(" .mcp.json\n"), 1)
        self.assertIn("once you trust the folder", out)


class Links(Base):
    """A linked settings file or folder can lead anywhere, so nothing is written through one that leaves the project."""

    def setUp(self):
        super().setUp()
        self.out = self.tmp / "outside"
        self.out.mkdir()
        (self.out / "settings.json").write_bytes(b'{"theme": "mine"}')

    def link(self, name, target):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        try:
            path.symlink_to(target)
        except OSError:
            self.skipTest("this system does not let the test make links")

    def outside(self):
        return {p.relative_to(self.out).as_posix(): p.read_bytes() for p in self.out.rglob("*") if p.is_file()}

    def test_a_file_link_a_dangling_link_and_a_folder_link_are_left_alone(self):
        self.link(".gemini/settings.json", self.out / "settings.json")
        self.link(".codex/config.toml", self.out / "not-there.toml")
        self.link(".kiro", self.out)
        before = self.outside()
        out = self.connect("--client", "gemini", "--client", "codex", "--client", "kiro")
        self.assertEqual(out.count("left alone: it is a link to a place outside this project"), 3)
        self.assertEqual(out.count("Lines for "), 3)
        self.assertEqual(self.outside(), before)

    def test_plain_connect_does_not_write_through_a_link_either(self):
        for extra in ((), ("--client", "claude-code", "--client", "cursor", "--client", "vscode")):
            with self.subTest(extra):
                self.link(".mcp.json", self.out / "settings.json")
                self.link(".cursor", self.out)
                self.link(".vscode/mcp.json", self.out / "not-there.json")
                self.link("AGENTS.md", self.out / "not-there.md")
                before = self.outside()
                out = self.connect(*extra)
                self.assertEqual(out.count("left alone: it is a link to a place outside this project"), 4, out)
                self.assertEqual(self.outside(), before)
                for name in (".mcp.json", ".cursor", ".vscode/mcp.json", "AGENTS.md"):
                    (self.root / name).unlink()

    def test_a_link_that_stays_inside_the_project_is_followed(self):
        self.put("shared/settings.json", "{}")
        self.link(".gemini/settings.json", self.root / "shared/settings.json")
        self.assertIn("added to", self.connect("--client", "gemini"))
        self.assertIn("marmalade", self.read("shared/settings.json"))

    def test_a_linked_gitignore_and_one_that_is_a_folder_are_named_and_not_touched(self):
        (self.root / ".gitignore").unlink(missing_ok=True)
        self.link(".gitignore", self.out / "settings.json")
        before = self.outside()
        self.assertIn(".gitignore is a link to a place outside this project", self.connect("--client", "gemini"))
        self.assertEqual(self.outside(), before)
        (self.root / ".gitignore").unlink()
        (self.root / ".gitignore").mkdir()
        for extra in ((), ("--client", "zed")):
            self.assertIn(".gitignore could not be read or written", self.connect(*extra))


class Refusals(Base):
    """What cannot be changed safely is left alone with a sentence, and only our own lines are printed."""

    KEY = "FAKE-SECRET-123"
    HELD = '{"mcpServers": {"other": {"command": "x", "env": {"API_KEY": "FAKE-SECRET-123"}}}}\n'

    def test_a_file_that_cannot_be_written_is_not_printed_back(self):
        for client, name in (("gemini", ".gemini/settings.json"), ("codex", ".codex/config.toml")):
            with self.subTest(client):
                held = self.HELD if client == "gemini" else ""
                self.put(name, held)
                with mock.patch.object(Path, "write_bytes", side_effect=PermissionError("read only")):
                    out = self.connect("--client", client)
                    done = self.connect("--client", client, "--json")
                for text in (out, done):
                    self.assertIn("left alone: it could not be written", text)
                    self.assertNotIn(self.KEY, text)
                add = json.loads(done)["files"][0]["add"]
                self.assertEqual(add, connect._toml(PROGRAM[0], self.args) if client == "codex" else
                                 json.dumps({"mcpServers": {"marmalade": self.entry("gemini")}}, indent=2))
                self.assertEqual(self.read(name), held)

    def test_an_unreadable_file_or_a_folder_gets_lines_in_its_own_format(self):
        self.put(".codex/config.toml", "")
        (self.root / ".codex/config.toml").write_bytes(b"# caf\xe9\n")
        (self.root / ".gemini/settings.json").mkdir(parents=True)
        for as_folder in (False, True):
            if as_folder:
                (self.root / ".codex/config.toml").unlink()
                (self.root / ".codex/config.toml").mkdir()
            done = json.loads(self.connect("--client", "codex", "--client", "gemini", "--json"))
            codex, gemini = done["files"]
            self.assertEqual(codex["result"], "left alone: it could not be read")
            self.assertEqual(tomllib.loads(codex["add"])["mcp_servers"]["marmalade"]["args"], self.args)
            self.assertEqual(gemini["result"], "left alone: it could not be read")

    def test_folders_where_the_default_files_go_end_in_a_sentence(self):
        (self.root / ".cursor/mcp.json").mkdir(parents=True)
        (self.root / ".vscode").write_text("a file", encoding="utf-8")
        for extra in ((), ("--client", "cursor", "--client", "vscode")):
            out = self.connect(*extra)
            self.assertEqual(out.count("left alone: it could not be"), 2, out)

    def test_a_read_only_default_file_ends_in_a_sentence(self):
        with mock.patch.object(Path, "write_text", side_effect=PermissionError("read only")):
            done = connect.connect(self.root)
        self.assertEqual({f["result"] for f in done["files"]}, {"left alone: it could not be read or written"})
        self.assertEqual(done["agents_md"], "left alone: it could not be written")

    def test_nesting_too_deep_and_text_that_cannot_be_encoded(self):
        deep = "[" * 500000 + "]" * 500000
        odd = '{"mcpServers": {"marmalade": {"env": {"A": "\\ud800"}}}}'
        for before, why in ((deep, "it is nested too deep to change safely"), (odd, "it holds text that cannot be written back")):
            self.put(".gemini/settings.json", before)
            self.assertIn(f"left alone: {why}", self.connect("--client", "gemini"))
            self.assertEqual(self.read(".gemini/settings.json"), before)
        self.put(".mcp.json", deep)
        self.assertIn("nested too deep", self.connect())

    def test_a_result_that_differs_by_more_than_our_entry_is_thrown_away(self):
        self.put(".gemini/settings.json", '{"a": 1}')
        with mock.patch.object(connect, "_splice", lambda *a: '{"mcpServers": {}}'):
            self.assertIn("left alone", self.connect("--client", "gemini"))
        self.assertEqual(self.read(".gemini/settings.json"), '{"a": 1}')

    def test_every_inserted_line_of_a_crlf_file_ends_in_crlf(self):
        for before in ('{\r\n  "a": 1\r\n}\r\n', '{\r\n  "mcpServers": {\r\n    "o": {}\r\n  }\r\n}', '{\r\n  "mcpServers": {}\r\n}'):
            self.put(".gemini/settings.json", before)
            self.connect("--client", "gemini")
            after = self.read(".gemini/settings.json")
            self.assertGreater(after.count("\n"), before.count("\n"))
            self.assertEqual(after.count("\n"), after.count("\r\n"), repr(after))

    def test_an_entry_turned_off_by_hand_stays_off(self):
        self.put("opencode.json", '{"mcp": {"marmalade": {"type": "local", "command": ["old"], "enabled": false}}}')
        self.connect("--client", "opencode")
        self.assertIs(json.loads(self.read("opencode.json"))["mcp"]["marmalade"]["enabled"], False)

    def test_another_transport_is_dropped_and_what_was_added_by_hand_stays(self):
        self.put(".gemini/settings.json", '{"mcpServers": {"marmalade": {"type": "http", "url": "u", "httpUrl": "u", "serverUrl": "u", '
                                          '"headers": {}, "env": {"A": "1"}, "timeout": 5}}}')
        self.assertIn("updated", self.connect("--client", "gemini"))
        entry = json.loads(self.read(".gemini/settings.json"))["mcpServers"]["marmalade"]
        self.assertEqual(entry, {**self.entry("gemini"), "env": {"A": "1"}, "timeout": 5})

    def test_toml_holds_a_folder_name_with_control_characters(self):
        args = ["-C", "a\x7f\x01\n\"b\\c é", "mcp"]
        self.assertEqual(tomllib.loads(connect._toml("m", args))["mcp_servers"]["marmalade"]["args"], args)

    def test_the_default_clients_named_one_by_one_keep_every_byte_and_refuse_a_wrong_type(self):
        for client, name, key in (("claude-code", ".mcp.json", "mcpServers"), ("cursor", ".cursor/mcp.json", "mcpServers"),
                                  ("vscode", ".vscode/mcp.json", "servers")):
            with self.subTest(client):
                before = '\ufeff{"é": "é", "%s": {"o": {}}}' % key
                self.put(name, before)
                self.connect("--client", client)
                after = self.read(name)
                self.only_inserted(before, after)
                self.assertIn("marmalade", json.loads(after[1:])[key])
                for wrong in ('"x"', "[]", "null"):
                    self.put(name, f'{{"{key}": {wrong}}}')
                    self.assertIn("is not an object", self.connect("--client", client))
                    self.assertEqual(self.read(name), f'{{"{key}": {wrong}}}')


class Home(Base):
    def test_with_client_nothing_is_written_in_the_home_folder(self):
        with mock.patch.object(Path, "home", lambda: self.root):
            done = connect.connect(self.root, clients=["all"])
        self.assertEqual({f["result"] for f in done["files"]}, {"left alone: this is your home folder, not a project folder"})
        self.assertTrue(all("marmalade" in f["add"] for f in done["files"]))
        for _, name, *_ in connect.FILES.values():
            self.assertFalse((self.root / name).exists(), name)
        self.assertFalse([f["note"] for f in done["files"] if "note" in f], "a note on trusting a file that was not written")

    def test_the_home_folder_is_known_by_what_it_is_not_how_it_is_spelled(self):
        other = self.tmp / "another name for it"
        try:
            other.symlink_to(self.root, target_is_directory=True)
        except OSError:
            self.skipTest("this system does not let the test make links")
        with mock.patch.object(Path, "home", lambda: other):
            done = connect.connect(self.root, clients=["codex"])
        self.assertIn("home folder", done["files"][0]["result"])

    def test_plain_connect_writes_there_as_it_always_has(self):
        with mock.patch.object(Path, "home", lambda: self.root):
            done = connect.connect(self.root)
        self.assertEqual([f["result"] for f in done["files"]], ["wrote"] * 3)


class Doctor(Base):
    def test_doctor_names_what_any_client_run_wrote(self):
        self.connect("--client", "codex")
        self.assertIn("Agents: set up for Codex CLI\n", run("-C", str(self.root), "doctor")[1])
        self.assertEqual(json.loads(run("-C", str(self.root), "doctor", "--json")[1])["agents_connected"], [".codex/config.toml"])

    def test_every_file_connect_can_write_is_looked_at(self):
        self.connect("--client", "all")
        self.assertEqual(connect.connected(self.root), list(dict.fromkeys(f[1] for f in connect.FILES.values())))
        self.assertEqual(run("-C", str(self.root), "doctor")[0], 0)

    def test_both_opencode_layouts_the_twins_and_files_that_cannot_be_read(self):
        self.put("opencode.jsonc", '{"mcp": {"servers": {"marmalade": {}}}}')
        self.put(".amp/settings.jsonc", '// mine\n{"amp.mcpServers": {"marmalade": {}}}')
        self.put(".codex/config.toml", "not toml [")
        self.put(".gemini/settings.json", "[" * 500000)
        self.put(".zed/settings.json", "[]")
        self.put(".kiro/settings/mcp.json", '{"mcpServers": 3}')
        self.assertEqual(connect.connected(self.root), ["opencode.jsonc", ".amp/settings.jsonc"])


class Windows(unittest.TestCase):
    def test_a_word_cmd_would_read_is_quoted_and_one_no_quoting_holds_is_listed(self):
        with mock.patch("os.name", "nt"):
            self.assertEqual(connect.command_line(["C:\\mm\\m.exe", "-C", "C:\\a&calc", "a|b", "a b", "a b\\", "mcp"]),
                             'C:\\mm\\m.exe -C "C:\\a&calc" "a|b" "a b" "a b\\\\" mcp')
            for bad in ("%PATH%", "$(x)", "a`b", "a^b", "a!b", 'a"b'):
                words = ["m.exe", "-C", f"C:\\{bad}", "mcp"]
                self.assertIsNone(connect.command_line(words), bad)
                for client in connect.PRINTED:
                    got = connect.printed(client, "m.exe", words[1:])
                    self.assertEqual(got["server"], "The program and its arguments, one per line:\n" + "\n".join(words), client)
                self.assertNotIn("cline mcp add marmalade --yes", connect.printed("cline", "m.exe", words[1:])["text"])


class Printed(Base):
    def test_each_names_the_folder_quoted_for_a_shell_and_writes_nothing(self):
        words = PROGRAM + self.args
        if os.name == "nt":                     # no quoting holds in every Windows shell for this folder's name: the words come one to a line
            said = "The program and its arguments, one per line:\n" + "\n".join(words) + "\n"
        else:
            line = shlex.join(words)
            self.assertIn(shlex.quote(str(self.root)), line)
            self.assertEqual(shlex.split(line)[-2], str(self.root))
            said = f"To try the server yourself: {line}\n"
        for client in connect.PRINTED:
            with self.subTest(client):
                before = sorted(self.tmp.rglob("*"))
                out = self.connect("--client", client)
                self.assertIn(said, out)
                made = {p.relative_to(self.root).as_posix() for p in set(self.tmp.rglob("*")) - set(before)}
                self.assertLessEqual(made, {"AGENTS.md", ".gitignore"})
                self.assertEqual(list(self.home.iterdir()), [])

    def test_the_goose_block_adds_no_second_extensions_line(self):
        out = self.connect("--client", "goose")
        self.assertIn("under `extensions:` (add that line if the file has none):\n  marmalade:\n    name: marmalade\n", out)
        self.assertNotIn("\nextensions:", out)

    def test_the_cline_command_and_the_printed_settings_carry_the_same_server(self):
        out = self.connect("--client", "cline")
        if os.name != "nt":                     # on Windows this folder's name is one no quoting holds for, so no command is offered
            command = next(x for x in out.splitlines() if x.startswith("cline mcp add "))
            self.assertEqual(shlex.split(command), ["cline", "mcp", "add", "marmalade", "--yes", "--", *PROGRAM, *self.args])
        else:
            self.assertNotIn("cline mcp add marmalade --yes", out)
        for client in ("cline", "lmstudio", "claude-desktop"):
            text = connect.printed(client, PROGRAM[0], self.args)["text"]
            self.assertEqual(json.loads(text[text.index("{\n"):])["mcpServers"]["marmalade"], {"command": PROGRAM[0], "args": self.args})
        goose = connect.printed("goose", PROGRAM[0], self.args)["text"]
        self.assertTrue(goose.startswith("  marmalade:\n"))
        self.assertIn(f"    cmd: {json.dumps(PROGRAM[0])}\n    args: {json.dumps(self.args)}\n", goose)


class Command(Base):
    def test_plain_connect_writes_and_prints_what_it_did_before(self):
        out = self.connect()
        self.assertEqual(out, "wrote      .mcp.json\nwrote      .cursor/mcp.json\nwrote      .vscode/mcp.json\nwrote      AGENTS.md\n" + NEXT)
        read = lambda name: self.read(name).replace("\r\n", "\n")        # a new file gets the system's own line ends, as it always did
        for name, key, extra in ((".mcp.json", "mcpServers", {"type": "stdio"}), (".cursor/mcp.json", "mcpServers", {}),
                                 (".vscode/mcp.json", "servers", {"type": "stdio"})):
            self.assertEqual(read(name), json.dumps({key: {"marmalade": {**extra, "command": PROGRAM[0], "args": self.args}}}, indent=2) + "\n")
        self.assertIn("\n- The MCP server (`marmalade mcp`) has settings in this folder for Claude Code, Cursor and VS Code. "
                      "An agent may ask you to trust or approve it the first time.\n", read("AGENTS.md"))
        self.assertEqual(read(".gitignore"), ".env\nmarmalade.log\nmarmalade.db-wal\nmarmalade.db-shm\n.mcp.json\n.cursor/mcp.json\n.vscode/mcp.json\n")
        self.assertEqual(sorted(p.name for p in self.root.iterdir() if p.name.startswith(".")), [".cursor", ".gitignore", ".mcp.json", ".vscode"])

    def test_agents_md_points_at_guides_the_docs_command_has(self):
        from marmalade import manual
        self.connect()
        text = self.read("AGENTS.md")
        self.assertIn("`marmalade docs` lists the guides that came with the installed version", text)
        have = {t["topic"] for t in manual.topics()}
        for topic in ("agent", "runbook"):
            self.assertIn(f"`{topic}`", text)
            self.assertIn(topic, have, "AGENTS.md names a guide the docs command does not have")

    def test_agents_md_names_only_what_was_set_up(self):
        self.connect("--client", "gemini")
        self.assertIn("has settings in this folder for Gemini CLI. An agent may ask", self.read("AGENTS.md"))
        (self.root / "AGENTS.md").unlink()
        self.connect("--client", "goose")
        self.assertNotIn("has settings in this folder", self.read("AGENTS.md"))
        self.assertIn("connect --list", self.read("AGENTS.md"))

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



class AgencyWorkspace(unittest.TestCase):
    """`connect` in a folder with agency.toml and no marmalade.toml sets the workspace up and makes no project there."""
    def setUp(self):
        base = Path(tempfile.mkdtemp()).resolve()
        self.root, home = base / "agency", base / "home"
        home.mkdir()
        agency_demo.build(self.root)
        repo = str(Path(__file__).resolve().parents[1])
        for patch in (mock.patch.object(schedule, "program", lambda: [sys.executable, "-m", "marmalade"]), mock.patch.object(Path, "home", lambda: home),
                      mock.patch.dict("os.environ", {"HOME": str(home), "USERPROFILE": str(home), "PYTHONPATH": repo})):
            patch.start()
            self.addCleanup(patch.stop)

    def connect(self, *extra):
        code, out = run("-C", str(self.root), "connect", *extra)
        self.assertEqual(code, 0, out)
        return out

    def test_the_file_it_writes_starts_the_server_with_the_agency_tools(self):
        theirs = (self.root / "AGENTS.md").read_bytes()
        out = self.connect("--client", "codex")
        self.assertIn(".codex/config.toml", out)
        entry = tomllib.loads((self.root / ".codex" / "config.toml").read_text(encoding="utf-8"))["mcp_servers"]["marmalade"]
        sent = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/list"}) + "\n"
        done = subprocess.run([entry["command"], *entry["args"]], input=sent, capture_output=True, encoding="utf-8", timeout=60, cwd=self.root.parent,
                              env=os.environ)
        names = [t["name"] for t in json.loads(done.stdout)["result"]["tools"]]
        self.assertEqual(names, list(mcp.tools(self.root)))
        self.assertIn("price_agency_run", names)
        self.assertEqual((self.root / "AGENTS.md").read_bytes(), theirs)
        self.assertIn(".codex/config.toml", (self.root / ".gitignore").read_text(encoding="utf-8").splitlines())
        self.assertFalse((self.root / "marmalade.toml").exists())

    def test_plain_connect_json_and_list_work_and_no_project_agents_md_appears(self):
        (self.root / "AGENTS.md").unlink()
        (self.root / ".mcp.json").unlink(missing_ok=True)
        self.connect()
        self.assertEqual(json.loads((self.root / ".mcp.json").read_text(encoding="utf-8"))["mcpServers"]["marmalade"]["args"][-3:],
                         ["-C", str(self.root), "mcp"])
        done = json.loads(self.connect("--json"))
        self.assertEqual([f["result"] for f in done["files"]], ["already set"] * 3)
        self.assertTrue(done["agents_md"].startswith("left alone"))
        self.assertIn("codex", self.connect("--list"))
        self.assertFalse((self.root / "AGENTS.md").exists())
        self.assertFalse((self.root / "marmalade.toml").exists())


if __name__ == "__main__":
    unittest.main()
