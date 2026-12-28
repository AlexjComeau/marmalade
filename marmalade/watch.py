"""The watch: can AI bots still read the site today? `marmalade watch` runs the free site audit, holds it against what
the last run saw, and speaks up only when something changed: a check that passed and fails now, one that is fixed, or a
site that could not be read two runs in a row. A firewall rule, a CDN setting or a new noindex can do that without
anyone touching the code, which a check on pull requests never sees.

It is careful about false alarms: anything that looks broken is read a second time after a short wait, a check that
could not be judged keeps its last result, and one change is announced once. Free: it reads public pages and asks no
engine. The state it keeps holds no webhook address.
"""
import datetime
import json
import os
import re
import shlex
import time
from pathlib import Path

from . import gate, metrics, notify, ready, research

STATE = ".marmalade-watch.json"
KEY = "marmalade_watch"         # marks a state file as ours; its value is the layout's version
VERSION = 1
WAIT = 20                       # seconds before the second look
RUNS_UNREADABLE = 2             # runs in a row the site cannot be read before that is an alert
KEEP_UNSENT = 5                 # messages no channel took, kept for the next run


def load(path):
    """The saved state, or None when there is no file yet. A file that is not ours is left alone."""
    p = Path(path)
    if not p.exists():
        return None
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = None
    if not valid(data):
        raise SystemExit(f"{p} is not a watch state Marmalade can read, so it is left as it is. Name another file with --state, "
                         "or delete this one to start over.")
    return data


def valid(data):
    return isinstance(data, dict) and data.get(KEY) == VERSION and isinstance(data.get("site"), str) and isinstance(data.get("checks"), dict)


