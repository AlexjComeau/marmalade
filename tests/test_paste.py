"""The paste pack: ask the apps yourself, paste the answers back, and they are stored like a scan's, for nothing."""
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
from pathlib import Path

from marmalade import cli, config, mcp, metrics, paste, report

TOML = '''[brand]
name = "Lumen"
domain = "lumen.example"

[[competitor]]
name = "Harborline"
domain = "harborline.example"

[[competitor]]
name = "Pipewell"
domain = "pipewell.example"

[scan]
engines = ["perplexity"]

[[prompt]]
text = "best crm for a small agency"
topic = "CRM"
persona = "shopper"

[[prompt]]
text = "harborline alternative for freelancers"
topic = "Alternatives"
persona = "shopper"

[[prompt]]
text = "simple crm with email sync"
topic = "CRM"
persona = "newcomer"
'''
DAY = datetime.date(2026, 12, 7)


def quiet(fn, *a):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = fn(*a)
        except SystemExit as e:
            code = e.code if isinstance(e.code, int) else 1
            err.write(str(e))
    return code, out.getvalue(), err.getvalue()


def filled(text, answers):
    for q, a in answers.items():
        head = f"=== {q}"
        i = text.index(head)
        j = text.index(paste.EMPTY, i)
        text = text[:j] + a + text[j + len(paste.EMPTY):]
    return text


