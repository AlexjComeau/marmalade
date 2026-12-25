import contextlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path

try:
    import tidy  # noqa: F401
except ImportError:
    from tests import tidy  # noqa: F401

from marmalade import analytics, cli, demo

GA4 = """# ----------------------------------------
# Traffic acquisition: Session source / medium
# Account: Fernhill, Ltd
# ----------------------------------------
#
# Start date: 20261101
# End date: 20261130
Session source / medium,Landing page + query string,Sessions,Engaged sessions,
(direct) / (none),/,230,92,
chatgpt.com / referral,/pricing?ref=a,"1,200",700,
chatgpt.com / (not set),/pricing,3,1,
perplexity.ai / referral,(not set),5,2,
,,1438,795,Grand total
"""

GA4_TWO_TABLES = """# ----------------------------------------
# Reports snapshot
# ----------------------------------------

# Start date: 20261101
First user source / medium,New users
chatgpt.com / referral,75

#
# Start date: 20261101
Session source / medium,Sessions
(direct) / (none),67
chatgpt.com / ai-assistant,24
"""


def csv(*lines):
    return ("\n".join(lines) + "\n").encode()


def read(raw):
    parsed = analytics.parse("export.csv", raw)
    return parsed, analytics.totals(analytics.ai_rows(parsed))


class LayoutTest(unittest.TestCase):
    def test_ga4_comments_thousands_and_grand_total(self):
        parsed, total = read(GA4.encode())
        self.assertEqual((parsed["tool"], parsed["metric"], len(parsed["rows"])), ("ga4", "sessions", 4))
        self.assertEqual(total["by_assistant"], {"ChatGPT": 1203, "Perplexity": 5})
        self.assertEqual(total["by_landing"], {"/pricing": 1203})

    def test_ga4_file_with_several_tables_takes_the_one_with_sessions(self):
        parsed, total = read(GA4_TWO_TABLES.encode())
        self.assertEqual((parsed["metric"], total["visits"]), ("sessions", 24))

    def test_ga4_date_dimension(self):
        _, total = read(csv("Date,Session source,Sessions", "20261203,claude.ai,2", "20261201,claude.ai,1"))
        self.assertEqual((total["from"], total["to"]), ("2026-12-01", "2026-12-03"))

    def test_ga4_split_by_event_name_is_refused(self):
        parsed, _ = read(csv("Session source / medium,Event name,Sessions", "chatgpt.com / referral,page_view,50"))
        self.assertIsNone(parsed["tool"])
        self.assertIn("without the event name column", analytics.text(parsed, analytics.totals([])))

    def test_plausible(self):
        parsed, total = read(csv("name,visitors,bounce_rate,visit_duration", "Direct / None,9,67,20",
                                 "ChatGPT,4,0,60", "perplexity.ai,6,50,30"))
        self.assertEqual((parsed["tool"], parsed["metric"]), ("plausible", "visitors"))
        self.assertEqual(list(total["by_assistant"].items()), [("Perplexity", 6), ("ChatGPT", 4)])

    def test_fathom(self):
        parsed, total = read(csv("Timestamp,Referrer Hostname,Referrer Pathname,Views,Visits",
                                 "2026-12-01 10:00:00,https://chatgpt.com,/,45,14",
                                 "2026-12-02 11:00:00,https://www.perplexity.ai,/,9,3",
                                 "2026-12-02 11:00:00,https://t.co,/,9,3"))
        self.assertEqual((parsed["tool"], total["visits"], total["to"]), ("fathom", 17, "2026-12-02"))

    def test_matomo_in_utf16_keeps_visits_apart_from_their_percentage(self):
        raw = "Label,Visits,Actions,Visits (%)\nchatgpt.com,12,52,16.9%\nexample.org,8,12,11%\n".encode("utf-16")
        parsed, total = read(raw)
        self.assertEqual((parsed["tool"], total["visits"]), ("matomo", 12))

    def test_matomo_api_names_and_not_its_page_report(self):
        self.assertEqual(read(csv("label,nb_visits,nb_actions", "Claude,3,4"))[1]["by_assistant"], {"Claude": 3})
        self.assertIsNone(read(csv("label,nb_visits,nb_hits", "/index,3,4"))[0]["tool"])

    def test_simple_analytics_counts_visits_not_page_views(self):
        parsed, total = read(csv(
            "added_iso,datapoint,path,is_unique,is_robot,referrer_hostname,utm_source",
            "2026-12-01T10:00:00.000Z,pageview,/guide,true,false,chatgpt.com,",
            "2026-12-01T10:01:00.000Z,pageview,/pricing,false,false,chatgpt.com,",
            "2026-12-02T10:00:00.000Z,pageview,/guide,true,false,,chatgpt.com",
            "2026-12-02T10:00:00.000Z,signup,/guide,true,false,chatgpt.com,",
            "2026-12-02T10:00:00.000Z,pageview,/guide,true,true,claude.ai,",
            "2026-12-03T10:00:00.000Z,pageview,/,true,false,,"))
        self.assertEqual((parsed["tool"], len(parsed["rows"])), ("simpleanalytics", 3))
        self.assertEqual((total["visits"], total["by_landing"]), (2, {"/guide": 2}))

    def test_simple_analytics_without_is_unique_says_what_to_include(self):
        parsed, total = read(csv("added_iso,path,referrer_hostname", "2026-12-01T10:00:00Z,/,chatgpt.com"))
        self.assertIsNone(parsed["tool"])
        self.assertIn("is_unique", analytics.text(parsed, total))

    def test_semicolons_decimal_commas_and_a_bom(self):
        raw = b"\xef\xbb\xbf" + csv("Referrer;Visitors", "https://gemini.google.com/app;1.204,0", "Microsoft Copilot;2")
        parsed, total = read(raw)
        self.assertEqual(parsed["tool"], "generic")
        self.assertEqual(total["by_assistant"], {"Gemini": 1204, "Copilot": 2})

    def test_tabs_and_display_names(self):
        _, total = read(csv("Source\tSessions", "ChatGPT\t2", "Le Chat\t1", "Google\t40"))
        self.assertEqual(total["by_assistant"], {"ChatGPT": 2, "Mistral": 1})


