"""The shareable card: the command, the SVG, the page, and hostile brand names. No network."""
try:
    import tidy  # noqa: F401  (the run's temporary folders are removed when it ends)
except ImportError:                     # run as tests.test_x from the top folder
    from tests import tidy  # noqa: F401
import contextlib
import io
import json
import re
import tempfile
import unittest
from pathlib import Path
from xml.dom import minidom

from marmalade import card, cli, config, demo, metrics

HOSTILE = '<script>&"x"'


def run(*argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = cli.main(list(argv))
    return code, out.getvalue()


def bars(svg_text):
    """The fill of every bar, in order."""
    return re.findall(r'<path d="M330,[^"]* Z" fill="(#\w+)"/>', svg_text)


class Card(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.cfg, conn = demo.build(self.dir)
        self.m = metrics.compute(conn, self.cfg, 30)
        conn.close()
        self.top = [s["brand"] for s in self.m["board"] if s["named"]]

    def read(self, ext, stem="marmalade-card"):
        return (self.dir / f"{stem}.{ext}").read_text(encoding="utf-8")

    def test_command_writes_both_files(self):
        code, out = run("-C", str(self.dir), "card")
        self.assertEqual(code, 0)
        self.assertTrue((self.dir / "marmalade-card.svg").exists() and (self.dir / "marmalade-card.html").exists())
        self.assertIn("marmalade-card.svg", out)
        self.assertIn("Open marmalade-card.html and press Download PNG to post it.", out)
        run("-C", str(self.dir), "card", "--out", "mine", "--rows", "3")
        self.assertEqual(len(bars(self.read("svg", "mine"))), 3)

    def test_svg_parses_and_names_the_top_brands(self):
        run("-C", str(self.dir), "card")
        text = self.read("svg")
        minidom.parseString(text)
        for brand in self.top[:4]:
            self.assertIn(f">{brand}</text>", text)
        self.assertIn("Who AI names when buyers ask", text)
        self.assertIn("The open source AI visibility tracker", text)
        self.assertIn(card.LOGO_PATHS.replace("currentColor", card.ORANGE), text)     # the logo, not the jar alone

    def test_highlight_marks_only_the_own_brand(self):
        svg_text, alt = card.svg(self.m, self.cfg)
        fills = bars(svg_text)
        self.assertIn(card.ORANGE, fills)
        self.assertIn(card.RIVAL, fills)
        self.assertLess(fills.count(card.ORANGE), len(fills))
        self.assertIn(alt, svg_text.replace("&#x27;", "'"))

    def test_own_brand_outside_the_top_rows_replaces_the_last_row(self):
        named = [s for s in self.m["board"] if s["named"]]
        own = next(s for s in named if s["own"])
        m = dict(self.m, board=[s for s in named if not s["own"]] + [own])      # own brand ranked last
        svg_text, _ = card.svg(m, self.cfg, rows=3)
        fills = bars(svg_text)
        self.assertEqual(len(fills), 3)
        self.assertEqual(fills, [card.RIVAL, card.RIVAL, card.ORANGE])
        self.assertIn(f">{self.cfg.brand.name}</text>", svg_text)

    def test_no_highlight_makes_every_bar_orange(self):
        run("-C", str(self.dir), "card", "--no-highlight")
        fills = bars(self.read("svg"))
        self.assertTrue(fills)
        self.assertEqual(set(fills), {card.ORANGE})

    def test_hostile_brand_is_escaped_in_both_files(self):
        toml = self.dir / config.CONFIG
        toml.write_text(toml.read_text(encoding="utf-8").replace('name = "Lumen"', 'name = "<script>&\\"x\\""', 1), encoding="utf-8")
        conn = config.db(self.dir)
        for row in conn.execute("select id, brands from answers").fetchall():
            conn.execute("update answers set brands = ? where id = ?", (row[1].replace("Lumen", HOSTILE.replace('"', '\\"')), row[0]))
        conn.commit()
        conn.close()
        run("-C", str(self.dir), "card", "--title", "A <b>&\"title\"", "--about", "<i>things</i>")
        for ext in ("svg", "html"):
            text = self.read(ext)
            self.assertNotIn("<script>&", text)
            self.assertNotIn("<b>&", text)
            self.assertNotIn("<i>things", text)
            self.assertIn("&lt;script&gt;&amp;", text)
        minidom.parseString(self.read("svg"))
        self.assertNotIn("<script>&", self.read("html").split("<script>")[0])

    def test_longer_title_gets_a_smaller_font(self):
        size = lambda t: int(re.search(r'<text x="60" y="104" font-size="(\d+)"', card.svg(self.m, self.cfg, title=t)[0]).group(1))
        self.assertEqual(size("Who AI names"), 50)
        self.assertLess(size("Who AI names when product teams ask about analytics and replay"), size("Who AI names when buyers ask"))

    def test_page_has_the_button_and_the_card(self):
        run("-C", str(self.dir), "card")
        html_text = self.read("html")
        self.assertIn("Download PNG", html_text)
        self.assertIn('var name = "marmalade-card";', html_text)
        self.assertIn('download="marmalade-card.svg"', html_text)
        self.assertIn('document.getElementById("svg").href', html_text)   # the SVG as written, so a no-break space cannot break the PNG
        self.assertIn("toBlob", html_text)
        self.assertIn(self.read("svg").strip().split(">", 1)[0], html_text)      # the SVG is embedded
        self.assertIn("Download SVG", html_text)
        self.assertNotRegex(html_text, r'(src|href)="https?://')

    def test_about_names_the_topics_of_the_answers_counted(self):
        svg_text, alt = card.svg(self.m, self.cfg)
        busiest = sorted(self.m["topics"], key=lambda t: (-t["answers"], t["topic"]))
        self.assertIn(busiest[0]["topic"], alt)                 # as written, busiest first
        if len(busiest) > 3:
            self.assertIn(f"and {len(busiest) - 3} more topic", alt)

    def test_the_date_is_when_the_answers_were_asked(self):
        m = dict(self.m, trend=[{"day": "2026-11-02"}, {"day": "2026-11-14"}], latest={"day": "2026-11-14", "answers": {}}, to="2026-11-30")
        self.assertIn("2 November to 14 November 2026", card.svg(m, self.cfg)[1])
        one = dict(m, trend=[{"day": "2026-11-14"}])
        self.assertIn(", 14 November 2026.", card.svg(one, self.cfg)[1])

    def test_a_long_name_shrinks_then_is_cut_short(self):
        board = [dict(self.m["board"][0], brand="Microsoft Dynamics 365 Sales", own=False, named=True, visibility=0.5),
                 dict(self.m["board"][0], brand="An Extremely Long Product Name That Goes On And On", own=False, named=True, visibility=0.4)]
        svg_text, _ = card.svg(dict(self.m, board=board), self.cfg, highlight=False)
        sizes = [int(x) for x in re.findall(r'text-anchor="end" font-size="(\d+)"', svg_text)]
        self.assertTrue(16 <= sizes[0] < 26 and sizes[1] == 16, sizes)
        self.assertIn("Microsoft Dynamics 365 Sales", svg_text)
        self.assertIn("\u2026", svg_text)

    def test_nothing_named_and_unknown_engines(self):
        nobody = [dict(s, named=False, visibility=0.0) for s in self.m["board"]]
        with self.assertRaises(SystemExit):
            card.svg(dict(self.m, board=nobody), self.cfg, highlight=False)
        odd = dict(self.m, engines=self.m["engines"] + [dict(self.m["engines"][0], engine="newengine")])
        self.assertIn("newengine", card.svg(odd, self.cfg)[1])

    def test_out_takes_a_folder_or_an_extension_and_names_the_downloads(self):
        self.assertEqual(run("-C", str(self.dir), "card", "--out", "cards/q4.svg")[0], 0)
        self.assertTrue((self.dir / "cards" / "q4.svg").exists())
        page_text = (self.dir / "cards" / "q4.html").read_text(encoding="utf-8")
        self.assertIn('download="q4.svg"', page_text)
        self.assertIn('var name = "q4";', page_text)
        with self.assertRaises(SystemExit):
            run("-C", str(self.dir), "card", "--out", " ")

    def test_no_answers_says_to_scan(self):
        d = tempfile.mkdtemp()
        run("-C", d, "init")
        with self.assertRaises(SystemExit) as stop:
            run("-C", d, "card")
        self.assertIn("marmalade scan", str(stop.exception))
        self.assertFalse((Path(d) / "marmalade-card.svg").exists())


if __name__ == "__main__":
    unittest.main()
