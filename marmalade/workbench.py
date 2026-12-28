"""The plan as a workbench: one card per action, with what to hand to an agent and the commands that move it on.

A card shows why the action is on the plan, its kind and status, the steps it goes through with the ones behind it
marked, the commands for the steps still ahead, and the instructions for an agent. Copy buttons put a command, the
instructions or a drafted email on the clipboard, and two rows of buttons narrow the list by kind and by status. The
plan is a list of cards, not a table, so an action reads the same on a phone as on a desk. `html` gives the markup with
its script; the page that shows it adds `CSS` to its styles once.

A step is marked done only on evidence: a brief or a draft when its file is in the project (`made`), shipped and
verified from the action's status. Without `made`, nothing is said to be done before the work ships.
"""
import html as html_
import shlex
from pathlib import Path

from . import build, research
from .i18n import EN

SHOWN = 40          # cards on the page; `marmalade plan` lists the rest

# Uses the report's tokens (report.CSS) and its .card, .chip, .note, .lbl and .hide. Buttons appear only when scripts
# run (the .js class), so a page read without them has no button that does nothing.
CSS = """
.wb{list-style:none;margin:0;padding:0;display:grid;gap:12px}.act{display:grid;gap:10px;min-width:0}.act.hide{display:none}
.act-h{display:flex;gap:10px;align-items:baseline}.act-n{flex:none;min-width:1.5em;color:var(--muted);font-size:13px;font-variant-numeric:tabular-nums}
.act h3{margin:0;font-size:15.5px;font-weight:650;letter-spacing:-.1px;line-height:1.4;overflow-wrap:anywhere}
.act-why{margin:0;color:var(--ink2);font-size:14px;overflow-wrap:anywhere}.act-meta{display:flex;flex-wrap:wrap;gap:8px 6px;align-items:center}
.act code{font:12.5px ui-monospace,SFMono-Regular,Menlo,Consolas,monospace}.act-id{color:var(--muted)}
.steps{list-style:none;margin:0 0 0 auto;padding:0;display:flex;flex-wrap:wrap;gap:6px 0;font-size:12.5px;color:var(--muted)}
.steps li{display:flex;align-items:center}.steps li::before{content:"";flex:none;width:9px;height:9px;border-radius:50%;border:1.5px solid var(--axis);margin-right:6px}
.steps li:not(:last-child)::after{content:"";width:18px;height:1.5px;background:var(--axis);margin:0 8px}
.steps .done{color:var(--ink2)}.steps .done::before{background:var(--ink2);border-color:var(--ink2)}.steps .done::after{background:var(--ink2)}
.steps .now{color:var(--ink);font-weight:600}.steps .now::before{border-color:var(--accent);box-shadow:0 0 0 3px color-mix(in srgb,var(--accent) 24%,transparent)}
.cmds{display:grid;grid-template-columns:auto minmax(0,auto) auto;justify-content:start;gap:6px 8px;align-items:center}
.cmds code{background:var(--chip);border-radius:6px;padding:4px 8px;overflow-wrap:anywhere;min-width:0}
.act .note{margin:0}.act details{margin:0}.act details[open]{flex-basis:100%}.act pre{overflow-wrap:anywhere}.act-do{display:flex;flex-wrap:wrap;gap:8px 12px;align-items:center}
.copy,.pick{font:inherit;font-size:12px;line-height:1.2;min-height:28px;padding:3px 10px;border-radius:8px;border:1px solid var(--muted);background:var(--surface);color:var(--ink2);cursor:pointer}
.copy{display:none;justify-self:start}.js .copy{display:inline-block}.copy:hover,.pick:hover{color:var(--ink);border-color:var(--ink2)}.copy.ok{color:var(--good);border-color:var(--good)}
.copy:focus-visible,.pick:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
.pick{border-radius:999px;background:var(--chip)}.pick[aria-pressed="true"]{background:var(--ink);border-color:var(--ink);color:var(--surface)}
.pick .num{margin-left:2px;font-weight:400;font-variant-numeric:tabular-nums}.picks{display:none;flex-wrap:wrap;gap:10px 18px;margin:0 0 8px}.js .picks{display:flex}
.count{font-size:12.5px;color:var(--muted);margin:0 0 8px;min-height:1.2em}.vh{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%);white-space:nowrap}
.act-set{display:flex;flex-wrap:wrap;gap:6px 8px;align-items:center;padding-top:10px;border-top:1px solid var(--grid)}
.act-set form{display:flex;flex-wrap:wrap;gap:6px;margin:0;align-items:center}.act-set .ship{flex:0 1 320px;flex-wrap:nowrap;min-width:0}
.act-set button{font:inherit;font-size:12px;min-height:28px;padding:3px 10px;border-radius:8px;border:1px solid var(--muted);background:var(--surface);color:var(--ink);cursor:pointer}
.act-set button:hover{border-color:var(--ink)}.act-set button:focus-visible,.act-set input:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
.act-set input{font:inherit;font-size:12.5px;min-height:28px;padding:3px 8px;border:1px solid var(--muted);border-radius:8px;background:var(--surface);color:var(--ink);flex:1 1 auto;min-width:0;width:100%}
@media (max-width:640px){.steps{margin-left:0;flex-basis:100%;gap:6px 14px}.steps li:not(:last-child)::after{display:none}.cmds{grid-template-columns:minmax(0,1fr) auto}.cmds .lbl{grid-column:1/-1}}
@media (pointer:coarse){.copy,.pick,.act-set button,.act-set input{min-height:40px;padding:6px 14px;font-size:13px}}
@media print{.copy,.picks,.count,.act-set{display:none!important}}
"""

