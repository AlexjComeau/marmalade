"""The plan as a workbench: one card per action, with what to hand to an agent and the command for its next step.

A card shows why the action is on the plan, its kind and status, where it stands on the way from brief to verified,
the command that moves it on, and the instructions for an agent. Copy buttons put a command, the instructions or a
drafted email on the clipboard, and two rows of buttons narrow the list by kind and by status. The plan is a list of
cards, not a table, so an action reads the same on a phone as on a desk. `html` gives the markup with its script; the
page that shows it adds `CSS` to its styles once.
"""
import html as html_
import shlex

from . import build, research
from .i18n import EN

SHOWN = 40          # cards on the page; `marmalade plan` lists the rest

# Uses the report's tokens (report.CSS) and its .card, .chip, .note, .lbl and .hide. Buttons appear only when scripts
# run (the .js class), so a page read without them has no button that does nothing.
CSS = """
.wb{list-style:none;margin:0;padding:0;display:grid;gap:12px}.act{display:grid;gap:10px;min-width:0}
.act-h{display:flex;gap:10px;align-items:baseline}.act-n{flex:none;min-width:1.5em;color:var(--muted);font-size:13px;font-variant-numeric:tabular-nums}
.act h3{margin:0;font-size:15.5px;font-weight:650;letter-spacing:-.1px;line-height:1.4;overflow-wrap:anywhere}
.act-why{margin:0;color:var(--ink2);font-size:14px;overflow-wrap:anywhere}.act-meta{display:flex;flex-wrap:wrap;gap:8px 6px;align-items:center}
.act code{font:12.5px ui-monospace,SFMono-Regular,Menlo,Consolas,monospace}.act-id{color:var(--muted)}
.steps{list-style:none;margin:0 0 0 auto;padding:0;display:flex;flex-wrap:wrap;gap:6px 0;font-size:12.5px;color:var(--muted)}
.steps li{display:flex;align-items:center}.steps li::before{content:"";flex:none;width:9px;height:9px;border-radius:50%;border:1.5px solid var(--axis);margin-right:6px}
.steps li:not(:last-child)::after{content:"";width:18px;height:1.5px;background:var(--axis);margin:0 8px}
.steps .done{color:var(--ink2)}.steps .done::before{background:var(--ink2);border-color:var(--ink2)}.steps .done::after{background:var(--ink2)}
.steps .now{color:var(--ink);font-weight:600}.steps .now::before{border-color:var(--accent);box-shadow:0 0 0 3px color-mix(in srgb,var(--accent) 24%,transparent)}
.cmd{display:flex;flex-wrap:wrap;gap:6px 8px;align-items:center}.cmd code{background:var(--chip);border-radius:6px;padding:4px 8px;overflow-wrap:anywhere;min-width:0}
.act .note{margin:0}.act details{margin:0}.act details[open]{flex-basis:100%}.act pre{overflow-wrap:anywhere}.act-do{display:flex;flex-wrap:wrap;gap:8px 12px;align-items:center}
.copy,.pick{font:inherit;font-size:12px;line-height:1.2;min-height:28px;padding:3px 10px;border-radius:8px;border:1px solid var(--axis);background:var(--surface);color:var(--ink2);cursor:pointer}
.copy{display:none}.js .copy{display:inline-block}.copy:hover,.pick:hover{color:var(--ink);border-color:var(--ink2)}.copy.ok{color:var(--good);border-color:var(--good)}
.copy:focus-visible,.pick:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
.pick{border-radius:999px;border-color:var(--grid);background:var(--chip)}.pick[aria-pressed="true"]{background:var(--ink);border-color:var(--ink);color:var(--surface)}
.pick .num{margin-left:5px;opacity:.7;font-variant-numeric:tabular-nums}.picks{display:none;flex-wrap:wrap;gap:10px 18px;margin:0 0 8px}.js .picks{display:flex}
.count{font-size:12.5px;color:var(--muted);margin:0 0 8px;min-height:1.2em}.vh{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%);white-space:nowrap}
@media (max-width:640px){.steps{margin-left:0;flex-basis:100%;gap:6px 14px}.steps li:not(:last-child)::after{display:none}}
@media (pointer:coarse){.copy,.pick{min-height:40px;padding:6px 14px;font-size:13px}}
@media print{.copy,.picks,.count{display:none!important}}
"""

