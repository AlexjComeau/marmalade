try:
    import tidy  # noqa: F401  (the run's temporary folders are removed when it ends)
except ImportError:                     # run as tests.test_x from the top folder
    from tests import tidy  # noqa: F401
import json
import os
import tempfile
import unittest
from pathlib import Path

from marmalade import cli, config, draft

PAGE = ('<html><head><title>Acme Desk | Help desk for small teams</title>'
        '<meta name="description" content="Acme Desk is a shared inbox &amp; help desk for small teams.">'
        '<meta content="Acme Desk" property="og:site_name"></head><body></body></html>')
REPLY = {"description": "Acme Desk is a help desk for small support teams.",
         "rivals": [{"name": "Harborline", "domain": "https://www.harborline.example/"}, {"name": "Acme Desk", "domain": "acmedesk.example"}, {"name": "Pipewell"}],
         "audiences": ["Support lead", "Founder"],
         "questions": [{"text": "best help desk for a five person team", "topic": "Small teams", "intent": "shortlist", "audience": "Founder"},
                       {"text": "is harborline better than acme desk", "topic": "Comparisons", "intent": "versus"},
                       {"text": "Best help desk for a five person team", "topic": "Duplicate"},
                       {"text": 'shared inbox with a "free" plan', "topic": "Pricing", "intent": "not_an_intent"}]}


def perplexity(obj):
    return json.dumps({"output": [{"type": "message", "content": [{"text": "Here you go [web:1]\n```json\n" + json.dumps(obj) + "\n```"}]}]})


