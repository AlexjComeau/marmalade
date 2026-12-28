"""The site check, the report card and the plan drawn inside a chat app, with the MCP Apps extension (spec 2026-01-26,
github.com/modelcontextprotocol/ext-apps).

One static page, `ui://marmalade/view`, holds the report's colours and a small hand-written bridge to the chat app. Each of
three tools sends, beside the reply a model reads, a body fragment rendered here for the page to show. All of it is only
for a client that said in `initialize` that it draws such pages: for every other client the server answers as it did.

A fragment holds no script and no event handler, and every string from outside is escaped. It is a summary sized for a chat
message: it cuts rows, says how many more there are, and folds the rest under `<details>`. Every call a button makes is
written here as JSON on the button, so the page sends what it was given and builds no arguments of its own."""
import json
import re
from pathlib import Path
from types import SimpleNamespace

from . import __version__, auditpage, benchmark, config, ready, report, research, services, workbench
from .auditpage import e
from .i18n import Lang

EXTENSION = "io.modelcontextprotocol/ui"
MIME = "text/html;profile=mcp-app"
PROTOCOL = "2026-01-26"                     # the version of the extension, which the page sends in ui/initialize
URI = "ui://marmalade/view"
META = "marmalade/view"                     # the key in a result's _meta that carries the fragment: a model never reads _meta
KINDS = {"run_site_check": "site-check", "get_report": "report", "read_actions": "plan"}
MOST = 60_000                               # characters of one fragment
# Rows of each list a view shows. With what is folded, they keep a view at about 700 pixels when 720 wide and 900 at 375.
ROWS = {"fixes": 3, "pages": 5, "brands": 5, "moves": 3, "alerts": 3, "steps": 3, "cards": 5}

# Every message between the page and the chat app, by the name the page's script calls it.
MESSAGES = {"initialize": "ui/initialize", "initialized": "ui/notifications/initialized", "toolInput": "ui/notifications/tool-input",
            "toolResult": "ui/notifications/tool-result", "toolCancelled": "ui/notifications/tool-cancelled",
            "contextChanged": "ui/notifications/host-context-changed", "teardown": "ui/resource-teardown", "ping": "ping",
            "sizeChanged": "ui/notifications/size-changed", "callTool": "tools/call", "openLink": "ui/open-link",
            "updateContext": "ui/update-model-context"}

_apps = False           # does the one client this process serves draw our page? Set by each `initialize`.
_seen = None            # the numbers `get_report` worked out, kept for the view of the same call


def hello(params):
    """Remember from the params of `initialize` whether the client draws pages of our MIME type."""
    global _apps
    caps = params.get("capabilities") if isinstance(params, dict) else None
    extensions = caps.get("extensions") if isinstance(caps, dict) else None
    ui = extensions.get(EXTENSION) if isinstance(extensions, dict) else None
    types = ui.get("mimeTypes") if isinstance(ui, dict) else None
    _apps = isinstance(types, list) and MIME in types


def seen(written):
    """`services.write_report`'s (path, numbers), passed through: the report view is drawn from the numbers the reply was
    made from, not from a second count."""
    global _seen
    _seen = written[1] if _apps else None
    return written


def listed(reply):
    """A `tools/list` reply, with the three tools pointing at the page when the client draws it."""
    if _apps:
        for tool in reply["result"]["tools"]:
            if tool["name"] in KINDS:
                tool["_meta"] = {"ui": {"resourceUri": URI}}
    return reply


def listing():
    """What `resources/list` adds: the page, for a client that draws it."""
    return [{"uri": URI, "name": "Views", "mimeType": MIME, "description": "The page a chat app draws for the site check, the report and the plan."}] if _apps else []


def read():
    """The `resources/read` result for the page. It answers any client: an app may fetch it before any call."""
    return {"contents": [{"uri": URI, "mimeType": MIME, "text": TEMPLATE, "_meta": {"ui": {"prefersBorder": True}}}]}


