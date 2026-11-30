"""One self-contained HTML report, plus CSV export. No build step, no server, no scripts from a CDN."""
import csv
import datetime
import html
import json
import os
import re

from . import layout, metrics, research, score
from .engines import ENGINES

# The Graphite theme: neutral greys, white cards, and one accent, Marmalade orange, for you and the logo.
# Categorical slots, light and dark, checked with a colour-blindness validator against the card surface (#ffffff,
# and #131316 in dark) for neighbouring slots. Slot 1 is always you; competitors get blue, teal and violet. Blue and violet
# are hard to tell apart for some colour-blind readers, so the fourth line is dashed and its swatch hollow: no line
# relies on colour alone, and every line is also labelled at its end.
LIGHT = ["#e26f00", "#3b82f6", "#14b8a6", "#8b5cf6"]
DARK = ["#e26f00", "#3987e5", "#199e70", "#9085e9"]
REPO = "https://github.com/AlexjComeau/marmalade"
# brand/logo-mono.svg: the jar and the wordmark in one colour (currentColor), drawn as shapes so no font is needed.
# The jar is as tall as the small letters and stands on their baseline. The logo is LOGO_W by 148.
LOGO_W = 1160
LOGO_PATHS = ('<path fill="currentColor" fill-rule="evenodd" transform="translate(-14.81 38.74) scale(1.8519)" '
        'd="M17 5h30a4 4 0 0 1 4 4v3a4 4 0 0 1-4 4H17a4 4 0 0 1-4-4V9a4 4 0 0 1 4-4Z M20 20h24a12 12 0 0 1 12 12v17a10 10 0 0 1-10 10H18A10 10 0 0 1 8 49V32a12 12 0 0 1 12-12Z '
        'M19 30.5a2.75 2.75 0 0 0 0 5.5h26a2.75 2.75 0 0 0 0-5.5Z M19 39.5a2.75 2.75 0 0 0 0 5.5h18a2.75 2.75 0 0 0 0-5.5Z M19 48.5a2.75 2.75 0 0 0 0 5.5h10a2.75 2.75 0 0 0 0-5.5Z"/>'
        '<path fill="currentColor" transform="translate(153.39 148)" d="M0 0V-56.75A43.25 43.25 0 0 1 86.5 -56.75V0H61.5V-56.75A18.25 18.25 0 0 0 25 -56.75V0ZM61.5 0V-56.75A43.25 43.25 0 0 1 148 -56.75V0H123V-56.75A18.25 18.25 0 0 0 86.5 -56.75V0Z'
        'M260.5 -50A50 50 0 1 1 160.5 -50A50 50 0 1 1 260.5 -50ZM235.5 -50A25 25 0 1 0 185.5 -50A25 25 0 1 0 235.5 -50ZM235.5 -100H260.5V0H235.5Z'
        'M280.5 0V-56.75A43.25 43.25 0 0 1 357.83 -83.38L338.13 -67.99A18.25 18.25 0 0 0 305.5 -56.75V0Z'
        'M363.33 0V-56.75A43.25 43.25 0 0 1 449.83 -56.75V0H424.83V-56.75A18.25 18.25 0 0 0 388.33 -56.75V0ZM424.83 0V-56.75A43.25 43.25 0 0 1 511.33 -56.75V0H486.33V-56.75A18.25 18.25 0 0 0 449.83 -56.75V0Z'
        'M623.83 -50A50 50 0 1 1 523.83 -50A50 50 0 1 1 623.83 -50ZM598.83 -50A25 25 0 1 0 548.83 -50A25 25 0 1 0 598.83 -50ZM598.83 -100H623.83V0H598.83ZM643.83 -148H668.83V0H643.83Z'
        'M781.33 -50A50 50 0 1 1 681.33 -50A50 50 0 1 1 781.33 -50ZM756.33 -50A25 25 0 1 0 706.33 -50A25 25 0 1 0 756.33 -50ZM756.33 -100H781.33V0H756.33Z'
        'M893.83 -50A50 50 0 1 1 793.83 -50A50 50 0 1 1 893.83 -50ZM868.83 -50A25 25 0 1 0 818.83 -50A25 25 0 1 0 868.83 -50ZM868.83 -148H893.83V0H868.83Z'
        'M1005.69 -42L932.65 -42A25 25 0 0 0 974.01 -32.32L991.69 -14.64A50 50 0 1 1 1005.69 -42ZM980.02 -58A25 25 0 0 0 932.65 -58Z"/>')
LOGO = f'<svg viewBox="0 0 {LOGO_W} 148" role="img" aria-label="Marmalade">{LOGO_PATHS}</svg>'

