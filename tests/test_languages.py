"""The report in the six README languages: every text has a line in each, placeholders match, and a page renders whole."""
try:
    import tidy  # noqa: F401
except ImportError:
    from tests import tidy  # noqa: F401
import re
import tempfile
import unittest
from pathlib import Path

from marmalade import config, demo, i18n, metrics, report, research

ALL = ("es", "fr", "de", "pt", "ja", "zh")


class Tables(unittest.TestCase):
    def test_every_text_has_every_language_and_the_same_fields(self):
        self.assertEqual({k: v for k, v in i18n.missing().items() if v}, {})
        for key, langs in i18n.STRINGS.items():
            want = set(re.findall(r"\{(\w+)\}", key))
            for lang, text in langs.items():
                self.assertEqual(set(re.findall(r"\{(\w+)\}", text)), want, f"{lang}: {key}")
                self.assertEqual(text.count("<code>"), key.count("<code>"), f"{lang}: {key}")

    def test_codes_and_fallbacks(self):
        self.assertEqual([i18n.code(x) for x in ("pt-BR", "zh_CN", "ZH-Hans", "EN", "", None, "ko", "fr")], ["pt", "zh", "zh", "en", "en", "en", "en", "fr"])
        L = i18n.Lang("fr")
        self.assertEqual(L("Visibility"), "Visibilité")
        self.assertEqual(L("A text with no line yet"), "A text with no line yet")
        self.assertEqual(i18n.EN("Visibility"), "Visibility")

    def test_plurals_dates_ordinals_and_lists(self):
        en, fr, ja = i18n.Lang("en"), i18n.Lang("fr"), i18n.Lang("ja")
        self.assertEqual((en.n(1, "answer"), en.n(2, "answer"), en.n(1200, "answer")), ("1 answer", "2 answers", "1,200 answers"))
        self.assertEqual((fr.n(0, "answer"), fr.n(1, "answer"), fr.n(2, "answer")), ("0 réponse", "1 réponse", "2 réponses"))
        self.assertEqual((ja.n(1, "answer"), ja.n(2, "answer")), ("1件の回答", "2件の回答"))
        self.assertEqual(en.date("2026-11-30"), "30 November 2026")
        self.assertEqual(i18n.Lang("de").date("2026-11-30"), "30. November 2026")
        self.assertEqual(i18n.Lang("es").date("2026-11-30"), "30 de noviembre de 2026")
        self.assertEqual(ja.date("2026-11-30"), "2026年11月30日")
        self.assertEqual((i18n.Lang("es").date_no_year("2026-11-03"), en.date_no_year("2026-11-03"), i18n.Lang("de").date_no_year("2026-11-03")), ("3 de noviembre", "3 November", "3. November"))
        self.assertEqual((en.day("2026-10-03"), i18n.Lang("de").day("2026-10-03"), ja.day("2026-10-03")), ("3 Oct", "3. Okt.", "10月3日"))
        self.assertEqual([en.ordinal(n) for n in (1, 2, 3, 11, 22)], ["1st", "2nd", "3rd", "11th", "22nd"])
        self.assertEqual((fr.ordinal(1), fr.ordinal(2), i18n.Lang("de").ordinal(2), ja.ordinal(2), i18n.Lang("zh").ordinal(2)), ("1er", "2e", "2.", "2位", "第2"))
        self.assertEqual(en.names(["A", "B", "C", "D"]), "A, B and 2 others")
        self.assertEqual(fr.names(["A", "B"]), "A et B")
        self.assertEqual(i18n.Lang("es").either(["Shopify", "Woo"]), "Shopify o Woo")
        self.assertEqual(en.share(0.001), "under 1%")
        self.assertEqual(fr.share(0.001), "moins de 1 %")
        self.assertEqual(fr.market("US", "en"), "un acheteur dans les États-Unis, en anglais")
        self.assertEqual(en.market("US", "en"), metrics.market("US", "en"))


class Pages(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.cfg, self.conn = demo.build(self.dir)
        self.addCleanup(self.conn.close)
        self.m = metrics.compute(self.conn, self.cfg, 30, with_picks=True)       # as the report asks, so every section is on the page
        self.plan = research.plan(self.conn)
        self.site = config.rows(self.conn, "select * from site order by ok, key")

    def test_each_language_renders_a_whole_page_with_its_own_words(self):
        english = report.render(self.m, self.plan, self.site)
        self.assertIn('<html lang="en">', english)
        for lang in ALL:
            page = report.render(self.m, self.plan, self.site, lang=lang)
            L = i18n.Lang(lang)
            self.assertIn(f'<html lang="{lang}">', page)
            self.assertIn(f"<h1>{L('{brand} on the AI shortlist', brand='Lumen')}</h1>", page)
            for key in ("Questions", "Leaderboard", "The plan", "By topic", "Accuracy", "What the engines cite"):
                self.assertIn(f">{L(key)}</h2>", page, f"{lang}: {key}")
            self.assertIn(f'data-count="{L("Showing {shown} of {total} questions")}"', page)
            self.assertNotIn(">Visibility</th>", page)                                  # the English label is gone
            self.assertIn(f">{L('Visibility')}</th>", page)
            self.assertIn(L.date(self.m["last_scan"]["day"]), page)                # dates follow the language
            self.assertEqual(len(re.findall(r"<h2", page)), len(re.findall(r"<h2", english)))   # the same sections

    def test_english_is_the_default_and_untouched(self):
        self.assertEqual(report.render(self.m, self.plan, self.site), report.render(self.m, self.plan, self.site, lang="en"))
        self.assertIn("Lumen on the AI shortlist", report.render(self.m, self.plan, self.site, lang="xx"))
        self.assertIn(report.headline(self.m), report.markdown(self.m, self.plan))      # the Markdown cut stays English for now

    def test_the_config_picks_the_language(self):
        toml = Path(self.dir) / config.CONFIG
        base = toml.read_text(encoding="utf-8")
        self.assertEqual(config.load(self.dir).report_language, "en")
        toml.write_text(base.replace("[scan]\n", '[scan]\nlanguage = "fr"\n', 1), encoding="utf-8")
        self.assertEqual(config.load(self.dir).report_language, "fr")                      # the question language, by default
        toml.write_text(base + '\n[report]\nlanguage = "pt-BR"\n', encoding="utf-8")
        self.assertEqual(config.load(self.dir).report_language, "pt-br")
        self.assertEqual(i18n.code(config.load(self.dir).report_language), "pt")
        page = report.render(self.m, self.plan, self.site, lang=config.load(self.dir).report_language)
        self.assertIn('<html lang="pt">', page)
        self.assertIn("Lumen na lista curta da IA", page)


if __name__ == "__main__":
    unittest.main()
