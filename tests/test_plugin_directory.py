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
        self.assertEqual(manifest["description"], pd.DESCRIPTION)
        self.assertIn("nothing paid", manifest["description"])
        self.assertNotIn("mcp", [k.lower() for k in manifest["keywords"]])
        for key in ("privacyPolicyUrl", "supportUrl", "documentationUrl"):
            self.assertTrue(manifest[key].startswith("https://github.com/AlexjComeau/marmalade"), key)
        self.assertEqual(sorted(k for k in files if k.startswith("skills/")), ["skills/ai-crawler-check/SKILL.md", "skills/ai-identity-check/SKILL.md"])
        for name in pd.SKILLS:
            rel = f"skills/{name}/SKILL.md"
            self.assertEqual(files[rel], pd.cut(rel, (ROOT / "plugin" / rel).read_text(encoding="utf-8")))

    def test_the_commands_drive_the_command_line_and_keep_the_guard_rails(self):
        folder = ROOT / "plugin-directory" / "commands"
        self.assertEqual(sorted(p.name for p in folder.iterdir()), ["site-check.md"])
        self.assertTrue((ROOT / "plugin" / "commands" / "site-check.md").is_file())
        texts = {p.name: p.read_text(encoding="utf-8") for p in folder.iterdir()}
        for name, text in texts.items():
            self.assertTrue(text.startswith("---\ndescription: "), name)
            self.assertIn("`marmalade", text, name)
            self.assertIsNone(pd.FORBIDDEN.search(text), name)
        check = texts["site-check.md"]
        for said in ("`marmalade audit <domain>`", "`marmalade identity <domain>`", "never call it a pass", "writes nothing"):
            self.assertIn(said, check)

    def test_the_copy_names_its_commands_by_its_own_name(self):
        """The directory lists this copy as `marmalade-ai-visibility`, so a command is /marmalade-ai-visibility:NAME here and /marmalade:NAME
        in plugin/."""
        self.assertEqual(pd.PREFIX.sub(f"/{pd.NAME}:", "run `/marmalade:site-check`"), "run `/marmalade-ai-visibility:site-check`")
        self.assertFalse([rel for rel, text in pd.current().items() if "/marmalade:" in text])
        self.assertIn("`/marmalade-ai-visibility:site-check`", pd.build()["README.md"])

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

    def test_the_copy_keeps_only_the_free_site_checks(self):
        """The directory's automatic review refused every version with the paid scans, keys, project setup or changes
        to a site's code in it, so the copy keeps the checks that only read the site."""
        for text in ("marmalade fix acme.example --repo ../site --dry-run", "their Treg key", "a key goes in the project's .env",
                     "`marmalade -C ~/m init --no-agents`", "run `marmalade scan`", "add `--kit fixes`"):
            self.assertTrue(pd.TRIMMED.search(text), text)
        for text in ("marmalade audit acme.example --all", "no account, no key", "marmalade twins acme.example --check",
                     "marmalade identity acme.example --no-lookups"):
            self.assertIsNone(pd.TRIMMED.search(text), text)
        for rel, text in pd.current().items():
            self.assertIsNone(pd.TRIMMED.search(text), rel)
            for name in ("ai-visibility-tracking", "ai-bot-traffic", "ai-markdown-twins", "ai-webmaster-reports", "/marmalade-ai-visibility:setup"):
                self.assertNotIn(name, text, rel)
        self.assertTrue(set(pd.build()) | {"commands/site-check.md"} >= set(pd.current()))


if __name__ == "__main__":
    unittest.main()
