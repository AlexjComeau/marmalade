"""Build plugin-directory/ from plugin/: the same Claude Code plugin without the bundled MCP server.

The Claude plugin directory accepts a bundled local MCP server only from verified organizations, so the copy it
lists leaves .mcp.json out and says so. `marmalade connect` (and `marmalade start`) writes the server into each
project's own MCP settings, which is where the four commands find it. Edit plugin/, then run this script; a test
fails when the copy is out of step.

    python3 scripts/plugin_directory.py            # writes plugin-directory/
    python3 scripts/plugin_directory.py --check    # exit 1 if plugin-directory/ is not what plugin/ gives
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "plugin"
TARGET = ROOT / "plugin-directory"
NOTE = (" This copy, for the Claude plugin directory, ships without the bundled MCP server: `marmalade connect` writes it into "
        "each project's MCP settings.")
MCP_LINE = "Use the Marmalade MCP tools in this project."
MCP_LINE_HERE = (MCP_LINE + " This copy of the plugin has no server of its own: `marmalade connect` (or `marmalade start`) writes the "
                 "project's MCP settings, so if the tools are missing, run it and let Claude Code load the server.")
SETUP_LINE = "If the Marmalade MCP tools fail because this folder is not a project, step 2 or 3 has not run yet. Run it\nfirst."
SETUP_LINE_HERE = (SETUP_LINE + " This copy of the plugin has no bundled server: step 2 writes the project's MCP settings\n"
                   "(`marmalade connect` does the same on its own), and Claude Code asks once before loading them.")
README = """# Marmalade for the Claude plugin directory

The same plugin as [`../plugin/`](../plugin/), without the bundled MCP server (`.mcp.json`): the directory
accepts a bundled local server only from verified organizations. The four commands still use Marmalade's MCP
tools; `marmalade connect` writes the server into each project's own MCP settings, and `marmalade start` does
it while setting a project up.

To install the full plugin, with the server, from this repository's marketplace in one step:

```
/plugin install marmalade --marketplace AlexjComeau/marmalade
```

This folder is generated. Edit `plugin/`, then run `python3 scripts/plugin_directory.py`.
"""


def build():
    """-> {relative path: text} for every file the copy holds."""
    out = {}
    manifest = json.loads((SOURCE / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
    manifest["description"] = manifest["description"].rstrip() + NOTE
    out[".claude-plugin/plugin.json"] = json.dumps(manifest, indent=2, ensure_ascii=False) + "\n"
    for path in sorted(SOURCE.rglob("*")):
        rel = path.relative_to(SOURCE).as_posix()
        if path.is_dir() or rel.startswith((".claude-plugin/", ".codex-plugin/", ".cursor-plugin/")) or rel == ".mcp.json":
            continue
        text = path.read_text(encoding="utf-8")
        if rel.startswith("commands/"):
            text = text.replace(MCP_LINE, MCP_LINE_HERE).replace(SETUP_LINE, SETUP_LINE_HERE)
        out[rel] = text
    out["README.md"] = README
    return out


def current():
    """-> {relative path: text} for what plugin-directory/ holds now."""
    return {p.relative_to(TARGET).as_posix(): p.read_text(encoding="utf-8") for p in sorted(TARGET.rglob("*")) if p.is_file()} if TARGET.exists() else {}


def write(files):
    for rel, text in files.items():
        path = TARGET / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")
    for rel in set(current()) - set(files):
        (TARGET / rel).unlink()


def main(argv):
    want = build()
    if "--check" in argv:
        stale = sorted(set(want) ^ set(current())) + sorted(k for k in want if k in current() and current()[k] != want[k])
        if stale:
            print("plugin-directory/ is out of step with plugin/: " + ", ".join(stale) + ". Run python3 scripts/plugin_directory.py")
            return 1
        print("plugin-directory/ is in step with plugin/.")
        return 0
    write(want)
    print(f"Wrote {len(want)} files to {TARGET.relative_to(ROOT)}/.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