# Vanilla, inline, no network. A copy button takes its text from the element named in data-from (after any
# data-copy), and says so for a moment. It asks the clipboard, then the older copy command; when the browser refuses
# both, the text is selected so Ctrl+C still works.
# A kind or status button shows only the cards of that kind or status; the count's wording comes from data-count.
JS = """<script>(function(){var d=document;d.documentElement.classList.add('js');var said=d.getElementById('plan-said');
function old(t){var a=d.createElement('textarea'),done=false;a.value=t;a.setAttribute('readonly','');a.style.cssText='position:fixed;top:0;left:0;opacity:0';
d.body.appendChild(a);a.select();try{done=d.execCommand('copy')}catch(x){}d.body.removeChild(a);return done?Promise.resolve():Promise.reject()}
function put(t){return navigator.clipboard&&window.isSecureContext?navigator.clipboard.writeText(t).catch(function(){return old(t)}):old(t)}
d.addEventListener('click',function(ev){var b=ev.target.closest&&ev.target.closest('.copy');if(!b)return;
var src=d.getElementById(b.getAttribute('data-from')),was=b.getAttribute('data-was')||b.textContent;b.setAttribute('data-was',was);
put((b.getAttribute('data-copy')||'')+(src?src.textContent:'')).then(function(){b.textContent=b.getAttribute('data-done');b.classList.add('ok');said.textContent=b.getAttribute('data-done');
setTimeout(function(){b.textContent=was;b.classList.remove('ok');said.textContent=''},1600)},
function(){if(!src)return;var f=src.closest('details');if(f)f.open=true;var r=d.createRange();r.selectNodeContents(src);var s=getSelection();s.removeAllRanges();s.addRange(r)})});
var bar=d.getElementById('plan-picks');if(!bar)return;var cards=[].slice.call(d.querySelectorAll('.act')),count=d.getElementById('plan-count'),tmpl=bar.getAttribute('data-count');
function on(k){var b=bar.querySelector('.pick[data-k="'+k+'"][aria-pressed="true"]');return b?b.getAttribute('data-v'):''}
function apply(){var k=on('kind'),s=on('status'),shown=0;cards.forEach(function(c){var ok=(!k||c.getAttribute('data-kind')===k)&&(!s||c.getAttribute('data-status')===s);
c.classList.toggle('hide',!ok);if(ok)shown++});count.textContent=shown===cards.length?'':tmpl.replace('{shown}',shown).replace('{total}',cards.length)}
bar.addEventListener('click',function(ev){var b=ev.target.closest&&ev.target.closest('.pick');if(!b)return;
[].forEach.call(bar.querySelectorAll('.pick[data-k="'+b.getAttribute('data-k')+'"]'),function(x){x.setAttribute('aria-pressed',x===b?'true':'false')});apply()})})();</script>"""

e = html_.escape


def is_page(a):
    """Is this action a page to write or fix for its questions? Those are the ones `brief` and `draft` work on."""
    return a["kind"] in ("write", "fix") and bool(a["prompts"])


def status_label(status, L=EN):
    """An action's status in the report's language."""
    return {"open": L("open"), "doing": L("doing"), "pitched": L("pitched"), "shipped": L("shipped"), "worked": L("worked"),
            "no_change": L("no change"), "skipped": L("skipped"), "stale": L("stale")}.get(status, status)


def steps(a, drafted=False, L=EN):
    """The steps an action goes through and how far it is -> [(label, "done" | "now" | "")], or [] for an action that
    was skipped or went stale. A page is briefed, drafted, shipped and verified; other work has a draft step only when
    an email was drafted for it. How far comes from the status alone: open is at the first step, doing or pitched at
    the second, shipped waits for `marmalade verify`, and worked or no_change has been verified."""
    names = [L("Brief")] + ([L("Draft")] if drafted or is_page(a) else []) + [L("Shipped"), L("Verified")]
    at = {"open": 0, "doing": 1, "pitched": 1, "shipped": len(names) - 1, "worked": len(names), "no_change": len(names)}.get(a["status"])
    if at is None:
        return []
    return [(name, "done" if i < at else "now" if i == at else "") for i, name in enumerate(names)]


def commands(a, L=EN):
    """What to run next for an action -> [(label, command, note)], empty when nothing is left to run. An open page
    starts with its brief; a page under way gets its draft, and the command to mark it live; other work goes straight
    to that command; shipped work waits for `verify`. Only the draft can spend, so only it carries a note."""
    status, i = a["status"], shlex.quote(a["id"])
    if status == "shipped":
        return [(L("Next"), "marmalade verify", "")]
    if status not in ("open", "doing", "pitched"):
        return []
    live = (L("When it is live"), f"marmalade action {i} --status shipped --url {shlex.quote(a['target']) if a['target'] else 'URL'}", "")
    if not is_page(a):
        return [live]
    if status == "open":
        return [(L("Next"), f"marmalade brief {i}", "")]
    agents = ", ".join(w for w in build.WRITERS if w != "claude")
    return [(L("Next"), f"marmalade draft {i}", L("Add --engine with a coding agent on this machine ({agents}) and it is written on your own plan. "
                                                  "Without it, one Claude call through Treg, about {cost}, and it asks before the call.",
                                                  agents=agents, cost=f"${build.DRAFT_EST:.2f}")), live]


def _copy(L, label, from_id, text=""):
    """A copy button for the element `from_id`, with `text` put before it."""
    return (f'<button type="button" class="copy" data-from="{from_id}" data-done="{e(L("Copied"))}"'
            + (f' data-copy="{e(text)}"' if text else "") + f'>{label}</button>')


def _link(url):
    """The shipped page as a link when it is a web address. Anything else stays plain text, so an address that is
    really a script ("javascript:...") is never something to click."""
    if not url.lower().startswith(("http://", "https://")):
        return e(url)
    return f'<a href="{e(url)}" rel="noopener noreferrer">{e(research._short(url))}</a>'


