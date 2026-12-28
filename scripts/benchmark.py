"""Write marmalade/benchmark.json from the CSVs of `marmalade audit --batch`: counts only, never a site's name.

    python3 scripts/benchmark.py --sites companies.json --into DIR      # the list: DIR/sites.txt and DIR/industry.csv
    python3 scripts/benchmark.py scores-a.csv scores-b.csv --industry industry.csv --listed 4375 \\
        --source "..." --made 2026-12-27 --out marmalade/benchmark.json --describe

`--describe` prints the figures of docs/benchmark.md, ready to paste between its two "figures" comments. That page says
what the numbers mean. The data file is sorted and holds no time of day, so the same input gives the same bytes."""
import argparse
import calendar
import csv
import datetime
import json
import math
import random
import sys
import urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import marmalade  # noqa: E402
from marmalade import benchmark, ready  # noqa: E402

INDUSTRY_MIN = 100          # an industry with fewer scored sites than this says too little to keep
# a company whose only address is on one of these, or on a subdomain of one, has no site of its own to score
NOT_OWN = ("angel.co", "apple.com", "bit.ly", "calendly.com", "carrd.co", "crunchbase.com", "discord.com", "discord.gg", "facebook.com",
           "github.com", "github.io", "google.com", "herokuapp.com", "instagram.com", "linkedin.com", "linktr.ee", "medium.com",
           "netlify.app", "notion.site", "notion.so", "producthunt.com", "substack.com", "t.me", "tiktok.com", "twitter.com",
           "typeform.com", "vercel.app", "webflow.io", "wellfound.com", "x.com", "ycombinator.com", "youtube.com")


def sites(companies):
    """The companies of the yc-oss directory copy -> [(site, industry)]: Active or Public, with a site of its own, each
    host once. Shuffled with a fixed seed, so a run that is only part done holds every kind of company."""
    out, seen = [], set()
    for c in companies:
        raw = (c.get("website") or "").strip()
        if c.get("status") not in ("Active", "Public") or not raw:
            continue
        try:
            host = (urllib.parse.urlsplit(raw if "://" in raw else "https://" + raw).hostname or "").lower().removeprefix("www.")
        except ValueError:
            continue
        if "." not in host or not host.isascii() or any(host == h or host.endswith("." + h) for h in NOT_OWN) or host in seen:
            continue
        seen.add(host)
        out.append((host, c.get("industry") or "Unspecified"))
    random.Random(22).shuffle(out)
    return out


