"""The work the command line and the MCP server share, so neither drifts from the other.

`cli.py` and `mcp.py` both import from here and never from each other: this module is the one place a report is
written, the setup check is built and a site address is read. It imports no command and no tool.
"""
import math
import os
import shlex
from pathlib import Path

from . import benchmark, build, config, connect, demand, engines, metrics, notify, ready, report, research, scan

REPORT = "marmalade-report.html"
DOCS = "https://github.com/AlexjComeau/marmalade/blob/main/docs/"      # the guides are not installed with the package
HOW_TO_SHOW = ("One self-contained HTML page that loads nothing from the network. If your interface can show an interactive page "
               "(an artifact, a canvas, a preview pane), show it there. Otherwise attach the file, or open it in the browser, and say where it is.")


def plural(n, word):
    """1 question, 2 questions."""
    return f"{n:,} {word}" + ("" if n == 1 else "s")


def write_report(cfg, conn, days, is_demo=False):
    m = metrics.compute(conn, cfg, days, with_picks=True)
    site = config.rows(conn, "select * from site order by ok, key")
    path = Path(cfg.root) / REPORT
    from . import workbench
    from .agency import workspace  # a client folder inside an agency workspace carries the agency's brand
    brand = workspace.brand_for(cfg.root)
    config.write_private(path, report.render(m, research.plan(conn), site, demo=is_demo, title=cfg.report_title, lang=cfg.report_language,
                                             brand=brand, letter_for=None if brand else plan_letter(cfg, conn), made=workbench.made(cfg.root)))
    return path, m


def plan_letter(cfg, conn):
    """The email on a "Get listed" card of the report -> a function of the action. The report is written without
    fetching anything, so the email comes from the stored answers alone and says to check the page first;
    `marmalade draft ID` reads the page and writes the fuller one."""
    from . import letters

    def letter(action):
        d = letters.for_action(conn, cfg, action, get=lambda url: (0, ""))
        return d and {**d, "to": d["to"] or "the page's author (check first that the page does not already name you)"}
    return letter


def report_card(cfg, conn, days, path, m):
    """The report as a dict an agent can show beside the page: the headline, the numbers with their noise band, the
    leaderboard, alerts, the next steps with their prices, and where the page is (shared by `report --json` and the MCP server)."""
    actions = research.plan(conn)
    return {"brand": m["brand"], "days": days, "from": m["from"], "to": m["to"], "answers": m["answers"],
            "report": path.resolve().as_posix(), "bytes": path.stat().st_size, "how_to_show": HOW_TO_SHOW,
            "headline": report.headline(m), "covers": report.covers(m), "lines": report.summary_lines(m, actions) if m["answers"] else [],
            "me": m["me"], "stability": m["stability"], "board": m["board"], "engines": m["engines"], "alerts": m["alerts"], "alert_items": m["alert_items"],
            "untracked": m["untracked"][:5], "next": build.next_steps(conn, cfg, 3), "cost": m["cost"]}


def scored_questions(cfg):
    """The questions that count toward the scores: not paused, and not kept out for naming a tracked brand."""
    from . import score
    return [p for p in cfg.prompts if not p.get("paused") and score.why_left_out(p["text"], p["persona"], cfg) is None]


def keys_missing(cfg):
    """The keys this project's engines need that are not set -> [(variable, where it is from)]. Engines asked through
    Treg need TREG_TOKEN, engines named api:MODEL need the router's key, coding agents need neither."""
    names = [e for e in cfg.engines if e in engines.ENGINES]
    out = []
    if engines.needs_treg(names, cfg.judge, cfg.router) and not os.environ.get("TREG_TOKEN"):
        out.append(("TREG_TOKEN", "https://treg.to"))
    if any(engines.ENGINES[e].get("router") for e in names) and not engines.router_ready(cfg.router):
        out.append((engines.router_of(cfg.router)["key_env"], engines.router_host(cfg.router)))
    return out


def router_data(cfg):
    """The router as `doctor` shows it, or None when no engine is asked through one."""
    own = [e for e in cfg.engines if e in engines.ENGINES and engines.ENGINES[e].get("router")]
    if not own:
        return None
    r = engines.router_of(cfg.router)
    return {"host": engines.router_host(r), "key_env": r["key_env"], "key": bool(engines.router_key(r)), "local": engines.router_local(r),
            "search": engines.router_searches(r), "search_asked": r["search"], "engines": own, "est": engines.est(own[0], r),
            "surface": r["surface"]}