CSS = """
:root{--page:#fafafa;--surface:#ffffff;--ink:#09090b;--ink2:#52525b;--muted:#71717a;--grid:#e4e4e7;--axis:#d4d4d8;--accent:#e26f00;--accent-text:#c2410c;--bar:#909099;
--s1:%s;--s2:%s;--s3:%s;--s4:%s;--good:#15803d;--bad:#dc2626;--good-bg:#dcfce7;--bad-bg:#fee2e2;--chip:#f4f4f5;--shadow:0 1px 2px rgba(9,9,11,.05)}
@media (prefers-color-scheme:dark){:root{--page:#09090b;--surface:#131316;--ink:#fafafa;--ink2:#a1a1aa;--muted:#8b8b94;--grid:#27272a;--axis:#3f3f46;--accent-text:#fb923c;--bar:#62626c;
--s1:%s;--s2:%s;--s3:%s;--s4:%s;--good:#4ade80;--bad:#f87171;--good-bg:rgba(74,222,128,.13);--bad-bg:rgba(248,113,113,.15);--chip:#1f1f23;--shadow:none}}
*{box-sizing:border-box}body{margin:0;background:var(--page);color:var(--ink);font:15px/1.5 -apple-system,BlinkMacSystemFont,"Segoe UI",Helvetica,Arial,sans-serif;
-webkit-font-smoothing:antialiased;font-feature-settings:"tnum" 1}
main{max-width:1040px;margin:0 auto;padding:32px 16px 64px}h1{font-size:30px;font-weight:700;margin:0 0 4px;letter-spacing:-.7px}h2{font-size:18px;font-weight:650;margin:44px 0 6px;letter-spacing:-.3px}
.sub{color:var(--ink2);margin:0 0 20px}.note{color:var(--muted);font-size:13px;margin:0 0 12px}
.card{background:var(--surface);border:1px solid var(--grid);border-radius:14px;padding:16px;box-shadow:var(--shadow)}
.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:12px}
.tile .k{color:var(--ink2);font-size:13px}.tile .d.up{color:var(--good)}.tile .d.down{color:var(--bad)}.tile .v{font-size:40px;font-weight:700;letter-spacing:-1.4px;line-height:1.15}.tile .d{font-size:13px;color:var(--ink2)}.tile .v .d{font-weight:400;letter-spacing:0}
.up{color:var(--good)}.down{color:var(--bad)}
.scroll{overflow-x:auto}table{border-collapse:collapse;width:100%%;font-size:14px}th{text-align:left;color:var(--ink2);font-weight:500;font-size:12.5px;padding:6px 10px 6px 0;border-bottom:1px solid var(--axis);white-space:nowrap}
td{padding:7px 10px 7px 0;border-bottom:1px solid var(--grid);vertical-align:top}td.n,th.n{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
.bar{display:inline-block;height:8px;border-radius:0 4px 4px 0;background:var(--bar);vertical-align:middle;min-width:2px}.bar.me{background:var(--s1)}
.barcell{width:28%%;min-width:100px}.you{font-size:11px;background:var(--chip);border:1px solid var(--grid);border-radius:999px;padding:0 7px;margin-left:6px;color:var(--ink2)}
.chip{display:inline-block;font-size:11.5px;background:var(--chip);color:var(--ink2);border:1px solid var(--grid);border-radius:999px;padding:0 8px;white-space:nowrap}.chip.good{background:var(--good-bg);color:var(--good);border-color:transparent}.chip.bad{background:var(--bad-bg);color:var(--bad);border-color:transparent}td.topic{min-width:10em}.nw{white-space:nowrap}.chart{overflow-x:auto}.chart svg{min-width:600px}
.legend{display:flex;flex-wrap:wrap;gap:14px;font-size:13px;color:var(--ink2);margin:0 0 6px}.legend i{display:inline-block;width:10px;height:10px;border-radius:50%%;margin-right:6px}
i.ring{background:transparent!important;box-shadow:inset 0 0 0 2px var(--s4)}
svg text{font:12px -apple-system,BlinkMacSystemFont,"Segoe UI",Helvetica,Arial,sans-serif;fill:var(--muted)}svg .lab{fill:var(--ink2)}
#tip{position:absolute;pointer-events:none;background:var(--surface);border:1px solid var(--axis);border-radius:8px;padding:8px 10px;font-size:13px;display:none;box-shadow:0 4px 14px rgba(0,0,0,.12);white-space:nowrap}
#tip b{display:block;margin-bottom:2px}#tip i{display:inline-block;width:8px;height:8px;border-radius:50%%;margin-right:6px}
details{margin-top:6px}summary{cursor:pointer;color:var(--ink2);font-size:13px}pre{white-space:pre-wrap;background:var(--chip);border-radius:8px;padding:10px;font-size:12.5px;margin:6px 0 0}
mark{background:var(--chip);color:inherit;border-radius:3px;padding:0 3px;font-weight:600}mark.me{box-shadow:inset 0 -2px 0 var(--s1)}
.map th.tcol{white-space:normal;min-width:76px;vertical-align:bottom}.map tr.untracked td:first-child{color:var(--ink2)}tr.q>td{border-bottom:0;padding-bottom:2px}tr.arow>td{padding-top:0}tr.arow>td>details{position:sticky;left:0;max-width:min(100%%,calc(100vw - 66px))}td.who{min-width:200px}.who .me{color:var(--accent-text);font-weight:600}.who .also{color:var(--ink2);font-size:12.5px;margin-top:2px}
.ans{border:1px solid var(--grid);border-radius:12px;padding:14px 18px;margin:10px 0 4px;background:var(--page)}
.ah{display:flex;flex-wrap:wrap;align-items:center;gap:6px;margin:0 0 10px}.ah b{font-size:14px;margin-right:6px}.ah .note{margin:0}
.chip.me{border-color:var(--accent);color:var(--accent-text)}.chip.x{background:transparent;border-style:dashed}
.ab{font-size:14px;line-height:1.6;color:var(--ink)}.ab>p,.ab>ul,.ab>.item{max-width:78ch;overflow-wrap:anywhere}.ab p{margin:0 0 .6em}
.ab .h{font-weight:650;margin:1em 0 .3em}.ab>:first-child{margin-top:0}.ab .item{margin:.75em 0 .5em}.ab .it{margin:0 0 .15em}.ab .num{color:var(--muted)}
.ab ul{margin:.15em 0 .7em;padding-left:1.3em}.ab li{margin:.15em 0}.ab li::marker{color:var(--muted)}
.ab table{width:auto;font-size:13px;margin:.3em 0 1em}.ab th{white-space:normal;min-width:7em}.ab td,.ab th{padding:5px 16px 5px 0}.ab td:first-child{white-space:nowrap}
.ab .snip,.ab .cells{color:var(--muted);font-size:12.5px}.ab .cut{color:var(--muted);font-size:12.5px;font-style:italic}
.ans .src{font-size:12.5px;color:var(--muted);margin-top:8px}.ans .src a{color:var(--ink2);text-decoration:none;border-bottom:1px solid var(--grid)}
.alert{border-left:3px solid var(--bad);padding:10px 14px;margin:0 0 16px}.alert div{margin:2px 0}
.brand{display:inline-block;color:var(--accent);margin:0 0 22px}.brand svg{display:block;height:22px;width:auto}
.headline{font-size:20px;font-weight:500;line-height:1.45;margin:0 0 20px;max-width:760px;letter-spacing:-.2px}.tile .v.quiet{font-size:22px;letter-spacing:0;padding:8px 0 4px}
.first{margin-top:12px}.first ol{margin:8px 0 6px;padding-left:22px}.first li{margin:4px 0;overflow-wrap:anywhere}.first a{color:var(--accent-text);font-size:13px}
a{color:inherit}footer{margin-top:48px;color:var(--muted);font-size:13px}.wrap{word-break:break-word}
.client{font-size:15px;color:var(--ink2);margin:-8px 0 12px}.filters{display:flex;flex-wrap:wrap;gap:10px 14px;align-items:center;margin:0 0 8px}.grp{display:flex;flex-wrap:wrap;gap:6px;align-items:center}.lbl{font-size:12px;color:var(--muted)}.tog{font:inherit;font-size:11.5px;background:var(--chip);color:var(--ink2);border:1px solid var(--grid);border-radius:999px;padding:1px 9px;cursor:pointer}.tog[aria-pressed="false"]{opacity:.45;text-decoration:line-through}.tog:focus-visible,.find:focus-visible{outline:2px solid var(--accent);outline-offset:2px}.find{font:inherit;font-size:13px;padding:5px 10px;border:1px solid var(--grid);border-radius:8px;background:var(--surface);color:var(--ink);min-width:230px}.hide{display:none}#count{font-size:12.5px;color:var(--muted);margin:0 0 8px;min-height:1.2em}.quote{margin:0 0 14px;padding:0 0 0 14px;border-left:3px solid var(--s1)}.quote:last-child{margin-bottom:0}.quote p{margin:0 0 3px}.quote cite{font-style:normal;font-size:12.5px;color:var(--muted)}
""" % (*LIGHT, *DARK)

e = html.escape
pct = lambda v: "-" if v is None else f"{v * 100:.0f}%"
# One line each under the leaderboard and the who-is-asking split, the same in the HTML and the Markdown.
SOV_NOTE = "Share of voice is each brand's part of all the times a tracked brand is named, so the column adds up to 100%."
WHO_NOTE = "The same need, asked in plain words or in expert terms, can get different answers."


def _delta(now, before, lower_is_better=False, points=True, noise=None):
    """How a tile moved against the period before: nothing on the first scan, a plain "within the normal swing"
    for a move smaller than `noise`, and a coloured up or down otherwise. `points` says the values are shares."""
    if before is None or now is None:              # the first scan has nothing to compare with: say nothing
        return ""
    d = (now - before) * (100 if points else 1)
    if abs(d) < 0.05:
        return '<span class="d">same as the period before</span>'
    if noise and abs(now - before) <= noise:           # too small a move to tell from the normal swing between scans
        return f'<span class="d">{"+" if d > 0 else ""}{d:.1f} points vs the period before, within the normal swing between scans</span>'
    good = (d < 0) if lower_is_better else (d > 0)
    unit = " points" if points else ""
    return f'<span class="d {"up" if good else "down"}">{"+" if d > 0 else ""}{d:.1f}{unit} vs the period before</span>'


def _day(iso):
    """2026-10-31 -> "31 Oct", for an axis or a table inside one report period."""
    d = datetime.date.fromisoformat(iso)
    return f"{d.day} {d:%b}"


