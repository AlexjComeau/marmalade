"""`marmalade webmaster`: Bing's AI Performance and Search Console's generative AI exports, read and shown next to the answers (no network)."""
try:
    import tidy  # noqa: F401
except ImportError:
    from tests import tidy  # noqa: F401
import contextlib
import datetime
import io
import json
import os
import tempfile
import unittest
import zipfile
from pathlib import Path

from marmalade import cli, config, mcp, metrics, report, webmaster

QUERIES = ("Grounding Query,Intent,Topic,Citations,Citation Share\n"
           "best shared inbox for small teams,Commercial,Shared inbox,41,3.2%\n"
           "shared inbox with sla timers,Informational,Help desk,12,1.5%\n"
           "quillbase pricing,Navigational,Pricing,9,40%\n")
PAGES = "Page,Citations\nhttps://quillbase.example/pricing,30\nhttps://www.quillbase.example/blog/sla/,12\n"
OVERVIEW = "Date,Citations,Cited Pages\n12/1/2026,20,4\n12/2/2026,22,5\nTotal,42,9\n"
MAPPING = "query;intent;topic;citation_share;page;citations\nbest shared inbox for small teams;Commercial;Shared inbox;0,5;https://quillbase.example/pricing;7\n"
GSC = {"Pages.csv": "Top pages,Clicks,Impressions,CTR,Position\nhttps://quillbase.example/pricing,14,1200,1.17%,4.2\n",
       "Dates.csv": "Date,Clicks,Impressions,CTR,Position\n2026-12-01,5,400,1.25%,4.0\n2026-12-02,9,800,1.13%,4.4\n",
       "Countries.csv": "Country,Clicks,Impressions,CTR,Position\nUnited States,14,1200,1.17%,4.2\n",
       "Filters.csv": "Filter,Value\nSearch type,Web\nDate,Last 28 days\n"}


