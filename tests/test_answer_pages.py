"""The Pages site: every page builds, carries what a reader and an engine need, and stays clean."""
try:
    import tidy  # noqa: F401
except ImportError:
    from tests import tidy  # noqa: F401
import html
import importlib.util
import json
import re
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("answer_pages", ROOT / "scripts" / "answer_pages.py")
pages = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pages)

# Stands in for the report the workflow copies to demo/ and posthog/: a made-up brand, one self-contained page
REPORT = ('<!doctype html><html><head><title>Quillbase on the AI shortlist</title></head><body><main><h1>Quillbase on the AI shortlist</h1>'
          "<p>AI named Quillbase in 4 of 10 answers.</p></main></body></html>")

# The words and shapes our copy never uses
BANNED = (r"\bdisclos|\bdisclaim|\b(seamless|revolutionary|powerful|robust|leverag|utiliz|streamlin|unlock|supercharg|"
          r"game-changing|cutting-edge|effortless|delve|elevat)|handles the rest|(is|are) not [^.]+\. (it|that|this) (is|are)")


def build(*args):
    out = Path(tempfile.mkdtemp())
    for name in ("demo", "posthog"):
        (out / name).mkdir()
        (out / name / "index.html").write_text(REPORT, encoding="utf-8")
    return out, pages.build(out, *args)


def read(path):
    return path.read_text(encoding="utf-8")


def prose(markdown):
    """Markdown without its code."""
    return re.sub(r"(?ms)^\s*(```+).*?^\s*\1|`[^`\n]*`", " ", markdown)


