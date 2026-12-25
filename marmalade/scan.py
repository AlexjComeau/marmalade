"""A scan: each question goes to each engine you track, once or up to five times (`repeats`), and every reply is stored.

A reply is saved as soon as it arrives, and a second run on the same day asks only what is still missing.
"""
import datetime
import json
import os
import threading
from concurrent.futures import ThreadPoolExecutor
from typing import NamedTuple

from . import config, engines, score


def sample(prompts, n):
    """n prompts spread evenly across topics, in file order: a cheap first look."""
    by_topic = {}
    for p in prompts:
        by_topic.setdefault(p["topic"], []).append(p)
    out, i = [], 0
    while len(out) < min(n, len(prompts)):
        for rows in by_topic.values():
            if i < len(rows) and len(out) < n:
                out.append(rows[i])
        i += 1
    return out


def planned(cfg, only=None, n=None, repeats=None):
    """Every (prompt, engine, repeat) a scan would ask."""
    names = [e for e in (only or cfg.engines)]
    bad = [e for e in names if e not in engines.ENGINES]
    if bad:
        raise SystemExit(engines.unknown_text(bad))
    live = [p for p in cfg.prompts if not p.get("paused")]
    if n:
        live = sample([p for p in live if score.why_left_out(p["text"], p["persona"], cfg) is None], n)
    return [(p, e, r) for p in live for e in names for r in range(repeats or cfg.repeats)]


class AnswerKey(NamedTuple):
    """One answer's identity, as the answers table keys it. It is a plain tuple too, so it compares and hashes
    with the (question, country, engine, repeat) tuples older code and tests build."""
    prompt: str
    country: str
    engine: str
    repeat: int


def _done(conn, day):
    """What already has an answer for that day: a second run the same day asks only the rest."""
    return {AnswerKey(r["prompt"], r["country"], r["engine"], r["rep"])
            for r in config.rows(conn, "select prompt, country, engine, rep from answers where day = ? and answered = 1", (day,))}


def _key(job):
    """A job as _done keys it: the one place the key is built from a job."""
    p, e, rep = job
    return AnswerKey(p["text"], p["country"], e, rep)


def job_cost(cfg, engine, judge):
    """What one call is expected to cost, before it is made: the engine's price, grading when it is on, and ChatGPT's
    search queries when they are on. The same figure prices a scan and reserves room under the cap."""
    return (engines.est(engine, cfg.router) + (engines.JUDGE_EST if judge else 0)
            + (engines.QUERIES_EST if cfg.search_queries and engine == "chatgpt" else 0))


def estimate(cfg, only=None, n=None, repeats=None, judge=None, conn=None, today=None):
    """-> (answers, dollars) for one scan, with grading and ChatGPT's search queries when they are switched on.
    Given `conn`, it counts only what has no answer yet today, which is what a scan would really ask."""
    jobs = planned(cfg, only, n, repeats)
    if conn is not None:
        done = _done(conn, (today or datetime.date.today()).isoformat())
        jobs = [j for j in jobs if _key(j) not in done]
    graded = cfg.judge if judge is None else judge
    if engines.on_plan(list(dict.fromkeys(e for _, e, _ in jobs)), graded, cfg.router):
        graded = False                                  # no key to grade with: these go on ungraded and cost nothing
    return len(jobs), sum(job_cost(cfg, e, graded) for _, e, _ in jobs)


