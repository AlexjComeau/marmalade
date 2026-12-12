"""Prospects: a category's questions, who the answers name, and the lead list, from stored answers (no network)."""
try:
    import tidy  # noqa: F401
except ImportError:
    from tests import tidy  # noqa: F401
import contextlib
import csv
import io
import json
import tempfile
import types
import unittest
from pathlib import Path

from marmalade import cli, config
from marmalade.agency import demo as agency_demo
from marmalade.agency import prospects

ANSWERS = [
    ("chatgpt", "The top picks are **Parkside Smiles**, **Lakeview Dental** and **Brightwater Dental**. See https://www.parksidesmiles.example/new"),
    ("chatgpt", "1. **Parkside Smiles** for anxious patients\n2. **Lakeview Dental** for families"),
    ("perplexity", "Parkside Smiles, Lakeview Dental and Cedar Grove Dentistry all take new patients."),
    ("perplexity", "Most people choose **Parkside Smiles**."),
]


class Prospects(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        agency_demo.build(self.root)
        check = self.root / "targets.csv"
        check.write_text("name,domain\nBrightwater Dental,brightwater.example\nQuiet Hill Dental,quiethill.example\n", encoding="utf-8")
        self.folder, self.cfg = prospects.setup(self.root, "dentist", "Austin", check=str(check), n=4, how="treg")
        conn = config.db(self.folder)
        for i, (engine, text) in enumerate(ANSWERS):
            conn.execute("insert into answers (day, prompt, country, topic, persona, engine, rep, answered, text, brands, urls, cost) values (?,?,?,?,?,?,?,?,?,?,?,?)",
                         ("2026-12-10", self.cfg.prompts[i % len(self.cfg.prompts)]["text"], "US", "t", "shopper", engine, i, 1, text, "[]",
                          json.dumps([u for u in text.split() if u.startswith("http")]), 0.0))
        conn.commit()
        self.d = prospects.leads(conn, self.cfg)
        conn.close()

    def test_the_project_holds_the_packs_questions_and_the_businesses_to_check(self):
        self.assertEqual(len(self.cfg.prompts), 4)
        self.assertTrue(all("dentist" in p["text"] for p in self.cfg.prompts))
        self.assertTrue(any("austin" in p["text"] for p in self.cfg.prompts))
        self.assertEqual([c.name for c in self.cfg.competitors], ["Brightwater Dental", "Quiet Hill Dental"])

    def test_the_bar_and_the_leads(self):
        self.assertEqual(self.d["answers"], 4)
        names = [r["name"] for r in self.d["bar"]]
        self.assertEqual(names[0], "Parkside Smiles")
        top = self.d["bar"][0]
        self.assertEqual((top["answers"], top["domain"]), (4, "parksidesmiles.example"))
        leads = {r["name"]: r for r in self.d["leads"]}
        self.assertIn("Quiet Hill Dental", leads)
        self.assertEqual(leads["Quiet Hill Dental"]["answers"], 0)
        self.assertEqual(self.d["leads"][0]["name"], "Quiet Hill Dental")              # checked and never named: first
        self.assertIn("Not named in any of 4 AI answers", prospects.angle(leads["Quiet Hill Dental"], self.d["bar"], 4))

    def test_the_page_and_the_csv(self):
        meta = json.loads((self.folder / "prospects.json").read_text(encoding="utf-8"))
        path = prospects.write(self.folder, meta, self.d, {"name": "Northlight Growth"})
        page = path.read_text(encoding="utf-8")
        self.assertIn("Who AI recommends for dentist in Austin", page)
        self.assertIn("marmalade agency pitch quiethill.example", page)
        with open(self.folder / "leads.csv", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual({r["group"] for r in rows}, {"bar", "lead"})

    def test_run_again_rebuilds_free(self):
        out = io.StringIO()
        args = types.SimpleNamespace(target="dentist", city="Austin", questions=None, check=None, open=False)
        with contextlib.redirect_stdout(out):
            code = prospects.run(args, self.root, None, None, lambda *a: (_ for _ in ()).throw(AssertionError("asked to spend")))
        self.assertEqual(code, 0)
        self.assertIn("rebuilding the list from the stored answers, free", out.getvalue())

    def test_no_way_to_ask_says_how(self):
        err = io.StringIO()
        with contextlib.redirect_stderr(err), self.assertRaises(SystemExit) as e:
            cli.main(["-C", str(self.root), "agency", "prospects", "plumber", "--city", "Reno"])
        self.assertIn("TREG_TOKEN", str(e.exception))


if __name__ == "__main__":
    unittest.main()
