"""The watch: can AI bots still read the site today? `marmalade watch` runs the free site audit, holds it against what
the last run saw, and speaks up when something changed for the worse or got fixed: a check that passed and fails now, a
failing check that got worse, a score that fell, a site or a check that cannot be read two runs in a row. A firewall
rule, a CDN setting or a new noindex can do that without anyone touching the code, which a check on pull requests
never sees.

It is careful about false alarms: whatever looks different is read a second time after a short wait, checks that judge a
few sampled pages also wait for a second run, a check that could not be judged keeps its last result, and one change is
announced once. Free: it reads public pages and asks no engine. The state it keeps holds no webhook address.
"""
import contextlib
import datetime
import hashlib
import json
import os
import re
import shlex
import tempfile
import time
import unicodedata
from pathlib import Path

import marmalade

from . import gate, metrics, notify, ready, research

STATE = ".marmalade-watch.json"
KEY = "marmalade_watch"         # marks a state file as ours; its value is the layout's version
VERSION = 1
WAIT = 20                       # seconds before the second look
RUNS_UNREADABLE = 2             # runs in a row the site cannot be read before that is an alert
RUNS_UNJUDGED = 2               # the same for one check that had a result
KEEP_UNSENT = 5                 # messages no channel took, kept for the next run
SCORE_FALL = 10                 # a score this many points lower is an alert, whatever the checks say
DETAIL = 300                    # characters of one finding shown in a message or printed
KEPT_DETAIL = 2000              # characters of one finding kept, so the bots it names can be compared
SAMPLED = ("thin", "indexable", "snippets", "twins", "agent_docs")     # judged on a few pages, so they can move when the sample does
NAMED = ("robots", "bots", "indexable", "snippets")                    # checks that can get worse while they already fail
DOCS = "https://github.com/AlexjComeau/marmalade/blob/main/docs/watch.md"


def plain(text, limit=DETAIL):
    """Text read from a site, fit to show: no control or direction characters, one line, at most `limit` characters."""
    out = " ".join("".join(" " if unicodedata.category(c)[0] == "C" else c for c in str(text)).split())
    return out if len(out) <= limit else out[:limit - 3].rstrip() + "..."


def slug(site):
    """A site as part of a file or job name."""
    return "".join(ch if ch.isalnum() else "-" for ch in site.lower()).strip("-")


def cache_prefix(site):
    """The start of the GitHub cache key for one site. It ends in a mark no other site's key can continue."""
    return f"marmalade-watch-{slug(site)}-{hashlib.sha256(site.encode()).hexdigest()[:8]}~"


def state_file(root, site):
    """The state file of a run without --state: .marmalade-watch.json, unless that one already holds another site."""
    default = Path(root) / STATE
    held = load(default)
    return default if held is None or held["site"] == site else Path(root) / f".marmalade-watch-{slug(site)}.json"


def load(path):
    """The saved state, or None when there is no file yet. A file that is not ours is left alone."""
    p = Path(path)
    if not p.exists():
        return None
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError, RecursionError):
        data = None
    if not valid(data):
        raise SystemExit(f"{p} is not a watch state Marmalade can read, so it is left as it is. Name another file with --state, "
                         "or delete this one to start over.")
    return data


def valid(data):
    return isinstance(data, dict) and data.get(KEY) == VERSION and isinstance(data.get("site"), str) and isinstance(data.get("checks"), dict)


def _date(v):
    try:
        datetime.date.fromisoformat(v)
        return True
    except (TypeError, ValueError):
        return False


def _text(v):
    return isinstance(v, str)


def _count_(v):
    return type(v) is int and v >= 0


def _strings(v):
    return [x for x in v if isinstance(x, str)] if isinstance(v, list) else []