def status_data(cfg, conn):
    """Where the project stands, and the one command to run next -> dict (shared by `status --json` and MCP)."""
    last = metrics.last_scan(conn)
    under_way = scan.running(conn)
    out = {"brand": cfg.brand.name, "questions": len(cfg.prompts), "scored_questions": len(scored_questions(cfg)),
           "competitors": len(cfg.competitors), "engines": list(cfg.engines), "unknown_engines": [e for e in cfg.engines if e not in engines.ENGINES],
           "last_scan": last, "running": under_way, "partial": bool(under_way), "visibility": None, "citation": None, "answers": 0, "alerts": [], "next": None}
    if not last:
        missing = keys_missing(cfg)
        out["keys_missing"] = [name for name, _ in missing]
        look = build.first_look(cfg)
        real = not config.has_placeholders(cfg) and cfg.brand.domain != "example.com"           # questions worth asking someone
        # no Treg key, a coding agent here, and real questions to ask it: the first look needs no key
        on_agent = (bool(missing) and missing[0][0] == "TREG_TOKEN" and bool(look) and engines.local_engines(look) == list(look) and real
                    and bool(cfg.prompts))                                    # with no question yet there is nothing to look at
        if not missing or on_agent or not cfg.prompts:                       # adding the first question needs no key
            out["next"] = build.next_steps(conn, cfg, 1)[0]
            if on_agent:
                out["first_look"] = {"command": build.first_look_command(cfg), "on": [engines.ENGINES[e]["label"] for e in look]}
        elif missing[0][0] == "TREG_TOKEN" and real:                  # no key and no agent: the free way first, not the key
            out["next"] = {"step": "Take a first look by hand",
                           "why": f"{build.UNASKED} {build.BY_HAND}, with no key {build.BY_HAND_MCP}. A Treg key (from https://treg.to) asks the apps for "
                                  "you: run `marmalade start` in your own terminal, or put TREG_TOKEN=... in .env here yourself.",
                           "command": "marmalade paste", "action": None, "paid": False}
        elif missing[0][0] == "TREG_TOKEN":
            out["next"] = {"command": "marmalade start", "step": "Add a Treg key (from https://treg.to). Run this in your own terminal, or put TREG_TOKEN=... in .env here yourself", "paid": False}
        else:
            out["next"] = {"command": "marmalade doctor", "paid": False,
                           "step": f"Put {missing[0][0]}=... in .env here. It is the key for {missing[0][1]}, the router your {engines.ROUTER}MODEL engines are asked through"}
        return out
    m = metrics.compute(conn, cfg, 30)
    out.update(visibility=m["me"]["visibility"], citation=m["me"]["citation"], answers=m["answers"], alerts=m["alerts"], alert_items=m["alert_items"])
    step = build.next_steps(conn, cfg, 1)
    out["next"] = step[0] if step else None
    return out


def markets(cfg):
    """Every country and language the live questions are asked in, the project's first -> [{"country", "language", "questions"}]."""
    count = {}
    for p in cfg.prompts:
        if not p.get("paused"):
            k = (p["country"], p["language"])
            count[k] = count.get(k, 0) + 1
    home = (cfg.country.upper(), cfg.language.lower())
    return [{"country": c, "language": l_, "questions": n} for (c, l_), n in sorted(count.items(), key=lambda kv: (kv[0] != home, kv[0]))]