def asks(cfg, only=None, n=None, repeats=None, conn=None, today=None):
    """What a scan would ask, to show before it spends -> {"questions": [{"text", "topic", "country", "language"}], "of",
    "engines", "country", "language", "markets": [{"country", "language", "questions"}], "repeats"}: the questions in the
    order they are asked, out of how many there are to score; country and language are the project's, markets every
    one the questions are asked in."""
    jobs = planned(cfg, only, n, repeats)
    if conn is not None:
        done = _done(conn, (today or datetime.date.today()).isoformat())
        jobs = [j for j in jobs if _key(j) not in done]
    asked = list({(p["text"], p["country"]): p for p, _, _ in jobs}.values())
    markets = {}
    for p in asked:
        markets[(p["country"], p["language"])] = markets.get((p["country"], p["language"]), 0) + 1
    scorable = [p for p in cfg.prompts if not p.get("paused") and score.why_left_out(p["text"], p["persona"], cfg) is None]
    return {"questions": [{"text": p["text"], "topic": p["topic"], "country": p["country"], "language": p["language"]} for p in asked], "of": len(scorable),
            "engines": list(dict.fromkeys(e for _, e, _ in jobs)) or list(only or cfg.engines), "country": cfg.country,
            "language": cfg.language, "markets": [{"country": c, "language": l_, "questions": n_} for (c, l_), n_ in markets.items()],
            "repeats": repeats or cfg.repeats}


def meant(brands, grade, urls, cfg):
    """The brands an answer really names: Jev's mention check drops a name it judged a namesake there (a common
    word, or another company with the same name), unless the answer cites that brand's own site."""
    odds = (grade or {}).get("mention") or {}
    dom = {b.name: b.domain for b in cfg.brands}
    return [b for b in brands if not (isinstance(odds.get(b), (int, float)) and odds[b] < engines.MENTION_MIN and not score.cites(urls, dom.get(b, "")))]


def rescore(conn, cfg):
    """Re-read every stored answer with today's marmalade.toml: the brands named, with the roster as it is now, and each
    answer's topic and persona, as its question has them now. Run it after adding a competitor or an alias, or after
    changing a question's topic: the history updates, and nothing is asked again."""
    changed = 0
    meta = {(p["text"], p["country"]): p for p in cfg.prompts}
    for r in config.rows(conn, "select id, prompt, country, topic, persona from answers"):     # a question's topic or persona was edited
        p = meta.get((r["prompt"], r["country"]))
        if p and (p["topic"], p["persona"]) != (r["topic"], r["persona"]):
            conn.execute("update answers set topic = ?, persona = ? where id = ?", (p["topic"], p["persona"], r["id"]))
            changed += 1
    for r in config.rows(conn, "select id, text, urls, brands, grade from answers where answered = 1"):
        brands = meant(score.brands_in(r["text"] or "", cfg.brands), r["grade"], r["urls"], cfg)
        grade = dict(r["grade"] or {})
        grade.pop("confused_with", None)
        other = score.confused_with(r["text"] or "", r["urls"], cfg) if cfg.brand.name in brands else None
        if other:
            brands = [b for b in brands if b != cfg.brand.name]
            grade["confused_with"] = other
        if brands != r["brands"] or grade != (r["grade"] or {}):
            conn.execute("update answers set brands = ?, grade = ? where id = ?", (json.dumps(brands), json.dumps(grade) if grade else None, r["id"]))
            changed += 1
    conn.commit()
    return changed


QUIET_OK = engines.NO_ANSWER_OK          # Google often shows no AI answer for a query: a normal result, so it is never retried
DOWN = 3                               # unbilled failures in a row before an engine is left alone for the rest of a scan


def failure(engine, raw):
    """A short reason an engine gave no answer."""
    if not raw.strip():
        return "empty reply"
    try:
        d = json.loads(raw)
    except ValueError:
        return "not JSON: " + raw[:80].replace("\n", " ")
    if isinstance(d, dict):
        for k in ("error", "message", "detail"):
            if d.get(k):
                return str(d[k])[:140]
    return "no AI answer shown" if engine in QUIET_OK else "reply had no answer text"


