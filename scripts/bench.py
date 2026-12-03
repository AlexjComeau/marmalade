"""Time the slow parts of Marmalade on a synthetic project of about 10,000 stored answers.

    python3 scripts/bench.py

Standard library only. Builds a project in a temporary folder from the demo, fills it with answers in the demo's
own shape over 120 days, prints a table of median times (three runs each), then asks SQLite how it runs the
queries behind a report window, "what changed" and a resumed scan. Nothing is sent over the network.
"""
import datetime
import json
import os
import random
import statistics
import sys
import tempfile
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from marmalade import config, demo, engines, metrics, report, research, score  # noqa: E402

TARGET = 10_000
DAYS = 120
RUNS = 3

INSERT = ("insert or replace into answers (day, prompt, country, topic, persona, engine, rep, answered, text, brands, urls, queries, cost, grade) "
          "values (?,?,?,?,?,?,?,?,?,?,?,?,?,?)")


def fill(conn, cfg, today):
    """Replace the demo's answers with TARGET of them, one per question, engine, day and repeat, in the demo's shape."""
    conn.execute("delete from answers")
    rng = random.Random(1)
    base = {t: b for t, _, _, b in demo.PROMPTS}
    rows, rep = [], 0
    while len(rows) < TARGET:
        for back in range(DAYS - 1, -1, -1):
            day = (today - datetime.timedelta(days=back)).isoformat()
            for p in cfg.prompts:
                for engine in cfg.engines:
                    if len(rows) >= TARGET:
                        break
                    if p["text"] == demo.OPEN[0]:
                        text, urls = demo._open_answer(rng)
                    else:
                        text, urls = demo._answer(rng, p["text"], base[p["text"]], engine, 0.1 if back < 60 else 0.0)
                    named = score.brands_in(text, cfg.brands)
                    grade = {"tones": {n: "neutral" for n in named}, "model": engines.JUDGE_MODEL} if named and rng.random() < 0.5 else None
                    rows.append((day, p["text"], p["country"], p["topic"], p["persona"], engine, rep, 1, text, json.dumps(named),
                                 json.dumps(urls), None, engines.ENGINES[engine]["est"], json.dumps(grade) if grade else None))
        rep += 1
    conn.executemany(INSERT, rows)
    conn.commit()
    return len(rows)


def median_of(fn):
    times = []
    for _ in range(RUNS):
        t = time.perf_counter()
        fn()
        times.append(time.perf_counter() - t)
    return statistics.median(times)


def plans(conn, today):
    day = today.isoformat()
    lo = (today - datetime.timedelta(days=89)).isoformat()
    queries = [
        ("metrics.window", "select * from answers where answered = 1 and day between ? and ? order by day, id", (lo, day)),
        ("metrics.changes, last two days", "select distinct day from answers where answered = 1 order by day desc limit 2", ()),
        ("metrics.changes, one day", "select * from answers where answered = 1 and day = ?", (day,)),
        ("metrics.changes, cited before", "select urls from answers where answered = 1 and day < ?", (day,)),
        ("scan._done", "select prompt, country, engine, rep from answers where day = ? and answered = 1", (day,)),
    ]
    print("\nQuery plans (SCAN means the whole table is read)")
    for name, sql, args in queries:
        detail = " | ".join(r[3] for r in conn.execute("explain query plan " + sql, args))
        if detail.startswith("SEARCH"):
            uses = "index search"
        elif "USING" in detail:
            uses = "index walk, stops early" if "limit" in sql else "index walk"
        else:
            uses = "WHOLE TABLE SCAN"
        print(f"  {name:32} {uses:24} {detail}")


def main():
    with tempfile.TemporaryDirectory() as root:
        cfg, conn = demo.build(root)
        conn.close()
        today = datetime.date.today()
        conn = config.db(root)
        n = fill(conn, cfg, today)
        conn.close()
        conn = config.db(root)
        results = [
            ("metrics.compute(90 days)", median_of(lambda: metrics.compute(conn, cfg, 90))),
            ("report.render", None),
            ("metrics.changes", median_of(lambda: metrics.changes(conn, cfg))),
            ("research.find(90 days)", median_of(lambda: research.find(conn, cfg, 90))),
            ("config.db (open)", median_of(lambda: config.db(root).close())),
        ]
        m = metrics.compute(conn, cfg, 90)
        results[1] = ("report.render", median_of(lambda: report.render(m, research.plan(conn), None)))
        print(f"{n} answers, {DAYS} days, median of {RUNS} runs\n")
        print(f"{'step':28} {'ms':>8}")
        for name, sec in results:
            print(f"{name:28} {sec * 1000:8.1f}")
        plans(conn, today)
        conn.close()


if __name__ == "__main__":
    main()
