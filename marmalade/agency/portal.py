"""The client portal: one page per client that the client opens any time, instead of asking for an update.

`build` writes a static folder, portal/, in the agency workspace: for each active client, a folder named with a long
random key holding the client's page (this month's numbers, what the work changed, the latest report and every monthly
report) and copies of those files. Put the folder on any static host (GitHub Pages, Netlify, Cloudflare Pages, your own
server) and send each client their link. The key makes a link unguessable and unlisted, not secret: anyone who has it can
open it, so treat it like a shared document link, and `--rotate` gives a client a new one. The keys are kept in
portal-keys.json in the workspace, outside the folder you publish, so links stay the same from run to run and the list of
them is never served. Nothing is uploaded by Marmalade; the folder is all it writes.
"""
import datetime
import html
import json
import secrets
import shutil
from pathlib import Path

from .. import config, metrics, report
from ..engines import ENGINES
from ..report import pct
from . import workspace

e = html.escape
KEYS = "portal-keys.json"         # in the workspace, never inside portal/: it lists every client's link
SETTINGS = "portal-settings.json"


def _keys(root, rotate=()):
    path = Path(root) / KEYS
    try:
        keys = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    except ValueError:
        keys = {}
    for folder in rotate:
        keys.pop(folder, None)
    return keys, path


def settings(root, base_url=None):
    """The portal's saved settings (its public address) -> dict; a given base_url is saved for next time."""
    path = Path(root) / SETTINGS
    try:
        s = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    except ValueError:
        s = {}
    if base_url is not None:
        s["base_url"] = base_url.rstrip("/")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(s, indent=1) + "\n", encoding="utf-8")
    return s


def _files(client_path):
    """The client's report and monthly reports, newest month first -> (report or None, [(month, html, pdf or None)])."""
    rep = client_path / "marmalade-report.html"
    months = []
    for f in sorted(client_path.glob("marmalade-monthly-*.html"), reverse=True):
        month = f.stem.removeprefix("marmalade-monthly-")
        pdf = f.with_suffix(".pdf")
        months.append((month, f, pdf if pdf.exists() else None))
    return (rep if rep.exists() else None), months


def page(client, m, brand, report_name, months, today):
    """The client's portal page -> HTML."""
    me, before = m["me"], m.get("before") or {}
    has = bool(m["answers"])
    delta = ""
    if has and before.get("answers"):
        d = round((me["visibility"] - before["visibility"]) * 100)
        delta = f'<div class="d" style="color:var({"--good" if d > 0 else "--bad" if d < 0 else "--muted"})">{"+" if d > 0 else ""}{d} points vs the 30 days before</div>'
    rank = next((i for i, s in enumerate(m.get("board") or [], 1) if s["brand"] == m["brand"]), None)
    tiles = (f'<div class="card tile"><div class="k">Visibility</div><div class="v">{pct(me["visibility"]) if has else "-"}</div><div class="d">of AI answers name you</div>{delta}'
             f'{report._spark([r.get(m["brand"]) for r in m.get("trend") or []], "Your share of answers, by scan day")}</div>'
             f'<div class="card tile"><div class="k">Cited</div><div class="v">{pct(me["citation"]) if has else "-"}</div><div class="d">of answers link to your site</div></div>'
             f'<div class="card tile"><div class="k">Rank</div><div class="v">{f"{rank} of {len(m.get("board") or [])}" if rank and has else "-"}</div>'
             f'<div class="d">among the brands we track for you</div></div>')
    links = ""
    if report_name:
        links += f'<li><a href="{e(report_name)}"><b>The full report</b></a><div class="note">Every question, every answer and what to do next</div></li>'
    for month, html_name, pdf_name in months:
        try:
            label = datetime.date.fromisoformat(month + "-01").strftime("%B %Y")
        except ValueError:
            label = month
        links += (f'<li><a href="{e(html_name)}">Monthly report, {e(label)}</a>' + (f' · <a href="{e(pdf_name)}">PDF</a>' if pdf_name else "") + "</li>")
    links = links or '<li class="note">Your first report appears here after your first scan.</li>'
    if not has:
        links = '<li class="note">Your reports appear here after the first scan.</li>'
    who = e(brand.get("name") or "")
    mark = f'<img src="{brand["logo"]}" alt="{who}" style="max-height:36px;max-width:220px">' if brand.get("logo") else f'<b>{who}</b>'
    contact = e(brand.get("contact") or "")
    made = "" if brand.get("whitelabel") else ' Made with <a href="https://github.com/AlexjComeau/marmalade">Marmalade</a>.'
    grid = report._grid(m, printed=True)
    label = lambda x: ENGINES.get(x, {}).get("label", x)
    ch = m.get("changes") or {}
    moves = [("good", "Now named", g) for g in ch.get("gained") or []][:5] + [("bad", "No longer named", g) for g in ch.get("lost") or []][:5]
    since = ""
    if moves:
        rows = "".join(f'<tr><td><span class="chip {cls}">{word}</span></td><td class="wrap">{e(g["prompt"])}</td><td class="nw">{e(label(g["engine"]))}</td></tr>'
                       for cls, word, g in moves)
        since = (f'<h2>Since the last scan</h2><p class="note">{e(report._date(ch["day"]))} against {e(report._date(ch["previous"]))}. One answer can differ from '
                 f'the next by chance; the trend says whether a change holds.</p><div class="card scroll"><table><tr><th>Change</th><th>Question</th><th>Engine</th></tr>{rows}</table></div>')
    proof = (since + report._proof(m) + (f'<h2>Where AI names you</h2>{grid}' if grid else "")) if has else ""
    return (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<meta name="robots" content="noindex,nofollow"><title>{e(client.name)}: AI visibility</title>'
            f'<style>{report.CSS}{report._accent(brand)}.top{{display:flex;justify-content:space-between;align-items:center;gap:12px;margin-bottom:18px}}'
            f'.files{{list-style:none;padding:0;margin:0}}.files li{{margin:0 0 10px}}body{{overflow-wrap:break-word}}'
            f'@media (pointer:coarse){{.files a{{display:inline-block;padding:10px 0}}}}</style></head><body><main><div id="tip"></div>'
            f'<div class="top">{mark}<span class="note">Updated {e(f"{today.day} {today:%B %Y}")}</span></div>'
            f'<h1>{e(client.name)}: how AI assistants talk about you</h1>'
            + (f'<p class="sub">From {m["answers"]:,} answers by {m["engines_n"]} AI assistants to {m["prompts_n"]} questions your buyers ask, over the last 30 days.</p>'
               f'<div class="tiles">{tiles}</div>' if has else
               '<p class="sub">Your first scan is being set up. The numbers appear here after it runs.</p>')
            + f'<h2>Your reports</h2><div class="card"><ul class="files">{links}</ul></div>{proof}'
            f'<p class="note" style="margin-top:24px">A private link for {e(client.name)}: anyone with it can open this page, so please keep it to your team.'
            f'{(" Questions: " + contact + ".") if contact else ""}{made}</p></main></body></html>')