class FromASite(unittest.TestCase):
    def test_read_site_finds_name_and_description(self):
        site = draft.read_site("https://www.acmedesk.example/", get=lambda url, timeout=20: (200, PAGE))
        self.assertEqual((site["domain"], site["name"], site["ok"]), ("acmedesk.example", "Acme Desk", True))
        self.assertEqual(site["description"], "Acme Desk is a shared inbox & help desk for small teams.")
        bare = draft.read_site("northpeak.example", get=lambda url, timeout=20: (200, "<title>Plan work faster - Northpeak</title>"))
        self.assertEqual((bare["name"], bare["description"]), ("Northpeak", "Plan work faster"))
        dead = draft.read_site("gone.example", get=lambda url, timeout=20: (0, ""))
        self.assertEqual((dead["name"], dead["ok"]), ("Gone", False))
        self.assertEqual(draft.read_site("shop.acme.co.uk", get=lambda url, timeout=20: (0, ""))["name"], "Acme")

    def test_draft_keeps_only_questions_any_brand_could_win(self):
        site = {"domain": "acmedesk.example", "name": "Acme Desk", "description": "", "ok": True}
        seen = {}

        def call(tool, payload, method, tag, max_cost):
            seen.update(tool=tool, payload=payload, max_cost=max_cost)
            return perplexity(REPLY), 0.012

        d, cost = draft.draft(site, call=call)
        self.assertEqual(cost, 0.012)
        self.assertEqual(seen["tool"], "perplexity.web.answer.low")
        self.assertIn("acmedesk.example", seen["payload"]["input"])
        self.assertLessEqual(seen["max_cost"], 0.10)
        self.assertEqual([(r.name, r.domain) for r in d["rivals"]], [("Harborline", "harborline.example"), ("Pipewell", "")])   # never yourself
        self.assertEqual([p["text"] for p in d["prompts"]], ["best help desk for a five person team", 'shared inbox with a "free" plan'])
        self.assertEqual([p["intent"] for p in d["prompts"]], ["shortlist", None])
        self.assertEqual(draft.draft(site, call=lambda *a, **k: ("the engine was down", 0.0)), (None, 0.0))

    def test_compact_and_cut_off_replies_are_read(self):
        site = {"domain": "acmedesk.example", "name": "Acme Desk", "description": "", "ok": True}
        seen = {}
        compact = ('{"description":"A help desk.","rivals":[["Harborline","harborline.example"],["Pipewell","pipewell.example"]],"audiences":["Founder"],'
                   '"questions":[["best help desk for a small team","Small teams","shortlist"],["how do we stop losing support emails","Shared inbox","problem"],'
                   '["help desk with a free plan","Pricing","choosing"],["which help desk is eas')                       # cut off mid-question

        def call(tool, payload, method, tag, max_cost):
            seen.update(payload)
            return json.dumps({"output": [{"type": "message", "content": [{"text": compact}]}]}), 0.004

        d, _ = draft.draft(site, call=call)
        self.assertLessEqual(seen["max_output_tokens"], 1024)                                        # the tool refuses more
        self.assertLessEqual(seen["max_steps"], 3)
        self.assertEqual([r.domain for r in d["rivals"]], ["harborline.example", "pipewell.example"])
        self.assertEqual([(p["topic"], p["intent"]) for p in d["prompts"]], [("Small teams", "shortlist"), ("Shared inbox", "problem"), ("Pricing", "choosing")])
        two = json.dumps({"output": [{"type": "message", "content": [{"text": '{"questions":[["help desk that sorts tickets itself","problem"]]}'}]}]})
        d, _ = draft.draft(site, call=lambda *a, **k: (two, 0.002))                                  # the live model once sent [question, intent]
        self.assertEqual((d["prompts"][0]["topic"], d["prompts"][0]["intent"]), ("Has a problem", "problem"))

    def test_wordings_nested_under_their_topic(self):
        site = {"domain": "acmedesk.example", "name": "Acme Desk", "description": "", "ok": True}
        reply = {"rivals": [["Harborline", "harborline.example"]],
                 "topics": [["shared inbox", [["which help desk should a shopify store use", "shortlist"],
                                              ["what should a shopify store use for order emails", "choosing"],
                                              ["is harborline good for a shopify store", "versus"],             # names a competitor: dropped
                                              ["how do we stop losing support emails", "problem"]]],
                            {"topic": "Pricing", "questions": [{"question": "which help desk has a free plan for shopify", "intent": "shortlist"},
                                                               {"text": "what help desk is cheapest for a small store", "intent": "choosing"}]},
                            {"Live chat": [["which live chat app should a shopify store use", "shortlist"]]}]}
        d, _ = draft.draft(site, call=lambda *a, **k: (perplexity(reply), 0.004))
        self.assertEqual([(p["topic"], p["intent"]) for p in d["prompts"]],
                         [("shared inbox", "shortlist"), ("shared inbox", "choosing"), ("shared inbox", "problem"),
                          ("Pricing", "shortlist"), ("Pricing", "choosing"), ("Live chat", "shortlist")])
        self.assertIn('"topics":[["', draft.ASK)                                   # the shape the live model kept to
        from marmalade import scan
        first = scan.sample(d["prompts"], 4)                                    # a first look takes each topic's first wordings
        self.assertEqual([p["text"] for p in first], ["which help desk should a shopify store use", "which help desk has a free plan for shopify",
                                                      "which live chat app should a shopify store use", "what should a shopify store use for order emails"])

    def test_cut_off_nested_reply_keeps_every_whole_wording(self):
        site = {"domain": "acmedesk.example", "name": "Acme Desk", "description": "", "ok": True}
        cut = ('{"niche":["shopify"],"rivals":[["Harborline","harborline.example"]],"topics":[["shared inbox",[["which help desk should a shopify store use",'
               '"shortlist"],["how do we stop losing support emails","problem"]]],["pricing",[["which help desk has a free plan","shortlist"],["what is the che')
        d, _ = draft.draft(site, call=lambda *a, **k: (json.dumps({"output": [{"type": "message", "content": [{"text": cut}]}]}), 0.004))
        self.assertEqual([(p["topic"], p["text"]) for p in d["prompts"]],
                         [("shared inbox", "which help desk should a shopify store use"), ("shared inbox", "how do we stop losing support emails"),
                          ("pricing", "which help desk has a free plan")])
        self.assertEqual(d["niche"], ["shopify"])

    def test_written_project_loads(self):
        d = tempfile.mkdtemp()
        site = {"domain": "acmedesk.example", "name": 'Acme "Desk"', "description": "A help desk.", "ok": True}
        drafted, _ = draft.draft(dict(site, name="Acme Desk"), call=lambda *a, **k: (perplexity(REPLY), 0.01))
        draft.write_project(d, site, drafted)
        cfg = config.load(d)
        self.assertEqual((cfg.brand.name, cfg.brand.domain), ('Acme "Desk"', "acmedesk.example"))
        self.assertEqual([c.name for c in cfg.competitors], ["Harborline", "Pipewell"])
        self.assertEqual(len(cfg.prompts), 2)
        self.assertEqual(cfg.prompts[0]["audience"], "Founder")
        self.assertIn("help desk for small support teams", (Path(d) / "facts.md").read_text(encoding="utf-8"))
        self.assertIn("max_cost", (Path(d) / config.CONFIG).read_text(encoding="utf-8"))

    def test_cli_init_site_without_and_with_a_draft(self):
        real_read, real_draft = draft.read_site, draft.draft
        draft.read_site = lambda domain, get=None: real_read(domain, get=lambda url, timeout=20: (200, PAGE))
        try:
            d = tempfile.mkdtemp()
            self.assertEqual(cli.main(["-C", d, "init", "--site", "acmedesk.example", "--no-draft"]), 0)
            cfg = config.load(d)
            self.assertEqual((cfg.brand.name, len(cfg.competitors), len(cfg.prompts)), ("Acme Desk", 0, 1))
            with self.assertRaises(SystemExit):
                cli.main(["-C", d, "init", "--site", "acmedesk.example"])            # never overwrites a project
            d2 = tempfile.mkdtemp()
            os.environ["TREG_TOKEN"] = "test-token"
            draft.draft = lambda site: real_draft(site, call=lambda *a, **k: (perplexity(REPLY), 0.011))
            self.assertEqual(cli.main(["-C", d2, "init", "--site", "acmedesk.example"]), 0)
            self.assertEqual(len(config.load(d2).prompts), 2)
        finally:
            draft.read_site, draft.draft = real_read, real_draft


if __name__ == "__main__":
    unittest.main()
