"""HQ: the agency's own dashboard, one page across every client, for the owner on a Monday and as data for the agent.

It reads what each client folder already holds (nothing is scanned or paid for), adds what agency.toml knows (owner,
status, retainer, renewal) and ranks the clients that need attention, each with the plain rule that put it there.
`hq.html` is for people; `hq.json` carries the same numbers for the agency's agent.
"""
import datetime
import html
import json
import math
import os
import statistics
from pathlib import Path

from .. import config, engines, metrics, overview, report
from . import board, workspace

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
            "as_of": today.isoformat(), "days": days, "board": board.collect(agency, today),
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


EXTRA_CSS = """
:root{--warn:#b45309;--ok:#15803d;--line:#e4e4e7;--faint:#d4d4d8}
@media (prefers-color-scheme:dark){:root{--warn:#f59e0b;--ok:#4ade80;--line:#27272a;--faint:#3f3f46}}
main.hq{max-width:1280px;padding:20px 24px 56px}
.hq a{color:inherit}
.top{display:flex;align-items:center;justify-content:space-between;gap:10px 24px;flex-wrap:wrap;padding:0 0 16px;margin:0 0 20px;border-bottom:1px solid var(--line)}
.who{display:flex;align-items:center;gap:10px}.who img{display:block;max-height:28px;max-width:180px}.who b{font-size:15px;font-weight:650}
.who .sep{width:1px;height:16px;background:var(--line)}.who span{font-size:14px;color:var(--ink2)}
.asof{font-size:12.5px;color:var(--muted)}
.head h1{font-size:22px;font-weight:650;letter-spacing:-.4px;margin:0 0 4px}.head p{margin:0 0 20px;color:var(--ink2);font-size:14.5px}
.grid{display:grid;gap:16px;margin:0 0 16px}.g5{grid-template-columns:repeat(5,minmax(0,1fr))}.g2{grid-template-columns:repeat(2,minmax(0,1fr))}
.g32{grid-template-columns:minmax(0,1.55fr) minmax(0,1fr);align-items:start}.grid>*{min-width:0}
.box{background:var(--surface);border:1px solid var(--line);border-radius:10px;padding:16px}
.box h2{font-size:14px;font-weight:650;letter-spacing:-.1px;margin:0}.bh{display:flex;justify-content:space-between;align-items:baseline;gap:12px;margin:0 0 12px}
.bh small{font-size:12.5px;color:var(--muted)}
.kpi .l{font-size:12.5px;color:var(--ink2)}.kpi .v{font-size:26px;font-weight:650;letter-spacing:-.6px;line-height:1.15;margin:6px 0 2px}
.kpi .s{font-size:12.5px;color:var(--muted);display:flex;align-items:center;gap:8px;flex-wrap:wrap}.kpi .spark{margin-left:auto}
.st{display:inline-flex;align-items:center;gap:6px;font-size:12.5px;white-space:nowrap}.st i{width:7px;height:7px;border-radius:50%;background:var(--faint)}
.st.urgent i{background:var(--bad)}.st.watch i{background:var(--warn)}.st.clear i{background:var(--ok)}
.st.urgent{color:var(--bad)}.st.watch{color:var(--warn)}
.mtr{height:6px;border-radius:3px;background:var(--chip);overflow:hidden}.mtr i{display:block;height:100%;background:var(--accent)}.mtr.over i{background:var(--bad)}
.chart{display:block;width:100%;height:auto;overflow:visible}.chart text{font-size:11px;fill:var(--muted)}.chart .lbl{fill:var(--ink2);font-size:11.5px}
.chart .gl{stroke:var(--line);stroke-width:1}.chart .ax{stroke:var(--faint);stroke-width:1}
.chart .cl{fill:none;stroke:var(--faint);stroke-width:1.3}.chart .cl.urgent{stroke:var(--bad);stroke-opacity:.55}
.chart .md{fill:none;stroke:var(--accent);stroke-width:2.4;stroke-linejoin:round;stroke-linecap:round}
.chart .dg{stroke:var(--faint);stroke-dasharray:4 4}.chart .zone{fill:var(--bad);fill-opacity:.04}
.chart .pt{stroke:var(--surface);stroke-width:2}.chart .pt.urgent{fill:var(--bad)}.chart .pt.watch{fill:var(--warn)}.chart .pt.clear{fill:var(--ok)}
.legend{display:flex;gap:14px;flex-wrap:wrap;font-size:12px;color:var(--ink2);margin:10px 0 0}.legend span{display:inline-flex;align-items:center;gap:6px}
.legend i{display:inline-block;width:14px;height:2px;background:var(--faint)}.legend i.md{height:3px;background:var(--accent)}.legend i.u{background:var(--bad)}
.legend i.dot{width:8px;height:8px;border-radius:50%}
.tbl{width:100%;border-collapse:collapse;font-size:13.5px}.tbl th{font-size:12px;font-weight:500;color:var(--muted);text-align:left;padding:0 10px 8px;border-bottom:1px solid var(--line);white-space:nowrap}
.tbl td{padding:10px;border-bottom:1px solid var(--line);vertical-align:top}.tbl tr:last-child td{border-bottom:0}.tbl .n{text-align:right;font-variant-numeric:tabular-nums}
.tbl th:first-child,.tbl td:first-child{padding-left:0}.tbl th:last-child,.tbl td:last-child{padding-right:0}
.tbl .m{color:var(--muted);font-size:12.5px}.tbl .more{color:var(--muted);font-size:12.5px;margin-top:3px}
.tbl code{font-size:11.5px;color:var(--ink2);background:var(--chip);border-radius:4px;padding:1px 5px;overflow-wrap:anywhere}
.tbl td.c{vertical-align:middle}.tbl td.nw{white-space:nowrap}
.hm{width:100%;border-collapse:separate;border-spacing:2px;font-size:12.5px}.hm th{font-size:12px;font-weight:500;color:var(--muted);padding:0 4px 6px;text-align:center;white-space:nowrap}
.hm th:first-child,.hm td:first-child{text-align:left;padding-left:0;white-space:nowrap}.hm td{text-align:center;padding:7px 4px;border-radius:4px;font-variant-numeric:tabular-nums}
.hm th[scope=row]{font-size:inherit;font-weight:400;color:inherit;padding:7px 4px 7px 0}.hm td.x{color:var(--muted)}.hm tr.md th,.hm tr.md td{border-top:1px solid var(--line);color:var(--ink2);font-weight:600}
.scale{display:flex;align-items:center;gap:8px;font-size:12px;color:var(--muted);margin:10px 0 0}.scale i{flex:0 0 120px;height:8px;border-radius:2px}
.seg{display:inline-flex;flex-wrap:wrap;max-width:100%;border:1px solid var(--muted);border-radius:8px;overflow:hidden;margin:0 0 10px}
.seg button{font:inherit;font-size:12.5px;background:transparent;color:var(--ink2);border:0;border-right:1px solid var(--muted);padding:5px 12px;cursor:pointer}
.seg button:last-child{border-right:0}.seg button[aria-pressed="true"]{background:var(--chip);color:var(--ink);font-weight:600}
.seg button:focus-visible,th .sort:focus-visible{outline:2px solid var(--accent);outline-offset:-2px}
.seg button[aria-pressed="true"]:focus-visible{outline-color:var(--accent-text)}.hq a:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
main.hq{overflow-wrap:break-word}
th .sort{font:inherit;color:inherit;background:none;border:0;padding:0;cursor:pointer}th[aria-sort] .sort::after{content:" \\2193"}th[aria-sort="ascending"] .sort::after{content:" \\2191"}
.pf td{vertical-align:middle}.pf td:first-child{white-space:nowrap}.pf tr.hidden{display:none}.vis{display:flex;align-items:center;gap:8px;white-space:nowrap}.vis .mtr{width:52px}
.mv{font-size:12.5px;white-space:nowrap;font-variant-numeric:tabular-nums}.mv.up{color:var(--good)}.mv.down{color:var(--bad)}.mv.q{color:var(--muted)}
.spark{display:block}.spark polyline{fill:none;stroke:var(--accent);stroke-width:1.6;stroke-linejoin:round;stroke-linecap:round}.spark circle{fill:var(--accent)}
.note2{font-size:12.5px;color:var(--muted);margin:10px 0 0}
.cmp{display:flex;align-items:baseline;justify-content:space-between;font-size:13px;margin:0 0 6px}.cmp b{font-size:20px;font-weight:650;letter-spacing:-.4px}
@media (max-width:1060px){.g5{grid-template-columns:repeat(3,minmax(0,1fr))}.g32,.g2{grid-template-columns:1fr}}
@media (max-width:620px){.g5{grid-template-columns:repeat(2,minmax(0,1fr))}main.hq{padding:16px 16px 48px}}
@media (pointer:coarse){.seg button,th .sort{min-height:40px}.hq td a{display:inline-block;padding:10px 0}}
@media print{main.hq{max-width:none;padding:0}.seg{display:none}.box{break-inside:avoid}.g32,.g2{grid-template-columns:1fr}.pf tr.hidden{display:table-row}}
"""

