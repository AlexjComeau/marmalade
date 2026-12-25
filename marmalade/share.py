"""Two things to post when the work pays off: win cards and a moving share chart.

Win cards: one 1200x675 card for each question an engine named you on at the latest scan and not the one before, with the question,
the sentence that names you and the day it did not. The moving chart: the share of answers that name you and your top
rivals, scan by scan, as an animated SVG page, and as an MP4 and a GIF when this machine has Chrome (or Edge, Chromium,
Brave) and ffmpeg. Nothing here makes a call to an engine: it draws the stored answers.
"""
import datetime
import re
import shutil
import subprocess
import tempfile
import textwrap
from pathlib import Path

from . import monthly, proof
from .card import CARD, FAINT, GRID, INK, MUTE, ORANGE, PAGE, RIVAL, SANS, H, W, _day, e
from .engines import ENGINES
from .report import LOGO_PATHS, LOGO_W

MAX_WINS = 6
MAX_SCANS = 12                 # the moving chart samples at most this many scans, first and last kept
TWEEN, MOVE, HOLD, START, END = 8, 0.6, 0.7, 1.2, 3.0   # frames per move; seconds moving, holding, at the start and at the end
FRAME_W, FRAME_H = 960, 540    # video frame size: 16:9, small enough for a tidy GIF


def _engine(x):
    return ENGINES.get(x, {}).get("label", x)


def _footer():
    k = 26 / 148
    return (f'<g transform="translate(60 {H - 48 - 26}) scale({k:.4f})">{LOGO_PATHS.replace("currentColor", ORANGE)}</g>'
            f'<text x="{60 + LOGO_W * k + 14:.0f}" y="{H - 48}" font-size="19" fill="{FAINT}">The open source AI visibility tracker. github.com/AlexjComeau/marmalade</text>')


def _frame(body, alt, w=W, h=H):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {W} {H}" font-family="{SANS}" role="img" aria-label="{e(alt)}">'
            f'<rect width="{W}" height="{H}" fill="{PAGE}"/><rect x="20" y="20" width="{W - 40}" height="{H - 40}" rx="24" fill="{CARD}" stroke="{GRID}" stroke-width="2"/>'
            f'{body}</svg>\n')


def _marked(line, name):
    """One line of the quote as SVG text, with `name` in bold orange wherever it appears whole."""
    out, at = [], 0
    for m in re.finditer(r"(?<!\w)" + re.escape(name) + r"(?!\w)", line, re.I):
        out.append(e(line[at:m.start()]))
        out.append(f'<tspan font-weight="700" fill="{ORANGE}">{e(m.group(0))}</tspan>')
        at = m.end()
    return "".join(out) + e(line[at:])


def _clip(lines, n):
    """At most `n` lines, the last ending in an ellipsis when some were cut."""
    if len(lines) <= n:
        return lines
    return lines[:n - 1] + [lines[n - 1].rstrip(" .,;:") + "…"]


def wins(conn, cfg, today=None):
    """The questions an engine named you on at the latest scan and not at the one before -> [diff] from `proof.diffs`,
    newest scan only, every one of them (the command draws the first MAX_WINS)."""
    gained = [d for d in proof.diffs(conn, cfg, today, limit=500) if d["you"] == "gained" and d["quote"]]
    if not gained:
        return []
    last = max(d["day"] for d in gained)
    return [d for d in gained if d["day"] == last]