def doctor_data(cfg, conn):
    """The setup check -> dict (shared by `doctor`, `doctor --json` and the MCP server)."""
    n, est = scan.estimate(cfg)
    look_n, look = scan.estimate(cfg, build.first_look(cfg), 10)
    route = engines.judge_route(cfg.router)
    scored = scored_questions(cfg)
    notes = []
    if cfg.brand.name == "Your Product" or cfg.brand.domain == "example.com":
        notes.append(f"{config.CONFIG} still has the template's placeholders. Put in your own name, domain and questions before a paid scan.")
    elif config.has_placeholders(cfg):
        notes.append(f"{config.CONFIG} still has the template's placeholder question. `marmalade init --site {shlex.quote(cfg.brand.domain)}` drafts about 25 questions "
                     "buyers ask in its place. That is one paid call, under a cent. Or `marmalade suggest` prints a brief for your agent to write them.")
    if not cfg.competitors:
        notes.append("No competitors listed, so the leaderboard will only show you. `marmalade discover` finds them after a scan.")
    hosts = {}
    for c in cfg.competitors:
        if c.domain and "/" not in c.domain:
            hosts.setdefault(c.domain, []).append(c.name)
    for host, names in hosts.items():
        if len(names) > 1:                      # two products of one vendor: every page on its site would count for both
            notes.append(f"{' and '.join(names)} share the site {host}, so every page on it counts as a citation of each. Give each its own part "
                         f'of the site under its [[competitor]] entry, such as path = "/products/{names[0].lower().split()[0]}".')
    if len(scored) < 10:
        notes.append(f"Only {plural(len(scored), 'scored question')}: the numbers will swing a lot. 20 to 50 is a good range.")
    if len(cfg.prompts) > len(scored):
        notes.append(f"Kept out of the scores because they are paused or name a tracked brand: {plural(len(cfg.prompts) - len(scored), 'question')}.")
    if len({p['topic'] for p in scored}) == 1 and len(scored) > 5:
        notes.append("Every question has the same topic. Give them topics and the report can show where you are weak.")
    if not cfg.brand.domain:
        notes.append("No domain set for your brand, so citations of your site cannot be counted and `marmalade audit` cannot run.")
    for e in engines.local_missing(cfg.engines):
        notes.append(f"{e} is in your engines, but the `{engines.LOCAL[e]['exe']}` command is not on this machine. Install it or take {e} out of engines.")
    if not cfg.judge:
        notes.append(f"{config.CONFIG} says judge = false, so answers are not graded. Grading checks which brand each answer means, how it describes "
                     f"each one, which it recommends and whether it gets your facts right. Set judge = true to turn it on. See {DOCS}judging.md.")
    d = demand.stored(conn)
    agents = connect.connected(cfg.root)
    return {"brand": cfg.brand.name, "domain": cfg.brand.domain, "competitors": len(cfg.competitors), "questions": len(cfg.prompts), "scored_questions": len(scored),
            "engines": list(cfg.engines), "repeats": cfg.repeats, "country": cfg.country, "language": cfg.language, "markets": markets(cfg),
            "niche": metrics.niche_terms(cfg)[0], "niche_found": metrics.niche_terms(cfg)[1],
            "scan": {"answers": n, "estimate": round(est, 4), "weekly_month": round(est * 4.3, 2), "daily_month": round(est * 30, 2),
                     "cap": cfg.max_cost, "over_cap": est > cfg.max_cost, "cap_to_set": math.ceil(est * 4) / 4 if est > cfg.max_cost else None,
                     "through": engines.paid_through(cfg.engines, cfg.judge, cfg.router)},
            "first_look": {"answers": look_n, "estimate": round(look, 4), "command": build.first_look_command(cfg),
                           "through": engines.paid_through(build.first_look(cfg), cfg.judge, cfg.router),
                           "free": engines.on_plan(build.first_look(cfg), cfg.judge, cfg.router),
                           "agent": engines.local_engines(build.first_look(cfg)) == list(build.first_look(cfg)),
                           "on": [engines.ENGINES[e]["label"] for e in build.first_look(cfg)]},
            "treg_token": bool(os.environ.get("TREG_TOKEN")), "treg_org": os.environ.get("TREG_ORG") or None,
            "treg_needed": engines.needs_treg(cfg.engines, cfg.judge, cfg.router), "keys_missing": [name for name, _ in keys_missing(cfg)],
            "router": router_data(cfg), "grading": {"on": bool(cfg.judge), "through": route, "host": engines.router_host(cfg.router) if route == "router" else None},
            "local_engines": {e: engines.local_ready(e) for e in engines.local_engines(cfg.engines)},
            "facts": bool(cfg.facts_text().strip()), "slack": bool(notify.webhook()), "channels": list(notify.webhooks()),
            "volume_checked": d["checked"] if d else None, "agents_connected": agents, "notes": notes}


AUDIT_LABELS = ready.LABELS


