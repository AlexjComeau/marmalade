"""Write marmalade/benchmark.json from the CSVs of `marmalade audit --batch`: counts only, never a site's name.

    python3 scripts/benchmark.py scores-a.csv scores-b.csv --industry industry.csv --listed 4375 \\
        --source "..." --made 2026-12-27 --out marmalade/benchmark.json

docs/benchmark.md says what the numbers mean. The file is sorted and holds no time of day, so the same input gives the
same bytes."""
import argparse
import csv
import datetime
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import marmalade  # noqa: E402
from marmalade import benchmark, ready  # noqa: E402

INDUSTRY_MIN = 100          # an industry with fewer scored sites than this says too little to keep


def read(paths):
    """The rows of the batch CSVs, one per site (a scored row beats an unscored one) -> (rows, how many were cut short)."""
    rows, short = {}, 0
    for path in paths:
        with open(path, newline="", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            if reader.fieldnames != ready.COLUMNS:
                raise SystemExit(f"{path}: its columns are not the ones `marmalade audit --batch` writes today.")
            for r in reader:
                if None in r.values() or None in r:     # a line cut off while the run was writing it
                    short += 1
                elif r["site"] and (r["site"] not in rows or r["score"]):
                    rows[r["site"]] = r
    return list(rows.values()), short


def check_weights(r):
    """Stop when a row's score does not follow from its own passes and fails: it was scored with other weights."""
    results = {k: (r[k] == "pass", "") for k in ready.CHECKS if r[k] in ("pass", "fix")}
    got = int(r["score"])
    if r["capped_by"]:      # a cap on the home page depends on words the CSV does not keep, so hold the row to the cap's limit
        limits = {limit for k, limit, *_ in ready.CAPS + ready.HOME_CAPS if k == r["capped_by"]}
        fits = got in limits
    else:
        s = ready.score(results)
        fits = bool(s) and s["score"] == got
    if not fits:
        raise SystemExit(f"A row scored {got} does not follow from its checks under today's weights. Score the sites again with this version.")


def count(rows):
    """101 counts, index = score."""
    out = [0] * 101
    for r in rows:
        out[int(r["score"])] += 1
    return out


def build(rows, industry, listed, source, made, scored_with):
    """The rows -> the data file's contents."""
    scored = [r for r in rows if r["score"]]
    if not scored:
        raise SystemExit("No row has a score.")
    if listed < len(rows):
        raise SystemExit(f"--listed {listed} is fewer than the {len(rows)} sites in the CSVs.")
    for r in scored:
        if not r["score"].isdigit() or int(r["score"]) > 100:
            raise SystemExit(f"A score of {r['score']!r} is not a number from 0 to 100.")
        check_weights(r)
    checks = {}
    for k in ready.CHECKS:
        judged = [r[k] for r in scored if r[k] in ("pass", "fix")]
        if judged:
            checks[k] = {"pass": judged.count("pass"), "fail": judged.count("fix")}
    groups = {}
    for r in scored:
        if industry.get(r["site"]):
            groups.setdefault(industry[r["site"]], []).append(r)
    return {"version": benchmark.FORMAT, "made": made, "scored_with": scored_with, "source": source, "listed": listed,
            "scored": len(scored), "weights": benchmark.weights_hash(), "scores": count(scored), "checks": checks,
            "industries": {name: {"sites": len(g), "scores": count(g)} for name, g in groups.items() if len(g) >= INDUSTRY_MIN}}


def write(data, path):
    """One line per entry, keys sorted, so a new file diffs line by line."""
    one = lambda v: json.dumps(v, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    block = lambda d: "{\n" + ",\n".join(f"  {one(k)}:{one(v)}" for k, v in sorted(d.items())) + "\n }" if d else "{}"
    body = ",\n".join(f" {one(k)}:{block(v) if k in ('checks', 'industries') else one(v)}" for k, v in sorted(data.items()))
    Path(path).write_text("{\n" + body + "\n}\n", encoding="utf-8", newline="\n")


def main(argv=None):
    p = argparse.ArgumentParser(description="Write the benchmark data file from batch audit CSVs.")
    p.add_argument("csv", nargs="+", help="CSVs written by `marmalade audit --batch`")
    p.add_argument("--industry", required=True, help="a CSV with the columns site and industry")
    p.add_argument("--listed", required=True, type=int, help="how many sites were on the list, scored or not")
    p.add_argument("--source", required=True, help="one sentence saying where the list came from")
    p.add_argument("--made", required=True, type=datetime.date.fromisoformat, help="the day the sites were scored, YYYY-MM-DD")
    p.add_argument("--scored-with", default=marmalade.__version__, help="the marmalade version that ran the audits (default: this one)")
    p.add_argument("--out", required=True)
    args = p.parse_args(argv)
    rows, short = read(args.csv)
    with open(args.industry, newline="", encoding="utf-8-sig") as f:
        industry = {r["site"]: r["industry"] for r in csv.DictReader(f)}
    data = build(rows, industry, args.listed, args.source, args.made.isoformat(), args.scored_with)
    write(data, args.out)
    print(f"Wrote {args.out}: {data['scored']} scored of {data['listed']} listed, {len(data['industries'])} industries, "
          f"{len(rows) - data['scored']} rows without a score, {data['listed'] - len(rows)} listed sites with no row"
          + (f", {short} cut-off lines skipped" if short else "") + ".")
    return 0


if __name__ == "__main__":
    sys.exit(main())
