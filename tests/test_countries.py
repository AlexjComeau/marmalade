"""Several countries in one project: a country (and language) per question, answers stored with it, a split in the
report, and the places that name the market. A second market should not need a second folder."""
try:
    import tidy  # noqa: F401
except ImportError:
    from tests import tidy  # noqa: F401
import contextlib
import csv
import datetime
import io
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from marmalade import cli, config, demand, mcp, metrics, report, scan

TOML = '''[brand]
name = "Lumen"
domain = "lumen.example"

[[competitor]]
name = "Harborline"

[scan]
engines = ["chatgpt"]
country = "us"
language = "en"
max_cost = 5

[[prompt]]
text = "best crm for a small agency"
topic = "CRM"
persona = "shopper"

[[prompt]]
text = "best crm for a small agency"
topic = "CRM"
persona = "shopper"
country = "de"
language = "DE"

[[prompt]]
text = "how do agencies track client follow-ups"
topic = "Follow-ups"
'''
NAMED = json.dumps({"result": {"text": "Most small agencies pick Lumen or Harborline; both have a free tier to try before you commit to a plan."}})
QUIET = json.dumps({"result": {"text": "Kleine Agenturen nehmen meist Harborline, weil die Einrichtung schnell geht und der Preis fair ist."}})
DAY = datetime.date(2026, 11, 20)


def project(text=TOML):
    d = tempfile.mkdtemp()
    (Path(d) / config.CONFIG).write_text(text, encoding="utf-8")
    return d


def run(*argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = cli.main(list(argv))
    return code, out.getvalue() + err.getvalue()


def ask(engine, prompt, country, tag, **kw):
    """The US answers name Lumen, the German ones do not."""
    return (NAMED if country == "US" else QUIET), 0.001


class Questions(unittest.TestCase):
    def test_each_question_has_a_country_and_language_the_projects_by_default(self):
        cfg = config.load(project())
        self.assertEqual([(p["country"], p["language"]) for p in cfg.prompts], [("US", "en"), ("DE", "de"), ("US", "en")])
        self.assertEqual((cfg.country, cfg.language), ("us", "en"))                  # the project's own keys are kept as written

    def test_the_same_words_in_two_countries_are_two_questions_and_twice_in_one_is_refused(self):
        with self.assertRaises(SystemExit) as e:
            config.load(project(TOML + '\n[[prompt]]\ntext = "best crm for a small agency"\ncountry = "DE"\n'))
        self.assertIn("written twice for DE", str(e.exception))
        with self.assertRaises(SystemExit) as e:
            config.load(project(TOML + '\n[[prompt]]\ntext = "how do agencies track client follow-ups"\n'))
        self.assertIn("is written twice. Keep one.", str(e.exception))

    def test_a_code_that_is_not_two_letters_is_named(self):
        with self.assertRaises(SystemExit) as e:
            config.load(project(TOML.replace('country = "de"', 'country = "Germany"')))
        self.assertIn("the country of the question", str(e.exception))
        self.assertIn("two-letter code such as us", str(e.exception))
        with self.assertRaises(SystemExit) as e:
            config.load(project(TOML.replace('language = "DE"', 'language = 7')))
        self.assertIn("must be text in quotes", str(e.exception))

    def test_add_prompt_writes_the_country_only_when_given(self):
        d = project()
        self.assertTrue(config.add_prompt(d, "crm software for freelancers", country="fr", language="fr"))
        self.assertFalse(config.add_prompt(d, "crm software for freelancers", country="FR"))     # already tracked there
        self.assertTrue(config.add_prompt(d, "crm software for freelancers"))                    # the same words at home are another question
        text = (Path(d) / config.CONFIG).read_text(encoding="utf-8")
        self.assertEqual(text.count('country = "FR"'), 1)
        self.assertEqual(text.count('language = "fr"'), 1)
        self.assertEqual([(p["country"], p["language"]) for p in config.load(d).prompts][-2:], [("FR", "fr"), ("US", "en")])
        with self.assertRaises(SystemExit) as e:
            config.add_prompt(d, "crm software for lawyers", country="France")
        self.assertIn('The country "France" on "crm software for lawyers" must be a two-letter code such as US.', str(e.exception))

    def test_a_csv_with_a_country_column_imports_it(self):
        d = project()
        f = Path(d) / "export.csv"
        f.write_text("question,topic,market,language\ncrm für steuerberater,CRM,DE,de\ncrm for accountants,CRM,,\n", encoding="utf-8")
        rows = config.read_questions(f)
        self.assertEqual([(r["country"], r["language"]) for r in rows], [("DE", "de"), (None, None)])
        added, skipped = config.add_prompts(d, rows)
        self.assertEqual((added, skipped), (2, []))
        self.assertEqual([(p["text"], p["country"]) for p in config.load(d).prompts][-2:], [("crm für steuerberater", "DE"), ("crm for accountants", "US")])

    def test_the_cli_and_the_agent_tool_take_a_country(self):
        d = project()
        code, out = run("-C", d, "add-prompt", "crm for architects", "--country", "gb")
        self.assertEqual((code, "asked in GB" in out), (0, True))
        with self.assertRaises(SystemExit):
            run("-C", d, "add-prompt", "crm for architects", "--country", "Britain")
        reply = mcp.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "add_question", "arguments": {"text": "crm for notaries", "country": "ch", "language": "de"}}}, d)
        self.assertFalse(reply["result"].get("isError"), reply)
        self.assertEqual([(p["country"], p["language"]) for p in config.load(d).prompts][-2:], [("GB", "en"), ("CH", "de")])