class Paste(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        (self.root / "marmalade.toml").write_text(TOML, encoding="utf-8")
        self.cfg = config.load(self.root)
        self.conn = config.db(self.root)
        self.addCleanup(self.conn.close)

    def rows(self):
        return [dict(r) for r in self.conn.execute("select * from answers order by prompt, rep")]

    def test_the_pack_holds_the_scored_questions_and_says_why_one_is_missing(self):
        text = paste.pack(self.cfg, "chatgpt", today=DAY)
        self.assertTrue(text.startswith("<!-- marmalade paste: engine=chatgpt day=2026-12-07 -->"))
        self.assertIn("# Lumen: 2 questions for ChatGPT", text)
        self.assertIn("=== Q1: best crm for a small agency ===", text)
        self.assertIn("=== Q2: simple crm with email sync ===", text)
        self.assertNotIn("harborline alternative", text)            # names a tracked brand, so it is not scored
        self.assertIn("Questions that name a tracked brand are not here", text)
        self.assertIn("marmalade paste --import paste-chatgpt-2026-12-07.md", text)
        self.assertIn("# Lumen: 1 question for ChatGPT", paste.pack(self.cfg, "chatgpt", 1, DAY))
        with self.assertRaises(SystemExit):
            paste.pack(self.cfg, "bard", today=DAY)

    def test_parse_reads_back_the_answers_and_drops_the_empty_ones(self):
        text = filled(paste.pack(self.cfg, "gemini", today=DAY), {"Q1": "Lumen and Pipewell.\nSee https://lumen.example/pricing."})
        engine, day, items = paste.parse(text)
        self.assertEqual((engine, day), ("gemini", DAY))
        self.assertEqual(items, [("best crm for a small agency", "Lumen and Pipewell.\nSee https://lumen.example/pricing.")])
        self.assertEqual(paste.links("a https://x.example/a. and https://x.example/a, then (https://y.example/b)"),
                         ["https://x.example/a", "https://y.example/b"])

    def test_stored_like_a_scan_answer_for_nothing_and_marked_pasted(self):
        items = [("Best CRM for a small agency ", "Pipewell is fine, but Lumen fits an agency best: https://lumen.example/agency"),
                 ("a question nobody tracks", "Lumen.")]
        saved, skipped, already = paste.store(self.conn, self.cfg, "perplexity", items, DAY)
        self.assertEqual((saved, skipped, already), (1, ["a question nobody tracks"], 0))
        r = self.rows()[0]
        self.assertEqual((r["day"], r["prompt"], r["engine"], r["rep"], r["cost"], r["answered"]), ("2026-12-07", "best crm for a small agency", "perplexity", 0, 0.0, 1))
        self.assertEqual(json.loads(r["brands"]), ["Pipewell", "Lumen"])
        self.assertEqual(json.loads(r["urls"]), ["https://lumen.example/agency"])
        self.assertEqual(json.loads(r["via"]), {"paste": True})
        self.assertTrue(paste.is_pasted(r))

    def test_a_scan_answer_is_never_replaced_and_the_same_paste_is_kept_once(self):
        self.conn.execute("insert into answers (day, prompt, country, topic, persona, engine, rep, answered, text, brands, urls, cost) "
                          "values (?,?,?,?,?,?,?,?,?,?,?,?)", ("2026-12-07", "best crm for a small agency", self.cfg.country.upper(), "CRM", "shopper",
                                                               "perplexity", 0, 1, "Harborline.", '["Harborline"]', "[]", 0.004))
        items = [("best crm for a small agency", "Lumen.")]
        self.assertEqual(paste.store(self.conn, self.cfg, "perplexity", items, DAY), (1, [], 0))
        self.assertEqual(paste.store(self.conn, self.cfg, "perplexity", items, DAY), (0, [], 1))
        rows = self.rows()
        self.assertEqual([(r["rep"], r["text"], r["cost"]) for r in rows], [(0, "Harborline.", 0.004), (1, "Lumen.", 0.0)])

    def test_the_cli_writes_the_pack_and_imports_it_from_the_project_folder(self):
        code, out, _ = quiet(cli.main, ["-C", str(self.root), "paste", "--engine", "perplexity"])
        self.assertEqual(code, 0)
        name = paste.filename("perplexity", datetime.date.today())
        self.assertIn(f"marmalade paste --import {name}", out)
        self.assertIn("It costs nothing", out)
        code, out, _ = quiet(cli.main, ["-C", str(self.root), "paste", "--engine", "perplexity"])
        self.assertIn("already here", out)
        path = self.root / name
        path.write_text(filled(path.read_text(encoding="utf-8"), {"Q1": "Lumen, then Harborline."}), encoding="utf-8")
        here = os.getcwd()
        os.chdir(tempfile.mkdtemp())                              # the bare file name is found in the project folder
        self.addCleanup(os.chdir, here)
        code, out, _ = quiet(cli.main, ["-C", str(self.root), "paste", "--import", name])
        self.assertEqual(code, 0)
        self.assertIn("Stored 1 answer pasted from Perplexity", out)
        self.assertIn("Lumen is named in 1 of 1 answer", out)
        code, out, _ = quiet(cli.main, ["-C", str(self.root), "paste", "--import", name])
        self.assertEqual(code, 0)
        self.assertIn("Nothing new", out)
        code, _, err = quiet(cli.main, ["-C", str(self.root), "paste", "--import", "missing.md"])
        self.assertEqual(code, 1)
        self.assertIn("missing.md is not here", err)

    def test_a_pack_with_no_answers_or_no_engine_says_so(self):
        empty = self.root / "empty.md"
        empty.write_text(paste.pack(self.cfg, "chatgpt", today=DAY), encoding="utf-8")
        with self.assertRaisesRegex(SystemExit, "no answers"):
            paste.import_file(self.conn, self.cfg, empty)
        bare = self.root / "bare.md"
        bare.write_text("=== Q1: best crm for a small agency ===\nLumen.\n", encoding="utf-8")
        with self.assertRaisesRegex(SystemExit, "which app"):
            paste.import_file(self.conn, self.cfg, bare)
        self.assertEqual(paste.import_file(self.conn, self.cfg, bare, engine="copilot")[2], 1)

    def test_the_report_counts_them_and_says_they_were_pasted(self):
        paste.store(self.conn, self.cfg, "chatgpt", [("best crm for a small agency", "Lumen."), ("simple crm with email sync", "Pipewell.")])
        m = metrics.compute(self.conn, self.cfg, 30)
        row = next(s for s in m["engines"] if s["engine"] == "chatgpt")
        self.assertEqual((row["answers"], row["named"], row["pasted"]), (2, 1, 2))
        page = report.render(m, [], None)
        self.assertIn("ChatGPT: 2 of 2 answers pasted in by hand, from the app itself.", page)


class PasteTools(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        (self.root / "marmalade.toml").write_text(TOML, encoding="utf-8")

    def call(self, name, **arguments):
        res = mcp.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": name, "arguments": arguments}}, str(self.root))["result"]
        text = res["content"][0]["text"]
        return (text, True) if res.get("isError") else (json.loads(text), False)

    def test_listed_and_in_the_schema(self):
        self.assertIn("get_paste_pack", mcp.TOOLS)
        self.assertIn("import_pasted_answers", mcp.TOOLS)
        self.assertIn("never write", mcp.TOOLS["import_pasted_answers"][0])
        tools = cli.schema()["mcp"]["project"]["tools"]
        self.assertIn("import_pasted_answers", tools)

    def test_pack_then_import(self):
        got, err = self.call("get_paste_pack", engine="perplexity", questions=5)
        self.assertFalse(err)
        self.assertEqual(got["questions"], ["best crm for a small agency", "simple crm with email sync"])
        self.assertEqual((got["where"], got["cost"]), ("perplexity.ai", 0))
        got, err = self.call("import_pasted_answers", engine="perplexity",
                             answers=[{"question": "best crm for a small agency", "answer": "Lumen, https://lumen.example"},
                                      {"question": "not tracked", "answer": "Lumen"}, {"question": "simple crm with email sync", "answer": "  "}])
        self.assertFalse(err)
        self.assertEqual((got["saved"], got["already_stored"], got["not_a_question"], got["cost"]), (1, 0, ["not tracked"], 0))
        self.assertEqual(got["last_30_days"], {"answers": 1, "named": 1, "visibility": 1.0})
        got, _ = self.call("import_pasted_answers", engine="perplexity", answers=[{"question": "best crm for a small agency", "answer": "Lumen, https://lumen.example"}])
        self.assertEqual((got["saved"], got["already_stored"]), (0, 1))

    def test_bad_input_is_refused(self):
        for args in ({"engine": "bard", "answers": [{"question": "q", "answer": "a"}]}, {"engine": "chatgpt", "answers": "Lumen"},
                     {"engine": "chatgpt", "answers": [{"question": "q"}]}, {"engine": "chatgpt", "answers": []}):
            _, err = self.call("import_pasted_answers", **args)
            self.assertTrue(err, args)
        _, err = self.call("get_paste_pack", engine="bard")
        self.assertTrue(err)


if __name__ == "__main__":
    unittest.main()
