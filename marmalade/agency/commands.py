"""`marmalade agency TASK`: Agency Mode's commands, run from an agency workspace.

Free tasks run straight away. A task that spends (drafting clients in `add`, a prospect `pitch`, the scans in `run`)
prints its price and, at a terminal, asks y/N first; run by an agent or a script it spends nothing unless `--yes`
says a person already agreed. `run` also keeps the monthly and per-client caps from agency.toml.
"""
import csv
import datetime
import json
import os
import sys
from pathlib import Path

from .. import cli, config, draft, engines, notify, research, scan, schedule, services
from . import hq, pitch, workspace

TASKS = cli.AGENCY_TASKS


def _n(n, word):
    return f"{n} {word}{'' if n == 1 else 's'}"


def _ok_to_spend(args, question, command):
    """A person's yes for a paid step: --yes, or a typed y at a terminal. Otherwise print the command and spend nothing."""
    if getattr(args, "yes", False):
        return True
    if cli._interactive(args):
        return cli._yes(question)
    print(f"Nothing was spent. To go ahead, run it with --yes once the person paying has agreed:\n  {command} --yes")
    return False


def handle(ctx):
    args = ctx.args
    task = args.task
    root = Path(ctx.root)
    if task == "setup":
        return _setup(args, root)
    if task == "init":
        return _init(args, root)
    if task == "demo":
        return _demo(args, root)
    if not (root / workspace.AGENCY).exists():
        found = workspace.find_root(root)
        raise SystemExit(f"No {workspace.AGENCY} here." + (f" The agency workspace is {found}: run it from there, or add -C {found}." if found
                                                            else " `marmalade agency init` starts an agency workspace in this folder."))
    agency = workspace.load(root)
    return {"add": _add, "pitch": _pitch, "deck": _deck, "prospects": _prospects, "run": _run, "hq": _hq, "board": _board, "monthly": _monthly, "portal": _portal, "doctor": _doctor, "schedule": _schedule}[task](args, root, agency)


def _portal(args, root, agency):
    """One page per client to send them, in portal/, with links that stay the same from run to run."""
    from . import portal
    rotate = []
    for want in args.rotate or []:
        hit = [c for c in agency.clients if want.lower() in (c.folder.lower(), Path(c.folder).name.lower(), c.name.lower())]
        if not hit:
            raise SystemExit(f"No client {want!r} in {workspace.AGENCY}. Use its folder or its name.")
        rotate += [c.folder for c in hit]
    base = portal.settings(root, args.url).get("base_url")
    made = portal.build(agency, rotate)
    if not made:
        print("No active client has a project yet. `marmalade agency add SITE` sets one up.")
        return 1
    for c, key, _ in made:
        link = f"{base}/{key}/" if base else f"portal/{key}/index.html"
        print(f"  {c.name:<28} {link}" + ("   (new link)" if c.folder in rotate else ""))
    print(f"Wrote {_n(len(made), 'client page')} in {cli._green((root / 'portal').resolve().as_posix())}.")
    print("Put the portal folder on any static host and send each client their link. A link is unlisted, not secret: "
          "anyone who has it can open it. `--rotate CLIENT` gives a client a new one." + ("" if base else " Add --url ADDRESS to print full links."))
    return 0