def _entry(m):
    """One unsent message from a state, or None when it is not the shape this writes."""
    if not (isinstance(m, dict) and _text(m.get("title")) and isinstance(m.get("lines"), list) and _date(m.get("day"))):
        return None
    lines = [x for x in m["lines"] if _text(x) or isinstance(x, list) and len(x) == 2 and all(map(_text, x))]
    return {"title": m["title"], "lines": lines, "day": m["day"], "keys": _strings(m.get("keys")), "done": _strings(m.get("done"))}


def _clean(data):
    """A state with every field the right type. A file can be edited or damaged: what is not, is dropped."""
    data = data if isinstance(data, dict) else {}

    def table(name, ok, make=lambda v: v):
        found = data.get(name)
        return {k: make(v) for k, v in found.items() if k in ready.CHECKS and ok(v)} if isinstance(found, dict) else {}

    truth = lambda v: type(v) is bool or v in (0, 1) and type(v) is int
    out = {"checks": table("checks", truth, bool), "shelved": table("shelved", truth, bool), "waiting": table("waiting", truth, bool),
           "details": table("details", _text, lambda v: plain(v, KEPT_DETAIL)), "since": table("since", _date),
           "unjudged": table("unjudged", _count_), "told_unjudged": _strings(data.get("told_unjudged")),
           "unsent": [e for e in map(_entry, data["unsent"] if isinstance(data.get("unsent"), list) else []) if e][-KEEP_UNSENT:],
           "unreadable": data.get("unreadable") if _count_(data.get("unreadable")) else 0, "told": data.get("told") is True,
           "score": data.get("score") if _count_(data.get("score")) else None}
    for name in ("day", "unreadable_since"):
        out[name] = data[name] if _date(data.get(name)) else None
    out["version"] = data["version"] if _text(data.get("version")) else ""
    return out


def save(path, state):
    """Written whole and swapped in, so a run that is stopped half way leaves the old state. The temporary file has a name
    of its own: two runs cannot take each other's, and a link left in the folder is not written through."""
    p, temp = Path(path), None
    try:
        handle, temp = tempfile.mkstemp(prefix=p.name + ".", suffix=".tmp", dir=p.parent)
        with os.fdopen(handle, "w", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(state, indent=1, sort_keys=True) + "\n")
        os.replace(temp, p)
    except OSError as e:
        if temp:
            with contextlib.suppress(OSError):
                os.unlink(temp)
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


def _score(checks, details):
    """The score of these results."""
    s = ready.score({k: (ok, details.get(k, "")) for k, ok in checks.items()})
    return s["score"] if s else None


def _fell(before, after):
    return before is not None and after is not None and before - after >= SCORE_FALL


def _named(detail):
    """The bots that answer questions which a finding names."""
    return {b for b in research.AI_BOTS if b not in research.TRAINING_BOTS and re.search(rf"(?<![\w-]){re.escape(b)}(?![\w-])", detail)}


def _worse(key, before, after):
    """How a check that failed and still fails got worse, in words, or "". A rewording or fewer names is not worse."""
    if not before:                              # nothing to compare with
        return ""
    if key in ("robots", "bots"):
        more = sorted(_named(after) - _named(before))
        return f"now also {'blocks' if key == 'robots' else 'turns away'} {', '.join(more)}" if more else ""
    if ready.HOME in after and ready.HOME not in before:
        return "the home page is now one of them"
    noindex = f"noindex on {ready.HOME}"
    return "the home page now carries noindex" if key == "indexable" and after.startswith(noindex) and not before.startswith(noindex) else ""


def _suspects(old, prior, now, first):
    """The checks whose first reading would change what is kept, so they are read again."""
    if first:
        return [k for k, ok in now["checks"].items() if not ok]
    # A score only moves with a check that changes or with the home page being named, so a fall is read twice with these.
    return [k for k, ok in now["checks"].items() if (ok != prior[k] if k in prior else not ok)
            or k in NAMED and not ok and _worse(k, old["details"].get(k, ""), now["details"][k])]


