"""Openings: topics where another brand leads, sized by AI searches and, when set, in money."""
try:
    import tidy  # noqa: F401
except ImportError:
    from tests import tidy  # noqa: F401
import tempfile
import unittest
from pathlib import Path

from marmalade import config, demo, metrics, report


class Openings(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg, conn = demo.build(Path(tempfile.mkdtemp()) / "demo")
        from marmalade import demand                     # as if `marmalade volume` had run, and a value per search were set
        demand.save(conn, [{"phrase": "Gmail CRM", "kind": "topic", "volume": 5400, "monthly": []},
                           {"phrase": "Cheap CRM", "kind": "topic", "volume": 8100, "monthly": []}], "US")
        cls.cfg.search_value = 1.5
        cls.m = metrics.compute(conn, cls.cfg, 30)
        conn.close()

    def test_sized_by_topic_searches_and_value(self):
        o = self.m["openings"]
        self.assertTrue(o)
        self.assertTrue(all(x["leader"] != "Lumen" and x["gap"] > 0 for x in o))
        first = o[0]
        self.assertEqual(first["missed"], round(first["searches"] * first["gap"]))
        self.assertEqual(first["worth"], round(first["missed"] * 1.5, 2))
        self.assertEqual([x["missed"] for x in o], sorted((x["missed"] for x in o), reverse=True))

    def test_without_volume_or_value(self):
        m = dict(self.m, demand=None)
        o = metrics.openings(m, self.cfg)
        self.assertTrue(all(x["searches"] is None and x["missed"] is None and x["worth"] is None for x in o))
        html = report._openings(dict(m, openings=o))
        self.assertIn("<code>marmalade volume</code>", html)
        self.assertNotIn("At stake × your value", html)

    def test_in_the_report_with_money(self):
        page = report.render(self.m, [], None)
        self.assertIn("Openings, by size", page)
        self.assertIn("At stake × your value", page)
        self.assertIn("$", page)

    def test_search_value_must_be_a_number(self):
        root = Path(tempfile.mkdtemp())
        (root / "marmalade.toml").write_text('[brand]\nname = "A"\ndomain = "a.example"\n\n[report]\nsearch_value = "2"\n\n[[prompt]]\ntext = "q"\n', encoding="utf-8")
        with self.assertRaises(SystemExit):
            config.load(root)


if __name__ == "__main__":
    unittest.main()