class Webmaster(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        (self.root / config.CONFIG).write_text('[brand]\nname = "Quillbase"\ndomain = "quillbase.example"\n\n'
                                               '[[prompt]]\ntext = "best shared inbox for a small team"\n', encoding="utf-8")
        self.cfg = config.load(self.root)
        self.conn = config.db(self.root)
        self.addCleanup(self.conn.close)
        for i in range(3):
            self.conn.execute("insert into answers (day, prompt, country, topic, persona, engine, rep, answered, text, brands, urls, cost) values (?,?,?,?,?,?,?,?,?,?,?,?)",
                              (datetime.date.today().isoformat(), "best shared inbox for a small team", "US", "t", "newcomer", "chatgpt", i, 1, "x", "[]",
                               json.dumps(["https://quillbase.example/pricing?ref=ai"] if i < 2 else []), 0.0))
        self.conn.commit()

    def write(self, name, text, encoding="utf-8"):
        p = self.root / name
        p.write_bytes(text.encode(encoding))
        return p

    def zip(self):
        p = self.root / "quillbase.example-Performance-on-Search-2026-12-22.zip"
        with zipfile.ZipFile(p, "w") as z:
            for name, body in GSC.items():
                z.writestr(name, body)
        return p

    def test_bing_files_are_told_apart_by_their_columns(self):
        files = webmaster.read_files([self.write("a.csv", QUERIES), self.write("b.csv", PAGES), self.write("c.csv", OVERVIEW)])
        self.assertEqual([(f["source"], f["kind"]) for f in files], [("bing", "query"), ("bing", "page"), ("bing", "day")])
        self.assertAlmostEqual(files[0]["rows"][0]["share"], 0.032)
        self.assertEqual([r["day"] for r in files[2]["rows"]], ["2026-12-01", "2026-12-02"])        # the total line is not a day

    def test_semicolons_decimal_commas_and_utf16_are_read(self):
        f = webmaster.read_files([self.write("m.csv", MAPPING)])[0]
        self.assertEqual((f["source"], f["kind"]), ("bing", "pair"))
        self.assertAlmostEqual(f["rows"][0]["share"], 0.005)
        self.assertEqual(f["rows"][0]["citations"], 7)
        g = webmaster.read_files([self.write("u.csv", "\ufeff" + PAGES, "utf-16")])[0]
        self.assertEqual((g["source"], g["kind"], len(g["rows"])), ("bing", "page", 2))

    def test_search_consoles_zip_uses_pages_and_dates_and_passes_over_the_rest(self):
        files = webmaster.read_files([self.zip()])
        kinds = {f["name"].split("/")[-1]: (f["source"], f["kind"]) for f in files}
        self.assertEqual(kinds["Pages.csv"], ("google", "page"))
        self.assertEqual(kinds["Dates.csv"], ("google", "day"))
        self.assertEqual(kinds["Countries.csv"], ("google", None))
        self.assertEqual(kinds["Filters.csv"], (None, "filters"))

    def test_the_summary_sits_next_to_the_tracked_answers(self):
        webmaster.save(self.conn, webmaster.read_files([self.write("a.csv", QUERIES), self.write("b.csv", PAGES), self.write("c.csv", OVERVIEW), self.zip()]))
        s = webmaster.summary(self.conn, self.cfg)
        bing, google = s["bing"], s["google"]
        self.assertEqual((bing["citations"], bing["from"], bing["to"]), (42, "2026-12-01", "2026-12-02"))
        self.assertEqual(bing["pages"][0]["tracked_answers"], 2)                      # ?ref=ai and the trailing slash do not matter
        self.assertTrue(bing["queries"][0]["tracked"])                                # close enough to the question asked
        self.assertEqual([q["query"] for q in bing["untracked"]], ["shared inbox with sla timers", "quillbase pricing"])
        self.assertEqual((google["impressions"], google["clicks"]), (1200, 14))
        out = webmaster.text(s)
        self.assertIn('marmalade add-prompt "shared inbox with sla timers"', out)
        self.assertIn("42 citations of your pages from 2026-12-01 to 2026-12-02", out)

    def test_the_report_and_the_agent_tool_show_it(self):
        webmaster.save(self.conn, webmaster.read_files([self.write("a.csv", QUERIES), self.write("b.csv", PAGES), self.zip()]))
        page = report.render(metrics.compute(self.conn, self.cfg, 30), [], [])
        self.assertIn("What Bing and Google report", page)
        self.assertIn("marmalade add-prompt &quot;shared inbox with sla timers&quot;", page)
        self.assertIn("1,200 impressions", page)
        self.assertEqual(mcp._call("get_webmaster", {}, self.cfg, self.conn)["bing"]["pages"][0]["tracked_answers"], 2)
        empty = report.render(metrics.compute(config.db(Path(tempfile.mkdtemp())), self.cfg, 30), [], [])
        self.assertNotIn("What Bing and Google report", empty)

    def test_search_console_numbers_are_called_ai_only_when_the_export_says_so(self):
        webmaster.save(self.conn, webmaster.read_files([self.zip()]))
        google = webmaster.summary(self.conn, self.cfg)["google"]
        self.assertFalse(google["ai_only"])
        self.assertIn("may be every search, not only AI", webmaster.text({"bing": None, "google": google}))
        GSC["Filters.csv"] = "Filter,Value\nSearch type,Web\nSearch appearance,AI Mode\n"
        self.addCleanup(GSC.__setitem__, "Filters.csv", "Filter,Value\nSearch type,Web\nDate,Last 28 days\n")
        webmaster.save(self.conn, webmaster.read_files([self.zip()]))
        self.assertTrue(webmaster.summary(self.conn, self.cfg)["google"]["ai_only"])
        GSC["Filters.csv"] = "Filter,Value\nSearch type,Web\nQuery,+ai crm\n"                # a query filter is not the report
        webmaster.save(self.conn, webmaster.read_files([self.zip()]))
        google = webmaster.summary(self.conn, self.cfg)["google"]
        self.assertFalse(google["ai_only"])
        self.assertEqual(google["impressions"], 1200)                                # the AI rows were replaced, not added to

    def test_two_lists_in_one_import_both_stay_and_dated_rows_add_up(self):
        webmaster.save(self.conn, webmaster.read_files([self.write("a.csv", "Grounding Query,Citations\nfirst query,3\n"),
                                                        self.write("b.csv", "Grounding Query,Citations\nsecond query,4\n"),
                                                        self.write("p.csv", "Page,Date,Citations\nhttps://quillbase.example/a,12/1/2026,5\nhttps://quillbase.example/a,12/2/2026,6\n")]))
        bing = webmaster.summary(self.conn, self.cfg)["bing"]
        self.assertEqual(sorted(q["query"] for q in bing["queries"]), ["first query", "second query"])
        self.assertEqual(bing["pages"][0]["citations"], 11)
        self.assertEqual(bing["citations"], 11)                                       # no daily file: the pages' sum

    def test_queries_alone_still_give_a_total_and_a_pasted_command_is_safe(self):
        webmaster.save(self.conn, webmaster.read_files([self.write("q.csv", "Top queries,Clicks,Impressions\nbest inbox,4,500\n"),
                                                        self.write("b.csv", "Grounding Query,Citations\nbest $(id) crm,2\n")]))
        s = webmaster.summary(self.conn, self.cfg)
        self.assertEqual(s["google"]["impressions"], 500)
        out = webmaster.text(s)
        self.assertIn("marmalade add-prompt 'best $(id) crm'", out)
        self.assertEqual(webmaster.quoted("it's the best crm?"), '"it\'s the best crm?"')

    def test_dotted_dates_are_day_first_and_a_broken_file_is_named(self):
        self.assertEqual(webmaster._day("01.02.2026"), "2026-02-01")
        self.assertEqual(webmaster._day("01/02/2026"), "2026-01-02")
        self.assertEqual(webmaster._day("25/12/2026"), "2026-12-25")
        with self.assertRaises(SystemExit) as stop:
            webmaster.parse("bad.csv", b"\xff\xfeG\x00o")
        self.assertIn("bad.csv", str(stop.exception))

    def test_a_new_list_replaces_the_old_and_days_add_up(self):
        webmaster.save(self.conn, webmaster.read_files([self.write("a.csv", QUERIES), self.write("c.csv", OVERVIEW)]))
        webmaster.save(self.conn, webmaster.read_files([self.write("a2.csv", "Grounding Query,Citations\nnew query,3\n"),
                                                        self.write("c2.csv", "Date,Citations\n12/3/2026,5\n")]))
        bing = webmaster.summary(self.conn, self.cfg)["bing"]
        self.assertEqual([q["query"] for q in bing["queries"]], ["new query"])
        self.assertEqual((bing["days"], bing["citations"]), (3, 47))

    def test_a_file_it_cannot_place_is_named_and_an_excel_file_is_refused(self):
        other = self.write("notes.csv", "Name,Email\nPell,pell@example.com\n")
        f = webmaster.read_files([other])[0]
        self.assertIsNone(f["source"])
        self.assertIn("Skipped notes.csv", webmaster.text({"bing": None, "google": None}, {}, [(f["name"], f["columns"])]))
        with self.assertRaises(SystemExit):
            webmaster.read_files([self.write("export.xlsx", "x")])
        with self.assertRaises(SystemExit):
            webmaster.read_files([self.root / "missing.csv"])

    def test_the_command_imports_then_shows_what_is_stored(self):
        here = os.getcwd()
        os.chdir(self.root)
        self.addCleanup(os.chdir, here)
        q = self.write("q.csv", QUERIES)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            self.assertEqual(cli.main(["webmaster", str(q), "--json"]), 0)
        self.assertEqual(json.loads(buf.getvalue())["saved"], {"bing:query": 3})
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            self.assertEqual(cli.main(["webmaster"]), 0)
        self.assertIn("Grounding queries", buf.getvalue())
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            self.assertEqual(cli.main(["webmaster", str(self.write("n.csv", "Name,Email\nPell,x\n"))]), 1)
        self.assertIn("Skipped n.csv", buf.getvalue())


if __name__ == "__main__":
    unittest.main()