SCRIPT = """<script>
(function(){
  document.querySelectorAll('th .sort').forEach(function(b){
    b.addEventListener('click',function(){
      var th=b.parentNode,t=th.closest('table'),body=t.tBodies[0],i=[].indexOf.call(th.parentNode.children,th);
      var asc=th.getAttribute('aria-sort')!=='ascending',rows=[].slice.call(body.rows);
      rows.sort(function(x,y){var a=x.cells[i].getAttribute('data-v'),c=y.cells[i].getAttribute('data-v'),na=parseFloat(a),nc=parseFloat(c);
        var r=(!isNaN(na)&&!isNaN(nc))?na-nc:String(a).localeCompare(String(c));return asc?r:-r;});
      rows.forEach(function(r){body.appendChild(r);});
      t.querySelectorAll('th[aria-sort]').forEach(function(o){o.removeAttribute('aria-sort');});
      th.setAttribute('aria-sort',asc?'ascending':'descending');
    });
  });
  var tabs=document.querySelectorAll('.seg button');
  tabs.forEach(function(b){
    b.addEventListener('click',function(){
      tabs.forEach(function(o){o.setAttribute('aria-pressed',o===b?'true':'false');});
      var want=b.getAttribute('data-f');
      document.querySelectorAll('.pf tbody tr').forEach(function(r){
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


def _bar(share, over=False, width=None):
    share = max(0.0, min(1.0, share or 0))
    style = f' style="width:{width}px"' if width else ""
    return f'<div class="mtr{" over" if over else ""}"{style} aria-hidden="true"><i style="width:{share * 100:.1f}%"></i></div>'


def _day(iso):
    d = datetime.date.fromisoformat(iso)
    return f"{d.day} {d:%b}"


def _status(sev, active=True):
    if not active:
        return '<span class="st"><i></i>Paused</span>'
    label = {"urgent": "Urgent", "watch": "Watch"}.get(sev, "On track")
    return f'<span class="st {sev or "clear"}"><i></i>{label}</span>'


def spark(series, label, w=96, h=24):
    """A small trend line of visibility per scan day -> inline SVG with a text alternative."""
    pts = [v for v in series or [] if v is not None]
    if len(pts) < 2:
        return '<span class="m">-</span>'
    pad, top = 2.5, max(max(pts), 0.05)
    xy = [(pad + i * (w - 2 * pad) / (len(pts) - 1), h - pad - v / top * (h - 2 * pad)) for i, v in enumerate(pts)]
    line = " ".join(f"{x:.1f},{y:.1f}" for x, y in xy)
    return (f'<svg class="spark" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="{e(label)}: {_pct(pts[0])} to {_pct(pts[-1])} over {len(pts)} scans">'
            f'<polyline points="{line}"/><circle cx="{xy[-1][0]:.1f}" cy="{xy[-1][1]:.1f}" r="2.2"/></svg>')


def _move(r):
    if r.get("change") is None:
        return '<span class="mv q">-</span>', ""
    pts = r["change"] * 100
    if r.get("quiet"):
        return f'<span class="mv q" title="Within the normal swing between scans">{pts:+.0f} pts</span>', f"{pts:.4f}"
    return f'<span class="mv {"up" if pts > 0 else "down"}">{pts:+.0f} pts</span>', f"{pts:.4f}"


def _label(engine):
    return engines.ENGINES.get(engine, {}).get("label", engine).replace("Google ", "").replace(" (Bing)", "")


def _nice(top):
    """A round upper bound for a share axis."""
    for v in (0.25, 0.5, 0.75, 1.0):
        if top <= v:
            return v
    return 1.0


def trend_chart(d):
    """Visibility per scan day: each active client as a faint line (urgent ones in red), the portfolio median on top."""
    W, H, L, R, T, B = 640, 262, 36, 10, 10, 24
    rows = [r for r in d["clients"] if r["status"] == "active" and len(r.get("series") or []) > 1 and r.get("series_days")]
    days = sorted({x for r in rows for x in r["series_days"]})
    if len(days) < 2:
        return '<p class="m">The trend needs two scans or more.</p>'
    top = _nice(max(max(r["series"]) for r in rows) * 1.08)
    t0, t1 = datetime.date.fromisoformat(days[0]), datetime.date.fromisoformat(days[-1])
    span = max((t1 - t0).days, 1)
    X = lambda iso: L + (datetime.date.fromisoformat(iso) - t0).days / span * (W - L - R)
    Y = lambda v: T + (1 - v / top) * (H - T - B)
    g = [f'<svg class="chart" viewBox="0 0 {W} {H}" role="img" aria-label="Visibility on each scan day for every active client, with the median across clients">']
    for k in range(5):
        v = top * k / 4
        g.append(f'<line class="gl" x1="{L}" x2="{W - R}" y1="{Y(v):.1f}" y2="{Y(v):.1f}"/><text x="{L - 6}" y="{Y(v) + 3.5:.1f}" text-anchor="end">{v * 100:.0f}%</text>')
    for iso in (days[0], days[len(days) // 2], days[-1]):
        g.append(f'<text x="{X(iso):.1f}" y="{H - 6}" text-anchor="middle">{_day(iso)}</text>')
    for r in sorted(rows, key=lambda r: r.get("severity") == "urgent"):
        line = " ".join(f"{X(x):.1f},{Y(v):.1f}" for x, v in zip(r["series_days"], r["series"]))
        g.append(f'<polyline class="cl{" urgent" if r.get("severity") == "urgent" else ""}" points="{line}"><title>{e(r["name"])}</title></polyline>')
    med = [(x, statistics.median(v for r in rows for dd, v in zip(r["series_days"], r["series"]) if dd == x)) for x in days]
    g.append(f'<polyline class="md" points="{" ".join(f"{X(x):.1f},{Y(v):.1f}" for x, v in med)}"><title>Median across clients</title></polyline>')
    g.append("</svg>")
    return "".join(g) + ('<div class="legend"><span><i class="md"></i>Median across clients</span><span><i></i>Each client</span>'
                         '<span><i class="u"></i>Urgent clients</span></div>')


def position_chart(d):
    """Each client's visibility against its top rival's, on the same scale. Above the diagonal, the rival is named more
    often. Names sit in a column on the right, each joined to its point, so close points stay readable."""
    W, H, L, T, B, PW = 440, 300, 38, 12, 34, 270                # PW: the plot's width; the names take the rest
    rows = [r for r in d["clients"] if r["status"] == "active" and r.get("visibility") is not None and r.get("leader_visibility") is not None]
    if not rows:
        return '<p class="m">Needs a scan.</p>'
    vals = [v for r in rows for v in (r["visibility"], r["leader_visibility"])]
    lo = max(0.0, math.floor((min(vals) - 0.05) * 10) / 10)
    hi = min(1.0, math.ceil((max(vals) + 0.05) * 10) / 10)
    X = lambda v: L + (v - lo) / (hi - lo) * PW
    Y = lambda v: T + (1 - (v - lo) / (hi - lo)) * (H - T - B)
    retainers = [r["retainer"] for r in rows if r["retainer"]] or [1]
    size = lambda r: 4 + 5 * ((r["retainer"] or 0) / max(retainers)) ** 0.5
    g = [f'<svg class="chart" viewBox="0 0 {W} {H}" role="img" aria-label="Each active client: its visibility across, its top rival\'s visibility up">',
         f'<polygon class="zone" points="{X(lo)},{Y(lo)} {X(hi)},{Y(hi)} {X(lo)},{Y(hi)}"/>']
    steps = round((hi - lo) / 0.1)
    for k in range(steps + 1):
        v = lo + k * 0.1
        g.append(f'<line class="gl" x1="{L}" x2="{L + PW}" y1="{Y(v):.1f}" y2="{Y(v):.1f}"/><text x="{L - 6}" y="{Y(v) + 3.5:.1f}" text-anchor="end">{v * 100:.0f}%</text>'
                 f'<text x="{X(v):.1f}" y="{H - B + 15}" text-anchor="middle">{v * 100:.0f}%</text>')
    g.append(f'<line class="dg" x1="{X(lo)}" y1="{Y(lo)}" x2="{X(hi)}" y2="{Y(hi)}"/>'
             f'<text x="{X(lo) + 8}" y="{Y(hi) + 14}">Rival named more</text>'
             f'<text x="{L + PW - 8}" y="{Y(lo) - 8}" text-anchor="end">Client named more</text>'
             f'<text x="{L + PW / 2}" y="{H - 2}" text-anchor="middle">Client visibility (up: top rival)</text>')
    pts = sorted(((X(r["visibility"]), Y(r["leader_visibility"]), r) for r in rows), key=lambda p_: p_[1])
    ys, gap = [], 14                                              # spread the names so none overlap, keeping their order
    for _, y, _ in pts:
        ys.append(max(y, ys[-1] + gap) if ys else max(y, T + 6))
    over = ys[-1] - (H - B) if ys else 0
    if over > 0:
        ys = [y - over for y in ys]
    lx = L + PW + 18
    for (x, y, r), ly in zip(pts, ys):
        g.append(f'<polyline class="ax" fill="none" points="{x + size(r):.1f},{y:.1f} {lx - 10:.1f},{ly:.1f} {lx - 4:.1f},{ly:.1f}"/>')
    for (x, y, r), ly in zip(pts, ys):
        g.append(f'<circle class="pt {r.get("severity") or "clear"}" cx="{x:.1f}" cy="{y:.1f}" r="{size(r):.1f}">'
                 f'<title>{e(r["name"])}: {_pct(r["visibility"])}; {e(r.get("leader") or "")} {_pct(r["leader_visibility"])}</title></circle>'
                 f'<text class="lbl" x="{lx:.1f}" y="{ly + 4:.1f}">{e(r["name"])}</text>')
    g.append("</svg>")
    return "".join(g) + ('<div class="legend"><span><i class="dot" style="background:var(--bad)"></i>Urgent</span>'
                         '<span><i class="dot" style="background:var(--warn)"></i>Watch</span><span><i class="dot" style="background:var(--ok)"></i>On track</span>'
                         '<span>Size: retainer</span></div>')


def renewals_chart(d):
    """The next 90 days as one axis, with each renewal on it; the ones HQ flags in red."""
    W, H, L, R = 420, 70, 10, 14
    X = lambda days: L + days / 90 * (W - L - R)
    g = [f'<svg class="chart" viewBox="0 0 {W} {H}" role="img" aria-label="Renewals in the next 90 days">',
         f'<line class="ax" x1="{L}" x2="{W - R}" y1="40" y2="40"/>',
         f'<rect x="{X(0)}" y="34" width="{X(45) - X(0):.1f}" height="12" rx="2" style="fill:var(--chip)"/>']
    for k, lab in ((0, "Today"), (30, "30d"), (45, "45d"), (60, "60d"), (90, "90d")):
        g.append(f'<line class="ax" x1="{X(k):.1f}" x2="{X(k):.1f}" y1="36" y2="44"/><text x="{X(k):.1f}" y="62" text-anchor="middle">{lab}</text>')
    for i, x in enumerate(d["renewals"]):
        cls = "urgent" if x["at_risk"] else "clear"
        y = 22 if i % 2 == 0 else 12
        g.append(f'<line class="ax" x1="{X(x["days"]):.1f}" x2="{X(x["days"]):.1f}" y1="{y + 3}" y2="40"/>'
                 f'<circle class="pt {cls}" cx="{X(x["days"]):.1f}" cy="40" r="5"><title>{e(x["name"])}: {x["days"]} days</title></circle>'
                 f'<text class="lbl" x="{X(x["days"]):.1f}" y="{y}" text-anchor="{"start" if x["days"] < 70 else "end"}">{e(x["name"])}</text>')
    g.append("</svg>")
    return "".join(g)


def _brief(d):
    t, a = d["totals"], d["attention"]
    if not a:
        return f"All {t['active']} active clients are on track: no real drops, no alerts, work shipped everywhere and no flat renewal coming up."
    first = a[0]
    return (f'{t["need_attention"]} of {t["active"]} active clients need attention, {t["urgent"]} of them urgent. '
            f'Start with {e(first["name"])}: {e(first["reasons"][0][:1].lower() + first["reasons"][0][1:])}.')


def _heat(v):
    return f"background:color-mix(in srgb,var(--accent) {6 + v * 64:.0f}%,transparent)"


def render(d, agency):
    """HQ as one HTML page -> str: the agency's dashboard for its AI search work. It carries the agency's name, logo and
    colour, reads in light and dark, sorts and filters without a network, and prints."""
    t = d["totals"]
    logo = workspace.logo_uri(agency)
    day = datetime.date.fromisoformat(d["as_of"])
    active = [r for r in d["clients"] if r["status"] == "active"]
    by_name = {r["name"]: r for r in d["clients"]}
    h = [f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
         f'<title>{e(agency.name)} HQ</title><style>{report.CSS}{EXTRA_CSS}{report._accent({"colour": agency.colour})}</style></head><body><main class="hq">']
    ident = f'<img src="{logo}" alt="{e(agency.name)}">' if logo else f"<b>{e(agency.name)}</b>"
    h.append(f'<header class="top"><div class="who">{ident}<span class="sep"></span><span>HQ</span></div>'
             f'<div class="asof">Last {d["days"]} days to {day.day} {day:%B %Y}. Built from stored answers; nothing was spent.</div></header>')
    h.append(f'<div class="head"><h1>AI search across {t["active"]} active client{"s" if t["active"] != 1 else ""}</h1><p>{_brief(d)}</p></div>')

    # KPIs
    med_series = []
    rows = [r for r in active if r.get("series_days")]
    for iso in sorted({x for r in rows for x in r["series_days"]}):
        vals = [v for r in rows for dd, v in zip(r["series_days"], r["series"]) if dd == iso]
        med_series.append(statistics.median(vals))
    over = t["spend_month"] > t["monthly_cap"] > 0
    h.append('<section class="grid g5" aria-label="Key numbers">'
             f'<div class="box kpi"><div class="l">Active clients</div><div class="v">{t["active"]}</div>'
             f'<div class="s">of {t["clients"]}{f", {t["paused"]} paused" if t["paused"] else ""}</div></div>'
             f'<div class="box kpi"><div class="l">Median visibility</div><div class="v">{_pct(t["median_visibility"])}</div>'
             f'<div class="s">{t["moved_up"]} up, {t["moved_down"]} down for real{spark(med_series, "Median visibility", 72, 20) if len(med_series) > 1 else ""}</div></div>'
             f'<div class="box kpi"><div class="l">Retainers a month</div><div class="v">{_money(t["revenue_month"])}</div>'
             f'<div class="s">{_money(t["margin_month"]) if t["revenue_month"] else "-"} after API spend</div></div>'
             f'<div class="box kpi"><div class="l">API spend this month</div><div class="v">${t["spend_month"]:.2f}</div>'
             f'<div class="s" style="display:block">{_bar(t["spend_month"] / t["monthly_cap"] if t["monthly_cap"] else 0, over)}'
             f'<div style="margin-top:6px">of ${t["monthly_cap"]:.0f} cap</div></div></div>'
             f'<div class="box kpi"><div class="l">Need attention</div><div class="v">{t["need_attention"]}</div>'
             f'<div class="s">{_status("urgent")} {t["urgent"]} &nbsp; {_status("watch")} {t["watch"]}</div></div></section>')

    # Charts
    h.append('<section class="grid g32">'
             f'<div class="box"><div class="bh"><h2>Visibility over time</h2><small>share of answers that name each client, per scan</small></div>{trend_chart(d)}</div>'
             f'<div class="box"><div class="bh"><h2>Against the top rival</h2><small>each active client</small></div>{position_chart(d)}</div></section>')

    # Attention
    h.append(f'<section class="box" style="margin:0 0 16px"><div class="bh"><h2>Needs attention</h2><small>{t["need_attention"]} of {t["active"]} active, urgent first</small></div>')
    if d["attention"]:
        h.append('<div class="scroll"><table class="tbl" style="min-width:780px"><thead><tr><th>Status</th><th>Client</th><th>Why</th><th>Owner</th><th>Next action</th></tr></thead><tbody>')
        for a in d["attention"]:
            r = by_name.get(a["name"], {})
            name = f'<a href="{e(r["report_link"])}">{e(a["name"])}</a>' if r.get("report_link") else e(a["name"])
            more = "".join(f'<div class="more">{e(x)}</div>' for x in a["reasons"][1:])
            nxt = (e(report.as_written(a["next"])) if a.get("next") else '<span class="m">First scan</span>') + f'<div class="more"><code>marmalade -C {e(a["folder"])} next</code></div>'
            h.append(f'<tr><td>{_status(a["severity"])}</td><td class="nw"><b style="font-weight:600">{name}</b></td><td>{e(a["reasons"][0])}{more}</td>'
                     f'<td>{e(a["owner"]) or "-"}</td><td>{nxt}</td></tr>')
        h.append("</tbody></table></div>")
    else:
        h.append('<p class="m">Every active client is on track.</p>')
    h.append(f'<p class="note2">Urgent: a real drop, an alert from the client\'s report, a renewal within {RENEW_DAYS} days with no rise, or a folder that cannot be read. '
             f'Watch: no scan in {STALE_DAYS} days, nothing shipped in {SHIPPED_DAYS} days with actions open, or the monthly cap spent.</p></section>')

    # Coverage and the side column
    h.append('<section class="grid g32"><div class="box"><div class="bh"><h2>Coverage by engine</h2><small>share of answers that name each client</small></div>')
    if d.get("engines") and any(r.get("by_engine") for r in active):
        h.append('<div class="scroll"><table class="hm"><thead><tr><th>Client</th>' + "".join(f"<th>{e(_label(x))}</th>" for x in d["engines"]) + "</tr></thead><tbody>")
        for r in active:
            if not r.get("by_engine"):
                continue
            cells = "".join(f'<td style="{_heat(r["by_engine"][x])}" title="{e(r["name"])} on {e(_label(x))}">{_pct(r["by_engine"][x])}</td>'
                            if x in r["by_engine"] else '<td class="x">-</td>' for x in d["engines"])
            h.append(f"<tr><th scope=\"row\">{e(r['name'])}</th>{cells}</tr>")
        meds = [statistics.median([r["by_engine"][x] for r in active if x in (r.get("by_engine") or {})] or [0]) for x in d["engines"]]
        h.append('<tr class="md"><th scope="row">Median</th>' + "".join(f"<td>{_pct(v)}</td>" for v in meds) + "</tr></tbody></table></div>"
                 '<div class="scale">0%<i style="background:linear-gradient(90deg,color-mix(in srgb,var(--accent) 6%,transparent),color-mix(in srgb,var(--accent) 70%,transparent))"></i>100%</div>')
    else:
        h.append('<p class="m">Needs a scan.</p>')
    h.append("</div><div>")
    h.append('<div class="box" style="margin:0 0 16px"><div class="bh"><h2>Renewals</h2><small>next 90 days</small></div>'
             + (renewals_chart(d) if d["renewals"] else '<p class="m">None in the next 90 days. Add <code>renews = "YYYY-MM-DD"</code> in agency.toml.</p>')
             + "</div>")
    cap = t["per_client_cap"]
    h.append(f'<div class="box"><div class="bh"><h2>Budget</h2><small>${t["cap_left"]:.2f} left this month</small></div>'
             f'<div class="cmp"><span class="m">Spent</span><b>${t["spend_month"]:.2f} <span class="m" style="font-size:13px;font-weight:400">of ${t["monthly_cap"]:.0f}</span></b></div>'
             + _bar(t["spend_month"] / t["monthly_cap"] if t["monthly_cap"] else 0, over)
             + '<table class="tbl" style="margin-top:10px"><thead><tr><th>Client</th><th>Of cap</th><th class="n">Spent</th></tr></thead><tbody>'
             + "".join(f'<tr><td class="c">{e(r["name"])}</td><td class="c" style="width:90px">{_bar(r["spent"] / cap if cap else 0, cap and r["spent"] >= cap)}</td>'
                       f'<td class="n c">${r["spent"]:.2f}</td></tr>' for r in sorted(active, key=lambda r: -r["spent"])[:6])
             + f'</tbody></table><p class="note2">Per-client cap ${cap:.0f} a month.</p></div>')
    h.append("</div></section>")

    # Portfolio
    owner_tabs = sorted({r["owner"] for r in d["clients"] if r["owner"]})
    h.append('<section class="box" style="margin:0 0 16px"><div class="bh"><h2>Portfolio</h2><small>every client; sort by any column</small></div>'
             '<div class="seg" role="group" aria-label="Show"><button type="button" data-f="all" aria-pressed="true">All</button>'
             '<button type="button" data-f="attn" aria-pressed="false">Needs attention</button>'
             + "".join(f'<button type="button" data-f="{e(o)}" aria-pressed="false">{e(o)}</button>' for o in owner_tabs) + "</div>"
             '<div class="scroll"><table class="tbl pf" style="min-width:980px"><thead><tr>'
             + "".join(f'<th{c}><button class="sort" type="button">{x}</button></th>' for x, c in [
                 ("Client", ""), ("Status", ""), ("Owner", ""), ("Visibility", ""), ("Trend", ""), ("Since last scan", ""), ("Top rival", ""),
                 ("Shipped", ' class="n"'), ("Open", ' class="n"'), ("Next action", "")])
             + "</tr></thead><tbody>")
    rank = {"urgent": 0, "watch": 1, None: 2}
    for r in d["clients"]:
        on = r["status"] == "active"
        name = f'<a href="{e(r["report_link"])}">{e(r["name"])}</a>' if r.get("report_link") else e(r["name"])
        attrs = f' data-owner="{e(r["owner"])}" data-attn="{1 if r.get("reasons") else 0}"'
        first = (f'<td data-v="{e(r["name"])}">{name}</td><td data-v="{rank[r.get("severity")] if on else 3}">{_status(r.get("severity"), on)}</td>'
                 f'<td data-v="{e(r["owner"])}">{e(r["owner"]) or "-"}</td>')
        if r.get("error"):
            h.append(f'<tr{attrs}>{first}<td colspan="7" data-v="">Could not read {e(r["folder"])}: {e(str(r["error"]))}</td></tr>')
            continue
        if r.get("visibility") is None:
            h.append(f'<tr{attrs}>{first}<td colspan="7" class="m" data-v="-1">No scan yet: <code>marmalade agency run</code></td></tr>')
            continue
        margin = f' <span class="m">&plusmn;{r["margin"] * 100:.0f}</span>' if r.get("margin") else ""
        move, mv = _move(r)
        lead = f'{e(r["leader"])} <span class="m">{_pct(r["leader_visibility"])}</span>' if r.get("leader") else "-"
        nxt = e(report.as_written(r["next"])) if r.get("next") else '<span class="m">-</span>'
        delta = (r["series"][-1] - r["series"][0]) if len(r.get("series") or []) > 1 else 0
        h.append(f'<tr{attrs}>{first}'
                 f'<td data-v="{r["visibility"]:.4f}"><div class="vis">{_bar(r["visibility"])}<span>{_pct(r["visibility"])}{margin}</span></div></td>'
                 f'<td data-v="{delta:.4f}">{spark(r.get("series"), r["name"])}</td><td data-v="{mv or 0}">{move}</td>'
                 f'<td data-v="{e(r.get("leader") or "")}">{lead}</td>'
                 f'<td class="n" data-v="{r["shipped_30d"]}">{r["shipped_30d"]}</td><td class="n" data-v="{r["open_actions"]}">{r["open_actions"]}</td>'
                 f'<td data-v="{e(r.get("next") or "")}">{nxt}</td></tr>')
    h.append('</tbody></table></div><p class="note2">A grey move is within the normal swing between two scans, so it is not a real change. '
             "Trend is visibility on each scan day in the period.</p></section>")

    # Team, pipeline, economics
    if d.get("board") and board.html_(d["board"]):
        h.append(f'<section class="box" id="board" style="margin:0 0 16px">{board.html_(d["board"])}</section>')
    h.append('<section class="grid g2"><div class="box"><div class="bh"><h2>Team</h2><small>open now, shipped in 30 days</small></div>'
             '<div class="scroll"><table class="tbl"><thead><tr><th>Owner</th><th class="n">Clients</th><th class="n">Need attention</th><th class="n">Open</th><th class="n">Shipped</th></tr></thead><tbody>'
             + "".join(f'<tr><td>{e(o["owner"])}</td><td class="n">{o["clients"]}</td><td class="n">{o["attention"]}</td>'
                       f'<td class="n">{o["open_actions"]}</td><td class="n">{o["shipped_30d"]}</td></tr>' for o in d["owners"])
             + "</tbody></table></div></div>")
    h.append(f'<div class="box"><div class="bh"><h2>Pipeline</h2><small>{len(d["pitches"])} prospect snapshot{"s" if len(d["pitches"]) != 1 else ""}</small></div>')
    if d["pitches"]:
        h.append('<div class="scroll"><table class="tbl"><thead><tr><th>Prospect</th><th>Date</th><th class="n">Named in</th><th>AI names most</th></tr></thead><tbody>'
                 + "".join(f'<tr><td><a href="{e(p["link"])}">{e(p.get("name") or p.get("domain", ""))}</a></td>'
                           f'<td class="m">{_day(p["day"]) if p.get("day") else "-"}</td>'
                           f'<td class="n">{f"{p['named']} of {p['answers']}" if p.get("answers") else "-"}</td><td>{e(p.get("leader") or "-")}</td></tr>'
                           for p in d["pitches"]) + "</tbody></table></div>")
    else:
        h.append('<p class="m"><code>marmalade agency pitch prospect.com</code> makes a one-page snapshot for a sales call.</p>')
    h.append("</div></section>")
    h.append('<section class="box"><div class="bh"><h2>Economics</h2><small>this calendar month</small></div><div class="scroll"><table class="tbl">'
             '<thead><tr><th>Client</th><th class="n">Retainer a month</th><th class="n">API spend</th><th class="n">Margin</th><th>Renews</th></tr></thead><tbody>')
    for r in active:
        h.append(f'<tr><td>{e(r["name"])}</td><td class="n">{_money(r["retainer"])}</td><td class="n">${r["spent"]:.2f}</td>'
                 f'<td class="n">{_money(r["retainer"] - r["spent"]) if r["retainer"] else "-"}</td>'
                 f'<td class="m">{e(metrics.date_text(r["renews"])) if r.get("renews") else "-"}</td></tr>')
    h.append(f'<tr><td><b>All active clients</b></td><td class="n"><b>{_money(t["revenue_month"])}</b></td><td class="n"><b>${t["spend_month"]:.2f}</b></td>'
             f'<td class="n"><b>{_money(t["margin_month"]) if t["revenue_month"] else "-"}</b></td><td></td></tr></tbody></table></div>'
             '<p class="note2">Retainers and renewal dates come from agency.toml and never leave this machine. API spend is what each '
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
