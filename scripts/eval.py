"""The grader's report card: how often is a brand counted rightly, and where should the cut-offs sit?

It measures the whole chain a scan uses, not Jev alone: the name match finds the tracked names in an answer, Jev
says how likely each one means that product, and the cut-off decides whether it counts. Each labelled case is an
answer with the right outcome written beside it (evals/README.md has the format).

  python3 scripts/eval.py run evals/sample.jsonl          # live: asks Jev about each case and keeps every raw reply (costs money, asks first)
  python3 scripts/eval.py score evals/sample.jsonl        # free and offline: reads the kept replies and prints the report card
  python3 scripts/eval.py score evals/sample.jsonl --check evals/floor.json   # fails when a number drops below its floor (CI runs this)

Kept replies live beside each set as NAME.replies.jsonl. `score` re-reads them with today's parsing and cut-offs, so
a change to either is measured without paying again. A reply asked with wording that has since changed is counted
as stale and left out, and `run` asks only for what is missing or stale.
"""
import argparse
import datetime
import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from marmalade import config, engines, score  # noqa: E402

CUTS = [round(0.05 * k, 2) for k in range(1, 20)]
TARGET = 0.95             # a cut-off is "good enough" when at least this share of what it counts is right


def load(path):
    """One labelled set -> its cases. A line that does not parse stops the run with its number."""
    out = []
    for n, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
        if line.strip():
            try:
                out.append(json.loads(line))
            except ValueError as e:
                raise SystemExit(f"{path}, line {n}: not JSON ({e}).")
    return out


def replies_path(path):
    p = Path(path)
    return p.with_name(p.stem + ".replies.jsonl")


def request(case, reverse=False):
    """What a scan would ask Jev about this case -> (request or None, key, the names the name match found)."""
    brands = [config.Brand(b["name"], b.get("domain", ""), list(b.get("aliases") or [])) for b in case["brands"]]
    seen = case["answer"][:engines.JUDGE_CHARS]
    named = score.brands_in(seen, brands)
    if reverse:
        named = named[::-1]
    asked, key = engines.judge_request(brands[0].name, "\n".join(case.get("facts") or []), case["answer"], named, case.get("question", ""),
                                       {b.name: b.domain for b in brands}, score.untracked_in(seen, brands))
    return asked, key, named


def stamp(asked):
    """A short fingerprint of a request, so a kept reply is tied to the exact wording it answered."""
    return hashlib.sha256(json.dumps(asked, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]


def kept(path):
    p = replies_path(path)
    return {r["id"]: r for r in load(p)} if p.exists() else {}


def run(paths, yes=False, limit=None, reverse=False, router=None, out=print):
    """Ask Jev about every case that has no current kept reply. Each reply is written as it arrives."""
    todo = []
    for path in paths:
        have = kept(path)
        for case in load(path):
            asked, key, _ = request(case)
            if asked is None:
                continue
            old = have.get(case["id"])
            if not old or old.get("stamp") != stamp(asked) or (reverse and "reversed" not in old):
                todo.append((path, case, asked, key))
    todo = todo[:limit] if limit else todo
    if not todo:
        out("Every case has a current kept reply. Nothing to ask.")
        return 0
    calls = len(todo) * (2 if reverse else 1)
    out(f"{len(todo)} cases to ask, {calls} calls to Jev, about ${calls * engines.JUDGE_EST:.3f} through "
        f"{'OpenRouter' if engines.judge_route(router) == 'router' else 'Treg'}.")
    if engines.judge_route(router) is None:
        raise SystemExit("No key that can reach Jev is set: TREG_TOKEN, or OPENROUTER_API_KEY. Nothing was asked.")
    if not yes and input("Ask now? [y/N] ").strip().lower() not in ("y", "yes"):
        out("Nothing was asked.")
        return 0
    spent, failed = 0.0, 0
    for n, (path, case, asked, key) in enumerate(todo, 1):
        raw, cost = engines.judge_send(asked, "marmalade-eval", router)
        if engines.judge_read(raw, key) is None:    # a call that failed on the way is not a reply: it is left out and asked again next time
            failed += 1
            continue
        row = {"id": case["id"], "stamp": stamp(asked), "at": datetime.date.today().isoformat(), "key": key, "raw": raw, "cost": cost}
        if reverse:                             # the same case with the names in the opposite order: does "recommended" follow the order?
            back, back_key, _ = request(case, reverse=True)
            raw2, cost2 = engines.judge_send(back, "marmalade-eval", router)
            if engines.judge_read(raw2, back_key) is not None:
                row["reversed"] = {"key": back_key, "raw": raw2}
            cost += cost2
        spent += cost
        have = kept(path)
        have[case["id"]] = row
        replies_path(path).write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in have.values()) + "\n", encoding="utf-8")
        if n % 20 == 0 or n == len(todo):
            out(f"  {n} of {len(todo)} asked, ${spent:.4f} so far")
    out(f"Asked {len(todo)} cases for ${spent:.4f}. Replies kept beside each set."
        + (f" {failed} calls failed and were not kept: run the same command again for them." if failed else ""))
    return 0


