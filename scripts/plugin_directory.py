"""Keep plugin-directory/ in step with plugin/: the Claude Code plugin as the Claude plugin directory takes it.

The directory accepts a bundled local MCP server only from verified organizations, and refuses plugin text that
tells Claude or the user to add one, directly or through a command that writes one into the project (`init` and
`start` without --no-agents), or that gives the install command or address of the fuller plugin that has one. So the copy has no .mcp.json and its commands drive the `marmalade`
command line instead of MCP tools; they live in plugin-directory/commands/ and are written by hand. Its automatic
review also refused every version that had the paid scans, keys, project setup or changes to a site's code in it,
so the copy keeps only the free site checks: the skills in SKILLS and the commands in COMMANDS. Everything
else is derived from plugin/ by this script: the manifest (with its own name, its own description and no "mcp"
keyword), those skills, the logo and a README. The copy is named `marmalade-ai-visibility`, so its
commands start `/marmalade-ai-visibility:`. A test fails when the derived files are out of step, when a command
is not one of plugin/commands/, when a file names a command by the other plugin's prefix or names what the copy
leaves out, or when any file in the copy mentions a server.

    python3 scripts/plugin_directory.py            # refresh the derived files
    python3 scripts/plugin_directory.py --check    # exit 1 when something is out of step
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "plugin"
TARGET = ROOT / "plugin-directory"
OWN = "commands/"                                     # written by hand in plugin-directory/, not derived
NAME = "marmalade-ai-visibility"                      # the directory wants a name no other listing has or comes close to;
#                                                       `marmalade` is taken there, and it reads `marmalade-ai` as the same name
SHOWN = "Marmalade AI Visibility"                     # the listing's title: it says what this is, apart from any other Marmalade
PREFIX = re.compile(r"/marmalade:")                   # a command of the plugin/ folder, which this copy has under its own name
# "server logs" and "server-side rendering" in the skills are fine; a server to add, or MCP in any form, is not
FORBIDDEN = re.compile(r"(?i)\bmcp\b|\.mcp\.json|\bmcpServers\b|marmalade connect|\blocal server\b|\badds? (?:a|an|the) [a-z ]*server\b"
                       r"|agent settings|/plugin install|--marketplace|\.\./plugin")
# `init` and `start` write agent settings, which name a server, unless they are told not to
SETUP = re.compile(r"marmalade(?: -C \S+)? (?:init|start)\b[^`\n]*")
# The directory's automatic review refuses a plugin that runs a package through a launcher, writes a schedule
# or posts to a webhook, so this copy leaves those out. Each cut must match exactly once: when plugin/ changes,
# the build stops here instead of quietly keeping the text.
SKILLS = {"ai-crawler-check", "ai-identity-check"}      # free, no key, no project, and they only read the site
COMMANDS = {"site-check.md"}
DESCRIPTION = ("Free checks of whether AI crawlers such as GPTBot, ClaudeBot and PerplexityBot can read your site, and "
               "whether its home page tells AI which company runs it. Works through the marmalade command line, which "
               "you install yourself (its README says how): no account, no key, nothing paid.")
UVX = "With nothing installed (needs [uv](https://docs.astral.sh/uv/))"
CUTS = [
    ("skills/ai-identity-check/SKILL.md",
     UVX + ":\n\n```bash\nuvx --from marmalade-ai marmalade identity THEIR-SITE.com\n```\n\n", ""),
    ("skills/ai-identity-check/SKILL.md", " or which brands AI names (use ai-visibility-tracking).", " or which brands AI names."),
    ("skills/ai-crawler-check/SKILL.md",
     UVX + ":\n\n```bash\nuvx --from marmalade-ai marmalade audit THEIR-SITE.com\n```\n\n", ""),
    ("skills/ai-crawler-check/SKILL.md", re.compile(r"## Notice when it breaks\n\n.*?before those\.\n\n", re.S), ""),
    ("skills/ai-crawler-check/SKILL.md", "Also which pages AI cannot read, how the site compares with rivals, and being told when it breaks.",
     "Also which pages AI cannot read and how the site compares with rivals."),
    ("skills/ai-crawler-check/SKILL.md", " Not for reading server logs (use ai-bot-traffic) or for which brands AI names (use ai-visibility-tracking).",
     " Not for reading server logs or for which brands AI names."),
    ("skills/ai-crawler-check/SKILL.md", re.compile(r"When the user asks for the fixes as files, add `--kit fixes`\..*?changes nothing on the site\.\n\n", re.S), ""),
    ("skills/ai-crawler-check/SKILL.md", " The\n  ai-markdown-twins skill has the check and the host setup.\n",
     "\n  `marmalade twins THEIR-SITE.com --check` asks for up to three of them as GPTBot and writes nothing.\n"),
    ("skills/ai-crawler-check/SKILL.md", re.compile(r"## Put the fixes in the code\n\n.*?Run the audit again after the deploy\.\n\n", re.S), ""),
    ("skills/ai-crawler-check/SKILL.md", re.compile(r"\n## Then offer step 2\n.*", re.S), ""),
]
# what the cuts take out may not come back from plugin/ or the hand-written commands
LEFT_OUT = re.compile(r"\buvx\b|--launchd|--cron\b|--windows\b|watch --github|marmalade schedule|marmalade watch|\bwebhook", re.I)
# nor may the paid scans, keys, project setup or changes to the site's code
TRIMMED = re.compile(r"--kit\b|--repo\b|\btreg\b|\.env\b|\bkeys? (?:goes|go|in)\b|\bpaste\b"
                     r"|marmalade (?:-C \S+ )?(?:start|init|scan|run|draft|volume|webmaster|traffic|fix|why|brief|card)\b", re.I)
# the directory's checklist: a skill or command must not install a package; ask people in the README instead
INSTALL = re.compile(r"\b(?:pipx|pip|uv tool|npm|brew) install\b|\binstall with pipx\b", re.I)


def cut(rel, text):
    """Apply this file's cuts -> text; stops when a cut no longer matches exactly once."""
    for name, old, new in CUTS:
        if name != rel:
            continue
        hits = len(old.findall(text)) if isinstance(old, re.Pattern) else text.count(old)
        if hits != 1:
            raise SystemExit(f"{rel}: a cut matched {hits} times; update CUTS in scripts/plugin_directory.py")
        text = old.sub(new, text) if isinstance(old, re.Pattern) else text.replace(old, new)
    return text


