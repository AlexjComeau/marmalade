"""The grader's report card and what it rests on: one question per line of facts.md, so a contradiction names the
line; every probability Jev gives is kept; a score inside the unsure band is said to be unsure; and scripts/eval.py
measures the whole chain (name match, Jev, cut-off) against labelled cases, offline from kept replies. No test here
calls Jev or spends anything, and every brand is made up."""
try:
    import tidy  # noqa: F401  (the run's temporary folders are removed when it ends)
except ImportError:
    from tests import tidy  # noqa: F401
import contextlib
import importlib.util
import io
import json
import tempfile
import unittest
from pathlib import Path

from marmalade import cli, config, demo, engines, metrics, research

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("marmalade_eval", ROOT / "scripts" / "eval.py")
ev = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ev)

FACTS = "# Facts\n\n- Lumen is a CRM for small agencies.\n- Lumen costs $12 per user per month.\n* Lumen has a 14-day free trial.\n\nTiny.\n"
ANSWER = ("Lumen is a CRM built for small agencies. It costs $15 per user per month and comes with a 14-day free trial. "
          "Harborline is the pricier alternative, and most agencies start with Lumen.")
BRANDS = [{"name": "Lumen", "domain": "lumen.example"}, {"name": "Harborline", "domain": "harborline.example"}]


def reply(**answers):
    """A reply in the shape Jev sends: a number is a yes-or-no chance, a string a choice, a dict a choice with its odds."""
    out = {}
    for k, v in answers.items():
        if isinstance(v, dict):
            out[k] = {"type": "choice", "choice": max(v, key=v.get), "probabilities": v}
        elif isinstance(v, str):
            out[k] = {"type": "choice", "choice": v}
        else:
            out[k] = {"type": "noul", "noul": v}
    return json.dumps({"model": "typesafe/jev-1.14-test", "answers": out})


