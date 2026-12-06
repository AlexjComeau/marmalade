"""HQ: the agency's own dashboard, one page across every client, for the owner on a Monday and as data for the agent.

It reads what each client folder already holds (nothing is scanned or paid for), adds what agency.toml knows (owner,
status, retainer, renewal) and ranks the clients that need attention, each with the plain rule that put it there.
`hq.html` is for people; `hq.json` carries the same numbers for the agency's agent.
"""
import datetime
import html
import json
import os
from pathlib import Path

from .. import config, metrics, overview, report
from . import workspace

e = html.escape
HTML, JSON = "hq.html", "hq.json"
STALE_DAYS, RENEW_DAYS, SHIPPED_DAYS = 14, 45, 30
# How much each reason weighs when the attention list is ranked: a broken folder and alerts first, quiet things last
WEIGHT = {"error": 9, "alert": 3, "drop": 3, "renewal": 3, "no_shipped": 2, "stale": 2, "cap": 1, "no_scan": 1}


def _work(conn, today):
    """Open actions, and actions shipped or proven to work in the last 30 days."""
    cutoff = (today - datetime.timedelta(days=SHIPPED_DAYS)).isoformat()
    open_n = conn.execute("select count(*) from actions where status in ('open', 'doing')").fetchone()[0]
    shipped = conn.execute("select count(*) from actions where status in ('shipped', 'worked') and coalesce(updated, created, '') >= ?", (cutoff,)).fetchone()[0]
    return open_n, shipped


def reasons(r, agency, today):
    """Why a client needs a look this week -> [{"kind", "text"}], each a rule a person can check."""
    out = []
    add = lambda kind, text: out.append({"kind": kind, "text": text})
    if r.get("error"):
        add("error", f"Its folder cannot be read: {r['error']}")
        return out
    if not r.get("answers"):
        add("no_scan", "No answers yet: it needs its first scan")
    else:
        if r.get("last_scan"):
            age = (today - datetime.date.fromisoformat(r["last_scan"])).days
            if age > STALE_DAYS:
                add("stale", f"Last scan {age} days ago")
        dropped = r.get("change") is not None and r["change"] < 0 and not r.get("quiet")
        if dropped:
            add("drop", f"Visibility down {abs(r['change']) * 100:.0f} points since the last scan, more than chance")
        alerts = [a for a in r.get("alerts") or [] if not (dropped and a.startswith("Visibility fell"))]   # said once, above
        lost = [a for a in alerts if a.startswith("Lost ")]
        if len(lost) > 1:                       # one line for the lot: the client report lists each question
            add("alert", f"Lost {len(lost)} questions on 3 or more engines each since the last scan")
        for a in alerts:
            if len(lost) <= 1 or a not in lost:
                add("alert", a.rstrip("."))         # each reason is a line, not a sentence
        if r.get("status") == "active" and r.get("open_actions") and not r.get("shipped_30d"):
            add("no_shipped", f"Nothing shipped in {SHIPPED_DAYS} days, with {r['open_actions']} actions open")
    if r.get("renews"):
        days = (datetime.date.fromisoformat(r["renews"]) - today).days
        if 0 <= days <= RENEW_DAYS and (r.get("change") is None or r.get("quiet") or r["change"] <= 0):
            add("renewal", f"Renews in {days} days and visibility has not risen since the last scan")
    if r.get("spent", 0) >= agency.per_client_cap > 0:
        add("cap", f"Has spent its monthly cap: ${r['spent']:.2f} of ${agency.per_client_cap:.2f}")
    return out


def collect(agency, days=30, today=None):
    """Everything HQ shows -> a dict that is also hq.json."""
    today = today or datetime.date.today()
    rows = {Path(r["path"]).resolve(): r for r in overview.collect([c.path for c in agency.clients], days)} if agency.clients else {}
    clients = []
    for c in agency.clients:
        r = dict(rows.get(c.path.resolve()) or {"error": "not found"})
        r.update(name=c.name, folder=c.folder, owner=c.owner, status=c.status, retainer=c.retainer,
                 renews=c.renews.isoformat() if c.renews else None, spent=0.0, open_actions=0, shipped_30d=0)
        if not r.get("error") and (c.path / config.DB).exists():
            conn = config.db(c.path)
            try:
                r["spent"] = round(workspace.spend_this_month(conn, today), 4)
                r["open_actions"], r["shipped_30d"] = _work(conn, today)
            finally:
                conn.close()
        rep = c.path / "marmalade-report.html"
        r["report_link"] = Path(os.path.relpath(rep, agency.root)).as_posix() if rep.exists() else ""     # a link, so / on Windows too
        r["reasons"] = reasons(r, agency, today) if c.status == "active" else []
        r["weight"] = sum(WEIGHT[x["kind"]] for x in r["reasons"])
        clients.append(r)
    active = [r for r in clients if r["status"] == "active"]
    revenue = sum(r["retainer"] for r in active)
    spend = sum(r["spent"] for r in clients)
    attention = sorted((r for r in active if r["reasons"]), key=lambda r: (-r["weight"], r["name"]))
    return {"agency": {"name": agency.name, "contact": agency.contact, "whitelabel": agency.whitelabel},
            "as_of": today.isoformat(), "days": days,
            "totals": {"clients": len(clients), "active": len(active), "revenue_month": revenue, "spend_month": round(spend, 4),
                       "margin_month": round(revenue - spend, 2), "monthly_cap": agency.monthly_cap, "cap_left": round(max(0.0, agency.monthly_cap - spend), 4),
                       "need_attention": len(attention)},
            "attention": [{"name": r["name"], "folder": r["folder"], "owner": r["owner"], "reasons": [x["text"] for x in r["reasons"]]} for r in attention],
            "clients": sorted(clients, key=lambda r: (r["status"] != "active", -r["weight"], r["name"])),
            "pitches": pitches(agency)}