def _snapshot(site, res, today):
    """gate.snapshot of the checks this version has, with each finding made fit to keep."""
    snap = gate.snapshot(site, {k: v for k, v in res.items() if k in ready.CHECKS}, today=today)
    snap["details"] = {k: plain(d, KEPT_DETAIL) for k, d in snap["details"].items()}
    return snap


def run(site, old=None, get=None, as_bot=None, wait=None, sleep=None, today=None, say=None):
    """One look at `site` against the state `old` (None the first time) -> what changed, with the new state under
    "state". `get`, `as_bot` and `sleep` are stand-ins for tests. `say(seconds)` is told before each wait for a second look."""
    get, pause, wait = get or research._get, sleep or time.sleep, WAIT if wait is None else wait

    def rest(seconds):
        if say:
            say(seconds)
        pause(seconds)
    day = (today or datetime.date.today()).isoformat()
    look = lambda: _without_robots(research.audit_site(site, get=get, as_bot=as_bot))
    old = _clean(old)
    res = look()
    if _unreadable(res):                        # one dropped connection is not an outage
        rest(wait)
        res = look()
    if _unreadable(res):
        return _down(site, old, res, day)
    prior = {**old["shelved"], **old["checks"]}             # what each check was when it was last judged
    first = not prior
    upgraded = not first and old["version"] != marmalade.__version__
    now = _snapshot(site, res, today)
    unconfirmed, flapped = [], []
    suspects = _suspects(old, prior, now, first)
    if suspects:                                # only what reads the same both times counts
        rest(wait)
        again = _snapshot(site, look(), today)
        for k in suspects:
            ok = again["checks"].get(k)
            if ok is not None and (ok == now["checks"][k] or k not in prior):
                now["checks"][k], now["details"][k] = ok, again["details"][k]
            elif not (ok is None and first):    # the first run only remembers, so one reading will do
                (unconfirmed if ok is None else flapped).append(k)
                del now["checks"][k], now["details"][k]

    waiting = {k: v for k, v in old["waiting"].items() if k not in flapped}
    held = []
    for k in [k for k in SAMPLED if k in now["checks"]]:
        ok = now["checks"][k]
        home = ready.HOME in now["details"][k] or ready.HOME in old["details"].get(k, "")
        if first or upgraded or home or k not in prior or ok == prior[k] or waiting.get(k) == ok:
            waiting.pop(k, None)
        else:                                   # the next run has to see it too
            waiting[k] = ok
            held.append(k)
            del now["checks"][k], now["details"][k]

    checks = {**prior, **now["checks"]}
    details = {**old["details"], **now["details"]}
    gone = {"sitemap_named", "lastmod"} if checks.get("sitemap") is False else set()
    if gone and res.get("thin", (None, ""))[0] is None:         # no sitemap to pick pages from
        gone.add("thin")
    if "agent_docs" not in res:                 # the site has no docs to judge any more
        gone.add("agent_docs")
    shelved = {k: checks.pop(k) for k in [*checks] if k in gone}       # kept aside, so it is not news when it comes back
    waiting = {k: v for k, v in waiting.items() if k in checks}
    since = {k: old["since"].get(k, day) for k, ok in checks.items() if not ok}
    score = _score(checks, details)

    found = [] if first else gate.compare({"checks": prior}, now)
    broke = [f["code"].removesuffix("_failed") for f in found if f["code"].endswith("_failed")]
    fixed = [f["code"].removesuffix("_fixed") for f in found if f["code"].endswith("_fixed")]
    fresh = [k for k in now["checks"] if k not in prior]
    worse, rejudged, changed, fell = {}, [], [], False
    if upgraded:                                # another version of the audit: a new verdict is not the site changing
        rejudged, broke, fixed = [*broke, *fixed], [], []
    elif not first:
        broke += [k for k in fresh if not now["checks"][k]]
        worse = {k: w for k in NAMED if k in now["checks"] and not now["checks"][k] and prior.get(k) is False
                 and (w := _worse(k, old["details"].get(k, ""), now["details"][k]))}
        fell = _fell(old["score"], score)
        if fell:
            changed = [k for k, ok in checks.items() if not ok and k not in broke and k not in worse
                       and old["details"].get(k) and details[k] != old["details"][k]]

    judged = {k for k, (ok, _) in res.items() if ok is not None}
    unjudged = {k: old["unjudged"].get(k, 0) + 1 for k in checks if k not in judged}
    told = [k for k in old["told_unjudged"] if k in unjudged]
    stuck = [k for k, n in unjudged.items() if n >= RUNS_UNJUDGED and k not in told]

    state = {KEY: VERSION, "site": site, "day": day, "version": marmalade.__version__, "checks": checks,
             "details": {k: d for k, d in details.items() if k in checks or k in shelved}, "since": since, "shelved": shelved,
             "waiting": waiting, "unjudged": unjudged, "told_unjudged": told + stuck, "score": score, "unsent": old["unsent"]}

    def rows(keys):
        out = []
        for k in [k for k in ready.CHECKS if k in keys]:
            failing = not checks.get(k, True)
            out.append({"key": k, "label": ready.LABELS[k], "detail": plain(details.get(k, "")), "since": since.get(k),
                        "fix": ready.fix(k, site) if failing else "", "todo": ready.title(k) if failing else ""})
        return out

    why = {k: plain(res.get(k, (None, ""))[1].removeprefix("could not check: ") or "the audit got no answer for it") for k in stuck}
    spoken = {*broke, *worse, *changed}
    return {"site": site, "day": day, "first": first, "last": old["day"],
            "broke": [{**r, "new": r["key"] not in prior} for r in rows(broke)], "fixed": rows(fixed),
            "worse": [{**r, "what": worse[r["key"]]} for r in rows(worse)], "fell": fell,
            "changed": [{**r, "was": plain(old["details"][r["key"]])} for r in rows(changed)], "rejudged": rows(rejudged),
            "added": len(fresh) if upgraded else 0, "stuck": [{**r, "why": why[r["key"]]} for r in rows(stuck)],
            "waiting": held, "failing": rows([k for k in since if k not in spoken]),
            "not_checked": [k for k in ready.CHECKS if (k in unjudged or k in res and res[k][0] is None) and k not in unconfirmed],
            "unconfirmed": unconfirmed, "checks": len(checks), "score": score, "score_before": old["score"],
            "unreadable": "", "runs_unreadable": 0, "back": old["told"], "alert": bool(broke or worse or fell or stuck), "state": state}