# Vanilla, inline, no network. A copy button takes its text from the element named in data-from (after any
# data-copy), and says so for a moment. It asks the clipboard, then the older copy command; when the browser refuses
# both, the text is selected so Ctrl+C still works. A kind or status button shows only the cards of that kind or
# status; the count's wording comes from data-count. A link to a card that the buttons have hidden shows every card first.
JS = """<script>(function(){var d=document;d.documentElement.classList.add('js');var said=d.getElementById('plan-said');
function old(t){var a=d.createElement('textarea'),done=false;a.value=t;a.setAttribute('readonly','');a.style.cssText='position:fixed;top:0;left:0;opacity:0';
d.body.appendChild(a);a.select();try{done=d.execCommand('copy')}catch(x){}d.body.removeChild(a);return done?Promise.resolve():Promise.reject()}
function put(t){return navigator.clipboard&&window.isSecureContext?navigator.clipboard.writeText(t).catch(function(){return old(t)}):old(t)}
d.addEventListener('click',function(ev){var b=ev.target.closest&&ev.target.closest('.copy');if(!b)return;
var src=d.getElementById(b.getAttribute('data-from')),was=b.getAttribute('data-was')||b.textContent;b.setAttribute('data-was',was);
put((b.getAttribute('data-copy')||'')+(src?src.textContent:'')).then(function(){b.focus();b.textContent=b.getAttribute('data-done');b.classList.add('ok');said.textContent=b.getAttribute('data-done');
setTimeout(function(){b.textContent=was;b.classList.remove('ok');said.textContent=''},1600)},
function(){if(!src)return;var f=src.closest('details');if(f)f.open=true;var r=d.createRange();r.selectNodeContents(src);var s=getSelection();s.removeAllRanges();s.addRange(r)})});
var bar=d.getElementById('plan-picks');if(!bar)return;var cards=[].slice.call(d.querySelectorAll('.act')),count=d.getElementById('plan-count'),tmpl=bar.getAttribute('data-count');
function on(k){var b=bar.querySelector('.pick[data-k="'+k+'"][aria-pressed="true"]');return b?b.getAttribute('data-v'):''}
function apply(){var k=on('kind'),s=on('status'),shown=0;cards.forEach(function(c){var ok=(!k||c.getAttribute('data-kind')===k)&&(!s||c.getAttribute('data-status')===s);
c.classList.toggle('hide',!ok);if(ok)shown++});count.textContent=shown===cards.length?'':tmpl.replace('{shown}',shown).replace('{total}',cards.length)}
function pick(b){[].forEach.call(bar.querySelectorAll('.pick[data-k="'+b.getAttribute('data-k')+'"]'),function(x){x.setAttribute('aria-pressed',x===b?'true':'false')})}
function reveal(id){var c=id&&d.getElementById(id);if(c&&c.classList.contains('hide')){[].forEach.call(bar.querySelectorAll('.pick[data-v=""]'),pick);apply()}}
bar.addEventListener('click',function(ev){var b=ev.target.closest&&ev.target.closest('.pick');if(b){pick(b);apply()}});
d.addEventListener('click',function(ev){var a=ev.target.closest&&ev.target.closest('a[href^="#a-"]');if(a)reveal(a.getAttribute('href').slice(1))});
window.addEventListener('hashchange',function(){reveal(location.hash.slice(1))})})();</script>"""

e = html_.escape


def made(root):
    """The briefs and drafts written so far in a project folder -> {"brief": {ids}, "draft": {ids}}, so a card can say
    which of its steps are behind it."""
    stems = lambda folder, ext: {p.stem for p in (Path(root) / folder).glob("*" + ext)}
    return {"brief": stems(build.BRIEFS, ".json"), "draft": stems(build.DRAFTS, ".md")}