def pitches(agency):
    """The prospect snapshots in pitches/, newest first."""
    out = []
    folder = agency.root / workspace.PITCHES
    for p in sorted(folder.glob("*/snapshot.json")) if folder.is_dir() else []:
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        d["link"] = Path(os.path.relpath(p.with_name("snapshot.html"), agency.root)).as_posix()
        out.append(d)
    return sorted(out, key=lambda d: d.get("day") or "", reverse=True)


def summary(d):
    """A few lines for the terminal."""
    t = d["totals"]
    lines = [f"{d['agency']['name']}: {t['active']} active of {t['clients']} clients, ${t['spend_month']:.2f} spent this month of a ${t['monthly_cap']:.2f} cap."]
    if d["attention"]:
        lines.append(f"{t['need_attention']} need attention:")
        lines += [f"  {a['name']}: {a['reasons'][0]}" + (f" (+{len(a['reasons']) - 1} more)" if len(a["reasons"]) > 1 else "") for a in d["attention"][:8]]
    else:
        lines.append("No client needs attention this week.")
    return "\n".join(lines)


def _money(v):
    return f"{v:,.0f}" if v else "-"


EXTRA_CSS = """
.hq-top{display:flex;align-items:center;justify-content:space-between;gap:16px;flex-wrap:wrap;margin:0 0 6px}
.hq-top img{max-height:40px;max-width:220px}.hq-name{font-size:22px;font-weight:700}
.reasons{margin:4px 0 0;padding-left:18px}.reasons li{margin:2px 0}
.who{font-weight:600}.att{border-left:3px solid var(--accent);padding-left:12px;margin:12px 0}
"""