def rows(paths):
    """Every labelled outcome with what the chain made of it -> (mention rows, fact rows, pick rows, stale, missing)."""
    mentions, facts, picks, stale, missing = [], [], [], 0, 0
    for path in paths:
        have = kept(path)
        for case in load(path):
            asked, key, named = request(case)
            old = have.get(case["id"])
            if asked is None:
                grade = {}
            elif not old:
                missing += 1
                continue
            elif old.get("stamp") != stamp(asked):
                stale += 1
                continue
            else:
                grade = engines.judge_read(old["raw"], old["key"]) or {}
            truth = case.get("truth") or {}
            for b, meant in (truth.get("mention") or {}).items():
                mentions.append({"id": case["id"], "kind": case.get("kind", ""), "brand": b, "truth": bool(meant), "matched": b in named,
                                 "p": (grade.get("mention") or {}).get(b), "note": case.get("note", "")})
            if case.get("facts") and "wrong_facts" in truth:
                said = json.loads(old["raw"]).get("answers") or {} if old else {}      # every line's score, not only the ones the grade keeps
                for k, _ in enumerate(engines.fact_lines("\n".join(case["facts"]))):
                    p = (said.get(f"fact_{k}") or {}).get("noul")
                    facts.append({"id": case["id"], "line": k, "truth": k in truth["wrong_facts"], "p": p if isinstance(p, (int, float)) else None})
                facts.append({"id": case["id"], "line": None, "truth": bool(truth["wrong_facts"]), "p": grade.get("wrong_fact")})
            if "recommended" in truth and named:
                row = {"id": case["id"], "truth": truth["recommended"], "said": grade.get("recommended")}
                if old and old.get("reversed"):
                    row["reversed"] = (engines.judge_read(old["reversed"]["raw"], old["reversed"]["key"]) or {}).get("recommended")
                picks.append(row)
    return mentions, facts, picks, stale, missing


def counted(row, cut):
    """Does the chain count this name at this cut-off? The name match must find it, and Jev's score must not fall
    below the cut-off. With no score (Jev did not answer for it) the name counts, as it does in a scan."""
    return row["matched"] and not (isinstance(row["p"], (int, float)) and row["p"] < cut)


def tally(pairs):
    """[(counted, truth)] -> {"right", "wrong", "missed", "precision", "recall"}."""
    right = sum(1 for c, t in pairs if c and t)
    wrong = sum(1 for c, t in pairs if c and not t)
    missed = sum(1 for c, t in pairs if not c and t)
    return {"right": right, "wrong": wrong, "missed": missed,
            "precision": right / (right + wrong) if right + wrong else None, "recall": right / (right + missed) if right + missed else None}


def lowest(table, target):
    """The lowest cut-off whose precision meets the target, or None."""
    return next((cut for cut, t in table if t["precision"] is not None and t["precision"] >= target), None)