class Storage(unittest.TestCase):
    def _old(self, d, with_rep=True):
        c = sqlite3.connect(str(Path(d) / config.DB))
        cols = "id integer primary key, day text, prompt text, topic text, persona text, engine text, " + ("rep integer default 0, " if with_rep else "") \
            + "answered int, text text, brands text, urls text, " + ("queries text, " if with_rep else "") + "cost real default 0, grade text"
        c.executescript(f"create table answers ({cols}, unique (day, prompt, engine{', rep' if with_rep else ''}));"
                        "insert into answers (day, prompt, topic, persona, engine, answered, text, brands, urls) values "
                        "('2026-11-01', 'q', 't', 'shopper', 'chatgpt', 1, 'hello', '[\"Lumen\"]', '[]'), ('2026-11-01', 'q', 't', 'shopper', 'gemini', 0, '', '[]', '[]');")
        c.commit()
        c.close()

    def test_an_older_history_gets_the_projects_country_and_a_wider_unique_key(self):
        for with_rep in (True, False):
            d = project(TOML.replace('country = "us"', 'country = "ca"'))
            self._old(d, with_rep)
            conn = config.db(d)
            self.addCleanup(conn.close)
            rows = config.rows(conn, "select prompt, country, engine, rep, answered, brands from answers order by engine")
            self.assertEqual([(r["country"], r["engine"], r["rep"], r["answered"]) for r in rows], [("CA", "chatgpt", 0, 1), ("CA", "gemini", 0, 0)])
            self.assertEqual(rows[0]["brands"], ["Lumen"])
            conn.execute("insert into answers (day, prompt, country, engine, rep, answered, text) values ('2026-11-01', 'q', 'US', 'chatgpt', 0, 1, 'again')")
            self.assertEqual(conn.execute("select count(*) from answers").fetchone()[0], 3)       # the same words in another country fit beside it
            conn.execute("insert or replace into answers (day, prompt, country, engine, rep, answered, text) values ('2026-11-01', 'q', 'CA', 'chatgpt', 0, 1, 'replaced')")
            self.assertEqual(conn.execute("select count(*) from answers").fetchone()[0], 3)       # the same country replaces
            self.assertEqual(conn.execute("select count(*) from sqlite_master where name like 'answers_%'").fetchone()[0], 0)

    def test_without_a_config_the_filled_country_is_us(self):
        d = tempfile.mkdtemp()
        self._old(d)
        conn = config.db(d)
        self.addCleanup(conn.close)
        self.assertEqual({r[0] for r in conn.execute("select country from answers")}, {"US"})
        self.assertEqual(config._project_country(project(TOML.replace('country = "us"', 'country = "United States"'))), "US")   # not a code: the default