def attach(result, name, args, root, most):
    """A tool's result with `structuredContent`, the data of its JSON block, and the fragment in `_meta`. `content` is
    left as it is, and a result that would pass `most` characters goes without. Text from outside keeps its warning: it is
    the first key. A view never turns a working tool into a failed one: with no fragment the page says the result is in
    the conversation."""
    global _seen
    numbers, _seen = _seen, None
    if not _apps or name not in KINDS or result.get("isError"):
        return result
    from . import mcp
    blocks = result["content"]
    try:
        data = json.loads(blocks[len(blocks) // 2]["text"])
    except ValueError:
        return result
    size = lambda x: len(json.dumps(x, ensure_ascii=False, separators=(",", ":")))
    cut_off = "how_to_get_less" in data           # a note that the reply was too long: our words, and there is nothing to draw
    warned = {"note": mcp.RESOURCE_NOTE, **data} if name in mcp.OUTSIDE and not cut_off else data
    made = {**result, "structuredContent": warned}
    if size(made) > most:
        return result
    if cut_off:
        return made
    try:
        fragment = _fragment(KINDS[name], data, args, root, numbers)
    except (Exception, SystemExit):
        return made
    full = {**made, "_meta": {META: {"kind": KINDS[name], "html": fragment}}}
    return full if size(full) <= most else made


def _fragment(kind, data, args, root, numbers):
    """The fragment for one result, reading from the project what the reply does not hold, and changing nothing in it."""
    from . import mcp
    client = args.get("client") if mcp.agency_root(root) else None
    if mcp.agency_root(root):
        root = mcp._client_folder(root, client)
    project = (Path(root) / config.CONFIG).exists()
    with config.reading():
        cfg = config.load(root) if project else SimpleNamespace(brand=SimpleNamespace(domain="", name=""))
        if kind == "site-check":
            return site_check(data, mcp._site_of(args, cfg, "audit")[0])
        L = Lang(cfg.report_language)
        if kind == "report":
            return report_card(data, numbers, L)
        ids = [a["id"] for a in data["actions"][:ROWS["cards"]]]
        conn = config.db(root)
        try:
            rows = config.rows(conn, f"select * from actions where id in ({','.join('?' * len(ids))})", ids) if ids else []
        finally:
            conn.close()
        return plan(data, {r["id"]: r for r in rows}, workbench.made(root), L, client, bool(args.get("status") or args.get("kind")))


def _cut(text, most):
    """`text` on one line, held to `most` characters."""
    text = " ".join(str(text or "").split())
    return text if len(text) <= most else text[:most - 3].rstrip() + "..."


def _held(build, L):
    """`build(share)` under MOST characters: with its strings held shorter when it must, and at the last, one line."""
    for share in (1.0, 0.4, 0.1):
        out = build(share)
        if len(out) < MOST:
            return out
    return f'<section><p>{L("The full result is in the conversation.")}</p></section>'


def _rest(total, shown, L):
    """The row under a cut list: how many more there are."""
    return f'<p class="note">{e(L("{n} others", n=total - shown))}</p>' if total > shown else ""


def site_check(data, site):
    """`run_site_check`'s data -> the score, where it sits and the fixes to do first, with every check folded under them.
    In English, as the audit's own page is."""
    res = {k: (v["ok"], v["detail"]) for k, v in data.items() if isinstance(v, dict) and set(v) == {"ok", "detail"}}
    return _held(lambda share: _site_check(data, str(site), res, share), Lang("en"))


def _site_check(data, site, res, share):
    wide = lambda text, most: _cut(text, max(20, int(most * share)))
    name = wide(site, 120)
    address = f'<a href="https://{e(name)}">{e(name)}</a>' if name == site else e(name)                        # a cut name is no address
    out = [f'<section lang="en"><h1>{e(services.audit_heading(name))}</h1>', f'<p class="sub">{address}</p>']
    score, fixes, common = data.get("readiness"), [], ""
    if not score:
        why = "; ".join(sorted({d.removeprefix("could not check: ") for _, d in res.values()}))
        out.append(f"<p>{e(wide('The site could not be checked: ' + why, 400))}</p>")
    else:
        out.append(f'<p class="score">{score["score"]} <small>of 100, AI-readiness</small></p>')
        closing = services.audit_closing(site, res)
        out += [f"<p><strong>{e(wide(x, 300))}</strong></p>" for x in closing if x.startswith("The score is held")]
        if said := benchmark.place(benchmark.score_of(res), score["score"]):
            out.append(f"<p>{e(said)}</p>")
        common = benchmark.common(res)
        fixes = sorted((k for k, (ok, _) in res.items() if ok is False),
                       key=lambda k: (k != score["capped_by"], -ready.CHECKS.get(k, (None, None, 0))[2]))
        out.append(f"<p>{e(closing[0])}</p>")
        if fixes:
            out.append('<h2>Fix these first</h2><ol class="pages">')
            for key in fixes[:ROWS["fixes"]]:
                command = score["fix"].get(key, "")
                out.append(f"<li><b>{e(ready.title(key) or ready.LABELS.get(key, key))}</b><span class=\"why one\">{e(wide(res[key][1], 200))}</span>"
                           + (f'<code class="cmd">{e(command)}</code>' if command and len(command) <= 200 * share else "") + "</li>")
            out.append("</ol>")
    out.append(f"<details><summary>All {len(res)} checks</summary>" + (f"<p>{e(common)}</p>" if common else ""))
    for title, rows in services.audit_groups(res):
        out.append(f'<h2>{e(title)}</h2><ul class="checks">')
        passed = [services.AUDIT_LABELS.get(key, key) for key, ok, _ in rows if ok]
        for key, ok, detail in rows:
            if ok:
                continue
            why = f'<span class="why">{e(wide(detail, 160))}</span>'
            out.append(f"<li>{auditpage._chip('not checked' if ok is None else 'FIX')}<div>{e(services.AUDIT_LABELS.get(key, key))}{why}</div></li>")
        if passed:                                                  # the passes of a group share one line
            out.append(f"<li>{auditpage._chip('pass')}<div>{e(', '.join(passed))}</div></li>")
        out.append("</ul>")
    for key, words in (("dead_pages", "Cited by AI and now gone"), ("noindex_pages", "Cited by AI and marked noindex"),
                       ("canonical_pages", "Cited by AI, canonical names another page")):
        found = data.get(key) or []
        if found:
            out.append(f'<h2>{words}</h2><ul class="pages">' + "".join(f'<li>{e(wide(p["url"], 160))}</li>' for p in found[:ROWS["pages"]]) + "</ul>"
                       + _rest(len(found), ROWS["pages"], Lang("en")))
    out.append(_pages_read(data.get("pages_read"), wide))
    out.append("</details>")
    if data.get("saved") is False:
        out.append(f'<p class="note">{e(data["saved_note"])}</p>')
    return "".join(out) + "</section>"


def _pages_read(read_, wide):
    """What `all_pages` found: the counts, and the first pages with a problem."""
    if not read_:
        return ""
    bad = [p for p in read_["pages"] if p["findings"]]
    out = [f'<h2>Every page</h2><p>{read_["read"]:,} of {read_["listed"]:,} read, {read_["with_a_problem"]:,} with a problem.</p>']
    if read_.get("stopped"):
        out.append(f'<p class="note">{e(wide(read_.get("stopped"), 300))}</p>')
    out.append('<ul class="pages">')
    out += [f'<li>{e(wide(p["url"], 160))}<span class="why">{e(wide("; ".join(p["findings"].values()), 160))}</span></li>' for p in bad[:ROWS["pages"]]]
    out.append("</ul>")
    return "".join(out) + _rest(read_["with_a_problem"], min(ROWS["pages"], len(bad)), Lang("en"))


def report_card(card, m, L):
    """`get_report`'s card and the numbers it was made from -> the headline, the numbers with their noise band, the
    leaderboard, the next steps and where the full page is, with what changed folded under them."""
    return _held(lambda share: _report_card(card, m, L, share), L)


def _report_card(card, m, L, share):
    wide = lambda text, most: _cut(text, max(20, int(most * share)))
    brand = wide(m["brand"], 60)
    out = [f'<section lang="{L.code}"><h1>{L("{brand} on the AI shortlist", brand=e(brand))}</h1><p class="sub">'
           + L("{answers} to {questions} across {engines}, {when}.", answers=L.n(m["answers"], "answer"), questions=L.n(m["prompts_n"], "question"),
               engines=L.n(m["engines_n"], "engine"), when=e(report._when(m, L)))
           + f'</p><p class="headline">{e(wide(report.headline(m, L), 600))}</p>']
    how = ""
    if m["answers"]:
        if m.get("alerts"):
            out.append(f'<details class="card alert"><summary><b>{L("Needs a look")}</b> ({len(m["alerts"])})</summary>'
                       + "".join(f"<div>{e(wide(a, 220))}</div>" for a in m["alerts"][:ROWS["alerts"]]) + _rest(len(m["alerts"]), ROWS["alerts"], L) + "</details>")
        tiles, mark, said = report._sec_tiles(report._Page(m, [], [], False, "", L.code, None, None, None, None)).partition('<p class="note" style="margin-top:12px">')
        out.append(tiles)
        if mark:                                            # folded, under a summary that says what its bold first words said
            how = f'<details><summary>{L("How to read this.")}</summary>{mark}{re.sub(r"^<b>.*?</b>", "", said).lstrip()}</details>'
        out.append(_board(m, L, wide))
    steps = card.get("next") or []
    if steps:
        out.append(f'<h2>{L("Do these first")}</h2><ol class="pages">')
        for s in steps[:ROWS["steps"]]:
            cost = f' <span class="chip">{e(L("Paid, about {cost}", cost=f"${s["cost"]:.2f}"))}</span>' if s.get("paid") else ""
            command = f'<code class="cmd">{e(s["command"])}</code>' if s.get("command") and len(s["command"]) <= 200 * share else ""
            out.append(f'<li><details><summary><b>{e(wide(s["step"], 160))}</b>{cost}</summary><span class="why">{e(wide(s["why"], 220))}</span>{command}</details></li>')
        out.append("</ol>")
    if m["answers"]:
        out.append(_moves(m, L, wide) + how)
    path = f'<code>{e(card["report"])}</code>'
    out.append(f'<p class="note">{L("The full report is the file at {path}. <code>marmalade report --open</code> shows it.", path=path)}</p>')
    return "".join(out) + "</section>"


def _board(m, L, wide):
    """The leaderboard in three columns: you are always in it, however far down."""
    board = m["board"]
    shown = board[:ROWS["brands"]]
    shown += [s for s in board[ROWS["brands"]:] if s["own"]]
    top = max((s["visibility"] for s in board), default=0) or 1
    rows = "".join(f'<tr><td>{board.index(s) + 1}</td><td>{e(wide(s["brand"], 50))}' + (f'<span class="you">{L("you")}</span>' if s["own"] else "")
                   + f'</td><td class="barcell">{report._bar(s["visibility"], top, s["own"])}</td><td class="n">{s["visibility"] * 100:.0f}%</td></tr>' for s in shown)
    return (f'<h2>{L("Leaderboard")}</h2><table><tr><th>#</th><th>{L("Brand")}</th><th class="barcell"></th><th class="n">{L("Visibility")}</th></tr>{rows}</table>'
            + _rest(len(board), len(shown), L))


def _moves(m, L, wide):
    """What changed since the scan before: the counts on the folded line, and under it the first questions gained and lost."""
    c = m.get("changes")
    if not c:
        return f'<p class="note">{L("The trend over time starts with your next scan.")}</p>'
    counts = L("{gained} gained, {lost} lost", gained=len(c["gained"]), lost=len(c["lost"]))
    said = L("{day} against {previous}: {gained} gained, {lost} lost. Gained is a question that an engine now answers with your name and did not in the previous scan. Lost is the reverse.",
             day=e(L.date(c["day"])), previous=e(L.date(c["previous"])), gained=len(c["gained"]), lost=len(c["lost"]))
    out = [f'<details><summary><b>{L("Since the last scan")}</b> <span class="note">{e(counts)}</span></summary><p class="note">{said}</p><ul class="pages">']
    for label, key, tone in (("Gained", "gained", "good"), ("Lost", "lost", "bad")):
        word = L("Gained") if label == "Gained" else L("Lost")
        out += [f'<li><span class="chip {tone}">{word}</span> {e(wide(x["prompt"], 160))} <span class="note">{e(report.ENGINES.get(x["engine"], {}).get("label", x["engine"]))}</span></li>'
                for x in c[key][:ROWS["moves"]]]
    out.append("</ul>")
    return "".join(out) + _rest(len(c["gained"]) + len(c["lost"]), min(ROWS["moves"], len(c["gained"])) + min(ROWS["moves"], len(c["lost"])), L) + "</details>"


def plan(data, full, made, L, client=None, filtered=False):
    """`read_actions`' page of rows -> the first of them as cards with status buttons. `full` holds those actions as stored,
    by id, `made` what `workbench.made` found, `client` the client an agency's call named, and `filtered` says the rows
    were asked for by status or kind."""
    return _held(lambda share: _plan(data, full, made, L, client, filtered, share), L)


def _plan(data, full, made, L, client, filtered, share):
    wide = lambda text, most: _cut(text, max(20, int(most * share)))
    rows = data["actions"][:ROWS["cards"]]
    out = [f'<section lang="{L.code}"><h1>{L("Plan")}</h1><p class="sub">{e(L.n(data["total"], "action"))}</p>']
    if not rows:                                            # "nothing yet" is only true of a whole plan that is empty
        whole = not (filtered or data["offset"] or data["total"])
        out.append(f"<p>{L('Nothing on the plan yet.') if whole else L('No actions to show here.')}</p>")
    out.append('<ol class="wb">')
    for n, row in enumerate(rows, data["offset"] + 1):
        a = full.get(row["id"])
        track = workbench.track(a, L, False, made) if a and any(state == "done" for _, state in workbench.steps(a, L, False, made)) else ""
        shipped = workbench._shipped(a, L) if a else ""
        title = wide(row["title"], 140)
        out.append(f'<li class="card act" data-undo="{_args(row["id"], row["status"], client)}"><div class="act-h"><span class="act-n">{n}</span>'
                   f'<h3>{e(title)}</h3></div><p class="act-why">{e(wide(row["why"], 180))}</p><div class="act-row">'
                   f'<span class="chip">{e(L(research.KIND_LABEL[row["kind"]]))}</span>'
                   f'<span class="chip{" good" if row["status"] == "worked" else ""}">{e(workbench.status_label(row["status"], L))}</span>'
                   f'<code class="act-id">{e(row["id"])}</code>{_buttons(a, title, client, L) if a else ""}</div>{track}{shipped}</li>')
    out.append("</ol>")
    left = data["total"] - data["offset"] - len(rows)
    if left > 0:
        out.append(f'<p class="note">{e(L("And {n} more: ask for the next page.", n=left))}</p>')
    return "".join(out) + "</section>"


def _args(action, status, client):
    """The arguments of one `set_action_status` call, as the text of an attribute. All ASCII, so no character of a client's
    name is lost on the way."""
    return e(json.dumps({"id": action, "status": status, **({"client": client} if client else {})}))


def _buttons(a, title, client, L):
    """The status buttons of one card, the same choices as the workbench's. Each holds the call it makes and the line to
    show after it. The page takes them out when the chat app cannot call a tool for it."""
    if a["status"] not in ("open", "doing", "pitched"):
        return ""
    others = [s for s in ("doing", "pitched", "open") if s != a["status"] and (s != "pitched" or a["kind"] in ("listing", "thread"))]

    def button(status, text, more=""):
        said = L("{action}: set to {status}.", action=title, status=workbench.status_label(status, L))
        return (f'<button type="button" data-call="{_args(a["id"], status, client)}" data-said="{e(said)}" data-word="{e(L("Undo"))}"{more}>{e(text)}</button>')

    shipped = workbench.status_label("shipped", L)
    if workbench.takes_address(a):              # a new page: its address comes first, in a box that opens
        last = (f'<details class="ship"><summary>{e(shipped)}</summary><input type="url" data-url data-need="{e(L("Paste the address of the live page first."))}" '
                f'placeholder="https://" aria-label="{e(L("Address of the live page"))}">{button("shipped", shipped, " data-go")}</details>')
    else:
        last = button("shipped", shipped)
    return (f'<span class="act-set" role="group" aria-label="{e(L("Set status"))}" data-needs="tools">'
            + "".join(button(s, workbench.status_label(s, L)) for s in others) + button("skipped", L("skipped, off the plan"))
            + last + '<span class="note" data-note role="status"></span></span>')


# The page. Its colours are the report's own, read from report.CSS: light by default, dark when the app says so, and dark
# under the system's setting when the app says nothing.
_LIGHT, _DARK = re.findall(r":root\{([^}]*)\}", report.CSS)[:2]
_CSS = (f":root{{color-scheme:light;{_LIGHT}}}\n@media (prefers-color-scheme:dark){{:root:not([data-theme]){{color-scheme:dark;{_DARK}}}}}\n"
        f':root[data-theme="dark"]{{color-scheme:dark;{_DARK}}}\n' + report.CSS[report.CSS.index("*{box-sizing"):report.CSS.index("@media print")]
        + workbench.CSS + auditpage.EXTRA + """
body{overflow-wrap:anywhere}main{display:flow-root;max-width:760px;margin:0 auto;padding:8px 16px}h1{font-size:18px;letter-spacing:-.3px;line-height:1.3}
h2{font-size:15px}.brand{margin:0 0 6px}.brand svg{height:16px}.headline{font-size:15px;margin:0 0 8px}.sub{margin:0 0 6px}
.score{font-size:40px;margin:0}.tile .v{font-size:26px;letter-spacing:-.6px;line-height:1.2}.tile .v .d{font-size:12px;line-height:1.3}
.tiles{gap:8px;grid-template-columns:repeat(3,minmax(0,1fr))}.tiles .card{padding:8px 12px}.tile .d{line-height:1.35;display:block}
.tile span.d~div.d,.spark,.spark-cap{display:none}
@media (max-width:599px){.tiles .card{padding:8px}.tile .v{font-size:22px}.tile .k,.tile .d,.tile .v .d{font-size:11.5px}}
h2{margin:8px 0 3px}p{margin:0 0 6px}details{margin:4px 0}summary{color:var(--ink2);font-size:14px;cursor:pointer}summary b{color:var(--ink)}
table th,table td{white-space:normal;padding-top:3px;padding-bottom:3px}td.barcell,th.barcell{width:30%;min-width:60px}
.pages li{padding:3px 0}.pages li details{margin:0}.pages .why{display:block}.pages .why.one{font-size:13px}.cmd{display:inline-block;font-size:12px;padding:3px 8px;margin-top:2px}
.checks>li{grid-template-columns:84px minmax(0,1fr);padding:5px 0}.alert{margin:0 0 8px}
.wb{gap:6px}.act{gap:3px;padding:8px 12px}.act h3{font-size:14px}.act-why{font-size:13px;display:-webkit-box;-webkit-line-clamp:1;-webkit-box-orient:vertical;overflow:hidden}
.act-row{display:flex;flex-wrap:wrap;gap:5px;align-items:center}.act-set{display:contents}.act .steps{margin-left:0}.act-row .ship{margin:0;flex:0 0 auto}.act-row .ship[open]{flex:1 0 100%}
.ship>summary{list-style:none;display:inline-block;font-size:12px;line-height:1.2;min-height:28px;padding:6px 10px;border:1px solid var(--muted);border-radius:8px;color:var(--ink)}
.ship>summary::-webkit-details-marker{display:none}.ship[open]>input{width:auto;flex:none;margin:4px 6px 0 0;max-width:100%}
.act-row .note{flex-basis:100%;margin:0}.act-row .note:empty{display:none}
.done{display:flex;flex-wrap:wrap;gap:6px 10px;align-items:center;border:1px solid var(--axis);border-radius:10px;padding:8px 12px;margin:0 0 10px;font-size:13.5px}
.done button,.act-row button{font:inherit;font-size:12px;min-height:28px;padding:3px 10px;border-radius:8px;border:1px solid var(--muted);background:var(--surface);color:var(--ink);cursor:pointer}
.done button:disabled,.act-row button:disabled{opacity:.55;cursor:progress}.done .note{margin:0}.done .note:empty{display:none}
a:focus-visible,button:focus-visible,input:focus-visible,summary:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
@media (pointer:coarse){.act-row button,.act-set input,.done button,.ship>summary{min-height:40px}}
""")

_JS = """(function(){
"use strict";
var M=@MESSAGES@,META=@META@;
var box=document.getElementById("view"),nextId=1,waiting={},marks=[],can={},context={},input=null,shown=false,ready=false,busy=false,size="";
function post(msg){msg.jsonrpc="2.0";window.parent.postMessage(msg,"*")}
function notify(method,params){post({method:method,params:params||{}})}
function request(method,params){return new Promise(function(ok,no){var id=nextId++;waiting[id]={ok:ok,no:no};post({id:id,method:method,params:params})})}
function each(sel,fn){Array.prototype.forEach.call(box.querySelectorAll(sel),fn)}
function line(text){var p=document.createElement("p");p.textContent=text;box.appendChild(p)}
function apply(part){
  for(var k in part)context[k]=part[k];
  var d=context.containerDimensions||{},page=box.parentNode.style;
  if(context.theme==="light"||context.theme==="dark")document.documentElement.dataset.theme=context.theme;
  page.height=d.height?d.height+"px":"";
  page.maxHeight=!d.height&&d.maxHeight?d.maxHeight+"px":"";
  page.overflow=d.height||d.maxHeight?"auto":"";
  page.width=d.width?"100vw":"";
  page.maxWidth=d.width?"none":d.maxWidth?d.maxWidth+"px":"";
  measure();
}
function measure(){
  if(!ready)return;
  var h=Math.ceil(document.body.getBoundingClientRect().height),w=window.innerWidth,now=w+"x"+h;
  if(now!==size){size=now;notify(M.sizeChanged,{width:w,height:h})}
}
function show(result){
  var view=result&&result._meta&&result._meta[META],s=(result&&result.structuredContent)||{};
  shown=true;
  if(view&&typeof view.html==="string"){box.innerHTML=view.html;dress();return}
  box.textContent="";
  if(s.headline)line(s.headline);
  else if(s.readiness)line(s.readiness.score+" of 100, AI-readiness");
  else if(s.actions)line("Actions on the plan: "+s.total);
  line("The full result is in the conversation.");
}
function dress(){
  if(!can.serverTools)each("[data-needs=tools]",function(el){el.remove()});
  if(!can.openLinks)each("a[href]",function(a){
    var url=a.getAttribute("href"),text=document.createElement("span");
    text.textContent=url.indexOf(a.textContent)<0?a.textContent+" ("+url+")":url;
    a.replaceWith(text)});
}
function said(result){
  var c=(result&&result.content)||[];
  return c.length?c[0].text:"The tool did not answer.";
}
function call(name,args){
  return request(M.callTool,{name:name,arguments:args}).then(function(r){if(r.isError)throw new Error(said(r));return r});
}
function undoLine(text,back,word){
  var bar=document.createElement("div"),said=document.createElement("span"),b=document.createElement("button"),note=document.createElement("span");
  bar.className="done";bar.setAttribute("role","status");said.textContent=text;
  b.type="button";b.className="undo";b.textContent=word;b.setAttribute("data-call",back);b.setAttribute("data-word",word);
  note.className="note";note.setAttribute("data-note","");
  bar.appendChild(said);bar.appendChild(b);bar.appendChild(note);box.insertBefore(bar,box.firstChild);
  box.parentNode.scrollTop=0;                                     // in a short frame the person may be further down
}
function freeze(on){each("button[data-call]",function(b){b.disabled=on})}
function change(button){
  var card=button.closest("[data-undo]"),bar=button.closest(".done"),note=(card||bar).querySelector("[data-note]");
  var url=card&&card.querySelector("input[data-url]"),args=JSON.parse(button.getAttribute("data-call"));
  var back=card&&card.getAttribute("data-undo"),said=button.getAttribute("data-said"),word=button.getAttribute("data-word");
  if(busy)return;
  if(args.status==="shipped"&&url){
    args.url=url.value.trim();
    if(!/^https?:\\/\\/\\S+\\.\\S+$/i.test(args.url)){note.textContent=url.getAttribute("data-need");url.focus();return}
  }
  busy=true;note.textContent="";freeze(true);
  function done(){busy=false;freeze(false)}
  function failed(err){note.textContent=String(err&&err.message||err)}
  call("set_action_status",args).then(function(){
    if(bar){marks.push(marks.pop().replace(/\\.$/," and then undid it."));bar.remove()}
    else marks.push("The person marked "+args.id+" as "+args.status+" in the plan view.");
    return call("read_actions",input||{}).then(show,function(err){note.textContent=String(err&&err.message||err)}).then(function(){
      if(!bar)undoLine(said,back,word);
      return request(M.updateContext,{content:[{type:"text",text:marks.join("\\n")}]}).catch(function(){});         // each update replaces the one before, so it holds them all
    });
  },failed).then(done,done);
}
box.addEventListener("click",function(ev){
  var a=ev.target.closest("a[href]"),b=ev.target.closest("button[data-call]");
  if(a){
    ev.preventDefault();
    var url=a.getAttribute("href");
    if(can.openLinks&&/^https?:/i.test(url))request(M.openLink,{url:url}).catch(function(){a.replaceWith(document.createTextNode(url))});
  }else if(b)change(b);
});
box.addEventListener("keydown",function(ev){
  if(ev.key==="Enter"&&ev.target.matches("input[data-url]")){
    ev.preventDefault();change(ev.target.closest("[data-undo]").querySelector("button[data-go]"));
  }
});
var on={};
on[M.toolInput]=function(p){if(input===null)input=p.arguments||{}};
on[M.toolResult]=function(p){if(!shown&&!busy)show(p)};
on[M.toolCancelled]=function(p){
  if(shown)return;
  shown=true;box.textContent="";line("Cancelled"+(p.reason?": "+p.reason:"."));
};
on[M.contextChanged]=apply;
window.addEventListener("message",function(ev){
  var msg=ev.data;
  if(ev.source!==window.parent||!msg||msg.jsonrpc!=="2.0")return;
  if(msg.method===undefined){
    var w=waiting[msg.id];
    if(!w)return;
    delete waiting[msg.id];
    if(msg.error)w.no(new Error(msg.error.message));else w.ok(msg.result||{});
  }else if(msg.id!==undefined){
    if(msg.method===M.teardown||msg.method===M.ping)post({id:msg.id,result:{}});
    else post({id:msg.id,error:{code:-32601,message:"method not found"}});
  }else if(on.hasOwnProperty(msg.method))on[msg.method](msg.params||{});
});
request(M.initialize,{protocolVersion:@PROTOCOL@,appInfo:{name:"marmalade",version:@VERSION@},appCapabilities:{availableDisplayModes:["inline"]}}).then(function(r){
  can=r.hostCapabilities||{};apply(r.hostContext||{});
  notify(M.initialized);
  ready=true;new ResizeObserver(measure).observe(document.body);measure();
});
})();"""

_SCRIPT = _JS
for _name, _value in (("MESSAGES", MESSAGES), ("META", META), ("PROTOCOL", PROTOCOL), ("VERSION", __version__)):
    _SCRIPT = _SCRIPT.replace(f"@{_name}@", json.dumps(_value))

TEMPLATE = ('<!DOCTYPE html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n<meta name="viewport" content="width=device-width,initial-scale=1">\n'
            f"<title>Marmalade</title>\n<style>{_CSS}</style>\n</head>\n<body>\n<main>\n<p class=\"brand\">{report.LOGO}</p>\n"
            f'<div id="view"><p class="note">Waiting for the result.</p></div>\n</main>\n<script>{_SCRIPT}</script>\n</body>\n</html>\n')
