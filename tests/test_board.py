"""The work board: every client's plan by stage, with the right next command on each card and each owner's load."""
try:
    import tidy  # noqa: F401
except ImportError:
    from tests import tidy  # noqa: F401
import contextlib
import datetime
import io
import json
import tempfile
import unittest
from pathlib import Path

from marmalade import cli, config
from marmalade.agency import board, hq, workspace
from marmalade.agency import demo as agency_demo


def run(*argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
        code = cli.main([str(a) for a in argv])
    return code, out.getvalue()


class Board(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        agency_demo.build(self.root)
        self.agency = workspace.load(self.root)

    def test_next_up_holds_at_most_three_per_client_most_valuable_first(self):
        b = board.collect(self.agency)
        per = {}
        for x in b["columns"]["next"]:
            per[x["client"]] = per.get(x["client"], 0) + 1
            self.assertIn("--status doing", x["command"])
        self.assertTrue(per)
        self.assertLessEqual(max(per.values()), board.NEXT)

    def test_each_stage_gets_the_command_that_moves_it_on(self):
        c = next(c for c in self.agency.clients if c.status == "active" and (c.path / config.DB).exists())
        conn = config.db(c.path)
        ids = [r["id"] for r in config.rows(conn, "select id from actions order by score desc")]
        self.assertGreaterEqual(len(ids), 3)
        today = datetime.date.today().isoformat()
        for i, status in zip(ids, ("doing", "shipped", "worked")):
            conn.execute("update actions set status = ?, updated = ? where id = ?", (status, today, i))
        conn.commit()
        conn.close()
        b = board.collect(workspace.load(self.root))
        mine = lambda col: [x for x in b["columns"][col] if x["client"] == c.name]
        self.assertTrue(any(x["command"].endswith("--status shipped --url URL") for x in mine("doing")))
        waiting = [x for x in mine("waiting") if x["status"] == "shipped"]
        self.assertTrue(waiting and waiting[0]["command"].endswith(" verify") and waiting[0]["waits_on"])
        self.assertTrue(any(x["command"].endswith(" proof") for x in mine("done")))

    def test_load_adds_up_the_rough_hours_by_owner(self):
        b = board.collect(self.agency)
        for o in b["owners"]:
            cards = [x for k in ("doing", "next") for x in b["columns"][k] if (x["owner"] or "Unassigned") == o["owner"]]
            self.assertAlmostEqual(o["hours"], sum(x["effort"] for x in cards), places=1)
            self.assertEqual(o["doing"] + o["next"], len(cards))

    def test_paused_clients_and_clients_without_a_plan_stay_off(self):
        b = board.collect(self.agency)
        shown = {x["client"] for col in b["columns"].values() for x in col}
        for c in self.agency.clients:
            if c.status != "active":
                self.assertNotIn(c.name, shown)

    def test_hq_shows_the_board_and_the_command_prints_it(self):
        d = hq.collect(self.agency)
        page = hq.render(d, self.agency)
        self.assertIn('id="board"', page)
        self.assertIn("Work board", page)
        code, out = run("-C", self.root, "agency", "board")
        self.assertEqual(code, 0)
        self.assertIn("Next up, top 3 per client (", out)
        self.assertIn("Example: marmalade -C ", out)
        code, out = run("-C", self.root, "agency", "board", "--json")
        self.assertEqual(code, 0)
        self.assertLessEqual({"columns", "owners", "paused"}, set(json.loads(out)))

    def test_an_empty_board_says_what_to_do_and_who_is_left_off(self):
        empty = {"columns": {k: [] for k, _ in board.COLUMNS}, "owners": [], "paused": 2, "no_plan": 1, "unassigned": False}
        for out in (board.text(empty), board.html_(empty)):
            self.assertIn("marmalade agency run", out)
            self.assertIn("2 paused clients are left off", out)

    def test_done_cards_say_whether_the_work_worked(self):
        c = next(c for c in self.agency.clients if c.status == "active" and (c.path / config.DB).exists())
        conn = config.db(c.path)
        a, b = [r["id"] for r in config.rows(conn, "select id from actions")][:2]
        today = datetime.date.today().isoformat()
        conn.execute("update actions set status = 'no_change', updated = ? where id = ?", (today, a))
        conn.execute("update actions set status = 'worked', updated = ? where id = ?", (today, b))
        conn.commit()
        conn.close()
        done = [x for x in board.collect(workspace.load(self.root))["columns"]["done"] if x["client"] == c.name]
        self.assertEqual([x["result"] for x in done], ["Worked", "No change"])


if __name__ == "__main__":
    unittest.main()
