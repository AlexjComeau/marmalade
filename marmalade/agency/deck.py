"""`marmalade agency deck prospect.com`: the pitch as six slides, for the call and the follow-up email.

It reads a prospect already pitched (`marmalade agency pitch prospect.com`), so it costs nothing, and writes deck.html in
the prospect's folder: who AI recommends, the answers a buyer reads, where the prospect is missing, three fixes, and
the next step with your price. Slides are 16:9; arrow keys move between them on screen, and printing gives one slide a
page (`--pdf` prints it with a local Chrome-family browser).
"""
import datetime
import html
from pathlib import Path

from .. import config, metrics, proof, research
from ..engines import ENGINES
from . import workspace

e = html.escape
NAME = "deck.html"

CSS = """
*{box-sizing:border-box}html,body{margin:0;background:#0b0b0d}body{font:18px/1.45 -apple-system,BlinkMacSystemFont,"Segoe UI",Helvetica,Arial,sans-serif;color:#18181b}
.slide{width:1280px;height:720px;margin:24px auto;background:#fff;border-radius:14px;padding:64px 72px;position:relative;overflow:hidden;display:flex;flex-direction:column}
.slide h1{font-size:54px;line-height:1.08;margin:0 0 18px;letter-spacing:-1.2px}.slide h2{font-size:36px;line-height:1.15;margin:0 0 28px;letter-spacing:-.8px}
.kicker{font-size:15px;text-transform:uppercase;letter-spacing:.08em;color:var(--accent-text,var(--accent));font-weight:650;margin-bottom:14px}
.sub{font-size:22px;color:#52525b;max-width:900px}.foot{position:absolute;left:72px;right:72px;bottom:34px;display:flex;justify-content:space-between;font-size:14px;color:#71717a}
.brand img{max-height:44px}.brand{font-weight:700;font-size:20px}
.body{margin:auto 0;padding-bottom:40px}.note2{font-size:16px;color:#71717a;margin-top:26px}.sowhat{font-size:26px;font-weight:650;margin-top:30px}
.bars{display:flex;flex-direction:column;gap:20px;max-width:1080px}.bar{display:grid;grid-template-columns:260px 1fr 130px;align-items:center;gap:18px;font-size:24px}
.bar .track{height:38px;background:#f4f4f5;border-radius:8px;overflow:hidden}.bar .fill{height:100%;background:#a1a1aa;border-radius:8px}
.bar.me .fill{background:var(--accent)}.bar.me{font-weight:700}.bar .v{text-align:right;font-variant-numeric:tabular-nums}
.quotes{display:flex;flex-direction:column;gap:22px}.q{border-left:5px solid var(--accent);padding:4px 0 4px 22px}.q blockquote{margin:0 0 6px;font-size:23px;line-height:1.4}
.q .src{font-size:15px;color:#71717a}.q .ask{font-size:15px;color:#71717a;margin-bottom:4px;text-transform:uppercase;letter-spacing:.04em}mark{background:#fef3c7;border-radius:4px;padding:0 3px}
.fixes{display:grid;grid-template-columns:repeat(3,1fr);gap:22px}.fix{border:1px solid #e4e4e7;border-radius:14px;padding:24px}.fix .n{font-size:40px;font-weight:700;color:var(--accent)}
.fix b{display:block;font-size:21px;margin:6px 0 8px;line-height:1.25}.fix p{margin:0;font-size:16px;color:#52525b}
.big{font-size:84px;font-weight:750;letter-spacing:-2px;line-height:1}.pair{display:flex;gap:80px;align-items:flex-end;margin:10px 0 30px}.pair .l{font-size:18px;color:#71717a;margin-top:8px}
.offer{display:grid;grid-template-columns:1fr 1fr;gap:40px;align-items:start}.offer ul{margin:0;padding-left:22px;font-size:22px}.offer li{margin:0 0 10px}
.price{border:3px solid var(--accent);border-radius:16px;padding:28px}.price .amt{font-size:46px;font-weight:750}
@media print{@page{size:1280px 720px;margin:0}html,body{background:#fff}.slide{margin:0;border-radius:0;break-after:page;zoom:1!important}}
@media screen and (max-width:1320px){.slide{transform-origin:top left}}
"""

NAV = """<script>(function(){var s=[].slice.call(document.querySelectorAll('.slide')),i=0;
function fit(){var k=Math.min(1,(window.innerWidth-16)/1280);s.forEach(function(x){x.style.zoom=k})}
window.addEventListener('resize',fit);fit();
document.addEventListener('keydown',function(ev){var d={ArrowRight:1,ArrowDown:1,PageDown:1,' ':1,ArrowLeft:-1,ArrowUp:-1,PageUp:-1}[ev.key];
if(!d)return;ev.preventDefault();i=Math.max(0,Math.min(s.length-1,i+d));s[i].scrollIntoView({behavior:window.matchMedia('(prefers-reduced-motion:reduce)').matches?'auto':'smooth',block:'center'})})})();</script>"""


