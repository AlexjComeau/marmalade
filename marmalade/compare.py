"""`marmalade audit SITE --vs SITE ...`: your site and up to four others, checked the same way and set side by side.
It reads each site's public pages with the requests the audit makes for any site, and saves nothing."""
import queue
import textwrap
import threading
import time

from . import benchmark, ready, research

MOST = 4                    # other sites beside yours
WIDE = 99                   # no line of the table or its notes is longer than this
LABEL = 31                  # the width of the check names; 5 sites then get 13 each
LONGEST = 180               # seconds for the whole comparison; a site still being read then gets an empty column
UNREAD = "could not check: "
SLOW = "it was not finished after "   # how the reason of a site still being read at the end starts


def _host(site):
    return site.split("/")[0].lower().removeprefix("www.")


def audit(sites, check=None, failed=None, longest=LONGEST, done=None):
    """Audit each site, {site: results}. One worker per host: two folders of one host are read one after the other.
    A site whose check raises, or is not finished after `longest` seconds, gets no results and a reason in `failed`.
    `done(site, how many so far)` is called as each one finishes."""
    check = check or research.audit_site
    failed = {} if failed is None else failed
    busy = {_host(s): threading.Lock() for s in sites}
    back, got = queue.Queue(), {}

    def one(site):
        try:
            with busy[_host(site)]:
                back.put((site, check(site), None))
        except (Exception, SystemExit) as e:        # one site must not lose the others
            back.put((site, {}, f"the check stopped with an error ({type(e).__name__}: {e})"))
    for site in sites:
        # a daemon thread, not a pool: a pool is waited for on the way out, so Ctrl-C would do nothing until every site ended
        threading.Thread(target=one, args=(site,), daemon=True).start()
    end = time.monotonic() + longest
    while len(got) < len(set(sites)) and time.monotonic() < end:
        try:
            site, results, why = back.get(timeout=0.1)     # short waits, so Ctrl-C is heard on every system
        except queue.Empty:
            continue
        got[site] = results
        if why:
            failed[site] = why
        if done:
            done(site, len(got))
    for site in sites:
        if site not in got:
            failed[site] = f"{SLOW}{longest:g} seconds"
    return {s: got.get(s, {}) for s in sites}


def why_unread(results):
    """Why nothing could be judged, in one line. The audit's hint about `path` is for your own project, so it is cut."""
    said = {d.removeprefix(UNREAD).split(" If the site lives")[0].rstrip(".") for ok, d in results.values() if ok is None}
    return "; ".join(sorted(said)) or "it did not answer"


def build(sites, results, unusable=None):
    """sites (yours first), {site: results} and {site: why} for the ones never asked -> everything the output shows."""
    unusable = unusable or {}
    cols = []
    for site in sites:
        res = results.get(site, {})
        s = ready.score(res)
        cols.append({"site": site, "you": site == sites[0], "score": s["score"] if s else None,
                     "capped_by": s["capped_by"] if s else None, "why": None if s else unusable.get(site) or why_unread(res),
                     "checks": {k: {"ok": ok, "detail": d} for k, (ok, d) in res.items()},
                     "benchmark": benchmark.as_json(res)})
    mine, others = cols[0], cols[1:]
    theirs, yours = [], []
    for key in sorted(ready.CHECKS, key=lambda k: -ready.CHECKS[k][2]):
        my = mine["checks"].get(key, {}).get("ok")
        if my is None:
            continue
        other = [c["site"] for c in others if c["checks"].get(key, {}).get("ok") is (not my)]
        if other and not my:
            theirs.append({"check": key, "sites": other, "fix": ready.fix(key, mine["site"]), "what": ready.title(key)})
        elif other:
            yours.append({"check": key, "sites": other})
    return {"site": mine["site"], "sites": cols, "they_pass_you_fail": theirs, "you_pass_they_fail": yours}


def wrap(text, indent="", after="    "):
    return textwrap.wrap(text, WIDE, initial_indent=indent, subsequent_indent=after, break_long_words=False, break_on_hyphens=False) or [""]


def _short(names, cell):
    """Column headers for the other sites: the names, cut to fit, and numbered when two would look the same."""
    cut = [n if len(n) < cell else n[:cell - 3].rstrip(".") + ".." for n in (x.removeprefix("www.") for x in names)]
    return [c if cut.count(c) == 1 else f"{c[:cell - 5].rstrip('.')}..{i}" for i, c in enumerate(cut, 1)]


