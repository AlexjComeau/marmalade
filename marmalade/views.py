"""The site check, the report card and the plan drawn inside a chat app, with the MCP Apps extension (spec 2026-01-26,
github.com/modelcontextprotocol/ext-apps).

One static page, `ui://marmalade/view`, holds the report's colours and a small hand-written bridge to the chat app. Each of
three tools sends, beside the reply a model reads, a body fragment rendered here for the page to show. All of it is only
for a client that said in `initialize` that it draws such pages: for every other client the server answers as it did.

A fragment holds no script and no event handler, and every string from outside is escaped. It is a summary sized for a chat
message: it cuts rows and says how many more there are."""
import json
import re
from pathlib import Path
from types import SimpleNamespace

from . import __version__, auditpage, benchmark, config, metrics, ready, report, research, services, workbench
from .auditpage import e
from .i18n import Lang

EXTENSION = "io.modelcontextprotocol/ui"
MIME = "text/html;profile=mcp-app"
PROTOCOL = "2026-01-26"                     # the version of the extension, which the page sends in ui/initialize
URI = "ui://marmalade/view"
META = "marmalade/view"                     # the key in a result's _meta that carries the fragment: a model never reads _meta
KINDS = {"run_site_check": "site-check", "get_report": "report", "read_actions": "plan"}
MOST = 60_000                               # characters of one fragment
TOP_FIXES, PAGES, BRANDS, MOVES, ALERTS, STEPS, CARDS = 3, 5, 6, 3, 3, 3, 5        # rows of each list a view shows

# Every message between the page and the chat app, by the name the page's script calls it.
MESSAGES = {"initialize": "ui/initialize", "initialized": "ui/notifications/initialized", "toolInput": "ui/notifications/tool-input",
            "toolResult": "ui/notifications/tool-result", "toolCancelled": "ui/notifications/tool-cancelled",
            "contextChanged": "ui/notifications/host-context-changed", "teardown": "ui/resource-teardown", "ping": "ping",
            "sizeChanged": "ui/notifications/size-changed", "callTool": "tools/call", "openLink": "ui/open-link",
            "updateContext": "ui/update-model-context"}

_apps = False           # does the one client this process serves draw our page? Set by each `initialize`.