def _pct(v):
    return f"{v * 100:.0f}%"


def gather(folder):
    """What the slides need from a pitched prospect's folder -> dict, or None when it has no answers yet."""
    cfg, conn = config.load(folder), config.db(folder)
    try:
        m = metrics.compute(conn, cfg, 30)
        if not m["answers"]:
            return None
        me = cfg.brand.name
        rivals = [b for b in m["board"] if b["brand"] != me and b["visibility"] > 0]
        leader = rivals[0]["brand"] if rivals else None
        quotes = []
        if leader:
            pool = []
            for a in config.rows(conn, "select day, prompt, engine, text, brands from answers where answered = 1 order by day desc, id desc"):
                if leader in (a["brands"] or []) and me not in (a["brands"] or []):
                    s = proof._sentence(a["text"], leader, cfg.brands)
                    if s:
                        pool.append({"question": a["prompt"], "engine": a["engine"], "quote": s})
            for q in pool:                               # one quote a question, other engines before a repeat of one
                if len(quotes) < 3 and q["question"] not in {x["question"] for x in quotes} and q["engine"] not in {x["engine"] for x in quotes}:
                    quotes.append(q)
            for q in pool:
                if len(quotes) < 3 and q["question"] not in {x["question"] for x in quotes}:
                    quotes.append(q)
        fixes = [a for a in research.plan(conn) if a["status"] == "open"][:3]
    finally:
        conn.close()
    return {"cfg": cfg, "m": m, "leader": leader, "quotes": quotes, "fixes": fixes}


