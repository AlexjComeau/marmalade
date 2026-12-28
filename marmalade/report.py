"""One self-contained HTML report, plus CSV export. No build step, no server, no scripts from a CDN."""
import csv
import datetime
import html
import json
import os
import re

from . import config, engines, layout, metrics, research, score, workbench
from .engines import ENGINES
from .i18n import COUNTRY_NAMES, EN, Lang

# The Graphite theme: neutral greys, white cards, and one accent, Marmalade orange, for you and the logo.
# Categorical slots, light and dark, checked with a colour-blindness validator against the card surface (#ffffff,
# and #131316 in dark) for neighbouring slots. Slot 1 is always you; competitors get blue, teal and violet. Blue and violet
# are hard to tell apart for some colour-blind readers, so the fourth line is dashed and its swatch hollow: no line
# relies on colour alone, and every line is also labelled at its end.
LIGHT = ["#e26f00", "#3b82f6", "#0d9488", "#8b5cf6"]      # you stay Marmalade orange; every line is at least 3:1 on the light page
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
:root{--page:#fafafa;--surface:#ffffff;--ink:#09090b;--ink2:#52525b;--muted:#71717a;--grid:#e4e4e7;--axis:#d4d4d8;--accent:#e26f00;--accent-text:#c2410c;--bar:#82828c;
--s1:%s;--s2:%s;--s3:%s;--s4:%s;--good:#15803d;--bad:#b91c1c;--good-bg:#dcfce7;--bad-bg:#fee2e2;--chip:#f4f4f5;--shadow:0 1px 2px rgba(9,9,11,.05)}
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
.barcell{width:28%%;min-width:100px}svg[tabindex]:focus-visible{outline:2px solid var(--s2);outline-offset:4px;border-radius:4px}.you{font-size:12px;background:var(--chip);border:1px solid var(--grid);border-radius:999px;padding:0 7px;margin-left:6px;color:var(--ink2)}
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
.first{margin-top:12px}.first ol{margin:8px 0 6px;padding-left:22px}.first li{margin:4px 0;overflow-wrap:anywhere}.first a{color:var(--accent-text);font-size:13px}.first li a{color:inherit;font-size:inherit}
a{color:inherit}footer{margin-top:48px;color:var(--muted);font-size:13px}.wrap{word-break:break-word}
.client{font-size:15px;color:var(--ink2);margin:-8px 0 12px}.filters{display:flex;flex-wrap:wrap;gap:10px 14px;align-items:center;margin:0 0 8px}.grp{display:flex;flex-wrap:wrap;gap:6px;align-items:center}.lbl{font-size:12px;color:var(--muted)}.tog{font:inherit;font-size:11.5px;background:var(--chip);color:var(--ink2);border:1px solid var(--muted);border-radius:999px;padding:1px 9px;cursor:pointer}.tog[aria-pressed="false"]{background:transparent;border-style:dashed;text-decoration:line-through}.tog:focus-visible,.find:focus-visible{outline:2px solid var(--accent);outline-offset:2px}.find{font:inherit;font-size:13px;padding:5px 10px;border:1px solid var(--muted);border-radius:8px;background:var(--surface);color:var(--ink);min-width:230px}.hide{display:none}#count{font-size:12.5px;color:var(--muted);margin:0 0 8px;min-height:1.2em}.quote{margin:0 0 14px;padding:0 0 0 14px;border-left:3px solid var(--s1)}.quote:last-child{margin-bottom:0}.quote p{margin:0 0 3px}.quote cite{font-style:normal;font-size:12.5px;color:var(--muted)}
.brand.agency{color:var(--ink);font-size:17px;font-weight:700;letter-spacing:-.2px}.brand.agency img{display:block;max-height:36px;max-width:220px}
@media print{:root{--page:#fff;--surface:#fff;--ink:#09090b;--ink2:#52525b;--muted:#71717a;--grid:#e4e4e7;--axis:#d4d4d8;--accent-text:#c2410c;--bar:#82828c;--s1:%s;--s2:%s;--s3:%s;--s4:%s;--good:#15803d;--bad:#b91c1c;--good-bg:#dcfce7;--bad-bg:#fee2e2;--chip:#f4f4f5;--shadow:none}body{font-size:12.5px}main{max-width:none;padding:0}#tip,.filters,#count,.find{display:none}.card,.tile,tr,figure,svg,.quote,li{break-inside:avoid}h2,h3,h2+.note{break-after:avoid}.scroll{overflow:visible}a{color:inherit;text-decoration:none}}
""" % (*LIGHT, *DARK, *LIGHT) + """
.proof{display:grid;grid-template-columns:repeat(auto-fit,minmax(320px,1fr));gap:12px}.pf{display:flex;flex-direction:column;gap:10px}
.pf-h{display:flex;gap:10px;align-items:flex-start}.pf-n{flex:none;width:22px;height:22px;border-radius:50%;background:var(--surface);border:2px solid var(--accent);color:var(--ink);font-size:12px;font-weight:600;display:grid;place-items:center}
.pf-m{display:flex;align-items:center;gap:14px;flex-wrap:wrap}.pf-m>div{display:flex;flex-direction:column}.pf-l{font-size:11.5px;color:var(--muted);text-transform:uppercase;letter-spacing:.04em}
.pf-v{font-size:26px;font-weight:650;font-variant-numeric:tabular-nums;line-height:1.1}.pf-arrow{color:var(--muted);font-size:18px}
.pf-q{border-left:3px solid var(--grid);padding:2px 0 2px 10px;font-size:13.5px}.pf-q.now{border-left-color:var(--good)}.pf-q q{display:block;margin-top:2px;color:var(--ink2)}
.spark{display:block;margin-top:8px;width:100%;max-width:220px;height:34px}.spark-cap{font-size:11px;color:var(--muted)}.hm td.c>b{display:block;padding:7px 4px}
.hm td.c{text-align:center;font-variant-numeric:tabular-nums;font-size:13px;padding:0;min-width:64px}.hm td.c a{display:block;padding:7px 4px;color:inherit;text-decoration:none;border-radius:6px}
.hm td.c a:hover,.hm td.c a:focus-visible{outline:2px solid var(--accent);outline-offset:-2px}.hm th.c{text-align:center;font-size:12px}.hm td.q{max-width:340px;min-width:160px;position:sticky;left:0;background:var(--surface);z-index:1}.hm td.c.few a{opacity:.65}
.hm .lead{display:block;font-size:10.5px;color:var(--ink);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:90px;margin:0 auto}
.hm-key{display:flex;align-items:center;gap:6px;font-size:12px;color:var(--muted);margin:8px 0 0}.hm-key i{display:inline-block;width:22px;height:12px;border-radius:3px}
.qr:target,.qr:target+.arow{outline:2px solid var(--accent);outline-offset:-2px}
.rv{display:flex;flex-direction:column;gap:8px}.rv-h{display:flex;justify-content:space-between;align-items:center;gap:8px}.rv ul{margin:0;padding-left:18px;font-size:13.5px}.rv li{margin:0 0 4px}
mark{background:var(--good-bg);color:var(--good);border-radius:3px;padding:0 2px}mark.lost{background:var(--bad-bg);color:var(--bad)}mark.rival{background:var(--chip);color:var(--ink)}
.mark text{pointer-events:none}@media print{.proof{grid-template-columns:1fr 1fr}}
.toc{position:sticky;top:0;z-index:5;display:flex;align-items:center;gap:2px;margin:0 -16px 20px;padding:0 16px;background:var(--page);border-bottom:1px solid var(--grid);font-size:13px}
.toc a{color:var(--ink2);text-decoration:none}.toc a:hover{color:var(--ink)}.toc-row{display:flex;flex:1;min-width:0;overflow-x:auto;scrollbar-width:none;-webkit-mask-image:linear-gradient(to right,#000 calc(100% - 20px),transparent);mask-image:linear-gradient(to right,#000 calc(100% - 20px),transparent)}.toc-row.cut{-webkit-mask-image:linear-gradient(to right,transparent,#000 36px,#000 calc(100% - 20px),transparent);mask-image:linear-gradient(to right,transparent,#000 36px,#000 calc(100% - 20px),transparent)}.toc-row::-webkit-scrollbar{display:none}
.toc-row a{padding:12px 10px;white-space:nowrap}.toc-row a[aria-current]{color:var(--ink);font-weight:600;box-shadow:inset 0 -2px 0 var(--accent)}
.toc a:focus-visible,.toc summary:focus-visible,.fold>summary:focus-visible{outline:2px solid var(--accent);outline-offset:-2px;border-radius:6px}
.toc-all{margin:0}.toc-all>summary,.fold>summary{list-style:none}.toc-all>summary::-webkit-details-marker,.fold>summary::-webkit-details-marker{display:none}
.toc-all>summary{padding:12px 12px 12px 0;color:var(--ink);font-weight:600;white-space:nowrap}
.toc-all>summary::after,.fold>summary::before{content:"";display:inline-block;width:6px;height:6px;border-right:1.5px solid currentColor;border-bottom:1.5px solid currentColor}
.toc-all>summary::after{margin:0 0 3px 8px;transform:rotate(45deg)}.toc-all[open]>summary::after{margin-bottom:-1px;transform:rotate(-135deg)}
.toc-list{position:absolute;left:16px;right:16px;top:100%;display:grid;grid-template-columns:repeat(auto-fill,minmax(190px,1fr));gap:14px 22px;max-height:70vh;overflow:auto;
padding:14px 16px;background:var(--surface);border:1px solid var(--axis);border-radius:12px;box-shadow:0 8px 24px rgba(0,0,0,.14)}
.toc-list a{display:block;padding:3px 0}.toc-list b a{color:var(--ink);padding-bottom:5px}.toc-top{flex:none;display:grid;place-items:center;width:32px;height:32px;border-radius:8px}
.live{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:10px 0 12px}.live .note{margin:0}
.live input{font:inherit;font-size:13px;min-height:34px;padding:5px 10px;border:1px solid var(--axis);border-radius:8px;background:var(--surface);color:var(--ink);flex:1 1 200px;max-width:320px;min-width:0}
.live button{font:inherit;font-size:13px;font-weight:600;min-height:34px;padding:5px 14px;border-radius:8px;border:1px solid var(--ink);background:var(--ink);color:var(--surface);cursor:pointer}
.live button:focus-visible,.live input:focus-visible{outline:2px solid var(--accent);outline-offset:2px}.busy button{opacity:.55;pointer-events:none}.busy{cursor:progress}
.live-note{margin:0 0 16px}.live-note ul{margin:6px 0 0;padding-left:18px;font-size:13.5px}.live-note li{margin:3px 0}.live-note p{margin:4px 0 0}
.toast{position:fixed;left:50%;bottom:18px;transform:translateX(-50%);z-index:6;display:flex;gap:10px;align-items:flex-start;width:max-content;max-width:min(92vw,640px);margin:0;padding:10px 10px 10px 16px;border-radius:10px;
background:var(--ink);color:var(--surface);font-size:13.5px;box-shadow:0 8px 24px rgba(0,0,0,.2);animation:toast .3s 9s forwards}@keyframes toast{to{opacity:0;visibility:hidden}}.toast.stay{animation:none}.toast[hidden]{display:none}.toast code{font-size:12.5px;overflow-wrap:anywhere}.toast button{flex:none;font:inherit;font-size:16px;line-height:1;width:28px;height:28px;border:0;border-radius:6px;background:transparent;color:inherit;cursor:pointer}.toast button:focus-visible{outline:2px solid var(--accent);outline-offset:1px}
@media (prefers-reduced-motion:reduce){.toast{animation-duration:.01s}}@media print{.live,.live-note,.toast,.act-set{display:none}}
.fold{margin:40px 0 0}.fold>summary{display:flex;align-items:center;gap:10px;padding:11px 0;border-top:1px solid var(--axis);font-size:12px;font-weight:600;
text-transform:uppercase;letter-spacing:.06em;color:var(--ink2)}.fold>summary::before{margin:0 2px 0 3px;transform:rotate(-45deg)}.fold[open]>summary::before{margin:0 2px 3px 3px;transform:rotate(45deg)}
.fold>summary .note{margin:0;font-weight:400;text-transform:none;letter-spacing:0}.fold>summary+h2{margin-top:12px}.solo{margin:40px 0 0;border-top:1px solid var(--axis)}.solo>h2:first-child{margin-top:24px}html{scroll-padding-top:58px}
a:focus-visible,summary:focus-visible{outline:2px solid var(--accent);outline-offset:2px;border-radius:4px}
@media (pointer:coarse){.tog,.find,.live input,.live button{min-height:40px}.tog{padding:6px 14px}.toc-top{width:40px;height:40px}details>summary{padding:8px 0}.toc-all>summary{padding:12px 12px 12px 0}}
@media print{.toc{display:none}.fold{margin-top:20px}.fold>summary::before{display:none}}
"""

e = html.escape


def _hl(text, names, cls=""):
    """Escape `text` and wrap each of `names` in it in <mark>."""
    out = e(text or "")
    for n in sorted({x for x in names if x}, key=len, reverse=True):
        out = re.sub(r"(?<![\w-])(%s)(?![\w-])" % re.escape(e(n)), lambda mo: f'<mark{" class=" + chr(34) + cls + chr(34) if cls else ""}>{mo.group(1)}</mark>', out, flags=re.I)
    return out


def _qid(prompt, country=None):
    """A stable id for a question's row in the Questions table, so the heatmap can link to it."""
    import hashlib
    return "q-" + hashlib.sha1(f"{prompt}|{country or ''}".encode()).hexdigest()[:10]


def _heat(v):
    """A cell's background for a share v: the accent at a strength that steps with v, so 0% is plain."""
    return "" if not v else f"background:color-mix(in srgb,var(--accent) {round(8 + v * 62)}%,transparent)"


def _spark(values, label=""):
    """A small line of `values` (shares, None for a missing day) with the last point marked -> inline SVG, or "" under 3 points."""
    pts = [(i, v) for i, v in enumerate(values) if v is not None]
    if len(pts) < 3:
        return ""
    W, H, P = 220, 34, 3
    lo, hi = min(v for _, v in pts), max(v for _, v in pts)
    if hi - lo < 0.10:                                  # at least ten points tall, so a small wobble stays small
        mid = (hi + lo) / 2
        lo, hi = max(0.0, mid - 0.05), max(0.0, mid - 0.05) + 0.10
    span = hi - lo
    x = lambda i: P + (W - 2 * P) * i / max(1, len(values) - 1)
    y = lambda v: H - P - (H - 2 * P) * (v - lo) / span
    line = " ".join(f"{x(i):.1f},{y(v):.1f}" for i, v in pts)
    area = f"{x(pts[0][0]):.1f},{H} {line} {x(pts[-1][0]):.1f},{H}"
    li, lv = pts[-1]
    return (f'<svg class="spark" viewBox="0 0 {W} {H}" preserveAspectRatio="none" role="img" aria-label="{e(label)}">'
            f'<polygon points="{area}" fill="var(--accent)" opacity=".12"/><polyline points="{line}" fill="none" stroke="var(--accent)" stroke-width="2" '
            f'vector-effect="non-scaling-stroke" stroke-linejoin="round"/><circle cx="{x(li):.1f}" cy="{y(lv):.1f}" r="3" fill="var(--accent)"/></svg>')


def _grid(m, L=EN, printed=False):
    """Each question against each engine, coloured by how often that engine names you -> HTML, or "" with one engine
    or one question. A cell links to the question's answers further down; `printed` drops the heading, links and script."""
    g = m.get("grid") or {}
    rows, engs = g.get("rows") or [], g.get("engines") or []
    if len(rows) < 2 or len(engs) < 2:
        return ""
    label = lambda x: ENGINES.get(x, {}).get("label", x)
    me, several = m["brand"], len({r["country"] for r in rows}) > 1
    note = (L("Each question on each engine: the share of its answers that name you. The darker the cell, the more often you are named. The small name under each share is the brand that engine names most for that question. Pale cells rest on fewer than 5 answers.")
            if printed else L("Each question on each engine: the share of its answers that name you. The darker the cell, the more often you are named. The small name under each share is the brand that engine names most for that question. Pale cells rest on fewer than 5 answers. A cell jumps to that question and opens its answers."))
    h = [("" if printed else f'<h2 id="grid">{L("Where AI names you")}</h2>') + f'<p class="note">{note}</p>'
         f'<div class="card scroll"><table class="hm"><tr><th>{L("Question")}</th>' + "".join(f'<th class="c">{e(label(x))}</th>' for x in engs) + f'<th class="c">{L("All")}</th></tr>']
    for r in rows:
        cells = []
        for x in engs:
            c = r["cells"].get(x)
            if not c:
                cells.append('<td class="c note">-</td>')
                continue
            lead = c.get("leader")
            tip = L("{engine}: named you in {named} of {answers}", engine=label(x), named=c["named"], answers=L.n(c["n"], "answer")) + (
                ". " + L("Named most: {brand}", brand=lead) if lead else "")
            sub_ = f'<span class="lead">{e(L("you") if lead == me else lead)}</span>' if lead else ""
            link = "" if printed else f' href="#{_qid(r["prompt"], r["country"] if several else None)}"'
            cells.append(f'<td class="c{" few" if c["n"] < 5 else ""}" style="{_heat(c["visibility"])}"><a{link} title="{e(tip)}">{pct(c["visibility"])}{sub_}</a></td>')
        q = e(r["prompt"]) + (f' <span class="chip">{e(r["country"])}</span>' if several else "")
        h.append(f'<tr><td class="q wrap">{q}<div class="note">{e(r["topic"])}</div></td>{"".join(cells)}<td class="c" style="{_heat(r["visibility"])}"><b>{pct(r["visibility"])}</b></td></tr>')
    key = "".join(f'<i style="{_heat(v) or "border:1px solid var(--grid)"}"></i>{pct(v)}' for v in (0, .25, .5, .75, 1))
    h.append(f'</table><div class="hm-key">{L("Named in")} {key}</div></div>' + ("" if printed else GRID_JS))
    return "".join(h)


# A heatmap link lands on its question: the filters are cleared if they hide it, and its answers open.
GRID_JS = """<script>(function(){function go(){var id=location.hash.slice(1);if(id.indexOf('q-')!==0)return;var r=document.getElementById(id);if(!r)return;
if(r.classList.contains('hide')){var b=document.getElementById('reset');if(b)b.click()}var a=r.nextElementSibling;
if(a&&a.classList.contains('arow')){var d=a.querySelector('details');if(d)d.open=true}r.scrollIntoView({block:'start'})}
window.addEventListener('hashchange',go);go()})();</script>"""


def _openings(m, L=EN):
    """The topics where you trail the brand named most, sized by AI searches when `marmalade volume` has run -> HTML."""
    rows = m.get("openings") or []
    if not rows:
        return ""
    sized = any(o["searches"] is not None for o in rows)
    money = any(o["worth"] is not None for o in rows)
    cur = e(m.get("currency") or "$")
    note = (L("Topics where another brand is named more often than you. AI searches a month is how often people ask AI tools about the topic's name, from the last `marmalade volume`. Searches at stake is that number times the gap between the leader's share of answers and yours: the size of the gap, not traffic you lost.")
            if sized else L("Topics where another brand is named more often than you, biggest gap first. Run `marmalade volume` (about a cent) to size each one by how often people ask AI about it."))
    if money:
        note += L.sp + L("The last column is searches at stake times the value you set for one search in marmalade.toml ([report] search_value): a way to rank openings, not revenue.")
    note = note.replace("`marmalade volume`", "<code>marmalade volume</code>")
    h = [f'<h2 id="openings">{L("Openings, by size")}</h2><p class="note">{note}</p><div class="card scroll"><table><tr><th>{L("Topic")}</th><th class="n">{L("Answers")}</th>'
         + (f'<th class="n">{L("AI searches a month")}</th>' if sized else "") + f'<th class="n">{L("You")}</th><th>{L("Named most")}</th>'
         + (f'<th class="n">{L("Searches at stake")}</th>' if sized else f'<th class="n">{L("Gap")}</th>')
         + (f'<th class="n">{L("At stake × your value")}</th>' if money else "") + "</tr>"]
    num = lambda v: "-" if v is None else f"{v:,}"
    for o in rows[:8]:
        worth = "-" if o["worth"] is None else f"{cur}{o['worth']:,.0f}"
        few = f' <span class="chip">{L("few answers")}</span>' if o["answers"] < 10 else ""
        h.append(f'<tr><td>{e(o["topic"])}{few}</td><td class="n">{o["answers"]}</td>' + (f'<td class="n">{num(o["searches"])}</td>' if sized else "")
                 + f'<td class="n">{pct(o["visibility"])}</td><td>{e(o["leader"])} <span class="note">{pct(o["leader_visibility"])}</span></td>'
                 + (f'<td class="n"><b>{num(o["missed"])}</b></td>' if sized else f'<td class="n">{round(o["gap"] * 100)} {L("points")}</td>')
                 + (f'<td class="n">{worth}</td>' if money else "") + "</tr>")
    h.append("</table>")
    if len(rows) > 8:
        h.append(f'<p class="note">{L("And {n} more topics.", n=len(rows) - 8)}</p>')
    unsized = [o["topic"] for o in rows if sized and o["searches"] is None]
    if unsized:
        h.append(f'<p class="note">{L("No search volume for: {list}. Run marmalade volume again after adding them.", list=e(", ".join(unsized)))}</p>')
    h.append("</div>")
    return "".join(h)


def _rivals(m, L=EN):
    """The rival board -> HTML, from the roster's domains kept in metrics."""
    from . import rivals
    return rivals.html(rivals.board(m), m["brand"], L)


def _outreach(m, L=EN):
    """The citation map and the sites to work on first -> HTML, or "" when too few third-party sites are cited."""
    from . import outreach
    rows = outreach.targets(m)
    svg = outreach.map_svg(m, rows, label=L)
    if not svg:
        return ""
    first = [r for r in rows if r["target"]][:6]
    h = [f'<h2 id="outreach">{L("Who the cited sites point to")}</h2><p class="note">{L("The third-party sites AI answers cite most, on the left, and the brands those answers name, on the right. A line is as thick as the answers behind it; yours are in colour. A site in red names a rival more often than you: the place to be named first. On a phone, scroll the map sideways.")}</p>'
         f'<div class="card chart">{svg}</div>']
    if first:
        h.append(f'<div class="card scroll" style="margin-top:12px"><table><tr><th>{L("Site")}</th><th class="n">{L("Citations")}</th><th>{L("Answers naming each brand")}</th><th>{L("Move")}</th></tr>'
                 + "".join(f'<tr><td class="nw">{e(r["domain"])}</td><td class="n">{r["answers"]}</td><td class="note">{e(r["leader"] or "")} {r["leader_count"]}, '
                           f'{e(m["brand"])} {r["you"]}</td><td class="wrap">{e(L(r["move"]))}</td></tr>' for r in first)
                 + f'</table><p class="note">{L("Citations count the answers citing a page on the site; an answer citing two of its pages counts twice, so the brand counts can add up to more. The whole list, with every site: marmalade outreach --csv outreach.csv")}</p></div>')
    return "".join(h)


def _web(url):
    """Is this a web address, safe to make a link of? A stored address that is really a script ("javascript:...") is not."""
    return (url or "").lower().startswith(("http://", "https://"))


def _proof(m, L=EN):
    """What the shipped work changed, as cards, then the answers that changed for you -> HTML, or "" with nothing to show."""
    p = m.get("proof") or {}
    h, me = [], m["brand"]
    label = lambda x: ENGINES.get(x, {}).get("label", x)
    if p.get("timeline"):
        first = (m.get("trend") or [{}])[0].get("day")
        h.append(f'<h2 id="work">{L("What your work changed")}</h2><p class="note">{L("Each piece of work marked shipped: visibility on its questions in the 30 days before it went live and since, and what the answers said then and now. Visibility moved after the work shipped; other things can move it too. The numbered lines on the trend below mark the same days.")}</p><div class="proof">')
        for n, t in enumerate(p["timeline"], 1):
            site = t["url"].split("//", 1)[-1].rstrip("/") if t.get("url") else ""
            early = f' · {L("before the trend starts")}' if first and t["day"] < first else ""
            head = (f'<div class="pf-h"><span class="pf-n">{n}</span><div><b>{e(t["title"])}</b><div class="note">{L("Shipped {day}", day=e(_date(t["day"], L)))}{early}'
                    + (f' · <a href="{e(t["url"])}">{e(site)}</a>' if _web(t.get("url")) else f' · {e(site)}' if site else "") + "</div></div></div>")
            if t["after"] is None:
                nums = f'<div class="pf-m"><span class="chip">{L("Waiting for answers since it went live")}</span></div>'
            else:
                before = t["before"] or 0
                d = round((t["after"] - before) * 100)
                chip = (f'<span class="chip good">{L("+{n} points", n=d)}</span>' if d > 0 else f'<span class="chip bad">{L("{n} points", n=d)}</span>' if d < 0
                        else f'<span class="chip">{L("no change")}</span>')
                nums = (f'<div class="pf-m"><div><span class="pf-l">{L("Before")}</span><span class="pf-v">{pct(before)}</span></div><span class="pf-arrow">&rarr;</span>'
                        f'<div><span class="pf-l">{L("Since")}</span><span class="pf-v">{pct(t["after"])}</span></div>{chip}'
                        f'<span class="note">{L("{before} before, {since} since", before=L.n(t.get("answers_before") or 0, "answer"), since=L.n(t["answers_since"], "answer"))}</span></div>')
            quotes = ""
            for key, cls, word in (("quote_before", "", "Before"), ("quote_after", " now", "Since")):
                q = t.get(key)
                if q and q.get("quote"):
                    body = _hl(q["quote"], [me]) if cls else _hl(q["quote"], q.get("named") or [], "rival")
                    quotes += (f'<div class="pf-q{cls}"><span class="pf-l">{L(word)} · {e(label(q["engine"]))}, {e(_date(q["day"], L))}</span><q>{body}</q></div>')
            h.append(f'<div class="card pf">{head}{nums}{quotes}</div>')
        h.append("</div>")
    mine = [d for d in p.get("diffs") or [] if d["you"]][:8]
    if mine:
        h.append(f'<h2 id="changed">{L("Answers that changed")}</h2><p class="note">{L("One answer can differ from the next by chance: the trend and its noise band say whether a change holds. Here, the newest answer to each question on each engine against the one before it, where you were added or dropped.")}</p>'
                 f'<div class="card scroll"><table><tr><th>{L("Engine")}</th><th>{L("Question")}</th><th>{L("Change")}</th><th>{L("What it says now")}</th></tr>')
        for d in mine:
            chips = ("".join(f'<span class="chip{" good" if x == me else ""}">+{e(x)}</span> ' for x in d["added"])
                     + "".join(f'<span class="chip{" bad" if x == me else " x"}">&minus;{e(x)}</span> ' for x in d["dropped"]))
            said = (_hl(d["quote"], [me]) if d["you"] == "gained" else _hl(d["quote"], [x for x in d["added"] if x != me], "rival")) if d.get("quote") else ""
            h.append(f'<tr><td class="nw">{e(label(d["engine"]))}<div class="note">{e(_day(d["previous"], L))} &rarr; {e(_day(d["day"], L))}</div></td>'
                     f'<td class="wrap">{e(d["question"])}</td><td>{chips}</td><td class="wrap">{said}</td></tr>')
        h.append("</table></div>")
    return "".join(h)
pct = lambda v: "-" if v is None else f"{v * 100:.0f}%"
# One line each under the leaderboard and the who-is-asking split, the same in the HTML and the Markdown.
SOV_NOTE = "Share of voice is each brand's part of all the times a tracked brand is named, so the column adds up to 100%."
WHO_NOTE = "The same need, asked in plain words or in expert terms, can get different answers."
QUESTIONS_NOTE = 'Weakest first. "Who AI named" is every brand you track that the answers name, most named first, then names they list that you do not track yet. Open a question to read what each engine said.'


def _delta(now, before, lower_is_better=False, points=True, noise=None, L=EN):
    """How a tile moved against the period before: nothing on the first scan, a plain "within the normal swing"
    for a move smaller than `noise`, and a coloured up or down otherwise. `points` says the values are shares."""
    if before is None or now is None:              # the first scan has nothing to compare with: say nothing
        return ""
    d = (now - before) * (100 if points else 1)
    if abs(d) < 0.05:
        return f'<span class="d">{L("same as the period before")}</span>'
    signed = f'{"+" if d > 0 else ""}{d:.1f}'
    if noise and abs(now - before) <= noise:           # too small a move to tell from the normal swing between scans
        return f'<span class="d">{L("{d} points vs the period before, within the normal swing between scans", d=signed)}</span>'
    good = (d < 0) if lower_is_better else (d > 0)
    text = L("{d} points vs the period before", d=signed) if points else L("{d} vs the period before", d=signed)
    return f'<span class="d {"up" if good else "down"}">{text}</span>'


def _day(iso, L=EN):
    """2026-10-31 -> "31 Oct", for an axis or a table inside one report period."""
    return L.day(iso)


def _trend(m, L=EN, key="trend", id_="trend", label="Share of answers naming each brand, by scan day", marks=None):
    """One line per brand across the scan days -> svg and the script for its tooltip. `key` picks the rows in `m`,
    each {"day", brand: share}; a brand missing from a row has no point that day, so its line breaks there."""
    rows, names = m[key], m["trend_names"]
    if len(rows) < 2:
        return f'<p class="note">{L("The trend appears after two scans.")}</p>'
    W, H, L_, R, T, B = 960, 260, 40, 120, 12, 28
    top = max(0.2, max(r.get(n) or 0 for r in rows for n in names))
    top = min(1.0, (int(top * 10) + 1) / 10)
    x = lambda i: L_ + (W - L_ - R) * i / (len(rows) - 1)
    y = lambda v: T + (H - T - B) * (1 - v / top)
    out = [f'<svg id="{id_}" viewBox="0 0 {W} {H}" width="100%" role="img" tabindex="0" aria-label="{e(L(label))}">']
    for k in range(0, int(top * 10) + 1, max(1, int(top * 10) // 4)):
        v = k / 10
        out.append(f'<line x1="{L_}" x2="{W - R}" y1="{y(v):.1f}" y2="{y(v):.1f}" stroke="var(--grid)"/><text x="{L_ - 8}" y="{y(v) + 4:.1f}" text-anchor="end">{k * 10}%</text>')
    for i in sorted({0, len(rows) // 2, len(rows) - 1}):
        out.append(f'<text x="{x(i):.1f}" y="{H - 8}" text-anchor="middle">{e(_day(rows[i]["day"], L))}</text>')
    ends = []
    for s, name in enumerate(names):
        pts = [(i, r[name]) for i, r in enumerate(rows) if r.get(name) is not None]
        if not pts:
            continue
        runs = [[pts[0]]]                              # consecutive days join into one line; a gap starts a new one
        for p in pts[1:]:
            if p[0] != runs[-1][-1][0] + 1:
                runs.append([])
            runs[-1].append(p)
        dash = ' stroke-dasharray="7 5"' if s == 3 else ""
        for run in runs:
            if len(run) == 1:
                out.append(f'<circle cx="{x(run[0][0]):.1f}" cy="{y(run[0][1]):.1f}" r="2.5" fill="var(--s{s + 1})"/>')
            else:
                out.append(f'<polyline points="{" ".join(f"{x(i):.1f},{y(v):.1f}" for i, v in run)}" fill="none" stroke="var(--s{s + 1})" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"{dash}/>')
        li, ly = pts[-1][0], y(pts[-1][1])
        out.append(f'<circle cx="{x(li):.1f}" cy="{ly:.1f}" r="4" fill="var(--s{s + 1})" stroke="var(--surface)" stroke-width="2"/>' if s != 3 else
                   f'<circle cx="{x(li):.1f}" cy="{ly:.1f}" r="3.5" fill="var(--surface)" stroke="var(--s4)" stroke-width="2"/>')
        ends.append([ly, name])
    ends.sort()
    for i in range(1, len(ends)):                      # keep end labels from sitting on each other
        ends[i][0] = max(ends[i][0], ends[i - 1][0] + 15)
    for ly, name in ends:
        out.append(f'<text class="lab" x="{W - R + 10}" y="{ly + 4:.1f}">{e(name if len(name) <= 16 else name[:15] + "…")}<title>{e(name)}</title></text>')
    for n_, mk in enumerate(marks or [], 1):           # the work that shipped: a numbered line on the day it went live
        i = next((k for k, r in enumerate(rows) if r["day"] >= mk["day"]), None)
        if i is None or mk["day"] < rows[0]["day"]:    # before or after the chart's days: no line
            continue
        mx = x(i)
        out.append(f'<g class="mark"><line x1="{mx:.1f}" x2="{mx:.1f}" y1="{T + 10}" y2="{H - B}" stroke="var(--accent)" stroke-width="1.5" stroke-dasharray="3 3"/>'
                   f'<circle cx="{mx:.1f}" cy="{T + 9}" r="8" fill="var(--surface)" stroke="var(--accent)" stroke-width="2"/><text x="{mx:.1f}" y="{T + 13}" text-anchor="middle" '
                   f'style="fill:var(--ink);font-size:11px;font-weight:600">{n_}</text><title>{e(L("Shipped on {day}: {title}", day=_day(mk["day"], L), title=mk["title"]))}</title></g>')
    out.append(f'<line id="{id_}-cross" x1="0" x2="0" y1="{T}" y2="{H - B}" stroke="var(--axis)" style="display:none"/></svg>')
    legend = "".join(f'<span><i{" class=\"ring\"" if s == 3 else ""} style="background:var(--s{s + 1})"></i>{e(n)}</span>' for s, n in enumerate(names))
    data = json.dumps({"rows": rows, "names": names, "L": L_, "R": R, "W": W, "id": id_}).replace("<", "\\u003c")     # a name with </script> in it stays inside the script
    js = """<script>(function(){var d=%s,svg=document.getElementById(d.id),tip=document.getElementById('tip'),cross=document.getElementById(d.id+'-cross');
var n=d.rows.length-1,at=n;
function show(i,x,y){var r=d.rows[i],cx=d.L+(d.W-d.L-d.R)*i/Math.max(n,1);at=i;
cross.setAttribute('x1',cx);cross.setAttribute('x2',cx);cross.style.display='';
tip.innerHTML='<b>'+r.day+'</b>'+d.names.map(function(n,s){return '<div><i'+(s===3?' class="ring"':'')+' style="background:var(--s'+(s+1)+')"></i>'+n.replace(/</g,'&lt;')+': '+(r[n]==null?'-':Math.round(r[n]*100)+'%%')+'</div>'}).join('');
tip.style.display='block';tip.style.left=(x+14)+'px';tip.style.top=(y-10)+'px'}
function hide(){tip.style.display='none';cross.style.display='none'}
svg.addEventListener('mousemove',function(ev){var b=svg.getBoundingClientRect(),px=(ev.clientX-b.left)/b.width*d.W;
show(Math.max(0,Math.min(n,Math.round((px-d.L)/(d.W-d.L-d.R)*n))),ev.pageX,ev.pageY)});
svg.addEventListener('mouseleave',hide);svg.addEventListener('blur',hide);
function key(i){var b=svg.getBoundingClientRect();show(i,window.scrollX+b.left+b.width*(d.L+(d.W-d.L-d.R)*i/Math.max(n,1))/d.W,window.scrollY+b.top+b.height/3)}
svg.addEventListener('focus',function(){key(at)});
svg.addEventListener('keydown',function(ev){var k={ArrowLeft:at-1,ArrowRight:at+1,Home:0,End:n}[ev.key];
if(ev.key==='Escape'){hide();return}if(k===undefined)return;ev.preventDefault();key(Math.max(0,Math.min(n,k)))})})();</script>""" % data
    return f'<div class="legend">{legend}</div>' + "".join(out) + js


def _jev(model):
    """'typesafe/jev-1.14-20261014' -> 'Jev 1.14'."""
    v = re.search(r"jev-(\d+(?:\.\d+)*)", model or "")
    return f"Jev {v.group(1)}" if v else "Jev"


def _map(cm, L=EN):
    """The competitor map: for each brand, the share of answers in each topic that name it, shaded by size."""
    cols = cm["topics"]
    out = [f'<div class="card scroll"><table class="map"><tr><th>{L("Brand")}</th>' + "".join(f'<th class="n tcol">{e(t)}</th>' for t in cols)
           + f'<th class="n tcol">{L("All topics")}</th></tr>']
    for r in cm["rows"]:
        tint = "var(--s1)" if r["own"] else "var(--bar)"
        cell = lambda v, tint=tint: f'<td class="n" style="background:color-mix(in srgb,{tint} {round(min(v, 1) * 55)}%,transparent)">{pct(v)}</td>'
        name = e(r["brand"]) + (f'<span class="you">{L("you")}</span>' if r["own"] else "") + ("" if r["tracked"] else f' <span class="chip x">{L("not tracked")}</span>')
        out.append(f'<tr{"" if r["tracked"] else " class=" + chr(34) + "untracked" + chr(34)}><td>{name}</td>' + "".join(cell(r["share"][t]) for t in cols) + cell(r["all"]) + "</tr>")
    return "".join(out) + "</table></div>"


def _n(n, word, L=EN):
    """1 answer, 2 answers."""
    return L.n(n, word)


def _date(iso, L=EN):
    return L.date(iso)


def _when(m, L=EN):
    """When the answers were asked: the one scan day, or the first and last scan day in the period."""
    days = sorted(r["day"] for r in m.get("trend") or [])
    if not days:
        return L("from {a} to {b}", a=_date(m["from"], L), b=_date(m["to"], L))
    if len(days) == 1:
        return L("on {day}", day=_date(days[0], L))
    first = L.date_no_year(days[0]) if days[0][:4] == days[-1][:4] else _date(days[0], L)     # the same year once: "from 3 May to 9 June 2026"
    return L("from {a} to {b}", a=first, b=_date(days[-1], L))


def _ordinal(n, L=EN):
    return L.ordinal(n)


def _share(v, L=EN):
    """A share for a sentence: "under 1%" rather than a 0% that is not zero."""
    return L.share(v)


def _either(terms, L=EN):
    """["Shopify"] -> Shopify, ["Palantir Foundry", "Foundry"] -> Palantir Foundry or Foundry."""
    return L.either(terms)


def _names(names, cap=3, L=EN):
    """["A"] -> A, ["A", "B"] -> A and B, more -> A, B and 2 others."""
    return L.names(names, cap)


def headline(m, L=EN):
    """The report in one sentence: how often AI named you, where that puts you, and who it named most.
    Ties are said as ties, and a share that rounds to 0% but is not zero says "under 1%"."""
    me, board = m["me"], m["board"]
    if not me.get("answers"):
        return L("No answers to report yet.")
    mine = me.get("visibility") or 0
    rivals = [b_ for b_ in board if not b_["own"]]      # the other tracked brands, the competitors
    same = lambda a_, b_: abs(a_ - b_) < 1e-9
    if not me.get("named"):
        out = L("AI named {brand} in none of the {answers}.", brand=m["brand"], answers=L.n(me["answers"], "answer"))
    else:
        above = sum(1 for r in rivals if r["visibility"] > mine and not same(r["visibility"], mine))
        tied = any(same(r["visibility"], mine) for r in rivals)
        out = L("AI named {brand} in {share} of {answers}", brand=m["brand"], share=L.share(mine), answers=L.n(me["answers"], "answer"))
        if rivals:
            out += L(", joint {ordinal} of the {n} brands you track." if tied else ", {ordinal} of the {n} brands you track.", ordinal=L.ordinal(above + 1), n=len(board))
        else:
            out += "."
    top = max((r["visibility"] for r in rivals), default=0)
    leaders = [r["brand"] for r in rivals if top and same(r["visibility"], top)]
    if leaders and top > mine and not same(top, mine):
        out += L.sp + L.one(len(leaders), "{names} was named most, in {share}.", "{names} were named most, in {share} each.", names=L.names(leaders), share=L.share(top))
    elif leaders and me.get("named") and same(top, mine):
        out += L.sp + L.one(len(leaders), "{names} was named as often.", "{names} were named as often.", names=L.names(leaders))
    elif me.get("named") and rivals:
        out += L.sp + L("No competitor you track was named more often.")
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


def _answers(prompt, m, L=EN, country=None):
    """The latest scan's answers to one question, each in its own card. A card shows the tracked brands the answer
    names and the untracked names the engines keep listing, then the answer laid out to read, then what the engine
    searched for and which pages it cites."""
    rows = (m.get("latest") or {}).get("answers", {}).get(prompt) or []
    if country:                                 # the same words asked in two countries: each row shows its own answers
        rows = [a for a in rows if a.get("country") in (None, country)]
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
        chips += (f'<span class="note">{L("also names")}</span>' + "".join(f'<span class="chip x">{e(n)}</span>' for n in extra[:6])) if extra else ""
        chips = chips or f'<span class="note">{L("names no brand you track")}</span>'
        searched = f'<div class="src">{L("Searched for: {searches}", searches=e("; ".join(a["queries"][:6])))}</div>' if a.get("queries") else ""
        cited = f'<div class="src">{L("Cites: {links}", links=" &middot; ".join(_link(u) for u in a["urls"]))}</div>' if a["urls"] else ""
        cut = f'<p class="cut">{L("Shortened here. <code>marmalade export</code> writes every answer in full.")}</p>' if a.get("cut") else ""
        parts.append(f'<div class="ans" data-engine="{e(a["engine"])}"><div class="ah"><b>{e(label(a["engine"]))}</b>{chips}</div>'
                     f'<div class="ab">{layout.answer_html(a["text"], known)}{cut}</div>{searched}{cited}</div>')
    summary = L.one(len(rows), "Read the answer from {day}", "Read the {n} answers from {day}", n=len(rows), day=e(_date(m["latest"]["day"], L)))
    return f'<details><summary>{summary}</summary>{"".join(parts)}</details>'


PERSONAS = {"newcomer": "Newcomer", "shopper": "Shopper", "expert": "Expert", "names_competitor": "Names a competitor", "names_you": "Names you"}


def _filters(m, L=EN):
    """The bar above the Questions table: toggles for each topic, country, persona and engine with two or more values, a search
    box over the questions and their answers, and a count. Plain buttons and an input, so it works with a keyboard and
    a screen reader; FILTER_JS does the showing and hiding, and without scripts the table is simply whole."""
    if len(m["prompts"]) < 2:
        return ""
    label = lambda x: ENGINES.get(x, {}).get("label", x)
    groups = [("topic", L("Topic"), list(dict.fromkeys(p["topic"] for p in m["prompts"]))),
              ("country", L("Country"), list(dict.fromkeys(p.get("country") or "" for p in m["prompts"] if p.get("country")))),
              ("persona", L("Asked as"), list(dict.fromkeys(p.get("persona") or "" for p in m["prompts"] if p.get("persona")))),
              ("engine", L("Engine"), [x["engine"] for x in m.get("engines") or []])]
    out = []
    for kind, name, values in groups:
        if len(values) < 2:
            continue
        shown = (lambda v: label(v)) if kind == "engine" else (lambda v, kind=kind: L(PERSONAS.get(v, v.replace("_", " ").capitalize())) if kind == "persona" else v)
        out.append(f'<div class="grp"><span class="lbl">{name}</span>' + "".join(
            f'<button type="button" class="tog" aria-pressed="true" data-k="{kind}" data-v="{e(v)}">{e(shown(v))}</button>' for v in values) + "</div>")
    find = e(L("Search questions and answers"))
    out.append(f'<div class="grp"><input class="find" type="search" id="find" placeholder="{find}" aria-label="{find}">'
               f'<button type="button" class="tog" id="reset">{L("Show all")}</button></div>')
    count = e(L("Showing {shown} of {total} questions"))
    return f'<div class="filters" id="filters" data-count="{count}">' + "".join(out) + '</div><p id="count" aria-live="polite"></p>'


# Vanilla, inline, no network: toggles narrow the Questions table by topic, country, persona and engine, and the search box matches
# the question row and the answers under it. An answer card from an engine that is switched off is hidden with its row's
# other cards; a row stays when any of its engines is on. The count's wording comes from the bar's data-count attribute.
FILTER_JS = """<script>(function(){var bar=document.getElementById('filters');if(!bar)return;var find=document.getElementById('find'),count=document.getElementById('count'),
rows=[].slice.call(document.querySelectorAll('tr.qr')),togs=[].slice.call(bar.querySelectorAll('.tog[data-k]')),tmpl=bar.getAttribute('data-count')||'{shown} / {total}';
function on(kind){var s={},all=true;togs.forEach(function(b){if(b.getAttribute('data-k')===kind){var v=b.getAttribute('aria-pressed')!=='false';s[b.getAttribute('data-v')]=v;if(!v)all=false}});return {set:s,all:all}}
function apply(){var t=on('topic'),c=on('country'),p=on('persona'),g=on('engine'),q=find.value.trim().toLowerCase(),shown=0;
rows.forEach(function(r){var a=r.nextElementSibling,arow=a&&a.classList.contains('arow')?a:null,ok=true;
if(!t.all&&t.set[r.getAttribute('data-topic')]===false)ok=false;
if(ok&&!c.all&&c.set[r.getAttribute('data-country')]===false)ok=false;
if(ok&&!p.all&&p.set[r.getAttribute('data-persona')]===false)ok=false;
var eng=(r.getAttribute('data-engines')||'').split(' ').filter(Boolean);
if(ok&&!g.all&&eng.length&&!eng.some(function(x){return g.set[x]!==false}))ok=false;
var text=r.textContent.toLowerCase();
if(arow){[].slice.call(arow.querySelectorAll('.ans')).forEach(function(c){var off=!g.all&&g.set[c.getAttribute('data-engine')]===false;c.classList.toggle('hide',off);if(!off)text+=' '+c.textContent.toLowerCase()})}
if(ok&&q&&text.indexOf(q)<0)ok=false;
r.classList.toggle('hide',!ok);if(arow)arow.classList.toggle('hide',!ok);if(ok)shown++});
count.textContent=shown===rows.length&&!q?'':tmpl.replace('{shown}',shown).replace('{total}',rows.length)}
togs.forEach(function(b){b.addEventListener('click',function(){b.setAttribute('aria-pressed',b.getAttribute('aria-pressed')==='false'?'true':'false');apply()})});
find.addEventListener('input',apply);
document.getElementById('reset').addEventListener('click',function(){togs.forEach(function(b){b.setAttribute('aria-pressed','true')});find.value='';apply();find.focus()});
})();</script>"""


def _who(p, L=EN):
    """The tracked brands the answers to one question name, most named first, you in orange; then the names
    the answers list that you do not track yet."""
    named, also = p.get("named") or [], p.get("also") or []
    if not named and not also:
        return f'<span class="note">{L("nobody")}</span>'
    shown = ", ".join(f'<span class="{"me" if r["own"] else ""}">{e(r["brand"])}</span> <span class="note">{pct(r["visibility"])}</span>' for r in named[:4])
    shown = (shown + (f' <span class="note">{L("and {n} more", n=len(named) - 4)}</span>' if len(named) > 4 else "")) or f'<span class="note">{L("none you track")}</span>'
    return shown + (f'<div class="also">{L("also named: {names}", names=", ".join(e(n) for n in also))}</div>' if also else "")


def _num(v):
    return "-" if v is None else f"{v:,}"


def _demand_note(d, L=EN):
    try:
        checked = L.date(d["checked"])
    except ValueError:
        checked = d["checked"]
    where = metrics.COUNTRIES.get(str(d["location"]).upper(), d["location"]) if L.code == "en" else COUNTRY_NAMES.get(L.code, {}).get(str(d["location"]).upper()) or metrics.COUNTRIES.get(str(d["location"]).upper(), d["location"])
    return L("Search volumes are estimates from DataForSEO, a keyword data provider, for searches in {country}, fetched through Treg on {day}.", country=e(where), day=e(checked))


def _markets(markets, L=EN):
    """Several markets in a few words: "asked in the US and Germany, in English" when they share a language, else
    "asked in the US (English) and Germany (German)"."""
    pairs = list(dict.fromkeys((x["country"].upper(), x["language"].lower()) for x in markets))
    if len({l_ for _, l_ in pairs}) == 1:
        return L("asked in {countries}, in {language}", countries=L.names([L.country(c) for c, _ in pairs], cap=6), language=L.language(pairs[0][1]))
    return L("asked in {markets}", markets=L.names([L("{country} ({language})", country=L.country(c), language=L.language(l_)) for c, l_ in pairs], cap=6))


LANES = {"app": "App", "api": "API", "agent": "Coding agent"}       # how an engine is asked, as the By engine table says it


def _lane(s):
    """An engine row's lane. Rows computed before lanes were kept get theirs from the engine table."""
    return s.get("surface") or ENGINES.get(s["engine"], {}).get("surface", "app")


def _lanes_note(m, L=EN):
    """Under the By engine table, as HTML: what an app answer and an API answer are and each kind's share, when a
    project mixes kinds; and for a model asked through a router, how often it searched and how often its answer was
    cut off at the length limit. "" when there is nothing to say."""
    lanes = m.get("lanes") or []
    said = []
    if len(lanes) > 1:
        kinds = {x["lane"] for x in lanes}
        if {"app", "api"} <= kinds:
            said.append(L("An app answer is what a buyer sees in that product. An API answer is what the maker's model says to software, and the two often differ."))
        if "agent" in kinds:
            said.append(L("A coding agent answers on your own machine."))
        said.append(L.names([L("{lane}: named in {share} of {answers}", lane=L(LANES[x["lane"]]), share=pct(x["visibility"]), answers=L.n(x["answers"], "answer"))
                             for x in lanes], cap=3) + ".")
    label = lambda x: ENGINES.get(x, {}).get("label", x)
    for s in m.get("engines") or []:
        if s.get("pasted"):
            said.append(L("{engine}: {n} of {answers} pasted in by hand, from the app itself.", engine=html.escape(label(s["engine"])), n=s["pasted"], answers=L.n(s["answers"], "answer")))
        if s.get("search") and s.get("search_known"):
            said.append(L("{engine} searched the web in {n} of {answers}.", engine=html.escape(label(s["engine"])), n=s["searched"], answers=L.n(s["search_known"], "answer")))
        if s.get("cut"):                        # an answer that stops mid-way names fewer brands than the model meant to
            said.append(L("{engine} ran into the length limit in {n} of {answers}, so those answers stop early.", engine=html.escape(label(s["engine"])), n=s["cut"], answers=L.n(s["via_known"], "answer")))
    return L.sp.join(said)


def covers(m, L=EN):
    """What the answers cover, in a sentence. It says how many of your questions and engines a scan used, and the market."""
    c = m.get("coverage") or {}
    if not c or not m.get("answers"):
        return ""
    markets = c.get("markets") or [{"country": c["country"], "language": c["language"]}]
    who = (L("asked as {market}", market=L.market(markets[0]["country"], markets[0]["language"])) if len(markets) == 1 else _markets(markets, L)) + (
        "" if c["repeats"] <= 1 else L(", {n} times each", n=c["repeats"]))
    part = ([L("{n} of your {total} questions", n=c["asked"], total=c["questions"])] if c["asked"] < c["questions"] else []) + (
        [L("{n} of your {total} engines", n=c["engines"], total=c["engines_set"])] if c["engines"] < c["engines_set"] else [])
    n = m.get("niche") or {}
    lean = ""
    if n.get("in") and n.get("out") is not None and n["in"]["questions"] > 2 * ((n.get("out") or {}).get("questions") or 0):
        lean = L.sp + L("{n} of the {total} questions name {niche}, so the numbers lean toward that niche.", n=n["in"]["questions"],
                       total=n["in"]["questions"] + ((n.get("out") or {}).get("questions") or 0), niche=L.either(n["terms"]))
    elif n.get("in") and not n.get("out"):
        lean = L.sp + L("Every question asked names {niche}.", niche=L.either(n["terms"]))
    if part:
        return L("These answers cover {part}, {who}. The numbers describe these questions only.", part=L(" on ").join(part), who=who) + lean
    return (L("The questions were {who}.", who=who) if len(markets) > 1 else L("Every question was {who}.", who=who)) + lean


def _niche(m, L=EN):
    """Your numbers on the questions that name your niche, and on the rest."""
    n = m.get("niche") or {}
    if not (n.get("in") and n.get("out")) or n["in"]["answers"] < 3 or n["out"]["answers"] < 3:
        return ""
    name = L.either(n["terms"])
    rows = "".join(f'<tr><td>{label}</td><td class="n">{x["questions"]}</td><td class="n">{pct(x["visibility"])}</td><td class="n">{x["answers"]}</td></tr>'
                   for label, x in ((L("Questions that name {niche}", niche=e(name)), n["in"]), (L("Questions that do not"), n["out"])))
    how = (L("{niche} is in most of your questions, so it is read as your niche: set <code>niche</code> under [brand] in marmalade.toml to change it.", niche=e(name)) + " "
           if n["detected"] else "")
    return (f'<h2 id="niche">{L("Your niche and the rest")}</h2><p class="note">{L("A question that names your niche is where a smaller brand gets named; the rest shows how you do when buyers leave it out.")} {how}</p>'
            f'<div class="card scroll"><table><tr><th>{L("Kind of question")}</th><th class="n">{L("Questions")}</th>'
            f'<th class="n">{L("Visibility")}</th><th class="n">{L("Answers")}</th></tr>{rows}</table></div>')


def _also_tile(m, L=EN):
    """With no competitor tracked, a position among the brands you track is always 1: show who else is named most instead."""
    rows = [r for r in (m.get("map") or {}).get("rows", []) if not r["tracked"]]
    top = max(rows, key=lambda r: r["all"], default=None)
    if not top:
        return f'<div class="card tile"><div class="k">{L("Competitors")}</div><div class="v quiet">{L("none tracked")}</div><div class="d">{L("and the answers name no one else often")}</div></div>'
    return (f'<div class="card tile"><div class="k">{L("Named most after you")}</div><div class="v">{e(top["brand"])}</div>'
            f'<div class="d">{L("in {share} of answers, not tracked yet", share=pct(top["all"]))}</div></div>')


SITE_CHECKS = {"robots": "robots.txt", "bots": "CDN or firewall", "llms_txt": "llms.txt", "sitemap": "Sitemap", "renders": "Readable without JavaScript",
               "schema": "Structured data", "thin": "Pages with text of their own", "pricing": "Prices without JavaScript", "agent_docs": "Docs for coding agents",
               "twins": "Markdown twins", "signals": "Signals against AI answers", "snippets": "Limits on quoting",
               "indexable": "Pages kept out of the index", "identity": "Names who runs the site", "profiles": "Links to your other profiles",
               "one_name": "One name everywhere", "description": "A description", "llms_full": "llms-full.txt",
               "sitemap_named": "Sitemap named in robots.txt", "lastmod": "Dates in the sitemap"}


class _Page:
    """What every section of one report reads: the metrics, the plan, the language, and the few values worked out once."""

    def __init__(self, m, actions, site, demo, title, lang, brand, letter_for, made, live):
        self.m, self.actions, self.site, self.demo, self.title = m, actions, site, demo, title
        self.L = Lang(lang)
        self.brand = brand or {}
        self.letter_for, self.made, self.live = letter_for, made, live
        self.me, self.before = m["me"], m["before"] or {}
        self.demand = m.get("demand")
        self.several = len(m.get("countries") or []) > 1          # questions in more than one country: the report says which is which
        self.jev = _jev((m.get("jev") or {}).get("model"))
        self.failed = {x["engine"]: x for x in m.get("health") or []}

    def flag(self, code):
        """A country chip for a question, when the report covers more than one country."""
        L = self.L
        return f' <span class="chip" title="{e(L("Asked in {country}", country=L.country(code)))}">{e(code)}</span>' if self.several and code else ""

    def engine(self, x):
        """An engine's name as people read it."""
        return ENGINES.get(x, {}).get("label", x)


def _sec_head(page):
    """The top of the page: the brand mark, the title, what was asked, the one-sentence headline and what the answers cover."""
    m, L = page.m, page.L
    title, demo, brand = page.title, page.demo, page.brand
    h = []
    page_title = L("{brand} on the AI shortlist", brand=e(m["brand"]))
    h = [f'<!doctype html><html lang="{L.code}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{page_title}</title><style>{CSS}{workbench.CSS}{_accent(brand)}</style></head><body><main><div id="tip"></div>']
    h.append(_brand_mark(brand))
    h.append(f'<h1>{page_title}</h1>' + (f'<p class="client">{e(title)}</p>' if title else "") + '<p class="sub">'
             + L("{answers} to {questions} across {engines}, {when}.", answers=L.n(m["answers"], "answer"), questions=L.n(m["prompts_n"], "question"),
                 engines=L.n(m["engines_n"], "engine"), when=e(_when(m, L)))
             + (f' <span class="chip">{L("Demo data, not real brands")}</span>' if demo else "") + "</p>")
    h.append(f'<p class="headline">{e(headline(m, L))}</p>')
    if covers(m, L):
        h.append(f'<p class="note">{e(covers(m, L))}</p>')
    return "".join(h)


def _form(page, path, fields, button, note):
    """One of the app's forms, or "" in the file on disk. It posts back to `marmalade ui` with the token that proves
    the click came from this page; `note` says what the button does."""
    if not page.live:
        return ""
    return (f'<form class="live" method="post" action="{path}"><input type="hidden" name="token" value="{e(page.live["token"])}">{fields}'
            f'<button type="submit">{button}</button><span class="note">{note}</span></form>')


def _field(name, label, required=False):
    """A text box in one of the app's forms, named for screen readers by its placeholder."""
    return f'<input name="{name}" placeholder="{e(label)}" aria-label="{e(label)}"{" required" if required else ""} maxlength="400">'


def _sec_live(page):
    """In the app only: what the last click did, then what is free on this page and what stays in the terminal with its price."""
    live, L = page.live, page.L
    if not live:
        return ""
    answers, cost = live["scan"]
    paid = (("marmalade run", L("a scan of {answers}, about {cost}", answers=L.n(answers, "answer"), cost=f"${cost:.2f}") if cost
             else L("a scan of {answers}, asked on your own coding agents", answers=L.n(answers, "answer"))),
            ("marmalade draft ID", workbench.draft_note(L)),
            ("marmalade volume", L("how often people ask AI about your topics: one call, about a cent, and --dry-run shows the price first")))
    close = e(L("Close"))
    said = (f'<p class="toast{" stay" if live.get("keep") else ""}" role="status"><span>{re.sub("`([^`]+)`", r"<code>\1</code>", e(live["notice"]))}</span>'
            f'<button type="button" aria-label="{close}" title="{close}">&times;</button></p>') if live.get("notice") else ""
    return (f'{said}<div class="card live-note"><b>{L("Live on this computer")}</b><p class="note">'
            + L("What you click on this page is free: marking work, adding a question or a competitor, updating the plan and checking the site. "
                "What spends money stays in the terminal:")
            + "</p><ul>" + "".join(f'<li><code>{c}</code> <span class="note">{e(what)}</span></li>' for c, what in paid) + "</ul></div>"
            "<script>document.addEventListener('submit',function(ev){ev.target.classList.add('busy')});"
            "document.addEventListener('click',function(ev){var t=ev.target.closest&&ev.target.closest('.toast button');if(t)t.parentNode.hidden=true})</script>")


def _sec_alerts(page):
    """The "Needs a look" card, when something fell or failed."""
    m, L = page.m, page.L
    h = []
    if m.get("alerts"):
        h.append(f'<div class="card alert"><b>{L("Needs a look")}</b>' + "".join(f"<div>{e(a)}</div>" for a in m["alerts"])
                 + f'<div class="note" style="margin-top:8px">{L("This list appears when a question is lost on 3 or more engines, visibility falls by more than 5 points and more than the normal swing between scans, favourable mentions fall by more than 10 points against the period before, answers contradict facts.md, or an engine fails on half or more of its questions.")}</div></div>')
    return "".join(h)


def _sec_tiles(page):
    """Visibility, citation share and average position, with how to read them."""
    m, L = page.m, page.L
    me, before = page.me, page.before
    h = []
    noise = None
    if me.get("margin") is not None and before.get("margin") is not None:
        noise = (me["margin"] ** 2 + before["margin"] ** 2) ** 0.5
    band = f' <span class="d">{L("plus or minus {n} points", n=f"{metrics.band(me) * 100:.0f}")}</span>' if metrics.band(me) else ""
    overlap = (f'<div class="d">{L("Of the {n} answers that named any tracked brand, {share}% named you.", n=me["named_any"], share=f"{me["named"] / me["named_any"] * 100:.0f}")}</div>'
               if me.get("named_any") and m.get("rivals_n") else "")
    position = (f'<div class="v quiet">{L("not named in this period") if before.get("position") is not None else L("not named yet")}</div>' if me["position"] is None
                else f'<div class="v">{me["position"]:.1f}</div>')
    h.append('<div class="tiles">'
             f'<div class="card tile"><div class="k">{L("Visibility")}</div><div class="v">{pct(me["visibility"])}{band}</div><div class="d">{L("of answers name you")}</div>{_delta(me["visibility"], before.get("visibility"), noise=noise, L=L)}{overlap}{_spark([r.get(m["brand"]) for r in m.get("trend") or []], L("Your share of answers, by scan day"))}{('<div class="spark-cap">' + L("Your share over the last {n} scans", n=len(m["trend"])) + "</div>") if len(m.get("trend") or []) >= 3 else ""}</div>'
             f'<div class="card tile"><div class="k">{L("Citation share")}</div><div class="v">{pct(me["citation"])}</div><div class="d">{L("of answers cite your site")}</div>{_delta(me["citation"], before.get("citation"), L=L)}</div>'
             + (f'<div class="card tile"><div class="k">{L("Average position")}</div>{position}<div class="d">{L("among tracked brands, when named")}</div>{_delta(me["position"], before.get("position"), True, False, L=L)}</div>'
                if m.get("rivals_n", 1) else _also_tile(m, L)) + '</div>')
    how = L("Visibility is the share of answers that name you. Citation share is the share of answers that link to your site. "
            "The plus or minus range is how far a share can move by chance with this many answers, so a move inside it is not a real change.")
    if (m.get("jev") or {}).get("graded"):
        how += L.sp + L("Jev is a model from TypeSafe that grades every answer naming a tracked brand: which brands it really means, how it describes them, "
                       "which one it recommends, and whether it gets your facts right.")
    h.append(f'<p class="note" style="margin-top:12px"><b>{L("How to read this.")}</b>{L.sp}{e(how)}</p>')
    return "".join(h)


def _sec_first(page):
    """The first actions on the plan still to do, and how much repeated questions agreed."""
    m, L = page.m, page.L
    actions = page.actions
    h = []
    todo = [a for a in actions if a["status"] not in ("shipped", "worked", "no_change", "skipped", "stale")][:3]
    carded = {a["id"] for a in actions[:workbench.SHOWN]}             # an action links to its card when the plan shows one
    name = lambda a: f'<a href="#a-{e(a["id"])}">{e(a["title"])}</a>' if a["id"] in carded else e(a["title"])
    if todo:
        h.append(f'<div class="card first"><b>{L("Do these first")}</b><ol>' + "".join(
            f'<li>{name(a)} <span class="chip">{e(L(research.KIND_LABEL[a["kind"]]))}</span>'
            + (f' <span class="note">{e(workbench.status_label(a["status"], L))}</span>' if a["status"] != "open" else "") + "</li>" for a in todo)
            + f'</ol><a href="#plan">{L("The whole plan, with instructions for your agent for each action")}</a></div>')
    if m.get("stability"):
        h.append(f'<p class="note" style="margin-top:10px">{L("Each question was asked more than once per scan. For {share}% of the {questions}, every repeat agreed on whether you were named.", share=f"{m["stability"]["agree"] * 100:.0f}", questions=L.n(m["stability"]["groups"], "repeated question"))}</p>')
    return "".join(h)


def _sec_changes(page):
    """Since the last scan: questions gained and lost, first citations and new or fading pages."""
    m, L = page.m, page.L
    flag = page.flag
    h = []
    c = m.get("changes")
    if c:
        engine = page.engine
        items = []
        for label, key, tone in (("Gained", "gained", "good"), ("Lost", "lost", "bad")):
            for x in c[key][:6]:
                items.append(f'<tr><td><span class="chip {tone}">{L(label)}</span></td><td class="wrap">{e(x["prompt"])}{flag(x.get("country"))}</td><td>{e(engine(x["engine"]))}</td></tr>')
        for u in c["new_own_pages"][:4]:
            items.append(f'<tr><td><span class="chip">{L("First citation")}</span></td><td class="wrap">{e(u)}</td><td>{L("your page")}</td></tr>')
        for s_ in c["new_sources"][:3]:
            items.append(f'<tr><td><span class="chip">{L("New source")}</span></td><td class="wrap">{e(s_["url"])}</td><td>{L.n(s_["answers"], "answer")}</td></tr>')
        for f_ in c.get("fading_pages") or []:
            items.append(f'<tr><td><span class="chip bad">{L("Fading")}</span></td><td class="wrap">{e(f_["url"])}</td><td>{L("cited by {now}, was {before}", now=L.n(f_["now"], "answer"), before=f_["before"])}</td></tr>')
        for r_ in c.get("new_rival_pages") or []:
            items.append(f'<tr><td><span class="chip">{L("Rival page")}</span></td><td class="wrap">{e(r_["url"])}</td><td>{(e(r_["brand"]) + ", ") if r_.get("brand") else ""}{L.n(r_["answers"], "answer")}</td></tr>')
        more = L.sp + L("Fading is a page of yours cited by half as many answers as in the previous scan, or fewer. Rival page is a competitor page cited for the first time.") if c.get("fading_pages") or c.get("new_rival_pages") else ""
        h.append(f'<h2 id="since">{L("Since the last scan")}</h2><p class="note">{L("{day} against {previous}: {gained} gained, {lost} lost. Gained is a question that an engine now answers with your name and did not in the previous scan. Lost is the reverse.", day=e(_date(c["day"], L)), previous=e(_date(c["previous"], L)), gained=len(c["gained"]), lost=len(c["lost"]))}{more}</p>')
        if items:
            h.append(f'<div class="card scroll"><table><tr><th>{L("Change")}</th><th>{L("Question or page")}</th><th>{L("Where")}</th></tr>' + "".join(items) + "</table></div>")
    return "".join(h)


def _sec_proof(page):
    """What the shipped work changed."""
    return _proof(page.m, page.L)


def _sec_trends(page):
    """Share of answers and favourable mentions over time, or a line saying the trend starts with the next scan."""
    m, L = page.m, page.L
    h = []
    if len(m["trend"]) >= 2:
        h.append(f'<h2 id="over-time">{L("Share of answers over time")}</h2><p class="note">{L("How often each brand is named, per scan day. You and your three most-named competitors.")}{(L.sp + L("The lines are your share across every question; a card above covers only its own questions.")) if (m.get("proof") or {}).get("timeline") else ""}</p><div class="card chart">{_trend(m, L, marks=(m.get("proof") or {}).get("timeline"))}</div>')
    elif m["answers"]:
        h.append(f'<p class="note" style="margin-top:12px">{L("The trend over time starts with your next scan.")}</p>')
    if len(m.get("tone_trend") or []) >= 2:
        h.append(f'<h2 id="favourable">{L("Favourable mentions over time")}</h2><p class="note">{L("The share of graded mentions that are favourable, per scan day, for you and your three most-named competitors. A brand with no graded mention on a day has no point.")}</p>'
                 f'<div class="card chart">{_trend(m, L, key="tone_trend", id_="mood", label="Share of favourable mentions of each brand, by scan day")}</div>')
    return "".join(h)


def _sec_leaderboard(page):
    """Every tracked brand by share of answers, and how often each name is searched in AI tools."""
    m, L = page.m, page.L
    demand_ = page.demand
    h = []
    top = max((s["visibility"] for s in m["board"]), default=0) or 1
    h.append(f'<h2 id="leaderboard">{L("Leaderboard")}</h2><p class="note">' + (L("Every tracked brand, by share of answers that name it.") + " " + L(SOV_NOTE) if m.get("rivals_n", 1) else
             L('You track no competitors yet, so this shows only you. The competitor map below lists who else the answers name. Track one with <code>marmalade add-competitor "NAME"</code>.'))
             + f'</p><div class="card scroll"><table><tr><th>#</th><th>{L("Brand")}</th><th class="barcell"></th><th class="n">{L("Visibility")}</th><th class="n">{L("Share of voice")}</th><th class="n">{L("Citation share")}</th><th class="n">{L("Avg position")}</th>')
    judged = any(s.get("judged") for s in m["board"])
    h.append((f'<th class="n" title="{e(L("Share of graded answers that recommend it first"))}">{L("Recommended")}</th><th class="n" title="{e(L("Share of its graded mentions that are favourable"))}">{L("Favourable")}</th>' if judged else "") + "</tr>")
    for i, s in enumerate(m["board"], 1):
        you = f'<span class="you">{L("you")}</span>' if s["own"] else ""
        pos = "-" if s["position"] is None or not m.get("rivals_n", 1) else f'{s["position"]:.1f}'
        sov = pct(s.get("sov")) if m.get("rivals_n", 1) else "-"      # with you the only tracked brand, it is always 100%
        extra = f'<td class="n">{pct(s.get("recommended"))}</td><td class="n">{pct(s.get("positive"))}</td>' if judged else ""
        tip = L("{brand}: named in {named} of {answers} answers", brand=s["brand"], named=s["named"], answers=s["answers"])
        h.append(f'<tr><td class="n">{i}</td><td>{e(s["brand"])}{you}</td><td class="barcell">{_bar(s["visibility"], top, s["own"], tip)}</td><td class="n">{pct(s["visibility"])}</td><td class="n">{sov}</td><td class="n">{pct(s["citation"])}</td><td class="n">{pos}</td>{extra}</tr>')
    h.append("</table></div>")
    if judged:
        h.append(f'<p class="note" style="margin-top:8px">{L("Recommended and Favourable come from {answers} graded by {jev}.", answers=L.n(max(s.get("judged") or 0 for s in m["board"]), "answer"), jev=_jev((m.get("jev") or {}).get("model")))}</p>')
    if demand_ and any(v for v in demand_["brands"].values()):
        listed = ", ".join(f'{e(s["brand"])} {_num(v)}' for s in sorted(m["board"], key=lambda s: -(demand_["brands"].get(s["brand"].lower()) or 0))
                           for v in [demand_["brands"].get(s["brand"].lower())] if v is not None)
        h.append(f'<p class="note" style="margin-top:8px">{L("Times a month each name is searched in AI tools: {list}. A name that is also an ordinary word counts every use of the word.", list=listed)} {_demand_note(demand_, L)}</p>')
    h.append(_form(page, "/competitor", _field("name", L("Competitor name"), True) + _field("domain", L("Its site (optional)")), L("Add competitor"),
                   L("Free. The stored answers are read again with it tracked, and nothing is asked.")))
    return "".join(h)


def _sec_grid(page):
    """Where AI names you: each question against each engine."""
    return _grid(page.m, page.L)


def _sec_openings(page):
    """The topics where you trail the brand named most."""
    return _openings(page.m, page.L)


def _sec_rivals(page):
    """The rival board. rivals.py writes the heading; its anchor is added here."""
    return _rivals(page.m, page.L).replace("<h2>", '<h2 id="rivals">', 1)


def _sec_map(page):
    """Who the answers name in each topic, or else the names they list that you do not track."""
    m, L = page.m, page.L
    h = []
    cm = m.get("map") or {}
    if len(cm.get("topics") or []) >= 2:
        shown = {r["brand"] for r in cm["rows"]}
        more = [u["name"] for u in m.get("untracked") or [] if u["name"] not in shown][:8]
        h.append(f'<h2 id="map">{L("Competitor map")}</h2><p class="note">{L("Who the answers name in each topic: the share of answers that name each brand.")} '
                 + (L('Rows marked not tracked are names your answers list that are not in marmalade.toml yet. Track a competitor with <code>marmalade add-competitor "NAME"</code>. Marmalade re-reads the answers it already has, so no new questions go to the engines and nothing is spent.') if not all(r["tracked"] for r in cm["rows"]) else "")
                 + (" " + L("Also named: {names}.", names=e(", ".join(more))) if more else "") + "</p>" + _map(cm, L))
    elif m.get("untracked"):
        h.append(f'<h2 id="map">{L("Also named, not tracked yet")}</h2><p class="note">{L("Names the answers keep listing that you do not track. Some are competitors, some are tools that work alongside you.")} '
                 + L('Track a competitor with <code>marmalade add-competitor "NAME"</code>. Marmalade re-reads the answers it already has, so no new questions go to the engines and nothing is spent.') + '</p>'
                 f'<div class="card scroll"><table><tr><th>{L("Name")}</th><th class="n">{L("Answers")}</th><th class="n">{L("Engines")}</th></tr>')
        for u in m["untracked"][:10]:
            h.append(f'<tr><td>{e(u["name"])}</td><td class="n">{u["answers"]}</td><td class="n">{u["engines"]}</td></tr>')
        h.append("</table></div>")
    return "".join(h)


def _sec_profile(page):
    """How the engines describe you, in their own sentences."""
    m, L = page.m, page.L
    h = []
    prof = m.get("profile") or {}
    if prof.get("quotes"):
        tones = sorted((prof.get("tones") or {}).items(), key=lambda kv: -kv[1])
        mix = ", ".join(f"{L(k)} {v * 100 / prof['toned']:.0f}%" for k, v in tones) if prof.get("toned") else ""
        h.append(f'<h2 id="described">{L("How the engines describe {brand}", brand=e(m["brand"]))}</h2><p class="note">{L("The newest sentence naming you from each engine that names you.")}{L.sp}'
                 + L("{answers} named you in this period.", answers=L.n(prof["named"], "answer")) + (L.sp + L("Tone of {mentions}: {mix}.", mentions=L.n(prof["toned"], "graded mention"), mix=e(mix)) if mix else "") + '</p><div class="card">')
        for q in prof["quotes"]:
            h.append(f'<blockquote class="quote"><p>{e(q["sentence"])}</p><cite>{L("{engine}, which named you in {answers}", engine=e(q["label"]), answers=L.n(q["answers"], "answer"))}</cite></blockquote>')
        h.append("</div>")
    return "".join(h)


def _sec_picks(page):
    """The packages the period's answers install or import (picks.board): coding agents first and apart, since what one
    installs is the point, then the questions where another package was picked and yours was not."""
    m, L = page.m, page.L
    d = m.get("picks")
    if not d:
        return ""
    h = [f'<h2 id="installs">{L("What AI answers install")}</h2><p class="note">{L("Packages the answers install or import in this period. Questions that already name a tracked brand, or a listed package with a mark or a digit in its name, are left out.")}</p>']
    whose = bool(d["listed"])
    for title, key in ((L("Coding agents"), "coding_agents"), (L("Other engines"), "others")):
        group = d[key]
        if not group["answers"] and key == "others":
            continue
        h.append(f"{H3}{title}</h3>")
        if not group["answers"] and d.get("agent_answers_stored"):      # one was asked: running the scan again would not fill this
            h.append(f'<p class="note">{L("No coding agent answer is counted here: the stored ones are older than this period, or their questions already name a tracked brand or a listed package.")}</p>')
            continue
        if not group["answers"]:
            run = "" if page.brand else L.sp + L("To ask yours, on your own plan, run <code>marmalade scan --engines claude_code</code>.")
            h.append(f'<p class="note">{L("No coding agent has been asked, so this does not show what one installs.")}{run}</p>')
            continue
        if not group["packages"]:
            h.append(f'<p class="note">{L("None of these answers installs or imports a package.")}</p>')
            continue
        # under the other engines, the line `marmalade picks` prints there
        only_text = L.sp + L("These answers are text about packages, not a record of anything installed.") if key == "others" else ""
        h.append(f'<p class="note">{L("Answers that install or import a package: {n} of {total}.", n=f"{group["answers_with_a_pick"]:,}", total=f"{group["answers"]:,}")}{only_text}</p>'
                 f'<div class="card scroll"><table><tr><th>{L("Package")}</th>' + (f'<th>{L("Whose")}</th>' if whose else "")
                 + f'<th class="n">{L("Answers")}</th><th class="n">{L("Questions")}</th><th>{L("Engines")}</th></tr>')
        for r in group["packages"][:10]:
            owner = ""
            if whose:
                owner = f'<td><span class="chip me">{L("you")}</span></td>' if r["yours"] else f'<td>{e(r["owner"] or "-")}</td>'
            h.append(f'<tr><td class="nw"><span class="pkg">{e(r["package"])}</span></td>{owner}<td class="n">{r["answers"]:,}</td><td class="n">{r["questions"]:,}</td>'
                     f'<td class="note" style="min-width:12em">{e(L.listed(page.engine(x) for x in r["engines"]))}</td></tr>')
        h.append("</table></div>")
        if len(group["packages"]) > 10:
            h.append(f'{UNDER}{L("and {n} more", n=len(group["packages"]) - 10)}</p>')
        if group["missed"]:
            h.append(f'<p><b>{L("Picked when yours was not")}</b></p><div class="card scroll"><table><tr><th>{L("Question")}</th><th class="n">{L("Answers")}</th><th>{L("Picked")}</th></tr>'
                     + "".join(f'<tr><td class="wrap">{e(q["prompt"])}</td><td class="n">{q["answers"]:,}</td><td class="wrap">'
                               + e(L.listed(f"{p['package']} ({p['answers']})" for p in q["picked"][:6])) + "</td></tr>" for q in group["missed"][:10])
                     + "</table></div>")
            if len(group["missed"]) > 10:
                h.append(f'{UNDER}{L("and {n} more", n=len(group["missed"]) - 10)}</p>')
    if not page.brand and not d["listed"]:
        h.append(f'{UNDER}{L("To mark which packages are yours and your competitors\', add <code>packages</code> under [brand] and each [[competitor]] in marmalade.toml.")}</p>')
    elif not page.brand and not d["yours_listed"]:
        h.append(f'{UNDER}{L("Add <code>packages</code> under [brand] in marmalade.toml to see what was picked when yours was not.")}</p>')
    return "".join(h)


def _sec_engines(page):
    """Your numbers on each engine."""
    m, L = page.m, page.L
    failed, label = page.failed, page.engine
    h = []
    if m["engines"] and not any(s["visibility"] or s["citation"] for s in m["engines"]):     # a table of zeros says less than one line
        h.append(f'<h2 id="by-engine">{L("By engine")}</h2><p class="note">{L("No engine named you or cited your site. Answers from each: {list}.", list=", ".join(
            f'{e(label(s["engine"]))} {s["answers"]}' + (" (" + L("{failed} of {asked} failed in the last scan", failed=failed[s["engine"]]["failed"], asked=failed[s["engine"]]["asked"]) + ")" if failed.get(s["engine"], {}).get("failed") else "")
            for s in m["engines"]))}</p>')
    elif m["engines"]:
        h.append(f'<h2 id="by-engine">{L("By engine")}</h2><div class="card scroll"><table><tr><th>{L("Engine")}</th><th>{L("How it is asked")}</th><th class="n">{L("Visibility")}</th><th class="n">{L("Citation share")}</th><th class="n">{L("Avg position")}</th><th class="n">{L("Answers")}</th><th class="n">{L("Failed in last scan")}</th></tr>')
        for s in sorted(m["engines"], key=lambda s: -s["visibility"]):
            pos = "-" if s["position"] is None else f'{s["position"]:.1f}'
            f_ = failed.get(s["engine"])
            fail = "-" if not f_ else (L("{failed} of {asked}", failed=f_["failed"], asked=f_["asked"]) + (f' <b>{L("check")}</b>' if f_["degraded"] else ""))
            h.append(f'<tr><td>{e(label(s["engine"]))}</td><td>{L(LANES[_lane(s)])}</td><td class="n">{pct(s["visibility"])}</td><td class="n">{pct(s["citation"])}</td><td class="n">{pos}</td><td class="n">{s["answers"]}</td><td class="n">{fail}</td></tr>')
        h.append("</table></div>")
        note = _lanes_note(m, L)
        if note:
            h.append(f'<p class="note">{note}</p>')
    return "".join(h)


def _sec_countries(page):
    """Your numbers in each country, when the questions were asked in more than one."""
    m, L = page.m, page.L
    several = page.several
    h = []
    if several:
        h.append(f'<h2 id="by-country">{L("By country")}</h2><p class="note">{L("The numbers for each country the questions were asked in.")}</p><div class="card scroll"><table><tr><th>{L("Country")}</th>'
                 f'<th class="n">{L("Questions")}</th><th class="n">{L("Visibility")}</th><th class="n">{L("Citation share")}</th><th class="n">{L("Avg position")}</th><th class="n">{L("Answers")}</th></tr>')
        for s in sorted(m["countries"], key=lambda s: (-s["visibility"], s["country"])):
            pos = "-" if s["position"] is None else f'{s["position"]:.1f}'
            h.append(f'<tr><td><span class="chip" title="{e(L("Asked in {country}", country=L.country(s["country"])))}">{e(s["country"])}</span></td><td class="n">{s["questions"]}</td>'
                     f'<td class="n">{pct(s["visibility"])}</td><td class="n">{pct(s["citation"])}</td><td class="n">{pos}</td><td class="n">{s["answers"]}</td></tr>')
        h.append("</table></div>")
    return "".join(h)


def _sec_segments(page):
    """Your numbers by buyer intent, by audience and by who is asking."""
    m, L = page.m, page.L
    h = []
    for key, title_, column, whoever in (("intent", "By buyer intent", "Buyer intent", "whatever the buyer intent"), ("audience", "By audience", "Audience", "whatever the audience"),
                                         ("persona", "By who is asking", "Who is asking", "whoever was asking")):
        rows_ = (m.get("segments") or {}).get(key) or []
        if key == "persona" and len(rows_) < 2:         # every question has a persona: one alone would only repeat your totals
            continue
        seg = lambda s_, key=key: L(s_["label"]) if key == "persona" else s_["label"]          # persona labels have a line in every language; audiences and intents are yours
        if rows_ and not any(s_["visibility"] or s_["citation"] for s_ in rows_):
            h.append(f'<h2 id="by-{key}">{L(title_)}</h2><p class="note">{L("No answer named you, {whoever}. Answers: {list}.", whoever=L(whoever), list=", ".join(f'{e(seg(s_) if key == "audience" else seg(s_).lower())} {s_["answers"]}' for s_ in rows_))}</p>')
        elif rows_:
            why = f'<p class="note">{L(WHO_NOTE)}</p>' if key == "persona" else ""
            h.append(f'<h2 id="by-{key}">{L(title_)}</h2>{why}<div class="card scroll"><table><tr><th>{L(column)}</th><th class="n">{L("Visibility")}</th><th class="n">{L("Citation share")}</th><th class="n">{L("Answers")}</th></tr>')
            for s_ in rows_:
                h.append(f'<tr><td>{e(seg(s_))}</td><td class="n">{pct(s_["visibility"])}</td><td class="n">{pct(s_["citation"])}</td><td class="n">{s_["answers"]}</td></tr>')
            h.append("</table></div>")
    return "".join(h)


def _sec_topics(page):
    """Your rank and visibility in each topic, and who is named most there."""
    m, L = page.m, page.L
    demand_ = page.demand
    h = []
    asked = (lambda t: (demand_ or {}).get("topics", {}).get(t.lower()))
    ranked = bool(m.get("rivals_n", 1))
    topic_note = ((L("Your rank is your place among the brands you track in that topic.") + " " if ranked else "")
                  + (L('"Asked in AI" is how many times a month people search the topic in AI tools.') + " " + _demand_note(demand_, L) if demand_ else "")).strip()
    h.append(f'<h2 id="by-topic">{L("By topic")}</h2>' + (f'<p class="note">{topic_note}</p>' if topic_note else "")
             + f'<div class="card scroll"><table><tr><th>{L("Topic")}</th>' + (f'<th class="n">{L("Your rank")}</th>' if ranked else "")
             + f'<th class="n">{L("Visibility")}</th><th>{L("Most named") if ranked else L("Named most, not tracked")}</th><th class="n">{L("Answers")}</th>'
             + (f'<th class="n">{L("Asked in AI / month")}</th>' if demand_ else "") + "</tr>")
    for t in m["topics"]:
        if ranked:
            lead = f'{e(t["leader"])} <span class="note">{pct(t["leader_visibility"])}</span>' if t["leader_visibility"] else f'<span class="note">{L("nobody")}</span>'
        else:                                   # with you the only tracked brand, "#1, most named: you" would say nothing
            o = t.get("other")
            lead = f'{e(o["brand"])} <span class="note">{pct(o["visibility"])}</span>' if o else f'<span class="note">{L("nobody else")}</span>'
        h.append(f'<tr><td>{e(t["topic"])}</td>' + (f'<td class="n">#{t["rank"]}</td>' if ranked else "")
                 + f'<td class="n">{pct(t["visibility"])}</td><td>{lead}</td><td class="n">{t["answers"]}</td>'
                 + (f'<td class="n">{_num(asked(t["topic"]))}</td>' if demand_ else "") + "</tr>")
    h.append("</table></div>")
    return "".join(h)


def _sec_niche(page):
    """The questions that name your niche against the rest."""
    return _niche(page.m, page.L)


def _sec_misses(page):
    """The questions you nearly have."""
    m, L = page.m, page.L
    flag = page.flag
    h = []
    if m.get("misses"):
        h.append(f'<h2 id="misses">{L("Closest misses")}</h2><p class="note">{L("Questions you nearly have: the engines cite your site but do not name you, or a competitor is named only a little more often than you. The cheapest ground to win.")}</p>'
                 f'<div class="card scroll"><table><tr><th>{L("Question")}</th><th>{L("Why it is close")}</th><th class="n">{L("Visibility")}</th></tr>')
        for r in m["misses"][:10]:
            why = (L("Your site is cited in {share} of the answers, and none names you.", share=pct(r["citation"])) if r["reason"] == "cited"
                   else L("{winner} is named in {theirs} of the answers, you in {yours}.", winner=e(r["winner"]), theirs=pct(r["winner_visibility"]), yours=pct(r["visibility"])))
            h.append(f'<tr><td class="wrap">{e(r["prompt"])}{flag(r.get("country"))}</td><td class="wrap">{why}</td><td class="n">{pct(r["visibility"])}</td></tr>')
        h.append("</table></div>")
    return "".join(h)


def _sec_questions(page):
    """Every question with its numbers, who AI named and the answers to read."""
    m, L = page.m, page.L
    demand_, several, flag = page.demand, page.several, page.flag
    h = []
    add = _form(page, "/question", _field("text", L("A question a buyer would ask"), True) + _field("topic", L("Topic (optional)")), L("Add question"),
                L("Free. It is asked from the next scan on."))
    h.append(f'<h2 id="questions">{L("Questions")}</h2><p class="note">{L(QUESTIONS_NOTE)}</p>{add}'
             + _filters(m, L) + f'<div class="card scroll"><table><tr><th>{L("Question")}</th><th>{L("Topic")}</th><th class="n">{L("Visibility")}</th><th class="n">{L("Citation share")}</th><th>{L("Who AI named")}</th></tr>')
    latest = (m.get("latest") or {}).get("answers", {})
    for p in m["prompts"]:
        vol = ((demand_ or {}).get("questions") or {}).get(p["prompt"].lower())
        chip = f' <span class="chip" title="{e(L("Searches a month in AI tools for this exact question"))}">{L("{n} a month", n=f"{vol:,}")}</span>' if vol else ""
        read = _answers(p["prompt"], m, L, country=p.get("country") if several else None)
        cards = [a for a in latest.get(p["prompt"]) or [] if not several or a.get("country") in (None, p.get("country"))]
        tags = (f' data-topic="{e(p["topic"])}" data-persona="{e(p.get("persona") or "")}" data-engines="{e(" ".join(sorted({a["engine"] for a in cards})))}"'
                + (f' data-country="{e(p["country"])}"' if several and p.get("country") else ""))
        h.append(f'<tr class="qr{" q" if read else ""}"{tags} id="{_qid(p["prompt"], p.get("country") if several else None)}"><td class="wrap">{e(p["prompt"])}{flag(p.get("country"))}{chip}</td><td class="topic">{e(p["topic"])}</td><td class="n">{pct(p["visibility"])}</td>'
                 f'<td class="n">{pct(p["citation"])}</td><td class="who">{_who(p, L)}</td></tr>' + (f'<tr class="arow"><td colspan="5">{read}</td></tr>' if read else ""))
    h.append("</table></div>" + (FILTER_JS if len(m["prompts"]) > 1 else ""))
    return "".join(h)


def _sec_searches(page):
    """The web searches ChatGPT ran for your questions."""
    m, L = page.m, page.L
    h = []
    if m.get("searches"):
        h.append(f'<h2 id="searches">{L("What ChatGPT searched for")}</h2><p class="note">{L("ChatGPT runs its own web searches before it answers. These are the searches it reported for your questions. A page that matches one has a better chance of being read.")}</p>'
                 f'<div class="card scroll"><table><tr><th>{L("Search")}</th><th class="n">{L("Answers")}</th><th>{L("For questions")}</th></tr>')
        for q in m["searches"][:20]:
            h.append(f'<tr><td class="wrap">{e(q["query"])}</td><td class="n">{q["answers"]}</td><td class="wrap note">{e("; ".join(q["prompts"]))}</td></tr>')
        h.append("</table></div>")
    return "".join(h)


def _sec_cited(page):
    """What the engines cite: kinds of sites, each engine's mix and the most-cited sites."""
    m, L = page.m, page.L
    label = page.engine
    h = []
    src = m["sources"]
    ktop = max((k["share"] for k in src["kinds"]), default=0) or 1
    h.append(f'<h2 id="sources">{L("What the engines cite")}</h2><p class="note">{L("The kinds of sites the answers list as sources, then the most-cited sites.")}</p><div class="card scroll"><table><tr><th>{L("Kind of source")}</th><th class="barcell"></th><th class="n">{L("Share of citations")}</th></tr>')
    for k in src["kinds"]:
        h.append(f'<tr><td>{e(L(k["label"]))}</td><td class="barcell">{_bar(k["share"], ktop, k["kind"] == "own", f"{L(k["label"])}: {L.n(k["answers"], "citing answer")}")}</td><td class="n">{pct(k["share"])}</td></tr>')
    h.append("</table>")
    with_src = [s for s in m["engines"] if s.get("sources")]
    if len(with_src) >= 2:
        cols = [k["kind"] for k in src["kinds"]]
        h.append(f'<p class="note" style="margin-top:12px">{L("Where each engine gets its answers: the share of its citations by kind of site.")}</p><table><tr><th>{L("Engine")}</th>'
                 + "".join(f'<th class="n">{e(L(score.KIND_LABEL[k]))}</th>' for k in cols) + "</tr>")
        for s in with_src:
            share = {x["kind"]: x["share"] for x in s["sources"]}
            h.append(f'<tr><td>{e(label(s["engine"]))}</td>' + "".join(f'<td class="n">{pct(share[k]) if k in share else "-"}</td>' for k in cols) + "</tr>")
        h.append("</table>")
    h.append(f'<br><table><tr><th>{L("Site")}</th><th>{L("Kind")}</th><th class="n">{L("Answers citing it")}</th></tr>')
    for d in src["domains"][:15]:
        h.append(f'<tr><td>{e(d["domain"])}</td><td><span class="chip">{e(L(score.KIND_LABEL[d["kind"]]))}</span></td><td class="n">{d["answers"]}</td></tr>')
    h.append("</table></div>")
    return "".join(h)


def _sec_own_pages(page):
    """Your pages the engines cite."""
    m, L = page.m, page.L
    src = m["sources"]
    h = []
    if src["own_pages"]:
        h.append(f'<h2 id="own-pages">{L("Your pages the engines cite")}</h2><div class="card scroll"><table><tr><th>{L("Page")}</th><th class="n">{L("Answers")}</th></tr>')
        for p in src["own_pages"][:15]:
            h.append(f'<tr><td class="wrap">{e(re.sub(r"^https?://(www[.])?", "", p["url"]))}</td><td class="n">{p["answers"]}</td></tr>')
        h.append("</table></div>")
    return "".join(h)


def _sec_outreach(page):
    """Who the cited sites point to."""
    return _outreach(page.m, page.L)


def _sec_leaned_on(page):
    """The most-cited pages that are not yours, and who the answers citing them name."""
    m, L = page.m, page.L
    src = m["sources"]
    h = []
    grid = [p for p in src["pages"] if p["kind"] != "own" and p.get("names")][:12]
    if grid:
        cols = [m["brand"]] + [s["brand"] for s in m["board"] if not s["own"]][:4]
        you = f' <span class="you">{L("you")}</span>'
        h.append(f'<h2 id="leaned-on">{L("Pages the engines lean on, and who they name")}</h2><p class="note">{L("The most-cited pages that are not yours, and how many of the answers citing each one name each brand. A page whose answers name your competitors and not you is a page to get listed on.")}</p>'
                 f'<div class="card scroll"><table><tr><th>{L("Page")}</th><th>{L("Kind")}</th><th class="n">{L("Answers")}</th>'
                 + "".join(f'<th class="n">{e(b[:16])}{you if b == m["brand"] else ""}</th>' for b in cols) + "</tr>")
        for p in grid:
            h.append(f'<tr><td class="wrap">{e(re.sub(r"^https?://(www[.])?", "", p["url"]))}</td><td><span class="chip">{e(L(score.KIND_LABEL[p["kind"]]))}</span></td><td class="n">{p["answers"]}</td>'
                     + "".join(f'<td class="n">{p["names"].get(b) or "-"}</td>' for b in cols) + "</tr>")
        h.append("</table></div>")
    return "".join(h)


def _sec_accuracy(page):
    """What Jev graded, and the answers that got something about you wrong."""
    m, L = page.m, page.L
    jev = page.jev
    h = []
    acc, jv = m["accuracy"], m.get("jev") or {}
    h.append(f'<h2 id="accuracy">{L("Accuracy")}</h2>')
    if jv.get("graded"):
        odd = jv.get("namesakes") or {}
        h.append('<p class="note">' + L.one(jv["graded"], "{n} answer was graded by {jev}.", "{n} answers were graded by {jev}.", n=f"{jv['graded']:,}", jev=_jev(jv.get("model"))) + L.sp
                 + (L("It found {answers} where a tracked name meant something else, a common word or another company, and those are not counted: {list}.",
                      answers=L.n(sum(odd.values()), "answer"), list=", ".join(f"{e(b)} ({v})" for b, v in sorted(odd.items(), key=lambda kv: -kv[1]))) if odd
                    else L("Every tracked name it checked meant that brand."))
                 + (L.sp + L("It was unsure about {names} (a score between {lo} and {hi}), and those are not counted either: {list}.",
                             names=L.n(sum(jv["unsure"].values()), "name"), lo=f"{engines.UNSURE[0]:.2f}", hi=f"{engines.MENTION_MIN:.2f}",
                             list=", ".join(f"{e(b)} ({v})" for b, v in sorted(jv["unsure"].items(), key=lambda kv: -kv[1]))) if jv.get("unsure") else "") + "</p>")
    if not acc["graded"]:
        h.append(f'<p class="note">{L("No answers graded yet. Scans grade each answer with Jev, a model from TypeSafe, for about $0.0001 an answer, unless marmalade.toml says <code>judge = false</code>. With a facts.md, graded answers that name you are also checked against it.")}</p>')
    else:
        h.append('<p class="note">' + L.one(acc["graded"], "{n} answer that names you was checked against facts.md by {jev}. {wrong} got something wrong.",
                                            "{n} answers that name you were checked against facts.md by {jev}. {wrong} got something wrong.", n=f"{acc['graded']:,}", jev=jev, wrong=len(acc["flags"]))
                 + (L.sp + L.one(m["confused"], "{n} answer was about another product with your name and was not counted.", "{n} answers were about another product with your name and were not counted.", n=f"{m['confused']:,}") if m.get("confused") else "") + "</p>")
        if acc["flags"]:
            h.append(f'<div class="card scroll"><table><tr><th>{L("Day")}</th><th>{L("Engine")}</th><th>{L("Question")}</th><th>{L("Problem")}</th></tr>')
            for f in sorted(acc["flags"], key=lambda f: f["day"], reverse=True)[:20]:
                what = L("wrong product") if metrics._yes(f.get("wrong_product")) else L("wrong fact")
                for line in f.get("lines") or []:               # which line of facts.md, when Jev was asked about each
                    what += f'<div class="note">{L("Contradicts this line of facts.md:")} {e(line)}</div>'
                if f.get("says"):
                    what += f'<div class="note">{L("Closest sentence in the answer:")} {e(f["says"])}</div>'
                h.append(f'<tr><td class="nw">{e(_day(f["day"], L))}</td><td>{e(ENGINES.get(f["engine"], {}).get("label", f["engine"]))}</td><td class="wrap">{e(f["prompt"])}</td><td>{what}</td></tr>')
            h.append("</table></div>")
        if acc.get("unsure"):
            h.append('<p class="note">' + L.one(len(acc["unsure"]), "{n} more answer may contradict facts.md: Jev was unsure (a score between {lo} and {hi}), so it is not flagged.",
                                                "{n} more answers may contradict facts.md: Jev was unsure (a score between {lo} and {hi}), so they are not flagged.",
                                                n=len(acc["unsure"]), lo=f"{engines.UNSURE[0]:.2f}", hi=f"{engines.UNSURE[1]:.2f}") + "</p>")
    return "".join(h)


def _place(results, L):
    """The two lines the terminal prints under the audit's score (benchmark.lines), in the report's language: where the
    score sits among startup sites, and the failed checks that most of them pass."""
    from . import benchmark, ready
    data, score = benchmark.load(), benchmark.score_of(results)
    if score is None or not data:
        return ""
    share, n, month = benchmark.higher_than(score), f"{data['scored']:,}", L.month(data["made"])
    if not share and not data["scores"][score]:
        said = L("Lower than all {n} startup sites scored in {month}.", n=n, month=month)
    elif not share:
        said = L("Level with the lowest score among the {n} startup sites scored in {month}.", n=n, month=month)
    elif share < 0.01:
        said = L("Fewer than 1% of the {n} startup sites scored in {month} have a lower score.", n=n, month=month)
    else:
        said = L("Higher than {share}% of the {n} startup sites scored in {month}.", share=benchmark.percent(share), n=n, month=month)
    shown = ready.score(results)
    if shown and shown["score"] != score:               # the price check is in the score above and no benchmark site had one
        said = L("Without the price check, which none of those sites had, this site scores {score}: {sentence}", score=score,
                 sentence=said if L.code == "de" else said[0].lower() + said[1:])
    shares = [(benchmark.pass_share(k), k) for k in ready.CHECKS if k in results and results[k][0] is not None and not results[k][0]]
    often = sorted((x for x in shares if x[0] is not None and x[0] >= benchmark.MOST), key=lambda x: -x[0])[:benchmark.NAMED]
    out = f'<p class="note">{e(said)}</p>'
    if often:
        named = L.listed(f"{L(SITE_CHECKS.get(k, k))} ({L.percent(int(s * 100 + 1e-9))})" for s, k in often)
        line = L.one(len(often), "Most sites pass this where it could be checked, and this site does not: {list}",
                     "Most sites pass these where it could be checked, and this site does not: {list}", list=named)
        out += f'<p class="note">{e(line)}</p>'
    return out


def _watched(w, L):
    """One line on `marmalade watch`: when it last looked, how many checks it follows and what changed last. A watch that
    has not yet read the site follows no check and has nothing to compare, so the line says that it could not and stops."""
    if w["unreadable"] and not w["checks"]:
        return f'<p class="note">{e(L("The site watch last looked on {day} and could not read the site.", day=L.date(w["day"])))}</p>'
    said = [L("The site watch last looked on {day}. Checks it follows: {n}.", day=L.date(w["day"]), n=w["checks"])]
    if w["unreadable"]:
        said.append(L("It could not read the site that time."))
    c = w["change"]
    if not c:
        said.append(L("It has recorded no change."))
    else:
        names = lambda keys: L.listed(L(SITE_CHECKS.get(k, k)) for k in keys)
        what = [L("now failing: {list}", list=names(c["broke"]))] if c["broke"] else []
        what += [L("got worse: {list}", list=names(c["worse"]))] if c["worse"] else []
        what += [L("fixed: {list}", list=names(c["fixed"]))] if c["fixed"] else []
        what += [L("the score fell from {was} to {now}", was=c["fell"][0], now=c["fell"][1])] if c["fell"] else []
        what += [L("the site could not be read")] if c["down"] else []
        what += [L("the site could be read again")] if c["back"] else []
        said.append(L("Last change, on {day}: {what}.", day=L.date(c["day"]), what=L.parts(what)))
    return f'<p class="note">{e(L.sp.join(said))}</p>'


def _sec_site(page):
    """Whether the engines can read your site. The app can run the check, so there the section shows before the first one."""
    L, site, watched = page.L, page.site, page.m.get("watch")
    if not site and not page.live and not watched:
        return ""
    h = [f'<h2 id="site">{L("Can the engines read your site?")}</h2>']
    if site:
        from . import ready
        results = {r["key"]: (r["ok"], r["detail"]) for r in site}
        scored = ready.score(results)
        if scored:
            fixes = " " + L("<code>marmalade audit --kit DIR</code> writes a draft of each fix into one folder.") if scored["failed"] else ""
            h.append(f'<p class="note"><b>{L("AI-readiness: {n} of 100", n=scored["score"])}</b>.{fixes}</p>')
            h.append(_place(results, L))
        if watched:
            h.append(_watched(watched, L))
        h.append(f'<div class="card scroll"><table><tr><th>{L("Check")}</th><th>{L("Result")}</th><th></th></tr>')
        for r in site:
            mark = f'<span class="chip good">{L("Fine")}</span>' if r["ok"] else f'<span class="chip bad">{L("Fix")}</span>'
            h.append(f'<tr><td>{e(L(SITE_CHECKS.get(r["key"], r["key"])))}</td><td>{e(r["detail"])}</td><td>{mark}</td></tr>')
        h.append("</table></div>")
    elif page.live:
        h.append(f'<p class="note">{L("The site has not been checked yet.")}</p>')
    if watched and not site:
        h.append(_watched(watched, L))
    h.append(_form(page, "/audit", "", L("Check the site now"), L("Free. It fetches a few pages of your own site.")))
    return "".join(h)


# A heading inside a section: a step down from the section's own, set on the tag so no other page's styles change.
H3 = '<h3 style="font-size:15px;margin:22px 0 6px">'
# A note that follows a table's card, which has no margin under it: kept off the card, again on the tag.
UNDER = '<p class="note" style="margin-top:10px">'

# The reasons `audit --all` gives for a page (sweep._judge and sweep._own_words), for a report in another language: for
# each kind of problem the shapes its English text takes, and the sentence the named parts go into.
_REASONS = {
    "status": (("no answer", "no answer"), ("a challenge page", "a challenge page"), (r"answers (?P<status>\d+)", "answers {status}"),
               (r"answers (?P<status>\d+), a redirect that does not end or could not be followed",
                "answers {status}, a redirect that does not end or could not be followed")),
    "robots": (("robots.txt keeps out every bot that answers questions", "robots.txt keeps out every bot that answers questions"),
               ("robots.txt keeps out (?P<bots>.+)", "robots.txt keeps out {bots}")),
    "noindex": (("noindex in a meta tag", "noindex in a meta tag"), ("noindex in the X-Robots-Tag header", "noindex in the X-Robots-Tag header")),
    "canonical": (("canonical names (?P<address>.+)", "canonical names {address}"),),
    "quote": (("nosnippet or max-snippet:0", "nosnippet or max-snippet:0"),),
    "redirect": (("goes to (?P<address>.+)", "goes to {address}"),),
}
# The two kinds that count words: the row holds the count, and the text is said from it. (the row's field, one word, several)
_COUNTED = {"empty": ("words", "{n} word before JavaScript runs", "{n} words before JavaScript runs"),
            "thin": ("own", "{n} word of its own", "{n} words of its own")}


def _why(row, kind, L):
    """Why a page is listed, in the report's language. `audit --all` stores each reason as the English it prints, so a
    reason in a shape this knows is said again from its parts (the status, the bots, the address, the count of words).
    Any other text stays as it was stored, and so does every reason in an English report."""
    said = row["findings"][kind]
    if L.code == "en" or not isinstance(said, str):
        return said
    if kind in _COUNTED:
        field, one, several = _COUNTED[kind]
        n = row.get(field)
        if type(n) is int and said == (one if n == 1 else several).format(n=f"{n:,}"):
            return L.one(n, one, several, n=f"{n:,}")
        return said
    for shape, text in _REASONS.get(kind, ()):
        found = re.fullmatch(shape, said, re.S)
        if found:
            parts = found.groupdict()
            if "bots" in parts:
                parts["bots"] = L.listed(parts["bots"].split(", "))
            return L(text, **parts)
    return said


def _worst_first(d):
    """The stored pages behind each kind of problem, in the order `audit --all` prints them (sweep.problems): the least
    text first under thin and empty pages, by what was answered under pages that do not answer -> {kind: [page]}."""
    from . import sweep
    pages = {r["url"]: r for r in d["pages"]}
    found = [k for k in sweep.KINDS if any(k in r["findings"] for r in d["pages"])]
    return {k: [pages[url] for url, _, _ in hit] for k, (_, _, _, hit) in zip(found, sweep.problems(d, d["site"]))}


def _sec_unread(page):
    """What `marmalade audit --all` found the last time it read every page: the counts, then the pages behind each kind
    of problem, worst first, the first ten in sight and the rest folded."""
    m, L = page.m, page.L
    d = m.get("swept")
    if not d:
        return ""
    from . import sweep
    h = [f'<h2 id="unread-pages">{L("Pages AI cannot read")}</h2><p class="note">{L("From the last read of the site's pages, on {day}.", day=e(L.date(d["day"])))}</p>']
    counts = {"listed": f"{d['listed']:,}", "read": f"{d['read']:,}", "fine": f"{d['fine']:,}", "bad": f"{d['with_a_problem']:,}"}
    said = [L("Pages listed in the sitemap: {listed}; read: {read}; fine: {fine}; with a problem: {bad}.", **counts) if d["source"] == "sitemap"
            else L("Pages found by following links: {listed}; read: {read}; fine: {fine}; with a problem: {bad}.", **counts)]
    if d.get("unread"):
        said.append(L("Could not be read that time: {n}.", n=f"{d['unread']:,}"))
    if d.get("not_judged"):
        said.append(L("Not judged: {n}.", n=f"{d['not_judged']:,}"))
    if not d["with_a_problem"]:
        said.append(L("No page has a problem.") if d["whole"] else L("None of the pages read has a problem."))
    if not d.get("covered", d["whole"]):        # a page that is not a web page was reached, so it leaves nothing uncovered
        said.append(L("That read did not cover the whole site, so there can be more pages with problems."))
    h.append(f'<p><b>{L.sp.join(said)}</b></p>')

    def table(rows, kind):
        body = "".join('<tr><td class="wrap">' + (f'<a href="{e(r["url"])}">' if _web(r["url"]) else "") + e(re.sub(r"^https?://(www[.])?", "", r["url"]))
                       + ("</a>" if _web(r["url"]) else "") + f'</td><td class="note">{e(_why(r, kind, L))}</td></tr>' for r in rows)
        return f'<div class="card scroll"><table><tr><th>{L("Page")}</th><th>{L("Why")}</th></tr>{body}</table></div>'

    part, listed = None, _worst_first(d)
    for kind, (_, heading, group) in sweep.KINDS.items():
        total = d["counts"].get(kind)
        if not total:
            continue
        if group != part:
            part = group
            h.append(f'{H3}{e(L(sweep.PARTS[group]))}</h3>')
        rows = listed.get(kind, [])
        h.append(f'<p><b>{e(L(heading))}</b> ({total:,})</p>' + table(rows[:10], kind))
        if len(rows) > 10:
            h.append(f'<details><summary>{L("and {n} more", n=len(rows) - 10)}</summary>{table(rows[10:], kind)}</details>')
        if total > len(rows):
            h.append(f'{UNDER}{L("Not listed here: {n}.", n=f"{total - len(rows):,}")}</p>')
    if not page.brand:                                  # an agency's client runs nothing
        h.append(f'{UNDER}{L("<code>marmalade audit --all</code> reads every page again. Add <code>--csv FILE</code> for one row for each page.")}</p>')
    return "".join(h)


def _sec_traffic(page):
    """AI bots and visits from AI answers, from your server logs."""
    m, L = page.m, page.L
    h = []
    t = m.get("traffic") or {}
    if t.get("bot_hits") or t.get("referrals"):
        from .traffic import PURPOSES
        h.append(f'<h2 id="traffic">{L("AI on your site")}</h2><p class="note">{L("From your server logs, {a} to {b}: {hits} requests from AI bots, {fetches} of them fetched live because someone asked an assistant, and {visits} visits from AI answers.", a=e(_date(t["from"], L)), b=e(_date(t["to"], L)), hits=f"{t["bot_hits"]:,}", fetches=f"{t["answer_fetches"]:,}", visits=f"{t["referrals"]:,}")}{(L.sp + L("About {goals} visitors from AI answers went on to reach a goal page within a week, an estimate from matching address and browser.", goals=f"{t['goals']:,}") + ((L.sp + L("At your own value of {value} a goal, about {total}: an estimate, not tracked sales.", value=e(m.get('currency') or '$') + f"{m['goal_value']:,.0f}", total=e(m.get('currency') or '$') + f"{t['goals'] * m['goal_value']:,.0f}")) if m.get('goal_value') else "")) if t.get("goals") and t.get("referrals") else ""}{(L.sp + L("{verified} of the bot requests came from the addresses the bots' companies publish.", verified=f"{t["verified_hits"]:,}")) if t.get("verified_hits") else ""}{(L.sp + L("{fake} more used a bot\'s name from an address its company does not list: they are fake and left out.", fake=f"{t["fake_hits"]:,}")) if t.get("fake_hits") else ""}</p>')
        if t["bots"]:
            h.append(f'<div class="card scroll"><table><tr><th>{L("AI bot")}</th><th>{L("What it does")}</th><th class="n">{L("Requests")}</th><th class="n">{L("Pages")}</th><th class="n">{L("Errors")}</th></tr>')
            for b in t["bots"][:12]:
                h.append(f'<tr><td>{e(b["name"])} <span class="note">{e(b["owner"])}</span></td><td>{e(L(PURPOSES.get(b["purpose"], b["purpose"])))}</td>'
                         f'<td class="n">{b["hits"]:,}</td><td class="n">{b["pages"]:,}</td><td class="n">{b["errors"] or "-"}</td></tr>')
            h.append("</table></div>")
        if t["assistants"]:
            h.append(f'<br><div class="card scroll"><table><tr><th>{L("Visits from")}</th><th class="n">{L("Visits")}</th></tr>'
                     + "".join(f'<tr><td>{e(a["name"])}</td><td class="n">{a["visits"]:,}</td></tr>' for a in t["assistants"][:10]) + "</table>")
            if t["landing"]:
                h.append(f'<br><table><tr><th>{L("Where they landed")}</th><th class="n">{L("Visits")}</th></tr>'
                         + "".join(f'<tr><td class="wrap">{e(p["path"])}</td><td class="n">{p["visits"]:,}</td></tr>' for p in t["landing"][:8]) + "</table>")
            h.append("</div>")
        if t["top_pages"]:
            h.append(f'<br><div class="card scroll"><table><tr><th>{L("Pages AI bots read most")}</th><th class="n">{L("Requests")}</th><th>{L("By")}</th></tr>'
                     + "".join(f'<tr><td class="wrap">{e(p["path"])}</td><td class="n">{p["hits"]:,}</td><td class="note">{e(", ".join(p["bots"][:3]))}</td></tr>' for p in t["top_pages"][:8])
                     + "</table></div>")
        if t["broken"]:
            h.append(f'<br><div class="card scroll"><table><tr><th>{L("Pages where AI bots got errors")}</th><th class="n">{L("Errors")}</th><th>{L("By")}</th></tr>'
                     + "".join(f'<tr><td class="wrap">{e(p["path"])}</td><td class="n">{p["errors"]:,}</td><td class="note">{e(", ".join(p["bots"][:3]))}</td></tr>' for p in t["broken"][:8])
                     + "</table></div>")
        nr = t.get("never_read") or {}
        if nr.get("unread"):
            h.append(f'<br><div class="card scroll"><table><tr><th>{L("Pages in your sitemap no AI bot read")}</th></tr>'
                     + "".join('<tr><td class="wrap">' + (f'<a href="{e(u)}">{e(u)}</a>' if _web(u) else e(u)) + "</td></tr>" for u in nr["pages"][:8])
                     + f'</table><p class="note">{L("{n} of the {total} pages in your sitemap were not read by any AI bot in this period.", n=f"{nr["unread"]:,}", total=f"{nr["sitemap"]:,}")}</p></div>')
    return "".join(h)


def _sec_webmaster(page):
    """What Bing and Google report from your imported exports."""
    m, L = page.m, page.L
    h = []
    w = m.get("webmaster") or {}
    if w.get("bing") or w.get("google"):
        h.append(f'<h2 id="webmaster">{L("What Bing and Google report")}</h2><p class="note">{L("From the exports you imported with `marmalade webmaster`. Bing and Google count every AI answer that used your pages; your tracked answers come from your own questions, so the two show different slices.")}</p>')
        from .webmaster import quoted
        for src, d in (("bing", w.get("bing")), ("google", w.get("google"))):
            if not d:
                continue
            if src == "bing":
                head = L("Bing: {n} citations of your pages", n=f"{d['citations'] or 0:,.0f}")
            elif d["ai_only"]:
                head = L("Google: {n} impressions and {c} clicks in AI features", n=f"{d['impressions'] or 0:,.0f}", c=f"{d['clicks'] or 0:,.0f}")
            else:
                head = L("Google: {n} impressions and {c} clicks from a Search Console export that may count every search, not only AI", n=f"{d['impressions'] or 0:,.0f}", c=f"{d['clicks'] or 0:,.0f}")
            span = f' ({L("from {a} to {b}", a=e(_date(d["from"], L)), b=e(_date(d["to"], L)))})' if d.get("from") else ""
            h.append(f'<p><b>{e(head)}</b>{span}</p>')
            if d["pages"]:
                col = L("Bing citations") if src == "bing" else L("Google impressions")
                h.append(f'<div class="card scroll"><table><tr><th>{L("Page")}</th><th class="n">{col}</th><th class="n">{L("Tracked answers citing it")}</th></tr>'
                         + "".join(f'<tr><td class="wrap">{e(p["url"])}</td><td class="n">{(p["citations"] if src == "bing" else p["impressions"]) or 0:,.0f}</td>'
                                   f'<td class="n">{p["tracked_answers"]:,}</td></tr>' for p in d["pages"][:10]) + "</table></div>")
            if src == "bing" and d.get("untracked"):
                h.append(f'<p class="note">{L("Searches Bing\'s AI ran before citing you that your questions do not cover yet:")}</p><div class="card scroll"><table>'
                         + "".join(f'<tr><td class="wrap">{e(q["query"])}</td><td class="n">{q["citations"] or 0:,.0f}</td><td><code>marmalade add-prompt {e(quoted(q["query"]))}</code></td></tr>'
                                   for q in d["untracked"][:6]) + "</table></div>")
    return "".join(h)


def _sec_plan(page):
    """The plan: a card for each action, with the instructions for your agent and the commands that move it on. A
    report under an agency's name is for its client, who runs nothing: there the cards carry no command and no price."""
    m, L, actions = page.m, page.L, page.actions
    again = _form(page, "/analyse", "", L("Update the plan"), L("Free. It works the plan out again from the stored answers."))
    if not actions:
        return f'<h2 id="plan">{L("The plan")}</h2><p class="note">{L("Nothing on the plan yet.")} {e(research.empty_reason(m["prompts"], m["brand"]))}</p>{again}'
    count = L.n(len(actions), "action")
    note = (L("{actions}, highest impact first. Open one for the instructions to hand to your agent.", actions=count) if page.brand else
            L("{actions}, highest impact first. Each card has the instructions to hand to your agent and the commands that move the work on. "
              "Marking an action shipped saves that day's numbers, and marmalade verify measures the change against them.", actions=count))
    return (f'<h2 id="plan">{L("The plan")}</h2><p class="note">{note}</p>{again}'
            + workbench.html(actions, L, page.letter_for, page.made, (page.live or {}).get("token"), terminal=not page.brand))


def _sec_footer(page):
    """Where the answers came from, what the period cost, who made the report, and the end of the page."""
    m, L = page.m, page.L
    brand, jev = page.brand, page.jev
    h = []
    said = []
    if through_treg(m):
        said.append(L('Every question goes to the engines through <a href="https://treg.to">Treg</a>, one key for every engine.'))
    if (m.get("jev") or {}).get("graded"):
        said.append(L("Answers are graded by {jev}.", jev=jev))
    if not brand:                                       # an agency's client sees the agency's report, not its call costs
        said.append(L("This period cost ${cost} in calls.", cost=f"{m['cost']:.2f}"))
    if not brand.get("whitelabel"):
        said.append(L('Made with <a href="{repo}">Marmalade</a>, the open source AI visibility tracker.', repo=REPO))
    if brand.get("contact"):
        said.append(f'<b>{e(brand["name"])}</b>: {e(brand["contact"])}')
    h.append('<footer>' + L.sp.join(said) + '</footer></main></body></html>')
    return "".join(h)


# The report from top to bottom, in groups: each group's key and its sections. The first group is the top of the page
# and stays open; each of the others folds under its name, and the bar at the top links to them all.
GROUPS = (
    ("top", (_sec_live, _sec_alerts, _sec_tiles, _sec_first)),
    ("changes", (_sec_changes, _sec_proof, _sec_trends)),
    ("rivals", (_sec_leaderboard, _sec_grid, _sec_openings, _sec_rivals, _sec_map, _sec_profile, _sec_picks)),
    ("breakdowns", (_sec_engines, _sec_countries, _sec_segments, _sec_topics, _sec_niche)),
    ("questions", (_sec_misses, _sec_questions, _sec_searches)),
    ("sources", (_sec_cited, _sec_own_pages, _sec_outreach, _sec_leaned_on)),
    ("site", (_sec_accuracy, _sec_site, _sec_unread, _sec_traffic, _sec_webmaster)),
    ("plan", (_sec_plan,)),
)
_H2 = re.compile(r'<h2 id="([^"]+)">(.*?)</h2>')


def _group_names(L):
    """Each group's name in the bar and above its sections, in the report's language."""
    return {"top": L("Summary"), "changes": L("Changes"), "rivals": L("Rivals"), "breakdowns": L("Breakdowns"), "questions": L("Questions"),
            "sources": L("Sources"), "site": L("Accuracy and site"), "plan": L("Plan")}


def _nav(groups, L):
    """The bar that stays at the top of the page while it scrolls: a link to each group, every section listed under
    "Contents", and a way back to the top. `groups` is [(key, name, [(section id, heading)])] in page order; the first
    is the top of the page."""
    here = lambda key: "#top" if key == "top" else f"#g-{key}"
    row = "".join(f'<a href="{here(key)}">{name}</a>' for key, name, _ in groups)
    index = "".join(f'<div><b><a href="{here(key)}">{name}</a></b>' + "".join(f'<a href="#{i}">{title}</a>' for i, title in heads) + "</div>"
                    for key, name, heads in groups)
    back = e(L("Back to top"))
    return (f'<nav class="toc" aria-label="{e(L("Sections"))}"><details class="toc-all"><summary>{L("Contents")}</summary><div class="toc-list">{index}</div></details>'
            f'<div class="toc-row">{row}</div><a class="toc-top" href="#top" aria-label="{back}" title="{back}">'
            '<svg viewBox="0 0 16 16" width="14" height="14" aria-hidden="true"><path d="M8 13V3M3.5 7.5 8 3l4.5 4.5" fill="none" stroke="currentColor" '
            'stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/></svg></a></nav>')


# Vanilla, inline, no network. A link to something inside a folded group opens the group first. The Contents list closes
# on a pick, on Escape and on a click elsewhere. The bar marks the group on screen, and the last one once the page is at
# its end (a short last group never reaches the top). Printing opens every group. Once the row of groups has scrolled
# sideways on a phone, its left edge fades, so a label cut in half does not read as a word.
NAV_JS = """<script>(function(){var d=document,nav=d.querySelector('.toc');if(!nav)return;var all=nav.querySelector('.toc-all'),row=nav.querySelector('.toc-row'),
links=[].slice.call(row.querySelectorAll('a')),groups=[].slice.call(d.querySelectorAll('[data-g]')),cur;
function open(id){var t=id&&d.getElementById(id),f=t&&t.closest('details.fold');if(f)f.open=true}
d.addEventListener('click',function(ev){var a=ev.target.closest&&ev.target.closest('a[href^="#"]');
if(a){open(a.getAttribute('href').slice(1));if(all.contains(a))all.open=false}else if(all.open&&!all.contains(ev.target))all.open=false});
d.addEventListener('keydown',function(ev){if(ev.key==='Escape'&&all.open){all.open=false;all.querySelector('summary').focus()}});
window.addEventListener('hashchange',function(){open(location.hash.slice(1))});open(location.hash.slice(1));
window.addEventListener('beforeprint',function(){groups.forEach(function(g){g.open=true})});
function spy(){var y=nav.getBoundingClientRect().bottom+24,now=links[0],root=d.documentElement;groups.forEach(function(g,i){if(g.getBoundingClientRect().top<=y)now=links[i+1]});
if(groups.length&&window.innerHeight+window.scrollY>=root.scrollHeight-2)now=links[links.length-1];
if(now===cur)return;if(cur)cur.removeAttribute('aria-current');cur=now;cur.setAttribute('aria-current','true');row.scrollLeft=Math.max(0,cur.offsetLeft-row.offsetLeft)}
row.addEventListener('scroll',function(){row.classList.toggle('cut',row.scrollLeft>2)},{passive:true});
window.addEventListener('scroll',spy,{passive:true});window.addEventListener('resize',spy);spy()})();</script>"""


def render(m, actions, site, demo=False, title="", lang="en", brand=None, letter_for=None, made=None, live=None):
    """The whole report as one HTML page -> str. `m` is metrics.compute (asked `with_picks`, or the page has no "What AI
    answers install"), `actions` is the plan, `site` is the site check (or None to leave that section out), `demo` adds
    a "Demo data" label, `title` is the line under the heading from `[report] title`, such as a client's name, and
    `lang` is the language of every label and sentence.
    `brand` is an agency's (workspace.brand_for): its logo or name takes Marmalade's place at the top, its colour the
    accent, its contact the footer, and the call cost leaves the footer; white-label drops the "Made with" line too.
    `letter_for` is a function that takes an action and returns {"subject", "body", "to"} or None, for the plan's
    email drafts. `made` is workbench.made(root), the briefs and drafts written so far, so a plan card marks them done.
    `live` is None for the file on disk. When `marmalade ui` serves the page it is {"token", "notice", "keep",
    "scan"}: the token its forms post back, what the last click did, whether that message stays on screen (a refusal,
    or a command to copy), and what a scan would ask and cost, (answers, dollars)."""
    page = _Page(m, actions, site, demo, title, lang, brand, letter_for, made, live)
    L, names = page.L, _group_names(page.L)
    nav, body = [], []
    for key, sections in GROUPS:
        text = "".join(section(page) for section in sections)
        heads = _H2.findall(text)
        if key == "top":
            nav.append((key, names[key], []))
        elif len(heads) == 1:                           # one section needs no name above its own heading, and nothing to fold
            nav.append((key, names[key], heads))
            text = f'<section class="solo" id="g-{key}" data-g>{text}</section>'
        elif heads:                                     # a group with nothing to show has no place in the bar
            nav.append((key, names[key], heads))
            text = (f'<details class="fold" id="g-{key}" data-g open><summary>{names[key]} <span class="note">{L.n(len(heads), "section")}</span></summary>'
                    f'{text}</details>')
        body.append(text)
    return _sec_head(page) + _nav(nav, L) + "".join(body) + NAV_JS + _sec_footer(page)


def as_written(text):
    """A question as drafted, all lower case ("which tool should i use") -> as a person writes it ("Which tool should I
    use"), for pages a client or a prospect reads. A question quoted inside a sentence gets its first letter raised too."""
    t = re.sub(r"(?<![\w.'-])i(?![\w-]|\.\w)", "I", text or "")
    t = re.sub(r'"([a-z])', lambda m_: '"' + m_.group(1).upper(), t)
    return t[:1].upper() + t[1:]


def through_treg(m):
    """Did any answer in this period come through Treg (not a coding agent on this machine, not a router of your own)?"""
    for s in m.get("engines") or []:
        try:
            spec = ENGINES[s["engine"]]
        except KeyError:
            continue
        if not spec.get("local") and not spec.get("router"):
            return True
    return False


def _accent(brand):
    return f":root{{--accent:{brand['colour']}}}" if brand.get("colour") else ""


def _brand_mark(brand):
    """The top of the page: the agency's logo or name when the report goes out under an agency, else Marmalade's."""
    if brand.get("logo"):
        return f'<div class="brand agency"><img src="{brand["logo"]}" alt="{e(brand.get("name") or "")}"></div>'
    if brand.get("name"):
        return f'<div class="brand agency">{e(brand["name"])}</div>'
    return f'<a class="brand" href="{REPO}">{LOGO}</a>'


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
    band = f" (plus or minus {metrics.band(me) * 100:.0f} points)" if metrics.band(me) else ""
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
    out += ["", "## By engine", "", "| Engine | How it is asked | Visibility | Citation share | Answers |", "| - | - | - | - | - |"]
    out += [f"| {engine(s['engine'])} | {LANES[_lane(s)]} | {pct(s['visibility'])} | {pct(s['citation'])} | {s['answers']} |" for s in sorted(m["engines"], key=lambda s: -s["visibility"])]
    lanes = re.sub(r"<[^>]+>", "", html.unescape(_lanes_note(m)))
    if lanes:
        out += ["", lanes]
    several = len(m.get("countries") or []) > 1
    if several:
        out += ["", "## By country", "", "| Country | Questions | Visibility | Citation share | Answers |", "| - | - | - | - | - |"]
        out += [f"| {s['country']} | {s['questions']} | {pct(s['visibility'])} | {pct(s['citation'])} | {s['answers']} |" for s in sorted(m["countries"], key=lambda s: (-s["visibility"], s["country"]))]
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
    out += [f"| {cell(p['prompt'])}{' (' + p['country'] + ')' if several and p.get('country') else ''} | {pct(p['visibility'])} | {cell((', '.join(r['brand'] + ' ' + pct(r['visibility']) for r in (p.get('named') or [])[:3]) or ('none you track' if p.get('also') else 'nobody')) + (' (also named: ' + ', '.join(p['also']) + ')' if p.get('also') else ''))} |" for p in m["prompts"][:10]]
    t = m.get("traffic") or {}
    pr = m.get("proof") or {}
    if pr.get("timeline"):
        out += ["", "## What your work changed", ""]
        for t_ in pr["timeline"]:
            moved = ("waiting for answers" if t_["after"] is None else
                     f"{(t_['before'] or 0) * 100:.0f}% before, {t_['after'] * 100:.0f}% since ({t_['answers_since']} answers)")
            out.append(f"- **{_md(t_['title'])}**, shipped {_date(t_['day'])}: visibility on its questions {moved}." + (f" Page: {t_['url']}" if t_.get("url") else ""))
            for key, word in (("quote_before", "Before"), ("quote_after", "Since")):
                q = t_.get(key)
                if q and q.get("quote"):
                    out.append(f"  - {word}, {ENGINES.get(q['engine'], {}).get('label', q['engine'])} on {_date(q['day'])}: \"{_md(q['quote'])}\"")
    changed = [d for d in pr.get("diffs") or [] if d["you"]][:8]
    if changed:
        out += ["", "## Answers that changed", "", "One answer can differ from the next by chance; the trend says whether a change holds.", ""]
        for d in changed:
            moves = ", ".join([f"+{x}" for x in d["added"]] + [f"-{x}" for x in d["dropped"]])
            out.append(f"- {ENGINES.get(d['engine'], {}).get('label', d['engine'])}, \"{_md(d['question'])}\" ({_date(d['previous'])} to {_date(d['day'])}): {_md(moves)}")
    if t.get("bot_hits") or t.get("referrals"):
        out += ["", "## AI on your site", "", f"From your server logs, {_date(t['from'])} to {_date(t['to'])}: {t['bot_hits']:,} requests from AI bots "
                f"({t['answer_fetches']:,} fetched live for someone's question) and {t['referrals']:,} visits from AI answers."
                + (f" {t['verified_hits']:,} of the bot requests came from the addresses the bots' companies publish." if t.get("verified_hits") else "")
                + (f" {t['fake_hits']:,} more used a bot's name from an address its company does not list: they are fake and left out." if t.get("fake_hits") else "")]
        nr = t.get("never_read") or {}
        if nr.get("unread"):
            out += ["", f"{nr['unread']:,} of the {nr['sitemap']:,} pages in your sitemap were not read by any AI bot in this period, such as "
                    + ", ".join(nr["pages"][:3]) + "."]
        out += [f"- {a['name']}: {a['visits']:,} visits" for a in t["assistants"][:6]]
    todo = [a for a in actions if a["status"] not in ("skipped", "stale")][:10]
    if todo:
        out += ["", "## The plan", ""] + [f"{i}. **{_md(a['title'])}** ({research.KIND_LABEL[a['kind']]}, {a['status'].replace('_', ' ')}). {_md(a['why'])}" for i, a in enumerate(todo, 1)]
    else:
        out += ["", "## The plan", "", "Nothing on the plan yet. " + research.empty_reason(m["prompts"], m["brand"])]
    graded_by = f" Answers are graded by {_jev((m.get('jev') or {}).get('model'))}." if (m.get("jev") or {}).get("graded") else ""
    via = "Every question goes to the engines through [Treg](https://treg.to)." if through_treg(m) else ""
    out += ["", f"{via}{graded_by} This period cost ${m['cost']:.2f} in calls. Made with Marmalade.".strip(), ""]
    return "\n".join(out)


def export_answers(conn, out_dir, days=30, today=None):
    """Every stored answer in the period as answers.csv: the full text, the brands named, the pages cited, the cost."""
    os.makedirs(out_dir, exist_ok=True)
    with config.private_file(os.path.join(out_dir, "answers.csv"), newline="") as f:
        w = csv.writer(f)
        w.writerow(["day", "engine", "question", "country", "topic", "repeat", "brands_named", "cited_urls", "cost_usd", "answer"])
        for a in metrics.window(conn, days, today):
            w.writerow([_csv(x) for x in (a["day"], a["engine"], a["prompt"], a["country"], a["topic"], a["rep"], "; ".join(a["brands"]), " ".join(a["urls"]), a["cost"] or 0, a["text"])])
    return ["answers.csv"]


def export_csv(m, actions, out_dir):
    """Write the report's tables as CSV files in `out_dir` -> the file names written."""
    os.makedirs(out_dir, exist_ok=True)
    def write(name, header, rows):
        with config.private_file(os.path.join(out_dir, name), newline="") as f:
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