def _monthly(args, root, agency):
    """Every active client's monthly report, in its folder and together under monthly/YYYY-MM/ in the workspace."""
    from .. import monthly
    from ..report import pct
    brand = workspace.brand_for(root)
    done, skipped, out_dir = [], [], None
    for c in agency.clients:
        if c.status != "active":
            continue
        if not (c.path / config.CONFIG).exists():
            skipped.append(f"{c.name} (no project in {c.folder})")
            continue
        cfg, conn = config.load(c.path), config.db(c.path)
        try:
            d = monthly.build(conn, cfg, args.month)
        finally:
            conn.close()
        if not d["m"]["answers"]:
            skipped.append(f"{c.name} (no answers in {d['label']})")
            continue
        out_dir = root / "monthly" / d["month"]
        out_dir.mkdir(parents=True, exist_ok=True)
        page = monthly.render(d, brand)
        (c.path / f"marmalade-monthly-{d['month']}.html").write_text(page, encoding="utf-8", newline="\n")
        path = out_dir / f"{Path(c.folder).name}.html"
        path.write_text(page, encoding="utf-8", newline="\n")
        made = monthly.pdf(path) if args.pdf else None
        done.append((c.name, d, made))
    if not done:
        print("No active client has a project to report on." + (" Skipped: " + "; ".join(skipped) if skipped else ""))
        return 1
    for name, d, made in done:
        m = d["m"]
        print(f"  {name:<28} {d['label']}: visibility {pct(m["me"]["visibility"])}, {len(d['shipped'])} shipped" + (f", {made.name}" if made else ""))
    if args.pdf and not any(made for _, _, made in done):
        print("No Chrome, Edge, Chromium or Brave found to print PDFs. Open each HTML file and print it to PDF from your browser.")
    for s in skipped:
        print(f"  Skipped {s}.")
    print(f"Monthly reports for {_n(len(done), 'client')}: {cli._green(out_dir.resolve().as_posix())}")
    return 0


def _init(args, root):
    name = args.name or args.target or "Your Agency"
    written = workspace.init(root, name)
    print(f"Agency Mode is set up for {name} in {'this folder' if str(root) == '.' else root}: {', '.join(written)}.")
    print("Next:\n  1. Put your logo, colour and contact in agency.toml, so client reports carry your brand.\n"
          "  2. Add clients: `marmalade agency add theirsite.com`, or a CSV of sites with `marmalade agency add clients.csv`.\n"
          "  3. Win one: `marmalade agency pitch prospect.com` makes a one-page snapshot for a sales call.\n"
          "  4. `marmalade agency hq --open` shows the whole book.")
    return 0


def _rows(target):
    """The clients to add: one site, or a CSV whose columns include domain (and optionally name, owner, retainer, renews)."""
    if target.lower().endswith(".csv"):
        try:
            with open(target, newline="", encoding="utf-8-sig") as f:
                rows = [{(k or "").strip().lower(): (v or "").strip() for k, v in r.items()} for r in csv.DictReader(f)]
        except FileNotFoundError:
            raise SystemExit(f"There is no file {target}.") from None
        out = [r for r in rows if r.get("domain") or r.get("site")]
        if not out:
            raise SystemExit(f"{target} has no domain column with sites in it. Its first line should name the columns: domain, name, owner, retainer, renews.")
        return [dict(r, domain=r.get("domain") or r.get("site")) for r in out]
    return [{"domain": d.strip()} for d in target.split(",") if d.strip()]     # one site, or several separated by commas


def _how(args):
    """How drafting will be paid for: 'treg', a coding agent's name, or None (nothing drafted, placeholder questions)."""
    agent = getattr(args, "engine", None)
    if agent:
        if not engines.local_ready(agent):
            raise SystemExit(f"The `{engines.LOCAL[agent]['exe']}` command is not on this machine.")
        if engines.local_signed_in(agent) is False:
            raise SystemExit(f"{engines.ENGINES[agent]['label']} is on this machine but not signed in. Run `{engines.LOCAL[agent]['exe']}` once and sign in.")
        return agent
    return "treg" if os.environ.get("TREG_TOKEN") else None