def record(conn, cfg, day, prompt, engine, raw, cost, grade=None, rep=0):
    """Store one reply -> (answered, brands it names, answer text). A reply with no answer is stored too, with its reason."""
    answered, text, urls = engines.extract(engine, raw)
    if not answered:                            # keep the reason, so a failed engine can be told from a quiet one
        grade = dict(grade or {}, error=failure(engine, raw))
    brands = meant(score.brands_in(text, cfg.brands), grade, urls, cfg) if answered else []
    other = score.confused_with(text, urls, cfg) if cfg.brand.name in brands else None
    if other:                                   # the answer is about a namesake: not a mention of you
        brands = [b for b in brands if b != cfg.brand.name]
        grade = dict(grade or {}, confused_with=other)
    searched = engines.queries(engine, raw) if answered else []
    came = engines.via(engine, raw)             # for a model asked through a router: the model that answered and whether it searched
    conn.execute("insert or replace into answers (day, prompt, country, topic, persona, engine, rep, answered, text, brands, urls, queries, cost, grade, via) values (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                 (day, prompt["text"], prompt.get("country") or cfg.country.upper(), prompt["topic"], prompt["persona"], engine, rep, int(answered), text,
                  json.dumps(brands), json.dumps(urls), json.dumps(searched) if searched else None, cost, json.dumps(grade) if grade else None,
                  json.dumps(came) if came else None))
    return answered, brands, text


QUIET = 900        # seconds without a new answer before a scan that never said it ended stops counting as under way


def _now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")


def _alive(pid):
    """Is that process still running on this machine? Windows has no harmless way to ask, so there the quiet time decides."""
    if os.name == "nt" or not pid:
        return True
    try:
        os.kill(pid, 0)
    except PermissionError:
        return True
    except OSError:
        return False
    return True


def stopped_short(conn, workers=4):
    """Scans that stopped without saying so (a kill, a crash, the laptop shut) -> [{"started", "planned", "saved", "lost"}],
    and their rows are closed so they are reported once. `lost` is how many calls may have been made and billed with no
    answer stored: at most the calls under way when it stopped, which is `workers`. A scan still under way, in this
    process or a live one, is left alone."""
    out, now = [], datetime.datetime.now(datetime.timezone.utc)
    for r in conn.execute("select id, started, updated, planned, saved, pid from scans where finished is null order by id").fetchall():
        quiet = (now - datetime.datetime.fromisoformat(r["updated"])).total_seconds()
        if r["pid"] == os.getpid() or (quiet <= QUIET and _alive(r["pid"])):
            continue
        missing = max(0, (r["planned"] or 0) - (r["saved"] or 0))
        out.append({"started": r["started"], "planned": r["planned"] or 0, "saved": r["saved"] or 0, "lost": min(workers, missing)})
        conn.execute("update scans set finished = ? where id = ?", (_now(), r["id"]))
    conn.commit()
    return out


def stopped_text(s):
    """One line on a scan that stopped short, for the log before the next scan starts."""
    when = s["started"][:16].replace("T", " ") + " UTC"
    return (f"A scan started {when} stopped before it finished: {s['saved']} of {s['planned']} answers were stored. "
            f"Up to {s['lost']} call{'s' if s['lost'] != 1 else ''} under way then may have been billed without an answer stored; "
            "the answers still missing are asked again now.")


def running(conn):
    """The scan under way in this project, if there is one -> {"day", "started", "planned", "saved", "cost"} or None.
    A scan that stopped without saying so (killed, or the laptop shut) stops counting after 15 minutes without an answer."""
    r = conn.execute("select * from scans where finished is null order by id desc limit 1").fetchone()
    if not r:
        return None
    quiet = (datetime.datetime.now(datetime.timezone.utc) - datetime.datetime.fromisoformat(r["updated"])).total_seconds()
    if quiet > QUIET or not _alive(r["pid"]):
        return None
    return {"day": r["day"], "started": r["started"], "planned": r["planned"], "saved": r["saved"], "cost": round(r["cost"] or 0, 5)}


