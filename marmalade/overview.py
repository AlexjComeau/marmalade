"""One page across several projects: each client's visibility, how it moved, who leads it, its alerts and its next step.

An agency keeps one project folder per client. `marmalade overview` reads those folders (every subfolder of the current
one that holds marmalade.toml, or the folders you name) and writes marmalade-overview.html, sorted so the client that
needs attention first comes first. Nothing is scanned or paid for: it reads what each project already holds.
"""
import datetime
import html
import json
from pathlib import Path

from . import config, metrics, report, research

FILE = "marmalade-overview.html"
CSS = """
body{overflow-wrap:break-word}
@media (pointer:coarse){.brand{padding:9px 0;margin-bottom:13px}td a{display:inline-block;padding:10px 0}}
"""
e = html.escape


def projects(root="."):
    """The project folders under `root`: every direct subfolder with a marmalade.toml, sorted by name."""
    root = Path(root)
    return sorted(p for p in root.iterdir() if p.is_dir() and (p / config.CONFIG).exists()) if root.is_dir() else []


def collect(folders, days=30):
    """-> one row per project folder. A folder that cannot be read gets a row with "error" set, so the page still comes out."""
    rows = []
    for folder in folders:
        folder = Path(folder)
        row = {"folder": folder.name, "path": str(folder), "brand": folder.name, "domain": "", "title": "", "report_url": "", "report": "", "error": None,
               "answers": 0, "questions": 0, "engines": 0, "days": days, "visibility": None, "margin": None, "citation": None, "change": None, "quiet": False,
               "leader": None, "leader_visibility": None, "gap": None, "alerts": [], "last_scan": None, "next": None, "next_id": None}
        try:
            cfg = config.load(folder)
            row.update(brand=cfg.brand.name, domain=cfg.brand.domain, title=cfg.report_title, report_url=cfg.report_url,
                       report=str(folder / "marmalade-report.html") if (folder / "marmalade-report.html").exists() else "")
            conn = config.db(folder)
            try:
                row.update(_numbers(conn, cfg, days))
            finally:
                conn.close()
        except SystemExit as err:                     # config.load explains a broken marmalade.toml this way
            row["error"] = str(err).strip().splitlines()[0][:160]
        except Exception as err:  # noqa: BLE001  (one odd project must not stop the page for the others)
            row["error"] = f"{type(err).__name__}: {err}"[:160]
        rows.append(row)
    return sorted(rows, key=_attention)


def _numbers(conn, cfg, days):
    m = metrics.compute(conn, cfg, days)
    me, c = m["me"], m["changes"] or {}
    rivals = [b for b in m["board"] if not b.get("own")]
    leader = max(rivals, key=lambda b: b["visibility"], default=None)
    todo = next((a for a in research.plan(conn) if a.get("status") == "open"), None)
    change = (c["visibility"] - c["visibility_before"]) if c.get("visibility") is not None and c.get("visibility_before") is not None else None
    return {"answers": m["answers"], "questions": m["prompts_n"], "engines": m["engines_n"], "days": days,
            "visibility": me["visibility"] if m["answers"] else None, "margin": me.get("range") or me.get("margin"), "citation": me["citation"] if m["answers"] else None,
            "change": change, "quiet": bool(c.get("noise") is not None and change is not None and abs(change) <= c["noise"]),
            "leader": leader["brand"] if leader else None, "leader_visibility": leader["visibility"] if leader else None,
            "gap": (leader["visibility"] - me["visibility"]) if leader and m["answers"] else None,
            "alerts": list(m.get("alerts") or []), "alert_items": list(m.get("alert_items") or []), "last_scan": (m.get("last_scan") or {}).get("day"),
            "next": todo["title"] if todo else None, "next_id": todo["id"] if todo else None,
            "series": [round(row.get(cfg.brand.name) or 0, 4) for row in m["trend"]],          # visibility on each scan day, oldest first
            "series_days": [row["day"] for row in m["trend"]],
            "by_engine": {s["engine"]: round(s["named"] / s["answers"], 4) for s in m["engines"] if s.get("answers")}}


def _attention(r):
    """Sort key: broken folders first, then the most alerts, then the biggest drop, then the lowest visibility."""
    return (0 if r.get("error") else 1, -len(r.get("alerts") or []), r.get("change") if r.get("change") is not None else 0,
            r.get("visibility") if r.get("visibility") is not None else 2, r["folder"])


