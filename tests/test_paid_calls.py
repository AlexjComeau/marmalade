"""What a scan quotes, reserves, retries and keeps: the price before a scan counts only what is left to ask, the cap holds
with every cost in the hold, a failed call is retried with a polite wait and a billed one never is, and the database opens
in a mode two Marmalades can share."""
try:
    import tidy  # noqa: F401  (the run's temporary folders are removed when it ends)
except ImportError:
    from tests import tidy  # noqa: F401
import datetime
import email.message
import io
import json
import os
import sqlite3
import tempfile
import unittest
import urllib.error
from pathlib import Path

from marmalade import config, demo, engines, mcp, scan

LONG = "A long enough answer that names a tool. " * 8
GOOD = json.dumps({"result": {"text": LONG, "sources": [{"url": "https://crmroundup.example/best"}]}})


class ThePriceBeforeAScan(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.cfg, self.conn = demo.build(self.dir)
        self.addCleanup(self.conn.close)
        self.conn.execute("delete from answers")
        self.conn.commit()
        self.today = datetime.date.today()
        self.day = self.today.isoformat()

    def test_the_key_is_one_thing_built_in_one_place(self):
        p = dict(self.cfg.prompts[0])
        k = scan._key((p, "chatgpt", 1))
        self.assertIsInstance(k, scan.AnswerKey)
        self.assertEqual(k, (p["text"], p["country"], "chatgpt", 1))             # a plain tuple too, for older callers
        self.assertEqual(hash(k), hash((p["text"], p["country"], "chatgpt", 1)))
        self.assertEqual((k.prompt, k.country, k.engine, k.repeat), (p["text"], p["country"], "chatgpt", 1))

    def test_a_scan_run_today_is_priced_on_what_is_left(self):
        self.cfg.prompts.append(dict(self.cfg.prompts[0], text="bestes crm für agenturen", country="DE", language="de"))
        only = ["chatgpt", "gemini"]
        planned = scan.planned(self.cfg, only, repeats=2)
        total = len(planned)
        self.assertEqual(total, len([p for p in self.cfg.prompts if not p.get("paused")]) * 2 * 2)
        stored = [planned[0], planned[3], planned[-1]]                                  # across both countries and both repeats
        for p, e, rep in stored:
            scan.record(self.conn, self.cfg, self.day, p, e, GOOD, 0.001, None, rep)
        self.conn.commit()
        n, dollars = scan.estimate(self.cfg, only, repeats=2, conn=self.conn, today=self.today)
        self.assertEqual(n, total - 3)
        left = [j for j in planned if scan._key(j) not in scan._done(self.conn, self.day)]
        self.assertAlmostEqual(dollars, sum(scan.job_cost(self.cfg, e, self.cfg.judge) for _, e, _ in left))
        asked = scan.asks(self.cfg, only, repeats=2, conn=self.conn, today=self.today)
        self.assertEqual(len(asked["questions"]) * len(only) * 2 - 3, n)              # the questions list agrees with the price
        self.assertEqual(scan.estimate(self.cfg, only, repeats=2, today=self.today)[0], total)   # without the database: the whole scan

    def test_the_agent_tool_quotes_the_same_remainder(self):
        p, e = self.cfg.prompts[0], self.cfg.engines[0]
        scan.record(self.conn, self.cfg, self.day, p, e, GOOD, 0.001, None, 0)
        self.conn.commit()
        self.conn.close()
        call = lambda args: mcp.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "price_scan", "arguments": args}}, self.dir)["result"]
        out = json.loads(call({})["content"][0]["text"])
        self.assertEqual(out["answers"] - out["today"]["answers"], 1)

    def test_the_cap_reserves_every_cost_it_quotes(self):
        self.cfg.max_cost, self.cfg.search_queries = 0.01, True                    # ChatGPT 0.0028 plus 0.0008 for its searches: two fit, three do not
        self.assertAlmostEqual(scan.job_cost(self.cfg, "chatgpt", False), 0.0036)
        asked = []

        def ask(engine, prompt, country, tag, **kw):
            asked.append(kw.get("search_queries"))
            return GOOD, 0.0036
        out = scan.run(self.cfg, self.conn, only=["chatgpt"], ask=ask, workers=1, log=lambda s: None)
        self.assertEqual((out["asked"], asked), (2, [True, True]))

    def test_a_call_dearer_than_its_estimate_is_paid_and_bounded(self):
        self.cfg.max_cost = 0.01
        dear, est = 0.006, scan.job_cost(self.cfg, "chatgpt", False)
        for workers in (1, 4):
            self.conn.execute("delete from answers")
            self.conn.commit()
            out = scan.run(self.cfg, self.conn, only=["chatgpt"], ask=lambda *a, **kw: (GOOD, dear), workers=workers, log=lambda s: None)
            self.assertLessEqual(out["asked"], 3)
            self.assertLessEqual(out["cost"], self.cfg.max_cost + out["asked"] * (dear - est) + 1e-9)   # over the cap by at most the gap per call under way
            self.assertGreater(out["cost"], 0)