README = """# Marmalade AI Visibility

Free checks of whether AI assistants can read your site before they answer: robots.txt rules, a CDN or firewall
that turns AI crawlers away, a missing llms.txt or sitemap, pages with no text before JavaScript runs, thin pages,
and whether the home page says which company runs the site. This plugin gives Claude two skills and one command,
`/marmalade-ai-visibility:site-check`, that run the `marmalade` command line and read what it prints.

## Try it

- "Can AI crawlers read my-site.com?"
- "Does my-site.com tell AI which company it is?"
- `/marmalade-ai-visibility:site-check my-site.com`

## What it runs

Every skill and the command here run one program, `marmalade`: the command line of the open-source
`marmalade-ai` package on PyPI. Its source is in this repository, under the MIT licence. It needs Python 3.12 or
newer and nothing else: it has no dependencies. The checks this plugin runs are free and need no account and no
key.

Install it yourself before you use the plugin. Claude does not install it for you:

```bash
pipx install marmalade-ai
```

This plugin has no hooks, no scripts and no background process, and it asks for no tools to be approved
ahead of time. Every instruction in it is in this folder's files. None is fetched from anywhere.

## What it changes on your machine

Nothing unless you ask. The checks print their results. A draft, such as an llms.txt or the home page's JSON-LD,
goes into a file only when you ask for one, and Claude changes your site's code only when you ask.

## What leaves your machine

Plain web requests to the site you name. To find sites that share its name, the identity check also tries that
name at other endings (.com, .ai, .io and so on); `--no-lookups` skips that. The requests carry the address and
a User-Agent, nothing else of yours. There is no Marmalade service, no account with the authors and no
telemetry. The full list of what Marmalade sends and stores is in
[PRIVACY.md](https://github.com/AlexjComeau/marmalade/blob/main/PRIVACY.md).

## How this folder is made

The two skills are the same as in the `plugin/` folder of this repository, with a few lines left out. The command
in `commands/` is written by hand. Everything else here is derived from `plugin/` by
`scripts/plugin_directory.py`: edit `plugin/`, then run the script.
"""


