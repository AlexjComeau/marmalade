"""The HTML pages can be read, reached and used: colour contrast, names for controls and charts, table headers,
keyboard reach, reduced motion and narrow screens. Every page is built from made-up data: no network, no spend."""
try:
    import tidy  # noqa: F401  (the run's temporary folders are removed when it ends)
except ImportError:                     # run as tests.test_x from the top folder
    from tests import tidy  # noqa: F401
import datetime
import re
import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path
from unittest import mock

from marmalade import card, config, demo, metrics, monthly, overview, report, research, share
from marmalade.agency import deck, hq, pitch, portal, prospects, workspace
from marmalade.agency import demo as agency_demo

PAGES = {}
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}


def setUpModule():
    for target in ("_get", "_resolve"):
        patcher = mock.patch.object(research, target, side_effect=AssertionError("no network in tests"))
        patcher.start()
        unittest.addModuleCleanup(patcher.stop)
    today = datetime.date.today()
    root = Path(tempfile.mkdtemp())
    agency_demo.build(root, today=today)
    agency = workspace.load(root)
    PAGES["hq"] = hq.render(hq.collect(agency, today=today), agency)
    PAGES["portal"] = (portal.build(agency, today=today)[0][2] / "index.html").read_text(encoding="utf-8")

    folder = Path(tempfile.mkdtemp())
    cfg, conn = demo.build(folder)
    try:
        m = metrics.compute(conn, cfg, 30, with_picks=True)     # as the report asks, so the page holds every section
        brand = {"name": "Northlight Growth", "contact": "hello@northlight.example"}
        site = config.rows(conn, "select * from site order by ok, key")
        actions = [a for a in research.plan(conn) if a["status"] == "open"]
        PAGES["report"] = report.render(m, research.plan(conn), [])
        PAGES["app"] = report.render(m, research.plan(conn), site, live={"token": "made-up", "notice": "Marked doing: a made-up action", "scan": (72, 0.28)})
        PAGES["monthly"] = monthly.render(monthly.build(conn, cfg), brand)
        PAGES["card"] = card.page(*card.svg(m, cfg), "Who AI names")
        PAGES["pitch"] = pitch.render(cfg, m, site, actions, brand, agency)
        PAGES["leads"] = prospects.render({"category": "bakeries", "city": "Springfield"}, prospects.leads(conn, cfg), brand)
        svg, alt = share.win_svg(share.wins(conn, cfg)[0], cfg)
        moving, moving_alt = share.chart_svg(m, cfg, "Lumen over time")
        PAGES["share"] = share.gallery([(svg, alt, {"SVG": "win.svg"}), (moving, moving_alt, {"SVG": "trend.svg"})], "Lumen: new in AI answers", "Two cards.")
    finally:
        conn.close()
    PAGES["overview"] = overview.render(overview.collect([folder], 30), 30)
    PAGES["deck"] = deck.render(deck.gather(folder), brand, "$2,000")


class Node:
    def __init__(self, tag, attrs, parent=None):
        self.tag, self.attrs, self.parent, self.children, self.data = tag, attrs, parent, [], ""

    def walk(self):
        yield self
        for child in self.children:
            yield from child.walk()

    def above(self):
        node = self.parent
        while node:
            yield node
            node = node.parent

    def classes(self):
        return (self.attrs.get("class") or "").split()

    def name(self):
        """What a screen reader calls this element."""
        if self.attrs.get("aria-hidden") == "true":
            return ""
        if self.attrs.get("aria-label"):
            return self.attrs["aria-label"]
        if self.tag == "img":
            return self.attrs.get("alt") or ""
        if self.tag == "#text":
            return self.data.strip()
        return " ".join(filter(None, (c.name() for c in self.children)))


class Tree(HTMLParser):
    def __init__(self, page):
        super().__init__()
        self.root = self.here = Node("#root", {})
        self.feed(page)

    def handle_starttag(self, tag, attrs):
        node = Node(tag, dict(attrs), self.here)
        self.here.children.append(node)
        if tag not in VOID:
            self.here = node

    def handle_startendtag(self, tag, attrs):
        self.here.children.append(Node(tag, dict(attrs), self.here))

    def handle_endtag(self, tag):
        node = self.here
        while node.parent and node.tag != tag:
            node = node.parent
        if node.parent:
            self.here = node.parent

    def handle_data(self, data):
        node = Node("#text", {}, self.here)
        node.data = data
        self.here.children.append(node)