class AScanThatStoppedShort(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.cfg, self.conn = demo.build(self.dir)
        self.addCleanup(self.conn.close)
        self.conn.execute("delete from answers")
        self.conn.commit()

    def test_it_is_reported_once_with_what_may_have_been_billed(self):
        old = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(hours=1)).isoformat(timespec="seconds")
        self.conn.execute("insert into scans (day, started, updated, planned, saved, cost, pid) values (?, ?, ?, 20, 17, 0.05, 999999)", ("2026-11-30", "2026-11-30T09:15:02+00:00", old))
        self.conn.execute("insert into scans (day, started, updated, planned, saved, cost, pid) values (?, ?, ?, 9, 2, 0.01, ?)", ("2026-12-01", old, old, os.getpid()))
        self.conn.commit()
        said = []
        scan.run(self.cfg, self.conn, only=["chatgpt"], ask=lambda *a, **kw: (GOOD, 0.001), workers=4, log=said.append, n=2)
        notes = [s for s in said if "stopped before it finished" in s]
        self.assertEqual(len(notes), 1)
        self.assertIn("A scan started 2026-11-30 09:15 UTC stopped before it finished: 17 of 20 answers were stored.", notes[0])
        self.assertIn("Up to 3 calls under way then may have been billed", notes[0])           # not 4: only 3 were missing
        self.assertEqual(self.conn.execute("select count(*) from scans where finished is null").fetchone()[0], 1)    # this process's own row stays open
        said.clear()
        scan.run(self.cfg, self.conn, only=["chatgpt"], ask=lambda *a, **kw: (GOOD, 0.001), workers=4, log=said.append, n=2)
        self.assertFalse([s for s in said if "stopped before it finished" in s])


class Reply(io.BytesIO):
    headers = {"x-treg-cost-micro": "2800"}            # a billed reply

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class Free(Reply):
    headers = {}                                        # a reply Treg did not bill


def refusal(code, body=b"", retry_after=None):
    h = email.message.Message()
    if retry_after is not None:
        h["Retry-After"] = str(retry_after)
    return urllib.error.HTTPError("https://treg.to/call/x", code, "no", h, io.BytesIO(body))


