"""`marmalade agency pitch prospect.com`: a one-page snapshot of a prospect's place in AI answers, for a sales call.

It sets the prospect up as a small project under pitches/ (its competitors and questions drafted from its home page),
asks 10 of the questions in a first look, checks whether AI bots can read the site, and writes snapshot.html under the
agency's brand, with snapshot.json for HQ. Through Treg it costs about what a first look costs; through a coding agent
on this machine it costs nothing beyond that agent's plan. Run again, it rebuilds the page from what is stored, free.
"""
import datetime
import html
import json
import sys

from .. import build, cli, config, draft, engines, metrics, report, research, scan
from . import workspace

e = html.escape
SNAPSHOT, DATA = "snapshot.html", "snapshot.json"
QUESTIONS = 10


def run(args, root, agency, how, ok_to_spend):
    site = config._dom(args.target)
    folder = root / workspace.PITCHES / workspace.slug(site)
    if (folder / config.CONFIG).exists() and (folder / config.DB).exists() and _answered(folder):
        print(f"{site} was pitched before: rebuilding its snapshot from the stored answers, free. Delete {folder.as_posix()}/ to ask again.")
        return _finish(args, agency, folder)
    if not how:
        raise SystemExit("A snapshot needs answers, so it needs a way to ask: put TREG_TOKEN in .env, or use the coding agent on this machine "
                         "with --engine claude_code (or codex, gemini_cli).")
    if how == "treg":
        price = f"about {cli._usd(cli._first_look_price() + 0.005)} through Treg"
        where = "ChatGPT, Google AI Overviews and Perplexity"
    else:
        price = f"on your own {engines.ENGINES[how]['label']} plan, with no Treg cost, in a few minutes"
        where = engines.ENGINES[how]["label"]
    print(f"Snapshot of {site}: its competitors and questions drafted from its home page, then {QUESTIONS} questions on {where}, {price}.")
    if not ok_to_spend(args, "Make it now?", f"marmalade agency pitch {args.target}" + (f" --engine {how}" if how != "treg" else "")
                       + (f" --vs {args.vs}" if args.vs else "")):
        return 0
    page = draft.read_site(site)
    try:
        drafted, _ = draft.draft(page, agent=how) if how != "treg" else draft.draft(page)
    except draft.AgentFailed as err:
        raise SystemExit(f"{engines.ENGINES[how]['label']} gave no answer: {err}") from None
    except engines.TregError as err:
        print(err, file=sys.stderr)
        return 1
    if not drafted:
        raise SystemExit("The draft could not be read as competitors and questions. Run it again to try once more.")
    if args.vs:
        rival = config._dom(args.vs)
        if all(config._dom(r.domain) != rival for r in drafted["rivals"]):
            drafted["rivals"].insert(0, config.Brand(draft.site_label(rival), rival))
    folder.mkdir(parents=True, exist_ok=True)
    draft.write_project(folder, page, drafted, engines_=[how] if how != "treg" else None)
    cfg, conn = config.load(folder), config.db(folder)
    try:
        look = build.first_look(cfg)
        judge = bool(cfg.judge) and bool(cli._keys(cfg, look, cfg.judge))
        print("Asking now.", flush=True)
        scan.run(cfg, conn, look, judge, n=QUESTIONS, log=lambda s: None, progress=cli._progress(sys.stdout))
        try:
            research.save_audit(conn, research.audit_site(site))
        except Exception as err:  # noqa: BLE001  (a site that refuses the check leaves that part out, not the snapshot)
            print(f"The site check did not run: {err}", file=sys.stderr)
        research.write_plan(conn, cfg)
    except engines.TregError as err:
        print(err, file=sys.stderr)
        return 1
    finally:
        conn.close()
    return _finish(args, agency, folder)


def _answered(folder):
    conn = config.db(folder)
    try:
        return conn.execute("select 1 from answers where answered = 1 limit 1").fetchone() is not None
    finally:
        conn.close()


def _finish(args, agency, folder):
    cfg, conn = config.load(folder), config.db(folder)
    try:
        if not conn.execute("select 1 from answers where answered = 1 limit 1").fetchone():
            print("No answer came back, so there is no snapshot yet. Run it again later.")
            return 1
        m = metrics.compute(conn, cfg, 30)
        site = config.rows(conn, "select * from site order by ok, key")
        actions = [a for a in research.plan(conn) if a["status"] == "open"]
    finally:
        conn.close()
    data = summarise(cfg, m)
    config.write_private(folder / DATA, json.dumps(data, indent=1))
    path = folder / SNAPSHOT
    config.write_private(path, render(cfg, m, site, actions, workspace.brand_for(folder) or {}, agency))
    print(f"{data['name']} was named in {data['named']} of {data['answers']} answers" + (f"; AI named {data['leader']} most often." if data.get("leader") else "."))
    print(f"Snapshot: {cli._green(path.resolve().as_posix())}")
    if getattr(args, "open", False) and cli._open_report(path):
        print("Opened it in your browser.")
    return 0