def _add(args, root, agency):
    if not args.target:
        raise SystemExit("Name a site or a CSV: `marmalade agency add theirsite.com` or `marmalade agency add clients.csv`.")
    rows = _rows(args.target)
    have = {c.path for c in agency.clients}
    todo = []
    for r in rows:
        site = config._dom(r["domain"])
        folder = f"{workspace.CLIENTS}/{workspace.slug(site)}"
        if (root / folder).resolve() in have or (root / folder / config.CONFIG).exists():
            print(f"{site}: already a client ({folder}), left as it is.")
            continue
        todo.append((site, folder, r))
    if not todo:
        return 0
    how = _how(args)
    if how == "treg":
        cost = f"one call each through Treg, under a cent each, so under {cli._usd(0.01 * len(todo))} for {_n(len(todo), 'client')}"
    elif how:
        cost = f"{engines.ENGINES[how]['label']} drafts each one on your own plan, with no Treg cost"
    else:
        cost = None
    if cost:
        print(f"Adding {_n(len(todo), 'client')}: " + ", ".join(s for s, _, _ in todo) + ".")
        print(f"Each one's competitors and about 25 questions are drafted from its home page: {cost}.")
        if not _ok_to_spend(args, "Draft them now?", f"marmalade agency add {args.target}" + (f" --engine {how}" if how != "treg" else "")):
            return 0
    else:
        print("No TREG_TOKEN and no --engine, so nothing is drafted: each client gets its home page's name and one placeholder question "
              "to replace (`marmalade -C clients/NAME suggest` prints a brief for your agent).")
    for site, folder, r in todo:
        page = draft.read_site(site)
        drafted = None
        if how:
            try:
                drafted, _ = draft.draft(page, agent=how) if how != "treg" else draft.draft(page)
            except draft.AgentFailed as err:
                print(f"{site}: {engines.ENGINES[how]['label']} gave no answer ({err}). Set up with its home page only.")
            except engines.TregError as err:
                print(f"{site}: {err}", file=sys.stderr)
                return 1
        (root / folder).mkdir(parents=True, exist_ok=True)
        draft.write_project(root / folder, page, drafted, engines_=[how] if how and how != "treg" else None)
        renews = None
        if r.get("renews"):
            try:
                renews = datetime.date.fromisoformat(r["renews"])
            except ValueError:
                print(f"{site}: renews {r['renews']!r} is not YYYY-MM-DD, left empty.")
        try:
            retainer = float(r.get("retainer") or getattr(args, "retainer", 0) or 0)
        except ValueError:
            retainer = 0.0
        one = len(rows) == 1 and not args.target.lower().endswith(".csv")
        workspace.add_client(root, folder, r.get("name") or (one and getattr(args, "name", None)) or page["name"] or site, owner=r.get("owner") or getattr(args, "owner", "") or "",
                             retainer=retainer, renews=renews or getattr(args, "renews", None))
        what = f"{_n(len(drafted['rivals']), 'competitor')} and {_n(len(drafted['prompts']), 'question')} drafted" if drafted else "set up from its home page"
        print(f"{site}: {folder}, {what}.")
    print("Read each client's marmalade.toml and fix anything wrong, then `marmalade agency run` takes everyone's first scan.")
    return 0


def _pitch(args, root, agency):
    if not args.target:
        raise SystemExit("Name the prospect's site: `marmalade agency pitch prospect.com`.")
    return pitch.run(args, root, agency, _how(args), _ok_to_spend)


def _board(args, root, agency):
    """Every active client's plan as one board, with each owner's load, free. The same board sits in HQ."""
    from . import board
    b = board.collect(agency)
    if args.json:
        print(json.dumps(b, indent=2))
    else:
        print(board.text(b))
    return 0


def _deck(args, root, agency):
    """Six slides from a pitched prospect's answers, free."""
    from .. import monthly
    from . import deck
    if not args.target:
        raise SystemExit("Name the prospect's site: `marmalade agency deck prospect.com` (pitch it first with `marmalade agency pitch prospect.com`).")
    path, d = deck.write(root, args.target, args.price)
    print(f"Wrote six slides for {d['cfg'].brand.name}" + (f"; AI names {d['leader']} most." if d.get("leader") else ".")
          + ("" if args.price else " Add --price \"$1,500 a month\" to put your retainer on the last slide."))
    if args.pdf:
        out = monthly.pdf(path)
        print(f"Wrote {out.name}." if out else "No Chrome, Edge, Chromium or Brave found to print the PDF. Open it and print to PDF from your browser.")
    print(f"Deck: {cli._green(path.resolve().as_posix())} (arrow keys move between slides)")
    if args.open and cli._open_report(path):
        print("Opened it in your browser.")
    return 0