def _down(site, old, res, day):
    """The whole site could not be read. The checks keep their last results, and the second run in a row is an alert."""
    runs = old["unreadable"] + 1
    alert = runs >= RUNS_UNREADABLE and not old["told"]
    since = old["unreadable_since"] or day
    state = {**old, KEY: VERSION, "site": site, "day": day, "unreadable": runs, "unreadable_since": since, "told": old["told"] or alert}
    why = plain(next(iter(res.values()))[1].removeprefix("could not check: "), KEPT_DETAIL)
    none = {k: [] for k in ("broke", "fixed", "worse", "changed", "rejudged", "stuck", "waiting", "failing", "not_checked", "unconfirmed")}
    return {"site": site, "day": day, "first": False, "last": old["day"], **none, "fell": False, "added": 0,
            "checks": len(state["checks"]), "score": None, "score_before": old["score"], "unreadable": why, "runs_unreadable": runs,
            "unreadable_since": since, "back": False, "alert": alert, "state": state}


def _count(n, word="check"):
    return f"{n} {word}{'' if n == 1 else 's'}"


def _score_line(r):
    if r["score"] is None:
        return ""
    was = r["score_before"]
    return f"Score {r['score']} of 100" + (f", was {was}." if was is not None and was != r["score"] else ".")


def _items(rows, mark="- ", what=lambda row: ("", row["detail"])):
    """The lines for some checks. A line that carries text from the site is a pair, [ours, theirs], so that a channel
    can take the links and the markup out of their part and leave ours."""
    out = []
    for row in rows:
        ours, theirs = what(row)
        out.append([f"{mark}{row['label']}: {ours}", theirs])
        if row.get("new"):
            out.append("  First time this one could be judged.")
        if row["todo"]:
            out.append(f"  What to do: {row['todo']}.")
        if row["fix"]:
            out.append(f"  Draft the fix: {row['fix']}")
    return out


