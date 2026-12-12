"""The pitch deck: six slides from a pitched prospect's answers, free."""
try:
    import tidy  # noqa: F401
except ImportError:
    from tests import tidy  # noqa: F401
import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from marmalade import cli
from marmalade.agency import deck
from marmalade.agency import demo as agency_demo


class Deck(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = Path(tempfile.mkdtemp())
        agency_demo.build(cls.root)
        cls.site = next(p.name for p in (cls.root / "pitches").iterdir() if p.is_dir()).replace("-", ".", 1)

    def test_six_slides_with_the_leader_quotes_and_price(self):
        path, d = deck.write(self.root, self.site, "$1,500 a month")
        page = path.read_text(encoding="utf-8")
        self.assertEqual(page.count('<section class="slide">'), 6)
        self.assertIn(f"AI names {d['leader']} in", page)
        self.assertIn("<mark>", page)
        self.assertIn("$1,500 a month", page)
        self.assertIn("zoom:1!important", page)                     # printing ignores the screen fit
        self.assertNotIn("—", page)

    def test_no_price_says_how_to_add_one(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = cli.main(["-C", str(self.root), "agency", "deck", self.site])
        self.assertEqual(code, 0)
        self.assertIn("--price", out.getvalue())

    def test_a_prospect_not_pitched_yet(self):
        with self.assertRaises(SystemExit) as e:
            deck.write(self.root, "nobody.example")
        self.assertIn("marmalade agency pitch nobody.example", str(e.exception))


if __name__ == "__main__":
    unittest.main()