class Site(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.out, _ = build()
        cls.docs = sorted((cls.out / "docs").rglob("index.html"))
        cls.listed = re.findall(r"<loc>(.*?)</loc>", read(cls.out / "sitemap.xml"))

    def file(self, url):
        """The built file a live address serves."""
        target = self.out / url.removeprefix(pages.BASE)
        return target / "index.html" if target.is_dir() else target

    def own_pages(self):
        """Every built page but the two reports the workflow copies in."""
        reports = {self.out / name / "index.html" for name in ("demo", "posthog")}
        return sorted(set(self.out.rglob("index.html")) - reports)

    def test_the_home_page_is_about_marmalade(self):
        doc = read(self.out / "index.html")
        self.assertTrue(re.search(r"<title>(.*?)</title>", doc).group(1).startswith("Marmalade"))
        self.assertIn('<meta property="og:site_name" content="Marmalade">', doc)
        app = json.loads(re.search(r'application/ld\+json">(.*?)</script>', doc, re.S).group(1))
        self.assertEqual((app["@type"], app["name"], app["url"], app["offers"]["price"]), ("SoftwareApplication", "Marmalade", pages.BASE, "0"))
        self.assertEqual(app["sameAs"], pages.SAME_AS)
        self.assertNotIn("Quillbase", doc)                                  # the made-up brand's report is not the site's front door
        self.assertIn(f'href="{pages.BASE}demo/"', doc)
        self.assertIn("Quillbase", read(self.out / "demo" / "index.html"))
        self.assertIn("<title>Quillbase on the AI shortlist</title>", read(self.out / "demo" / "index.html"))
        ways = [doc.index(f"<strong>{w}") for w in ("Your coding agent", "Your router key", "A <a")]
        self.assertEqual(ways, sorted(ways))

    def test_the_home_page_says_what_the_readme_says(self):
        readme = " ".join(read(ROOT / "README.md").split())
        for claim in ("Stop paying hundreds for AEO / GEO.", pages.AGENT_LINE,
                      re.search(r"\*\*(Marmalade is a free.*?)\*\*", pages.HOME).group(1)):
            self.assertIn(claim, readme)
        promised = re.findall(r"(?m)^\| \*\*.+\|$", pages.HOME)        # what comes back, and the three ways to ask
        self.assertEqual(len(promised), 9)
        for row in promised:
            self.assertIn(" ".join(row.split()), readme, "the home page promises something the README does not")

    def test_every_page_in_the_sitemap_exists_and_has_a_twin_that_llms_lists(self):
        llms = read(self.out / "llms.txt")
        self.assertIn(f"{pages.BASE}docs/quickstart/", self.listed)
        for url in self.listed:
            doc = read(self.file(url))
            twin = re.search(r'<link rel="alternate" type="text/markdown" href="([^"]+)">', doc).group(1)
            self.assertTrue(self.file(twin).is_file(), twin)
            self.assertIn(f"]({twin})", llms)
        for twin in self.out.rglob("*.md"):
            self.assertIn(pages.BASE + twin.relative_to(self.out).as_posix(), llms)

    def test_llms_full_holds_every_page_once_in_the_order_of_llms(self):
        full = read(self.out / "llms-full.txt")
        headed = re.findall(rf"(?m)^# ({re.escape(pages.BASE)}\S+\.md)$", full)
        reports = {f"{pages.BASE}demo.md", f"{pages.BASE}posthog.md"}
        twins = {pages.BASE + p.relative_to(self.out).as_posix(): read(p) for p in self.out.rglob("*.md")}
        self.assertEqual(sorted(headed), sorted(set(twins) - reports))
        for url in headed:
            self.assertIn(twins[url].strip(), full, url)
        listed = re.findall(r"\]\((\S+?\.md)\)", read(self.out / "llms.txt"))
        self.assertEqual(headed, [u for u in listed if u not in reports])
        self.assertNotIn("Quillbase on the AI shortlist", full)
        self.assertIn(f"]({pages.BASE}llms-full.txt)", read(self.out / "llms.txt"))

    def test_every_doc_is_a_page_with_no_raw_markdown_left(self):
        sources = [p for p in (ROOT / "docs").glob("*.md") if p.name != "pypi.md"] + [ROOT / name for name in pages.OUTSIDE_DOCS]
        self.assertEqual(len(self.docs), len(sources))
        for path in self.docs:
            self.assertEqual(read(path).count('aria-current="page"'), 1, path)

    def test_no_page_shows_raw_markdown(self):
        for path in self.own_pages():
            doc = read(path)
            text = re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(pre|code|style)\b.*?</\1>", " ", doc))
            self.assertNotRegex(text, r"\||\*\*|\]\(|```|\x00|\s##+\s", path)

    def test_every_link_and_anchor_inside_the_site_resolves(self):
        for path in self.out.rglob("*.html"):
            doc = read(path)
            for url in map(html.unescape, re.findall(r'(?:href|src|srcset)="([^"]*)"', doc)):
                if url.startswith("#"):
                    self.assertIn(f'id="{url[1:]}"', doc, f"{path}: {url}")
                    continue
                self.assertRegex(url, r"^https?:", f"{path}: {url}")
                if url.startswith(pages.BASE):
                    target, _, anchor = url.partition("#")
                    self.assertTrue(self.file(target).is_file(), f"{path}: {url}")
                    if anchor:
                        self.assertIn(f'id="{anchor}"', read(self.file(target)), f"{path}: {url}")
                elif url.startswith(f"{pages.REPO}/blob/main/"):
                    self.assertTrue((ROOT / url.removeprefix(f"{pages.REPO}/blob/main/").split("#")[0]).exists(), f"{path}: {url}")

    def test_every_link_inside_a_markdown_twin_resolves(self):
        for path in self.out.rglob("*.md"):
            for url in re.findall(r"\]\(([^)\s]+)\)", prose(read(path))):
                if url.startswith("#"):
                    continue
                self.assertRegex(url, r"^https?:", f"{path}: {url}")
                target, _, anchor = url.partition("#")
                if target.startswith(pages.BASE):
                    self.assertTrue(self.file(target).is_file(), f"{path}: {url}")
                    if anchor:
                        self.assertIn(f'id="{anchor}"', read(self.file(target.removesuffix(".md"))), f"{path}: {url}")
                elif target.startswith(f"{pages.REPO}/blob/main/"):
                    self.assertTrue((ROOT / target.removeprefix(f"{pages.REPO}/blob/main/")).exists(), f"{path}: {url}")

    def test_the_pypi_description_is_not_a_page(self):
        self.assertFalse((self.out / "docs" / "pypi").exists())
        self.assertFalse((self.out / "docs" / "pypi.md").exists())
        for path in self.out.rglob("*"):
            if path.suffix in (".html", ".md", ".xml", ".txt"):
                self.assertNotRegex(read(path), re.escape(pages.BASE) + r"docs/pypi(/|\.md)", path)
        self.assertEqual(pages.link("pypi.md", "docs/faq.md"), f"{pages.REPO}/blob/main/docs/pypi.md")

    def test_every_page_footer_links_its_markdown_twin(self):
        for path in self.own_pages():
            doc = read(path)
            twin = re.search(r'<link rel="alternate" type="text/markdown" href="([^"]+)">', doc).group(1)
            self.assertIn(f'href="{twin}"', re.search(r"(?s)<footer>.*</footer>", doc).group(0), path)

    def test_no_page_loads_anything_from_another_host(self):
        for path in self.out.rglob("*.html"):
            doc = read(path)
            loads = re.findall(r'(?:\bsrc|\bsrcset)="([^"]*)"', doc) + re.findall(r'<link rel="(?:icon|stylesheet|preload)" href="([^"]*)"', doc)
            self.assertEqual([u for u in loads if not u.startswith(pages.BASE)], [], path)
            self.assertNotRegex(doc, r"@import|url\(\s*['\"]?(https?:)?//")

    def test_a_preview_build_points_at_the_preview_address(self):
        out, _ = build("http://localhost:8765")
        for path in [*out.rglob("*.html"), out / "llms.txt", out / "llms-full.txt", out / "sitemap.xml"]:
            self.assertNotIn(pages.BASE, read(path), path)
        self.assertIn('href="http://localhost:8765/demo/"', read(out / "index.html"))


class Markdown(unittest.TestCase):
    def test_lists_hold_code_and_lists_and_keep_their_numbers(self):
        markup, _ = pages.markdown("1. One\n\n   ```bash\n   run\n   ```\n\n2. Two\n   - inside\n\nafter\n\n3. Three\n")
        self.assertEqual(markup.count("<ol"), 2)
        self.assertIn('<ol start="3">', markup)
        self.assertIn('<pre tabindex="0"><code>run</code></pre>', markup)
        self.assertIn("<li>Two\n<ul><li>inside</li></ul></li>", markup)
        self.assertIn("<p>after</p>", markup)

    def test_tables_quotes_code_in_links_and_html_blocks(self):
        markup, _ = pages.markdown('| `a|b` | [`gate`](gate.md#x) |\n| - | - |\n\n> said\n\n<!-- note -->\n<p align="center">\n'
                                   '  <img src="loop-light.svg">\n</p>\n', "docs/faq.md")
        self.assertIn("<th><code>a|b</code></th>", markup)
        self.assertIn(f'<a href="{pages.BASE}docs/gate/#x"><code>gate</code></a>', markup)
        self.assertIn("<blockquote><p>said</p></blockquote>", markup)
        self.assertNotIn("note", markup)
        self.assertIn(f'<img src="{pages.BASE}docs/loop-light.svg">', markup)

    def test_links_leave_for_github_only_when_there_is_no_page(self):
        self.assertEqual(pages.link("../AGENTS.md", "docs/faq.md"), f"{pages.BASE}docs/agents/")
        self.assertEqual(pages.link("quickstart.md", "docs/faq.md", twin=True), f"{pages.BASE}docs/quickstart.md")
        self.assertEqual(pages.link("../marmalade/engines.py", "docs/faq.md"), f"{pages.REPO}/blob/main/marmalade/engines.py")
        self.assertEqual(pages.link("../plugin/", "docs/faq.md"), f"{pages.REPO}/tree/main/plugin")


class AnswerPages(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.out, cls.built = build()

    def test_every_page_builds_with_a_title_date_and_structured_data(self):
        self.assertGreaterEqual(len(self.built), 6)
        for slug, _meta in self.built:
            doc = (self.out / slug / "index.html").read_text(encoding="utf-8")
            self.assertIn("<h1>", doc)
            self.assertIn(f'<link rel="canonical" href="{pages.BASE}{slug}/">', doc)
            self.assertIn("Updated ", doc)
            ld = json.loads(re.search(r'application/ld\+json">(.*?)</script>', doc, re.S).group(1))
            kinds = {g["@type"] for g in ld["@graph"]}
            self.assertIn("TechArticle", kinds, slug)
            self.assertIn("FAQPage", kinds, slug)
            faq = next(g for g in ld["@graph"] if g["@type"] == "FAQPage")
            self.assertTrue(all(q["acceptedAnswer"]["text"] for q in faq["mainEntity"]), slug)
            app = next(g for g in ld["@graph"] if g["@type"] == "TechArticle")["about"]
            self.assertIn("https://pypi.org/project/marmalade-ai/", app["sameAs"], slug)      # the site is this project, not a namesake
            self.assertTrue((self.out / f"{slug}.md").exists())

    def test_sitemap_llms_and_guides_list_every_page(self):
        sitemap = (self.out / "sitemap.xml").read_text(encoding="utf-8")
        llms = (self.out / "llms.txt").read_text(encoding="utf-8")
        guides = (self.out / "guides" / "index.html").read_text(encoding="utf-8")
        for slug, _ in self.built:
            self.assertIn(f"{pages.BASE}{slug}/", sitemap)
            self.assertIn(f"{pages.BASE}{slug}.md", llms)
            self.assertIn(f"{pages.BASE}{slug}/", guides)

    def clean(self, copy, name):
        self.assertNotRegex(copy, "[–—]", name)
        self.assertNotRegex(prose(copy).replace("![", "[").replace("<!--", ""), "!", name)
        self.assertNotRegex(" ".join(copy.lower().split()), BANNED, name)

    def test_the_home_page_copy_stays_clean(self):
        self.clean(pages.HOME, "home")

    def test_the_copy_names_marmalade_early_and_stays_clean(self):
        for path in sorted(pages.PAGES.glob("*.md")):
            meta, body = pages.front(path.read_text(encoding="utf-8"))
            self.assertIn("Marmalade", " ".join(body.split()[:120]), path.name)
            self.assertLessEqual(len(meta["description"]), 160, path.name)
            self.clean(f"{meta['title']}\n{meta['description']}\n{body}", path.name)

    def test_no_two_pages_answer_the_same_question(self):
        seen = {}
        for path in sorted(pages.PAGES.glob("*.md")):
            meta, body = pages.front(path.read_text(encoding="utf-8"))
            for q, _ in pages.markdown(body)[1] + [(meta["title"], "")]:
                key = " ".join(q.lower().split())
                self.assertNotIn(key, seen, f"{path.name} repeats a question from {seen.get(key)}")
                seen[key] = path.name

    def test_markdown_tables_lists_and_code_render(self):
        html_, faq = pages.markdown("## Questions people also ask\n\n### Free?\n\nYes.\n\n| A | B |\n| - | - |\n| 1 | 2 |\n\n- x\n\n```\ncode\n```\n")
        self.assertIn("<table>", html_)
        self.assertIn("<li>x</li>", html_)
        self.assertIn("<code>code</code></pre>", html_)
        self.assertEqual(faq[0][0], "Free?")
        self.assertTrue(faq[0][1].startswith("Yes."))


if __name__ == "__main__":
    unittest.main()