class RetriesAndWaits(unittest.TestCase):
    def setUp(self):
        os.environ["TREG_TOKEN"] = "test-token"
        self.addCleanup(os.environ.pop, "TREG_TOKEN", None)
        self.waits = []

    def ask(self, replies, engine="chatgpt", retries=2, retry_wait=4):
        calls = []

        def opener(req, timeout=0):
            calls.append(req.full_url)
            r = replies[min(len(calls) - 1, len(replies) - 1)]
            if isinstance(r, Exception):
                raise r
            return r
        out = engines.ask(engine, "best crm?", opener=opener, retries=retries, retry_wait=retry_wait, sleep=self.waits.append)
        return out, len(calls)

    def test_a_rate_limit_is_waited_out_as_asked(self):
        (raw, cost), calls = self.ask([refusal(429, b"slow down", retry_after=3), Reply(b'{"ok":1}')])
        self.assertEqual((raw, cost, calls), ('{"ok":1}', 0.0028, 2))
        self.assertEqual(len(self.waits), 1)
        self.assertTrue(3 <= self.waits[0] <= 3.75)                                # Retry-After, plus up to a quarter of jitter

    def test_an_outage_is_retried_with_a_growing_wait(self):
        (raw, cost), calls = self.ask([refusal(503), refusal(502), Reply(b'{"ok":1}')])
        self.assertEqual((raw, calls), ('{"ok":1}', 3))
        self.assertTrue(4 <= self.waits[0] <= 5 and 8 <= self.waits[1] <= 10)

    def test_nothing_is_retried_forever_and_the_last_reason_comes_back(self):
        (raw, cost), calls = self.ask([refusal(503)] * 5, retries=2)
        self.assertEqual((calls, cost, json.loads(raw)["error"]), (3, 0.0, engines.UNAVAILABLE))

    def test_a_billed_reply_is_never_asked_again(self):
        (raw, cost), calls = self.ask([Reply(b'{"result":{"text":"Too short."}}'), Reply(b'{"ok":1}')])
        self.assertEqual((cost, calls, self.waits), (0.0028, 1, []))

    def test_an_empty_reply_is_a_result_for_google_and_a_blip_for_the_rest(self):
        (raw, cost), calls = self.ask([Free(b""), Reply(b'{"ok":1}')], engine="overview")
        self.assertEqual(calls, 1)
        (raw, cost), calls = self.ask([Free(b""), Reply(b'{"ok":1}')], engine="chatgpt")
        self.assertEqual((raw, cost, calls), ('{"ok":1}', 0.0028, 2))

    def test_a_refused_key_stops_at_once(self):
        with self.assertRaises(engines.TregError):
            self.ask([refusal(401, b"bad key"), Reply(b'{"ok":1}')])
        self.assertEqual(self.waits, [])

    def test_the_kinds_of_failure(self):
        self.assertEqual(engines.fault("", 0.0), engines.EMPTY)
        self.assertEqual(engines.fault(json.dumps({"error": "rate_limited", "status": 429}), 0.0), engines.RATE_LIMITED)
        self.assertEqual(engines.fault('{"error":"service_unavailable"}', 0.0), engines.UNAVAILABLE)
        self.assertEqual(engines.fault('{"error":"timeout","detail":"The read operation timed out"}', 0.0), engines.TIMEOUT)
        self.assertEqual(engines.fault('{"error":"network","detail":"[Errno 8] nodename nor servname provided"}', 0.0), engines.NETWORK)
        self.assertIsNone(engines.fault('{"result":{"text":"hello"}}', 0.0))
        self.assertIsNone(engines.fault("", 0.001))                                 # billed: the engine's answer, whatever it says
        self.assertEqual(engines.retry_after('{"error":"rate_limited","retry_after":7}'), 7)
        self.assertEqual(engines.retry_after('{"error":"rate_limited","retry_after":999}'), engines.MAX_WAIT)
        self.assertIsNone(engines.retry_after("not json"))
        self.assertTrue(all(engines.backoff(a, 20) <= engines.MAX_WAIT * 1.25 for a in range(1, 8)))


class TheDatabaseFile(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()

    def test_a_new_file_is_shared_and_versioned(self):
        c = config.db(self.dir)
        self.addCleanup(c.close)
        self.assertEqual(c.execute("pragma journal_mode").fetchone()[0], "wal")
        self.assertEqual(c.execute("pragma busy_timeout").fetchone()[0], 10000)
        self.assertEqual(c.execute("pragma user_version").fetchone()[0], config.SCHEMA_VERSION)
        again = config.db(self.dir)                                                 # a current file opens without a rebuild
        self.addCleanup(again.close)
        self.assertEqual(again.execute("pragma user_version").fetchone()[0], config.SCHEMA_VERSION)

    def test_old_actions_keep_their_statuses(self):
        old = sqlite3.connect(str(Path(self.dir) / config.DB))
        old.executescript("""create table actions (id text primary key, kind text, title text, why text, evidence text, prompts text,
            target text, score real, status text default 'open', created text, updated text);
            insert into actions (id, kind, title, status) values ('wr_1', 'write', 'A page', 'shipped'), ('se_2', 'setup', 'Robots', 'open');""")
        old.commit()
        old.close()
        c = config.db(self.dir)
        self.addCleanup(c.close)
        rows = {r["id"]: r for r in config.rows(c, "select * from actions order by id")}
        self.assertEqual((rows["wr_1"]["status"], rows["wr_1"]["handoff"], rows["se_2"]["status"]), ("shipped", None, "open"))
        self.assertEqual(c.execute("pragma user_version").fetchone()[0], config.SCHEMA_VERSION)

    def test_a_file_another_marmalade_holds_is_named_not_crashed_on(self):
        first = config.db(self.dir)                                                 # a current file: a reader opens it while a scan writes
        self.addCleanup(first.close)
        first.execute("begin exclusive")
        reader = config.db(self.dir, timeout=0.2)
        reader.close()
        first.rollback()
        first.execute("pragma user_version=1")                                      # an older layout needs a rebuild, which is a write
        first.commit()
        first.execute("begin exclusive")
        with self.assertRaises(SystemExit) as e:
            config.db(self.dir, timeout=0.2)
        self.assertIn("in use by another Marmalade", str(e.exception))
        first.rollback()
        self.assertTrue(config.locked(sqlite3.OperationalError("database is locked")))
        self.assertFalse(config.locked(sqlite3.OperationalError("no such table: x")))


if __name__ == "__main__":
    unittest.main()