def _shipped(a, L):
    """The line under a shipped action: the day it went live, the page, and the baseline saved then."""
    b = a.get("baseline")
    if not isinstance(b, dict) or not b.get("day"):
        return ""
    said = [L("Shipped {day}", day=e(L.date(b["day"])))]
    if b.get("url"):
        said.append(_link(b["url"]))
    if b.get("visibility") is not None and b.get("answers"):
        said.append(L("baseline: named in {share} of {answers}", share=f'{b["visibility"] * 100:.0f}%', answers=L.n(b["answers"], "answer")))
    return f'<p class="note">{" · ".join(said)}</p>'


def _card(n, a, L, letter):
    """One action as a card."""
    track = "".join(f'<li{" class=" + chr(34) + state + chr(34) if state else ""}{" aria-current=" + chr(34) + "step" + chr(34) if state == "now" else ""}>{name}</li>'
                    for name, state in steps(a, bool(letter), L))
    out = [f'<li class="card act" id="a-{e(a["id"])}" data-kind="{e(a["kind"])}" data-status="{e(a["status"])}">'
           f'<div class="act-h"><span class="act-n">{n}</span><h3>{e(a["title"])}</h3></div><p class="act-why">{e(a["why"])}</p>'
           f'<div class="act-meta"><span class="chip">{e(L(research.KIND_LABEL[a["kind"]]))}</span>'
           f'<span class="chip{" good" if a["status"] == "worked" else ""}">{e(status_label(a["status"], L))}</span><code class="act-id">{e(a["id"])}</code>'
           + (f'<ol class="steps" aria-label="{e(L("Where it stands"))}">{track}</ol>' if track else "") + "</div>", _shipped(a, L)]
    for k, (label, command, note) in enumerate(commands(a, L)):
        out.append(f'<div class="cmd"><span class="lbl">{label}</span><code id="plan-c{n}-{k}">{e(command)}</code>{_copy(L, L("Copy command"), f"plan-c{n}-{k}")}</div>'
                   + (f'<p class="note">{e(note)}</p>' if note else ""))
    out.append(f'<div class="act-do">{_copy(L, L("Copy instructions"), f"plan-i{n}")}' + (_copy(L, L("Copy email"), f"plan-l{n}", _head(letter, L)) if letter else "")
               + f'<details><summary>{L("Instructions for your agent")}</summary><pre id="plan-i{n}">{e(a["handoff"])}</pre></details>')
    if letter:
        out.append(f'<details><summary>{L("Draft email")}</summary><p class="note">{e(_head(letter, L).strip()).replace(chr(10), "<br>")}</p>'
                   f'<pre id="plan-l{n}">{e(letter["body"])}</pre></details>')
    return "".join(out) + "</div></li>"


def _head(letter, L):
    """The lines above a drafted email's body: who it is to, when that is known, and its subject."""
    to = f'{L("To")}: {letter["to"]}\n' if letter.get("to") else ""
    return f'{to}{L("Subject")}: {letter["subject"]}\n\n'


def _picks(actions, L):
    """The buttons above the cards: one row for kind, one for status, each shown when the plan has two or more."""
    rows = []
    for key, name, order, label in (("kind", L("Kind"), research.KINDS, lambda v: L(research.KIND_LABEL[v])),
                                    ("status", L("Status"), research.STATUSES, lambda v: status_label(v, L))):
        values = [v for v in order if any(a[key] == v for a in actions)]
        if len(values) < 2:
            continue
        rows.append(f'<div class="grp" role="group" aria-label="{e(name)}"><span class="lbl">{name}</span>'
                    f'<button type="button" class="pick" aria-pressed="true" data-k="{key}" data-v="">{L("All")}</button>'
                    + "".join(f'<button type="button" class="pick" aria-pressed="false" data-k="{key}" data-v="{e(v)}">{e(label(v))}'
                              f'<span class="num">{sum(1 for a in actions if a[key] == v)}</span></button>' for v in values) + "</div>")
    if not rows:
        return ""
    return (f'<div class="picks" id="plan-picks" data-count="{e(L("Showing {shown} of {total} actions"))}">' + "".join(rows) + "</div>"
            '<p class="count" id="plan-count" aria-live="polite"></p>')


def html(actions, L=EN, letter_for=None):
    """The plan's cards under their filters -> HTML, or "" with no actions. `letter_for` is a function that takes an
    action and returns a drafted email as {"subject", "body", "to"}, or None; a card with one offers it to copy."""
    shown = actions[:SHOWN]
    if not shown:
        return ""
    cards = "".join(_card(n, a, L, letter_for(a) if letter_for else None) for n, a in enumerate(shown, 1))
    more = (f'<p class="note" style="margin-top:10px">{L("And {n} more. <code>marmalade plan</code> lists every action.", n=len(actions) - SHOWN)}</p>'
            if len(actions) > SHOWN else "")
    return f'{_picks(shown, L)}<ol class="wb">{cards}</ol>{more}<span class="vh" id="plan-said" aria-live="polite"></span>{JS}'