def build():
    """-> {relative path: text} for every derived file of the copy."""
    out = {}
    manifest = json.loads((SOURCE / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
    manifest = {"name": NAME, "displayName": SHOWN, **{k: v for k, v in manifest.items() if k not in ("name", "displayName")}}
    manifest["description"] = DESCRIPTION
    manifest["keywords"] = [k for k in manifest.get("keywords", []) if k.lower() != "mcp"]
    out[".claude-plugin/plugin.json"] = json.dumps(manifest, indent=2, ensure_ascii=False) + "\n"
    for path in sorted(SOURCE.rglob("*")):
        rel = path.relative_to(SOURCE).as_posix()
        kept = rel.startswith("assets/") or (rel.startswith("skills/") and rel.split("/")[1] in SKILLS)
        if path.is_file() and kept:
            out[rel] = cut(rel, PREFIX.sub(f"/{NAME}:", path.read_text(encoding="utf-8")))
    out["README.md"] = README
    return out


def current():
    """-> {relative path: text} for every file plugin-directory/ holds now."""
    return {p.relative_to(TARGET).as_posix(): p.read_text(encoding="utf-8") for p in sorted(TARGET.rglob("*")) if p.is_file()} if TARGET.exists() else {}


def problems():
    """What is out of step -> [message, ...]; empty when the copy is right."""
    want, have = build(), current()
    out = [f"{rel} is not what plugin/ gives" for rel in sorted(set(want) ^ {k for k in have if not k.startswith(OWN)})]
    out += [f"{rel} differs from what plugin/ gives" for rel in sorted(want) if rel in have and have[rel] != want[rel]]
    mine = sorted(k[len(OWN):] for k in have if k.startswith(OWN))
    theirs = {p.name for p in (SOURCE / "commands").iterdir() if p.is_file()}
    if mine != sorted(COMMANDS) or not COMMANDS <= theirs:
        out.append(f"commands/ holds {mine}; it should hold {sorted(COMMANDS)}, each one of plugin/commands/")
    gone = sorted({p.name for p in (SOURCE / "skills").iterdir() if p.is_dir()} - SKILLS) + sorted(f"/{NAME}:{c[:-3]}" for c in theirs - COMMANDS)
    for rel, text in sorted(have.items()):
        if (m := TRIMMED.search(text)):
            out.append(f"{rel} mentions {m.group(0)!r}: this copy keeps only the free site checks")
        out += [f"{rel} names {name}, which this copy leaves out" for name in gone if re.search(re.escape(name) + r"\b", text)]
        if PREFIX.search(text):
            out.append(f"{rel} names a command as /marmalade:, and in this copy it is /{NAME}:")
        if (m := FORBIDDEN.search(text)):
            out.append(f"{rel} mentions {m.group(0)!r}: the directory refuses plugin text that adds a server")
        if rel != "README.md" and (m := INSTALL.search(text)):
            out.append(f"{rel} mentions {m.group(0)!r}: in this copy only the README says how to install")
        if (m := LEFT_OUT.search(text)):
            out.append(f"{rel} mentions {m.group(0)!r}: this copy leaves launchers, schedules and webhooks out")
        for m in SETUP.finditer(text):
            if "--no-agents" not in m.group(0):
                out.append(f"{rel} runs {m.group(0).strip()!r} without --no-agents: it would write agent settings, which add a server")
    return out


def write(files):
    for rel, text in files.items():
        path = TARGET / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")
    for rel in set(current()) - set(files):
        if not rel.startswith(OWN):
            (TARGET / rel).unlink()


def main(argv):
    if "--check" not in argv:
        write(build())
    bad = problems()
    for line in bad:
        print(line)
    if bad:
        print("Fix the above; derived files are refreshed by running this script without --check.")
        return 1
    print("plugin-directory/ is in step with plugin/." if "--check" in argv else f"Refreshed {TARGET.relative_to(ROOT)}/; it is in step with plugin/.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