def audit_heading(site):
    return f"Can AI bots read {site}?"


def audit_groups(res):
    """The groups of checks in reading order -> [(title, [(key, ok, detail)])], with any check the score does not know."""
    found = ready.groups(res) + [("Other checks", [(k, ok, d) for k, (ok, d) in res.items() if k not in ready.CHECKS])]
    return [(title, rows) for title, rows in found if rows]


def audit_closing(site, res, kit=False):
    """The lines that close an audit: how many to fix, why the score is held, and the command that writes the fixes."""
    s = ready.score(res)
    skipped = sum(1 for ok, _ in res.values() if ok is None)
    fixes = sum(1 for ok, _ in res.values() if ok is not None and not ok)
    note = f" {skipped} could not be checked." if skipped else ""
    out = [f"{fixes} to fix.{note}" if fixes else f"Nothing to fix in what was checked.{note}" if skipped else "Nothing to fix: AI bots can read the site."]
    if s and s["capped_by"]:
        out.append(f"The score is held at {s['score']} until \"{AUDIT_LABELS[s['capped_by']]}\" is fixed: nothing else helps before that.")
    if fixes and not kit:                   # `kit`: this run is writing it
        out.append(f"`marmalade audit {ready.typed(site)} --kit DIR` writes every fix it can draft into one folder.")
    return out


def audit_text(site, res, project, kit=False):
    """The site audit as plain lines: the readiness score, then each group of checks, and beside each failure what to do
    and the command that drafts the fix when there is one."""
    step2 = ("" if project else f"\n\nThis check is free. Step 2 of 3: see which brands ChatGPT, Perplexity and Google's AI answers "
                                f"name when your buyers ask. `marmalade start {site}` sets it up and asks before it spends anything.")
    if res and all(ok is None for ok, _ in res.values()):    # turned away or down: say so once, judge nothing
        why = "; ".join(sorted({d.removeprefix("could not check: ") for _, d in res.values()}))
        return (f"Could not check {site}: {why}.\nThe site turned this check away or did not answer, so nothing was judged. "
                "Some sites refuse every automated request; others let it through later." + step2)
    s = ready.score(res)
    out = [audit_heading(site)] + ([f"AI-readiness: {s['score']} of 100", *benchmark.lines(res)] if s else [])
    for title, rows in audit_groups(res):
        out += ["", title]
        for key, ok, detail in rows:
            out.append(f"  {'SKIP' if ok is None else 'ok  ' if ok else 'FIX '}  {AUDIT_LABELS.get(key, key):<30} {detail}")
            if ok is not None and not ok:
                what, command = ready.title(key), ready.fix(key, site)
                if what or command:
                    out.append(f"        {'':<30} -> " + (f"{what}: `{command}`" if what and command else what or f"`{command}`"))
    return "\n".join(out + ["", *audit_closing(site, res, kit)]) + step2


def site_arg(raw, cmd):
    """A site as typed (https://www.Site.com/page?x) -> its host with www. kept, or stop. Public sites only. For `audit`,
    `llms-txt` and `identity`, a folder typed after the host with a slash at its end is kept (pages.example/tracker/), so the check
    reads the site where it lives; a pasted page address (site.com/pricing?ref=1) still means the site. A project page on
    github.io or gitlab.io (name.github.io/project) is kept with or without the slash."""
    raw = (raw or "").strip()
    free = cmd in ("audit", "llms-txt", "gate", "identity", "twins", "robots", "indexnow", "watch", "fix")     # the commands that need no project
    try:                                        # the host exactly as typed (www. kept), without a query, port or login
        site, section, project = config.site_parts(raw)
        if not (free or (project and cmd == "start")):      # a project to track keeps a folder only for a project page
            section = ""
    except ValueError:
        site, section = "", ""
    if not site or "." not in site:
        raise SystemExit(f"Name the site{' to check' if cmd == 'audit' else ''}, such as `marmalade {cmd} yoursite.com`"
                         + (", or run it in a project." if free else "."))
    if not research._public(f"https://{site}/"):
        raise SystemExit(f"{site} is a private or local address, or does not resolve from this machine. "
                         + ("The check reads public sites only." if cmd == "audit" else "Marmalade reads public sites only." if free else "Marmalade tracks public sites only."))
    return site + section