def _worse_items(rows, mark):
    return _items(rows, mark, lambda row: (f"{row['what']}. Now: ", row["detail"]))


def _changed_items(rows, mark):
    out = []
    for row in rows:
        out += [f"{mark}{row['label']}", ["  Was: ", row["was"]], ["  Now: ", row["detail"]]]
        out += [f"  What to do: {row['todo']}."] + ([f"  Draft the fix: {row['fix']}"] if row["fix"] else [])
    return out


def _stuck_items(rows, mark):
    out = []
    for row in rows:
        out.append([f"{mark}{row['label']}: ", row["why"]])
        if row["key"] == "robots" and re.search(r"answered (5\d\d|nothing)", row["why"]):
            out.append("  Crawlers that follow the robots.txt standard (RFC 9309) read a robots.txt that keeps failing with a server "
                       "error as keep out of the whole site.")
    return out


def _flat(line):
    return line if isinstance(line, str) else line[0] + line[1]


def _troubles(r):
    """The alert in a few words each: what broke, what got worse, how far the score fell."""
    out = []
    if r["broke"]:
        n = len(r["broke"])
        passed = "" if any(row["new"] for row in r["broke"]) else " that passed"
        out.append(f"{_count(n)}{passed} now {'fails' if n == 1 else 'fail'}")
    if r["worse"]:
        out.append(f"{_count(len(r['worse']), 'failing check')} got worse")
    if r["fell"] and not out:
        out.append(f"the score fell from {r['score_before']} to {r['score']}")
    return out


def _news(r):
    """What this run has to say to a channel -> [{"title", "lines", "keys"}]. `keys` are the checks a message reports as
    wrong ("site" for the whole site, "?key" for one that could not be judged), so a message sent late can say what has
    changed since."""
    if r["first"] and not r["back"]:
        return []
    out, name = [], f"Marmalade watch, {r['site']}, {metrics.date_text(r['day'])}:"
    add = lambda head, lines, keys=(): out.append({"title": f"{name} {head}.", "lines": [x for x in lines if x], "keys": list(keys)})
    if r["unreadable"] and r["alert"]:
        add(f"the site could not be read on {r['runs_unreadable']} runs in a row",
            [["", plain(r["unreadable"], KEPT_DETAIL)], "What to do: check that it is up, and that your CDN or firewall lets a plain request through.",
             f"What this means: {DOCS}"], ["site"])
    if _troubles(r):
        lines = _items(r["broke"], "• ") + _worse_items(r["worse"], "• ")
        if r["changed"]:
            lines += ["What changed in the checks that fail:", *_changed_items(r["changed"], "• ")]
        if any(row["key"] in SAMPLED for row in r["broke"]):
            lines.append("Some of these judge a sample of pages, so they can move when the sample does.")
        lines += [_score_line(r), f"Read twice, {WAIT} seconds apart, before this was sent.", f"What this means: {DOCS}"]
        add(", ".join(_troubles(r)), lines, [row["key"] for row in (*r["broke"], *r["worse"], *r["changed"])])
    if r["stuck"]:
        add(f"{_count(len(r['stuck']))} could not be judged on {RUNS_UNJUDGED} runs in a row",
            [*_stuck_items(r["stuck"], "• "), "The last result is kept until it can be judged again.", f"What this means: {DOCS}"],
            ["?" + row["key"] for row in r["stuck"]])
    if r["fixed"] or r["back"]:
        head = "the site can be read again" if r["back"] else f"{_count(len(r['fixed']))} fixed"
        add(head, [*(["• " + row["label"] + ": ", row["detail"]] for row in r["fixed"]), _score_line(r)])
    if r["rejudged"]:
        add(f"Marmalade was updated, and {_count(len(r['rejudged']))} {'is' if len(r['rejudged']) == 1 else 'are'} judged differently",
            [*(["• " + row["label"] + ": ", row["detail"]] for row in r["rejudged"]),
             "This can be the new version and not your site. Run `marmalade audit` to see where the site stands.", _score_line(r)])
    return out