def hello(params):
    """Remember from the params of `initialize` whether the client draws pages of our MIME type."""
    global _apps
    caps = params.get("capabilities")
    extensions = caps.get("extensions") if isinstance(caps, dict) else None
    ui = extensions.get(EXTENSION) if isinstance(extensions, dict) else None
    types = ui.get("mimeTypes") if isinstance(ui, dict) else None
    _apps = isinstance(types, list) and MIME in types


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
    """A tool's result with `structuredContent`, the same data as its JSON block, and the fragment in `_meta`. `content` is
    left as it is, and a result that would pass `most` characters goes without. A view never turns a working tool into a
    failed one: with no fragment the page says the result is in the conversation."""
    if not _apps or name not in KINDS or result.get("isError"):
        return result
    blocks = result["content"]
    try:
        data = json.loads(blocks[len(blocks) // 2]["text"])
    except ValueError:
        return result
    size = lambda x: len(json.dumps(x, ensure_ascii=False, separators=(",", ":")))
    made = {**result, "structuredContent": data}
    if size(made) > most:
        return result
    if "how_to_get_less" in data:                 # a note that the reply was too long: there is nothing to draw
        return made
    try:
        fragment = _fragment(KINDS[name], data, args, root)
    except (Exception, SystemExit):
        return made
    full = {**made, "_meta": {META: {"kind": KINDS[name], "html": fragment}}}
    return full if size(full) <= most else made


def _fragment(kind, data, args, root):
    """The fragment for one result, reading from the project what the reply does not hold."""
    from . import mcp
    if mcp.agency_root(root):
        root = mcp._client_folder(root, args.get("client"))
    project = (Path(root) / config.CONFIG).exists()
    with config.reading():
        cfg = config.load(root) if project else SimpleNamespace(brand=SimpleNamespace(domain="", name=""))
        if kind == "site-check":
            return site_check(data, mcp._site_of(args, cfg, "audit")[0])
        L = Lang(cfg.report_language)
        conn = config.db(root)
        try:
            if kind == "report":
                return report_card(data, metrics.compute(conn, cfg, mcp._int(args, "days", 30, 1, 3650)), L)
            ids = [a["id"] for a in data["actions"][:CARDS]]
            rows = config.rows(conn, f"select * from actions where id in ({','.join('?' * len(ids))})", ids) if ids else []
            return plan(data, {r["id"]: r for r in rows}, workbench.made(root), L)
        finally:
            conn.close()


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
    """`run_site_check`'s data -> the score, where it sits, the top fixes, then each group of checks. In English, as the
    audit's own page is."""
    res = {k: (v["ok"], v["detail"]) for k, v in data.items() if isinstance(v, dict) and set(v) == {"ok", "detail"}}
    return _held(lambda share: _site_check(data, str(site), res, share), Lang("en"))


def _site_check(data, site, res, share):
    wide = lambda text, most: _cut(text, max(20, int(most * share)))
    name = wide(site, 120)
    address = f'<a href="https://{e(name)}">{e(name)}</a>' if name == site else e(name)                        # a cut name is no address
    out = [f'<section><h1>{e(services.audit_heading(name))}</h1>', f'<p class="sub">{address}</p>']
    score, fixes = data.get("readiness"), []
    if not score:
        why = "; ".join(sorted({d.removeprefix("could not check: ") for _, d in res.values()}))
        out.append(f"<p>{e(wide('The site could not be checked: ' + why, 600))}</p>")
    else:
        out.append(f'<p class="score">{score["score"]} <small>of 100, AI-readiness</small></p>')
        closing = services.audit_closing(site, res)
        out += [f"<p><strong>{e(wide(x, 300))}</strong></p>" for x in closing if x.startswith("The score is held")]
        out += [f"<p>{e(x)}</p>" for x in (benchmark.place(benchmark.score_of(res), score["score"]), benchmark.common(res)) if x]
        fixes = sorted((k for k, (ok, _) in res.items() if ok is False),
                       key=lambda k: (k != score["capped_by"], -ready.CHECKS.get(k, (None, None, 0))[2]))
        out.append(f"<p>{e(closing[0])}</p>")
        if fixes:
            out.append('<h2>Fix these first</h2><ol class="pages">')
            for key in fixes[:TOP_FIXES]:
                command = score["fix"].get(key, "")
                out.append(f"<li><b>{e(ready.title(key) or ready.LABELS.get(key, key))}</b><span class=\"why\">{e(wide(res[key][1], 200))}</span>"
                           + (f'<code class="cmd">{e(command)}</code>' if command and len(command) <= 200 * share else "") + "</li>")
            out.append("</ol>")
    for title, rows in services.audit_groups(res):
        out.append(f'<h2>{e(title)}</h2><ul class="checks">')
        passed = [services.AUDIT_LABELS.get(key, key) for key, ok, _ in rows if ok]
        for key, ok, detail in rows:
            if ok:
                continue
            why = "" if key in fixes[:TOP_FIXES] else f'<span class="why">{e(wide(detail, 160))}</span>'         # said above already
            out.append(f"<li>{auditpage._chip('not checked' if ok is None else 'FIX')}<div>{e(services.AUDIT_LABELS.get(key, key))}{why}</div></li>")
        if passed:                                                  # the passes of a group share one line
            out.append(f"<li>{auditpage._chip('pass')}<div>{e(', '.join(passed))}</div></li>")
        out.append("</ul>")
    for key, words in (("dead_pages", "Cited by AI and now gone"), ("noindex_pages", "Cited by AI and marked noindex"),
                       ("canonical_pages", "Cited by AI, canonical names another page")):
        found = data.get(key) or []
        if found:
            out.append(f'<h2>{words}</h2><ul class="pages">' + "".join(f'<li>{e(wide(p["url"], 160))}</li>' for p in found[:PAGES]) + "</ul>"
                       + _rest(len(found), PAGES, Lang("en")))
    out.append(_pages_read(data.get("pages_read"), wide))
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
    out += [f'<li>{e(wide(p["url"], 160))}<span class="why">{e(wide("; ".join(p["findings"].values()), 160))}</span></li>' for p in bad[:PAGES]]
    out.append("</ul>")
    return "".join(out) + _rest(read_["with_a_problem"], min(PAGES, len(bad)), Lang("en"))


def report_card(card, m, L):
    """`get_report`'s card and the period's metrics -> the headline, the numbers with their noise band, the leaderboard,
    what changed, the next steps and where the full page is."""
    return _held(lambda share: _report_card(card, m, L, share), L)


def _report_card(card, m, L, share):
    wide = lambda text, most: _cut(text, max(20, int(most * share)))
    brand = wide(m["brand"], 60)
    out = [f'<section><h1>{L("{brand} on the AI shortlist", brand=e(brand))}</h1><p class="sub">'
           + L("{answers} to {questions} across {engines}, {when}.", answers=L.n(m["answers"], "answer"), questions=L.n(m["prompts_n"], "question"),
               engines=L.n(m["engines_n"], "engine"), when=e(report._when(m, L)))
           + f'</p><p class="headline">{e(wide(report.headline(m, L), 600))}</p>']
    if m["answers"]:
        if m.get("alerts"):
            out.append(f'<div class="card alert"><b>{L("Needs a look")}</b>' + "".join(f"<div>{e(wide(a, 220))}</div>" for a in m["alerts"][:ALERTS])
                       + _rest(len(m["alerts"]), ALERTS, L) + "</div>")
        tiles, mark, how = report._sec_tiles(report._Page(m, [], [], False, "", L.code, None, None, None, None)).partition('<p class="note" style="margin-top:12px">')
        out.append(tiles + (f'<details><summary>{L("How to read this.")}</summary>{mark}{how}</details>' if mark else ""))       # folded: it is long
        out.append(_board(m, L, wide))
        out.append(_moves(m, L, wide))
    steps = card.get("next") or []
    if steps:
        out.append(f'<h2>{L("Do these first")}</h2><ol class="pages">')
        for s in steps[:STEPS]:
            cost = f' <span class="chip">{e(L("Paid, about {cost}", cost=f"${s["cost"]:.2f}"))}</span>' if s.get("paid") else ""
            command = f'<code class="cmd">{e(s["command"])}</code>' if s.get("command") and len(s["command"]) <= 200 * share else ""
            out.append(f'<li><b>{e(wide(s["step"], 160))}</b>{cost}<span class="why">{e(wide(s["why"], 220))}</span>{command}</li>')
        out.append("</ol>")
    path = f'<code>{e(card["report"])}</code>'
    out.append(f'<p class="note">{L("The full report is the file at {path}. <code>marmalade report --open</code> shows it.", path=path)}</p>')
    return "".join(out) + "</section>"


def _board(m, L, wide):
    """The leaderboard in three columns: you are always in it, however far down."""
    board = m["board"]
    shown = board[:BRANDS]
    shown += [s for s in board[BRANDS:] if s["own"]]
    top = max((s["visibility"] for s in board), default=0) or 1
    rows = "".join(f'<tr><td>{board.index(s) + 1}</td><td>{e(wide(s["brand"], 50))}' + (f'<span class="you">{L("you")}</span>' if s["own"] else "")
                   + f'</td><td class="barcell">{report._bar(s["visibility"], top, s["own"])}</td><td class="n">{s["visibility"] * 100:.0f}%</td></tr>' for s in shown)
    return (f'<h2>{L("Leaderboard")}</h2><table><tr><th>#</th><th>{L("Brand")}</th><th class="barcell"></th><th class="n">{L("Visibility")}</th></tr>{rows}</table>'
            + _rest(len(board), len(shown), L))


def _moves(m, L, wide):
    """What changed since the scan before: the count, and the first questions gained and lost."""
    c = m.get("changes")
    if not c:
        return f'<p class="note">{L("The trend over time starts with your next scan.")}</p>'
    said = L("{day} against {previous}: {gained} gained, {lost} lost. Gained is a question that an engine now answers with your name and did not in the previous scan. Lost is the reverse.",
             day=e(L.date(c["day"])), previous=e(L.date(c["previous"])), gained=len(c["gained"]), lost=len(c["lost"]))
    out = [f'<h2>{L("Since the last scan")}</h2><p class="note">{said}</p><ul class="pages">']
    for label, key, tone in (("Gained", "gained", "good"), ("Lost", "lost", "bad")):
        word = L("Gained") if label == "Gained" else L("Lost")
        out += [f'<li><span class="chip {tone}">{word}</span> {e(wide(x["prompt"], 160))} <span class="note">{e(report.ENGINES.get(x["engine"], {}).get("label", x["engine"]))}</span></li>'
                for x in c[key][:MOVES]]
    out.append("</ul>")
    return "".join(out) + _rest(len(c["gained"]) + len(c["lost"]), min(MOVES, len(c["gained"])) + min(MOVES, len(c["lost"])), L)


def plan(data, full, made, L):
    """`read_actions`' page of rows -> the first of them as cards with status buttons. `full` holds those actions as stored,
    by id, and `made` what `workbench.made` found."""
    return _held(lambda share: _plan(data, full, made, L, share), L)


def _plan(data, full, made, L, share):
    wide = lambda text, most: _cut(text, max(20, int(most * share)))
    rows = data["actions"][:CARDS]
    out = [f'<section><h1>{L("Plan")}</h1><p class="sub">{e(L.n(data["total"], "action"))}</p>']
    if not rows:
        out.append(f"<p>{L('Nothing on the plan yet.')}</p>")
    out.append('<ol class="wb">')
    for n, row in enumerate(rows, data["offset"] + 1):
        a = full.get(row["id"])
        track = workbench.track(a, L, False, made) if a else ""
        shipped = workbench._shipped(a, L) if a else ""
        out.append(f'<li class="card act" data-action="{e(row["id"])}"><div class="act-h"><span class="act-n">{n}</span><h3>{e(wide(row["title"], 140))}</h3></div>'
                   f'<p class="act-why">{e(wide(row["why"], 180))}</p><div class="act-meta"><span class="chip">{e(L(research.KIND_LABEL[row["kind"]]))}</span>'
                   f'<span class="chip{" good" if row["status"] == "worked" else ""}">{e(workbench.status_label(row["status"], L))}</span>'
                   f'<code class="act-id">{e(row["id"])}</code>{track}</div>{shipped}{_buttons(a, L) if a else ""}</li>')
    out.append("</ol>")
    left = data["total"] - data["offset"] - len(rows)
    if left > 0:
        out.append(f'<p class="note">{L("And {n} more. <code>marmalade plan</code> lists every action.", n=left)}</p>')
    return "".join(out) + "</section>"


def _buttons(a, L):
    """The status buttons of one card, the same choices as the workbench's. The page takes them out when the chat app
    cannot call a tool for it, and sends what they say when it can."""
    if a["status"] not in ("open", "doing", "pitched"):
        return ""
    others = [s for s in ("doing", "pitched", "open") if s != a["status"] and (s != "pitched" or a["kind"] in ("listing", "thread"))]
    button = lambda s, text: f'<button type="button" data-status="{s}">{e(text)}</button>'
    box = (f'<span class="ship"><input type="url" data-url data-need="{e(L("Paste the address of the live page first."))}" placeholder="https://" '
           f'aria-label="{e(L("Address of the live page"))}"></span>') if workbench.takes_address(a) else ""
    return (f'<div class="act-set" role="group" aria-label="{e(L("Set status"))}" data-needs="tools"><span class="lbl">{L("Set status")}</span>'
            + "".join(button(s, workbench.status_label(s, L)) for s in others) + button("skipped", L("skipped, off the plan"))
            + box + button("shipped", workbench.status_label("shipped", L)) + '<p class="note" data-note role="status"></p></div>')


# The page. Its colours are the report's own, read from report.CSS: light by default, dark when the app says so, and dark
# under the system's setting when the app says nothing.
_LIGHT, _DARK = re.findall(r":root\{([^}]*)\}", report.CSS)[:2]
_CSS = (f":root{{color-scheme:light;{_LIGHT}}}\n@media (prefers-color-scheme:dark){{:root:not([data-theme]){{color-scheme:dark;{_DARK}}}}}\n"
        f':root[data-theme="dark"]{{color-scheme:dark;{_DARK}}}\n' + report.CSS[report.CSS.index("*{box-sizing"):report.CSS.index("@media print")]
        + workbench.CSS + auditpage.EXTRA + """
body{overflow-wrap:anywhere}main{display:flow-root;max-width:760px;margin:0 auto;padding:16px}h1{font-size:20px;letter-spacing:-.3px;line-height:1.3}
h2{font-size:15px;margin:20px 0 6px}.brand{margin:0 0 12px}.brand svg{height:16px}.headline{font-size:16px;margin:0 0 14px}.sub{margin:0 0 12px}
.score{font-size:48px;margin:4px 0}.tile .v{font-size:30px;letter-spacing:-.8px}.tile .v .d{display:block;line-height:1.4}.tiles{grid-template-columns:repeat(2,minmax(0,1fr))}.tiles>.tile:first-child{grid-column:1/-1}
@media (min-width:600px){.tiles{grid-template-columns:repeat(3,minmax(0,1fr))}.tiles>.tile:first-child{grid-column:auto}}
.checks>li{grid-template-columns:84px minmax(0,1fr);padding:7px 0}.act-set .ship{flex:1 1 200px}.act-set .note{flex-basis:100%;margin:0}.act-set .note:empty{display:none}
.act-set button:disabled{opacity:.55;cursor:progress}.act .steps{margin-left:0}.pages .why{display:block}table th,table td{white-space:normal}td.barcell,th.barcell{width:30%;min-width:60px}
a:focus-visible,button:focus-visible,input:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
@media (pointer:coarse){.act-set button,.act-set input{min-height:40px}}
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
  var root=document.documentElement,d=context.containerDimensions||{};
  if(context.theme==="light"||context.theme==="dark")root.dataset.theme=context.theme;
  root.style.height=d.height?"100vh":"";
  root.style.maxHeight=d.maxHeight?d.maxHeight+"px":"";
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
function setStatus(button){
  var card=button.closest("[data-action]"),note=card.querySelector("[data-note]"),url=card.querySelector("input[data-url]");
  var id=card.getAttribute("data-action"),status=button.getAttribute("data-status"),args={id:id,status:status};
  if(busy)return;
  if(status==="shipped"&&url){
    args.url=url.value.trim();
    if(!/^https?:\\/\\/\\S+\\.\\S+$/i.test(args.url)){note.textContent=url.getAttribute("data-need");url.focus();return}
  }
  busy=true;note.textContent="";each("button[data-status]",function(b){b.disabled=true});
  function done(){busy=false;each("button[data-status]",function(b){b.disabled=false})}
  function failed(err){note.textContent=String(err&&err.message||err)}
  call("set_action_status",args).then(function(){
    return call("read_actions",input||{}).then(show,failed).then(function(){
      marks.push("The person marked "+id+" as "+status+" in the plan view.");         // each update replaces the one before, so it holds them all
      return request(M.updateContext,{content:[{type:"text",text:marks.join("\\n")}]}).catch(function(){});
    });
  },failed).then(done,done);
}
box.addEventListener("click",function(ev){
  var a=ev.target.closest("a[href]"),b=ev.target.closest("button[data-status]");
  if(a){
    ev.preventDefault();
    var url=a.getAttribute("href");
    if(can.openLinks&&/^https?:/i.test(url))request(M.openLink,{url:url}).catch(function(){a.replaceWith(document.createTextNode(url))});
  }else if(b)setStatus(b);
});
box.addEventListener("keydown",function(ev){
  if(ev.key==="Enter"&&ev.target.matches("input[data-url]")){
    var b=ev.target.closest("[data-action]").querySelector('button[data-status="shipped"]');
    ev.preventDefault();setStatus(b);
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