def is_page(a):
    """Is this action a page to write or fix for its questions? Those are the ones `brief` and `draft` work on."""
    return a["kind"] in ("write", "fix") and bool(a["prompts"])


def takes_address(a):
    """Does marking this action shipped take the address of a page? Only for a page still to be written. A page being
    fixed or corrected, a roundup or a thread is cited in answers already, and `verify` reads citations of the shipped
    page as the work's doing, so naming one would call the work proven on day one."""
    return a["kind"] == "write" and is_page(a) and not a["target"]


def status_label(status, L=EN):
    """An action's status in the report's language."""
    return {"open": L("open"), "doing": L("doing"), "pitched": L("pitched"), "shipped": L("shipped"), "worked": L("worked"),
            "no_change": L("no change"), "skipped": L("skipped"), "stale": L("stale")}.get(status, status)


def steps(a, L=EN, letter=False, made=None):
    """The steps an action goes through and how far it is -> [(label, "done" | "now" | "")]; [] for an action that
    was skipped or went stale, or that has one step only. A page is briefed, drafted, shipped and verified. Other work
    is shipped, after a draft when an email was drafted for it, and verified when it has questions to measure on.
    A brief or a draft is done when `made` holds its file; shipped and verified come from the status. With no `made`
    and a page under way, the marker sits on the draft and the brief is left unmarked."""
    status = a["status"]
    if status in ("skipped", "stale"):
        return []
    shipped = status in ("shipped", "worked", "no_change")
    filed = lambda step: shipped or (made is not None and a["id"] in made[step])
    track = [(L("Brief"), filed("brief")), (L("Draft"), filed("draft"))] if is_page(a) else [(L("Draft"), True)] if letter else []
    track.append((L("Shipped"), shipped))
    if a["prompts"]:
        track.append((L("Verified"), status in ("worked", "no_change")))
    if len(track) < 2:
        return []
    now = next((i for i, (_, done) in enumerate(track) if not done), None)
    if now == 0 and made is None and is_page(a) and status in ("doing", "pitched"):
        now = 1
    return [(name, "done" if done else "now" if i == now else "") for i, (name, done) in enumerate(track)]


def commands(a, L=EN, made=None):
    """What is left to run for an action -> [(label, command)], empty when nothing is. A page keeps the command of
    every step not known to be done, since each works whatever the status says; other work has the one that marks it
    live; shipped work with questions waits for `verify`."""
    status, i = a["status"], shlex.quote(a["id"])
    if status == "shipped":
        return [(L("Next"), "marmalade verify")] if a["prompts"] else []
    if status not in ("open", "doing", "pitched"):
        return []
    filed = lambda step: made is not None and a["id"] in made[step]
    page = [(L("Brief"), f"marmalade brief {i}", "brief"), (L("Draft"), f"marmalade draft {i}", "draft")] if is_page(a) else []
    return ([(label, command) for label, command, step in page if not filed(step)]
            + [(L("When it is live"), f"marmalade action {i} --status shipped" + (" --url URL" if takes_address(a) else ""))])


def draft_note(L=EN):
    """What `marmalade draft` costs, the free way first."""
    return L("Add --engine with a coding agent on this machine ({agents}) and it is written on your own subscription. "
             "Without it, one Claude call through Treg, about {cost}, and it asks before the call.",
             agents=", ".join(w for w in build.WRITERS if w != "claude"), cost=f"${build.DRAFT_EST:.2f}")


