"""The monthly client report: one month of a client's AI visibility on two printable pages, for the client's inbox.

Page one is for the person who pays: the month's numbers against the month before, a short written summary, the work
that shipped and what it changed, and what comes next. Page two is for the person who acts: where each engine names
the brand, question by question, and the leaderboard. It goes out under the agency's name and logo when the project
sits in an agency workspace. `pdf` prints it with a Chrome, Edge, Chromium or Brave already on the machine; without
one the HTML file prints to PDF from any browser. Everything is read from stored answers: free.
"""
import calendar
import datetime
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from . import config, metrics, report
from .engines import ENGINES
from .report import e, pct

MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December")


def month_range(month=None, today=None):
    """"2026-11" (or the last full month) -> (first day, last day, "November 2026"). A month still under way ends today."""
    today = today or datetime.date.today()
    if month:
        try:
            y, mo = (int(x) for x in str(month).split("-"))
            first = datetime.date(y, mo, 1)
        except (ValueError, TypeError):
            raise SystemExit(f"--month is a year and month, such as {today:%Y-%m}.") from None
    else:
        first = (today.replace(day=1) - datetime.timedelta(days=1)).replace(day=1)
    if first > today:
        raise SystemExit(f"{first:%Y-%m} has not started yet.")
    end = first.replace(day=calendar.monthrange(first.year, first.month)[1])
    last = min(end, today)
    label = f"{MONTHS[first.month - 1]} {first.year}" + (f" (to {last.day} {MONTHS[last.month - 1]})" if last < end else "")
    return first, last, label


def _points(now, before):
    """The change in points between two shares as the page shows them, rounded first, so 34% after 29% reads +5."""
    return round(now * 100) - round(before * 100)


def narrative(m, label, shipped):
    """The month in a few plain sentences, from the numbers only -> [sentence]."""
    me, before, brand = m["me"], m.get("before"), m["brand"]
    out = []
    if not m["answers"]:
        return [f"No answers were stored for {label}, so there is nothing to report yet."]
    line = f"AI assistants named {brand} in {pct(me['visibility'])} of {m['answers']:,} answers in {label}"
    if before and before.get("answers"):
        d = _points(me["visibility"], before["visibility"])
        noise = max(me.get("margin") or 0, before.get("margin") or 0) * 100
        if d == 0:
            line += ", the same as the month before"
        else:
            line += f", {'up' if d > 0 else 'down'} {abs(d)} points from {pct(before['visibility'])} the month before"
            line += " (a real change, beyond normal week-to-week noise)" if abs(d) > noise else " (a small change, within normal week-to-week noise)"
    out.append(line + ".")
    board = m.get("board") or []
    rank = next((i for i, s in enumerate(board, 1) if s["brand"] == brand), None)
    if rank and len(board) > 1:
        leader = board[0] if board[0]["brand"] != brand else (board[1] if len(board) > 1 else None)
        out.append(f"That is {report._ordinal(rank)} of the {len(board)} brands tracked" + (
            f"; {leader['brand']} is named most, in {pct(leader['visibility'])}." if rank != 1 else
            f", ahead of {leader['brand']} at {pct(leader['visibility'])}." if leader else "."))
    if shipped:
        moved = [t for t in shipped if t["after"] is not None and t["before"] is not None and t["answers_since"] >= 10]
        sentence = f"{len(shipped)} piece{'s' if len(shipped) != 1 else ''} of work shipped this month"
        if moved:
            best = max(moved, key=lambda t: t["after"] - t["before"])
            sentence += (f". On the questions behind \"{best['title']}\", visibility was {pct(best['before'])} before it went live and "
                         f"{pct(best['after'])} since, over {best['answers_since']} answers")
        out.append(sentence + ".")
    prompts = [p for p in m.get("prompts") or [] if p["answers"] >= 3]
    if prompts:
        strong = max(prompts, key=lambda p: p["visibility"])
        weak = min(prompts, key=lambda p: p["visibility"])
        if strong is not weak:
            out.append(f"Strongest question: \"{strong['prompt']}\" ({pct(strong['visibility'])}). The biggest opening: \"{weak['prompt']}\", "
                       f"where {weak.get('winner') or 'another brand'} is named in {pct(weak.get('winner_visibility'))} and {brand} in {pct(weak['visibility'])}.")
    return out


def build(conn, cfg, month=None, today=None):
    """Everything the page shows for one month -> dict."""
    first, last, label = month_range(month, today)
    days = (last - first).days + 1
    m = metrics.compute(conn, cfg, days, last)
    shipped = [t for t in m["proof"]["timeline"] if first.isoformat() <= t["day"] <= last.isoformat()]
    nxt = config.rows(conn, "select id, kind, title, score from actions where status in ('open', 'doing') order by score desc, id limit 3")
    return {"month": f"{first:%Y-%m}", "label": label, "first": first.isoformat(), "last": last.isoformat(), "m": m,
            "shipped": shipped, "next": nxt, "story": narrative(m, label, shipped)}