def _row(label, cells, cell):
    return (f"{label:<{LABEL}}" + "".join(f"{c:<{cell}}" for c in cells)).rstrip()


def _higher(col):
    """A column's "higher than" cell. Under 1% is not 0%, which would say no site scored lower."""
    if not col["benchmark"]:
        return "-"
    return "<1%" if 0 < benchmark.higher_than(col["benchmark"]["compared_score"]) < 0.01 else f"{col['benchmark']['higher_than']}%"


def heading(made):
    cols = made["sites"]
    return f"{cols[0]['site']} beside {len(cols) - 1} other site{'s' if len(cols) != 2 else ''}, checked the same way"


def rows(made):
    """The table without its layout -> (top rows, [(group title, rows)]), each row (label, one cell per site)."""
    cols = made["sites"]
    top = [("AI-readiness, of 100", ["-" if c["score"] is None else str(c["score"]) for c in cols])]
    if any(c["benchmark"] for c in cols):
        top.append(("Higher than, of startups", [_higher(c) for c in cols]))
    groups = []
    for group, title in ready.GROUPS:
        found = []
        for k, v in ready.CHECKS.items():
            if v[0] == group and any(k in c["checks"] for c in cols):
                oks = [c["checks"].get(k, {}).get("ok") for c in cols]
                found.append((ready.LABELS[k], ["-" if ok is None else "pass" if ok else "FIX" for ok in oks]))
        if found:
            groups.append((title, found))
    return top, groups


def notes(made):
    """The notes under the table: what "-" means, what "higher than" compares with, and each site held or not read."""
    cols = made["sites"]
    out = ["- means not checked: it could not be read, or there was nothing to check (no docs, no sitemap)."]
    if any(c["benchmark"] for c in cols):
        data = benchmark.load()
        out.append(f"Higher than: the share of {data['scored']:,} startup sites scored in {benchmark.when()} with a lower score.")
    out += [f"Could not check {c['site']}: {c['why']}." for c in cols if c["why"]]
    out += [f"{c['site']} is held at {c['score']} until \"{ready.LABELS[c['capped_by']]}\" is fixed." for c in cols if c["capped_by"]]
    return out


def nothing_to_compare(made):
    """Why the two lists cannot be made, or ""."""
    mine, others = made["sites"][0], made["sites"][1:]
    if mine["score"] is None:
        return "Your site could not be checked, so there is nothing to compare check by check."
    if all(c["score"] is None for c in others):
        return "None of the other sites could be checked, so there is nothing to compare check by check."
    return ""


def text(made):
    """The comparison as plain lines."""
    cols = made["sites"]
    cell = min(24, (WIDE - LABEL) // len(cols))
    out = [*wrap(heading(made)), ""]
    out += [f"  {c['site']}" + (" (you)" if c["you"] else "") for c in cols]
    out += ["", _row("", ["you", *_short([c["site"] for c in cols[1:]], cell)], cell)]
    top, groups = rows(made)
    out += [_row(label, cells, cell) for label, cells in top]
    for title, found in groups:
        out += ["", title, *(_row(f"  {label}", cells, cell) for label, cells in found)]
    out.append("")
    for n in notes(made):
        out += wrap(n, after="  ")
    return "\n".join(out + _lists(made))


def _command(cmd):
    """The fix line. A command is pasted whole, so it is never wrapped: a long one moves to a line of its own."""
    said = f"      fix: `{cmd}`"
    return [said] if len(said) <= WIDE else ["      fix, on the next line:", f"  {cmd}"]


def _lists(made):
    """The two short lists under the table."""
    if why := nothing_to_compare(made):
        return ["", *wrap(why)]
    out = ["", "They pass and you fail:"]
    for x in made["they_pass_you_fail"]:
        out += wrap(f"{ready.LABELS[x['check']]}: {', '.join(x['sites'])}", "  ", "      ")
        if x["fix"]:
            out += _command(x["fix"])
        elif x["what"]:
            out += wrap(f"to do: {x['what']}", "      ", "        ")
    if not made["they_pass_you_fail"]:
        out.append("  nothing")
    out += ["", "You pass and they fail:"]
    for x in made["you_pass_they_fail"]:
        out += wrap(f"{ready.LABELS[x['check']]}: {', '.join(x['sites'])}", "  ", "      ")
    if not made["you_pass_they_fail"]:
        out.append("  nothing")
    return out
