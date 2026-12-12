"""Proof: what the work changed, in the answers' own words.

`timeline` lists the work that shipped (every plan action marked shipped, with the day it went live and the page) and,
for each, visibility on its questions before and since, with a quote from an answer before it shipped that did not
name you and one since that does. `diffs` compares each question's two newest answers on each engine: the brands an
answer added and dropped, and the sentence behind a change of yours. Both read the stored answers only: free, and
nothing leaves the machine.
"""
import datetime

from . import config, score

SHIPPED = ("shipped", "worked", "no_change")
DIFF_DAYS = 60              # how far back `diffs` looks for an answer to compare with


def _sentence(text, name, brands=()):
    """The sentence of `text` that names `name` best: one that starts with it or says what it is beats a list."""
    pat, best, top = score._pattern(name), None, None
    for s in score.sentences(text or ""):
        if not pat.search(s) or not 20 <= len(s) <= 320:
            continue
        mark = 3 * s.lower().lstrip(" *-#>").startswith(name.lower()) - max(0, len(score.brands_in(s, brands)) - 2) - (len(s) > 220)
        if top is None or mark > top:
            best, top = s, mark
    return best


def _opening(text):
    """The first sentence of an answer worth quoting, for one that does not name you."""
    for s in score.sentences(text or ""):
        if 30 <= len(s) <= 260:
            return s
    return None


def _visibility(conn, cfg, prompts, lo, hi):
    from .research import _visibility
    return _visibility(conn, cfg, prompts, lo, hi)


def timeline(conn, cfg, today=None):
    """The shipped work, oldest first -> [{"id", "title", "status", "day", "url", "questions", "before", "after",
    "answers_since", "quote_before", "quote_after"}]. "after" is visibility on the action's questions from the day
    after it shipped to today, None when no answer has come in since."""
    today = (today or datetime.date.today()).isoformat()
    me = cfg.brand.name
    out = []
    marks = ",".join("?" * len(SHIPPED))
    for r in config.rows(conn, f"select * from actions where status in ({marks}) and baseline is not null", SHIPPED):
        b = r["baseline"]
        if not isinstance(b, dict) or not b.get("day"):
            continue
        prompts = [p for p in (r["prompts"] or []) if isinstance(p, str)]
        after_lo = (datetime.date.fromisoformat(b["day"]) + datetime.timedelta(days=1)).isoformat()
        vis, n = _visibility(conn, cfg, prompts, after_lo, today) if prompts else (None, 0)
        item = {"id": r["id"], "title": r["title"], "status": r["status"], "day": b["day"], "url": b.get("url"),
                "questions": prompts, "before": b.get("visibility"), "answers_before": b.get("answers"), "after": vis if n else None, "answers_since": n,
                "quote_before": None, "quote_after": None}
        if prompts:
            q = ",".join("?" * len(prompts))
            rows = config.rows(conn, f"select day, prompt, engine, text, brands from answers where answered = 1 and prompt in ({q}) "
                                     "order by day desc", prompts)
            after = next((a for a in rows if a["day"] > b["day"] and me in (a["brands"] or [])), None)
            missed = [a for a in rows if a["day"] < b["day"] and me not in (a["brands"] or [])]
            before = next((a for a in missed if after and (a["prompt"], a["engine"]) == (after["prompt"], after["engine"])), None) or \
                next(iter(missed), None)                # the same question on the same engine when there is one: like for like
            if before:
                named = [x for x in (before["brands"] or []) if x != me][:3]
                item["quote_before"] = {"day": before["day"], "engine": before["engine"], "question": before["prompt"], "named": named,
                                        "quote": (_sentence(before["text"], named[0], cfg.brands) if named else None) or _opening(before["text"])}
            if after:
                item["quote_after"] = {"day": after["day"], "engine": after["engine"], "question": after["prompt"],
                                       "quote": _sentence(after["text"], me, cfg.brands) or _opening(after["text"])}
        out.append(item)
    return sorted(out, key=lambda x: (x["day"], x["id"]))