class Scanning(unittest.TestCase):
    def setUp(self):
        self.dir = project()
        self.cfg, self.conn = config.load(self.dir), config.db(self.dir)
        self.addCleanup(self.conn.close)

    def test_each_question_goes_out_in_its_own_country_and_language(self):
        seen = []
        def spy(engine, prompt, country, tag, **kw):
            seen.append((prompt[:8], country, kw["language"]))
            return ask(engine, prompt, country, tag, **kw)
        scan.run(self.cfg, self.conn, ask=spy, workers=1, log=lambda s: None, today=DAY)
        self.assertEqual(sorted(seen), [("best crm", "DE", "de"), ("best crm", "US", "en"), ("how do a", "US", "en")])
        rows = config.rows(self.conn, "select prompt, country, brands from answers order by country, prompt")
        self.assertEqual([(r["country"], r["brands"]) for r in rows], [("DE", ["Harborline"]), ("US", ["Lumen", "Harborline"]), ("US", ["Lumen", "Harborline"])])
        self.assertEqual(scan.asks(self.cfg, conn=self.conn, today=DAY)["questions"], [])      # all three have an answer today

    def test_what_a_scan_would_ask_names_every_market_and_skips_the_country_already_answered(self):
        a = scan.asks(self.cfg)
        self.assertEqual(a["markets"], [{"country": "US", "language": "en", "questions": 2}, {"country": "DE", "language": "de", "questions": 1}])
        self.assertEqual([(q["text"][:8], q["country"]) for q in a["questions"]], [("best crm", "US"), ("best crm", "DE"), ("how do a", "US")])
        self.conn.execute("insert into answers (day, prompt, country, topic, persona, engine, rep, answered, text, brands, urls) values (?,?,?,?,?,?,?,?,?,?,?)",
                          (DAY.isoformat(), "best crm for a small agency", "US", "CRM", "shopper", "chatgpt", 0, 1, "x", "[]", "[]"))
        left = scan.asks(self.cfg, conn=self.conn, today=DAY)
        self.assertEqual([(q["text"][:8], q["country"]) for q in left["questions"]], [("best crm", "DE"), ("how do a", "US")])
        text = cli._asks_text(a, self.cfg)
        self.assertIn("as buyers in the US (English) and Germany (German), once each", text)
        self.assertIn("or on one question", text)
        self.assertIn("2. best crm for a small agency [DE]  (CRM)", text)

    def test_doctor_names_every_market(self):
        d = cli.doctor_data(self.cfg, self.conn)
        self.assertEqual(d["markets"], [{"country": "US", "language": "en", "questions": 2}, {"country": "DE", "language": "de", "questions": 1}])
        self.assertEqual(metrics.markets_text(d["markets"]), "buyers in the US (English) and Germany (German)")
        self.assertEqual(metrics.markets_text([{"country": "US", "language": "en"}, {"country": "GB", "language": "en"}]), "buyers in the US and the UK, in English")
        self.assertEqual(metrics.markets_text([{"country": "us", "language": "en"}]), "a buyer in the US, in English")

    def test_volume_asks_about_one_country_at_a_time(self):
        self.assertEqual([p for p, k in demand.phrases(self.cfg) if k == "question"], ["best crm for a small agency", "how do agencies track client follow-ups"])
        self.assertEqual([p for p, k in demand.phrases(self.cfg, "de") if k == "question"], ["best crm for a small agency"])
        self.assertEqual((demand.location(self.cfg, "DE"), demand.language_for(self.cfg, "DE"), demand.language_for(self.cfg)), (2276, "de", "en"))
        code, out = run("-C", self.dir, "volume", "--dry-run", "--country", "de")
        self.assertEqual(code, 0)
        self.assertIn("AI search volume in Germany of 4 phrases", out)                # 2 topics, 2 brands... minus the US-only question
        with self.assertRaises(SystemExit) as e:
            run("-C", self.dir, "volume", "--dry-run", "--country", "xx")
        self.assertIn("not available for the country XX", str(e.exception))