def _prospects(args, root, agency):
    from . import prospects
    if not args.target:
        raise SystemExit('Name the category: `marmalade agency prospects "dentist" --city Austin`.')
    return prospects.run(args, root, agency, _how(args), _ok_to_spend)


def _plan_run(root, agency, today=None, only=None):
    """What `agency run` would ask, client by client, inside the caps -> (rows, total). Each row: client, n, est, spent, skip.
    `only` limits it to those client folders (setup's first scan of new clients)."""
    rows, left = [], max(0.0, agency.monthly_cap - _agency_spend(agency, today))
    for c in agency.clients:
        if c.status != "active" or (only is not None and c.folder not in only):
            continue
        row = {"client": c, "n": 0, "est": 0.0, "spent": 0.0, "skip": ""}
        try:
            cfg = config.load(c.path)
            conn = config.db(c.path)
        except SystemExit as err:
            row["skip"] = str(err).strip().splitlines()[0][:120]
            rows.append(row)
            continue
        try:
            row["spent"] = workspace.spend_this_month(conn, today)
            n, est = scan.estimate(cfg, conn=conn, today=today)
            row.update(n=n, est=est)
            if config.has_placeholders(cfg):
                row["skip"] = "still has the template's placeholder question"
            elif engines.needs_treg(cfg.engines, cfg.judge, cfg.router) and not os.environ.get("TREG_TOKEN"):
                row["skip"] = "no TREG_TOKEN for its engines"
            elif not n:
                row["skip"] = "nothing to ask"
            elif row["spent"] + est > agency.per_client_cap:
                row["skip"] = f"over its cap: {cli._usd(row['spent'])} spent this month, this scan about {cli._usd(est)}, cap {cli._usd(agency.per_client_cap)}"
            elif est > left:
                row["skip"] = f"over the agency's monthly cap: {cli._usd(left)} left this month"
            else:
                left -= est
        finally:
            conn.close()
        rows.append(row)
    return rows, sum(r["est"] for r in rows if not r["skip"])


def _agency_spend(agency, today=None):
    total = 0.0
    for c in agency.clients:
        if (c.path / config.DB).exists():
            conn = config.db(c.path)
            try:
                total += workspace.spend_this_month(conn, today)
            finally:
                conn.close()
    return total


def _run(args, root, agency, only=None):
    rows, total = _plan_run(root, agency, only=only)
    go = [r for r in rows if not r["skip"]]
    for r in rows:
        print(f"  {r['client'].name}: " + (f"skipped, {r['skip']}" if r["skip"] else f"{cli._answers(r['n'])}, about {cli._usd(r['est'])}"))
    if not go:
        print("No client to scan.")
        return 0
    print(f"{_n(len(go), 'client')} to scan, about {cli._usd(total)} in all (caps: {cli._usd(agency.per_client_cap)} a client, "
          f"{cli._usd(agency.monthly_cap)} a month for the agency).")
    if not _ok_to_spend(args, f"Scan them for about {cli._usd(total)}?", "marmalade agency run"):
        return 0
    failed = 0
    for r in go:
        c = r["client"]
        cfg, conn = config.load(c.path), config.db(c.path)
        try:
            judge = bool(cfg.judge) and bool(cli._keys(cfg, None, cfg.judge))
            print(f"{c.name}: asking now.", flush=True)
            scan.run(cfg, conn, None, judge, log=lambda s: None, progress=cli._progress(sys.stdout))
            cli._audit_if_stale(cfg, conn)
            research.write_plan(conn, cfg)
            services.write_report(cfg, conn, 30)
        except engines.TregError as err:
            print(f"{c.name}: {err}", file=sys.stderr)
            failed += 1
        finally:
            conn.close()
    data = hq.collect(agency)
    path = hq.write(agency, data)
    print(f"HQ: {cli._green(path.resolve().as_posix())}")
    if (root / "portal-keys.json").exists():             # a portal already set up stays current after every run
        from . import portal
        portal.build(agency)
        print("Client portal pages refreshed.")
    if getattr(args, "notify", False):
        _notify(data)
    return 1 if failed else 0


