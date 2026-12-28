"""Every install link decodes back to the one server setting, and none holds a character that breaks Markdown
or an HTML attribute."""
import base64
import json
import sys
import unittest
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

from tests import tidy  # noqa: F401  (sends temporary folders to one place and removes them)

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import install_links as il  # noqa: E402


def decode(link):
    """The setting a link carries, read the way its client's docs say the client reads it."""
    parts = urlsplit(link)
    if parts.scheme == "https" and parts.netloc == "vscode.dev":
        return decode(parse_qs(parts.query)["url"][0])
    if parts.scheme == "vscode":
        data = json.loads(unquote(parts.query))
        return data.pop("name"), data
    q = parse_qs(parts.query, strict_parsing=True)
    if parts.scheme == "goose":
        return q["id"][0], {"command": q["cmd"][0], "args": q["arg"]}
    config = q["config"][0]
    if parts.netloc != "kiro.dev":
        config = base64.b64decode(config, validate=True)
    return q["name"][0], json.loads(config)


class Links(unittest.TestCase):
    def test_every_link_decodes_to_the_one_setting(self):
        self.assertEqual(il.SERVER, {"command": "uvx", "args": ["marmalade-ai", "mcp"]})
        found = il.links()
        self.assertEqual({name.split(",")[0] for name, _ in found}, {"Cursor", "VS Code", "LM Studio", "Goose", "Kiro"})
        for name, link in found:
            with self.subTest(name):
                self.assertEqual(decode(link), ("marmalade", il.SERVER))

    def test_each_has_the_address_its_client_documents(self):
        starts = sorted(link.split("?")[0] for _, link in il.links())
        self.assertEqual(starts, ["cursor://anysphere.cursor-deeplink/mcp/install", "goose://extension", "https://kiro.dev/launch/mcp/add",
                                  "https://vscode.dev/redirect", "lmstudio://add_mcp", "vscode:mcp/install"])

    def test_no_link_breaks_markdown_or_html(self):
        for name, link in il.links():
            with self.subTest(name):
                self.assertEqual(set(link) & set(" \"'<>()[]{}`|\\^\n\t"), set())

    def test_base64_padding_and_plus_are_url_encoded(self):
        for name, link in il.links():
            if name in ("Cursor", "LM Studio"):
                self.assertEqual(set(link.split("config=")[1]) & set("+/="), set(), name)

    def test_the_doc_holds_what_the_script_makes(self):
        text = il.DOC.read_text(encoding="utf-8")
        self.assertEqual(il.updated(text), text, "run python3 scripts/install_links.py --write")
        for _, link in il.links():
            self.assertIn(link, text)


if __name__ == "__main__":
    unittest.main()
