"""Five things a scan of a real project turned up (30 Nov 2026): a brand in a subfolder, assistants and category
phrases counted as brands, "Get listed" offering one product's pages, spellings of a tracked name missed, and the
site audit giving up when the home page lives in a subfolder. Made-up brands throughout."""
try:
    import tidy  # noqa: F401  (the run's temporary folders are removed when it ends)
except ImportError:
    from tests import tidy  # noqa: F401
import tempfile
import unittest
from pathlib import Path

from marmalade import config, metrics, research, score

Brand = config.Brand


def project(toml):
    d = tempfile.mkdtemp()
    (Path(d) / "marmalade.toml").write_text(toml, encoding="utf-8")
    return config.load(d)


class BrandPath(unittest.TestCase):
    def test_a_brand_in_a_subfolder_counts_citations_there_alone(self):
        cfg = project('[brand]\nname = "Quillo"\ndomain = "https://pages.example/"\npath = "/tracker/"\n\n[[competitor]]\nname = "Northpeak"\ndomain = "northpeak.example"\n')
        self.assertEqual(cfg.brand.domain, "pages.example/tracker")
        self.assertTrue(score.cites(["https://pages.example/tracker/docs/start"], cfg.brand.domain))
        self.assertTrue(score.cites(["https://pages.example/tracker"], cfg.brand.domain))
        self.assertFalse(score.cites(["https://pages.example/other-project/"], cfg.brand.domain))
        self.assertEqual(score.kind_of("https://pages.example/tracker/pricing", cfg), "own")
        self.assertEqual(score.kind_of("https://pages.example/someone-else/", cfg), "other")
        self.assertEqual(metrics._brand_stats([{"brands": ["Quillo"], "urls": ["https://pages.example/tracker/x"]},
                                               {"brands": [], "urls": ["https://pages.example/y"]}], cfg.brand)["cited"], 1)

    def test_without_a_path_the_whole_host_is_yours_as_before(self):
        cfg = project('[brand]\nname = "Quillo"\ndomain = "quillo.example"\n')
        self.assertEqual(cfg.brand.domain, "quillo.example")
        self.assertTrue(score.cites(["https://docs.quillo.example/start"], cfg.brand.domain))


class Assistants(unittest.TestCase):
    def test_assistants_their_makers_and_a_category_in_capitals_are_not_brands(self):
        text = ("Top picks:\n1. **ChatGPT** - asks itself\n2. **Northpeak** - a product\n3. **AI Visibility Tracker** - the category\n"
                "4. **Perplexity AI** - also an assistant\n5. **Google** - its maker\n6. **Google Analytics** - a product\n- Open Source Analytics Platform: words")
        self.assertEqual(score.names_in_lists(text), {"Northpeak", "Google Analytics"})

    def test_a_name_in_the_questions_own_words_is_the_category(self):
        cfg = project('[brand]\nname = "Quillo"\ndomain = "quillo.example"\n\n[[prompt]]\ntext = "best widget ranker for a small shop"\n')
        text = "Try these:\n1. **Widget Ranker** - generic\n2. **Northpeak** - a product\n3. **Quillbase** - another"
        rows = [{"text": text, "engine": e, "prompt": cfg.prompts[0]["text"]} for e in ("chatgpt", "gemini")]
        self.assertEqual([u["name"] for u in metrics.untracked(rows, cfg)], ["Northpeak", "Quillbase"])


class Spellings(unittest.TestCase):
    def test_a_name_in_parts_matches_however_an_answer_joins_them(self):
        brands = [Brand("HarborlineAI"), Brand("Quillo AI"), Brand("Linear"), Brand("HP")]
        for text in ("I'd pick Harborline.AI first", "then harborline ai", "or Harborline-AI", "HarborlineAI is fine too", "HARBORLINE AI"):
            self.assertEqual(score.brands_in(text, brands), ["HarborlineAI"], text)
        self.assertEqual(score.brands_in("QuilloAI and Quillo.ai are one thing", brands), ["Quillo AI"])
        self.assertEqual(score.brands_in("a linear workflow", brands), [])          # one-word names keep their case rule
        self.assertEqual(score.brands_in("Linear is a tracker", brands), ["Linear"])
        self.assertEqual(score.brands_in("hp and Hp are not HP", brands), ["HP"])    # short names stay exact
        self.assertEqual(score.brands_in("Harborlineaid is something else", brands), [])

    def test_another_spelling_of_a_tracked_name_is_not_an_untracked_brand(self):
        text = "Top picks:\n1. **Harborline.AI** - tracked, spelt otherwise\n2. **Northpeak** - new"
        self.assertEqual(score.untracked_in(text, [Brand("HarborlineAI")]), ["Northpeak"])


class ListingTargets(unittest.TestCase):
    def test_one_products_page_or_one_companys_news_is_not_a_list(self):
        names = ["Northpeak", "Widget Lab"]
        for url in ("https://github.com/acme/northpeak", "https://store.example/apps/northpeak-search-monitoring",
                    "https://news.example/northpeak-raises-180-million", "https://github.com/someone/widget-lab",
                    "https://pypi.org/project/anything/", "https://news.example/2026/11/acme-announces-new-round"):
            path = url.split("/", 3)[3] if url.count("/") >= 3 else ""
            self.assertTrue(research._one_product(url, names, "/" + path), url)
        for url in ("https://blog.example/best-widget-trackers-2026", "https://github.com/someone/awesome-widget-tools",
                    "https://dir.example/ai-visibility-tools/category/open-source", "https://cloro.example/blog/open-source-widget-tracker"):
            path = "/" + url.split("/", 3)[3]
            self.assertFalse(research._one_product(url, names, path), url)


class AuditInASubfolder(unittest.TestCase):
    def test_the_audit_reads_the_home_page_and_the_files_under_the_path(self):
        seen = []
        def get(url, **kw):
            seen.append(url)
            pages = {"https://pages.example/tracker/": (200, "<html><body>" + "word " * 200 + "</body></html>"),
                     "https://pages.example/robots.txt": (200, "User-agent: *\nAllow: /\n"),
                     "https://pages.example/tracker/llms.txt": (404, "not here"),
                     "https://pages.example/llms.txt": (200, "# Tracker\n- [Docs](https://pages.example/tracker/docs): the docs\n"),
                     "https://pages.example/tracker/sitemap.xml": (404, ""),
                     "https://pages.example/sitemap.xml": (200, "<urlset><url><loc>https://pages.example/tracker/</loc></url></urlset>")}
            return pages.get(url, (404, ""))
        res = research.audit_site("pages.example/tracker", get=get)
        self.assertEqual(res["robots"], (True, "AI bots are allowed"))
        self.assertEqual(res["llms_txt"][0], True)
        self.assertEqual(res["sitemap"][0], True)
        self.assertEqual(res["renders"][0], True)
        self.assertIn("https://pages.example/robots.txt", seen)                   # robots.txt at the host's root
        self.assertNotIn("https://pages.example/tracker/robots.txt", seen)
        self.assertNotIn("https://pages.example/", seen)                          # the root home page is not the site

    def test_a_home_page_that_answers_404_names_the_fix(self):
        res = research.audit_site("pages.example", get=lambda url, **kw: (404, ""))
        self.assertTrue(all(ok is None for ok, _ in res.values()))
        self.assertIn("set `path` under [brand]", res["robots"][1])
        res = research.audit_site("pages.example/tracker", get=lambda url, **kw: (404, ""))
        self.assertNotIn("set `path`", res["robots"][1])                           # the path is set: the site is down


if __name__ == "__main__":
    unittest.main()