def render(d, agency):
    """HQ as one HTML page -> str, in the report's own style, carrying the agency's name and logo."""
    t, pct = d["totals"], report.pct
    logo = workspace.logo_uri(agency)
    day = datetime.date.fromisoformat(d["as_of"])
    h = [f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
         f'<title>{e(agency.name)} HQ</title><style>{report.CSS}{EXTRA_CSS}{report._accent({'colour': agency.colour})}</style></head><body><main>',
         '<div class="hq-top">' + (f'<img src="{logo}" alt="{e(agency.name)}">' if logo else f'<span class="hq-name">{e(agency.name)}</span>') + "</div>",
         f'<h1>HQ</h1><p class="sub">Every client, the last {d["days"]} days, as of {day.day} {day:%B %Y}. Spend and revenue are for this calendar month.</p>',
         '<div class="tiles">'
         f'<div class="tile"><div class="k">Active clients</div><div class="v">{t["active"]}</div><div class="d">of {t["clients"]}</div></div>'
         f'<div class="tile"><div class="k">Revenue a month</div><div class="v">{_money(t["revenue_month"])}</div><div class="d">retainers in agency.toml</div></div>'
         f'<div class="tile"><div class="k">API spend this month</div><div class="v">${t["spend_month"]:.2f}</div><div class="d">of a ${t["monthly_cap"]:.2f} cap</div></div>'
         f'<div class="tile"><div class="k">Need attention</div><div class="v">{t["need_attention"]}</div><div class="d">this week</div></div></div>']
    h.append("<h2>Needs attention this week</h2>")
    if d["attention"]:
        for a in d["attention"]:
            owner = f' <span class="chip">{e(a["owner"])}</span>' if a["owner"] else ""
            h.append(f'<div class="att"><span class="who">{e(a["name"])}</span>{owner}<ul class="reasons">' + "".join(f"<li>{e(x)}</li>" for x in a["reasons"]) + "</ul></div>")
    else:
        h.append('<p class="note">No client needs a look: no alerts, no real drops, work shipped everywhere, no flat renewal coming up.</p>')
    h.append('<p class="note">A client is listed for: no scan yet or none in 14 days; a drop bigger than chance; an alert from its report; '
             f'nothing shipped in {SHIPPED_DAYS} days with actions open; a renewal within {RENEW_DAYS} days with no rise; its monthly cap spent.</p>')
    h.append('<h2>Portfolio</h2><div class="card scroll"><table><tr><th>Client</th><th>Owner</th><th class="n">Visibility</th><th class="n">Since last scan</th>'
             '<th>Top rival</th><th class="n">Shipped, 30 days</th><th>Do next</th></tr>')
    for r in d["clients"]:
        name = e(r["name"])
        who = f'<a href="{e(r["report_link"])}">{name}</a>' if r.get("report_link") else name
        if r["status"] != "active":
            who += f' <span class="chip">{e(r["status"])}</span>'
        if r.get("error"):
            h.append(f'<tr><td class="wrap">{who}</td><td colspan="6" class="wrap">Could not read {e(r["folder"])}: {e(str(r["error"]))}</td></tr>')
            continue
        if r.get("visibility") is None:
            h.append(f'<tr><td class="wrap">{who}</td><td>{e(r["owner"]) or "-"}</td><td colspan="5" class="note">No scan yet.</td></tr>')
            continue
        band = f' <span class="d">&plusmn;{r["margin"] * 100:.0f}</span>' if r.get("margin") else ""
        move = "-" if r.get("change") is None else (f'{r["change"] * 100:+.0f} pts' + (' <span class="d">within chance</span>' if r["quiet"] else ""))
        cls = ' class="n"' if r.get("change") is None or r["quiet"] else (' class="n good"' if r["change"] > 0 else ' class="n bad"')
        lead = f'{e(r["leader"])} <span class="d">{pct(r["leader_visibility"])}</span>' if r.get("leader") else '<span class="note">none tracked</span>'
        nxt = e(r["next"]) if r.get("next") else '<span class="note">nothing open</span>'
        h.append(f'<tr><td class="wrap">{who}</td><td>{e(r["owner"]) or "-"}</td><td class="n">{pct(r["visibility"])}{band}</td><td{cls}>{move}</td>'
                 f'<td class="wrap">{lead}</td><td class="n">{r["shipped_30d"]}</td><td class="wrap">{nxt}</td></tr>')
    h.append("</table></div>")
    h.append('<h2>Economics</h2><div class="card scroll"><table><tr><th>Client</th><th class="n">Retainer a month</th><th class="n">API spend this month</th>'
             '<th class="n">Margin this month</th><th>Renews</th></tr>')
    for r in d["clients"]:
        if r["status"] != "active":
            continue
        renews = e(metrics.date_text(r["renews"])) if r.get("renews") else "-"
        h.append(f'<tr><td>{e(r["name"])}</td><td class="n">{_money(r["retainer"])}</td><td class="n">${r["spent"]:.2f}</td>'
                 f'<td class="n">{_money(r["retainer"] - r["spent"]) if r["retainer"] else "-"}</td><td>{renews}</td></tr>')
    h.append(f'<tr><td><b>All active clients</b></td><td class="n"><b>{_money(t["revenue_month"])}</b></td><td class="n"><b>${t["spend_month"]:.2f}</b></td>'
             f'<td class="n"><b>{_money(t["margin_month"]) if t["revenue_month"] else "-"}</b></td><td></td></tr></table></div>')
    h.append('<p class="note">Retainers and renewal dates come from agency.toml and never leave this machine. API spend is what each client\'s answers were billed '
             'this month, as stored with each answer.</p>')
    h.append("<h2>Pitches</h2>")
    if d["pitches"]:
        h.append('<div class="card scroll"><table><tr><th>Prospect</th><th>Date</th><th class="n">Named in</th><th>AI names most</th></tr>')
        for p in d["pitches"]:
            named = f'{p["named"]} of {p["answers"]}' if p.get("answers") else "-"
            h.append(f'<tr><td><a href="{e(p["link"])}">{e(p.get("name") or p.get("domain", ""))}</a></td><td>{e(metrics.date_text(p["day"])) if p.get("day") else "-"}</td>'
                     f'<td class="n">{named}</td><td>{e(p.get("leader") or "-")}</td></tr>')
        h.append("</table></div>")
    else:
        h.append('<p class="note">No pitches yet. <code>marmalade agency pitch prospect.com</code> makes a one-page snapshot for a sales call.</p>')
    h.append('<footer>Built from each client\'s stored answers: nothing was scanned or paid for to make this page. '
             f'The same numbers are in {JSON} for your agent. Agency Mode, by <a href="{report.REPO}">Marmalade</a>.</footer></main></body></html>')
    return "".join(h)


def write(agency, data=None):
    """Write hq.html and hq.json in the workspace -> the HTML's path."""
    data = data or collect(agency)
    root = Path(agency.root)
    config.write_private(root / JSON, json.dumps(data, indent=1, default=str))
    path = root / HTML
    config.write_private(path, render(data, agency))
    return path
