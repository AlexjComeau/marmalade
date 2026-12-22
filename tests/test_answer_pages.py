"""The answer pages on the Pages site: every page builds, carries what a reader and an engine need, and stays clean."""
try:
    import tidy  # noqa: F401
except ImportError:
    from tests import tidy  # noqa: F401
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


class AnswerPages(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.out = Path(tempfile.mkdtemp())
        cls.built = pages.build(cls.out)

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

    def test_the_copy_names_marmalade_early_and_stays_clean(self):
        for path in sorted(pages.PAGES.glob("*.md")):
            meta, body = pages.front(path.read_text(encoding="utf-8"))
            self.assertIn("Marmalade", " ".join(body.split()[:120]), path.name)
            self.assertLessEqual(len(meta["description"]), 160, path.name)
            self.assertNotRegex(body + meta["title"], "[–—]", path.name)
            self.assertNotRegex(body.lower(), r"\bdisclos|\bdisclaim", path.name)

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
        self.assertIn("<pre><code>code</code></pre>", html_)
        self.assertEqual(faq[0][0], "Free?")
        self.assertTrue(faq[0][1].startswith("Yes."))


if __name__ == "__main__":
    unittest.main()