def _notify(data):
    """Post HQ's summary to every channel with a webhook in the workspace's .env -> the channels that took it."""
    hooks = notify.webhooks()
    if not hooks:
        print("No webhook is set, so nothing was posted. Put MARMALADE_SLACK_WEBHOOK (or DISCORD, TEAMS) in .env here.")
        return []
    sent = []
    for kind, url in hooks.items():
        try:
            notify.post(url, hq.summary(data), kind=kind)
            sent.append(kind)
        except SystemExit as err:
            print(f"Not posted to {notify.LABELS[kind]}. {err}", file=sys.stderr)
    if sent:
        print("Posted HQ's summary to " + ", ".join(notify.LABELS[k] for k in sent) + ".")
    return sent


def _hq(args, root, agency):
    data = hq.collect(agency)
    path = hq.write(agency, data)
    if args.json:
        print(json.dumps(data, indent=1, default=str))
        return 0
    print(hq.summary(data))
    print(f"HQ: {cli._green(path.resolve().as_posix())}")
    if args.open and cli._open_report(path):
        print("Opened it in your browser.")
    return 0


def _doctor(args, root, agency):
    problems = []
    for c in agency.clients:
        if not (c.path / config.CONFIG).exists():
            problems.append(f"{c.name}: no marmalade.toml in {c.folder}")
            continue
        try:
            cfg = config.load(c.path)
        except SystemExit as err:
            problems.append(f"{c.name}: {str(err).strip().splitlines()[0]}")
            continue
        if config.has_placeholders(cfg):
            problems.append(f"{c.name}: still has the template's placeholder question")
    if agency.logo and not workspace.logo_uri(agency):
        problems.append(f"logo {agency.logo}: not found in this folder, not PNG, JPG, SVG or WebP, or over 512 KB")
    out = {"agency": agency.name, "clients": len(agency.clients), "active": sum(c.status == "active" for c in agency.clients),
           "spent_this_month": round(_agency_spend(agency), 4), "monthly_cap": agency.monthly_cap, "per_client_cap": agency.per_client_cap,
           "treg_key": bool(os.environ.get("TREG_TOKEN")), "problems": problems}
    if args.json:
        print(json.dumps(out, indent=1))
        return 0
    print(f"{agency.name}: {_n(out['clients'], 'client')} ({out['active']} active), {cli._usd(out['spent_this_month'])} spent this month "
          f"of a {cli._usd(agency.monthly_cap)} cap. Treg key: {'set' if out['treg_key'] else 'not set'}.")
    print("\n".join(f"  - {p}" for p in problems) if problems else "Everything checks out.")
    return 1 if problems else 0


def _demo(args, root):
    from . import demo
    folder = root / "demo-agency" if str(root) == "." or any(root.iterdir() if root.is_dir() else []) else root
    agency = demo.build(folder)
    path = hq.write(agency)
    print(f"Demo agency in {folder.as_posix()}/ (a fictional agency with {_n(len(agency.clients), 'client')}, generated answers).")
    print(f"HQ: {cli._green(path.resolve().as_posix())}")
    print(f"To explore it: `cd {folder.as_posix()}`, then `marmalade agency hq --open` or `marmalade -C clients/{Path(agency.clients[0].folder).name} report --open`.")
    if args.open and cli._open_report(path):
        print("Opened it in your browser.")
    return 0



SETUP_STEPS = ("your agency's name, contact and colour", "your first clients", "HQ")