def save(path, state):
    """Written whole and swapped in, so a run that is stopped half way leaves the old state."""
    p = Path(path)
    temp = p.with_name(p.name + ".tmp")
    try:
        temp.write_text(json.dumps(state, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
        os.replace(temp, p)
    except OSError as e:
        raise SystemExit(f"Could not write {p}: {e.strerror or e}. Without it the next run cannot tell what changed.") from None


def _without_robots(res):
    """When robots.txt did not answer, the audit judges the checks read from it as if it were empty. Here they are not
    judged, so they keep their last results: an outage of that one file is not a change to your signals or your sitemap."""
    if "robots" in res and res["robots"][0] is None:
        for k in ("signals", "sitemap_named", "sitemap", "lastmod"):
            if k in res and (k in ("signals", "sitemap_named") or not res[k][0]):    # a sitemap found anyway still counts
                res[k] = (None, "could not check: robots.txt did not answer")
    return res


def _unreadable(res):
    return all(ok is None for ok, _ in res.values())


def _broke(old, now):
    """The keys that passed last time and fail in `now`, by the gate's comparison."""
    return [f["code"].removesuffix("_failed") for f in gate.compare(old, now) if f["code"].endswith("_failed")]


def _score(state):
    """The score of the state: every check at its last known result."""
    s = ready.score({k: (ok, state.get("details", {}).get(k, "")) for k, ok in state["checks"].items()})
    return s["score"] if s else None


def run(site, old=None, get=None, as_bot=None, wait=None, sleep=None, today=None):
    """One look at `site` against the state `old` (None the first time) -> what changed, with the new state under
    "state". `get`, `as_bot` and `sleep` are stand-ins for tests."""
    get, sleep, wait = get or research._get, sleep or time.sleep, WAIT if wait is None else wait
    day = (today or datetime.date.today()).isoformat()
    look = lambda: _without_robots(research.audit_site(site, get=get, as_bot=as_bot))
    old = old or {}
    res = look()
    if _unreadable(res):                        # one dropped connection is not an outage
        sleep(wait)
        res = look()
    if _unreadable(res):
        return _down(site, old, res, day)
    now = gate.snapshot(site, res, today=today)
    unconfirmed = []
    suspects = _broke(old, now) if old.get("checks") else []
    if suspects:                                # only what fails both times counts
        sleep(wait)
        again = look()
        for k in suspects:
            ok, detail = again.get(k, (None, ""))
            if ok is not None and not ok:
                now["details"][k] = detail
            else:                               # it keeps the result it had
                del now["checks"][k], now["details"][k]
                if ok is None:
                    unconfirmed.append(k)
    first = not old.get("checks")
    state = {KEY: VERSION, "site": site, "day": day, "checks": {**old.get("checks", {}), **now["checks"]},
             "details": {**old.get("details", {}), **now["details"]}, "unsent": old.get("unsent", [])}
    since = old.get("since", {})
    state["since"] = {k: since.get(k, day) for k, ok in state["checks"].items() if not ok}
    state["score"] = _score(state)
    found = [] if first else gate.compare(old, now)
    keys = lambda end: [f["code"].removesuffix(end) for f in found if f["code"].endswith(end)]
    broke = _rows(keys("_failed"), state, site)
    return {"site": site, "day": day, "first": first, "last": old.get("day"), "broke": broke, "fixed": _rows(keys("_fixed"), state, site),
            "failing": _rows([k for k in state["since"] if k not in {r["key"] for r in broke}], state, site),
            "not_checked": [k for k in ready.CHECKS if k in res and res[k][0] is None and k not in unconfirmed],
            "unconfirmed": unconfirmed, "checks": len(state["checks"]), "score": state["score"], "score_before": old.get("score"),
            "unreadable": "", "runs_unreadable": 0, "back": bool(old.get("told")), "alert": bool(broke), "state": state}


def _down(site, old, res, day):
    """The whole site could not be read. The checks keep their last results, and the second run in a row is an alert."""
    runs = old.get("unreadable", 0) + 1
    alert = runs >= RUNS_UNREADABLE and not old.get("told")
    state = {"checks": {}, "details": {}, "since": {}, "score": None, "unsent": [], **old, KEY: VERSION, "site": site,
             "day": day, "unreadable": runs, "unreadable_since": old.get("unreadable_since", day), "told": bool(old.get("told") or alert)}
    why = next(iter(res.values()))[1].removeprefix("could not check: ")
    return {"site": site, "day": day, "first": False, "last": old.get("day"), "broke": [], "fixed": [], "failing": [], "not_checked": [],
            "unconfirmed": [], "checks": len(state["checks"]), "score": None, "score_before": state["score"], "unreadable": why,
            "runs_unreadable": runs, "unreadable_since": state["unreadable_since"], "back": False, "alert": alert, "state": state}


def _rows(keys, state, site):
    """The checks named by `keys`, in the audit's order, as {key, label, detail, since, fix}."""
    return [{"key": k, "label": ready.LABELS.get(k, k), "detail": " ".join(state["details"].get(k, "").split()),
             "since": state["since"].get(k), "fix": ready.fix(k, site) if not state["checks"][k] else ""}
            for k in [*ready.CHECKS, *sorted(set(keys) - set(ready.CHECKS))] if k in keys]


def _count(n, word="check"):
    return f"{n} {word}{'' if n == 1 else 's'}"


def _score_line(r):
    if r["score"] is None:
        return ""
    was = r["score_before"]
    return f"Score {r['score']} of 100" + (f", was {was}." if was is not None and was != r["score"] else ".")


def _items(rows, mark="- "):
    out = []
    for row in rows:
        out.append(f"{mark}{row['label']}: {row['detail']}")
        if row["fix"]:
            out.append(f"  Draft the fix: {row['fix']}")
    return out


def messages(r):
    """What this run has to say to a channel -> [[first line, [line, ...]], ...]: what broke, then what is fixed."""
    out, name = [], f"Marmalade watch, {r['site']}:"
    if r["unreadable"] and r["alert"]:
        out.append([f"{name} the site could not be read on {r['runs_unreadable']} runs in a row.",
                    [r["unreadable"], "Check that it is up, and that your CDN or firewall lets a plain request through."]])
    if r["broke"]:
        n = len(r["broke"])
        out.append([f"{name} {_count(n)} that passed now {'fails' if n == 1 else 'fail'}.",
                    [*_items(r["broke"], "• "), _score_line(r)]])
    if r["fixed"] or r["back"]:
        head = "the site can be read again." if r["back"] else f"{_count(len(r['fixed']))} fixed."
        out.append([f"{name} {head}", [*(f"• {row['label']}: {row['detail']}" for row in r["fixed"]), _score_line(r)]])
    return [[title, [x for x in lines if x]] for title, lines in out]


def deliver(r, hooks):
    """Post this run's messages, and any that no channel took last time, to `hooks` ({kind: address}) -> (kinds that
    took a message, {kind: why not}). A message no channel took stays in the state for the next run. Nothing here
    prints or keeps an address, so the reason is made of the status code alone."""
    posted, failed = [], {}
    if not hooks:
        return posted, failed
    keep = []
    for title, lines in [*r["state"].get("unsent", []), *messages(r)]:
        taken = False
        for kind, url in hooks.items():
            try:
                notify.post(url, notify.alert(title, lines, kind), kind=kind)
            except (SystemExit, Exception) as e:            # posting trouble never changes what the run found
                code = re.search(r"\((\d{3}):", str(e))
                failed[kind] = (f"it answered {code.group(1)}" if code else "it could not be reached") if url.startswith("https://") \
                    else "the address does not start with https://"
                continue
            taken = True
            if kind not in posted:
                posted.append(kind)
        if not taken:
            keep.append([title, lines])
    r["state"]["unsent"] = keep[-KEEP_UNSENT:]
    return posted, failed


def data(r, posted, failed, where):
    """The run as JSON, for scripts and agents."""
    return {**{k: v for k, v in r.items() if k not in ("state", "back")}, "readable_again": r["back"], "posted": posted,
            "not_posted": failed, "state": where, "exit": 2 if r["alert"] else 0}


def text(r, posted, failed, where, no_post=False, hooks=True, state_file=None):
    """What the run prints. `state_file` is the --state the run was given: the schedule it suggests must name it too."""
    site, lines = r["site"], []
    day = lambda d: metrics.date_text(d) if d else "the last run"
    if r["unreadable"]:
        lines = [f"Could not read {site}: {r['unreadable']}."]
        if r["runs_unreadable"] < RUNS_UNREADABLE:
            lines.append("Nothing is announced yet. If the next run cannot read it either, that is an alert.")
        else:
            lines.append(f"{r['runs_unreadable']} runs in a row, since {day(r['unreadable_since'])}." + ("" if r["alert"] else " Already announced."))
            lines.append("Check that the site is up, and that your CDN or firewall lets a plain request through.")
    elif r["first"]:
        score = f" {_score_line(r)}" if r["score"] is not None else ""
        lines = [f"{site} can be read again."] if r["back"] else []
        lines.append(f"Watching {site}: {_count(r['checks'])}.{score}")
        n = len(r["failing"])
        if n:
            lines += ["", f"{n} already {'fails' if n == 1 else 'fail'}. The watch speaks up when something changes, so "
                      f"{'this is not an alert' if n == 1 else 'these are not alerts'}:", *_items(r["failing"])]
    else:
        head = []
        if r["back"]:
            head.append("it can be read again")
        if r["broke"]:
            n = len(r["broke"])
            head.append(f"{_count(n)} that passed now {'fails' if n == 1 else 'fail'}")
        if r["fixed"]:
            head.append(f"{_count(len(r['fixed']))} fixed")
        lines = [f"{site}: {', '.join(head) or 'nothing changed since ' + day(r['last'])}. {_score_line(r)}".rstrip()]
        if r["broke"]:
            lines += ["", "Broke:", *_items(r["broke"])]
        if r["fixed"]:
            lines += ["", "Fixed:", *(f"- {row['label']}: {row['detail']}" for row in r["fixed"])]
        if r["failing"]:
            lines += ["", "Still failing:", *(f"- {row['label']}, since {day(row['since'])}" for row in r["failing"])]
    label = lambda keys: ", ".join(ready.LABELS.get(k, k) for k in keys)
    if r["unconfirmed"]:
        lines += ["", f"Looked wrong once and could not be read the second time, so it is not counted: {label(r['unconfirmed'])}."]
    if r["not_checked"]:
        lines += ["", f"Could not be judged this time: {label(r['not_checked'])}."]
    news = messages(r)
    if posted:
        lines += ["", f"Posted to {', '.join(notify.LABELS[k] for k in posted)}."]
    for kind, why in failed.items():
        lines += ["", f"Not posted to {notify.LABELS[kind]}: {why}. Check {notify.ENVS[kind]}."
                  + (" The next run sends it again." if r["state"].get("unsent") else "")]
    if no_post and news:
        lines += ["", "--no-post: nothing was posted."]
    elif not no_post and not hooks and (news or r["first"]):
        lines += ["", f"No webhook is set, so this output is the only notice. To have alerts posted, put {notify.ENV}=... "
                  "(or the Discord or Teams one) in .env here."]
    if r["first"]:
        again = f"marmalade watch {ready.typed(site)}" + (f" --state {shlex.quote(state_file)}" if state_file else "")
        lines += ["", f"Saved in {where}. To run it once a day: `{again} --cron` (or --launchd, --windows{'' if state_file else ', --github'})."]
    return "\n".join(lines)
