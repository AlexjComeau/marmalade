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

from .. import cli, config, draft, engines, research, scan, services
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
    if task == "init":
        return _init(args, root)
    if task == "demo":
        return _demo(args, root)
    if not (root / workspace.AGENCY).exists():
        found = workspace.find_root(root)
        raise SystemExit(f"No {workspace.AGENCY} here." + (f" The agency workspace is {found}: run it from there, or add -C {found}." if found
                                                            else " `marmalade agency init` starts an agency workspace in this folder."))
    agency = workspace.load(root)
    return {"add": _add, "pitch": _pitch, "run": _run, "hq": _hq, "doctor": _doctor}[task](args, root, agency)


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
    return [{"domain": target}]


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
        one = not args.target.lower().endswith(".csv")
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


def _plan_run(root, agency, today=None):
    """What `agency run` would ask, client by client, inside the caps -> (rows, total). Each row: client, n, est, spent, skip."""
    rows, left = [], max(0.0, agency.monthly_cap - _agency_spend(agency, today))
    for c in agency.clients:
        if c.status != "active":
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


def _run(args, root, agency):
    rows, total = _plan_run(root, agency)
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
    path = hq.write(agency)
    print(f"HQ: {cli._green(path.resolve().as_posix())}")
    return 1 if failed else 0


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