CSS = """
@page{size:A4;margin:14mm 14mm 16mm}
body{background:#fff}main{max-width:820px;margin:0 auto;padding:24px}
.mh{display:flex;flex-wrap:wrap;justify-content:space-between;align-items:flex-end;gap:16px;border-bottom:2px solid var(--accent);padding-bottom:12px;margin-bottom:18px}
.mh .who{font-size:12px;color:var(--muted);text-transform:uppercase;letter-spacing:.06em}.mh h1,.mh h2{margin:4px 0 0;font-size:28px;font-weight:700;letter-spacing:-.7px}
.mh .brand img{max-height:40px;max-width:180px}.mh .brand{font-weight:650;font-size:16px}
.story{font-size:15px;line-height:1.55;margin:16px 0}.story p{margin:0 0 6px}
.mcols{display:grid;grid-template-columns:1fr 1fr;gap:12px}.mcols h3{margin:0 0 6px;font-size:14px}.mcols ol,.mcols ul{margin:0;padding-left:18px;font-size:13px}
.mcols li{margin:0 0 5px}.mcols .card{padding:12px 14px}.page2{break-before:page;margin-top:28px}.foot{margin-top:18px;font-size:11.5px;color:var(--muted);display:flex;justify-content:space-between}
@media print{main{padding:0}.chart svg{min-width:0}}@media screen and (max-width:640px){.mcols{grid-template-columns:1fr}}
.p1 .chart svg{max-height:200px}.p1 .tile .v{font-size:34px}.story{font-size:14px;margin:12px 0}
.page2 .hm td{padding-top:3px;padding-bottom:3px}.page2 .hm td.q{font-size:12.5px}.page2 .hm td.q .note{display:none}.page2 .hm td.c a{padding:4px 2px}.page2 .hm .lead{font-size:9.5px}
.page2 .card{break-inside:auto}.page2 .lb td,.page2 .lb th{padding:3px 8px;font-size:12.5px}.page2 .card.lbc{padding:8px 12px}.page2 .mh{margin-bottom:10px}
"""


def _light():
    """The report's light colours, held on screens set to dark too: this page is made to be printed and sent."""
    i = report.CSS.find(":root{")
    j = report.CSS.find("}", i)
    return f"@media (prefers-color-scheme:dark){{{report.CSS[i:j + 1]}}}" if i >= 0 and j > i else ""


def _plain(action):
    """A plan action's title as a client reads it: "Get onto site.com/page" says where to be listed."""
    t = action["title"]
    if t.startswith("Get onto "):
        return "Get listed on " + t.removeprefix("Get onto ").split("/")[0]
    return t