class Report(unittest.TestCase):
    def setUp(self):
        self.dir = project()
        self.cfg, self.conn = config.load(self.dir), config.db(self.dir)
        self.addCleanup(self.conn.close)
        scan.run(self.cfg, self.conn, ask=ask, workers=1, log=lambda s: None, today=DAY)
        self.m = metrics.compute(self.conn, self.cfg, 30, today=DAY)

    def test_the_numbers_split_by_country(self):
        by = {c["country"]: c for c in self.m["countries"]}
        self.assertEqual((by["US"]["visibility"], by["US"]["questions"], by["US"]["languages"]), (1.0, 2, ["en"]))
        self.assertEqual((by["DE"]["visibility"], by["DE"]["questions"], by["DE"]["languages"]), (0.0, 1, ["de"]))
        self.assertEqual(sorted((p["prompt"][:8], p["country"], p["language"], p["visibility"]) for p in self.m["prompts"]),
                         [("best crm", "DE", "de", 0.0), ("best crm", "US", "en", 1.0), ("how do a", "US", "en", 1.0)])
        self.assertEqual(self.m["coverage"]["markets"], [{"country": "US", "language": "en"}, {"country": "DE", "language": "de"}])
        self.assertEqual(self.m["prompts_n"], 3)
        self.assertEqual({a["country"] for a in self.m["latest"]["answers"]["best crm for a small agency"]}, {"US", "DE"})

    def test_the_page_shows_the_split_the_chips_and_a_country_filter(self):
        page = report.render(self.m, [], None)
        self.assertIn("The questions were asked in the US (English) and Germany (German).", page)
        self.assertIn('<h2 id="by-country">By country</h2>', page)
        self.assertIn('data-k="country" data-v="DE"', page)
        self.assertEqual(page.count('data-country="DE"'), 1)
        self.assertEqual(page.count('data-country="US"'), 2)
        self.assertIn('<span class="chip" title="Asked in Germany">DE</span>', page)
        de_row = page[page.index('data-country="DE"'):]
        de_row = de_row[:de_row.index("</tr>", de_row.index("arow")) if "arow" in de_row else len(de_row)]
        self.assertIn("Kleine Agenturen", de_row)                                     # the German row shows the German answer
        self.assertNotIn("Most small agencies", de_row)                               # not the US one to the same words
        md = report.markdown(self.m, [])
        self.assertIn("## By country", md)
        self.assertIn("| DE | 1 | 0% |", md)
        self.assertIn("(DE) |", md)

    def test_one_language_shared_reads_as_a_list_of_countries(self):
        m = dict(self.m, coverage=dict(self.m["coverage"], markets=[{"country": "US", "language": "en"}, {"country": "GB", "language": "en"}, {"country": "AU", "language": "en"}]))
        self.assertIn("asked in the US, the UK and Australia, in English", report.covers(m))
        self.assertIn("gestellt in den USA, Großbritannien und Australien, auf Englisch", report.covers(m, report.Lang("de")))
        page = report.render(self.m, [], None, lang="de")
        self.assertIn('<h2 id="by-country">Nach Land</h2>', page)
        self.assertIn('title="Gestellt in Deutschland"', page)
        self.assertIn("gestellt in den USA (Englisch) und Deutschland (Deutsch)", page)

    def test_a_project_in_one_country_reads_as_before(self):
        d = project(TOML.replace('country = "de"\nlanguage = "DE"\n', ""))
        with self.assertRaises(SystemExit):
            config.load(d)                                                            # the same words twice at home
        d = project(TOML.replace('[[prompt]]\ntext = "best crm for a small agency"\ntopic = "CRM"\npersona = "shopper"\ncountry = "de"\nlanguage = "DE"\n', ""))
        cfg, conn = config.load(d), config.db(d)
        self.addCleanup(conn.close)
        scan.run(cfg, conn, ask=ask, workers=1, log=lambda s: None, today=DAY)
        m = metrics.compute(conn, cfg, 30, today=DAY)
        page = report.render(m, [], None)
        self.assertEqual(len(m["countries"]), 1)
        self.assertIn("asked as a buyer in the US, in English", page)
        self.assertNotIn("By country", page)
        self.assertNotIn('data-country="', page)                                      # the script names the attribute; no row carries it
        self.assertNotIn("Asked in the US", page)
        self.assertNotIn("## By country", report.markdown(m, []))

    def test_the_export_carries_the_country(self):
        out = Path(tempfile.mkdtemp())
        report.export_answers(self.conn, out, 30, today=DAY)
        with open(out / "answers.csv", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(sorted((r["question"][:8], r["country"]) for r in rows), [("best crm", "DE"), ("best crm", "US"), ("how do a", "US")])


if __name__ == "__main__":
    unittest.main()