def headline(rows, days):
    """One sentence for the top of the page."""
    read = [r for r in rows if not r.get("error") and r.get("visibility") is not None]
    if not read:
        return f"{_n(len(rows), 'project')}, none with a scan yet."
    worry = [r for r in read if r["alerts"]]
    drops = [r for r in read if r.get("change") is not None and r["change"] < 0 and not r["quiet"]]
    best = max(read, key=lambda r: r["visibility"])
    parts = [f"{_n(len(read), 'client')} with answers in the last {days} days"]
    parts.append(f"{_n(len(worry), 'client')} need{'s' if len(worry) == 1 else ''} a look" if worry else "no alerts")
    if drops:
        parts.append(f"{_n(len(drops), 'real drop')} since the last scan")
    parts.append(f"{best['title'] or best['brand']} is named most often, in {report.pct(best['visibility'])} of its answers")
    return "; ".join(parts) + "."


def _n(n, word):
    return f"{n} {word}{'' if n == 1 else 's'}"


def render(rows, days=30, today=None):
    """The overview as one HTML page -> str, in the report's own style."""
    today = today or datetime.date.today()
    pct = report.pct
    h = [f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
         f'<title>Marmalade overview</title><style>{report.CSS}{CSS}</style></head><body><main>',
         f'<a class="brand" href="{report.REPO}">{report.LOGO}</a>',
         f'<h1>Every client on the AI shortlist</h1><p class="sub">{_n(len(rows), "project")}, the last {days} days, as of {e(f"{today.day} {today:%B %Y}" if hasattr(today, "strftime") else str(today))}.</p>',
         f'<p class="headline">{e(headline(rows, days))}</p>',
         '<p class="note">Visibility is the share of AI answers that name the client. Since the last scan is the move from the scan before, and "within the swing" means '
         'the move is smaller than chance with this many answers. The leader is the tracked competitor named most often, and the gap is how far ahead it is. '
         'The clients that need attention come first: alerts, then real drops, then the lowest visibility.</p>',
         '<div class="card scroll"><table><tr><th>Client</th><th class="n">Visibility</th><th class="n">Since last scan</th><th class="n">Cited</th><th>Leader</th><th>Alerts</th><th>Last scan</th><th>Do next</th></tr>']
    for r in rows:
        name = e(r["title"] or r["brand"])
        link = r.get("report_url") or (Path(r["report"]).resolve().as_uri() if r.get("report") else "")
        who = f'<a href="{e(link)}">{name}</a>' if link else name
        who += f'<div class="d">{e(r["folder"])}/</div>' if (r["title"] or r["brand"]) != r["folder"] else ""
        if r.get("error"):
            h.append(f'<tr><td class="wrap">{who}</td><td colspan="7" class="wrap">Could not read this project: {e(r["error"])}</td></tr>')
            continue
        if r.get("visibility") is None:
            h.append(f'<tr><td class="wrap">{who}</td><td colspan="7" class="note">No scan yet. Run <code>marmalade scan</code> in {e(r["folder"])}/.</td></tr>')
            continue
        band = f' <span class="d">&plusmn;{r["margin"] * 100:.0f}</span>' if r.get("margin") else ""
        move = "-" if r.get("change") is None else (f'{r["change"] * 100:+.0f} pts' + (' <span class="d">within the swing</span>' if r["quiet"] else ""))
        cls = "" if r.get("change") is None or r["quiet"] else (' class="n good"' if r["change"] > 0 else ' class="n bad"')
        lead = f'{e(r["leader"])} <span class="d">{pct(r["leader_visibility"])}, {r["gap"] * 100:+.0f} pts</span>' if r.get("leader") else '<span class="note">none tracked</span>'
        alerts = "".join(f'<div class="d">{e(a)}</div>' for a in r["alerts"][:3]) or '<span class="note">none</span>'
        nxt = e(r["next"]) + f' <span class="d">{e(r["next_id"])}</span>' if r.get("next") else '<span class="note">nothing open</span>'
        cell = cls or ' class="n"'
        h.append(f'<tr><td class="wrap">{who}</td><td class="n">{pct(r["visibility"])}{band}</td><td{cell}>{move}</td><td class="n">{pct(r["citation"])}</td>'
                 f'<td class="wrap">{lead}</td><td class="wrap">{alerts}</td><td class="n">{e(metrics.date_text(r["last_scan"])) if r.get("last_scan") else "-"}</td><td class="wrap">{nxt}</td></tr>')
    h.append('</table></div><p class="note">Each client\'s own report has the detail: open it from the name. '
             'Numbers come from each project folder as it is; nothing was scanned or paid for to make this page.</p>'
             f'<p class="note">Made by <a href="{report.REPO}">Marmalade</a>.</p></main></body></html>')
    return "".join(h)


def write(rows, out, days=30):
    """Write the page to `out`. Returns the path."""
    out = Path(out)
    out.write_text(render(rows, days), encoding="utf-8")
    return out


def as_json(rows):
    return json.dumps(rows, indent=1, default=str)
