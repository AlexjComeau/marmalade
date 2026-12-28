"""Proof: what shipped work changed, with quotes, and the answers that changed for you."""
try:
    import tidy  # noqa: F401
except ImportError:
    from tests import tidy  # noqa: F401
import datetime
import json
import tempfile
import unittest
from pathlib import Path

from marmalade import config, demo, mcp, metrics, proof, report, research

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
engines = ["chatgpt", "perplexity"]

[[prompt]]
text = "best crm for an agency"
topic = "CRM"
persona = "shopper"
'''
TODAY = datetime.date(2026, 12, 10)
Q = "best crm for an agency"


class Proof(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        (self.root / "marmalade.toml").write_text(TOML, encoding="utf-8")
        self.cfg = config.load(self.root)
        self.conn = config.db(self.root)
        self.addCleanup(self.conn.close)

    def answer(self, day, engine, text, rep=0):
        from marmalade import score
        self.conn.execute("insert into answers (day, prompt, country, topic, persona, engine, rep, answered, text, brands, urls, cost) "
                          "values (?,?,?,?,?,?,?,?,?,?,?,?)",
                          (day, Q, "US", "CRM", "shopper", engine, rep, 1, text, json.dumps(score.brands_in(text, self.cfg.brands)), "[]", 0.0))

    def ship(self, day, url="https://lumen.example/agencies"):
        self.conn.execute("insert into actions (id, kind, title, prompts, status, handoff) values (?,?,?,?,?,?)",
                          ("a1", "write", "Publish the agency guide", json.dumps([Q]), "open", "Write it."))
        research.set_status(self.conn, self.cfg, "a1", "shipped", today=day, url=url)

    def test_shipped_work_with_before_and_after_and_quotes(self):
        for d in ("2026-11-20", "2026-11-25"):
            self.answer(d, "chatgpt", "Harborline is the usual pick for agencies. Pipewell is cheaper.")
        self.ship(datetime.date(2026, 11, 26))
        for d in ("2026-12-01", "2026-12-08"):
            self.answer(d, "chatgpt", "For agencies, Lumen is the CRM built around client work. Harborline is the other option.")
        t = proof.timeline(self.conn, self.cfg, TODAY)
        self.assertEqual(len(t), 1)
        t = t[0]
        self.assertEqual((t["day"], t["before"], t["after"], t["answers_since"], t["url"]), ("2026-11-26", 0.0, 1.0, 2, "https://lumen.example/agencies"))
        self.assertEqual(t["quote_before"]["named"], ["Harborline", "Pipewell"])
        self.assertIn("Harborline is the usual pick", t["quote_before"]["quote"])
        self.assertEqual(t["quote_after"]["day"], "2026-12-08")
        self.assertTrue(t["quote_after"]["quote"].startswith("For agencies, Lumen is the CRM"))

    def test_waiting_when_nothing_came_in_since(self):
        self.answer("2026-11-20", "chatgpt", "Harborline.")
        self.ship(datetime.date(2026, 12, 9))
        t = proof.timeline(self.conn, self.cfg, TODAY)[0]
        self.assertIsNone(t["after"])
        self.assertIn("waiting for answers", proof.text(proof.compute(self.conn, self.cfg, TODAY)))

    def test_open_work_is_not_proof(self):
        self.conn.execute("insert into actions (id, kind, title, prompts, status) values ('b', 'write', 'Not done', '[]', 'open')")
        self.assertEqual(proof.timeline(self.conn, self.cfg, TODAY), [])
        self.assertIn("No work marked shipped yet", proof.text(proof.compute(self.conn, self.cfg, TODAY)))

    def test_diffs_compare_the_two_newest_answers_yours_first(self):
        self.answer("2026-12-01", "chatgpt", "Harborline and Pipewell are the picks.")
        self.answer("2026-12-08", "chatgpt", "Lumen is the pick for agencies, then Harborline.")
        self.answer("2026-12-01", "perplexity", "Lumen and Harborline.")
        self.answer("2026-12-08", "perplexity", "Harborline only.")
        self.answer("2026-11-20", "perplexity", "Pipewell.")              # older than the two newest: ignored
        d = proof.diffs(self.conn, self.cfg, TODAY)
        self.assertEqual([(x["engine"], x["you"]) for x in d], [("chatgpt", "gained"), ("perplexity", "lost")])
        self.assertEqual((d[0]["added"], d[0]["dropped"]), (["Lumen"], ["Pipewell"]))
        self.assertTrue(d[0]["quote"].startswith("Lumen is the pick"))
        self.assertEqual(d[1]["previous"], "2026-12-01")

    def test_repeats_of_one_day_count_together(self):
        self.answer("2026-12-01", "chatgpt", "Harborline.")
        self.answer("2026-12-08", "chatgpt", "Harborline.", rep=0)
        self.answer("2026-12-08", "chatgpt", "Lumen.", rep=1)
        d = proof.diffs(self.conn, self.cfg, TODAY)
        self.assertEqual([(x["added"], x["dropped"]) for x in d], [(["Lumen"], [])])


class InTheReport(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cfg, conn = demo.build(Path(tempfile.mkdtemp()) / "demo")
        cls.m = metrics.compute(conn, cfg, 30)
        cls.root = cfg.root
        conn.close()

    def test_the_demo_shows_its_shipped_work(self):
        t = self.m["proof"]["timeline"]
        self.assertEqual([x["id"] for x in t], ["demo-agency-guide", "demo-api-docs"])
        self.assertGreater(t[1]["after"], t[1]["before"])

    def test_cards_markers_and_markdown(self):
        page = report.render(self.m, [], None)
        self.assertIn("What your work changed", page)
        self.assertIn('class="card pf"', page)
        self.assertIn('class="mark"', page)                         # the numbered line on the trend
        self.assertIn("Answers that changed", page)
        self.assertIn("## What your work changed", report.markdown(self.m, []))

    def test_the_agent_tool(self):
        res = mcp.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "get_proof", "arguments": {}}}, str(self.root))["result"]
        data = json.loads(res["content"][-2:][0]["text"])
        self.assertEqual(len(data["timeline"]), 2)


if __name__ == "__main__":
    unittest.main()