def write_sites(companies, folder):
    found = sites(json.loads(Path(companies).read_text(encoding="utf-8")))
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "sites.txt").write_text("".join(f"{h}\n" for h, _ in found), encoding="utf-8", newline="\n")
    with open(folder / "industry.csv", "w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows([("site", "industry"), *found])
    print(f"Wrote {folder / 'sites.txt'} and {folder / 'industry.csv'}: {len(found)} sites.")


def read(paths):
    """The rows of the batch CSVs, one per site (a scored row beats an unscored one) -> (rows, how many were cut short).
    Two different results for one site stop it: which one counted would hang on the order the files were named in."""
    rows, short, twice = {}, 0, set()
    judged = ["score", "capped_by", *ready.CHECKS]
    for path in paths:
        with open(path, newline="", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            if reader.fieldnames != ready.COLUMNS:
                raise SystemExit(f"{path}: its columns are not the ones `marmalade audit --batch` writes today.")
            for r in reader:
                if None in r.values() or None in r:     # a line cut off while the run was writing it
                    short += 1
                elif r["site"]:
                    old = rows.get(r["site"])
                    if old and old["score"] and r["score"] and any(old[k] != r[k] for k in judged):
                        twice.add(r["site"])
                    if not old or r["score"]:
                        rows[r["site"]] = r
    if twice:
        raise SystemExit(f"Sites with two different results in these CSVs: {len(twice)}. Give the CSVs of one run only.")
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
    groups, named = {}, list(industry.values())
    for r in scored:
        if industry.get(r["site"]):
            groups.setdefault(industry[r["site"]], []).append(r)
    return {"version": benchmark.FORMAT, "made": made, "scored_with": scored_with, "source": source, "listed": listed,
            "scored": len(scored), "weights": benchmark.weights_hash(), "scores": count(scored), "checks": checks,
            "industries": {name: {"listed": named.count(name), "sites": len(g), "scores": count(g)}
                           for name, g in groups.items() if len(g) >= INDUSTRY_MIN}}


def write(data, path):
    """One line per entry, keys sorted, so a new file diffs line by line."""
    one = lambda v: json.dumps(v, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    block = lambda d: "{\n" + ",\n".join(f"  {one(k)}:{one(v)}" for k, v in sorted(d.items())) + "\n }" if d else "{}"
    body = ",\n".join(f" {one(k)}:{block(v) if k in ('checks', 'industries') else one(v)}" for k, v in sorted(data.items()))
    Path(path).write_text("{\n" + body + "\n}\n", encoding="utf-8", newline="\n")


def at(scores, part):
    """The lowest score that at least `part` of the sites are at or below: 0 gives the lowest, 1 the highest."""
    need, run = max(1, math.ceil(sum(scores) * part)), 0
    for score, n in enumerate(scores):
        run += n
        if run >= need:
            return score
    return 100


def describe(data):
    """Every figure docs/benchmark.md states, as the Markdown that goes between its two "figures" comments."""
    made = datetime.date.fromisoformat(data["made"])

    def line(name, listed, scored, scores):
        left = [f"{listed:,}", f"{scored:,}", f"{listed - scored:,}", f"{(listed - scored) / listed * 100:.1f}%"] if listed else ["-", f"{scored:,}", "-", "-"]
        return "| " + " | ".join([name, *left, *(str(at(scores, p)) for p in (0, 0.25, 0.5, 0.75, 1))]) + " |"
    groups = sorted(data["industries"].items(), key=lambda x: (-x[1]["sites"], x[0]))
    return "\n".join([
        f"Scored with Marmalade {data['scored_with']} on {made.day} {calendar.month_name[made.month]} {made.year}.", "",
        "| Sites | Listed | Scored | Not scored | Share not scored | Lowest | 1 in 4 | Middle | 3 in 4 | Highest |",
        "|---|---|---|---|---|---|---|---|---|---|",
        line("All", data["listed"], data["scored"], data["scores"]),
        *(line(name, g.get("listed"), g["sites"], g["scores"]) for name, g in groups)])


def main(argv=None):
    p = argparse.ArgumentParser(description="Write the benchmark data file from batch audit CSVs.")
    p.add_argument("csv", nargs="*", help="CSVs written by `marmalade audit --batch`")
    p.add_argument("--industry", help="a CSV with the columns site and industry")
    p.add_argument("--listed", type=int, help="how many sites were on the list, scored or not")
    p.add_argument("--source", help="one sentence saying where the list came from")
    p.add_argument("--made", type=datetime.date.fromisoformat, help="the day the sites were scored, YYYY-MM-DD")
    p.add_argument("--scored-with", default=marmalade.__version__, help="the marmalade version that ran the audits (default: this one)")
    p.add_argument("--out", help="the data file to write")
    p.add_argument("--describe", action="store_true", help="print the figures of docs/benchmark.md")
    p.add_argument("--sites", metavar="FILE", help="make the list of sites from the yc-oss directory copy instead")
    p.add_argument("--into", metavar="DIR", help="where --sites writes sites.txt and industry.csv")
    args = p.parse_args(argv)
    if args.sites:
        if not args.into:
            p.error("--sites needs --into DIR")
        write_sites(args.sites, args.into)
        return 0
    needed = (("CSV files", args.csv), ("--industry", args.industry), ("--listed", args.listed), ("--source", args.source),
              ("--made", args.made), ("--out or --describe", args.out or args.describe))
    missing = [name for name, value in needed if not value]
    if missing:
        p.error(f"give {', '.join(missing)}")
    rows, short = read(args.csv)
    with open(args.industry, newline="", encoding="utf-8-sig") as f:
        industry = {r["site"]: r["industry"] for r in csv.DictReader(f)}
    data = build(rows, industry, args.listed, args.source, args.made.isoformat(), args.scored_with)
    if args.out:
        write(data, args.out)
        print(f"Wrote {args.out}: {data['scored']} scored of {data['listed']} listed, {len(data['industries'])} industries, "
              f"{len(rows) - data['scored']} rows without a score, {data['listed'] - len(rows)} listed sites with no row"
              + (f", {short} cut-off lines skipped" if short else "") + ".")
    if args.describe:
        print(("\n" if args.out else "") + describe(data))
    return 0


if __name__ == "__main__":
    sys.exit(main())