def run(cfg, conn, only=None, judge=False, today=None, ask=engines.ask, grade=engines.judge, workers=4, log=print, n=None, repeats=None, progress=None):
    """Ask what has not been asked today, and store each answer as soon as it arrives.

    The cap: a call starts only while the spend so far, plus the estimates of the calls under way,
    plus its own estimate, fits inside cfg.max_cost, and no single call may cost more than min($0.25, cfg.max_cost),
    which Treg enforces. A call that costs more than its estimate is still paid for, so a scan can end a little over
    the cap: by at most the calls under way (`workers`) times the gap between a call's price and its estimate.
    A router of your own has no such price ceiling per call: an `api:` engine is held to its estimate ([router] est),
    its answer to engines.ROUTER_TOKENS and its web searches to engines.ROUTER_SEARCHES.
    A refused key or Ctrl-C stops new calls; what was already paid for stays stored, and the same command later asks
    only what is missing.
    While it runs, a row in the scans table says how far it got, so `status` can say the numbers are
    partial; `progress(done, total, answered, spent)` is called after each answer is stored."""
    day = (today or datetime.date.today()).isoformat()
    for s in stopped_short(conn, workers):      # a scan that was killed is reported once, before anything is asked again
        log(stopped_text(s))
    done = _done(conn, day)
    jobs = [j for j in planned(cfg, only, n, repeats) if _key(j) not in done]
    if not jobs:                                # nothing to ask, so nothing is under way
        return _run(cfg, conn, day, done, jobs, None, judge, ask, grade, workers, log, progress)
    now = _now()
    scan_id = conn.execute("insert into scans (day, started, updated, planned, pid) values (?, ?, ?, ?, ?)",
                           (day, now, now, len(jobs), os.getpid())).lastrowid
    conn.commit()
    try:
        return _run(cfg, conn, day, done, jobs, scan_id, judge, ask, grade, workers, log, progress)
    finally:
        conn.execute("update scans set finished = ?, updated = ? where id = ?", (_now(), _now(), scan_id))
        conn.commit()