def messages(r):
    """What this run has to say -> [[first line, [line, ...]], ...]."""
    return [[m["title"], m["lines"]] for m in _news(r)]


def queue(r, hooks):
    """Put this run's messages in the state, marked as not delivered, before anything is posted: the caller saves the state
    next, so a run that dies while posting neither loses a message nor finds the same change again."""
    if hooks and "fresh" not in r:
        r["fresh"] = [{**m, "day": r["day"], "done": []} for m in _news(r)]
        r["state"]["unsent"] = [*r["state"]["unsent"], *r["fresh"]][-KEEP_UNSENT:]


def _late(m, r):
    """The lines a message from an earlier run gains: when it was found, and whether it still holds."""
    out = [f"This could not be posted here on {metrics.date_text(m['day'])}, when it was found."]
    checks = {**r["state"].get("shelved", {}), **r["state"]["checks"]}
    if unjudged := [k.removeprefix("?") for k in m["keys"] if k.startswith("?")]:
        if not r["unreadable"] and not any(k in r["state"].get("unjudged", {}) for k in unjudged):
            out.append("Since then it could be judged again.")
    elif m["keys"] == ["site"]:
        if not r["unreadable"]:
            out.append("Since then the site can be read again.")
    elif fixed := [k for k in m["keys"] if checks.get(k, True)]:
        out.append("Since then this has been fixed." if len(fixed) == len(m["keys"]) else
                   f"Since then fixed: {', '.join(ready.LABELS.get(k, k) for k in fixed)}.")
    return out


def deliver(r, hooks, keep=None):
    """Post this run's messages, and any a channel has not had yet, to `hooks` ({kind: address}) -> (kinds that took a
    message, {kind: why not}). Each channel is remembered on its own, and `keep(state)` is called after each delivery.
    Nothing here prints or keeps an address, so the reason is made of the status code alone."""
    posted, failed = [], {}
    if not hooks:
        return posted, failed
    queue(r, hooks)
    for m in list(r["state"]["unsent"]):
        lines = m["lines"] if m in r["fresh"] else [*_late(m, r), *m["lines"]]
        for kind, url in hooks.items():
            if kind in m["done"]:
                continue
            try:
                notify.post(url, notify.alert(m["title"], lines, kind), kind=kind)
            except (SystemExit, Exception) as e:            # posting trouble never changes what the run found
                code = re.search(r"\((\d{3}):", str(e))
                failed[kind] = (f"it answered {code.group(1)}" if code else "it could not be reached") if url.startswith("https://") \
                    else "the address does not start with https://"
                continue
            m["done"].append(kind)
            if kind not in posted:
                posted.append(kind)
            if all(k in m["done"] for k in hooks):
                r["state"]["unsent"].remove(m)
            if keep:
                keep(r["state"])
    return posted, failed


def data(r, posted, failed, where):
    """The run as JSON, for scripts and agents."""
    return {**{k: v for k, v in r.items() if k not in ("state", "back", "fresh")}, "readable_again": r["back"], "posted": posted,
            "not_posted": failed, "state": where, "exit": 2 if r["alert"] else 0}


