"""Keep plugin-directory/ in step with plugin/: the Claude Code plugin as the Claude plugin directory takes it.

The directory accepts a bundled local MCP server only from verified organizations, and refuses plugin text that
tells Claude or the user to add one, directly or through a command that writes one into the project (`init` and
`start` without --no-agents), or that gives the install command or address of the fuller plugin that has one. So the copy has no .mcp.json and its commands drive the `marmalade`
command line instead of MCP tools; they live in plugin-directory/commands/ and are written by hand. Everything
else is derived from plugin/ by this script: the manifest (with its own name, its own description and no "mcp"
keyword), the skills, the logo and a README. The copy is named `marmalade-ai-visibility`, so its
commands start `/marmalade-ai-visibility:`. A test fails when the derived files are out of step, when the commands do not
match plugin/commands/ by name, when a file names a command by the other plugin's prefix, or when any file in the
copy mentions a server.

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
NOTE = " This copy, for the Claude plugin directory, works through the marmalade command line alone."
# "server logs" and "server-side rendering" in the skills are fine; a server to add, or MCP in any form, is not
FORBIDDEN = re.compile(r"(?i)\bmcp\b|\.mcp\.json|\bmcpServers\b|marmalade connect|\blocal server\b|\badds? (?:a|an|the) [a-z ]*server\b"
                       r"|agent settings|/plugin install|--marketplace|\.\./plugin")
# `init` and `start` write agent settings, which name a server, unless they are told not to
SETUP = re.compile(r"marmalade(?: -C \S+)? (?:init|start)\b[^`\n]*")
# The directory's automatic review refuses a plugin that runs a package through a launcher, writes a schedule
# or posts to a webhook, so this copy leaves those out. Each cut must match exactly once: when plugin/ changes,
# the build stops here instead of quietly keeping the text.
UVX = "With nothing installed (needs [uv](https://docs.astral.sh/uv/))"
CUTS = [
    ("skills/ai-identity-check/SKILL.md",
     UVX + ":\n\n```bash\nuvx --from marmalade-ai marmalade identity THEIR-SITE.com\n```\n\n", ""),
    ("skills/ai-markdown-twins/SKILL.md", UVX + ", put `uvx --from marmalade-ai` in front.\n\n", ""),
    ("skills/ai-crawler-check/SKILL.md",
     UVX + ":\n\n```bash\nuvx --from marmalade-ai marmalade audit THEIR-SITE.com\n```\n\n", ""),
    ("skills/ai-crawler-check/SKILL.md", re.compile(r"## Notice when it breaks\n\n.*?before those\.\n\n", re.S), ""),
    ("skills/ai-visibility-tracking/SKILL.md", " Switching on `marmalade schedule` starts paid scans too.", ""),
    ("skills/ai-visibility-tracking/SKILL.md",
     re.compile(r"If it is missing, give the user the install line,\n   `pipx install marmalade-ai` \(Python 3\.12 or newer, nothing else\), and\n"
                r"   wait\. To try it with nothing installed \(needs uv\): `uvx --from marmalade-ai marmalade demo`\."),
     "If it is missing, tell the user it has to be\n   installed first, as the plugin's README says, and wait."),
    ("skills/ai-visibility-tracking/SKILL.md",
     re.compile(r"\*\*Share and repeat\.\*\* (`marmalade card` draws a \"who AI names\" image to post\.) `marmalade schedule`\n.*?or wait for their yes\.", re.S),
     r"**Share.** \1"),
]
# what the cuts take out may not come back from plugin/ or the hand-written commands
LEFT_OUT = re.compile(r"\buvx\b|--launchd|--cron\b|--windows\b|watch --github|marmalade schedule|marmalade watch|\bwebhook", re.I)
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

Marmalade shows which brands ChatGPT, Gemini, Perplexity, Google's AI answers, Copilot and Claude name for your
buyers' questions, whether AI bots can read your site, and which pages to write next. This plugin gives Claude seven
skills and seven commands that work through the `marmalade` command line: they run it in your project folder and
read its `--json` output.

Its commands start `/marmalade-ai-visibility:`.

## Try it

- "Can AI crawlers read my-site.com?" This one is free and needs no account and no key.
- "Which AI bots visited my site this month? My server logs are in ~/logs."
- "Which brands does AI name when buyers ask about my category?" Claude sets up a project and gives the price of a
  first scan before anything is spent.

## What it runs

Every skill and command here runs one program, `marmalade`: the command line of the open-source `marmalade-ai`
package on PyPI. Its source is in this repository, under the MIT licence. It needs Python 3.12 or newer and nothing
else: it has no dependencies.

Install it yourself before you use the plugin. Claude does not install it for you:

```bash
pipx install marmalade-ai
```

This plugin has no hooks, no scripts, no background process and no schedule, and it asks for no tools to be approved ahead of
time. Every instruction in it is in this folder's files. None is fetched from anywhere.

## What it changes on your machine

- **A project folder you choose.** `marmalade.toml`, `facts.md`, `.env`, `marmalade.db`, `briefs/`, `drafts/` and
  the report file. Delete the folder and what Marmalade stored for the project is gone.
- **Your keys.** A key goes in the project's `.env`, which you write yourself or fill in from your own terminal with
  the typing hidden. Claude is told never to ask for a key in the chat. Your Treg key goes to treg.to only, and your
  router's key to the router's address only.
- **Your site's repository, only when you ask.** `marmalade fix --repo DIR` writes files such as `robots.txt` and
  `llms.txt` into the repository you name, on a new git branch. It never commits or pushes. Claude runs it with
  `--dry-run` first and shows you what it would write.

## What leaves your machine

Marmalade runs on your machine. There is no Marmalade service, no account with the authors and no telemetry. The
skills and commands here run the `marmalade` command line, and what that sends depends on the command:

- **A site check** (`audit`, `identity`, `twins`, `llms-txt`, `robots`): plain web requests to the site you name.
  They carry the address and a User-Agent, nothing else of yours.
- **Bot traffic** (`traffic`): it reads the server logs you point it at, on your machine, and does not send them.
  It downloads the address lists that OpenAI, Anthropic, Perplexity, Mistral, DuckDuckGo, Common Crawl, Amazon and
  Google publish for their bots, and keeps counts for each bot and page, never a visitor's address.
- **A brief or a draft check** (`why`, `brief`, `check`): plain web requests to the public pages the answers cite.
- **A scan, search volume or a first draft** (`scan`, `run`, `volume`, `draft`): paid, and run only on your yes.
  Your questions, your brand and your competitors' names go to the coding agent on your machine, to the router you
  set, or to Treg (treg.to), which passes them to the AI engine you chose, or to DataForSEO for search volume. A
  draft also sends the page's brief and your facts file.

Everything Marmalade keeps is in the project folder on your machine. The full list of what is sent and stored is in
[PRIVACY.md](https://github.com/AlexjComeau/marmalade/blob/main/PRIVACY.md).

## How this folder is made

The skills are the same seven as the `plugin/` folder of this repository. The commands in `commands/` are written by
hand. Everything else here is derived from `plugin/` by `scripts/plugin_directory.py`: edit `plugin/`, then run the
script.
"""