def tree(page):
    return Tree(PAGES[page]).root


def every(tag, page):
    return [n for n in tree(page).walk() if n.tag == tag]


def styles(page):
    return " ".join(re.findall(r"<style>(.*?)</style>", PAGES[page], re.S))


def tokens(css):
    """-> the colour tokens of a stylesheet, {"light": {...}, "dark": {...}}; print rules are left out."""
    css = re.sub(r"@media print\{:root\{[^}]*\}", "", css)
    light, dark = {}, {}
    for scheme, body in re.findall(r"(@media \(prefers-color-scheme:dark\)\{)?:root\{([^}]*)\}", css):
        (dark if scheme else light).update(re.findall(r"(--[\w-]+):([^;]+)", body))
    return {"light": light, "dark": {**light, **dark}}


def rgb(colour, under=None):
    """#rrggbb, or rgba() laid over `under`, as three numbers 0-255."""
    if colour.startswith("#"):
        return [int(colour[i:i + 2], 16) for i in (1, 3, 5)]
    *top, alpha = [float(x) for x in colour[colour.index("(") + 1:-1].split(",")]
    return [alpha * a + (1 - alpha) * b for a, b in zip(top, under)]


def contrast(a, b):
    """WCAG contrast ratio of two colours from `rgb`."""
    def lum(c):
        r, g, b_ = [v / 255 / 12.92 if v / 255 <= 0.04045 else ((v / 255 + 0.055) / 1.055) ** 2.4 for v in c]
        return 0.2126 * r + 0.7152 * g + 0.0722 * b_
    hi, lo = sorted((lum(a), lum(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


class Contrast(unittest.TestCase):
    """Normal text needs 4.5:1 and the accent, used for large type and focus rings, 3:1, in both colour schemes."""

    def check(self, css, pairs, least=4.5):
        for scheme, t in tokens(css).items():
            for text, surface in pairs:
                under = rgb(t["--surface"])
                with self.subTest(scheme=scheme, text=text, on=surface):
                    self.assertGreaterEqual(contrast(rgb(t[text]), rgb(t[surface], under)), least)

    def test_text_colours_read_on_the_page_and_on_cards(self):
        self.check(report.CSS, [(t, s) for t in ("--ink", "--ink2", "--muted", "--accent-text", "--good", "--bad")
                                for s in ("--page", "--surface")])

    def test_text_on_chips_and_the_good_chip_reads(self):
        self.check(report.CSS, [("--ink", "--chip"), ("--ink2", "--chip"), ("--accent-text", "--chip"), ("--good", "--good-bg")])

    def test_text_on_the_bad_chip_reads(self):
        self.check(report.CSS, [("--bad", "--bad-bg")])

    def test_the_accent_shows_against_the_page_and_cards(self):
        self.check(report.CSS, [("--accent", "--page"), ("--accent", "--surface")], least=3)

    def test_hq_status_colours_read_on_the_page_and_on_cards(self):
        css = report.CSS + hq.EXTRA_CSS
        self.check(css, [(t, s) for t in ("--warn", "--ok") for s in ("--page", "--surface")])

    def test_hq_chart_labels_read_over_the_tinted_half(self):
        tint = float(re.search(r"\.chart \.zone\{fill:var\(--bad\);fill-opacity:([\d.]+)", hq.EXTRA_CSS)[1])
        for scheme, t in tokens(report.CSS + hq.EXTRA_CSS).items():
            behind = [tint * a + (1 - tint) * b for a, b in zip(rgb(t["--bad"]), rgb(t["--surface"]))]
            with self.subTest(scheme=scheme):
                self.assertGreaterEqual(contrast(rgb(t["--muted"]), behind), 4.5)

    def test_the_default_deck_colour_reads_as_small_text_on_a_white_slide(self):
        page = deck.render(deck_data(), {})
        colour = re.search(r":root\{--accent:#\w+;--accent-text:(#\w+)\}", page)[1]
        self.assertGreaterEqual(contrast(rgb(colour), rgb("#ffffff")), 4.5)


def deck_data():
    folder = Path(tempfile.mkdtemp())
    demo.build(folder)[1].close()
    return deck.gather(folder)


class EveryPage(unittest.TestCase):
    def each(self):
        for page in PAGES:
            with self.subTest(page=page):
                yield page

    def test_states_its_language_title_width_and_one_main_heading(self):
        for page in self.each():
            self.assertTrue(every("html", page)[0].attrs.get("lang"))
            self.assertTrue([t for t in every("title", page) if not any(a.tag == "svg" for a in t.above()) and t.name()])
            self.assertIn("viewport", [m.attrs.get("name") for m in every("meta", page)])
            self.assertEqual(len(every("h1", page)), 1)

    def test_links_and_buttons_have_names(self):
        for page in self.each():
            for n in every("a", page) + every("button", page):
                if not any(a.attrs.get("aria-hidden") == "true" for a in (n, *n.above())):
                    self.assertTrue(n.name(), f"<{n.tag} {n.attrs}>")

    def test_fields_have_labels(self):
        for page in self.each():
            labelled = {n.attrs.get("for") for n in every("label", page)}
            for n in [i for i in every("input", page) if i.attrs.get("type") != "hidden"] + every("select", page) + every("textarea", page):
                self.assertTrue(n.attrs.get("aria-label") or n.attrs.get("id") in labelled - {None}
                                or any(a.tag == "label" for a in n.above()), n.attrs)

    def test_charts_are_described_or_hidden(self):
        for page in self.each():
            for svg in every("svg", page):
                around = (svg, *svg.above())
                self.assertTrue(any(a.attrs.get("aria-hidden") == "true" or (a.attrs.get("role") == "img" and a.attrs.get("aria-label"))
                                    for a in around), svg.attrs)

    def test_images_have_alt_text(self):
        for page in self.each():
            for img in every("img", page):
                self.assertIn("alt", img.attrs)

    def test_tables_have_header_cells(self):
        for page in self.each():
            for table in every("table", page):
                self.assertTrue([n for n in table.walk() if n.tag == "th"], table.name()[:80])

    def test_wide_tables_scroll_inside_the_page(self):
        for page in self.each():
            for table in every("table", page):
                columns = max(sum(c.tag in ("th", "td") for c in row.children) for row in table.walk() if row.tag == "tr")
                if columns > 3:
                    self.assertTrue(any("scroll" in a.classes() for a in table.above()), table.name()[:80])

    def test_the_tab_order_follows_the_page(self):
        for page in self.each():
            for n in tree(page).walk():
                self.assertLessEqual(int(n.attrs.get("tabindex") or 0), 0, n.attrs)

    def test_only_real_controls_are_clickable(self):
        for page in self.each():
            for n in tree(page).walk():
                if "onclick" in n.attrs:
                    self.assertIn(n.tag, ("a", "button", "input"))

    def test_css_motion_can_be_turned_off(self):
        for page in self.each():
            if re.search(r"(?<![-\w])(animation|transition):", styles(page)):
                self.assertIn("prefers-reduced-motion", styles(page))


class HQ(unittest.TestCase):
    def test_a_board_card_takes_focus_and_then_shows_its_command(self):
        cards = [n for n in tree("hq").walk() if "kb-card" in n.classes()]
        self.assertTrue(cards)
        for work in cards:
            self.assertEqual(work.attrs.get("tabindex"), "0")
            self.assertIn("marmalade -C", work.attrs["title"])
        self.assertIn(".kb-card:focus::after{content:attr(title)", styles("hq"))

    def test_each_row_of_the_engine_grid_is_named_by_a_header(self):
        grid = next(t for t in every("table", "hq") if "hm" in t.classes())
        rows = [n for n in grid.walk() if n.tag == "tr"][1:]
        self.assertTrue(rows)
        for row in rows:
            self.assertEqual((row.children[0].tag, row.children[0].attrs.get("scope")), ("th", "row"))


class Motion(unittest.TestCase):
    def test_the_share_page_holds_its_moving_chart_still_when_asked(self):
        self.assertIn("<animate", PAGES["share"])
        self.assertRegex(PAGES["share"], r"prefers-reduced-motion:reduce\)'\)\.matches\)[\s\S]*pauseAnimations")

    def test_the_deck_jumps_between_slides_without_gliding_when_asked(self):
        self.assertRegex(PAGES["deck"], r"prefers-reduced-motion:reduce\)'\)\.matches\?'auto':'smooth'")


if __name__ == "__main__":
    unittest.main()