def summarise(cfg, m):
    """The snapshot's numbers -> dict (snapshot.json, which HQ lists)."""
    me = m["me"]
    rivals = sorted((b for b in m["board"] if not b.get("own")), key=lambda b: -b["visibility"])
    return {"domain": cfg.brand.domain, "name": cfg.brand.name, "day": m.get("to") or datetime.date.today().isoformat(),
            "answers": me["answers"], "named": me["named"], "visibility": round(me["visibility"], 4),
            "leader": rivals[0]["brand"] if rivals and rivals[0]["visibility"] > 0 else None,
            "leader_visibility": round(rivals[0]["visibility"], 4) if rivals else None,
            "engines": {s["engine"]: {"answers": s["answers"], "named": s["named"]} for s in m["engines"]}}


CSS = """
.pitch-top{display:flex;align-items:center;justify-content:space-between;gap:16px;flex-wrap:wrap;margin:0 0 18px}
.pitch-top img{max-height:40px;max-width:220px}.agency{font-size:20px;font-weight:700}
.cta{border:2px solid var(--accent);border-radius:12px;padding:16px 20px;margin:28px 0 8px}.cta b{font-size:17px}
body{overflow-wrap:break-word}
"""


def render(cfg, m, site, actions, brand, agency):
    """The snapshot as one HTML page -> str. English: it is the agency's own sales document."""
    me, pct = m["me"], report.pct
    name = e(cfg.brand.name)
    rivals = sorted((b for b in m["board"] if not b.get("own")), key=lambda b: -b["visibility"])
    named_rivals = [b for b in rivals if b["visibility"] > 0][:3]
    accent = f":root{{--accent:{brand['colour']}}}" if brand.get("colour") else ""
    h = [f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
         f'<title>{name} and AI search</title><style>{report.CSS}{CSS}{accent}</style></head><body><main>',
         '<div class="pitch-top">' + (f'<img src="{brand["logo"]}" alt="{e(agency.name)}">' if brand.get("logo") else f'<span class="agency">{e(agency.name)}</span>')
         + f'<span class="note">Prepared for {name}</span></div>',
         f"<h1>{name} and AI search</h1>"]
    if me["named"]:
        lead = f"{name} was named in {me['named']} of {me['answers']} AI answers to questions its buyers ask ({pct(me['visibility'])})."
    else:
        lead = f"{name} was not named in any of {me['answers']} AI answers to questions its buyers ask."
    if named_rivals:
        lead += " AI named " + ", ".join(f"{e(b['brand'])} in {pct(b['visibility'])}" for b in named_rivals) + " of them."
    h.append(f'<p class="headline">{lead}</p>')
    h.append('<div class="tiles">' + "".join(
        f'<div class="tile"><div class="k">{e(engines.ENGINES.get(s["engine"], {}).get("label", s["engine"]))}</div><div class="v">{s["named"]} of {s["answers"]}</div>'
        f'<div class="d">answers named {name}</div></div>' for s in m["engines"]) + "</div>")
    h.append('<h2>Who AI recommends instead</h2><div class="card scroll"><table><tr><th>Brand</th><th class="n">Named in</th></tr>'
             + "".join(f'<tr><td>{e(b["brand"])}{" <b>(you)</b>" if b.get("own") else ""}</td><td class="n">{pct(b["visibility"])}</td></tr>'
                       for b in sorted(m["board"], key=lambda b: -b["visibility"])[:6]) + "</table></div>")
    h.append('<h2>The questions we asked</h2><div class="card scroll"><table><tr><th>Question</th><th class="n">Named you</th><th>Named most</th></tr>')
    for t in m.get("prompts") or []:
        if not isinstance(t, dict) or not t.get("answers"):
            continue
        named_n = round((t.get("visibility") or 0) * t["answers"])
        h.append(f'<tr><td class="wrap">{e(report.as_written(t.get("prompt") or ""))}</td><td class="n">{named_n} of {t["answers"]}</td>'
                 f'<td>{e(t.get("winner") or "-")}</td></tr>')
    h.append("</table></div>")
    top = [a for a in actions if a["kind"] in ("write", "fix", "listing", "thread", "setup")][:3]
    if top:
        h.append("<h2>Three things that would change this</h2><ol>" + "".join(f'<li><b>{e(report.as_written(a["title"]))}</b><br><span class="note">{e(a["why"])}</span></li>'
                                                                       for a in top) + "</ol>")
    if site:
        h.append('<h2>Can AI read the site?</h2><div class="card scroll"><table><tr><th>Check</th><th>What we found</th><th>Result</th></tr>' + "".join(
            f'<tr><td>{e(report.SITE_CHECKS.get(r["key"], r["key"]))}</td><td class="wrap">{e(r["detail"])}</td>'
            f'<td>{"<span class=\"chip good\">Fine</span>" if r["ok"] else "<span class=\"chip bad\">Fix</span>"}</td></tr>' for r in site) + "</table></div>")
    contact = f" {e(brand['contact'])}" if brand.get("contact") else ""
    h.append(f'<div class="cta"><b>{e(agency.name)} can help get {name} named.</b><div class="note">The work is the pages above, done in order and checked against the same '
             f"questions every week.{contact}</div></div>")
    how = ", ".join(sorted({engines.ENGINES.get(s["engine"], {}).get("label", s["engine"]) for s in m["engines"]}))
    made = "" if brand.get("whitelabel") else f' Made with <a href="{report.REPO}">Marmalade</a>.'
    h.append(f'<footer>Asked on {e(metrics.date_text(m["to"])) if m.get("to") else "one day"}, on {e(how)}. AI answers change from one run to the next, '
             f"so this is one snapshot, not a verdict.{made}</footer></main></body></html>")
    return "".join(h)
