"""The work board: every client's plan as one board, with who carries what.

Columns: Next up (each active client's three most valuable open actions), Doing, Waiting (outreach sent, or work live
and waiting for the answers to move), and Done in the last 30 days (proven to work, or closed). Each card carries the
client, its owner from agency.toml, a rough effort and the command that moves it on. Under the board, each owner's
load: the hours of work they are doing and have next, by those rough efforts. Read from each client's plan: free.
"""
import datetime
import html
from collections import defaultdict
from pathlib import Path

from .. import config, research

e = html.escape
EFFORT = {"write": 4.0, "fix": 2.0, "setup": 1.0, "listing": 1.0, "thread": 0.5}     # hours, rough: what each kind of action usually takes
NEXT = 3
DONE_DAYS = 30
COLUMNS = (("next", "Next up, top 3 per client"), ("doing", "Doing"), ("waiting", "Waiting"), ("done", "Done, last 30 days"))
UNASSIGNED = "Unassigned"
# what moves a card on, by column: shown under each column, so the reader never has to hover
MOVES = {"next": "start it: action ID --status doing",
         "doing": "when it is live: action ID --status shipped --url (the live page's address)",
         "waiting": "outreach sent: action ID --status shipped --url (the listing's address) once it is up; live work: verify after the next scan",
         "done": "proof shows what each one changed"}
DONE_LABEL = {"worked": "Worked", "no_change": "No change"}


def _plain(t):
    return "Get listed on " + t.removeprefix("Get onto ").split("/")[0] if t.startswith("Get onto ") else t


NEXT_STEP = {"open": "action {id} --status doing", "doing": "action {id} --status shipped --url URL",
             "pitched": "action {id} --status shipped --url URL", "shipped": "verify", "worked": "proof", "no_change": "proof"}
WAITS_ON = {"pitched": "Outreach sent", "shipped": "Live: waiting for the answers to move"}


def collect(agency, today=None):
    """-> {"columns": {key: [card]}, "owners": [{"owner", "hours", "doing", "next", "clients"}], "paused", "no_plan",
    "unassigned"}. A card: client, folder, owner, id, title, kind, kind_label, effort, status, updated, waits_on, result,
    command (URL in it stands for the live page's address)."""
    today = today or datetime.date.today()
    cutoff = (today - datetime.timedelta(days=DONE_DAYS)).isoformat()
    cols = {k: [] for k, _ in COLUMNS}
    paused = no_plan = 0
    for c in agency.clients:
        if c.status != "active":
            paused += 1
            continue
        if not (c.path / config.DB).exists():
            no_plan += 1
            continue
        conn = config.db(c.path)
        try:
            rows = config.rows(conn, "select id, kind, title, status, score, updated, created from actions")
        finally:
            conn.close()
        rel = Path(c.folder).as_posix()
        card = lambda r, c=c, rel=rel: {"client": c.name, "folder": c.folder, "owner": c.owner or UNASSIGNED, "id": r["id"], "title": _plain(r["title"]),
                          "kind": r["kind"], "kind_label": research.KIND_LABEL.get(r["kind"], r["kind"]), "effort": EFFORT.get(r["kind"], 1.0),
                          "status": r["status"], "updated": r["updated"] or r["created"] or "", "waits_on": WAITS_ON.get(r["status"], ""),
                          "result": DONE_LABEL.get(r["status"], ""), "command": f"marmalade -C {rel} " + NEXT_STEP[r["status"]].format(id=r["id"])}
        opened = sorted((r for r in rows if r["status"] == "open"), key=lambda r: -(r["score"] or 0))[:NEXT]
        cols["next"] += [card(r) for r in opened]
        cols["doing"] += [card(r) for r in rows if r["status"] == "doing"]
        cols["waiting"] += [card(r) for r in rows if r["status"] in ("pitched", "shipped")]
        cols["done"] += [card(r) for r in sorted(rows, key=lambda r: r["status"] != "worked")
                         if r["status"] in ("worked", "no_change") and (r["updated"] or "") >= cutoff]
    load = defaultdict(lambda: {"hours": 0.0, "doing": 0, "next": 0, "clients": set()})
    for key in ("doing", "next"):
        for x in cols[key]:
            o = load[x["owner"]]
            o["hours"] += x["effort"]
            o[key] += 1
            o["clients"].add(x["client"])
    owners = [{"owner": k, "hours": round(v["hours"], 1), "doing": v["doing"], "next": v["next"], "clients": len(v["clients"])}
              for k, v in sorted(load.items(), key=lambda kv: (-kv[1]["hours"], kv[0]))]
    return {"columns": cols, "owners": owners, "paused": paused, "no_plan": no_plan,
            "unassigned": any(x["owner"] == UNASSIGNED for col in cols.values() for x in col)}


def _notes(b):
    """The lines under the board: who is left off, and how to name an owner."""
    out = []
    if b.get("paused"):
        out.append(f"{b['paused']} paused client{'s are' if b['paused'] != 1 else ' is'} left off.")
    if b.get("no_plan"):
        out.append(f"{b['no_plan']} active client{'s have' if b['no_plan'] != 1 else ' has'} no plan yet: `marmalade agency run` scans them and makes one.")
    if b.get("unassigned"):
        out.append('Some work has no owner: add owner = "name" to the client in agency.toml.')
    return out