def card(paths, target=TARGET):
    """The report card as a dict: everything `text` prints and `--check` reads."""
    mentions, facts, picks, stale, missing = rows(paths)
    now = engines.MENTION_MIN
    table = [(cut, tally([(counted(r, cut), r["truth"]) for r in mentions])) for cut in CUTS]
    scored = [r for r in mentions if isinstance(r["p"], (int, float))]
    lo, hi = engines.UNSURE
    bins = []
    for k in range(5):
        inside = [r for r in scored if k * 0.2 <= r["p"] < (k + 1) * 0.2 or (k == 4 and r["p"] == 1.0)]
        bins.append({"from": round(k * 0.2, 1), "to": round((k + 1) * 0.2, 1), "names": len(inside), "meant": sum(r["truth"] for r in inside)})
    lines = [r for r in facts if r["line"] is not None and r["p"] is not None]
    whole = [r for r in facts if r["line"] is None and isinstance(r["p"], (int, float))]
    fact_table = [(cut, tally([(r["p"] >= cut, r["truth"]) for r in lines])) for cut in CUTS]
    whole_table = [(cut, tally([(r["p"] >= cut, r["truth"]) for r in whole])) for cut in CUTS]
    at = lambda tbl, cut: next(t for c, t in tbl if c == cut)
    flipped = [p for p in picks if "reversed" in p]
    return {
        "cases": len({r["id"] for r in mentions} | {r["id"] for r in facts}), "stale": stale, "missing": missing, "target": target,
        "mention": {"names": len(mentions), "meant": sum(r["truth"] for r in mentions), "cut": now, "at_cut": at(table, now),
                    "name_match_only": tally([(r["matched"], r["truth"]) for r in mentions]),
                    "missed_by_name_match": sum(1 for r in mentions if r["truth"] and not r["matched"]),
                    "table": [dict(t, cut=cut) for cut, t in table], "lowest": lowest(table, target),
                    "unsure": sum(1 for r in scored if lo < r["p"] < now), "scored": len(scored), "calibration": bins,
                    "by_kind": {k: tally([(counted(r, now), r["truth"]) for r in mentions if r["kind"] == k]) for k in sorted({r["kind"] for r in mentions})},
                    "disagreements": [dict(r, counted=counted(r, now)) for r in mentions if counted(r, now) != r["truth"]]},
        "facts": {"lines": len(lines), "contradicted": sum(r["truth"] for r in lines), "cut": engines.FACT_MIN,
                  "at_cut": at(fact_table, engines.FACT_MIN) if lines else None, "table": [dict(t, cut=cut) for cut, t in fact_table] if lines else [],
                  "lowest": lowest(fact_table, target) if lines else None, "unsure": sum(1 for r in lines if lo < r["p"] < hi),
                  "whole_file": {"cases": len(whole), "at_cut": at(whole_table, engines.FACT_MIN) if whole else None,
                                 "unsure": sum(1 for r in whole if lo < r["p"] < hi)},
                  "disagreements": [r for r in lines if (r["p"] >= engines.FACT_MIN) != r["truth"]]},
        "recommended": {"cases": len(picks), "right": sum(1 for p in picks if p["said"] == p["truth"]),
                        "reversed": len(flipped), "flipped": sum(1 for p in flipped if p["reversed"] != p["said"])},
    }


def pct(x):
    return "n/a" if x is None else f"{x * 100:.0f}%"


def text(c, md=False):
    """The report card in words. md=True prints the tables as Markdown, for docs/judging.md."""
    m, f, r = c["mention"], c["facts"], c["recommended"]
    out = [f"{c['cases']} labelled cases, {m['names']} tracked names in them, {m['meant']} of them really meant."
           + (f" {c['missing']} cases have no kept reply and {c['stale']} were asked with older wording: run `eval.py run` for them." if c["missing"] or c["stale"] else "")]
    row = (lambda *cells: "| " + " | ".join(str(x) for x in cells) + " |") if md else (lambda *cells: "  " + "".join(str(x).ljust(13) for x in cells))
    out += ["", "Is a name counted rightly? (name match, then Jev, then the cut-off)", ""]
    out += [row("Cut-off", "Counted right", "Counted wrong", "Missed", "Precision", "Recall")] + ([row(*["-"] * 6)] if md else [])
    base = m["name_match_only"]
    out.append(row("no grader", base["right"], base["wrong"], base["missed"], pct(base["precision"]), pct(base["recall"])))
    for t in m["table"]:
        if round(t["cut"] * 20) % 2 == 0:       # every 0.10 keeps the table short; the lowest passing cut-off is named below
            out.append(row(f"{t['cut']:.2f}" + (" (now)" if t["cut"] == m["cut"] else ""), t["right"], t["wrong"], t["missed"], pct(t["precision"]), pct(t["recall"])))
    out += ["", (f"The lowest cut-off where at least {pct(c['target'])} of counted names are right: {m['lowest']:.2f}." if m["lowest"] is not None
                 else f"No cut-off reaches {pct(c['target'])} precision on these cases."),
            f"{m['unsure']} of {m['scored']} scores fall in the unsure band ({engines.UNSURE[0]:.2f} to {m['cut']:.2f}). "
            f"Names that were meant and that the name match never found (another spelling), which no cut-off can win back: {m['missed_by_name_match']}."]
    out += ["", "Does a score mean what it says? (of the names scored in each range, how many were really meant)", ""]
    out += [row("Score", "Names", "Really meant")] + ([row("-", "-", "-")] if md else [])
    out += [row(f"{b['from']:.1f} to {b['to']:.1f}", b["names"], f"{b['meant']} ({pct(b['meant'] / b['names']) if b['names'] else 'n/a'})") for b in m["calibration"]]
    out += ["", f"By kind of case, at {m['cut']:.2f}:", ""] + [row("Kind", "Precision", "Recall")] + ([row("-", "-", "-")] if md else [])
    out += [row(k, pct(t["precision"]), pct(t["recall"])) for k, t in m["by_kind"].items()]
    if f["lines"]:
        out += ["", f"Which fact is wrong? {f['lines']} lines of facts in the cases, {f['contradicted']} of them contradicted by the answer.", ""]
        out += [row("Cut-off", "Flagged right", "Flagged wrong", "Missed", "Precision", "Recall")] + ([row(*["-"] * 6)] if md else [])
        for t in f["table"]:
            if round(t["cut"] * 20) % 2 == 0:
                out.append(row(f"{t['cut']:.2f}" + (" (now)" if t["cut"] == f["cut"] else ""), t["right"], t["wrong"], t["missed"], pct(t["precision"]), pct(t["recall"])))
        w = f["whole_file"]
        out += ["", (f"The lowest cut-off where at least {pct(c['target'])} of flagged lines are right: {f['lowest']:.2f}." if f["lowest"] is not None
                     else f"No cut-off reaches {pct(c['target'])} precision on these lines.") + f" {f['unsure']} line scores fall in the unsure band."]
        if w["at_cut"]:
            out.append(f"The one question about the whole facts file, at {f['cut']:.2f}: precision {pct(w['at_cut']['precision'])}, recall {pct(w['at_cut']['recall'])} "
                       f"over {w['cases']} answers, {w['unsure']} of them unsure.")
    if r["cases"]:
        out += ["", f"Recommended: right in {r['right']} of {r['cases']} cases."
                + (f" With the names asked in the opposite order, the pick changed in {r['flipped']} of {r['reversed']}." if r["reversed"] else "")]
    if not md and m["disagreements"]:
        out += ["", f"Where the count and the label disagree, at {m['cut']:.2f}:"]
        out += [f"  {d['id']}  {d['brand']}: scored {d['p'] if d['p'] is not None else 'not matched' if not d['matched'] else 'no score'}, "
                f"{'counted' if d['counted'] else 'not counted'}, labelled {'meant' if d['truth'] else 'not meant'}. {d['note']}" for d in m["disagreements"]]
    if not md and f["lines"] and f["disagreements"]:
        out += ["", f"Fact lines where the flag and the label disagree, at {f['cut']:.2f}:"]
        out += [f"  {d['id']}  line {d['line']}: scored {d['p']}, labelled {'contradicted' if d['truth'] else 'not contradicted'}." for d in f["disagreements"]]
    return "\n".join(out)


