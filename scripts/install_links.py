#!/usr/bin/env python3
"""One-click install links for the MCP server, all made from the one setting in SERVER.

    python3 scripts/install_links.py            # print the block
    python3 scripts/install_links.py --write    # put it between the markers in docs/install.md
    python3 scripts/install_links.py --check    # exit 1 when docs/install.md is out of step

A link cannot know which folder your project is in, so the setting names none.
Each link format was read from the client's own docs on the date beside it.
"""
import base64
import json
import sys
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent.parent
DOC = ROOT / "docs" / "install.md"
START, END = "<!-- install-links:start -->", "<!-- install-links:end -->"
NAME = "marmalade"
SERVER = {"command": "uvx", "args": ["marmalade-ai", "mcp"]}
DESCRIPTION = "Track whether AI answers name your brand"


def _json(value):
    return json.dumps(value, separators=(",", ":"))


def _url(text):
    """Percent-encode everything but letters, digits and -._~, so no link holds a bracket, a quote or a space."""
    return quote(text, safe="")


def _base64(value):
    return _url(base64.b64encode(_json(value).encode()).decode())


def links():
    """-> [(client, link)]."""
    # https://cursor.com/docs/context/mcp/install-links 2026-12-27: base64 of the setting, then URL-encoded
    cursor = f"cursor://anysphere.cursor-deeplink/mcp/install?name={NAME}&config={_base64(SERVER)}"
    # https://code.visualstudio.com/api/extension-guides/ai/mcp 2026-12-27: URL-encoded JSON with the name inside
    vscode = f"vscode:mcp/install?{_url(_json({'name': NAME, **SERVER}))}"
    # https://lmstudio.ai/docs/app/mcp/deeplink 2026-12-27: base64 of the setting
    lmstudio = f"lmstudio://add_mcp?name={NAME}&config={_base64(SERVER)}"
    # documentation/docs/getting-started/using-extensions.md in block/goose 2026-12-27: one `arg` per argument
    goose = (f"goose://extension?cmd={SERVER['command']}" + "".join(f"&arg={_url(a)}" for a in SERVER["args"])
             + f"&id={NAME}&name={NAME}&description={_url(DESCRIPTION)}&timeout=300")
    # https://kiro.dev/docs/mcp/share/ 2026-12-27: URL-encoded JSON
    kiro = f"https://kiro.dev/launch/mcp/add?name={NAME}&config={_url(_json(SERVER))}"
    # the redirect page for a vscode: link, same VS Code page as above
    web = f"https://vscode.dev/redirect?url={_url(vscode)}"
    return [("VS Code", web), ("Kiro", kiro), ("Cursor", cursor), ("VS Code, without the web page", vscode), ("LM Studio", lmstudio), ("Goose", goose)]


def block():
    """The Markdown between the markers. A site such as GitHub opens only web links, so the others are shown to copy."""
    web = [f"- [Add to {name}]({link})" for name, link in links() if link.startswith("https://")]
    other = [f"{name}:\n\n```text\n{link}\n```" for name, link in links() if not link.startswith("https://")]
    return "\n".join([START, *web, "", "Copy one of these into your browser's address bar:", "", "\n\n".join(other), END])


def updated(text):
    """`text` with the block between its markers replaced."""
    head, rest = text.split(START, 1)
    return head + block() + rest.split(END, 1)[1]


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv == ["--write"]:
        DOC.write_text(updated(DOC.read_text(encoding="utf-8")), encoding="utf-8")
    elif argv == ["--check"]:
        if updated(DOC.read_text(encoding="utf-8")) != DOC.read_text(encoding="utf-8"):
            print("docs/install.md is out of step: run python3 scripts/install_links.py --write")
            return 1
    elif not argv:
        print(block())
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
