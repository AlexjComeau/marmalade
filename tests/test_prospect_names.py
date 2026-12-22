"""Prospect lists name businesses: firms joined by "&" or "and" stay whole, and places, labels and groups stay out."""
try:
    import tidy  # noqa: F401
except ImportError:
    from tests import tidy  # noqa: F401
import json
import tempfile
import unittest
from pathlib import Path

from marmalade import score
from marmalade.agency import prospects

ANSWER = """Here are injury firms people mention in Brookvale:

1. **Hollin & Hollin** - a large firm with offices across the state.
2. **Teague and Morrow Injury Attorneys** - known for truck cases.
3. Pell, Varga, Osei & Lund: a trial firm with a long record.
4. **Quillfeather Law Group**: free consultations.

Before you call anyone:
- **Deadlines:** the filing deadline in this state is two years.
- **Helmets:** riders over 21 can ride without one.
- **Ask about fees**: most work on contingency.

Many firms keep offices near Ashby and in Corran County. The Brookvale Bar Association runs a referral line.
Others to compare: Dunmore & Pike, Hale Rivers, and Teague and Morrow.
"""


class Names(unittest.TestCase):
    def test_firms_joined_by_and_or_ampersand_stay_whole(self):
        found = score.names_in_lists(ANSWER)
        for name in ("Hollin & Hollin", "Teague and Morrow Injury Attorneys", "Pell, Varga, Osei & Lund", "Dunmore & Pike"):
            self.assertIn(name, found)
        self.assertNotIn("Hollin", found)

    def test_a_list_of_platforms_is_not_one_name(self):
        self.assertEqual(score.names_in_lists("- **Google, Yelp and Facebook**: check reviews"), set())

    def test_labels_places_and_groups_are_not_businesses(self):
        found = {n for n in score.names_in_lists(ANSWER) if not prospects._not_a_business(n, "Brookvale")}
        found -= prospects.ordinary_words([ANSWER], found) | prospects.fragments(found)
        self.assertNotIn("Deadlines", found)
        self.assertNotIn("Helmets", found)
        self.assertFalse(any(n.startswith("Ask") for n in found))
        self.assertTrue(prospects._not_a_business("Brookvale Bar Association", "Brookvale"))
        self.assertTrue(prospects._not_a_business("Personal Injury Trial Law", "Brookvale"))
        self.assertTrue(prospects._not_a_business("On I-90", "Brookvale"))
        self.assertEqual(prospects.ordinary_words(["Offices near Ashby and in Corran County.", "MO law caps damages."],
                                                  {"Ashby", "Corran", "MO", "Hollin & Hollin"}), {"Ashby", "Corran", "MO"})

    def test_spellings_of_one_firm_are_one_lead(self):
        groups = prospects.spellings({"Teague and Morrow", "Teague & Morrow Injury Attorneys", "Teague and Morrow Injury Attorneys", "Hale Rivers"})
        self.assertEqual(len(groups), 2)
        self.assertIn("Hale Rivers", groups)
        self.assertEqual(sorted(len(v) for v in groups.values()), [1, 3])


if __name__ == "__main__":
    unittest.main()


class OwnQuestions(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())

    def _file(self, text):
        f = self.root / "questions.txt"
        f.write_text(text, encoding="utf-8")
        return str(f)

    def test_your_own_questions_replace_the_pack(self):
        path = self._file("# for a call list\nBest {category} in {city}\n\nwho handles truck crashes in {city}\nbest {category} in {city}\n")
        folder, cfg = prospects.setup(self.root, "injury lawyer", "Fairview", questions_file=path, n=None)
        self.assertEqual([p["text"] for p in cfg.prompts], ["Best injury lawyer in fairview", "who handles truck crashes in fairview"])
        self.assertEqual(json.loads((folder / "prospects.json").read_text(encoding="utf-8"))["pack"], "questions.txt")

    def test_a_city_question_needs_a_city_and_an_empty_file_says_so(self):
        with self.assertRaises(SystemExit):
            prospects.setup(self.root, "injury lawyer", None, questions_file=self._file("best {category} in {city}\n"), n=None)
        with self.assertRaises(SystemExit):
            prospects.setup(self.root, "injury lawyer", "Fairview", questions_file=self._file("# nothing\n\n"), n=None)

    def test_the_services_pack_leads_with_who_to_hire(self):
        folder, cfg = prospects.setup(self.root, "accountant", "Fairview", pack="services", n=8)
        self.assertEqual(cfg.prompts[0]["text"], "best accountant in fairview")
        self.assertEqual(len(cfg.prompts), 8)
