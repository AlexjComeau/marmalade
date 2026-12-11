"""The gate: did a change make the site worse for AI bots? `marmalade gate` runs the free site audit, and in a project
with stored answers reads the last 30 days too, then holds both against a baseline file kept in the repo. A check that
passed in the baseline and fails now, visibility that fell by more than the noise band, or more answers that
contradict facts.md, stops the gate. Nothing else does: a site that has never had an llms.txt is not stopped for it on
every pull request. Free: it reads public pages and stored answers, and asks no engine.

The baseline is a small JSON file (`.marmalade-gate.json`), written with `marmalade gate --save` and committed, so a
change to it is reviewed like any other.
"""
import datetime
import json
from pathlib import Path

BASELINE = ".marmalade-gate.json"
MARK = "<!-- marmalade-gate -->"        # the first line of the PR comment, so the Action updates its own comment
VERSION = 1


def snapshot(site, res, m=None, today=None):
    """What the gate measures now -> a dict to compare or save. Checks that could not be run are left out."""
    snap = {"version": VERSION, "site": site, "day": (today or datetime.date.today()).isoformat(),
            "checks": {k: bool(ok) for k, (ok, _) in res.items() if ok is not None},
            "details": {k: d for k, (ok, d) in res.items() if ok is not None}}
    me = (m or {}).get("me") or {}
    if me.get("answers"):
        snap["answers"] = {"answers": me["answers"], "visibility": round(me["visibility"], 4), "margin": round(me.get("margin") or 0, 4),
                           "citation": round(me["citation"], 4), "wrong": len((m.get("accuracy") or {}).get("flags") or [])}
    return snap


def load(path):
    """A saved baseline, or None when there is none."""
    p = Path(path)
    if not p.is_file():
        return None
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except ValueError:
        raise SystemExit(f"{p} is not a baseline Marmalade can read. Write a new one with `marmalade gate --save`.") from None
    if not isinstance(data, dict) or not isinstance(data.get("checks"), dict):
        raise SystemExit(f"{p} is not a baseline Marmalade can read. Write a new one with `marmalade gate --save`.")
    return data


def save(path, snap):
    Path(path).write_text(json.dumps(snap, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")


def compare(base, now):
    """Baseline against now -> findings, each {"code", "stop", "text"}. `stop` findings fail the gate."""
    out = []
    if base is None:
        return out
    from .services import AUDIT_LABELS
    title = lambda k: AUDIT_LABELS.get(k, k)
    before, after = base.get("checks") or {}, now["checks"]
    for k in sorted(set(before) | set(after)):
        was, is_ = before.get(k), after.get(k)
        if was and is_ is False:
            out.append({"code": f"{k}_failed", "stop": True, "text": f"{title(k)}: it passed in the baseline and fails now. {now['details'].get(k, '')}".strip()})
        elif was is False and is_:
            out.append({"code": f"{k}_fixed", "stop": False, "text": f"{title(k)}: fixed since the baseline."})
        elif was is not None and is_ is None:
            out.append({"code": f"{k}_unchecked", "stop": False, "text": f"{title(k)}: not checked this time."})
    a, b = base.get("answers"), now.get("answers")
    if a and b:
        band = max(a.get("margin") or 0, b.get("margin") or 0)
        drop = a["visibility"] - b["visibility"]
        if drop > band:
            out.append({"code": "visibility_fell", "stop": True,
                        "text": f"Visibility fell from {a['visibility'] * 100:.0f}% to {b['visibility'] * 100:.0f}%, more than the noise band of {band * 100:.0f} points."})
        elif -drop > band:
            out.append({"code": "visibility_rose", "stop": False,
                        "text": f"Visibility rose from {a['visibility'] * 100:.0f}% to {b['visibility'] * 100:.0f}%."})
        if b.get("wrong", 0) > a.get("wrong", 0):
            out.append({"code": "wrong_fact", "stop": True,
                        "text": f"Answers that contradict facts.md: {a.get('wrong', 0)} in the baseline, {b['wrong']} now."})
    return out


def failed(findings):
    return any(f["stop"] for f in findings)


def markdown(now, base, findings, baseline_path=BASELINE):
    """The PR comment and run summary, as Markdown."""
    stop = failed(findings)
    head = ("**Marmalade gate: something got worse for AI bots.**" if stop else
            "**Marmalade gate: nothing got worse.**" if base else
            f"**Marmalade gate: no baseline yet.** Commit one with `marmalade gate --save` (it writes `{baseline_path}`), and later runs are held against it.")
    lines = [MARK, head, "", f"Site checked: `{now['site']}`", ""]
    if findings:
        lines += [f"- {'**Stops the gate.** ' if f['stop'] else ''}{f['text']}" for f in findings] + [""]
    before = (base or {}).get("checks") or {}
    from .services import AUDIT_LABELS
    lines += ["| Check | Baseline | Now |", "| - | - | - |"]
    word = lambda v: "-" if v is None else "pass" if v else "fails"
    order = lambda k: (list(AUDIT_LABELS).index(k) if k in AUDIT_LABELS else 99, k)
    for k in sorted(set(before) | set(now["checks"]), key=order):
        lines.append(f"| {AUDIT_LABELS.get(k, k)} | {word(before.get(k))} | {word(now['checks'].get(k))} |")
    a, b = (base or {}).get("answers"), now.get("answers")
    if b:
        pct = lambda x: f"{x * 100:.0f}%"
        lines += ["", "| Last 30 days | Baseline | Now |", "| - | - | - |",
                  f"| Visibility | {pct(a['visibility']) if a else '-'} | {pct(b['visibility'])} (±{b['margin'] * 100:.0f}) |",
                  f"| Citation share | {pct(a['citation']) if a else '-'} | {pct(b['citation'])} |",
                  f"| Answers that contradict facts.md | {a.get('wrong', 0) if a else '-'} | {b['wrong']} |"]
    lines += ["", "Free: it reads public pages and stored answers. [What each check means](https://github.com/AlexjComeau/marmalade/blob/main/docs/gate.md)"]
    return "\n".join(lines) + "\n"