def _trend(m):
    rows, names = m["trend"], m["trend_names"]
    if len(rows) < 2:
        return '<p class="note">The trend appears after two scans.</p>'
    W, H, L, R, T, B = 960, 260, 40, 120, 12, 28
    top = max(0.2, max(r.get(n, 0) for r in rows for n in names))
    top = min(1.0, (int(top * 10) + 1) / 10)
    x = lambda i: L + (W - L - R) * i / (len(rows) - 1)
    y = lambda v: T + (H - T - B) * (1 - v / top)
    out = [f'<svg id="trend" viewBox="0 0 {W} {H}" width="100%" role="img" aria-label="Share of answers naming each brand, by scan day">']
    for k in range(0, int(top * 10) + 1, max(1, int(top * 10) // 4)):
        v = k / 10
        out.append(f'<line x1="{L}" x2="{W - R}" y1="{y(v):.1f}" y2="{y(v):.1f}" stroke="var(--grid)"/><text x="{L - 8}" y="{y(v) + 4:.1f}" text-anchor="end">{k * 10}%</text>')
    for i in sorted({0, len(rows) // 2, len(rows) - 1}):
        out.append(f'<text x="{x(i):.1f}" y="{H - 8}" text-anchor="middle">{e(_day(rows[i]["day"]))}</text>')
    ends = []
    for s, name in enumerate(names):
        pts = " ".join(f"{x(i):.1f},{y(r.get(name, 0)):.1f}" for i, r in enumerate(rows))
        dash = ' stroke-dasharray="7 5"' if s == 3 else ""
        out.append(f'<polyline points="{pts}" fill="none" stroke="var(--s{s + 1})" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"{dash}/>')
        ly = y(rows[-1].get(name, 0))
        out.append(f'<circle cx="{x(len(rows) - 1):.1f}" cy="{ly:.1f}" r="4" fill="var(--s{s + 1})" stroke="var(--surface)" stroke-width="2"/>' if s != 3 else
                   f'<circle cx="{x(len(rows) - 1):.1f}" cy="{ly:.1f}" r="3.5" fill="var(--surface)" stroke="var(--s4)" stroke-width="2"/>')
        ends.append([ly, name])
    ends.sort()
    for i in range(1, len(ends)):                      # keep end labels from sitting on each other
        ends[i][0] = max(ends[i][0], ends[i - 1][0] + 14)
    for ly, name in ends:
        out.append(f'<text class="lab" x="{W - R + 10}" y="{ly + 4:.1f}">{e(name[:16])}</text>')
    out.append(f'<line id="cross" x1="0" x2="0" y1="{T}" y2="{H - B}" stroke="var(--axis)" style="display:none"/></svg>')
    legend = "".join(f'<span><i{" class=\"ring\"" if s == 3 else ""} style="background:var(--s{s + 1})"></i>{e(n)}</span>' for s, n in enumerate(names))
    data = json.dumps({"rows": rows, "names": names, "L": L, "R": R, "W": W}).replace("<", "\\u003c")     # a name with </script> in it stays inside the script
    js = """<script>(function(){var d=%s,svg=document.getElementById('trend'),tip=document.getElementById('tip'),cross=document.getElementById('cross');
svg.addEventListener('mousemove',function(ev){var b=svg.getBoundingClientRect(),px=(ev.clientX-b.left)/b.width*d.W,n=d.rows.length-1,
i=Math.max(0,Math.min(n,Math.round((px-d.L)/(d.W-d.L-d.R)*n))),r=d.rows[i],cx=d.L+(d.W-d.L-d.R)*i/n;
cross.setAttribute('x1',cx);cross.setAttribute('x2',cx);cross.style.display='';
tip.innerHTML='<b>'+r.day+'</b>'+d.names.map(function(n,s){return '<div><i'+(s===3?' class="ring"':'')+' style="background:var(--s'+(s+1)+')"></i>'+n.replace(/</g,'&lt;')+': '+Math.round((r[n]||0)*100)+'%%</div>'}).join('');
tip.style.display='block';tip.style.left=(ev.pageX+14)+'px';tip.style.top=(ev.pageY-10)+'px'});
svg.addEventListener('mouseleave',function(){tip.style.display='none';cross.style.display='none'})})();</script>""" % data
    return f'<div class="legend">{legend}</div>' + "".join(out) + js


def _jev(model):
    """'typesafe/jev-1.14-20261014' -> 'Jev 1.14'."""
    v = re.search(r"jev-(\d+(?:\.\d+)*)", model or "")
    return f"Jev {v.group(1)}" if v else "Jev"


def _map(cm):
    """The competitor map: for each brand, the share of answers in each topic that name it, shaded by size."""
    cols = cm["topics"]
    out = ['<div class="card scroll"><table class="map"><tr><th>Brand</th>' + "".join(f'<th class="n tcol">{e(t)}</th>' for t in cols)
           + '<th class="n tcol">All topics</th></tr>']
    for r in cm["rows"]:
        tint = "var(--s1)" if r["own"] else "var(--bar)"
        cell = lambda v: f'<td class="n" style="background:color-mix(in srgb,{tint} {round(min(v, 1) * 55)}%,transparent)">{pct(v)}</td>'
        name = e(r["brand"]) + ('<span class="you">you</span>' if r["own"] else "") + ("" if r["tracked"] else ' <span class="chip x">not tracked</span>')
        out.append(f'<tr{"" if r["tracked"] else " class=" + chr(34) + "untracked" + chr(34)}><td>{name}</td>' + "".join(cell(r["share"][t]) for t in cols) + cell(r["all"]) + "</tr>")
    return "".join(out) + "</table></div>"


def _n(n, word):
    """1 answer, 2 answers."""
    return f"{n:,} {word}" + ("" if n == 1 else "s")


def _date(iso):
    return metrics.date_text(iso)


def _when(m):
    """When the answers were asked: the one scan day, or the first and last scan day in the period."""
    days = sorted(r["day"] for r in m.get("trend") or [])
    if not days:
        return f"from {_date(m['from'])} to {_date(m['to'])}"
    if len(days) == 1:
        return f"on {_date(days[0])}"
    first = _date(days[0])
    return f"from {first.rsplit(' ', 1)[0] if days[0][:4] == days[-1][:4] else first} to {_date(days[-1])}"


def _ordinal(n):
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def _share(v):
    """A share for a sentence: "under 1%" rather than a 0% that is not zero."""
    return "under 1%" if 0 < v < 0.005 else pct(v)


def _either(terms):
    """["Shopify"] -> Shopify, ["Palantir Foundry", "Foundry"] -> Palantir Foundry or Foundry."""
    return terms[0] if len(terms) == 1 else ", ".join(terms[:-1]) + " or " + terms[-1]


def _names(names, cap=3):
    """["A"] -> A, ["A", "B"] -> A and B, more -> A, B and 2 others."""
    if len(names) > cap:
        names = names[:cap - 1] + [f"{len(names) - cap + 1} others"]
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def headline(m):
    """The report in one sentence: how often AI named you, where that puts you, and who it named most.
    Ties are said as ties, and a share that rounds to 0% but is not zero says "under 1%"."""
    me, board = m["me"], m["board"]
    if not me.get("answers"):
        return "No answers to report yet."
    mine = me.get("visibility") or 0
    rivals = [b_ for b_ in board if not b_["own"]]      # the other tracked brands, the competitors
    same = lambda a_, b_: abs(a_ - b_) < 1e-9
    if not me.get("named"):
        out = f"AI named {m['brand']} in none of the {_n(me['answers'], 'answer')}."
    else:
        above = sum(1 for r in rivals if r["visibility"] > mine and not same(r["visibility"], mine))
        tied = any(same(r["visibility"], mine) for r in rivals)
        out = f"AI named {m['brand']} in {_share(mine)} of {_n(me['answers'], 'answer')}" + (
            f", {'joint ' if tied else ''}{_ordinal(above + 1)} of the {len(board)} brands you track." if rivals else ".")
    top = max((r["visibility"] for r in rivals), default=0)
    leaders = [r["brand"] for r in rivals if top and same(r["visibility"], top)]
    verb = "was" if len(leaders) == 1 else "were"
    if leaders and top > mine and not same(top, mine):
        out += f" {_names(leaders)} {verb} named most, in {_share(top)}{'' if len(leaders) == 1 else ' each'}."
    elif leaders and me.get("named") and same(top, mine):
        out += f" {_names(leaders)} {verb} named as often."
    elif me.get("named") and rivals:
        out += " No competitor you track was named more often."
    return out


def _bar(v, top, me=False, tip=""):
    w = 0 if not top else max(0.0, v / top) * 100
    return f'<span class="bar{" me" if me else ""}" style="width:{w:.1f}%" title="{e(tip)}"></span>'


_marked = layout.marked                  # kept so tests can reach layout.marked through report


def _link(u):
    """A cited page as a short link. Anything that is not a web address stays plain text."""
    if not u.lower().startswith(("http://", "https://")):
        return e(u)
    return f'<a href="{e(u)}" rel="noopener noreferrer" target="_blank">{e(research._short(u))}</a>'


def _answers(prompt, m):
    """The latest scan's answers to one question, each in its own card. A card shows the tracked brands the answer
    names and the untracked names the engines keep listing, then the answer laid out to read, then what the engine
    searched for and which pages it cites."""
    rows = (m.get("latest") or {}).get("answers", {}).get(prompt) or []
    if not rows:
        return ""
    label = lambda x: ENGINES.get(x, {}).get("label", x)
    roster, others = m.get("roster") or [], [u["name"] for u in m.get("untracked") or []]
    known = roster + [{"name": n, "aliases": [], "own": False, "untracked": True} for n in others]     # helps find tables
    parts = []
    for a in sorted(rows, key=lambda a: label(a["engine"])):
        chips = "".join(f'<span class="chip{" me" if b == m["brand"] else ""}">{e(b)}</span>' for b in a["brands"])
        listed = score.names_in_lists(a["text"]) if others else set()
        extra = [n for n in others if n in listed]
        chips += (f'<span class="note">also names</span>' + "".join(f'<span class="chip x">{e(n)}</span>' for n in extra[:6])) if extra else ""
        chips = chips or '<span class="note">names no brand you track</span>'
        searched = f'<div class="src">Searched for: {e("; ".join(a["queries"][:6]))}</div>' if a.get("queries") else ""
        cited = f'<div class="src">Cites: {" &middot; ".join(_link(u) for u in a["urls"])}</div>' if a["urls"] else ""
        cut = '<p class="cut">Shortened here. <code>marmalade export</code> writes every answer in full.</p>' if a.get("cut") else ""
        parts.append(f'<div class="ans" data-engine="{e(a["engine"])}"><div class="ah"><b>{e(label(a["engine"]))}</b>{chips}</div>'
                     f'<div class="ab">{layout.answer_html(a["text"], known)}{cut}</div>{searched}{cited}</div>')
    return f'<details><summary>Read {"the answer" if len(rows) == 1 else f"the {len(rows)} answers"} from {e(_date(m["latest"]["day"]))}</summary>{"".join(parts)}</details>'


def _filters(m):
    """The bar above the Questions table: toggles for each topic, persona and engine with two or more values, a search
    box over the questions and their answers, and a count. Plain buttons and an input, so it works with a keyboard and
    a screen reader; FILTER_JS does the showing and hiding, and without scripts the table is simply whole."""
    if len(m["prompts"]) < 2:
        return ""
    label = lambda x: ENGINES.get(x, {}).get("label", x)
    groups = [("topic", "Topic", list(dict.fromkeys(p["topic"] for p in m["prompts"]))),
              ("persona", "Asked as", list(dict.fromkeys(p.get("persona") or "" for p in m["prompts"] if p.get("persona")))),
              ("engine", "Engine", [x["engine"] for x in m.get("engines") or []])]
    out = []
    for kind, name, values in groups:
        if len(values) < 2:
            continue
        shown = (lambda v: label(v)) if kind == "engine" else (lambda v: v.replace("_", " ").capitalize() if kind == "persona" else v)
        out.append(f'<div class="grp"><span class="lbl">{name}</span>' + "".join(
            f'<button type="button" class="tog" aria-pressed="true" data-k="{kind}" data-v="{e(v)}">{e(shown(v))}</button>' for v in values) + "</div>")
    out.append('<div class="grp"><input class="find" type="search" id="find" placeholder="Search questions and answers" aria-label="Search questions and answers">'
               '<button type="button" class="tog" id="reset">Show all</button></div>')
    return '<div class="filters" id="filters">' + "".join(out) + '</div><p id="count" aria-live="polite"></p>'


# Vanilla, inline, no network: toggles narrow the Questions table by topic, persona and engine, and the search box matches
# the question row and the answers under it. An answer card from an engine that is switched off is hidden with its row's
# other cards; a row stays when any of its engines is on.
FILTER_JS = """<script>(function(){var bar=document.getElementById('filters');if(!bar)return;var find=document.getElementById('find'),count=document.getElementById('count'),
rows=[].slice.call(document.querySelectorAll('tr.qr')),togs=[].slice.call(bar.querySelectorAll('.tog[data-k]'));
function on(kind){var s={},all=true;togs.forEach(function(b){if(b.getAttribute('data-k')===kind){var v=b.getAttribute('aria-pressed')!=='false';s[b.getAttribute('data-v')]=v;if(!v)all=false}});return {set:s,all:all}}
function apply(){var t=on('topic'),p=on('persona'),g=on('engine'),q=find.value.trim().toLowerCase(),shown=0;
rows.forEach(function(r){var a=r.nextElementSibling,arow=a&&a.classList.contains('arow')?a:null,ok=true;
if(!t.all&&t.set[r.getAttribute('data-topic')]===false)ok=false;
if(ok&&!p.all&&p.set[r.getAttribute('data-persona')]===false)ok=false;
var eng=(r.getAttribute('data-engines')||'').split(' ').filter(Boolean);
if(ok&&!g.all&&eng.length&&!eng.some(function(x){return g.set[x]!==false}))ok=false;
var text=r.textContent.toLowerCase();
if(arow){[].slice.call(arow.querySelectorAll('.ans')).forEach(function(c){var off=!g.all&&g.set[c.getAttribute('data-engine')]===false;c.classList.toggle('hide',off);if(!off)text+=' '+c.textContent.toLowerCase()})}
if(ok&&q&&text.indexOf(q)<0)ok=false;
r.classList.toggle('hide',!ok);if(arow)arow.classList.toggle('hide',!ok);if(ok)shown++});
count.textContent=shown===rows.length&&!q?'':'Showing '+shown+' of '+rows.length+' questions'}
togs.forEach(function(b){b.addEventListener('click',function(){b.setAttribute('aria-pressed',b.getAttribute('aria-pressed')==='false'?'true':'false');apply()})});
find.addEventListener('input',apply);
document.getElementById('reset').addEventListener('click',function(){togs.forEach(function(b){b.setAttribute('aria-pressed','true')});find.value='';apply();find.focus()});
})();</script>"""


def _who(p):
    """The tracked brands the answers to one question name, most named first, you in orange; then the names
    the answers list that you do not track yet."""
    named, also = p.get("named") or [], p.get("also") or []
    if not named and not also:
        return '<span class="note">nobody</span>'
    shown = ", ".join(f'<span class="{"me" if r["own"] else ""}">{e(r["brand"])}</span> <span class="note">{pct(r["visibility"])}</span>' for r in named[:4])
    shown = (shown + (f' <span class="note">and {len(named) - 4} more</span>' if len(named) > 4 else "")) or '<span class="note">none you track</span>'
    return shown + (f'<div class="also">also named: {", ".join(e(n) for n in also)}</div>' if also else "")


def _num(v):
    return "-" if v is None else f"{v:,}"


def _demand_note(d):
    try:
        checked = metrics.date_text(d["checked"])
    except ValueError:
        checked = d["checked"]
    return f"Search volumes are estimates from DataForSEO, a keyword data provider, for searches in {e(metrics.COUNTRIES.get(str(d['location']).upper(), d['location']))}, fetched through Treg on {e(checked)}."


def covers(m):
    """What the answers cover, in a sentence. It says how many of your questions and engines a scan used, and the market."""
    c = m.get("coverage") or {}
    if not c or not m.get("answers"):
        return ""
    who = "asked as " + metrics.market(c["country"], c["language"]) + ("" if c["repeats"] <= 1 else f", {c['repeats']} times each")
    part = ([f"{c['asked']} of your {c['questions']} questions"] if c["asked"] < c["questions"] else []) + (
        [f"{c['engines']} of your {c['engines_set']} engines"] if c["engines"] < c["engines_set"] else [])
    n = m.get("niche") or {}
    lean = ""
    if n.get("in") and n.get("out") is not None and n["in"]["questions"] > 2 * ((n.get("out") or {}).get("questions") or 0):
        lean = f" {n['in']['questions']} of the {n['in']['questions'] + ((n.get('out') or {}).get('questions') or 0)} questions name {_either(n['terms'])}, so the numbers lean toward that niche."
    elif n.get("in") and not n.get("out"):
        lean = f" Every question asked names {_either(n['terms'])}."
    if part:
        return f"These answers cover {' on '.join(part)}, {who}. The numbers describe these questions only.{lean}"
    return f"Every question was {who}.{lean}"


def _niche(m):
    """Your numbers on the questions that name your niche, and on the rest."""
    n = m.get("niche") or {}
    if not (n.get("in") and n.get("out")) or n["in"]["answers"] < 3 or n["out"]["answers"] < 3:
        return ""
    name = _either(n["terms"])
    rows = "".join(f'<tr><td>{label}</td><td class="n">{x["questions"]}</td><td class="n">{pct(x["visibility"])}</td><td class="n">{x["answers"]}</td></tr>'
                   for label, x in ((f"Questions that name {e(name)}", n["in"]), ("Questions that do not", n["out"])))
    how = (f'{e(name)} is in most of your questions, so it is read as your niche: set <code>niche</code> under [brand] in marmalade.toml to change it. '
           if n["detected"] else "")
    return (f'<h2>Your niche and the rest</h2><p class="note">A question that names your niche is where a smaller brand gets named; the rest shows '
            f'how you do when buyers leave it out. {how}</p><div class="card scroll"><table><tr><th>Kind of question</th><th class="n">Questions</th>'
            f'<th class="n">Visibility</th><th class="n">Answers</th></tr>{rows}</table></div>')


def _also_tile(m):
    """With no competitor tracked, a position among the brands you track is always 1: show who else is named most instead."""
    rows = [r for r in (m.get("map") or {}).get("rows", []) if not r["tracked"]]
    top = max(rows, key=lambda r: r["all"], default=None)
    if not top:
        return '<div class="card tile"><div class="k">Competitors</div><div class="v quiet">none tracked</div><div class="d">and the answers name no one else often</div></div>'
    return (f'<div class="card tile"><div class="k">Named most after you</div><div class="v">{e(top["brand"])}</div>'
            f'<div class="d">in {pct(top["all"])} of answers, not tracked yet</div></div>')


def render(m, actions, site, demo=False, title=""):
    """The whole report as one HTML page -> str. `m` is metrics.compute, `actions` is the plan, `site` is the site
    check (or None to leave that section out), `demo` adds a "Demo data" label and `title` is the line under the
    heading from `[report] title`, such as a client's name."""
    me, before = m["me"], m["before"] or {}
    demand_ = m.get("demand")
    top = max((s["visibility"] for s in m["board"]), default=0) or 1
    h = [f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{e(m["brand"])} on the AI shortlist</title><style>{CSS}</style></head><body><main><div id="tip"></div>']
    h.append(f'<a class="brand" href="{REPO}">{LOGO}</a>')
    h.append(f'<h1>{e(m["brand"])} on the AI shortlist</h1>' + (f'<p class="client">{e(title)}</p>' if title else "") + '<p class="sub">{_n(m["answers"], "answer")} to {_n(m["prompts_n"], "question")} '
             f'across {_n(m["engines_n"], "engine")}, {e(_when(m))}.' + (' <span class="chip">Demo data, not real brands</span>' if demo else "") + "</p>")
    h.append(f'<p class="headline">{e(headline(m))}</p>')
    if covers(m):
        h.append(f'<p class="note">{e(covers(m))}</p>')
    if m.get("alerts"):
        h.append('<div class="card alert"><b>Needs a look</b>' + "".join(f"<div>{e(a)}</div>" for a in m["alerts"])
                 + '<div class="note" style="margin-top:8px">This list appears when a question is lost on 3 or more engines, visibility falls by more than 5 points and more than the normal swing between scans, answers contradict facts.md, or an engine fails on half or more of its questions.</div></div>')
    noise = None
    if me.get("margin") is not None and before.get("margin") is not None:
        noise = (me["margin"] ** 2 + before["margin"] ** 2) ** 0.5
    band = f' <span class="d">plus or minus {me["margin"] * 100:.0f} points</span>' if me.get("margin") else ""
    overlap = (f'<div class="d">Of the {me["named_any"]} answers that named any tracked brand, {me["named"] / me["named_any"] * 100:.0f}% named you.</div>'
               if me.get("named_any") and m.get("rivals_n") else "")
    h.append('<div class="tiles">'
             f'<div class="card tile"><div class="k">Visibility</div><div class="v">{pct(me["visibility"])}{band}</div><div class="d">of answers name you</div>{_delta(me["visibility"], before.get("visibility"), noise=noise)}{overlap}</div>'
             f'<div class="card tile"><div class="k">Citation share</div><div class="v">{pct(me["citation"])}</div><div class="d">of answers cite your site</div>{_delta(me["citation"], before.get("citation"))}</div>'
             + (f'<div class="card tile"><div class="k">Average position</div>{f'<div class="v quiet">{"not named in this period" if before.get("position") is not None else "not named yet"}</div>' if me["position"] is None else f'<div class="v">{me["position"]:.1f}</div>'}<div class="d">among tracked brands, when named</div>{_delta(me["position"], before.get("position"), True, False)}</div>'
                if m.get("rivals_n", 1) else _also_tile(m)) + '</div>')
    how = ("Visibility is the share of answers that name you. Citation share is the share of answers that link to your site. "
           "The plus or minus range is how far a share can move by chance with this many answers, so a move inside it is not a real change.")
    if (m.get("jev") or {}).get("graded"):
        how += (f" Jev is a model from TypeSafe that grades every answer naming a tracked brand: which brands it really means, how it describes them, "
                f"which one it recommends, and whether it gets your facts right.")
    h.append(f'<p class="note" style="margin-top:12px"><b>How to read this.</b> {e(how)}</p>')
    todo = [a for a in actions if a["status"] not in ("shipped", "worked", "no_change", "skipped", "stale")][:3]
    if todo:
        h.append('<div class="card first"><b>Do these first</b><ol>' + "".join(
            f'<li>{e(a["title"])} <span class="chip">{e(research.KIND_LABEL[a["kind"]])}</span>'
            + (f' <span class="note">{e(a["status"].replace("_", " "))}</span>' if a["status"] != "open" else "") + "</li>" for a in todo)
            + '</ol><a href="#plan">The whole plan, with instructions for your agent for each action</a></div>')
    if m.get("stability"):
        h.append(f'<p class="note" style="margin-top:10px">Each question was asked more than once per scan. For {m["stability"]["agree"] * 100:.0f}% of the {_n(m["stability"]["groups"], "repeated question")}, every repeat agreed on whether you were named.</p>')
    c = m.get("changes")
    if c:
        engine = lambda x: ENGINES.get(x, {}).get("label", x)
        items = []
        for label, key, tone in (("Gained", "gained", "good"), ("Lost", "lost", "bad")):
            for x in c[key][:6]:
                items.append(f'<tr><td><span class="chip {tone}">{label}</span></td><td class="wrap">{e(x["prompt"])}</td><td>{e(engine(x["engine"]))}</td></tr>')
        for u in c["new_own_pages"][:4]:
            items.append(f'<tr><td><span class="chip">First citation</span></td><td class="wrap">{e(u)}</td><td>your page</td></tr>')
        for s_ in c["new_sources"][:3]:
            items.append(f'<tr><td><span class="chip">New source</span></td><td class="wrap">{e(s_["url"])}</td><td>{_n(s_["answers"], "answer")}</td></tr>')
        h.append(f'<h2>Since the last scan</h2><p class="note">{e(_date(c["day"]))} against {e(_date(c["previous"]))}: {len(c["gained"])} gained, {len(c["lost"])} lost. Gained is a question that an engine now answers with your name and did not in the previous scan. Lost is the reverse.</p>')
        if items:
            h.append('<div class="card scroll"><table><tr><th>Change</th><th>Question or page</th><th>Where</th></tr>' + "".join(items) + "</table></div>")
    if len(m["trend"]) >= 2:
        h.append(f'<h2>Share of answers over time</h2><p class="note">How often each brand is named, per scan day. You and your three most-named competitors.</p><div class="card chart">{_trend(m)}</div>')
    elif m["answers"]:
        h.append('<p class="note" style="margin-top:12px">The trend over time starts with your next scan.</p>')

    h.append('<h2>Leaderboard</h2><p class="note">' + ('Every tracked brand, by share of answers that name it. ' + SOV_NOTE if m.get("rivals_n", 1) else
             'You track no competitors yet, so this shows only you. The competitor map below lists who else the answers name. '
             'Track one with <code>marmalade add-competitor "NAME"</code>.')
             + '</p><div class="card scroll"><table><tr><th>#</th><th>Brand</th><th class="barcell"></th><th class="n">Visibility</th><th class="n">Share of voice</th><th class="n">Citation share</th><th class="n">Avg position</th>')
    judged = any(s.get("judged") for s in m["board"])
    h.append(('<th class="n" title="Share of graded answers that recommend it first">Recommended</th><th class="n" title="Share of its graded mentions that are favourable">Favourable</th>' if judged else "") + "</tr>")
    for i, s in enumerate(m["board"], 1):
        you = '<span class="you">you</span>' if s["own"] else ""
        pos = "-" if s["position"] is None or not m.get("rivals_n", 1) else f'{s["position"]:.1f}'
        sov = pct(s.get("sov")) if m.get("rivals_n", 1) else "-"      # with you the only tracked brand, it is always 100%
        extra = f'<td class="n">{pct(s.get("recommended"))}</td><td class="n">{pct(s.get("positive"))}</td>' if judged else ""
        h.append(f'<tr><td class="n">{i}</td><td>{e(s["brand"])}{you}</td><td class="barcell">{_bar(s["visibility"], top, s["own"], f"{s["brand"]}: named in {s["named"]} of {s["answers"]} answers")}</td><td class="n">{pct(s["visibility"])}</td><td class="n">{sov}</td><td class="n">{pct(s["citation"])}</td><td class="n">{pos}</td>{extra}</tr>')
    h.append("</table></div>")
    if judged:
        h.append(f'<p class="note" style="margin-top:8px">Recommended and Favourable come from {_n(max(s.get("judged") or 0 for s in m["board"]), "answer")} graded by '
                 f'{_jev((m.get("jev") or {}).get("model"))}.</p>')
    if demand_ and any(v for v in demand_["brands"].values()):
        h.append(f'<p class="note" style="margin-top:8px">Times a month each name is searched in AI tools: '
                 + ", ".join(f'{e(s["brand"])} {_num(v)}' for s in sorted(m["board"], key=lambda s: -(demand_["brands"].get(s["brand"].lower()) or 0))
                             for v in [demand_["brands"].get(s["brand"].lower())] if v is not None)
                 + f'. A name that is also an ordinary word counts every use of the word. {_demand_note(demand_)}</p>')

    cm = m.get("map") or {}
    if len(cm.get("topics") or []) >= 2:
        shown = {r["brand"] for r in cm["rows"]}
        more = [u["name"] for u in m.get("untracked") or [] if u["name"] not in shown][:8]
        h.append('<h2>Competitor map</h2><p class="note">Who the answers name in each topic: the share of answers that name each brand. '
                 + ('Rows marked not tracked are names your answers list that are not in marmalade.toml yet. Track a competitor with '
                    '<code>marmalade add-competitor "NAME"</code>. Marmalade re-reads the answers it already has, so no new questions go to the engines and nothing is spent.' if not all(r["tracked"] for r in cm["rows"]) else "")
                 + (f' Also named: {e(", ".join(more))}.' if more else "") + "</p>" + _map(cm))
    elif m.get("untracked"):
        h.append('<h2>Also named, not tracked yet</h2><p class="note">Names the answers keep listing that you do not track. Some are competitors, '
                 'some are tools that work alongside you. Track a competitor with <code>marmalade add-competitor "NAME"</code>. Marmalade re-reads the answers it already has, so no new questions go to the engines and nothing is spent.</p>'
                 '<div class="card scroll"><table><tr><th>Name</th><th class="n">Answers</th><th class="n">Engines</th></tr>')
        for u in m["untracked"][:10]:
            h.append(f'<tr><td>{e(u["name"])}</td><td class="n">{u["answers"]}</td><td class="n">{u["engines"]}</td></tr>')
        h.append("</table></div>")

    prof = m.get("profile") or {}
    if prof.get("quotes"):
        tones = sorted((prof.get("tones") or {}).items(), key=lambda kv: -kv[1])
        mix = ", ".join(f"{k} {v * 100 / prof['toned']:.0f}%" for k, v in tones) if prof.get("toned") else ""
        h.append(f'<h2>How the engines describe {e(m["brand"])}</h2><p class="note">The newest sentence naming you from each engine that names you. '
                 f'{_n(prof["named"], "answer")} named you in this period.' + (f" Tone of {_n(prof['toned'], 'graded mention')}: {e(mix)}." if mix else "") + '</p><div class="card">')
        for q in prof["quotes"]:
            h.append(f'<blockquote class="quote"><p>{e(q["sentence"])}</p><cite>{e(q["label"])}, which named you in {_n(q["answers"], "answer")}</cite></blockquote>')
        h.append("</div>")

    failed = {x["engine"]: x for x in m.get("health") or []}
    label = lambda x: ENGINES.get(x, {}).get("label", x)
    if m["engines"] and not any(s["visibility"] or s["citation"] for s in m["engines"]):     # a table of zeros says less than one line
        h.append('<h2>By engine</h2><p class="note">No engine named you or cited your site. Answers from each: ' + ", ".join(
            f'{e(label(s["engine"]))} {s["answers"]}' + (f' ({failed[s["engine"]]["failed"]} of {failed[s["engine"]]["asked"]} failed in the last scan)' if failed.get(s["engine"], {}).get("failed") else "")
            for s in m["engines"]) + ".</p>")
    elif m["engines"]:
        h.append('<h2>By engine</h2><div class="card scroll"><table><tr><th>Engine</th><th class="n">Visibility</th><th class="n">Citation share</th><th class="n">Avg position</th><th class="n">Answers</th><th class="n">Failed in last scan</th></tr>')
        for s in sorted(m["engines"], key=lambda s: -s["visibility"]):
            pos = "-" if s["position"] is None else f'{s["position"]:.1f}'
            f_ = failed.get(s["engine"])
            fail = "-" if not f_ else (f'{f_["failed"]} of {f_["asked"]}' + (" <b>check</b>" if f_["degraded"] else ""))
            h.append(f'<tr><td>{e(label(s["engine"]))}</td><td class="n">{pct(s["visibility"])}</td><td class="n">{pct(s["citation"])}</td><td class="n">{pos}</td><td class="n">{s["answers"]}</td><td class="n">{fail}</td></tr>')
        h.append("</table></div>")

    for key, title, whoever in (("intent", "By buyer intent", "whatever the buyer intent"), ("audience", "By audience", "whatever the audience"),
                                ("persona", "By who is asking", "whoever was asking")):
        rows_ = (m.get("segments") or {}).get(key) or []
        if key == "persona" and len(rows_) < 2:         # every question has a persona: one alone would only repeat your totals
            continue
        if rows_ and not any(s_["visibility"] or s_["citation"] for s_ in rows_):
            h.append(f'<h2>{title}</h2><p class="note">No answer named you, {whoever}. Answers: '
                     + ", ".join(f'{e(s_["label"] if key == "audience" else s_["label"].lower())} {s_["answers"]}' for s_ in rows_) + ".</p>")
        elif rows_:
            why = f'<p class="note">{WHO_NOTE}</p>' if key == "persona" else ""
            h.append(f'<h2>{title}</h2>{why}<div class="card scroll"><table><tr><th>{title[3:].capitalize()}</th><th class="n">Visibility</th><th class="n">Citation share</th><th class="n">Answers</th></tr>')
            for s_ in rows_:
                h.append(f'<tr><td>{e(s_["label"])}</td><td class="n">{pct(s_["visibility"])}</td><td class="n">{pct(s_["citation"])}</td><td class="n">{s_["answers"]}</td></tr>')
            h.append("</table></div>")
    asked = (lambda t: (demand_ or {}).get("topics", {}).get(t.lower()))
    ranked = bool(m.get("rivals_n", 1))
    topic_note = (("Your rank is your place among the brands you track in that topic. " if ranked else "")
                  + (f'"Asked in AI" is how many times a month people search the topic in AI tools. {_demand_note(demand_)}' if demand_ else "")).strip()
    h.append('<h2>By topic</h2>' + (f'<p class="note">{topic_note}</p>' if topic_note else "")
             + '<div class="card scroll"><table><tr><th>Topic</th>' + ('<th class="n">Your rank</th>' if ranked else "")
             + f'<th class="n">Visibility</th><th>{"Most named" if ranked else "Named most, not tracked"}</th><th class="n">Answers</th>'
             + ('<th class="n">Asked in AI / month</th>' if demand_ else "") + "</tr>")
    for t in m["topics"]:
        if ranked:
            lead = f'{e(t["leader"])} <span class="note">{pct(t["leader_visibility"])}</span>' if t["leader_visibility"] else '<span class="note">nobody</span>'
        else:                                   # with you the only tracked brand, "#1, most named: you" would say nothing
            o = t.get("other")
            lead = f'{e(o["brand"])} <span class="note">{pct(o["visibility"])}</span>' if o else '<span class="note">nobody else</span>'
        h.append(f'<tr><td>{e(t["topic"])}</td>' + (f'<td class="n">#{t["rank"]}</td>' if ranked else "")
                 + f'<td class="n">{pct(t["visibility"])}</td><td>{lead}</td><td class="n">{t["answers"]}</td>'
                 + (f'<td class="n">{_num(asked(t["topic"]))}</td>' if demand_ else "") + "</tr>")
    h.append("</table></div>")

    h.append(_niche(m))
    h.append('<h2>Questions</h2><p class="note">Weakest first. "Who AI named" is every brand you track that the answers name, most named first, then names they list that you do not track yet. '
             'Open a question to read what each engine said.</p>' + _filters(m) + '<div class="card scroll"><table><tr><th>Question</th><th>Topic</th><th class="n">Visibility</th><th class="n">Citation share</th><th>Who AI named</th></tr>')
    latest = (m.get("latest") or {}).get("answers", {})
    for p in m["prompts"]:
        vol = ((demand_ or {}).get("questions") or {}).get(p["prompt"].lower())
        chip = f' <span class="chip" title="Searches a month in AI tools for this exact question">{vol:,} a month</span>' if vol else ""
        read = _answers(p["prompt"], m)
        tags = f' data-topic="{e(p["topic"])}" data-persona="{e(p.get("persona") or "")}" data-engines="{e(" ".join(sorted({a["engine"] for a in latest.get(p["prompt"]) or []})))}"'
        h.append(f'<tr class="qr{" q" if read else ""}"{tags}><td class="wrap">{e(p["prompt"])}{chip}</td><td class="topic">{e(p["topic"])}</td><td class="n">{pct(p["visibility"])}</td>'
                 f'<td class="n">{pct(p["citation"])}</td><td class="who">{_who(p)}</td></tr>' + (f'<tr class="arow"><td colspan="5">{read}</td></tr>' if read else ""))
    h.append("</table></div>" + (FILTER_JS if len(m["prompts"]) > 1 else ""))

    if m.get("searches"):
        h.append('<h2>What ChatGPT searched for</h2><p class="note">ChatGPT runs its own web searches before it answers. These are the searches it reported for your questions. A page that matches one has a better chance of being read.</p>'
                 '<div class="card scroll"><table><tr><th>Search</th><th class="n">Answers</th><th>For questions</th></tr>')
        for q in m["searches"][:20]:
            h.append(f'<tr><td class="wrap">{e(q["query"])}</td><td class="n">{q["answers"]}</td><td class="wrap note">{e("; ".join(q["prompts"]))}</td></tr>')
        h.append("</table></div>")

    src = m["sources"]
    ktop = max((k["share"] for k in src["kinds"]), default=0) or 1
    h.append('<h2>What the engines cite</h2><p class="note">The kinds of sites the answers list as sources, then the most-cited sites.</p><div class="card scroll"><table><tr><th>Kind of source</th><th class="barcell"></th><th class="n">Share of citations</th></tr>')
    for k in src["kinds"]:
        h.append(f'<tr><td>{e(k["label"])}</td><td class="barcell">{_bar(k["share"], ktop, k["kind"] == "own", f"{k["label"]}: {_n(k["answers"], "citing answer")}")}</td><td class="n">{pct(k["share"])}</td></tr>')
    h.append('</table><br><table><tr><th>Site</th><th>Kind</th><th class="n">Answers citing it</th></tr>')
    for d in src["domains"][:15]:
        h.append(f'<tr><td>{e(d["domain"])}</td><td><span class="chip">{e(score.KIND_LABEL[d["kind"]])}</span></td><td class="n">{d["answers"]}</td></tr>')
    h.append("</table></div>")
    if src["own_pages"]:
        h.append('<h2>Your pages the engines cite</h2><div class="card scroll"><table><tr><th>Page</th><th class="n">Answers</th></tr>')
        for p in src["own_pages"][:15]:
            h.append(f'<tr><td class="wrap">{e(re.sub(r"^https?://(www[.])?", "", p["url"]))}</td><td class="n">{p["answers"]}</td></tr>')
        h.append("</table></div>")

    acc, jv = m["accuracy"], m.get("jev") or {}
    h.append("<h2>Accuracy</h2>")
    if jv.get("graded"):
        odd = jv.get("namesakes") or {}
        h.append(f'<p class="note">{_n(jv["graded"], "answer")} {"was" if jv["graded"] == 1 else "were"} graded by {_jev(jv.get("model"))}. '
                 + (f'It found {_n(sum(odd.values()), "answer")} where a tracked name meant something else, a common word or another company, and those are not counted: '
                    + ", ".join(f"{e(b)} ({v})" for b, v in sorted(odd.items(), key=lambda kv: -kv[1])) + "." if odd else "Every tracked name it checked meant that brand.") + "</p>")
    if not acc["graded"]:
        h.append('<p class="note">No answers graded yet. Scans grade each answer with Jev, a model from TypeSafe, for about $0.0001 an answer, '
                 'unless marmalade.toml says <code>judge = false</code>. With a facts.md, graded answers that name you are also checked against it.</p>')
    else:
        h.append(f'<p class="note">{_n(acc["graded"], "answer")} that {"names" if acc["graded"] == 1 else "name"} you {"was" if acc["graded"] == 1 else "were"} checked against facts.md by {_jev((m.get("jev") or {}).get("model"))}. {len(acc["flags"])} got something wrong.'
                 + (f' {_n(m["confused"], "answer")} {"was" if m["confused"] == 1 else "were"} about another product with your name and {"was" if m["confused"] == 1 else "were"} not counted.' if m.get("confused") else "") + "</p>")
        if acc["flags"]:
            h.append('<div class="card scroll"><table><tr><th>Day</th><th>Engine</th><th>Question</th><th>Problem</th></tr>')
            for f in sorted(acc["flags"], key=lambda f: f["day"], reverse=True)[:20]:
                what = "wrong product" if metrics._yes(f.get("wrong_product")) else "wrong fact"
                h.append(f'<tr><td class="nw">{e(_day(f["day"]))}</td><td>{e(ENGINES.get(f["engine"], {}).get("label", f["engine"]))}</td><td class="wrap">{e(f["prompt"])}</td><td>{what}</td></tr>')
            h.append("</table></div>")

    if site:
        h.append('<h2>Can the engines read your site?</h2><div class="card scroll"><table><tr><th>Check</th><th>Result</th><th></th></tr>')
        names = {"robots": "robots.txt", "bots": "CDN or firewall", "llms_txt": "llms.txt", "sitemap": "Sitemap", "renders": "Readable without JavaScript",
                 "schema": "Structured data", "thin": "Pages with text of their own", "pricing": "Prices without JavaScript",
                 "agent_docs": "Docs for coding agents"}
        for r in site:
            h.append(f'<tr><td>{e(names.get(r["key"], r["key"]))}</td><td>{e(r["detail"])}</td><td>{'<span class="chip good">Fine</span>' if r["ok"] else '<span class="chip bad">Fix</span>'}</td></tr>')
        h.append("</table></div>")

    t = m.get("traffic") or {}
    if t.get("bot_hits") or t.get("referrals"):
        from .traffic import PURPOSES
        h.append(f'<h2>AI on your site</h2><p class="note">From your server logs, {e(_date(t["from"]))} to {e(_date(t["to"]))}: {t["bot_hits"]:,} requests from AI bots, '
                 f'{t["answer_fetches"]:,} of them fetched live because someone asked an assistant, and {t["referrals"]:,} visits from AI answers.</p>')
        if t["bots"]:
            h.append('<div class="card scroll"><table><tr><th>AI bot</th><th>What it does</th><th class="n">Requests</th><th class="n">Pages</th><th class="n">Errors</th></tr>')
            for b in t["bots"][:12]:
                h.append(f'<tr><td>{e(b["name"])} <span class="note">{e(b["owner"])}</span></td><td>{e(PURPOSES.get(b["purpose"], b["purpose"]))}</td>'
                         f'<td class="n">{b["hits"]:,}</td><td class="n">{b["pages"]:,}</td><td class="n">{b["errors"] or "-"}</td></tr>')
            h.append("</table></div>")
        if t["assistants"]:
            h.append('<br><div class="card scroll"><table><tr><th>Visits from</th><th class="n">Visits</th></tr>'
                     + "".join(f'<tr><td>{e(a["name"])}</td><td class="n">{a["visits"]:,}</td></tr>' for a in t["assistants"][:10]) + "</table>")
            if t["landing"]:
                h.append('<br><table><tr><th>Where they landed</th><th class="n">Visits</th></tr>'
                         + "".join(f'<tr><td class="wrap">{e(p["path"])}</td><td class="n">{p["visits"]:,}</td></tr>' for p in t["landing"][:8]) + "</table>")
            h.append("</div>")
        if t["top_pages"]:
            h.append('<br><div class="card scroll"><table><tr><th>Pages AI bots read most</th><th class="n">Requests</th><th>By</th></tr>'
                     + "".join(f'<tr><td class="wrap">{e(p["path"])}</td><td class="n">{p["hits"]:,}</td><td class="note">{e(", ".join(p["bots"][:3]))}</td></tr>' for p in t["top_pages"][:8])
                     + "</table></div>")
        if t["broken"]:
            h.append('<br><div class="card scroll"><table><tr><th>Pages where AI bots got errors</th><th class="n">Errors</th><th>By</th></tr>'
                     + "".join(f'<tr><td class="wrap">{e(p["path"])}</td><td class="n">{p["errors"]:,}</td><td class="note">{e(", ".join(p["bots"][:3]))}</td></tr>' for p in t["broken"][:8])
                     + "</table></div>")

    if not actions:
        h.append(f'<h2 id="plan">The plan</h2><p class="note">Nothing on the plan yet. {e(research.empty_reason(m["prompts"], m["brand"]))}</p>')
    else:
        h.append(f'<h2 id="plan">The plan</h2><p class="note">{_n(len(actions), "action")}, highest impact first. Open one for the instructions to hand to your agent.</p>'
                 '<div class="card scroll"><table><tr><th>#</th><th>Action</th><th>Kind</th><th>Status</th></tr>')
        for i, a in enumerate(actions[:40], 1):
            h.append(f'<tr><td class="n">{i}</td><td class="wrap"><b>{e(a["title"])}</b><br><span class="note">{e(a["why"])}</span>'
                     f'<details><summary>Instructions for your agent <span class="note">({e(a["id"])})</span></summary><pre>{e(a["handoff"])}</pre></details></td>'
                     f'<td><span class="chip">{e(research.KIND_LABEL[a["kind"]])}</span></td><td>{e(a["status"].replace("_", " "))}</td></tr>')
        h.append("</table></div>")
    graded_by = f' Answers are graded by {_jev((m.get("jev") or {}).get("model"))}.' if (m.get("jev") or {}).get("graded") else ""
    h.append(f'<footer>Every question goes to the engines through <a href="https://treg.to">Treg</a>, one key for every engine.{graded_by} This period cost ${m["cost"]:.2f} in calls. '
             f'Made with <a href="{REPO}">Marmalade</a>, the open source AI visibility tracker.</footer></main></body></html>')
    return "".join(h)


_MD = re.compile(r"([\\`\[\]<>|])")


def _md(s):
    """Text from answers and pages as plain Markdown text: no link, image, HTML or table cell can form from it."""
    return _MD.sub(r"\\\1", str(s)).replace("\r", " ").replace("\n", " ")


def _csv(v):
    """A CSV value a spreadsheet will not run: text that starts like a formula gets an apostrophe in front."""
    return "'" + v if isinstance(v, str) and v[:1] in ("=", "+", "-", "@", "\t", "\r") else v


def summary_lines(m, actions):
    """Six plain lines for someone who does not read the report: where you stand, what moved, your strongest and weakest
    topics, who leads, the one thing to do next, and what the period cost."""
    me, board = m["me"], m["board"]
    pct = lambda v: f"{round((v or 0) * 100)}%"
    out = [headline(m)]
    c = m.get("changes")
    if c and c.get("previous"):
        move = (c["visibility"] or 0) - (c["visibility_before"] or 0)
        word = "up" if move > 0 else "down" if move < 0 else "unchanged"
        noise = " That is within the noise of a scan, so treat it as flat." if c.get("noise") and abs(move) <= c["noise"] and move else ""
        out.append(f"Since the scan on {_date(c['previous'])}: {word}{'' if move == 0 else f' {abs(round(move * 100))} points'}, "
                   f"from {pct(c['visibility_before'])} to {pct(c['visibility'])}; {len(c['gained'])} questions gained and {len(c['lost'])} lost.{noise}")
    else:
        out.append("First scan: nothing to compare with yet. The next scan shows what moved.")
    topics = [t for t in m.get("topics") or [] if t.get("answers")]
    if len(topics) >= 2:
        best, worst = max(topics, key=lambda t: t["visibility"]), min(topics, key=lambda t: t["visibility"])
        lead = f" ({worst['leader']} leads it)" if worst.get("leader") and worst["leader"] != m["brand"] else ""
        out.append(f"Strongest topic: {best['topic']} ({pct(best['visibility'])} of answers name you). Weakest: {worst['topic']} ({pct(worst['visibility'])}){lead}.")
    else:
        out.append("Give your questions topics and this line can say where you are strong and where you are weak.")
    rivals = [b for b in board if not b["own"]]
    if rivals:
        top = max(rivals, key=lambda b: b["visibility"])
        gap = round((top["visibility"] - (me.get("visibility") or 0)) * 100)
        out.append(f"{top['brand']} is the competitor named most, in {pct(top['visibility'])} of answers, "
                   + (f"{gap} points ahead of you." if gap > 0 else "and you are ahead of it." if gap < 0 else "level with you."))
    else:
        out.append("No competitor is tracked yet, so there is no one to compare with. `marmalade discover --add` tracks the names the answers keep listing.")
    todo = [a for a in actions if a["status"] not in ("skipped", "stale", "shipped")]
    out.append(f"Do next: {todo[0]['title']}. {todo[0]['why']}" if todo else "Nothing is on the plan right now.")
    out.append(f"This period: {_n(m['answers'], 'answer')} to {_n(m['prompts_n'], 'question')} on {_n(m['engines_n'], 'engine')}, ${m['cost']:.2f} in calls.")
    return out


def markdown(m, actions):
    """The same report as plain Markdown: for a pull-request comment, a GitHub run summary or a wiki page."""
    me = m["me"]
    pos = lambda v: "-" if v is None else f"{v:.1f}"
    cell = _md
    engine = lambda x: ENGINES.get(x, {}).get("label", x)
    band = f" (plus or minus {me['margin'] * 100:.0f} points)" if me.get("margin") else ""
    out = [f"# {m['brand']} on the AI shortlist", "",
           f"{_n(m['answers'], 'answer')} to {_n(m['prompts_n'], 'question')} on {_n(m['engines_n'], 'engine')}, {_when(m)}.", "", headline(m), "",
           *([covers(m), ""] if covers(m) else []),
           "| Visibility | Citation share | Average position |", "| - | - | - |",
           f"| {pct(me['visibility'])}{band} | {pct(me['citation'])} | {pos(me['position']) if m.get('rivals_n', 1) else '- (no competitor tracked)'} |", ""]
    if m.get("alerts"):
        out += ["## Needs a look", ""] + [f"- {_md(a)}" for a in m["alerts"]] + [""]
    c = m.get("changes")
    if c:
        out += ["## Since the last scan", "", f"{_date(c['day'])} against {_date(c['previous'])}: {len(c['gained'])} gained, {len(c['lost'])} lost. Gained is a question that an engine now answers with your name and did not in the previous scan. Lost is the reverse.", ""]
        for label, key in (("Gained", "gained"), ("Lost", "lost")):
            out += [f"- {label}: {_md(x['prompt'])} ({engine(x['engine'])})" for x in c[key][:8]]
        out += [f"- First citation: {_md(u)}" for u in c["new_own_pages"][:4]] + [""]
    ranked = m.get("rivals_n", 1)                     # with you the only tracked brand, share of voice is always 100%
    out += ["## Leaderboard", "", "| # | Brand | Visibility | Share of voice | Citation share | Avg position |", "| - | - | - | - | - | - |"]
    out += [f"| {i} | {cell(s['brand'])}{' (you)' if s['own'] else ''} | {pct(s['visibility'])} | {pct(s.get('sov')) if ranked else '-'} | {pct(s['citation'])} | {pos(s['position'])} |"
            for i, s in enumerate(m["board"], 1)]
    out += ["", SOV_NOTE] if ranked else []
    prof = m.get("profile") or {}
    if prof.get("quotes"):
        out += ["", f"## How the engines describe {m['brand']}", ""] + [f"> {_md(q['sentence'])}\n>\n> {_md(q['label'])}\n" for q in prof["quotes"]]
    out += ["", "## By engine", "", "| Engine | Visibility | Citation share | Answers |", "| - | - | - | - |"]
    out += [f"| {engine(s['engine'])} | {pct(s['visibility'])} | {pct(s['citation'])} | {s['answers']} |" for s in sorted(m["engines"], key=lambda s: -s["visibility"])]
    cm = m.get("map") or {}
    if len(cm.get("topics") or []) >= 2:
        out += ["", "## Competitor map", "", "| Brand | " + " | ".join(cell(t) for t in cm["topics"]) + " | All topics |", "| - " * (len(cm["topics"]) + 2) + "|"]
        out += [f"| {cell(r['brand'])}{' (you)' if r['own'] else ''}{'' if r['tracked'] else ' (not tracked)'} | " + " | ".join(pct(r["share"][t]) for t in cm["topics"]) + f" | {pct(r['all'])} |" for r in cm["rows"]]
    if m.get("untracked"):
        out += ["", "Also named, not tracked yet: " + ", ".join(f"{cell(u['name'])} ({_n(u['answers'], 'answer')})" for u in m["untracked"][:8]) + "."]
    n = m.get("niche") or {}
    if n.get("in") and n.get("out") and n["in"]["answers"] >= 3 and n["out"]["answers"] >= 3:
        out += ["", "## Your niche and the rest", "", "| Kind of question | Questions | Visibility | Answers |", "| - | - | - | - |",
                f"| Questions that name {cell(_either(n['terms']))} | {n['in']['questions']} | {pct(n['in']['visibility'])} | {n['in']['answers']} |",
                f"| Questions that do not | {n['out']['questions']} | {pct(n['out']['visibility'])} | {n['out']['answers']} |"]
    out += ["", "## Weakest questions", "", "| Question | Visibility | Who AI named |", "| - | - | - |"]
    out += [f"| {cell(p['prompt'])} | {pct(p['visibility'])} | {cell((', '.join(r['brand'] + ' ' + pct(r['visibility']) for r in (p.get('named') or [])[:3]) or ('none you track' if p.get('also') else 'nobody')) + (' (also named: ' + ', '.join(p['also']) + ')' if p.get('also') else ''))} |" for p in m["prompts"][:10]]
    t = m.get("traffic") or {}
    if t.get("bot_hits") or t.get("referrals"):
        out += ["", "## AI on your site", "", f"From your server logs, {_date(t['from'])} to {_date(t['to'])}: {t['bot_hits']:,} requests from AI bots "
                f"({t['answer_fetches']:,} fetched live for someone's question) and {t['referrals']:,} visits from AI answers."]
        out += [f"- {a['name']}: {a['visits']:,} visits" for a in t["assistants"][:6]]
    todo = [a for a in actions if a["status"] not in ("skipped", "stale")][:10]
    if todo:
        out += ["", "## The plan", ""] + [f"{i}. **{_md(a['title'])}** ({research.KIND_LABEL[a['kind']]}, {a['status'].replace('_', ' ')}). {_md(a['why'])}" for i, a in enumerate(todo, 1)]
    else:
        out += ["", "## The plan", "", "Nothing on the plan yet. " + research.empty_reason(m["prompts"], m["brand"])]
    graded_by = f" Answers are graded by {_jev((m.get('jev') or {}).get('model'))}." if (m.get("jev") or {}).get("graded") else ""
    out += ["", f"Every question goes to the engines through [Treg](https://treg.to).{graded_by} This period cost ${m['cost']:.2f} in calls. Made with Marmalade.", ""]
    return "\n".join(out)


def export_answers(conn, out_dir, days=30):
    """Every stored answer in the period as answers.csv: the full text, the brands named, the pages cited, the cost."""
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, "answers.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["day", "engine", "question", "topic", "repeat", "brands_named", "cited_urls", "cost_usd", "answer"])
        for a in metrics.window(conn, days):
            w.writerow([_csv(x) for x in (a["day"], a["engine"], a["prompt"], a["topic"], a["rep"], "; ".join(a["brands"]), " ".join(a["urls"]), a["cost"] or 0, a["text"])])
    return ["answers.csv"]


def export_csv(m, actions, out_dir):
    """Write the report's tables as CSV files in `out_dir` -> the file names written."""
    os.makedirs(out_dir, exist_ok=True)
    def write(name, header, rows):
        with open(os.path.join(out_dir, name), "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(header)
            w.writerows([_csv(x) for x in r] for r in rows)
    ranked = m.get("rivals_n", 1)              # with no competitor tracked, a rank of 1 of 1, you as the leader or a 100% share of voice would mislead
    write("leaderboard.csv", ["brand", "visibility", "share_of_voice", "citation_share", "avg_position", "answers"],
          [[s["brand"], round(s["visibility"], 4), round(s.get("sov", 0), 4) if ranked else "", round(s["citation"], 4), s["position"], s["answers"]] for s in m["board"]])
    write("topics.csv", ["topic", "rank", "visibility", "leader", "answers"],
          [[t["topic"], t["rank"] if ranked else "", round(t["visibility"], 4), t["leader"] if ranked else "", t["answers"]] for t in m["topics"]])
    write("prompts.csv", ["question", "topic", "persona", "visibility", "citation_share", "winner", "answers"],
          [[p["prompt"], p["topic"], p["persona"], round(p["visibility"], 4), round(p["citation"], 4), p["winner"], p["answers"]] for p in m["prompts"]])
    write("sources.csv", ["domain", "kind", "answers"], [[d["domain"], d["kind"], d["answers"]] for d in m["sources"]["domains"]])
    write("plan.csv", ["id", "kind", "status", "score", "title", "why", "target"], [[a["id"], a["kind"], a["status"], a["score"], a["title"], a["why"], a["target"]] for a in actions])
    return ["leaderboard.csv", "topics.csv", "prompts.csv", "sources.csv", "plan.csv"]