def _run(cfg, conn, day, done, jobs, scan_id, judge, ask, grade, workers, log, progress):
    spent, held, lock, stop = [0.0], [0.0], threading.Lock(), threading.Event()
    facts = cfg.facts_text() if judge else ""
    own = {"router": cfg.router} if engines.judge_route(cfg.router) == "router" else {}     # grading goes where the key in hand can reach
    results, kept = [], {}                      # kept: (question, country, engine, repeat) -> (answered, you were named)
    misses, benched = {}, set()                 # unbilled failures in a row per engine; engines left alone for this scan

    def one(job, retry=False, **kw):
        p, e, rep = job
        est = job_cost(cfg, e, judge)           # the same figure the price quoted before the scan
        with lock:
            if e in benched and not retry:                    # stored as a failure, so the report shows it and a rerun today asks it again
                return p, e, rep, json.dumps({"error": f"{engines.ENGINES[e]['label']} failed {DOWN} times in a row, so it was skipped for this scan"}), 0.0, None
            if stop.is_set() or spent[0] + held[0] + est > cfg.max_cost + 1e-9:
                return None
            held[0] += est
        raw, cost, g = "", 0.0, None
        try:
            raw, cost = ask(e, p["text"], p["country"], cfg.tag, language=p["language"], search_queries=cfg.search_queries,
                            max_cost=min(0.25, cfg.max_cost),             # Treg refuses a single call dearer than the cap
                            **({"router": cfg.router} if engines.ENGINES[e].get("router") else {}), **kw)
            text = engines.extract(e, raw)[1]
            seen = text[:engines.JUDGE_CHARS]       # Jev reads this much: a name first given later is left ungraded, never ruled out
            named = score.brands_in(seen, cfg.brands) if judge else []
            others = score.untracked_in(seen, cfg.brands) if judge else []
            if named or others:                 # Jev grades every answer that names a brand: see engines.judge
                g, c2 = grade(cfg.brand.name, facts, text, cfg.tag, named=named, question=p["text"],
                              domains={b.name: b.domain for b in cfg.brands}, others=others, **own)
                cost += c2
        except engines.TregError:
            stop.set()                          # a refused key: every further call would be refused too
            raise
        except Exception as err:                # one odd reply must not cost the rest of the scan
            raw = raw or json.dumps({"error": f"{type(err).__name__}: {err}"})
        finally:
            with lock:
                held[0] -= est
                spent[0] += cost
                if retry:
                    pass                        # the second pass keeps its own count
                elif engines.extract(e, raw)[0]:
                    misses[e] = 0
                elif not cost and e not in QUIET_OK:
                    misses[e] = misses.get(e, 0) + 1
                    if misses[e] >= DOWN:
                        benched.add(e)
        return p, e, rep, raw, cost, g

    def keep(res):                              # one writer: SQLite stays on this thread
        p, e, rep, raw, cost, g = res
        ok, brands, _ = record(conn, cfg, day, p, e, raw, cost, g, rep)
        kept[_key((p, e, rep))] = (ok, cfg.brand.name in brands)
        if scan_id is not None:
            conn.execute("update scans set saved = ?, cost = ?, updated = ? where id = ?", (len(kept), spent[0], _now(), scan_id))
        conn.commit()                           # on disk as soon as it is paid for
        if progress:
            progress(len(kept), len(jobs), sum(a for a, _ in kept.values()), spent[0])

    def pooled(calls, take):
        """Run `calls` on the pool and hand each result to `take(k, result)` on this thread, in order. A refused
        key or Ctrl-C starts nothing new and still takes what the calls under way bring back."""
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futures, taken = [pool.submit(c) for c in calls], 0
            try:
                for k, f in enumerate(futures):
                    res = f.result()
                    taken = k + 1
                    if res:
                        take(k, res)
            except BaseException:
                stop.set()
                for f in futures:
                    f.cancel()
                for k in range(taken, len(futures)):
                    try:
                        res = None if futures[k].cancelled() else futures[k].result()
                    except Exception:
                        continue
                    if res:
                        take(k, res)
                raise

    pooled([lambda j=j: one(j) for j in jobs], lambda k, res: (results.append(res), keep(res)))

    again_misses, again_kept = {}, []

    def second(job):                            # one calm second try for a call that failed and was not billed
        e = job[1]
        with lock:
            if again_misses.get(e, 0) >= DOWN:  # an engine that also fails its second tries three times running is left for later
                return None
        res = one(job, retry=True, retry_wait=0)
        if res:
            with lock:
                again_misses[e] = 0 if engines.extract(e, res[3])[0] else again_misses.get(e, 0) + 1
        return res

    def take_again(k, res):
        results[todo[k]] = res
        keep(res)
        again_kept.append(k)

    # on the pool too: an engine benched by a blip at the start has every question here, and one at a time could take hours
    todo = [i for i, (p, e, rep, raw, cost, g) in enumerate(results) if not (e in QUIET_OK or cost or engines.extract(e, raw)[0])]
    pooled([lambda i=i: second(results[i][:3]) for i in todo], take_again)
    retried = len(again_kept)
    left_alone = sum(1 for r in results if r[1] in benched and not r[4] and "skipped for this scan" in r[3])
    asked = len(results) - left_alone
    answered, named = sum(ok for ok, _ in kept.values()), sum(me for _, me in kept.values())
    skipped = len(jobs) - len(results)
    down = ", ".join(engines.ENGINES[e]["label"] for e in sorted(benched))
    log(f"{day}: asked {asked} of {len(jobs)} ({len(done)} already answered today), {answered} answered, "
        f"{cfg.brand.name} named in {named}. Spent ${spent[0]:.3f} through {engines.paid_through([e for _, e, _ in jobs], judge, cfg.router)}." + (f" Retried {retried}." if retried else "")
        + (f" {down} kept failing, so {left_alone} of its questions were left for a later run today." if left_alone else "")
        + (f" Stopped at the ${cfg.max_cost:.2f} cap, {skipped} left." if skipped else ""))
    return {"day": day, "asked": asked, "answered": answered, "named": named, "cost": spent[0], "skipped": skipped, "left_alone": left_alone}