def render(d, brand, price=None, today=None):
    """The six slides as one self-contained HTML document."""
    cfg, m = d["cfg"], d["m"]
    me, name = m["me"], cfg.brand.name
    who = e(brand.get("name") or "")
    mark = f'<span class="brand"><img src="{brand["logo"]}" alt="{who}"></span>' if brand.get("logo") else f'<span class="brand">{who}</span>'
    day = (today or datetime.date.today())
    foot = lambda n: f'<div class="foot"><span>{who}</span><span>{e(name)} · {day.day} {day:%B %Y} · {n} / 6</span></div>'
    label = lambda x: ENGINES.get(x, {}).get("label", x)
    engines_used = ", ".join(label(s["engine"]) for s in m["engines"])
    lead_row = next((b for b in m["board"] if b["brand"] == d["leader"]), None)
    slides = []
    slides.append(f'<section class="slide">{mark}<div style="margin:auto 0"><div class="kicker">AI search snapshot</div>'
                  f'<h1>{e(name)}: what AI assistants tell your buyers</h1><p class="sub">{m["answers"]} answers from {e(engines_used)} '
                  f'to {m["prompts_n"]} questions your buyers ask.</p></div>{foot(1)}</section>')
    n_ans = m["answers"]
    small = n_ans < 30
    basis = f'<p class="note2">Based on {n_ans} AI answers on {day.day} {day:%B %Y}: a snapshot, not a trend.</p>'
    top = max([b["visibility"] for b in m["board"]] + [0.01])
    show = lambda named, n, v: f"{named} of {n}" if small else _pct(v)
    bars = "".join(f'<div class="bar{" me" if b["brand"] == name else ""}"><span>{e(b["brand"])}</span><div class="track"><div class="fill" style="width:{b["visibility"] / top * 100:.1f}%"></div></div>'
                   f'<span class="v">{show(b["named"], b["answers"], b["visibility"])}</span></div>' for b in m["board"][:6])
    head = (f"AI names {e(d['leader'])} in {show(lead_row['named'], lead_row['answers'], lead_row['visibility'])} answers. {e(name)}: {show(me['named'], me['answers'], me['visibility'])}."
            if lead_row else f"AI names {e(name)} in {show(me['named'], me['answers'], me['visibility'])} answers.")
    slides.append(f'<section class="slide"><div class="kicker">Who AI recommends</div><h2>{head}</h2><div class="body"><div class="bars">{bars}</div>'
                  f'<p class="note2">How many of {n_ans} answers from {e(engines_used)} name each business.</p></div>{foot(2)}</section>')
    if d["quotes"]:
        qs = "".join(f'<div class="q"><div class="ask">Asked: {e(q["question"])}</div><blockquote>{_mark(q["quote"], d["leader"])}</blockquote>'
                     f'<div class="src">{e(label(q["engine"]))}</div></div>' for q in d["quotes"])
        slides.append(f'<section class="slide"><div class="kicker">What your buyers read</div><h2>They ask, and AI answers with {e(d["leader"])}</h2>'
                      f'<div class="body"><div class="quotes">{qs}</div></div>{foot(3)}</section>')
    else:
        slides.append(f'<section class="slide"><div class="kicker">What your buyers read</div><h2>No rival is named ahead of {e(name)} yet</h2>{foot(3)}</section>')
    eng = sorted(m["engines"], key=lambda s: -s["visibility"])
    top_e = max([s["visibility"] for s in eng] + [0.01])
    ebars = "".join(f'<div class="bar me"><span>{e(label(s["engine"]))}</span><div class="track"><div class="fill" style="width:{s["visibility"] / top_e * 100:.1f}%"></div></div>'
                    f'<span class="v">{s["named"]} of {s["answers"]}</span></div>' for s in eng)
    never = [label(s["engine"]) for s in eng if not s["named"]]
    some = [label(s["engine"]) for s in eng if s["named"]]
    if never and some:
        h4 = f"Only {_list(some)} {'names' if len(some) == 1 else 'name'} {e(name)}"
        sowhat = f"Buyers who ask {_list(never)} never hear your name."
    elif never:
        h4, sowhat = f"No AI assistant names {e(name)} yet", "Every buyer who asks AI hears about someone else."
    else:
        h4, sowhat = f"Every AI assistant names {e(name)}, some more than others", "The gap is how often, not whether."
    slides.append(f'<section class="slide"><div class="kicker">Where you are missing</div><h2>{h4}</h2><div class="body"><div class="bars">{ebars}</div>'
                  f'<p class="sowhat">{e(sowhat)}</p>{basis}</div>{foot(4)}</section>')
    fixes = "".join(f'<div class="fix"><div class="n">{i}</div><b>{e(_plain(a["title"]))}</b><p>{e(_trim(a.get("why") or "", 180))}</p></div>'
                    for i, a in enumerate(d["fixes"], 1)) or '<p class="sub">The site and the answers leave nothing urgent to fix.</p>'
    slides.append(f'<section class="slide"><div class="kicker">What we would do first</div><h2>Three fixes, in order</h2><div class="body"><div class="fixes">{fixes}</div></div>{foot(5)}</section>')
    card = ""
    if price:
        card = (f'<div class="price"><div class="kicker" style="margin:0">Monthly retainer</div><div class="amt">{e(price)}</div>'
                f'<p class="sub" style="font-size:18px;margin:10px 0 0">{e(brand.get("contact") or "")}</p></div>')
    elif brand.get("contact"):
        card = f'<div class="price"><div class="kicker" style="margin:0">Talk to us</div><div class="amt" style="font-size:30px">{e(brand["contact"])}</div></div>'
    slides.append(f'<section class="slide"><div class="kicker">Next step</div><h2>Get {e(name)} named when buyers ask AI</h2><div class="body"><div class="offer"'
                  + ('' if card else ' style="grid-template-columns:1fr"') + f'>'
                  f'<ul><li>Your buyers\' questions tracked on {e(engines_used)}, every week</li><li>The fixes above, done and checked against the answers</li>'
                  f'<li>A monthly report and a page that shows what changed</li></ul>{card}</div></div>{foot(6)}</section>')
    accent = f":root{{--accent:{brand['colour']}}}" if brand.get("colour") else ":root{--accent:#e26f00;--accent-text:#c2410c}"
    return (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>{e(name)}: AI search snapshot</title><style>{CSS}{accent}</style></head><body>{"".join(slides)}{NAV}</body></html>')


def _list(xs):
    xs = [e(x) for x in xs]
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " and " + xs[-1]


def _trim(text, n):
    return text if len(text) <= n else text[:n].rsplit(" ", 1)[0].rstrip(",;:") + "…"


def _plain(t):
    return "Get listed on " + t.removeprefix("Get onto ").split("/")[0] if t.startswith("Get onto ") else t


def _mark(text, name):
    import re
    out = e(text)
    return re.sub(r"(?<![\w-])(%s)(?![\w-])" % re.escape(e(name)), r"<mark>\1</mark>", out, flags=re.I) if name else out


def write(root, site, price=None):
    """Write deck.html for a pitched prospect -> its path, or stop with what to run first."""
    folder = Path(root) / workspace.PITCHES / workspace.slug(config._dom(site))
    if not (folder / config.CONFIG).exists():
        raise SystemExit(f"{site} has not been pitched yet. Run `marmalade agency pitch {site}` first; the deck is built from its answers.")
    d = gather(folder)
    if not d:
        raise SystemExit(f"The pitch for {site} has no answers yet. Run `marmalade agency pitch {site}` again.")
    path = folder / NAME
    path.write_text(render(d, workspace.brand_for(folder) or {}, price), encoding="utf-8", newline="\n")
    return path, d