def build(agency, rotate=(), today=None):
    """Write portal/ for every active client -> [(client, key, folder)]. Clients with no project are skipped."""
    today = today or datetime.date.today()
    out = agency.root / "portal"
    out.mkdir(exist_ok=True)
    before, _ = _keys(agency.root)
    rotated = {f: before[f] for f in rotate if f in before}
    keys, key_path = _keys(agency.root, rotate)
    brand = workspace.brand_for(agency.root) or {}
    made = []
    for c in agency.clients:
        if c.status != "active" or not (c.path / config.CONFIG).exists():
            continue
        name = Path(c.folder).name
        key = keys.get(c.folder) or f"{name}-{secrets.token_hex(8)}"
        keys[c.folder] = key
        dest = out / key
        if dest.exists():
            shutil.rmtree(dest)
        dest.mkdir()
        cfg, conn = config.load(c.path), config.db(c.path)
        try:
            m = metrics.compute(conn, cfg, 30, today)
        finally:
            conn.close()
        rep, months = _files(c.path)
        if rep:
            shutil.copy2(rep, dest / "report.html")
        names = []
        for month, html_file, pdf_file in months:
            shutil.copy2(html_file, dest / html_file.name)
            if pdf_file:
                shutil.copy2(pdf_file, dest / pdf_file.name)
            names.append((month, html_file.name, pdf_file.name if pdf_file else None))
        (dest / "index.html").write_text(page(c, m, brand, "report.html" if rep else None, names, today), encoding="utf-8", newline="\n")
        made.append((c, key, dest))
    old = set(_keys(agency.root)[0].values()) | set(rotated.values())
    stale = {p.name for p in out.iterdir() if p.is_dir() and p.name in old} - {k for _, k, _ in made}
    for name in stale:                                   # a rotated or removed client's old link stops working; other folders stay
        shutil.rmtree(out / name)
    key_path.write_text(json.dumps(keys, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    (out / "index.html").write_text('<!doctype html><meta name="robots" content="noindex"><title>Not here</title><p>Nothing here.</p>\n', encoding="utf-8")
    (out / "robots.txt").write_text("User-agent: *\nDisallow: /\n", encoding="utf-8")
    return made