def _ask(question, default=""):
    try:
        got = input(f"{question}{f' [{default}]' if default else ''}: ").strip()
    except (EOFError, KeyboardInterrupt):
        print()
        return default
    return got or default


def _setup(args, root):
    """The guided start for an agency, like `start` for a brand: the workspace and its brand, the first clients drafted
    (on the coding agent here at no Treg cost, or through Treg), a first scan offered, and HQ open. Run by an agent or a
    script it asks nothing, spends nothing, does the free steps and prints each next command with its price."""
    live = cli._interactive(args)
    here = workspace.find_root(root, levels=0)
    print("Agency Mode setup: " + ", then ".join(SETUP_STEPS) + ". Nothing is spent without your yes.")
    # 1. The workspace and its brand
    if here:
        agency = workspace.load(root)
        print(f"Step 1 of 3: {agency.name} is already set up here (agency.toml). Its brand stays as it is.")
    else:
        name = args.target or args.name or (_ask("Your agency's name", Path(root).resolve().name.replace("-", " ").title()) if live else "")
        if not name:
            raise SystemExit("Name the agency: `marmalade agency setup \"Your Agency\"`.")
        contact = args.contact if args.contact is not None else (_ask("Contact shown on client reports (an email or site; Enter to skip)") if live else "")
        colour = args.colour if args.colour is not None else (_ask("Your colour, as #RRGGBB (Enter to skip)") if live else "")
        logo = args.logo if args.logo is not None else (_ask("Path to your logo file (PNG, JPG, SVG or WebP; Enter to skip)") if live else "")
        workspace.init(root, name)
        fields = {"contact": contact or None, "colour": colour or None}
        if logo:
            src = Path(logo).expanduser()
            if not src.is_file():
                print(f"No file at {logo}: the logo is left out. Put it in this folder and set logo in agency.toml later.")
            else:
                dest = Path(root) / ("logo" + src.suffix.lower())
                if src.resolve() != dest.resolve():
                    dest.write_bytes(src.read_bytes())
                fields["logo"] = dest.name
        try:
            workspace.set_brand(root, **fields)
        except SystemExit as err:
            print(f"{err} The rest of the setup goes on; fix that line in agency.toml.")
        agency = workspace.load(root)
        print(f"Step 1 of 3: {agency.name} is set up here: agency.toml, AGENTS.md, clients/, pitches/.")
    # 2. The first clients
    sites = args.clients if args.clients is not None else (_ask("Step 2 of 3: your first clients' sites, separated by commas (Enter to skip)") if live else "")
    agent = args.engine or _signed_in_agent()
    how = "treg" if os.environ.get("TREG_TOKEN") and not args.engine else agent
    if sites and not how:
        print("No Treg key and no signed-in coding agent here, so the clients would be set up without drafted questions. "
              "Sign in to Claude Code, Codex or Gemini CLI (or put TREG_TOKEN in .env here), then run:\n"
              f"  marmalade agency add {sites}")
        sites = ""
    if sites:
        args.target, args.engine, args.name = sites, (how if how != "treg" else None), None    # the clients' names come from their sites
        if _add(args, root, workspace.load(root)) not in (0, None):
            return 1
        if not args.yes and not live:            # _add printed its command; the whole setup picks up from here the same way
            print(f"Or finish the whole setup (clients, a first scan, HQ) once they agree:\n  marmalade agency setup --clients {sites}"
                  + (f" --engine {how}" if how != "treg" else "") + " --yes")
            return 0
    elif not workspace.load(root).clients:
        print("Step 2 of 3: no clients yet. `marmalade agency add theirsite.com` (or a CSV of sites) adds them; "
              "`marmalade agency demo` shows a made-up agency first.")
    # 3. A first scan, then HQ
    agency = workspace.load(root)
    new = {c.folder for c in agency.clients if c.status == "active" and not _scanned(c.path)}
    if new:
        rows, total = _plan_run(root, agency, only=new)
        if any(not r["skip"] for r in rows):
            price = f"about {cli._usd(total)}" + (" (on your coding agent's plan)" if total == 0 else "")
            if live:
                print(f"Step 3 of 3: a first scan of {_n(sum(not r['skip'] for r in rows), 'new client')}, {price}. "
                      "Read each client's drafted competitors and questions first if you like (clients/NAME/marmalade.toml).")
                args.notify = False
                _run(args, root, agency, only=new)
            else:                                # an agent or a workflow: the person reads the drafted questions before a scan
                print(f"Step 3 of 3: the first scan, {price}, waits until the person has read each client's drafted competitors "
                      f"and questions (clients/NAME/marmalade.toml). Then:\n  marmalade agency run --yes")
    path = hq.write(workspace.load(root))
    print(f"HQ: {cli._green(path.resolve().as_posix())}")
    if live and not args.no_open and cli._open_report(path):
        print("Opened HQ in your browser.")
    print("Next: `marmalade agency schedule` runs every client each Monday inside your caps; "
          "`marmalade agency pitch prospect.com` makes a snapshot for a sales call.")
    return 0


