"""Outreach: the sites AI answers cite, which brands those answers name, and where you are missing.

`targets` turns the report's cited pages into a list to work through: each third-party site with how many answers cite
it, how often those answers name you and the brand they name most, and the move that fits its kind (ask a review or
list site to include you, join a community thread, contact a docs or reference page's owner). `map_svg` draws the same
as a map: cited sites on the left, brands on the right, a line for each pairing as thick as the answers behind it.
Everything comes from stored answers: free.
"""
import csv
import html
from collections import Counter, defaultdict

from . import score

e = html.escape
MOVES = {"review": "Ask to be included in its list or review", "community": "Join the thread with a useful answer, and say who you are",
         "video": "Offer the creator a demo or a sample", "reference": "Ask the page's editor to add you, with a source",
         "docs": "Contact the page's owner about an integration or a mention", "other": "Ask the author to add or update your entry"}


def targets(m, limit=20):
    """Third-party sites the answers cite, by answers citing them -> [{"domain", "kind", "answers", "you", "you_share",
    "leader", "leader_count", "pages", "move", "target"}]. "target" is True where the answers citing the site name a
    rival more often than you: the sites to work on first."""
    me = m["brand"]
    by = defaultdict(lambda: {"answers": 0, "names": Counter(), "pages": [], "kinds": Counter()})
    for p in (m.get("sources") or {}).get("pages") or []:
        if p["kind"] in ("own", "competitor"):
            continue
        d = score.domain(p["url"])
        s = by[d]
        s["answers"] += p["answers"]
        s["names"].update(p.get("names") or {})
        s["pages"].append(p["url"])
        s["kinds"][p["kind"]] += p["answers"]
    out = []
    for d, s in by.items():
        rivals = [(n, k) for n, k in s["names"].most_common() if n != me]
        you = s["names"].get(me, 0)
        lead = rivals[0] if rivals else (None, 0)
        kind = s["kinds"].most_common(1)[0][0]
        out.append({"domain": d, "kind": kind, "answers": s["answers"], "you": you, "you_share": you / s["answers"] if s["answers"] else 0.0,
                    "leader": lead[0], "leader_count": lead[1], "pages": s["pages"], "move": MOVES.get(kind, MOVES["other"]),
                    "target": lead[1] > you})
    out.sort(key=lambda r: (not r["target"], -(r["leader_count"] - r["you"]), -r["answers"], r["domain"]))
    return out[:limit]


def map_svg(m, rows, top_brands=6, label=lambda s: s):
    """Cited sites left, brands right, lines as thick as the answers behind each pairing -> SVG, or "" with too little."""
    me = m["brand"]
    sites = rows[:10]                                    # in the list's order: the sites to work on first at the top
    brands = [b["brand"] for b in (m.get("board") or [])][:top_brands]
    if len(sites) < 2 or len(brands) < 2:
        return ""
    names = {}
    for p in (m.get("sources") or {}).get("pages") or []:
        d = score.domain(p["url"])
        names.setdefault(d, Counter()).update(p.get("names") or {})
    W, top, gap = 900, 24, 34
    H = top * 2 + gap * max(len(sites), len(brands))
    ly = lambda i, n: top + (H - 2 * top) * (i + 0.5) / n
    biggest = max([names.get(s["domain"], Counter()).get(b, 0) for s in sites for b in brands] + [1])
    lines, labels = [], []
    for i, s in enumerate(sites):
        y1 = ly(i, len(sites))
        for j, b in enumerate(brands):
            k = names.get(s["domain"], Counter()).get(b, 0)
            if not k:
                continue
            y2 = ly(j, len(brands))
            w = 1 + 9 * k / biggest
            colour = "var(--accent)" if b == me else "var(--axis)"
            lines.append(f'<path d="M300,{y1:.1f} C450,{y1:.1f} 450,{y2:.1f} 600,{y2:.1f}" fill="none" stroke="{colour}" stroke-width="{w:.1f}" '
                         f'stroke-opacity="{0.85 if b == me else 0.6}"><title>{e(label("{site} to {brand}: named in {n} citing answers").format(site=s["domain"], brand=b, n=k))}</title></path>')
        flag = ' style="fill:var(--bad)"' if s["target"] else ""
        labels.append(f'<text x="290" y="{y1 + 4:.1f}" text-anchor="end"{flag}>{e(s["domain"][:34])}</text>'
                      f'<circle cx="300" cy="{y1:.1f}" r="{3 + 5 * s["answers"] / max(x["answers"] for x in sites):.1f}" fill="var(--ink2)"/>')
    for j, b in enumerate(brands):
        y2 = ly(j, len(brands))
        mine = b == me
        labels.append(f'<circle cx="600" cy="{y2:.1f}" r="6" fill="{"var(--accent)" if mine else "var(--ink2)"}"/>'
                      f'<text x="612" y="{y2 + 4:.1f}"{" style=&quot;font-weight:650&quot;" if mine else ""}>{e(b)}</text>')
    return (f'<svg viewBox="0 0 {W} {H}" width="100%" style="min-width:640px" role="img" aria-label="{e(label("Cited sites and the brands their answers name"))}">'
            + "".join(lines) + "".join(labels) + "</svg>")


def text(rows, me):
    """The plain read-out of `targets`."""
    if not rows:
        return "No third-party site is cited yet. Run a scan, or look again after the next one."
    out = [f"Sites the answers cite, where to be named first ({sum(1 for r in rows if r['target'])} name a rival more often than {me}):"]
    for r in rows:
        who = f"{r['leader']} {r['leader_count']}, {me} {r['you']}" if r["leader"] else f"{me} {r['you']}"
        out.append(f"  {'*' if r['target'] else ' '} {r['domain']:<34} {r['answers']:>4} citations ({who})  {r['move']}")
    out.append("Citations: answers citing a page on the site (one answer citing two of its pages counts twice). In brackets, how often the answers citing it name each brand.")
    out.append("* a rival is named more often than you in the answers that cite it. `--csv FILE` writes the list for a spreadsheet.")
    return "\n".join(out)


def write_csv(rows, path):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["site", "kind", "citations", "naming_you", "named_most", "named_most_count", "work_first", "move", "pages", "owner", "status"])
        for r in rows:
            w.writerow([r["domain"], r["kind"], r["answers"], r["you"], r["leader"] or "", r["leader_count"], "yes" if r["target"] else "no",
                        r["move"], " ".join(r["pages"]), "", ""])