def text(b):
    if not any(b["columns"].values()):
        return "\n".join(["No active client has a plan yet. Run `marmalade agency run` to scan them and make one."] + _notes(b))
    out = []
    for key, label in COLUMNS:
        cards = b["columns"][key]
        out.append(f"{label} ({len(cards)})")
        out += [f"  {x['client']:<22} {(x['title'] if len(x['title']) <= 60 else x['title'][:59].rsplit(' ', 1)[0] + '…'):<60} {x['owner']:<12} ~{x['effort']:g}h"
                + (f"  {x['result']}" if x["result"] else "") for x in cards[:12]]
        if len(cards) > 12:
            out.append(f"  and {len(cards) - 12} more")
        if cards:
            out.append(f"  Moves on: {MOVES[key]}. Example: {cards[0]['command']}")
        out.append("")
    if b["owners"]:
        out += ["Load: rough hours each owner has doing, plus each client's top 3 next (their full plans hold more):"]
        out += [f"  {o['owner']:<16} ~{o['hours']:g}h: {o['doing']} doing, {o['next']} next, across {o['clients']} client{'s' if o['clients'] != 1 else ''}"
                for o in b["owners"]]
    notes = _notes(b)
    return "\n".join(out + ([""] + notes if notes else [])).rstrip()


CSS = """
.kb{display:grid;grid-template-columns:repeat(4,minmax(220px,1fr));gap:12px;overflow-x:auto}.kb-col{background:var(--chip);border-radius:12px;padding:10px;min-width:220px}
.kb-col h3{margin:2px 4px 8px;font-size:13px;color:var(--ink2);display:flex;justify-content:space-between}.kb-card{background:var(--surface);border:1px solid var(--grid);
border-radius:10px;padding:9px 10px;margin:0 0 8px;font-size:13px}.kb-card b{display:block;font-weight:600;line-height:1.3;margin:2px 0 4px}
.kb-meta{display:flex;justify-content:space-between;gap:6px;color:var(--muted);font-size:11.5px}.kb-load{display:grid;grid-template-columns:160px 1fr 140px;gap:10px;align-items:center;font-size:13px;margin:6px 0}
.kb-moves{margin:6px 4px 2px;font-size:11.5px;color:var(--ink2);line-height:1.35}.kb-bar{height:10px;background:var(--chip);border-radius:6px;overflow:hidden}.kb-bar i{display:block;height:100%;background:var(--accent)}
.kb-col>.note{color:var(--ink2)}.kb-card:focus-visible{outline:2px solid var(--accent);outline-offset:1px}
.kb-card:focus::after{content:attr(title);display:block;margin-top:6px;font:11.5px/1.35 ui-monospace,monospace;color:var(--ink2);overflow-wrap:anywhere}
@media (max-width:620px){.kb-load{grid-template-columns:minmax(0,1fr) minmax(0,1fr)}.kb-load .note{grid-column:1/-1;margin:0}}
"""


def html_(b):
    """The board and the owners' load -> HTML, or "" when no client has a plan."""
    head = '<div class="bh"><h2>Work board</h2><small>every client\'s plan, by stage</small></div>'
    notes = "".join(f'<p class="note" style="margin:8px 0 0">{e(n).replace("`marmalade agency run`", "<code>marmalade agency run</code>")}</p>' for n in _notes(b))
    if not any(b["columns"].values()):
        return f'{head}<p class="note">No active client has a plan yet. Run <code>marmalade agency run</code> to scan them and make one.</p>{notes}'
    cols = []
    for key, label in COLUMNS:
        cards = b["columns"][key]
        body = "".join(f'<div class="kb-card" tabindex="0" role="group" title="{e(x["command"])}"><div class="kb-meta"><span>{e(x["client"])}</span><span>~{x["effort"]:g}h</span></div>'
                       f'<b>{e(x["title"])}</b>{f'<div class="kb-meta" style="margin:-2px 0 4px">{e(x["waits_on"])}</div>' if x.get("waits_on") else ""}<div class="kb-meta"><span class="chip">{e(x["result"] or x["kind_label"])}</span><span>{e(x["owner"])}</span></div></div>'
                       for x in cards[:15])
        more = f'<p class="note" style="margin:4px">and {len(cards) - 15} more</p>' if len(cards) > 15 else ""
        moves = f'<p class="kb-moves">Moves on: {e(MOVES[key])}</p>' if cards else ""
        cols.append(f'<div class="kb-col"><h3><span>{e(label)}</span><span>{len(cards)}</span></h3>{body or "<p class=note style=margin:4px>Nothing here.</p>"}{more}{moves}</div>')
    top = max([o["hours"] for o in b["owners"]] + [1])
    load = "".join(f'<div class="kb-load"><span>{e(o["owner"])}</span><div class="kb-bar"><i style="width:{o["hours"] / top * 100:.0f}%"></i></div>'
                   f'<span class="note">~{o["hours"]:g}h · {o["doing"]} doing, {o["next"]} next</span></div>' for o in b["owners"])
    return (f'<style>{CSS}</style>{head}<p class="note">Every client\'s plan on one board: each client\'s three most valuable open actions, '
            f'what is being done, what waits on someone else or on the answers, and what was proven or closed in the last 30 days. Hover, tap or tab to '
            f'a card for its exact command. Efforts are rough hours by kind of work.</p><div class="kb">{"".join(cols)}</div>'
            + (f'<h3 style="margin:18px 0 6px;font-size:14px">Load by owner</h3><p class="note" style="margin:0 0 6px">Rough hours each owner has doing, plus each client\'s top 3 next. Their full plans hold more.</p><div class="card">{load}</div>' if b["owners"] else "")
            + notes)
