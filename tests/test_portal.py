"""The client portal: a page per client, stable unguessable links, nothing secret inside the published folder."""
try:
    import tidy  # noqa: F401
except ImportError:
    from tests import tidy  # noqa: F401
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from marmalade import cli
from marmalade.agency import demo as agency_demo
from marmalade.agency import portal, workspace


def run(*argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
        code = cli.main([str(a) for a in argv])
    return code, out.getvalue()


class Portal(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        agency_demo.build(self.root)
        self.agency = workspace.load(self.root)

    def test_a_page_per_client_with_stable_links(self):
        made = portal.build(self.agency)
        self.assertGreaterEqual(len(made), 5)
        first = {c.folder: key for c, key, _ in made}
        again = {c.folder: key for c, key, _ in portal.build(workspace.load(self.root))}
        self.assertEqual(first, again)
        c, key, dest = made[0]
        page = (dest / "index.html").read_text(encoding="utf-8")
        self.assertIn(c.name, page)
        self.assertIn('name="robots" content="noindex,nofollow"', page)
        self.assertRegex(key, r"-[0-9a-f]{16}$")

    def test_the_published_folder_holds_no_list_of_links(self):
        portal.build(self.agency)
        published = {p.name for p in (self.root / "portal").rglob("*")}
        self.assertNotIn("portal-keys.json", published)
        self.assertNotIn(portal.KEYS, published)
        self.assertTrue((self.root / portal.KEYS).exists())
        self.assertIn("Disallow: /", (self.root / "portal" / "robots.txt").read_text(encoding="utf-8"))

    def test_rotate_gives_a_new_link_and_removes_the_old(self):
        made = portal.build(self.agency)
        c, old, _ = made[0]
        code, out = run("-C", self.root, "agency", "portal", "--rotate", c.name, "--url", "https://portal.agency.example/")
        self.assertEqual(code, 0)
        new = json.loads((self.root / portal.KEYS).read_text(encoding="utf-8"))[c.folder]
        self.assertNotEqual(new, old)
        self.assertFalse((self.root / "portal" / old).exists())
        self.assertIn(f"https://portal.agency.example/{new}/", out)
        self.assertIn("(new link)", out)
        code, out = run("-C", self.root, "agency", "portal")                  # the address is remembered
        self.assertIn("https://portal.agency.example/", out)

    def test_an_unknown_client_to_rotate_says_so(self):
        with self.assertRaises(SystemExit) as e:
            run("-C", self.root, "agency", "portal", "--rotate", "nobody")
        self.assertIn("No client 'nobody'", str(e.exception))


if __name__ == "__main__":
    unittest.main()
