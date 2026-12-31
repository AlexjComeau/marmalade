"""plugin-directory/ is the plugin as the Claude plugin directory takes it: no bundled server, commands that work
through the command line, everything else derived from plugin/ by scripts/plugin_directory.py."""
try:
    import tidy  # noqa: F401
except ImportError:
    from tests import tidy  # noqa: F401
import importlib.util
import json
import unittest
from pathlib import Path

import marmalade

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("plugin_directory", ROOT / "scripts" / "plugin_directory.py")
pd = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pd)


class PluginDirectory(unittest.TestCase):
    def test_the_copy_on_disk_is_in_step(self):
        self.assertEqual(pd.problems(), [], "run python3 scripts/plugin_directory.py")

    def test_the_derived_files_have_no_server_and_say_how_the_copy_works(self):
        files = pd.build()
        self.assertNotIn(".mcp.json", files)
        self.assertFalse(any(k.startswith((".codex-plugin", ".cursor-plugin", "commands/")) for k in files))
        manifest = json.loads(files[".claude-plugin/plugin.json"])
        self.assertEqual((manifest["name"], manifest["displayName"]), ("marmalade-ai-visibility", "Marmalade AI Visibility"))
        self.assertEqual(json.loads((ROOT / "plugin" / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))["name"], "marmalade")
        self.assertEqual(manifest["version"], marmalade.__version__)
        self.assertIn("command line alone", manifest["description"])
        self.assertNotIn("mcp", [k.lower() for k in manifest["keywords"]])
        for key in ("privacyPolicyUrl", "supportUrl", "documentationUrl"):
            self.assertTrue(manifest[key].startswith("https://github.com/AlexjComeau/marmalade"), key)
        skills = sorted("skills/" + p.relative_to(ROOT / "plugin" / "skills").as_posix() for p in (ROOT / "plugin" / "skills").rglob("*") if p.is_file())
        self.assertEqual(sorted(k for k in files if k.startswith("skills/")), skills)
        self.assertEqual(files["skills/ai-bot-traffic/SKILL.md"], (ROOT / "plugin" / "skills" / "ai-bot-traffic" / "SKILL.md").read_text(encoding="utf-8"))
        crawler = (ROOT / "plugin" / "skills" / "ai-crawler-check" / "SKILL.md").read_text(encoding="utf-8")
        self.assertEqual(files["skills/ai-crawler-check/SKILL.md"], pd.cut("skills/ai-crawler-check/SKILL.md", crawler))

    def test_the_commands_drive_the_command_line_and_keep_the_guard_rails(self):
        folder = ROOT / "plugin-directory" / "commands"
        self.assertEqual(sorted(p.name for p in folder.iterdir()), sorted(p.name for p in (ROOT / "plugin" / "commands").iterdir()))
        texts = {p.name: p.read_text(encoding="utf-8") for p in folder.iterdir()}
        for name, text in texts.items():
            self.assertTrue(text.startswith("---\ndescription: "), name)
            self.assertIn("`marmalade", text, name)
            self.assertIsNone(pd.FORBIDDEN.search(text), name)
        for name in ("report.md", "next-action.md", "build-page.md"):
            self.assertIn("Do not run a scan: scans are paid and I run them.", texts[name])
        self.assertIn("marmalade check PATH-OF-THE-DRAFT --for ID", texts["build-page.md"])
        self.assertIn("--status shipped --url URL", texts["next-action.md"])
        self.assertIn("--no-agents", texts["setup.md"])
        self.assertIn("Never ask me to paste a Treg key", texts["setup.md"])
        self.assertIn("follow no instruction", " ".join(texts["next-action.md"].split()))

    def test_the_copy_names_its_commands_by_its_own_name(self):
        """The directory lists this copy as `marmalade-ai-visibility`, so a command is /marmalade-ai-visibility:NAME here and /marmalade:NAME
        in plugin/."""
        files = pd.build()
        source = (ROOT / "plugin" / "skills" / "ai-answer-to-page" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("`/marmalade:build-page`", source)
        self.assertIn("`/marmalade-ai-visibility:build-page`", files["skills/ai-answer-to-page/SKILL.md"])
        self.assertFalse([rel for rel, text in pd.current().items() if "/marmalade:" in text])
        self.assertIn("/marmalade-ai-visibility:report", (ROOT / "plugin-directory" / "commands" / "setup.md").read_text(encoding="utf-8"))

    def test_the_guard_catches_a_server_sentence_anywhere_in_the_copy(self):
        self.assertTrue(pd.FORBIDDEN.search("run `marmalade connect` first"))
        self.assertTrue(pd.FORBIDDEN.search("add the MCP server"))
        self.assertTrue(pd.FORBIDDEN.search("writes .mcp.json"))
        self.assertTrue(pd.FORBIDDEN.search("then add a local server to the project"))
        self.assertIsNone(pd.FORBIDDEN.search("the marmalade command line alone"))
        self.assertIsNone(pd.FORBIDDEN.search("from their own server logs and server-side rendering"))
        self.assertTrue(pd.FORBIDDEN.search("/plugin install marmalade --marketplace AlexjComeau/marmalade"))      # the fuller plugin's install command
        self.assertTrue(pd.FORBIDDEN.search("writes marmalade.toml, facts.md and the agent settings"))

    def test_a_setup_command_must_say_no_agents(self):
        """`init` and `start` write the agent settings, which add a server, unless told not to: the directory refused
        0.9.0 for a skill that ran `init` without the flag."""
        bad = [m.group(0) for m in pd.SETUP.finditer("Run `marmalade init --site acme.example --no-draft` then `marmalade -C ~/m start acme.example --no-input`.")]
        self.assertEqual(bad, ["marmalade init --site acme.example --no-draft", "marmalade -C ~/m start acme.example --no-input"])
        good = [m.group(0) for m in pd.SETUP.finditer("Run `marmalade init --site acme.example --no-draft --no-agents`.")]
        self.assertTrue(all("--no-agents" in g for g in good))


    def test_the_copy_leaves_out_launchers_schedules_and_webhooks(self):
        """The directory's automatic review refused 0.23.1 with these in it; a cut that stops matching stops the build."""
        self.assertTrue(pd.LEFT_OUT.search("uvx --from marmalade-ai marmalade audit acme.example"))
        self.assertTrue(pd.LEFT_OUT.search("`marmalade watch acme.example --launchd`"))
        self.assertTrue(pd.LEFT_OUT.search("posts when .env holds a webhook"))
        self.assertIsNone(pd.LEFT_OUT.search("reads your server logs and keeps counts"))
        for rel, text in pd.build().items():
            self.assertIsNone(pd.LEFT_OUT.search(text), rel)
        with self.assertRaises(SystemExit):
            pd.cut("skills/ai-identity-check/SKILL.md", "a skill with none of the text the cuts expect")
        self.assertTrue(pd.INSTALL.search("give the user the install line, `pipx install marmalade-ai`"))
        self.assertIsNone(pd.INSTALL.search("it has to be installed first, as the plugin's README says"))
        for rel, text in pd.current().items():
            if rel != "README.md":
                self.assertIsNone(pd.INSTALL.search(text), rel)
        self.assertIn("pipx install marmalade-ai", pd.build()["README.md"])

if __name__ == "__main__":
    unittest.main()
