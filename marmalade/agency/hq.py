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

from .. import config, engines, metrics, overview, report
from . import workspace

e = html.escape
HTML, JSON = "hq.html", "hq.json"
STALE_DAYS, RENEW_DAYS, SHIPPED_DAYS = 14, 45, 30
# How much each reason weighs when the attention list is ranked: a broken folder and alerts first, quiet things last
WEIGHT = {"error": 9, "alert": 3, "drop": 3, "renewal": 3, "no_shipped": 2, "stale": 2, "cap": 1, "no_scan": 1}
URGENT = {"error", "alert", "drop", "renewal"}     # reasons that can cost the client; the rest are to watch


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
        r["severity"] = severity(r["reasons"])
        clients.append(r)
    active = [r for r in clients if r["status"] == "active"]
    revenue = sum(r["retainer"] for r in active)
    spend = sum(r["spent"] for r in clients)
    attention = sorted((r for r in active if r["reasons"]), key=lambda r: (r["severity"] != "urgent", -r["weight"], r["name"]))
    read = sorted(r["visibility"] for r in active if r.get("visibility") is not None)
    median = (read[len(read) // 2] if len(read) % 2 else (read[len(read) // 2 - 1] + read[len(read) // 2]) / 2) if read else None
    moved = [r for r in active if r.get("change") is not None and not r.get("quiet")]
    return {"agency": {"name": agency.name, "contact": agency.contact, "whitelabel": agency.whitelabel},
            "as_of": today.isoformat(), "days": days,
            "totals": {"clients": len(clients), "active": len(active), "paused": sum(r["status"] == "paused" for r in clients),
                       "revenue_month": revenue, "spend_month": round(spend, 4), "margin_month": round(revenue - spend, 2),
                       "monthly_cap": agency.monthly_cap, "per_client_cap": agency.per_client_cap, "cap_left": round(max(0.0, agency.monthly_cap - spend), 4),
                       "need_attention": len(attention), "urgent": sum(r["severity"] == "urgent" for r in attention),
                       "watch": sum(r["severity"] == "watch" for r in attention), "median_visibility": round(median, 4) if median is not None else None,
                       "scanned": len(read), "moved_up": sum(r["change"] > 0 for r in moved), "moved_down": sum(r["change"] < 0 for r in moved)},
            "attention": [{"name": r["name"], "folder": r["folder"], "owner": r["owner"], "severity": r["severity"],
                           "reasons": [x["text"] for x in r["reasons"]], "next": r.get("next")} for r in attention],
            "clients": sorted(clients, key=lambda r: (r["status"] != "active", -r["weight"], r["name"])),
            "owners": owners(active),
            "renewals": renewals(active, today),
            "engines": [x for x in engines.ENGINES if any(x in (r.get("by_engine") or {}) for r in active)],
            "pitches": pitches(agency)}


def severity(found):
    """"urgent" when a reason can cost the client (a broken folder, a real drop, an alert, a flat renewal), "watch" for
    the rest (stale, nothing shipped, no scan, cap spent), None when there is no reason."""
    kinds = {x["kind"] for x in found}
    return "urgent" if kinds & URGENT else "watch" if kinds else None


def owners(active):
    """Each owner's book: clients, how many need attention, open actions and work shipped in 30 days."""
    out = {}
    for r in active:
        o = out.setdefault(r["owner"] or "-", {"owner": r["owner"] or "-", "clients": 0, "attention": 0, "open_actions": 0, "shipped_30d": 0})
        o["clients"] += 1
        o["attention"] += bool(r["reasons"])
        o["open_actions"] += r["open_actions"]
        o["shipped_30d"] += r["shipped_30d"]
    return sorted(out.values(), key=lambda o: (-o["attention"], -o["clients"], o["owner"]))


def renewals(active, today, within=90):
    """Renewals in the next `within` days, soonest first; at_risk when HQ flags it (45 days or less, no rise)."""
    out = []
    for r in active:
        if r.get("renews"):
            days = (datetime.date.fromisoformat(r["renews"]) - today).days
            if 0 <= days <= within:
                out.append({"name": r["name"], "renews": r["renews"], "days": days, "retainer": r["retainer"],
                            "at_risk": any(x["kind"] == "renewal" for x in r["reasons"])})
    return sorted(out, key=lambda x: x["days"])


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


MONO = 'ui-monospace,SFMono-Regular,Menlo,Consolas,monospace'
EXTRA_CSS = """
:root{--warn:#b45309;--warn-bg:#fef3c7;--ok:#15803d}
@media (prefers-color-scheme:dark){:root{--warn:#fbbf24;--warn-bg:rgba(251,191,36,.13);--ok:#4ade80}}
main.cc{max-width:1320px;padding:22px 20px 56px}
.cc-bar{display:flex;align-items:center;justify-content:space-between;gap:12px 20px;flex-wrap:wrap;padding:0 0 14px;margin:0 0 18px;border-bottom:1px solid var(--grid)}
.cc-id{display:flex;align-items:center;gap:12px;flex-wrap:wrap}.cc-id img{display:block;max-height:34px;max-width:200px}
.cc-name{font-size:18px;font-weight:700;letter-spacing:-.2px}
.cc-tag,.ph h2,.kpi .k,.sev,.cmd,.cc-meta{font-family:MONO}
.cc-tag{font-size:11px;font-weight:600;letter-spacing:.08em;text-transform:uppercase;color:var(--ink2);border:1px solid var(--grid);border-radius:6px;padding:5px 8px}
.cc-meta{font-size:11.5px;color:var(--muted);text-align:right;line-height:1.5}
.brief{font-size:19px;font-weight:600;letter-spacing:-.2px;line-height:1.4;margin:0 0 16px;max-width:980px}
.brief .u{color:var(--bad)}.brief .w{color:var(--warn)}
.kpis{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:12px;margin:0 0 16px}
.kpi{background:var(--surface);border:1px solid var(--grid);border-radius:12px;padding:13px 15px;box-shadow:var(--shadow)}
.kpi .k{font-size:10.5px;font-weight:600;letter-spacing:.08em;text-transform:uppercase;color:var(--muted)}
.kpi .v{font-size:30px;font-weight:700;letter-spacing:-.8px;line-height:1.1;margin:7px 0 3px}
.kpi .d{font-size:12.5px;color:var(--ink2)}.kpi .v small{font-size:14px;font-weight:600;color:var(--ink2);letter-spacing:0}
.meter{height:6px;border-radius:99px;background:var(--chip);overflow:hidden;margin:8px 0 6px}.meter i{display:block;height:100%;background:var(--accent);border-radius:99px}
.meter.over i{background:var(--bad)}
.cc-grid{display:grid;grid-template-columns:minmax(0,1.7fr) minmax(0,1fr);gap:16px;align-items:start}.cc-grid>div{min-width:0}
.panel{background:var(--surface);border:1px solid var(--grid);border-radius:14px;padding:14px 16px;margin:0 0 16px;box-shadow:var(--shadow)}
.ph{display:flex;align-items:baseline;justify-content:space-between;gap:10px;margin:0 0 10px}
.ph h2{margin:0;font-size:11.5px;font-weight:650;letter-spacing:.09em;text-transform:uppercase;color:var(--ink2)}.ph .c{font-size:12px;color:var(--muted)}
.sit{border:1px solid var(--grid);border-left:3px solid var(--warn);border-radius:10px;padding:10px 12px;margin:0 0 10px}.sit.urgent{border-left-color:var(--bad)}
.sit-h{display:flex;align-items:center;gap:8px;flex-wrap:wrap}.sit-h a,.sit-h b{font-weight:650;color:var(--ink);text-decoration:none}.sit-h a:hover{text-decoration:underline}
.sev{font-size:10px;font-weight:700;letter-spacing:.07em;text-transform:uppercase;padding:4px 7px;border-radius:5px;background:var(--warn-bg);color:var(--warn)}
.sev.urgent{background:var(--bad-bg);color:var(--bad)}
.sit ul{margin:7px 0 7px;padding-left:18px}.sit li{font-size:13.5px;margin:2px 0}
.sit-next{font-size:12.5px;color:var(--ink2);display:flex;gap:6px 10px;flex-wrap:wrap;align-items:center}
.cmd{font-size:11.5px;background:var(--chip);border:1px solid var(--grid);border-radius:6px;padding:2px 6px;color:var(--ink2);overflow-wrap:anywhere}
.rows{margin:0;padding:0;list-style:none}.rows li{display:flex;flex-wrap:wrap;justify-content:space-between;align-items:baseline;gap:2px 10px;font-size:13px;padding:7px 0;border-bottom:1px solid var(--grid)}
.rows li:last-child{border-bottom:0}.rows .meter{flex-basis:100%;height:4px;margin:5px 0 1px}.rows .rs{color:var(--muted);font-size:12px}
.days{font-family:MONO;font-size:11.5px;font-weight:600;padding:2px 7px;border-radius:5px;background:var(--chip);color:var(--ink2)}.days.risk{background:var(--bad-bg);color:var(--bad)}
.dot{display:inline-block;width:8px;height:8px;border-radius:50%;margin-right:7px;vertical-align:1px;background:var(--ok)}.dot.urgent{background:var(--bad)}.dot.watch{background:var(--warn)}.dot.off{background:var(--axis)}
.cov{border-collapse:separate;border-spacing:3px;width:100%}.cov th{font-size:11.5px;font-weight:600;color:var(--ink2);text-align:center;padding:2px 4px;white-space:nowrap}
.cov th:first-child{text-align:left}.cov td{border:0;padding:0}.cov td.cl{font-size:13px;padding-right:8px;white-space:nowrap;vertical-align:middle}
.cov td.cell{text-align:center;vertical-align:middle;font-family:MONO;font-size:12px;border-radius:5px;height:28px;min-width:62px;color:var(--ink)}
.cov td.none{color:var(--muted);background:transparent;border:1px dashed var(--grid)}
.spark{display:block;width:104px;height:26px}.spark polyline{fill:none;stroke:var(--accent);stroke-width:1.7;stroke-linejoin:round;stroke-linecap:round}.spark circle{fill:var(--accent)}
.vis{display:flex;align-items:center;gap:8px;white-space:nowrap}.vis .meter{width:56px;margin:0}.vis .pm{color:var(--muted);font-size:12px}
.mv{font-family:MONO;font-size:12px;white-space:nowrap}.mv.up{color:var(--good)}.mv.down{color:var(--bad)}.mv.q{color:var(--muted)}
.fbar{display:flex;gap:6px;flex-wrap:wrap;align-items:center;margin:0 0 10px}.fbar .tog{opacity:1;text-decoration:none;font-size:12px;padding:3px 11px}
.fbar .tog[aria-pressed="true"]{border-color:var(--accent);color:var(--ink);background:color-mix(in srgb,var(--accent) 16%,transparent)}
th .sort{font:inherit;color:inherit;background:none;border:0;padding:0;cursor:pointer;text-align:inherit}th .sort:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
th[aria-sort] .sort::after{content:" \\2193"}th[aria-sort="ascending"] .sort::after{content:" \\2191"}
.pt td{vertical-align:middle}.pt tr.hidden{display:none}
@media (max-width:1020px){.kpis{grid-template-columns:repeat(3,minmax(0,1fr))}.cc-grid{grid-template-columns:1fr}}
@media (max-width:640px){.kpis{grid-template-columns:repeat(2,minmax(0,1fr))}.cc-meta{text-align:left}main.cc{padding:16px 16px 48px}}
@media print{main.cc{max-width:none;padding:0}.fbar{display:none}.panel,.sit,.kpi{break-inside:avoid;box-shadow:none}.cc-grid{display:block}.pt tr.hidden{display:table-row}}
""".replace("MONO", MONO)

SCRIPT = """<script>
(function(){
  document.querySelectorAll('th .sort').forEach(function(b){
    b.addEventListener('click',function(){
      var th=b.parentNode,t=th.closest('table'),body=t.tBodies[0],i=[].indexOf.call(th.parentNode.children,th);
      var asc=th.getAttribute('aria-sort')!=='ascending';
      var rows=[].slice.call(body.rows);
      rows.sort(function(x,y){var a=x.cells[i].getAttribute('data-v'),c=y.cells[i].getAttribute('data-v'),na=parseFloat(a),nc=parseFloat(c);
        var r=(!isNaN(na)&&!isNaN(nc))?na-nc:String(a).localeCompare(String(c));return asc?r:-r;});
      rows.forEach(function(r){body.appendChild(r);});
      t.querySelectorAll('th[aria-sort]').forEach(function(o){o.removeAttribute('aria-sort');});
      th.setAttribute('aria-sort',asc?'ascending':'descending');
    });
  });
  var tabs=document.querySelectorAll('.fbar .tog');
  tabs.forEach(function(b){
    b.addEventListener('click',function(){
      tabs.forEach(function(o){o.setAttribute('aria-pressed',o===b?'true':'false');});
      var want=b.getAttribute('data-f');
      document.querySelectorAll('.pt tbody tr').forEach(function(r){
        var show=want==='all'||(want==='attn'?r.getAttribute('data-attn')==='1':r.getAttribute('data-owner')===want);
        r.classList.toggle('hidden',!show);
      });
    });
  });
})();
</script>"""


def _money(v):
    return f"{v:,.0f}" if v else "-"


def _pct(v):
    return "-" if v is None else f"{v * 100:.0f}%"


def _meter(share, over=False):
    share = max(0.0, min(1.0, share or 0))
    return f'<div class="meter{" over" if over else ""}" aria-hidden="true"><i style="width:{share * 100:.1f}%"></i></div>'


def spark(series, label):
    """A small trend line of visibility per scan day -> inline SVG with a text alternative."""
    pts = [v for v in series or [] if v is not None]
    if len(pts) < 2:
        return '<span class="note">-</span>'
    w, h, pad = 104, 26, 3
    top = max(max(pts), 0.05)
    xy = [(pad + i * (w - 2 * pad) / (len(pts) - 1), h - pad - v / top * (h - 2 * pad)) for i, v in enumerate(pts)]
    line = " ".join(f"{x:.1f},{y:.1f}" for x, y in xy)
    return (f'<svg class="spark" viewBox="0 0 {w} {h}" role="img" aria-label="{e(label)}: {_pct(pts[0])} to {_pct(pts[-1])} over {len(pts)} scans">'
            f'<polyline points="{line}"/><circle cx="{xy[-1][0]:.1f}" cy="{xy[-1][1]:.1f}" r="2.4"/></svg>')


def _move(r):
    if r.get("change") is None:
        return '<span class="mv q">-</span>', ""
    pts = r["change"] * 100
    if r.get("quiet"):
        return f'<span class="mv q" title="Within the normal swing between scans">{pts:+.0f} pts</span>', f"{pts:.4f}"
    return f'<span class="mv {"up" if pts > 0 else "down"}">{pts:+.0f} pts</span>', f"{pts:.4f}"


def _label(engine):
    return engines.ENGINES.get(engine, {}).get("label", engine).replace("Google ", "").replace(" (Bing)", "")


def _brief(d):
    t, a = d["totals"], d["attention"]
    if not a:
        return "No client needs you this week: no real drops, no alerts, work shipped everywhere and no flat renewal coming up."
    first = a[0]
    reason = first["reasons"][0]
    parts = [f'<span class="u">{t["urgent"]} urgent</span>' if t["urgent"] else "", f'<span class="w">{t["watch"]} to watch</span>' if t["watch"] else ""]
    return (f'{t["need_attention"]} client{"s" if t["need_attention"] != 1 else ""} need{"" if t["need_attention"] != 1 else "s"} you this week: '
            + " and ".join(x for x in parts if x) + f'. Start with {e(first["name"])}: {e(reason[:1].lower() + reason[1:])}.')


def render(d, agency):
    """HQ as one HTML page -> str: the agency's command center for its AI search work. It carries the agency's name,
    logo and colour, reads in light and dark, sorts and filters without a network, and prints."""
    t = d["totals"]
    logo = workspace.logo_uri(agency)
    day = datetime.date.fromisoformat(d["as_of"])
    active = [r for r in d["clients"] if r["status"] == "active"]
    h = [f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
         f'<title>{e(agency.name)} HQ</title><style>{report.CSS}{EXTRA_CSS}{report._accent({"colour": agency.colour})}</style></head><body><main class="cc">']
    ident = f'<img src="{logo}" alt="{e(agency.name)}">' if logo else f'<span class="cc-name">{e(agency.name)}</span>'
    h.append(f'<header class="cc-bar"><div class="cc-id">{ident}<span class="cc-tag">HQ &middot; AI search command center</span></div>'
             f'<div class="cc-meta">As of {day.day} {day:%B %Y} &middot; last {d["days"]} days<br>Built from stored answers. Nothing was spent.</div></header>')
    h.append(f'<h1 class="brief">{_brief(d)}</h1>')

    # Status tiles
    vis = "-" if t["median_visibility"] is None else _pct(t["median_visibility"])
    moves = f'{t["moved_up"]} up, {t["moved_down"]} down since the last scan' if t["scanned"] else "no scans yet"
    over = t["spend_month"] > t["monthly_cap"] > 0
    h.append('<section class="kpis" aria-label="Status">'
             f'<div class="kpi"><div class="k">Book</div><div class="v">{t["active"]} <small>active</small></div>'
             f'<div class="d">of {t["clients"]} clients{f", {t["paused"]} paused" if t["paused"] else ""}</div></div>'
             f'<div class="kpi"><div class="k">Median visibility</div><div class="v">{vis}</div><div class="d">{moves}</div></div>'
             f'<div class="kpi"><div class="k">Retainers a month</div><div class="v">{_money(t["revenue_month"])}</div>'
             f'<div class="d">{_money(t["margin_month"]) if t["revenue_month"] else "-"} after API spend</div></div>'
             f'<div class="kpi"><div class="k">API spend</div><div class="v">${t["spend_month"]:.2f}</div>'
             + _meter(t["spend_month"] / t["monthly_cap"] if t["monthly_cap"] else 0, over)
             + f'<div class="d">of the ${t["monthly_cap"]:.2f} monthly cap</div></div>'
             f'<div class="kpi"><div class="k">Needs you</div><div class="v">{t["need_attention"]}</div>'
             f'<div class="d">{t["urgent"]} urgent, {t["watch"]} to watch</div></div></section>')

    # Situation board and the side panels
    h.append('<div class="cc-grid"><div>')
    h.append(f'<section class="panel"><div class="ph"><h2>Situation board</h2><span class="c">{t["need_attention"]} of {t["active"]} active</span></div>')
    if d["attention"]:
        by_name = {r["name"]: r for r in d["clients"]}
        for a in d["attention"]:
            r = by_name.get(a["name"], {})
            name = f'<a href="{e(r["report_link"])}">{e(a["name"])}</a>' if r.get("report_link") else f'<b>{e(a["name"])}</b>'
            owner = f'<span class="chip">{e(a["owner"])}</span>' if a["owner"] else ""
            sev = a["severity"] or "watch"
            nxt = (f'<span>Next: {e(report.as_written(a["next"]))}</span>' if a.get("next") else "") + f'<code class="cmd">marmalade -C {e(a["folder"])} next</code>'
            h.append(f'<div class="sit {sev}"><div class="sit-h"><span class="sev {sev}">{"Urgent" if sev == "urgent" else "Watch"}</span>{name}{owner}</div>'
                     '<ul>' + "".join(f"<li>{e(x)}</li>" for x in a["reasons"]) + f'</ul><div class="sit-next">{nxt}</div></div>')
    else:
        h.append('<p class="note">Nothing needs you: no real drops, no alerts, work shipped everywhere, no flat renewal coming up.</p>')
    h.append(f'<p class="note" style="margin:6px 0 0">Urgent: a real drop, an alert from the client\'s report, a renewal within {RENEW_DAYS} days with no rise, '
             f'or a folder that cannot be read. Watch: no scan in {STALE_DAYS} days, nothing shipped in {SHIPPED_DAYS} days with actions open, or the monthly cap spent.</p></section>')

    # Coverage: each client's share of answers on each engine
    if d.get("engines") and any(r.get("by_engine") for r in active):
        h.append('<section class="panel"><div class="ph"><h2>Coverage by engine</h2><span class="c">share of answers that name each client</span></div>'
                 '<div class="scroll"><table class="cov"><thead><tr><th>Client</th>' + "".join(f"<th>{e(_label(x))}</th>" for x in d["engines"]) + "</tr></thead><tbody>")
        for r in active:
            if not r.get("by_engine"):
                continue
            cells = []
            for x in d["engines"]:
                v = r["by_engine"].get(x)
                if v is None:
                    cells.append('<td class="cell none" title="Not asked">&middot;</td>')
                else:
                    cells.append(f'<td class="cell" style="background:color-mix(in srgb,var(--accent) {8 + v * 62:.0f}%,transparent)" '
                                 f'title="{e(r["name"])} on {e(_label(x))}: {_pct(v)}">{_pct(v)}</td>')
            h.append(f'<tr><td class="cl">{e(r["name"])}</td>{"".join(cells)}</tr>')
        h.append("</tbody></table></div></section>")
    h.append("</div><div>")

    # Budget
    h.append(f'<section class="panel"><div class="ph"><h2>Budget</h2><span class="c">${t["cap_left"]:.2f} left this month</span></div><ul class="rows">')
    cap = t["per_client_cap"]
    for r in sorted(active, key=lambda r: -r["spent"]):
        h.append(f'<li><span>{e(r["name"])}</span><span class="rs">${r["spent"]:.2f} of ${cap:.2f}</span>' + _meter(r["spent"] / cap if cap else 0, cap and r["spent"] >= cap) + "</li>")
    h.append("</ul></section>")

    # Renewals
    h.append('<section class="panel"><div class="ph"><h2>Renewals</h2><span class="c">next 90 days</span></div>')
    if d["renewals"]:
        h.append('<ul class="rows">' + "".join(
            f'<li><span>{e(x["name"])} <span class="rs">{e(metrics.date_text(x["renews"]))}{f", {_money(x["retainer"])} a month" if x["retainer"] else ""}</span></span>'
            f'<span class="days{" risk" if x["at_risk"] else ""}" title="{"Flat, and inside 45 days" if x["at_risk"] else "Days to renewal"}">{x["days"]}d</span></li>'
            for x in d["renewals"]) + "</ul>")
    else:
        h.append('<p class="note">No renewal in the next 90 days. Add <code>renews = "YYYY-MM-DD"</code> to a client in agency.toml.</p>')
    h.append("</section>")

    # Pipeline
    h.append(f'<section class="panel"><div class="ph"><h2>Pipeline</h2><span class="c">{len(d["pitches"])} snapshot{"s" if len(d["pitches"]) != 1 else ""}</span></div>')
    if d["pitches"]:
        h.append('<ul class="rows">' + "".join(
            f'<li><span><a href="{e(p["link"])}">{e(p.get("name") or p.get("domain", ""))}</a> <span class="rs">'
            f'{f"AI names {e(p['leader'])} most" if p.get("leader") else ""}</span></span>'
            f'<span class="rs">{f"{p['named']} of {p['answers']}" if p.get("answers") else "-"}</span></li>' for p in d["pitches"]) + "</ul>")
    else:
        h.append('<p class="note"><code>marmalade agency pitch prospect.com</code> makes a one-page snapshot for a sales call.</p>')
    h.append("</section>")

    # Team
    if d["owners"]:
        h.append('<section class="panel"><div class="ph"><h2>Team</h2><span class="c">by owner</span></div><div class="scroll"><table>'
                 '<tr><th>Owner</th><th class="n">Clients</th><th class="n">Need you</th><th class="n">Open</th><th class="n">Shipped</th></tr>'
                 + "".join(f'<tr><td>{e(o["owner"])}</td><td class="n">{o["clients"]}</td><td class="n">{o["attention"]}</td>'
                           f'<td class="n">{o["open_actions"]}</td><td class="n">{o["shipped_30d"]}</td></tr>' for o in d["owners"])
                 + '</table></div><p class="note" style="margin:8px 0 0">Open actions now; shipped in the last 30 days.</p></section>')
    h.append("</div></div>")

    # Portfolio
    owner_tabs = sorted({r["owner"] for r in d["clients"] if r["owner"]})
    h.append('<section class="panel"><div class="ph"><h2>Portfolio</h2><span class="c">every client, sortable</span></div>'
             '<div class="fbar" role="group" aria-label="Show"><button class="tog" type="button" data-f="all" aria-pressed="true">All</button>'
             '<button class="tog" type="button" data-f="attn" aria-pressed="false">Needs you</button>'
             + "".join(f'<button class="tog" type="button" data-f="{e(o)}" aria-pressed="false">{e(o)}</button>' for o in owner_tabs) + "</div>"
             '<div class="scroll"><table class="pt"><thead><tr>'
             + "".join(f'<th{c}><button class="sort" type="button">{x}</button></th>' for x, c in [
                 ("Client", ""), ("Owner", ""), ("Visibility", ""), ("Trend", ""), ("Since last scan", ""), ("Top rival", ""),
                 ("Shipped", ' class="n"'), ("Open", ' class="n"'), ("Next action", "")])
             + "</tr></thead><tbody>")
    rank = {"urgent": 0, "watch": 1, None: 2}
    for r in d["clients"]:
        name = e(r["name"])
        dot = "off" if r["status"] != "active" else (r.get("severity") or "")
        who = f'<span class="dot {dot}" aria-hidden="true"></span>' + (f'<a href="{e(r["report_link"])}">{name}</a>' if r.get("report_link") else name)
        if r["status"] != "active":
            who += f' <span class="chip">{e(r["status"])}</span>'
        attrs = f' data-owner="{e(r["owner"])}" data-attn="{1 if r.get("reasons") else 0}"'
        first = f'<td data-v="{rank[r.get("severity")] if r["status"] == "active" else 3}{e(r["name"])}">{who}</td><td data-v="{e(r["owner"])}">{e(r["owner"]) or "-"}</td>'
        if r.get("error"):
            h.append(f'<tr{attrs}>{first}<td colspan="7" class="wrap" data-v="">Could not read {e(r["folder"])}: {e(str(r["error"]))}</td></tr>')
            continue
        if r.get("visibility") is None:
            h.append(f'<tr{attrs}>{first}<td colspan="7" class="note" data-v="-1">No scan yet. <code class="cmd">marmalade agency run</code></td></tr>')
            continue
        margin = f' <span class="pm">&plusmn;{r["margin"] * 100:.0f}</span>' if r.get("margin") else ""
        move, mv = _move(r)
        lead = f'{e(r["leader"])} <span class="pm">{_pct(r["leader_visibility"])}</span>' if r.get("leader") else "-"
        nxt = e(report.as_written(r["next"])) if r.get("next") else '<span class="note">-</span>'
        h.append(f'<tr{attrs}>{first}'
                 f'<td data-v="{r["visibility"]:.4f}"><div class="vis">{_meter(r["visibility"])}<span>{_pct(r["visibility"])}{margin}</span></div></td>'
                 f'<td data-v="{(r["series"] or [0])[-1] - (r["series"] or [0])[0] if r.get("series") else 0:.4f}">{spark(r.get("series"), r["name"])}</td>'
                 f'<td data-v="{mv or 0}">{move}</td>'
                 f'<td data-v="{e(r.get("leader") or "")}" class="wrap">{lead}</td>'
                 f'<td class="n" data-v="{r["shipped_30d"]}">{r["shipped_30d"]}</td><td class="n" data-v="{r["open_actions"]}">{r["open_actions"]}</td>'
                 f'<td class="wrap" data-v="{e(r.get("next") or "")}">{nxt}</td></tr>')
    h.append('</tbody></table></div><p class="note" style="margin:8px 0 0">A grey move is within the normal swing between two scans, so it is not '
             'a real change. Trend is visibility on each scan day in the period.</p></section>')

    # Economics
    h.append('<section class="panel"><div class="ph"><h2>Economics</h2><span class="c">this calendar month</span></div><div class="scroll"><table>'
             '<tr><th>Client</th><th class="n">Retainer a month</th><th class="n">API spend</th><th class="n">Margin</th><th>Renews</th></tr>')
    for r in active:
        renews = e(metrics.date_text(r["renews"])) if r.get("renews") else "-"
        h.append(f'<tr><td>{e(r["name"])}</td><td class="n">{_money(r["retainer"])}</td><td class="n">${r["spent"]:.2f}</td>'
                 f'<td class="n">{_money(r["retainer"] - r["spent"]) if r["retainer"] else "-"}</td><td>{renews}</td></tr>')
    h.append(f'<tr><td><b>All active clients</b></td><td class="n"><b>{_money(t["revenue_month"])}</b></td><td class="n"><b>${t["spend_month"]:.2f}</b></td>'
             f'<td class="n"><b>{_money(t["margin_month"]) if t["revenue_month"] else "-"}</b></td><td></td></tr></table></div>'
             '<p class="note" style="margin:8px 0 0">Retainers and renewal dates come from agency.toml and never leave this machine. API spend is what each '
             "client's answers were billed this month, as stored with each answer.</p></section>")
    h.append(f'<footer>The same numbers are in {JSON} for your agent. Agency Mode, by <a href="{report.REPO}">Marmalade</a>.</footer></main>{SCRIPT}</body></html>')
    return "".join(h)


def write(agency, data=None):
    """Write hq.html and hq.json in the workspace -> the HTML's path."""
    data = data or collect(agency)
    root = Path(agency.root)
    config.write_private(root / JSON, json.dumps(data, indent=1, default=str))
    path = root / HTML
    config.write_private(path, render(data, agency))
    return path
