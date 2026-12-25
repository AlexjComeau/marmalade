"""The shareable "who AI names" card: a 1200x675 SVG from the stored answers, and a plain page to save it as a PNG.

Ranked bars on a white card in the report's Graphite theme (neutral greys, your brand in Marmalade orange), the share
of answers that name each brand, and a footer that says where the numbers come from. Nothing here makes a call: it only
draws what `metrics.compute` returns.
"""
import datetime
import html
import json
import urllib.parse

from .engines import ENGINES
from .report import LOGO_PATHS, LOGO_W

SANS = "-apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif"
# the report's Graphite theme, light: a white card on a pale grey page, ink, two greys for text, and orange for you
ORANGE, INK, PAGE, CARD, MUTE, FAINT, GRID, RIVAL = "#E26F00", "#09090B", "#FAFAFA", "#FFFFFF", "#52525B", "#71717A", "#E4E4E7", "#909099"
W, H = 1200, 675
TITLE = "Who AI names when buyers ask"
e = lambda s: html.escape(str(s), quote=True)


def _join(items):
    return ", ".join(items[:-1]) + " and " + items[-1] if len(items) > 1 else (items[0] if items else "")


def _about(m):
    """The topics of the answers counted, busiest first: at most three, then how many more."""
    topics = [t["topic"] for t in sorted(m["topics"], key=lambda t: (-t["answers"], t["topic"])) if t["topic"] != "General"]
    if len(topics) <= 3:
        return _join(topics)
    more = len(topics) - 3
    return ", ".join(topics[:3]) + f" and {more} more topic{'s' if more > 1 else ''}"


def _day(d):
    return f"{d.day} {d:%B %Y}"                # no %-d: Windows' strftime refuses it


def _when(m):
    """When the answers drawn were asked: one day, or the first and last day in the window."""
    days = sorted(t["day"] for t in m.get("trend") or []) or [m["latest"]["day"] or m["to"]]
    a, b = datetime.date.fromisoformat(days[0]), datetime.date.fromisoformat(m["latest"]["day"] or days[-1])
    if a == b:
        return _day(a)
    return (f"{a.day} {a:%B} to {_day(b)}" if a.year == b.year else f"{_day(a)} to {_day(b)}")


def _label(name, bold):
    """A brand name sized to fit left of the bars: smaller when long, cut short with an ellipsis past that."""
    room, per = 268, 0.58 if bold else 0.55     # pixels left of the bars; width of a character per pixel of font size
    size = min(26, int(room / (per * max(1, len(name)))))
    if size >= 16:
        return name, size
    return name[:int(room / (per * 16)) - 1].rstrip() + "\u2026", 16


def _sub(y, line):
    """A subtitle line, shrunk to fit the card."""
    return f'<text x="60" y="{y}" font-size="{min(21, int(1080 / (0.5 * len(line))))}" fill="{MUTE}">{e(line)}</text>'


def _board(m, rows, highlight):
    board = [s for s in m["board"] if s["named"]][:rows]
    if highlight and not any(s["own"] for s in board):
        me = next((s for s in m["board"] if s["own"]), None)
        if me:
            board = board[:rows - 1] + [me]
    return board