def _scanned(folder):
    """Has this client folder any answer yet?"""
    if not (folder / config.DB).exists():
        return False
    conn = config.db(folder)
    try:
        return conn.execute("select 1 from answers where answered = 1 limit 1").fetchone() is not None
    finally:
        conn.close()


def _signed_in_agent():
    """The first coding agent on this machine that is signed in, or None."""
    for e in engines.LOCAL:
        if engines.local_ready(e) and engines.local_signed_in(e) is not False:
            return e
    return None


def _schedule(args, root, agency):
    """Put `agency run --yes --notify` on a Monday timer. The caps in agency.toml are what keep it in budget."""
    try:
        hour, minute = (int(x) for x in args.at.split(":"))
        assert 0 <= hour < 24 and 0 <= minute < 60
    except (ValueError, AssertionError):
        raise SystemExit("--at takes a 24-hour time such as 07:00.") from None
    rows, total = _plan_run(root, agency)
    cmd = ("agency", "run", "--yes", "--notify")
    print(f"Every Monday at {hour:02d}:{minute:02d}: `marmalade {' '.join(cmd)}`. This week's scans come to about {cli._usd(total)}, "
          f"so about {cli._usd(total * 4.3)} a month, and never past monthly_cap ({cli._usd(agency.monthly_cap)}) or "
          f"per_client_cap ({cli._usd(agency.per_client_cap)}) in agency.toml.")
    if args.github:
        path = root / ".github" / "workflows" / "marmalade.yml"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(schedule.agency_workflow(hour, minute), encoding="utf-8")
        print(f"Wrote {path.as_posix()}. GitHub reads the time as UTC. Push this folder to a PRIVATE repo and add TREG_TOKEN "
              "(and a webhook) as secrets: `gh secret set -f .env`. HQ is committed back each week, never published.")
    elif args.launchd:
        if sys.platform != "darwin":
            raise SystemExit("launchd is macOS only. Use --cron or --github here.")
        label = schedule.launchd_label(root)
        path = root / f"{label}.plist"
        path.write_text(schedule.launchd_plist(root, False, hour, minute, cmd), encoding="utf-8")
        print(f"Wrote {path.as_posix()}.\nTo switch it on: cp {path.as_posix()} ~/Library/LaunchAgents/ && launchctl load ~/Library/LaunchAgents/{label}.plist")
    elif args.windows:
        create, delete = schedule.schtasks_lines(root, False, hour, minute, cmd)
        print("In a Windows terminal, in this folder, this creates the task:\n  " + create + f"\nTo remove it:\n  {delete}")
    else:
        print(schedule.cron_line(root, False, hour, minute, cmd))
        print("To switch it on: run `crontab -e` and paste that line.")
    print("Keep TREG_TOKEN (if your clients use it) and a webhook for Slack, Discord or Teams in .env here. Output goes to marmalade.log.")
    return 0