def win_svg(d, cfg):
    """A win card as SVG text and its alt text."""
    me, engine = cfg.brand.name, _engine(d["engine"])
    day, prev = datetime.date.fromisoformat(d["day"]), datetime.date.fromisoformat(d["previous"])
    head = f"{engine} named {me}"
    size = min(66, int(1080 / (0.56 * len(head))))
    q = _clip(textwrap.wrap(f"“{d['question']}”", 52), 2)
    quote = _clip(textwrap.wrap(" ".join((d["quote"] or "").split()), 62), 4)
    body = [f'<rect x="60" y="56" width="{24 + 11 * len(engine)}" height="36" rx="18" fill="{GRID}"/>',
            f'<text x="{72}" y="80" font-size="19" font-weight="600" fill="{INK}">{e(engine)}</text>',
            f'<text x="{W - 60}" y="80" text-anchor="end" font-size="19" fill="{FAINT}">{e(_day(day))}</text>',
            f'<text x="60" y="{162}" font-size="{size}" font-weight="800" fill="{INK}" letter-spacing="-1">{e(engine)} named '
            f'<tspan fill="{ORANGE}">{e(me)}</tspan></text>',
            f'<text x="60" y="216" font-size="19" fill="{FAINT}">When asked</text>']
    y = 258
    for line in q:
        body.append(f'<text x="60" y="{y}" font-size="35" font-weight="600" fill="{INK}">{e(line)}</text>')
        y += 44
    y += 28
    top = y - 30
    for line in quote:
        body.append(f'<text x="86" y="{y}" font-size="28" fill="{MUTE}">{_marked(line, me)}</text>')
        y += 40
    body.append(f'<rect x="60" y="{top}" width="5" height="{y - top - 22}" rx="2.5" fill="{ORANGE}"/>')
    y += 22
    for line in (f"On {_day(prev)}, its answer to the same question did not name {me}.",
                 "Answers vary from scan to scan: this compares the latest scan with the one before."):
        body.append(f'<text x="60" y="{y}" font-size="{min(21, int(1080 / (0.5 * len(line))))}" fill="{FAINT}">{e(line)}</text>')
        y += 32
    body.append(_footer())
    alt = f"{head} on {_day(day)}. Asked: {d['question']}. The answer: {d['quote']} On {_day(prev)} its answer did not name {me}."
    return _frame("".join(body), alt), alt


# the moving chart ---------------------------------------------------------------------------------------------------

def series(m, cfg):
    """-> (days, names, {name: [share per day]}) for you and your top rivals, at most MAX_SCANS scans."""
    trend = m.get("trend") or []
    if len(trend) > MAX_SCANS:
        step = (len(trend) - 1) / (MAX_SCANS - 1)
        trend = [trend[round(i * step)] for i in range(MAX_SCANS)]
    names = [n for n in m.get("trend_names") or [cfg.brand.name] if any(r.get(n) for r in trend)] or [cfg.brand.name]
    return [r["day"] for r in trend], names, {n: [r.get(n) or 0 for r in trend] for n in names}


def _ease(f):
    return f * f * (3 - 2 * f)


X0, X1, Y0, STEP = 330, 1010, 262, 70


def _chart_head(m, days, title):
    order = {name: i for i, name in enumerate(ENGINES)}
    engines = [_engine(x) for x in sorted({x["engine"] for x in m["engines"]}, key=lambda x: (order.get(x, len(order)), x))]
    on = ", ".join(engines) if len(engines) <= 3 else f"{len(engines)} AI engines"
    a, b = (datetime.date.fromisoformat(x) for x in (days[0], days[-1]))
    sub = f"Each scan from {_day(a)} to {_day(b)}. The latest asked {m['prompts_n']} questions on {on}."
    return (f'<text x="60" y="100" font-size="{min(46, int(1080 / (0.55 * len(title))))}" font-weight="700" fill="{INK}" letter-spacing="-1">{e(title)}</text>'
            f'<text x="60" y="144" font-size="{min(21, int(1080 / (0.5 * len(sub))))}" fill="{MUTE}">{e(sub)}</text>')


def _bar(x0, w, y):
    w = max(4, w)
    return f"M{x0},{y - 14} H{x0 + w - 4} Q{x0 + w},{y - 14} {x0 + w},{y - 10} V{y + 10} Q{x0 + w},{y + 14} {x0 + w - 4},{y + 14} H{x0} Z"