def _copy(L, label, from_id, text=""):
    """A copy button for the element `from_id`, which also describes it to a screen reader; `text` goes before it."""
    return (f'<button type="button" class="copy" data-from="{from_id}" aria-describedby="{from_id}" data-done="{e(L("Copied"))}"'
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


def _set(a, L, token):
    """In the app: buttons that set this action's status. A new page has a box for its address beside "shipped", in
    a form of its own so Enter there marks it shipped and nothing else. Shipped work has no buttons: marking it again
    would save a new baseline over the one `verify` measures against, so undoing it is left to the terminal."""
    if a["status"] not in ("open", "doing", "pitched"):
        return ""
    hidden = f'<input type="hidden" name="token" value="{e(token)}"><input type="hidden" name="id" value="{e(a["id"])}">'
    button = lambda s, text: f'<button type="submit" name="status" value="{s}">{e(text)}</button>'
    others = [s for s in ("doing", "pitched", "open") if s != a["status"] and (s != "pitched" or a["kind"] in ("listing", "thread"))]
    label, where = L("Set status"), e(L("Address of the live page"))
    box = f'<input type="url" name="url" placeholder="https://" aria-label="{where}" title="{where}">' if takes_address(a) else ""
    return (f'<div class="act-set" role="group" aria-label="{e(label)}"><span class="lbl">{label}</span><form method="post" action="/action">{hidden}'
            + "".join(button(s, status_label(s, L)) for s in others) + button("skipped", L("skipped, off the plan")) + "</form>"
            f'<form class="ship" method="post" action="/action">{hidden}{box}{button("shipped", status_label("shipped", L))}</form></div>')


def track(a, L, letter, made):
    """The steps of an action as a list with the current one marked, or "" when there are none."""
    items = "".join(f'<li{" class=" + chr(34) + state + chr(34) if state else ""}{" aria-current=" + chr(34) + "step" + chr(34) if state == "now" else ""}>{name}</li>'
                    for name, state in steps(a, L, letter, made))
    return f'<ol class="steps" aria-label="{e(L("Where it stands"))}">{items}</ol>' if items else ""


def _card(n, a, L, letter, made, token, terminal):
    """One action as a card."""
    out = [f'<li class="card act" id="a-{e(a["id"])}" data-kind="{e(a["kind"])}" data-status="{e(a["status"])}">'
           f'<div class="act-h"><span class="act-n">{n}</span><h3>{e(a["title"])}</h3></div><p class="act-why">{e(a["why"])}</p>'
           f'<div class="act-meta"><span class="chip">{e(L(research.KIND_LABEL[a["kind"]]))}</span>'
           f'<span class="chip{" good" if a["status"] == "worked" else ""}">{e(status_label(a["status"], L))}</span><code class="act-id">{e(a["id"])}</code>'
           + track(a, L, bool(letter), made) + "</div>", _shipped(a, L)]
    rows = commands(a, L, made) if terminal else []
    if rows:
        out.append('<div class="cmds">' + "".join(f'<span class="lbl">{label}</span><code id="plan-c{n}-{k}">{e(command)}</code>{_copy(L, L("Copy"), f"plan-c{n}-{k}")}'
                                                  for k, (label, command) in enumerate(rows)) + "</div>")
    out.append(f'<div class="act-do">{_copy(L, L("Copy instructions"), f"plan-i{n}")}' + (_copy(L, L("Copy email"), f"plan-l{n}", _head(letter, L)) if letter else "")
               + f'<details><summary>{L("Instructions for your agent")}</summary><pre id="plan-i{n}">{e(a["handoff"])}</pre></details>')
    if letter:
        out.append(f'<details><summary>{L("Draft email")}</summary><p class="note">{e(_head(letter, L).strip()).replace(chr(10), "<br>")}</p>'
                   f'<pre id="plan-l{n}">{e(letter["body"])}</pre></details>')
    return "".join(out) + "</div>" + (_set(a, L, token) if token else "") + "</li>"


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
                    + "".join(f'<button type="button" class="pick" aria-pressed="false" data-k="{key}" data-v="{e(v)}">{e(label(v))} '
                              f'<span class="num">{sum(1 for a in actions if a[key] == v)}</span></button>' for v in values) + "</div>")
    if not rows:
        return ""
    return (f'<div class="picks" id="plan-picks" data-count="{e(L("Showing {shown} of {total} actions"))}">' + "".join(rows) + "</div>"
            '<p class="count" id="plan-count" aria-live="polite"></p>')


def html(actions, L=EN, letter_for=None, made=None, token=None, terminal=True):
    """The plan's cards under their filters -> HTML, or "" with no actions. `letter_for` is a function that takes an
    action and returns a drafted email as {"subject", "body", "to"}, or None; a card with one offers it to copy.
    `made` is what `made(root)` found, so a brief or a draft that exists is marked done. `token` is set when
    `marmalade ui` serves the page: each card then has buttons that post its new status back, and the page says what
    a draft costs in its own box. `terminal` false leaves out the commands and that cost, for a report an agency hands
    to its client."""
    shown = actions[:SHOWN]
    if not shown:
        return ""
    cards = "".join(_card(n, a, L, letter_for(a) if letter_for else None, made, token, terminal) for n, a in enumerate(shown, 1))
    drafts = terminal and not token and any(command.startswith("marmalade draft ") for a in shown for _, command in commands(a, L, made))
    cost = f'<p class="note"><code>marmalade draft</code> {e(draft_note(L))}</p>' if drafts else ""
    more = (f'<p class="note" style="margin-top:10px">{L("And {n} more. <code>marmalade plan</code> lists every action.", n=len(actions) - SHOWN)}</p>'
            if terminal and len(actions) > SHOWN else "")
    return f'{cost}{_picks(shown, L)}<ol class="wb">{cards}</ol>{more}<span class="vh" id="plan-said" aria-live="polite"></span>{JS}'