def diffs(conn, cfg, today=None, limit=25):
    """For each question and engine, its newest answer against the one before -> changes, yours first:
    [{"question", "engine", "day", "previous", "added", "dropped", "you", "quote", "quote_previous"}]. "you" is
    "gained", "lost" or None. A question and engine with only one answer in DIFF_DAYS, or with no change, is left out."""
    today = today or datetime.date.today()
    lo = (today - datetime.timedelta(days=DIFF_DAYS)).isoformat()
    me = cfg.brand.name
    by = {}
    for a in config.rows(conn, "select day, prompt, engine, text, brands from answers where answered = 1 and day >= ? order by day desc, rep", (lo,)):
        days = by.setdefault((a["prompt"], a["engine"]), {})
        if a["day"] not in days and len(days) >= 2:
            continue
        d = days.setdefault(a["day"], {"brands": [], "text": a["text"]})
        for x in a["brands"] or []:
            if x not in d["brands"]:
                d["brands"].append(x)
    out = []
    for (prompt, engine), days in by.items():
        if len(days) < 2:
            continue
        (day, now), (prev_day, then) = sorted(days.items(), reverse=True)[:2]
        added = [x for x in now["brands"] if x not in then["brands"]]
        dropped = [x for x in then["brands"] if x not in now["brands"]]
        if not added and not dropped:
            continue
        you = "gained" if me in added else "lost" if me in dropped else None
        quote = quote_prev = None
        if you == "gained":
            quote = _sentence(now["text"], me, cfg.brands)
        elif you == "lost":
            quote_prev = _sentence(then["text"], me, cfg.brands)
            quote = _sentence(now["text"], now["brands"][0], cfg.brands) if now["brands"] else _opening(now["text"])
        elif added:
            quote = _sentence(now["text"], added[0], cfg.brands)
        out.append({"question": prompt, "engine": engine, "day": day, "previous": prev_day, "added": added, "dropped": dropped,
                    "you": you, "quote": quote, "quote_previous": quote_prev})
    rank = {"gained": 0, "lost": 1, None: 2}
    out.sort(key=lambda d: (rank[d["you"]], d["day"] < max((x["day"] for x in out), default=""), -(len(d["added"]) + len(d["dropped"])), d["question"], d["engine"]))
    return out[:limit]


def compute(conn, cfg, today=None):
    """Both, for the report, `marmalade proof` and the agent tools -> {"timeline", "diffs", "gained", "lost"}."""
    if isinstance(today, str):
        today = datetime.date.fromisoformat(today)
    if isinstance(today, datetime.datetime):
        today = today.date()
    d = diffs(conn, cfg, today, limit=200)
    return {"timeline": timeline(conn, cfg, today), "diffs": d[:25],
            "gained": sum(1 for x in d if x["you"] == "gained"), "lost": sum(1 for x in d if x["you"] == "lost")}


def text(p, engines_label=lambda e: e):
    """The plain read-out of `compute`."""
    out = []
    if p["timeline"]:
        out.append("Work that shipped, and what it changed:")
        for t in p["timeline"]:
            moved = ("waiting for answers since it shipped" if t["after"] is None else
                     f"visibility on its questions {t['before'] * 100:.0f}% before, {t['after'] * 100:.0f}% since ({t['answers_since']} answers)"
                     if t["before"] is not None else f"visibility since {t['after'] * 100:.0f}%")
            out.append(f"  {t['day']}  {t['title']}: {moved}.")
            if t["quote_before"] and t["quote_before"]["quote"]:
                q = t["quote_before"]
                out.append(f"      Before, {engines_label(q['engine'])} on {q['day']}: \"{q['quote']}\"")
            if t["quote_after"] and t["quote_after"]["quote"]:
                q = t["quote_after"]
                out.append(f"      Since, {engines_label(q['engine'])} on {q['day']}: \"{q['quote']}\"")
    else:
        out.append("No work marked shipped yet. Mark a finished action with `marmalade action ID --status shipped --url URL`, "
                   "and this shows what it changed.")
    if p["diffs"]:
        out += ["", f"Answers that changed since the one before ({p['gained']} gained you, {p['lost']} lost you):"]
        for d in p["diffs"][:10]:
            change = ", ".join([f"+{x}" for x in d["added"]] + [f"-{x}" for x in d["dropped"]])
            out.append(f"  {engines_label(d['engine'])}, \"{d['question']}\" ({d['previous']} to {d['day']}): {change}")
            if d["quote"]:
                out.append(f"      \"{d['quote']}\"")
    return "\n".join(out)