def build():
    """-> {relative path: text} for every derived file of the copy."""
    out = {}
    manifest = json.loads((SOURCE / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
    manifest = {"name": NAME, "displayName": SHOWN, **{k: v for k, v in manifest.items() if k not in ("name", "displayName")}}
    described = manifest["description"].rstrip()
    said = "Needs the marmalade command, which you install with pipx (see the project page)."
    if described.count(said) != 1:
        raise SystemExit("plugin/'s description changed; update the install sentence in scripts/plugin_directory.py")
    manifest["description"] = described.replace(said, "Needs the marmalade command line (its README says how to install it).") + NOTE
    manifest["keywords"] = [k for k in manifest.get("keywords", []) if k.lower() != "mcp"]
    out[".claude-plugin/plugin.json"] = json.dumps(manifest, indent=2, ensure_ascii=False) + "\n"
    for path in sorted(SOURCE.rglob("*")):
        rel = path.relative_to(SOURCE).as_posix()
        if path.is_file() and (rel.startswith("skills/") or rel.startswith("assets/")):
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
    theirs = sorted(p.name for p in (SOURCE / "commands").iterdir() if p.is_file())
    if mine != theirs:
        out.append(f"commands/ holds {mine}, plugin/commands/ holds {theirs}")
    for rel, text in sorted(have.items()):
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