class OutputTest(unittest.TestCase):
    def test_no_ai_sources(self):
        parsed, total = read(csv("source,visits", "google.com,40", "news.example,2"))
        self.assertEqual((len(parsed["rows"]), analytics.ai_rows(parsed), total["visits"], total["from"]),
                         (2, [], 0, None))
        self.assertIn("no source in it is an AI assistant (rows read: 2)", analytics.text(parsed, total))

    def test_a_file_that_is_not_an_export(self):
        for raw in (csv("Name,Email", "Ada,ada@fernhill.example"), b""):
            parsed, total = read(raw)
            self.assertEqual((parsed["tool"], parsed["rows"]), (None, []))
            self.assertIn("Skipped export.csv", analytics.text(parsed, total))

    def test_bytes_that_are_not_csv_stop_with_the_file_name(self):
        for raw in (b"\xff\xfe\x00", b"PK\x03\x04junk"):
            with self.assertRaisesRegex(SystemExit, "export.csv"):
                analytics.parse("export.csv", raw)

    def test_totals_order_biggest_first_then_by_name(self):
        rows = [{"assistant": a, "landing": p, "visits": n, "day": ""}
                for a, p, n in (("Grok", "/a", 1), ("Claude", "/b", 5), ("ChatGPT", "/a", 1), (None, "/c", 9))]
        total = analytics.totals(rows)
        self.assertEqual(list(total["by_assistant"]), ["Claude", "ChatGPT", "Grok"])
        self.assertEqual(list(total["by_landing"].items()), [("/b", 5), ("/a", 2)])

    def test_text_states_the_count_period_pages_and_what_it_leaves_out(self):
        out = analytics.text(*read(csv("Date,Source,Landing page,Visits", "2026-12-01,chatgpt.com,/pricing,1")))
        for part in ("1 visit from AI assistants", "2026-12-01 to 2026-12-01", "ChatGPT", "/pricing",
                     "the export's own count", "no referrer"):
            self.assertIn(part, out)


class Command(unittest.TestCase):
    """`marmalade traffic` given an analytics export in place of a server log."""

    def setUp(self):
        here = os.getcwd()
        self.root = Path(tempfile.mkdtemp()) / "demo"
        demo.build(self.root)[1].close()
        os.chdir(self.root)
        self.addCleanup(os.chdir, here)
        (self.root / "sources.csv").write_text("name,visitors,bounce_rate,visit_duration\nGoogle,300,50,30\nchatgpt.com,12,40,60\nperplexity.ai,3,10,90\n", encoding="utf-8")

    def run_cli(self, *argv):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            code = cli.main(list(argv))
        return code, out.getvalue()

    def test_an_export_is_read_on_its_own_and_stores_nothing(self):
        code, out = self.run_cli("traffic", "sources.csv")
        self.assertEqual(code, 0)
        self.assertTrue(out.startswith("15 visitors from AI assistants (sources.csv)."), out)
        self.assertIn("      12  ChatGPT", out)
        self.assertIn("Plausible's own count", out)
        self.assertNotIn("log file", out)
        code, out = self.run_cli("traffic", "sources.csv", "--json")
        found = json.loads(out)["analytics"]
        self.assertEqual((found[0]["tool"], found[0]["visits"], found[0]["by_assistant"]), ("Plausible", 15, {"ChatGPT": 12, "Perplexity": 3}))

    def test_a_csv_that_is_neither_an_export_nor_a_log_is_named_and_not_read_as_a_log(self):
        for name, body in (("pages.csv", "Source,Pageviews\nchatgpt.com,9\n"), ("empty.csv", ""), ("events.csv", "Session source,Event name,Sessions\nchatgpt.com,click,4\n")):
            (self.root / name).write_text(body, encoding="utf-8")
            code, out = self.run_cli("traffic", name)
            self.assertEqual(code, 1, name)
            self.assertTrue(out.startswith(f"Skipped {name}: its columns"), out)
            self.assertNotIn("log file", out)

    def test_a_broken_row_does_not_stop_the_file(self):
        bad = analytics.parse("x.csv", b"Source,Visits,Landing page\nchatgpt.com,2,http://[bad\nperplexity.ai,nan,/a\nperplexity.ai,inf,/b\n")
        self.assertEqual([(r["assistant"], r["visits"], r["landing"]) for r in bad["rows"]], [("ChatGPT", 2.0, "")])
        short = analytics.parse("sa.csv", b"referrer_hostname,is_unique,path\nchatgpt.com\nchatgpt.com,true,/p\n")
        self.assertEqual(len(analytics.ai_rows(short)), 1)
        self.assertIn("Simple Analytics' own count", analytics.text(short, analytics.totals(short["rows"])))


if __name__ == "__main__":
    unittest.main()