def _ceiling(s):
    """The bars' full width: the highest share rounded up to the next 10 points, so a small lead is not stretched."""
    return max(0.1, -(-round(max([v for x in s.values() for v in x] + [0]) * 100) // 10) / 10)


def _name(n, own):
    n = n if len(n) <= 22 else n[:21].rstrip() + "…"
    return f'<text x="{X0 - 22}" y="{{y}}" text-anchor="end" font-size="{24 if len(n) < 16 else 19}" font-weight="{800 if own else 600}" fill="{INK}">{e(n)}</text>'


def _axis(top, rows):
    """A faint 0 and ceiling mark under the bars, so bar length reads against a stated scale."""
    yb = Y0 + rows * STEP + 4
    return (f'<path d="M{X0},{Y0 - 6} V{yb - 14}" stroke="{GRID}" stroke-width="2"/><path d="M{X1},{Y0 - 6} V{yb - 14}" stroke="{GRID}" stroke-width="2" stroke-dasharray="4 6"/>'
            f'<text x="{X0}" y="{yb + 6}" text-anchor="middle" font-size="16" fill="{FAINT}">0%</text>'
            f'<text x="{X1}" y="{yb + 6}" text-anchor="middle" font-size="16" fill="{FAINT}">{top * 100:.0f}%</text>')


def chart_frame(m, cfg, values, day, title, w=W, h=H):
    """One still of the moving chart: `values` {name: share}, `day` the scan shown."""
    days, names, s = series(m, cfg)
    top = _ceiling(s)
    body = [_chart_head(m, days, title), _axis(top, len(names)),
            f'<text x="{W - 60}" y="214" text-anchor="end" font-size="30" font-weight="700" fill="{INK}">{e(_day(datetime.date.fromisoformat(day)))}</text>']
    for i, n in enumerate(names):
        y, v = Y0 + i * STEP + 30, values[n]
        own = n == cfg.brand.name
        width = (X1 - X0) * v / top
        body.append(_name(n, own).format(y=y + 9))
        body.append(f'<path d="{_bar(X0, width, y)}" fill="{ORANGE if own else RIVAL}"/>')
        body.append(f'<text x="{X0 + max(4, width) + 14}" y="{y + 9}" font-size="26" font-weight="700" fill="{INK}">{v * 100:.0f}%</text>')
    body.append(_footer())
    return _frame("".join(body), title, w, h)


def frames(m, cfg):
    """The still frames of the chart, in order -> [(values, day, seconds to show it)]."""
    days, names, s = series(m, cfg)
    out = [({n: s[n][0] for n in names}, days[0], START)]
    for i in range(1, len(days)):
        for j in range(1, TWEEN + 1):
            f = _ease(j / TWEEN)
            vals = {n: s[n][i - 1] + (s[n][i] - s[n][i - 1]) * f for n in names}
            last = j == TWEEN
            out.append((vals, days[i] if f >= 0.5 else days[i - 1], MOVE / TWEEN + ((END if i == len(days) - 1 else HOLD) if last else 0)))
    return out


def chart_svg(m, cfg, title):
    """The moving chart as one animated SVG (it loops in any browser) and its alt text."""
    days, names, s = series(m, cfg)
    top = _ceiling(s)
    # the timeline: hold the first scan, then move to each next one and hold it; hold the last one longer
    stops = [0.0, START]
    for i in range(1, len(days)):
        stops += [stops[-1] + MOVE, stops[-1] + MOVE + (END if i == len(days) - 1 else HOLD)]
    total = stops[-1]
    kt = ";".join(f"{t / total:.4f}" for t in stops)
    at = lambda i: stops[2 * i] if i else 0.0       # when the move to scan i has finished
    seq = lambda xs: [xs[0]] + [x for v in xs for x in (v, v)][1:]   # each value held over its pair of stops
    body = [_chart_head(m, days, title), _axis(top, len(names))]
    for i, day in enumerate(days):                    # the day label: one per scan, shown from its arrival to the next
        start, stop = at(i), (at(i + 1) - MOVE / 2 if i + 1 < len(days) else total)
        show = f"{(start - (MOVE / 2 if i else 0)) / total:.4f}"
        vals = "0;1;0" if i + 1 < len(days) else "0;1"
        times = f"0;{show};{stop / total:.4f}" if i + 1 < len(days) else f"0;{show}"
        if i == 0:
            vals, times = ("1;0", f"0;{stop / total:.4f}") if len(days) > 1 else ("1", "0")
        body.append(f'<text x="{W - 60}" y="214" text-anchor="end" font-size="30" font-weight="700" fill="{INK}" opacity="{1 if i == 0 else 0}">'
                    f'{e(_day(datetime.date.fromisoformat(day)))}<animate attributeName="opacity" values="{vals}" keyTimes="{times}" calcMode="discrete" dur="{total:.2f}s" repeatCount="indefinite"/></text>')
    for r, n in enumerate(names):
        y = Y0 + r * STEP + 30
        own = n == cfg.brand.name
        widths = [max(4, (X1 - X0) * v / top) for v in s[n]]
        ws = seq(widths)
        body.append(_name(n, own).format(y=y + 9))
        body.append(f'<rect x="{X0}" y="{y - 14}" height="28" rx="4" width="{ws[0]:.1f}" fill="{ORANGE if own else RIVAL}">'
                    f'<animate attributeName="width" values="{";".join(f"{x:.1f}" for x in ws)}" keyTimes="{kt}" dur="{total:.2f}s" repeatCount="indefinite"/></rect>')
        for i, v in enumerate(s[n]):                  # the percentage rides the bar's end and changes when the bar lands
            start = at(i)
            stop = at(i + 1) if i + 1 < len(days) else total
            xs = seq([X0 + w + 14 for w in widths])
            vis = "1;0" if i == 0 else "0;1;0" if i + 1 < len(days) else "0;1"
            vt = (f"0;{stop / total:.4f}" if i == 0 else f"0;{start / total:.4f};{stop / total:.4f}" if i + 1 < len(days) else f"0;{start / total:.4f}")
            if len(days) == 1:
                vis, vt = "1", "0"
            body.append(f'<text y="{y + 9}" x="{xs[0]:.1f}" font-size="26" font-weight="700" fill="{INK}" opacity="{1 if i == 0 else 0}">{v * 100:.0f}%'
                        f'<animate attributeName="x" values="{";".join(f"{x:.1f}" for x in xs)}" keyTimes="{kt}" dur="{total:.2f}s" repeatCount="indefinite"/>'
                        f'<animate attributeName="opacity" values="{vis}" keyTimes="{vt}" calcMode="discrete" dur="{total:.2f}s" repeatCount="indefinite"/></text>')
    body.append(_footer())
    alt = (f"{title}. " + "; ".join(f"{n}: {s[n][0] * 100:.0f}% on {days[0]}, {s[n][-1] * 100:.0f}% on {days[-1]}" for n in names) + ".")
    return _frame("".join(body), alt), alt


def video(m, cfg, title, stem, run=subprocess.run):
    """Write `stem`.mp4 and `stem`.gif -> ([written paths], None) or ([], why not)."""
    exe, ff = monthly.browser(), shutil.which("ffmpeg")
    if not exe or not ff:
        return [], "the MP4 and GIF need " + " and ".join(x for x, ok in (("Chrome, Edge, Chromium or Brave", exe), ("ffmpeg", ff)) if not ok)
    stills = frames(m, cfg)
    cols = min(10, len(stills))
    rows = -(-len(stills) // cols)
    grid = "".join(chart_frame(m, cfg, v, d, title, FRAME_W, FRAME_H) for v, d, _ in stills)
    page = (f'<!doctype html><html><head><meta charset="utf-8"><style>html,body{{margin:0;background:{PAGE}}}'
            f'body{{display:grid;grid-template-columns:repeat({cols},{FRAME_W}px);grid-auto-rows:{FRAME_H}px}}svg{{display:block}}</style></head><body>{grid}</body></html>')
    stem = Path(stem).resolve()
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        (tmp / "grid.html").write_text(page, encoding="utf-8")
        shot = tmp / "grid.png"
        run([exe, "--headless=new", "--disable-gpu", "--no-first-run", f"--user-data-dir={tmp / 'profile'}", "--hide-scrollbars",
             "--force-device-scale-factor=1", f"--window-size={cols * FRAME_W},{rows * FRAME_H}", f"--screenshot={shot}", (tmp / "grid.html").as_uri()],
            capture_output=True, timeout=180, check=False)
        if not shot.exists():
            return [], "the browser did not draw the frames"
        (tmp / "f").mkdir()
        run([ff, "-y", "-loglevel", "error", "-i", str(shot), "-vf", f"untile={cols}x{rows}", "-frames:v", str(len(stills)), str(tmp / "f" / "%04d.png")],
            capture_output=True, timeout=180, check=False)
        files = sorted((tmp / "f").glob("*.png"))
        if len(files) < len(stills):
            return [], "ffmpeg could not cut the frames"
        listing = "".join(f"file '{f.as_posix()}'\nduration {s:.4f}\n" for f, (_, _, s) in zip(files, stills)) + f"file '{files[len(stills) - 1].as_posix()}'\n"
        (tmp / "list.txt").write_text(listing, encoding="utf-8")
        src = [ff, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(tmp / "list.txt")]
        mp4, gif = stem.with_name(stem.name + ".mp4"), stem.with_name(stem.name + ".gif")
        run(src + ["-vf", "fps=30,format=yuv420p", "-c:v", "libx264", "-movflags", "+faststart", str(mp4)], capture_output=True, timeout=300, check=False)
        run(src + ["-vf", "fps=15,scale=800:-1:flags=lanczos,split[a][b];[a]palettegen=stats_mode=diff[p];[b][p]paletteuse=dither=bayer:bayer_scale=4", str(gif)],
            capture_output=True, timeout=300, check=False)
    made = [p for p in (mp4, gif) if p.exists() and p.stat().st_size > 0]
    return made, (None if made else "ffmpeg could not write the video")


def png(svg_path, run=subprocess.run):
    """Save `svg_path` as a 2400x1350 PNG beside it with a local Chrome-family browser -> the PNG's path, or None."""
    exe = monthly.browser()
    if not exe:
        return None
    svg_path = Path(svg_path).resolve()
    out = svg_path.with_suffix(".png")
    with tempfile.TemporaryDirectory() as profile:
        run([exe, "--headless=new", "--disable-gpu", "--no-first-run", f"--user-data-dir={profile}", "--hide-scrollbars",
             "--force-device-scale-factor=2", f"--window-size={W},{H}", f"--screenshot={out}", svg_path.as_uri()],
            capture_output=True, timeout=120, check=False)
    return out if out.exists() and out.stat().st_size > 0 else None


# CSS cannot stop an SVG's own animation, so a visitor who asks for less motion gets the last frame, held.
STILL = """<script>if(window.matchMedia('(prefers-reduced-motion:reduce)').matches)document.querySelectorAll('figure svg').forEach(function(s){
var a=s.querySelector('animate');if(a){s.pauseAnimations();s.setCurrentTime(parseFloat(a.getAttribute('dur'))-0.1)}})</script>"""


def gallery(items, title, note):
    """A plain page that shows each card with links to its files. `items`: [(svg_text, alt, {label: file name})]."""
    cards = "".join(f'<figure><div role="img" aria-label="{e(alt)}">{svg}</div><figcaption>'
                    + " · ".join(f'<a href="{e(f)}" download>{e(label)}</a>' for label, f in files.items()) + "</figcaption></figure>"
                    for svg, alt, files in items)
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(title)}</title>
<style>
body{{margin:0;padding:24px;background:{PAGE};color:{INK};font:16px/1.5 {SANS};-webkit-font-smoothing:antialiased;overflow-wrap:break-word}}
main{{max-width:1200px;margin:0 auto}} h1{{font-size:24px;margin:0 0 4px}} p{{color:{MUTE};margin:0 0 20px}}
figure{{margin:0 0 28px}} figure svg{{display:block;width:100%;height:auto}} figcaption{{margin-top:8px}} a{{color:{INK};font-weight:600}}
video,img.anim{{display:block;width:100%;height:auto;border-radius:12px}}
a:focus-visible{{outline:2px solid {ORANGE};outline-offset:2px}}
@media (pointer:coarse){{figcaption a{{display:inline-block;padding:10px 0}}}}
</style></head><body><main><h1>{e(title)}</h1><p>{e(note)}</p>{cards}</main>{STILL}</body></html>
"""


def slug(text, n=40):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:n].rstrip("-") or "win"