def svg(m, cfg, title=None, about=None, rows=6, highlight=True):
    """The card as SVG text and its alt text. `m` is `metrics.compute(conn, cfg, days)`."""
    title = title or TITLE
    about = (about or "").strip() or _about(m)
    board = _board(m, rows, highlight)
    if not any(s["visibility"] > 0 for s in board):
        raise SystemExit("No tracked brand is named in these answers yet, so there is nothing to draw.")
    order = {name: i for i, name in enumerate(ENGINES)}
    labels = [ENGINES.get(x, {}).get("label", x) for x in sorted({x["engine"] for x in m["engines"]}, key=lambda x: (order.get(x, len(order)), x))]
    named_by = _join(labels)
    when = _when(m)
    asked = f" about {about}" if about else ""
    top = max((s["visibility"] for s in board), default=0) or 1
    size = min(50, int(1080 / (0.55 * len(title))))          # one line, whatever the title's length
    x0, x1, y0, step = 330, 1010, 236, 58
    body = [f'<rect width="{W}" height="{H}" fill="{PAGE}"/>',
            f'<rect x="20" y="20" width="{W - 40}" height="{H - 40}" rx="24" fill="{CARD}" stroke="{GRID}" stroke-width="2"/>',
            f'<text x="60" y="104" font-size="{size}" font-weight="700" fill="{INK}" letter-spacing="-1.2">{e(title)}</text>',
            _sub(150, f'Share of {m["answers"]:,} AI answers that name each brand, to {m["prompts_n"]} questions{asked}.'),
            _sub(178, f"Asked on {named_by}, {when}.")]
    for i, s in enumerate(board):
        y = y0 + i * step
        w = max(4, (x1 - x0) * s["visibility"] / top)
        fill = ORANGE if s["own"] or not highlight else RIVAL
        weight = 800 if highlight and s["own"] else 600
        name, fs = _label(s["brand"], weight > 600)
        body.append(f'<text x="{x0 - 22}" y="{y + 9}" text-anchor="end" font-size="{fs}" font-weight="{weight}" fill="{INK}">{e(name)}</text>')
        body.append(f'<path d="M{x0},{y - 12} H{x0 + w - 4} Q{x0 + w},{y - 12} {x0 + w},{y - 8} V{y + 8} Q{x0 + w},{y + 12} {x0 + w - 4},{y + 12} H{x0} Z" fill="{fill}"/>')
        body.append(f'<text x="{x0 + w + 14}" y="{y + 9}" font-size="26" font-weight="700" fill="{INK}">{s["visibility"] * 100:.0f}%</text>')
    body.append(f'<path d="M{x0},{y0 - 30} V{y0 + (len(board) - 1) * step + 26}" stroke="{GRID}" stroke-width="2"/>')
    k = 26 / 148                                    # the logo 26 px tall, on the baseline of the line beside it
    body.append(f'<g transform="translate(60 {H - 48 - 26}) scale({k:.4f})">{LOGO_PATHS.replace("currentColor", ORANGE)}</g>')
    body.append(f'<text x="{60 + LOGO_W * k + 14:.0f}" y="{H - 48}" font-size="19" fill="{FAINT}">The open source AI visibility tracker. github.com/AlexjComeau/marmalade</text>')
    alt = (f"{title}: " + "; ".join(f"{s['brand']} {s['visibility'] * 100:.0f}%" for s in board)
           + f". Share of {m['answers']} answers to {m['prompts_n']} questions{asked}, from {named_by}, {when}.")
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" font-family="{SANS}" role="img" aria-label="{e(alt)}">'
            f'<title>{e(title)}</title>{"".join(body)}</svg>\n'), alt


def page(svg_text, alt, title, name="marmalade-card"):
    """A self-contained page that shows the card and saves it as a 2400x1350 PNG or as the SVG, both called `name`."""
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(title)}</title>
<style>
body{{margin:0;padding:24px;background:{PAGE};color:{INK};font:16px/1.5 {SANS};-webkit-font-smoothing:antialiased}}
main{{max-width:1200px;margin:0 auto}}
.card{{display:block;width:100%;height:auto}}
.card svg{{display:block;width:100%;height:auto}}
p{{margin:16px 0 0}}
button{{font:inherit;font-weight:600;color:#fff;background:{INK};border:0;border-radius:999px;padding:10px 20px;cursor:pointer}}
a{{color:{INK};margin-left:16px}}
button:focus-visible,a:focus-visible{{outline:2px solid {ORANGE};outline-offset:2px}}
h1{{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%);white-space:nowrap}}
</style></head><body><main>
<h1>{e(title)}</h1>
<div class="card" role="img" aria-label="{e(alt)}">{svg_text}</div>
<p><button id="png" type="button">Download PNG</button> <a id="svg" download="{e(name)}.svg" href="data:image/svg+xml;charset=utf-8,{urllib.parse.quote(svg_text)}">Download SVG</a></p>
<p id="note" role="status" style="color:{FAINT}"></p>
</main>
<script>
var url = document.getElementById("svg").href;      // the SVG exactly as written, not as the browser re-serialises it
var name = {json.dumps(name)};
function fail() {{ document.getElementById("note").textContent = "Could not draw the PNG here. Use the SVG link instead."; }}
document.getElementById("png").onclick = function () {{
  var img = new Image();
  img.onload = function () {{
    try {{
      var c = document.createElement("canvas");
      c.width = {W * 2}; c.height = {H * 2};
      c.getContext("2d").drawImage(img, 0, 0, c.width, c.height);
      c.toBlob(function (b) {{
        if (!b) {{ fail(); return; }}
        var a = document.createElement("a");
        a.href = URL.createObjectURL(b); a.download = name + ".png";
        document.body.appendChild(a); a.click(); a.remove();
      }}, "image/png");
    }} catch (err) {{ fail(); }}
  }};
  img.onerror = fail;
  img.src = url;
}};
</script></body></html>
"""