def text(r, posted, failed, where, no_post=False, hooks=True, state_file=None):
    """What the run prints. `state_file` is the --state the run was given: the schedule it suggests must name it too."""
    site, lines = r["site"], []
    day = lambda d: metrics.date_text(d) if d else "the last run"
    label = lambda keys: ", ".join(ready.LABELS.get(k, k) for k in keys)

    def section(head, items):
        lines.extend(["", head, *map(_flat, items)])

    if r.get("started_over"):
        lines += [f"The saved state could not be used, so this run starts over: {r['started_over']}", ""]
    if r["unreadable"]:
        lines.append(f"Could not read {site}: {plain(r['unreadable'], KEPT_DETAIL)}.")
        if r["runs_unreadable"] < RUNS_UNREADABLE:
            lines.append("Nothing is announced yet. If the next run cannot read it either, that is an alert.")
        else:
            lines.append(f"{r['runs_unreadable']} runs in a row, since {day(r['unreadable_since'])}." + ("" if r["alert"] else " Already announced."))
            lines.append("Check that the site is up, and that your CDN or firewall lets a plain request through.")
    elif r["first"]:
        if r["back"]:
            lines.append(f"{site} can be read again.")
        lines.append(f"Watching {site}: {_count(r['checks'])}.{' ' + _score_line(r) if r['score'] is not None else ''}")
        n = len(r["failing"])
        if n:
            section(f"{n} already {'fails' if n == 1 else 'fail'}. The watch speaks up when something changes, so "
                    f"{'this is not an alert' if n == 1 else 'these are not alerts'}:", _items(r["failing"]))
    else:
        head = (["it can be read again"] if r["back"] else []) + _troubles(r)
        if r["fixed"]:
            head.append(f"{_count(len(r['fixed']))} fixed")
        if r["stuck"]:
            head.append(f"{_count(len(r['stuck']))} could not be judged on {RUNS_UNJUDGED} runs in a row")
        if r["rejudged"]:
            head.append(f"{_count(len(r['rejudged']))} judged differently since Marmalade was updated")
        moved = r["score_before"] is not None and r["score"] != r["score_before"]
        quiet = f"{'no check changed between pass and fail' if moved else 'nothing changed'} since {day(r['last'])}"
        said = head == [f"the score fell from {r['score_before']} to {r['score']}"]
        lines.append(f"{site}: {', '.join(head) or quiet}. {'' if said else _score_line(r)}".rstrip())
        if r["broke"]:
            section("Broke:", _items(r["broke"]))
        if r["worse"]:
            section("Got worse:", _worse_items(r["worse"], "- "))
        if r["changed"]:
            section("What changed in the checks that fail:", _changed_items(r["changed"], "- "))
        if r["stuck"]:
            section("Could not be judged, so the last result is kept:", _stuck_items(r["stuck"], "- "))
        if r["fixed"]:
            section("Fixed:", [["- " + row["label"] + ": ", row["detail"]] for row in r["fixed"]])
        if r["rejudged"]:
            section("Judged differently since the upgrade, which can be the new version and not your site:",
                    [["- " + row["label"] + ": ", row["detail"]] for row in r["rejudged"]])
        if r["failing"]:
            section("Still failing:", [f"- {row['label']}, since {day(row['since'])}" for row in r["failing"]])
    if r["added"]:
        lines += ["", f"Watching {_count(r['added'], 'more check')} since the upgrade."]
    if r["waiting"]:
        lines += ["", f"Looks different on the pages read, and is waiting for the next run before it counts: {label(r['waiting'])}."]
    if r["unconfirmed"]:
        lines += ["", f"Looked different once and could not be read the second time, so the last result stands: {label(r['unconfirmed'])}."]
    if rest := [k for k in r["not_checked"] if k not in {row["key"] for row in r["stuck"]}]:
        lines += ["", f"Could not be judged this time: {label(rest)}."]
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
