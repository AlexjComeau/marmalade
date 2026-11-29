"""The agent skills in plugin/skills and the manifests that point Claude Code, Codex and `npx skills` at them.
They are text an agent follows, so every command they name must exist. No network, no spend."""
try:
    import tidy  # noqa: F401  (the run's temporary folders are removed when it ends)
except ImportError:                     # run as tests.test_x from the top folder
    from tests import tidy  # noqa: F401
import json
import re
import unittest
from pathlib import Path

from marmalade import __version__, cli

ROOT = Path(__file__).resolve().parent.parent
SKILLS = ROOT / "plugin" / "skills"


def frontmatter(text):
    """The simple YAML block at the top of a SKILL.md -> {key: value} for its top-level keys."""
    m = re.match(r"---\n(.*?)\n---\n", text, re.S)
    out = {}
    for line in (m.group(1).splitlines() if m else []):
        k, sep, v = line.partition(":")
        if sep and not line.startswith(" "):
            out[k.strip()] = v.strip().strip('"')
    return out, m


class Skills(unittest.TestCase):
    def test_every_skill_is_well_formed(self):
        found = sorted(p.parent.name for p in SKILLS.glob("*/SKILL.md"))
        self.assertGreaterEqual(len(found), 4)
        for name in found:
            text = (SKILLS / name / "SKILL.md").read_text(encoding="utf-8")
            meta, block = frontmatter(text)
            self.assertTrue(block, name)
            self.assertEqual(meta.get("name"), name)                        # the folder and the name agree
            self.assertRegex(name, r"^[a-z0-9]+(-[a-z0-9]+)*$")
            self.assertTrue(20 < len(meta.get("description", "")) <= 1024, name)
            self.assertIn(f"version: {__version__}", text, name)
            self.assertNotIn(chr(0x2014), text, name)                          # house style: no em dashes

    def test_every_command_a_skill_names_exists(self):
        commands = {name for _, group in cli.COMMANDS for name, _, _ in group}
        for path in SKILLS.glob("*/SKILL.md"):
            text = path.read_text(encoding="utf-8")
            code = re.findall(r"```[a-z]*\n(.*?)```", text, re.S) + re.findall(r"`([^`\n]+)`", text)
            named = [c for span in code for c in re.findall(r"(?<![/\w.-])marmalade(?: -C \S+)? ([a-z][a-z-]*)", span)]
            self.assertTrue(named, path.parent.name)
            for cmd in named:
                self.assertIn(cmd, commands, f"{path.parent.name} names `marmalade {cmd}`")

    def test_the_manifests_point_at_the_skills(self):
        load = lambda p: json.loads((ROOT / p).read_text(encoding="utf-8"))
        self.assertEqual(load("skills.sh.json")["paths"], ["./plugin/skills"])
        codex = load("plugin/.codex-plugin/plugin.json")
        self.assertTrue((ROOT / "plugin" / codex["skills"]).is_dir())
        self.assertEqual(codex["version"], __version__)
        market = load(".agents/plugins/marketplace.json")["plugins"][0]["source"]["path"]
        self.assertTrue((ROOT / market / ".codex-plugin" / "plugin.json").is_file())
        claude = load(".claude-plugin/marketplace.json")["plugins"][0]["source"]
        self.assertTrue((ROOT / claude / ".claude-plugin" / "plugin.json").is_file())
        self.assertTrue((ROOT / claude / "skills").is_dir())             # Claude Code loads plugin/skills by itself
        cursor = load("plugin/.cursor-plugin/plugin.json")
        self.assertEqual(cursor["version"], __version__)
        for key in ("skills", "commands", "mcpServers", "logo"):
            self.assertTrue((ROOT / "plugin" / cursor[key]).exists(), key)
        source = load(".cursor-plugin/marketplace.json")["plugins"][0]["source"]
        self.assertTrue((ROOT / source / ".cursor-plugin" / "plugin.json").is_file())


class ReadmeImages(unittest.TestCase):
    """GitHub picks the light or dark image from the device's own setting but colours the page from GitHub's theme,
    so the two can disagree. Every light and dark image the README shows carries its own background, so either one
    reads on either page."""
    def test_every_light_and_dark_image_has_its_own_background(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        pairs = re.findall(r'srcset="([^"]+-dark\.svg)">\s*<img src="([^"]+-light\.svg)"', readme)
        self.assertGreaterEqual(len(pairs), 8)                                       # the banner and seven diagrams
        for dark, light in pairs:
            for path, colour in ((dark, "#0d1117"), (light, "#ffffff")):
                svg = (ROOT / path).read_text(encoding="utf-8")
                self.assertIn(f'<rect class="bg" width="100%" height="100%" rx="16" fill="{colour}"/>', svg, path)
                self.assertLess(svg.index('class="bg"'), svg.index("<g") if "<g" in svg else len(svg), path)   # drawn first, under everything


if __name__ == "__main__":
    unittest.main()
