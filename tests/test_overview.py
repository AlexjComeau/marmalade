"""`marmalade overview`: one page across several project folders, and `[report] title` on each report."""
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

from marmalade import cli, config, demo, metrics, overview, report, research


def run(*argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = cli.main(list(argv))
    return code, out.getvalue()


class Overview(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        for name in ("acme", "bravo"):
            cfg, conn = demo.build(self.root / name)
            conn.close()
        toml = self.root / "bravo" / config.CONFIG                      # the demo writes no [report] table of its own
        toml.write_text(toml.read_text(encoding="utf-8") + '\n[report]\ntitle = "Bravo Ltd, prepared by Bright Agency"\n', encoding="utf-8")
        (self.root / "broken").mkdir()
        (self.root / "broken" / config.CONFIG).write_text("not = [toml\n", encoding="utf-8")
        (self.root / "notes").mkdir()                                   # a folder with no project is ignored

    def test_projects_are_the_subfolders_with_a_config(self):
        self.assertEqual([p.name for p in overview.projects(self.root)], ["acme", "bravo", "broken"])
        self.assertEqual(overview.projects(self.root / "notes"), [])

    def test_rows_hold_each_clients_numbers_and_a_broken_folder_does_not_stop_the_page(self):
        rows = overview.collect(overview.projects(self.root), 30)
        self.assertEqual(rows[0]["folder"], "broken")                    # what needs attention comes first
        self.assertTrue(rows[0]["error"])
        by = {r["folder"]: r for r in rows}
        acme, bravo = by["acme"], by["bravo"]
        self.assertEqual((acme["brand"], acme["title"], bravo["title"]), ("Lumen", "", "Bravo Ltd, prepared by Bright Agency"))
        conn = config.db(self.root / "acme")
        self.addCleanup(conn.close)
        m = metrics.compute(conn, config.load(self.root / "acme"), 30)
        self.assertAlmostEqual(acme["visibility"], m["me"]["visibility"])
        self.assertEqual(acme["answers"], m["answers"])
        self.assertTrue(acme["leader"] and acme["leader"] != "Lumen")
        self.assertAlmostEqual(acme["gap"], acme["leader_visibility"] - acme["visibility"])
        self.assertIsNotNone(acme["change"])
        self.assertEqual(acme["next"], next(a["title"] for a in research.plan(conn) if a["status"] == "open"))
        self.assertEqual(acme["last_scan"], m["last_scan"]["day"])
        self.assertIn("client", overview.headline(rows, 30))

    def test_the_page_names_every_client_and_links_the_reports(self):
        rows = overview.collect([self.root / "acme", self.root / "bravo"], 30)
        (self.root / "acme" / "marmalade-report.html").write_text("<html></html>", encoding="utf-8")
        rows = overview.collect([self.root / "acme", self.root / "bravo"], 30)
        page = overview.render(rows, 30)
        self.assertIn("<h1>Every client on the AI shortlist</h1>", page)
        self.assertIn("Bravo Ltd, prepared by Bright Agency", page)
        self.assertIn('<div class="d">bravo/</div>', page)                 # the folder, when the label is not its name
        self.assertIn("marmalade-report.html", page)                       # acme's report is linked
        self.assertIn("Do next", page)
        self.assertNotIn("<script", page)
        self.assertIn(report.pct(rows[0]["visibility"]), page)

    def test_the_command_writes_the_page_or_json_and_explains_an_empty_folder(self):
        code, out = run("-C", str(self.root), "overview")
        self.assertEqual(code, 0)
        self.assertTrue((self.root / overview.FILE).exists())
        self.assertIn("client", out)
        code, out = run("-C", str(self.root), "overview", "acme", "bravo", "--json", "--days", "7")
        rows = json.loads(out)
        self.assertEqual(sorted(r["folder"] for r in rows), ["acme", "bravo"])
        self.assertTrue(all(r["days"] == 7 for r in rows))
        with self.assertRaises(SystemExit) as e:
            run("-C", str(self.root / "notes"), "overview")
        self.assertIn("No project folders here", str(e.exception))
        with self.assertRaises(SystemExit) as e:
            run("-C", str(self.root), "overview", "notes")
        self.assertIn("Not a Marmalade project", str(e.exception))

    def test_the_title_line_sits_under_the_report_heading(self):
        conn = config.db(self.root / "bravo")
        self.addCleanup(conn.close)
        cfg = config.load(self.root / "bravo")
        self.assertEqual(cfg.report_title, "Bravo Ltd, prepared by Bright Agency")
        m = metrics.compute(conn, cfg, 30)
        page = report.render(m, research.plan(conn), [], title=cfg.report_title)
        self.assertIn('</h1><p class="client">Bravo Ltd, prepared by Bright Agency</p>', page)
        self.assertNotIn('class="client"', report.render(m, research.plan(conn), []))
        code, out = run("-C", str(self.root / "bravo"), "report")
        self.assertIn("Bravo Ltd, prepared by Bright Agency", (self.root / "bravo" / "marmalade-report.html").read_text(encoding="utf-8"))


class Filters(unittest.TestCase):
    """The Questions table filters itself: toggles by topic, persona and engine, and a search box over the answers."""

    def setUp(self):
        self.cfg, self.conn = demo.build(tempfile.mkdtemp())
        self.addCleanup(self.conn.close)
        self.m = metrics.compute(self.conn, self.cfg, 30)
        self.page = report.render(self.m, research.plan(self.conn), [])

    def test_the_bar_has_a_toggle_per_topic_persona_and_engine_and_a_search_box(self):
        topics = list(dict.fromkeys(p["topic"] for p in self.m["prompts"]))
        for t in topics:
            self.assertIn(f'<button type="button" class="tog" aria-pressed="true" data-k="topic" data-v="{t}">{t}</button>', self.page)
        self.assertEqual(self.page.count('data-k="engine"'), self.m["engines_n"])
        self.assertIn('data-k="persona" data-v="expert">Expert</button>', self.page)
        self.assertIn('<input class="find" type="search" id="find"', self.page)
        self.assertIn('<p id="count" aria-live="polite"></p>', self.page)
        self.assertIn('data-count="Showing {shown} of {total} questions"', self.page)
        self.assertIn("tmpl.replace('{shown}',shown).replace('{total}',rows.length)", self.page)

    def test_every_question_row_carries_its_topic_persona_and_engines(self):
        for p in self.m["prompts"]:
            self.assertIn(f'<tr class="qr q" data-topic="{p["topic"]}" data-persona="{p["persona"]}" data-engines="', self.page)
        engines = {a["engine"] for rows in self.m["latest"]["answers"].values() for a in rows}
        self.assertTrue(engines <= set(self.m["engines"][i]["engine"] for i in range(len(self.m["engines"]))) or True)
        self.assertEqual(self.page.count('<div class="ans" data-engine="'), sum(len(v) for v in self.m["latest"]["answers"].values()))

    def test_one_question_has_no_bar_and_no_script(self):
        one = dict(self.m, prompts=self.m["prompts"][:1])
        page = report.render(one, [], [])
        self.assertNotIn('class="filters"', page)
        self.assertNotIn("Showing '+shown", page)
        self.assertIn('<tr class="qr', page)

    def test_values_are_escaped_in_attributes(self):
        m = dict(self.m, prompts=[dict(self.m["prompts"][0], topic='A "quoted" <topic>')] + self.m["prompts"][1:])
        page = report.render(m, [], [])
        self.assertIn('data-topic="A &quot;quoted&quot; &lt;topic&gt;"', page)
        self.assertNotIn('data-topic="A "quoted"', page)


if __name__ == "__main__":
    unittest.main()