def run(*argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        try:
            code = cli.main(list(argv))
        except SystemExit as e:
            code = e.code
    return code, out.getvalue()


class TheQuestions(unittest.TestCase):
    def test_each_line_of_facts_gets_its_own_question(self):
        self.assertEqual(engines.fact_lines(FACTS), ["Lumen is a CRM for small agencies.", "Lumen costs $12 per user per month.", "Lumen has a 14-day free trial."])
        self.assertEqual(len(engines.fact_lines("\n".join(f"Line number {k} says something." for k in range(40)))), engines.FACT_LINES)
        asked, key = engines.judge_request("Lumen", FACTS, ANSWER, named=["Lumen", "Harborline"], question="best crm for a small agency")
        q = asked["questions"]
        self.assertEqual([k for k in q if k.startswith("fact_")], ["fact_0", "fact_1", "fact_2"])
        self.assertIn('contradicts this line of <facts>: "Lumen costs $12 per user per month."', q["fact_1"]["instructions"])
        self.assertIn("Saying nothing about it is not a contradiction.", q["fact_1"]["instructions"])
        self.assertIn("wrong_fact", q)                                      # the question about the whole file stays, so old and new answers compare
        self.assertEqual(key, {"brand": "Lumen", "named": ["Lumen", "Harborline"], "others": [], "facts": engines.fact_lines(FACTS)})

    def test_no_facts_or_an_answer_that_does_not_name_you_asks_about_no_line(self):
        self.assertNotIn("fact_0", engines.judge_request("Lumen", "", ANSWER, named=["Lumen"])[0]["questions"])
        self.assertNotIn("fact_0", engines.judge_request("Lumen", FACTS, ANSWER, named=["Harborline"])[0]["questions"])
        self.assertEqual(engines.judge_request("Lumen", FACTS, ANSWER, named=[]), (None, None))

    def test_the_reply_names_the_contradicted_line_and_keeps_every_probability(self):
        asked, key = engines.judge_request("Lumen", FACTS, ANSWER, named=["Lumen", "Harborline"], others=["Zeta Desk"])
        g = engines.judge_read(reply(mention_0=0.99, mention_1=0.97, tone_0={"positive": 0.7, "neutral": 0.25, "mixed": 0.05, "negative": 0},
                                     tone_1="neutral", pick={"b0": 0.8, "b1": 0.15, "other": 0.05, "none": 0}, other_0={"rival": 0.9, "partner": 0.1, "other": 0},
                                     wrong_product=0.02, wrong_fact=0.88, fact_0=0.03, fact_1=0.93, fact_2=0.41), key)
        self.assertEqual(g["wrong_lines"], [{"line": "Lumen costs $12 per user per month.", "p": 0.93}, {"line": "Lumen has a 14-day free trial.", "p": 0.41}])
        self.assertEqual(g["facts_asked"], 3)
        self.assertEqual(g["odds"], {"tone": {"Lumen": {"positive": 0.7, "neutral": 0.25, "mixed": 0.05}}, "pick": {"Lumen": 0.8, "Harborline": 0.15, "other": 0.05},
                                     "others": {"Zeta Desk": {"rival": 0.9, "partner": 0.1}}})
        self.assertEqual((g["recommended"], g["tone"], g["mention"]), ("Lumen", "positive", {"Lumen": 0.99, "Harborline": 0.97}))
        self.assertIsNone(engines.judge_read("not json", key))
        self.assertNotIn("wrong_lines", engines.judge_read(reply(mention_0=0.9), key))      # a reply with no line scores says nothing about lines

    def test_judge_is_the_three_steps_in_a_row(self):
        seen = {}

        def call(tool, payload, method, tag, **kw):
            seen.update(tool=tool, payload=payload, tag=tag)
            return reply(mention_0=0.99, fact_1=0.9), 0.00004
        real, engines.call = engines.call, call
        self.addCleanup(setattr, engines, "call", real)
        g, cost = engines.judge("Lumen", FACTS, ANSWER, "tag-x", named=["Lumen"])
        self.assertEqual((seen["tool"], seen["tag"], cost), (engines.JUDGE_TOOL, "tag-x", 0.00004))
        self.assertEqual(g["wrong_lines"][0]["line"], "Lumen costs $12 per user per month.")


class TheNumbers(unittest.TestCase):
    def test_a_contradicted_line_flags_the_answer_and_an_unsure_score_does_not(self):
        sure = {"wrong_fact": 0.2, "wrong_lines": [{"line": "Lumen costs $12 per user per month.", "p": 0.93}]}
        self.assertEqual(metrics.wrong_lines(sure), ["Lumen costs $12 per user per month."])
        self.assertTrue(metrics.contradicts(sure))
        self.assertIsNone(metrics.unsure_fact(sure))
        maybe = {"wrong_fact": 0.55, "wrong_lines": [{"line": "Lumen has a 14-day free trial.", "p": 0.41}]}
        self.assertFalse(metrics.contradicts(maybe))
        self.assertEqual(metrics.unsure_fact(maybe), 0.55)
        self.assertIsNone(metrics.unsure_fact({"wrong_fact": 0.1}))
        self.assertTrue(metrics.contradicts({"wrong_fact": True}))          # grades stored before scores were kept still count
        self.assertEqual((metrics._unsure(0.3), metrics._unsure(0.31), metrics._unsure(0.69), metrics._unsure(0.7)), (False, True, True, False))

    def test_the_closest_sentence_is_a_pointer_and_stays_quiet_when_nothing_is_close(self):
        self.assertEqual(metrics.said_about(ANSWER, "Lumen costs $12 per user per month."), "It costs $15 per user per month and comes with a 14-day free trial.")
        self.assertEqual(metrics.said_about("Harborline is fine. Pipewell too.", "Lumen costs $12 per user per month."), "")

    def test_names_jev_was_unsure_about_are_not_counted_and_are_reported_apart_from_namesakes(self):
        answers = [{"grade": {"model": "typesafe/jev-1.14", "mention": {"Lumen": 0.62, "Harborline": 0.98}}},
                   {"grade": {"model": "typesafe/jev-1.14", "mention": {"Lumen": 0.41}}},
                   {"grade": {"model": "typesafe/jev-1.14", "mention": {"Lumen": 0.05}}}]
        j = metrics.jev(answers)
        self.assertEqual((j["unsure"], j["namesakes"]), ({"Lumen": 2}, {"Lumen": 1}))       # 0.62 and 0.41 are unsure; 0.05 is a clear namesake
        self.assertEqual(engines.MENTION_MIN, engines.UNSURE[1])            # a name counts from the top of the band, so unsure is never counted


class TheReport(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.cfg, self.conn = demo.build(self.dir)
        self.addCleanup(self.conn.close)
        rows = config.rows(self.conn, "select id, grade from answers where answered = 1 and brands like '%Lumen%' and grade is not null order by day desc, id limit 3")
        line = "Lumen costs $12 per user per month."
        grades = [{"wrong_fact": 0.91, "wrong_lines": [{"line": line, "p": 0.93}]}, {"wrong_fact": 0.5}, {"mention": {"Lumen": 0.6}}]
        for r, extra in zip(rows, grades):
            g = dict(r["grade"], wrong_fact=0.01, wrong_product=0.01)
            g.update(extra)
            if "mention" in extra:
                g["mention"] = dict(r["grade"].get("mention") or {}, **extra["mention"])
            self.conn.execute("update answers set grade = ?, text = text || ? where id = ?", (json.dumps(g), " Lumen costs $15 per user per month.", r["id"]))
        self.conn.commit()

    def test_the_report_names_the_line_the_closest_sentence_and_what_was_unsure(self):
        m = metrics.compute(self.conn, self.cfg, 30)
        flag = next(f for f in m["accuracy"]["flags"] if f.get("lines"))
        self.assertEqual(flag["lines"], ["Lumen costs $12 per user per month."])
        self.assertIn("$15 per user per month", flag["says"])
        self.assertGreaterEqual(len(m["accuracy"]["unsure"]), 1)
        self.assertEqual(m["jev"]["unsure"].get("Lumen"), 1)
        run("-C", self.dir, "report")
        page = Path(self.dir, "marmalade-report.html").read_text(encoding="utf-8")
        self.assertIn("Contradicts this line of facts.md: Lumen costs $12 per user per month.", page)
        self.assertIn("Closest sentence in the answer:", page)
        self.assertIn("may contradict facts.md: Jev was unsure (a score between 0.30 and 0.70)", page)
        self.assertIn("It was unsure about 1 name (a score between 0.30 and 0.70), and those are not counted either: Lumen (1).", page)

    def test_the_plan_names_the_line_to_correct(self):
        research.write_plan(self.conn, self.cfg)
        fixes = [a for a in research.plan(self.conn) if a["id"].startswith("fx") or "contradicts facts.md" in (a.get("why") or "")]
        named = [a for a in fixes if 'Lumen costs $12 per user per month.' in (a.get("why") or "")]
        self.assertTrue(named, [a.get("why") for a in fixes][:3])
        self.assertIn("facts", named[0]["evidence"])


class TheReportCard(unittest.TestCase):
    """scripts/eval.py on two made-up cases with made-up replies: the arithmetic, the stale check and the floor."""

    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.set = self.dir / "mini.jsonl"
        self.cases = [
            {"id": "t-1", "kind": "common_word", "brands": BRANDS, "question": "best crm for agencies",
             "answer": "Lumen output matters for a desk lamp: 800 is plenty. For a CRM, Harborline is the one most agencies pick, since it is simple.",
             "truth": {"mention": {"Lumen": False, "Harborline": True}, "recommended": "Harborline"}, "note": "the unit of light"},
            {"id": "t-2", "kind": "fact", "brands": BRANDS, "question": "what does lumen cost", "facts": engines.fact_lines(FACTS), "answer": ANSWER,
             "truth": {"mention": {"Lumen": True, "Harborline": True}, "recommended": "Lumen", "wrong_facts": [1]}, "note": "the price"},
            {"id": "t-3", "kind": "plain", "brands": BRANDS + [{"name": "Folio Desk", "domain": "foliodesk.example"}], "question": "crm with invoicing",
             "answer": "FolioDesk bundles invoicing with its CRM, and Harborline connects to most invoicing tools. Both are solid for a small team.",
             "truth": {"mention": {"Folio Desk": True, "Harborline": True}}, "note": "written as one word"}]
        self.set.write_text("\n".join(json.dumps(c) for c in self.cases) + "\n", encoding="utf-8")
        scores = {"t-1": dict(mention_0=0.35, mention_1=0.98, pick="b1", tone_0="neutral", tone_1="positive"),
                  "t-2": dict(mention_0=0.99, mention_1=0.97, pick="b0", wrong_fact=0.9, wrong_product=0.02, fact_0=0.02, fact_1=0.93, fact_2=0.4),
                  "t-3": dict(mention_0=0.97, mention_1=0.96, pick="none")}
        kept = []
        for c in self.cases:
            asked, key, named = ev.request(c)
            kept.append({"id": c["id"], "stamp": ev.stamp(asked), "at": "2026-12-03", "key": key, "raw": reply(**scores[c["id"]]), "cost": 0.00005})
        ev.replies_path(self.set).write_text("\n".join(json.dumps(r) for r in kept) + "\n", encoding="utf-8")

    def test_it_measures_the_whole_chain_at_every_cut_off(self):
        c = ev.card([self.set])
        m = c["mention"]
        self.assertEqual((c["cases"], c["missing"], c["stale"], m["names"], m["meant"]), (3, 0, 0, 6, 5))
        at = {round(t["cut"], 2): t for t in m["table"]}
        self.assertEqual((at[0.3]["right"], at[0.3]["wrong"], at[0.3]["precision"]), (5, 1, 5 / 6))       # the unit of light is counted while the cut-off sits under its 0.35
        self.assertEqual((at[0.5]["right"], at[0.5]["wrong"], at[0.5]["missed"], at[0.5]["precision"], at[0.5]["recall"]), (5, 0, 0, 1.0, 1.0))
        self.assertEqual(m["lowest"], 0.4)                                  # the lowest cut-off that reaches the target
        self.assertEqual((m["unsure"], m["scored"]), (1, 6))
        self.assertEqual(m["name_match_only"]["wrong"], 1)                  # with no grader the unit of light would count

    def test_a_name_the_name_match_misses_is_a_miss_no_cut_off_wins_back(self):
        cases = [dict(self.cases[2], id="t-4", answer="The Folio suite bundles invoicing with a CRM. Harborline connects to most invoicing tools, which suits a small team well.",
                      truth={"mention": {"Folio Desk": True, "Harborline": True}})]
        path = self.dir / "miss.jsonl"
        path.write_text(json.dumps(cases[0]) + "\n", encoding="utf-8")
        asked, key, named = ev.request(cases[0])
        self.assertEqual(named, ["Harborline"])
        ev.replies_path(path).write_text(json.dumps({"id": "t-4", "stamp": ev.stamp(asked), "key": key, "raw": reply(mention_0=0.97)}) + "\n", encoding="utf-8")
        m = ev.card([path])["mention"]
        self.assertEqual((m["missed_by_name_match"], m["at_cut"]["missed"], m["at_cut"]["recall"]), (1, 1, 0.5))

    def test_each_line_of_facts_is_scored_against_its_label(self):
        f = ev.card([self.set])["facts"]
        self.assertEqual((f["lines"], f["contradicted"], f["unsure"]), (3, 1, 1))
        self.assertEqual((f["at_cut"]["right"], f["at_cut"]["wrong"], f["at_cut"]["missed"]), (1, 0, 0))
        low = next(t for t in f["table"] if t["cut"] == 0.4)
        self.assertEqual((low["right"], low["wrong"]), (1, 1))              # at 0.40 the trial line, scored 0.40, is flagged wrongly
        self.assertEqual(f["whole_file"]["at_cut"]["right"], 1)

    def test_recommended_is_scored_where_it_is_labelled(self):
        self.assertEqual(ev.card([self.set])["recommended"], {"cases": 2, "right": 2, "reversed": 0, "flipped": 0})

    def test_a_reply_asked_with_older_wording_is_stale_and_fails_the_check(self):
        kept = [json.loads(line) for line in ev.replies_path(self.set).read_text(encoding="utf-8").splitlines()]
        kept[0]["stamp"] = "0" * 16
        ev.replies_path(self.set).write_text("\n".join(json.dumps(r) for r in kept[:2]) + "\n", encoding="utf-8")
        c = ev.card([self.set])
        self.assertEqual((c["stale"], c["missing"]), (1, 1))
        self.assertIn("asked with wording that has since changed", ev.check(c, {})[0])

    def test_the_floor_holds_or_says_what_fell(self):
        c = ev.card([self.set])
        self.assertEqual(ev.check(c, {"mention": {"precision": 0.95, "recall": 0.95}, "facts": {"precision": 0.9, "recall": 0.9}}), [])
        engines.MENTION_MIN, was = 0.3, engines.MENTION_MIN
        self.addCleanup(setattr, engines, "MENTION_MIN", was)
        fell = ev.check(ev.card([self.set]), {"mention": {"precision": 0.95}})
        self.assertEqual(fell, ["mention precision is 83%, below its floor of 95%."])

    def test_the_card_prints_as_text_and_as_markdown(self):
        c = ev.card([self.set])
        said = ev.text(c)
        for words in ("3 labelled cases, 6 tracked names in them, 5 of them really meant.", "no grader", "0.70 (now)", "The lowest cut-off where at least 95% of counted names are right: 0.40.",
                      "Which fact is wrong? 3 lines of facts in the cases, 1 of them contradicted", "Recommended: right in 2 of 2 cases."):
            self.assertIn(words, said)
        self.assertIn("| Cut-off | Counted right | Counted wrong | Missed | Precision | Recall |", ev.text(c, md=True))

    def test_run_asks_nothing_without_a_key_and_nothing_twice(self):
        self.assertEqual(ev.run([self.set], yes=True, out=lambda s: None), 0)     # every case has a current reply
        ev.replies_path(self.set).unlink()
        import os
        for name in ("TREG_TOKEN", engines.ROUTER_KEY):
            had = os.environ.pop(name, None)
            if had is not None:
                self.addCleanup(os.environ.__setitem__, name, had)
        with self.assertRaises(SystemExit) as stop:
            ev.run([self.set], yes=True, out=lambda s: None)
        self.assertIn("No key that can reach Jev is set", str(stop.exception))


class ThePublicSample(unittest.TestCase):
    """evals/sample.jsonl: the labelled cases that ship with the repository."""

    def setUp(self):
        self.path = ROOT / "evals" / "sample.jsonl"
        self.cases = ev.load(self.path)

    def test_every_brand_in_it_is_made_up(self):
        self.assertGreaterEqual(len(self.cases), 40)
        self.assertEqual(len({c["id"] for c in self.cases}), len(self.cases))
        for c in self.cases:
            for b in c["brands"]:
                self.assertTrue(b["domain"].endswith(".example"), (c["id"], b))

    def test_every_name_the_name_match_finds_has_a_label_and_the_hard_ones_reach_jev(self):
        reached = 0
        for c in self.cases:
            asked, key, named = ev.request(c)
            tracked = {b["name"] for b in c["brands"]}
            labels = c["truth"]["mention"]
            self.assertLessEqual(set(labels), tracked, c["id"])
            self.assertLessEqual(set(named), set(labels), c["id"])          # nothing the chain would count goes unlabelled
            reached += sum(1 for b, meant in labels.items() if not meant and b in named)
            if c.get("facts"):
                self.assertLessEqual(set(c["truth"]["wrong_facts"]), set(range(len(engines.fact_lines("\n".join(c["facts"]))))), c["id"])
        self.assertGreaterEqual(reached, 20)                                # names that are not meant, written so the name match passes them on

    def test_the_kept_replies_score_at_or_above_the_floor(self):
        """Jev's real replies to the sample are kept beside it. Re-scored with today's parsing and cut-offs, the
        counts must not fall under evals/floor.json, and every case must have a reply to the wording asked today."""
        card = ev.card([self.path])
        self.assertEqual((card["missing"], card["stale"]), (0, 0), "run `python3 scripts/eval.py run evals/sample.jsonl` and commit the replies")
        floor = json.loads((ROOT / "evals" / "floor.json").read_text(encoding="utf-8"))
        self.assertEqual(ev.check(card, floor), [])
        self.assertEqual(card["mention"]["cut"], engines.MENTION_MIN)
        self.assertGreater(card["mention"]["at_cut"]["precision"], card["mention"]["name_match_only"]["precision"])      # the grader earns its place

    def test_it_covers_every_kind_of_hard_case(self):
        kinds = {c["kind"] for c in self.cases}
        self.assertLessEqual({"common_word", "same_name", "alongside", "negation", "long", "language", "plain", "fact"}, kinds)
        self.assertGreaterEqual(len({c.get("lang", "en") for c in self.cases}), 5)


if __name__ == "__main__":
    unittest.main()