def check(c, floor):
    """The numbers that fell below their floor -> a list of sentences, empty when all hold."""
    bad = []
    if c["missing"] or c["stale"]:
        bad.append(f"{c['missing']} cases have no kept reply and {c['stale']} were asked with wording that has since changed. Run `python3 scripts/eval.py run` "
                   "on the set and commit the replies, so the report card measures the questions as they are asked today.")
    for part, key in (("mention", "at_cut"), ("facts", "at_cut")):
        want, got = floor.get(part) or {}, (c[part].get(key) or {})
        for name in ("precision", "recall"):
            if name in want and (got.get(name) is None or got[name] + 1e-9 < want[name]):
                bad.append(f"{part} {name} is {pct(got.get(name))}, below its floor of {pct(want[name])}.")
    return bad


def main(argv=None):
    p = argparse.ArgumentParser(description="The grader's report card. See evals/README.md.")
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="ask Jev about each case and keep the replies (costs money, asks first)")
    r.add_argument("sets", nargs="+")
    r.add_argument("--yes", action="store_true", help="do not ask before spending")
    r.add_argument("--limit", type=int, help="ask at most this many cases")
    r.add_argument("--reverse", action="store_true", help="also ask each case with the names in the opposite order, to test the pick for order bias")
    s = sub.add_parser("score", help="print the report card from the kept replies (free, offline)")
    s.add_argument("sets", nargs="+")
    s.add_argument("--target", type=float, default=TARGET, help="the precision a cut-off must reach (default 0.95)")
    s.add_argument("--md", action="store_true", help="print the tables as Markdown")
    s.add_argument("--json", action="store_true", help="print everything as JSON")
    s.add_argument("--check", metavar="FLOOR.json", help="exit 1 when precision or recall is below the floor in this file, or a reply is missing or stale")
    args = p.parse_args(argv)
    args.sets = [s for s in args.sets if not s.endswith(".replies.jsonl")]      # so a wildcard such as evals/*.jsonl names the sets, not their kept replies
    if args.cmd == "run":
        config.load_env(".")
        return run(args.sets, args.yes, args.limit, args.reverse)
    c = card(args.sets, args.target)
    print(json.dumps(c, indent=1) if args.json else text(c, args.md))
    if args.check:
        bad = check(c, json.loads(Path(args.check).read_text(encoding="utf-8")))
        for line in bad:
            print("FAIL: " + line, file=sys.stderr)
        return 1 if bad else 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