def render(d, brand=None):
    """The two pages as one self-contained HTML document."""
    brand = brand or {}
    m, L = d["m"], report.EN
    me, before = m["me"], m.get("before") or {}
    has = bool(m["answers"])
    tiles = [("Visibility", pct(me["visibility"]) if has else "-", "of answers name the brand", me["visibility"], before.get("visibility"), has),
             ("Citation share", pct(me["citation"]) if has else "-", "of answers cite its site", me["citation"], before.get("citation"), has),
             ("Answers read", f"{m['answers']:,}", f"from {m['engines_n']} engines, {m['prompts_n']} questions", None, None, False)]
    tile_html = ""
    for k, v, sub, now, was, show in tiles:
        delta = ""
        if show and was is not None and before.get("answers"):
            p_ = _points(now, was)
            delta = f'<div class="d" style="color:var({"--good" if p_ > 0 else "--bad" if p_ < 0 else "--muted"})">{"+" if p_ > 0 else ""}{p_} points vs the month before</div>'
        tile_html += f'<div class="card tile"><div class="k">{k}</div><div class="v">{v}</div><div class="d">{sub}</div>{delta}</div>'
    who = e(brand.get("name") or "")
    mark = (f'<div class="brand"><img src="{brand["logo"]}" alt="{who}"></div>' if brand.get("logo") else
            f'<div class="brand">{who}</div>' if who else "")
    shipped = "".join(f'<li><b>{e(t["title"])}</b> <span class="note">({e(report._date(t["day"]))})</span>'
                      + (f'<br><span class="note">Visibility on its questions: {pct(t["before"])} before, {pct(t["after"])} since ({t["answers_since"]} answers since).</span>'
                         if t["after"] is not None and t["before"] is not None else '<br><span class="note">Waiting for answers since it went live.</span>')
                      + "</li>" for t in d["shipped"]) or '<li class="note">Nothing was marked shipped this month.</li>'
    nxt = "".join(f'<li>{e(_plain(a))}</li>' for a in d["next"]) or '<li class="note">The plan has nothing open.</li>'
    chart = (f'<h3 style="margin:18px 0 6px;font-size:14px">Share of answers over the month</h3><div class="card chart">'
             f'{report._trend(m, L, marks=m["proof"]["timeline"])}</div>') if len(m.get("trend") or []) >= 2 else ""
    board = "".join(f'<tr{" style=&quot;font-weight:650&quot;" if s["brand"] == m["brand"] else ""}><td>{e(s["brand"])}</td><td class="n">{pct(s["visibility"])}</td>'
                    f'<td class="n">{pct(s["citation"])}</td></tr>' for s in (m.get("board") or [])[:8])
    contact = e(brand.get("contact") or "")
    made = "" if brand.get("whitelabel") else "Made with Marmalade"
    engines_used = ", ".join(ENGINES.get(x["engine"], {}).get("label", x["engine"]) for x in m.get("engines") or [])
    title = f"{m['brand']}: AI visibility, {d['label']}"
    return (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>{e(title)}</title><style>{report.CSS}{_light()}{CSS}{report._accent(brand)}</style></head><body><main><div id="tip"></div>'
            f'<div class="p1"><div class="mh"><div><div class="who">AI visibility report · {e(d["label"])}</div><h1>{e(m["brand"])}</h1></div>{mark}</div>'
            f'<div class="tiles">{tile_html}</div>'
            f'<div class="story">{"".join(f"<p>{e(s)}</p>" for s in d["story"])}</div>{chart}'
            f'<div class="mcols" style="margin-top:14px"><div class="card"><h3>Work shipped in {e(d["label"].split()[0])}</h3><ul>{shipped}</ul></div>'
            f'<div class="card"><h3>Next</h3><ol>{nxt}</ol></div></div>'
            f'<div class="foot"><span>{contact}</span><span>{e(report._date(d["first"]))} to {e(report._date(d["last"]))}</span></div></div>'
            + (f'<div class="page2"><div class="mh"><div><div class="who">Detail · {e(d["label"])}</div><h2 style="font-size:22px">Where AI names {e(m["brand"])}</h2></div>{mark}</div>'
               f'{report._grid(m, L, printed=True)}'
               f'<h3 style="margin:18px 0 6px;font-size:14px">Leaderboard</h3><div class="card scroll lbc"><table class="lb"><tr><th>Brand</th><th class="n">Visibility</th><th class="n">Citation share</th></tr>{board}</table></div>'
               f'<p class="note" style="margin-top:10px">Visibility is the share of answers that name a brand. Citation share is the share that link to its site. '
               f'Engines: {e(engines_used)}.</p><div class="foot"><span>{contact}</span><span>{made}</span></div></div>' if has else "")
            + "</main></body></html>")


BROWSERS = ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "microsoft-edge", "msedge", "brave-browser")
MAC_APPS = ("Google Chrome", "Microsoft Edge", "Chromium", "Brave Browser")


def browser():
    """A Chrome-family browser on this machine that can print to PDF, or None."""
    for name in BROWSERS:
        if path := shutil.which(name):
            return path
    for app in MAC_APPS:
        p = Path(f"/Applications/{app}.app/Contents/MacOS/{app}")
        if p.exists():
            return str(p)
    for base in (os.environ.get("PROGRAMFILES"), os.environ.get("PROGRAMFILES(X86)"), os.environ.get("LOCALAPPDATA")):
        for rel in (r"Google\Chrome\Application\chrome.exe", r"Microsoft\Edge\Application\msedge.exe"):
            if base and (Path(base) / rel).exists():
                return str(Path(base) / rel)
    return None


def pdf(html_path, out=None, run=subprocess.run):
    """Print `html_path` to a PDF beside it with a local Chrome-family browser -> the PDF's path, or None without one."""
    exe = browser()
    if not exe:
        return None
    html_path = Path(html_path).resolve()
    out = Path(out or html_path.with_suffix(".pdf")).resolve()
    with tempfile.TemporaryDirectory() as profile:              # its own profile: never touches the person's browser
        run([exe, "--headless=new", "--disable-gpu", "--no-first-run", f"--user-data-dir={profile}", "--no-pdf-header-footer",
             f"--print-to-pdf={out}", html_path.as_uri()], capture_output=True, timeout=120, check=False)
    return out if out.exists() and out.stat().st_size > 0 else None


def write(root, d, brand=None):
    """Write the month's page in the project folder -> its path."""
    path = Path(root) / f"marmalade-monthly-{d['month']}.html"
    path.write_text(render(d, brand), encoding="utf-8", newline="\n")
    return path
