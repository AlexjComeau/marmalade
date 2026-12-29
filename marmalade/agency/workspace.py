"""The agency workspace: `agency.toml`, the client folders and the agency's AGENTS.md.

`agency.toml` is the one file an agency edits by hand. It names the agency and its brand (shown on client reports and
prospect snapshots), sets the spend caps that `marmalade agency run` keeps, and lists the clients, each pointing at an
ordinary Marmalade project folder. Retainers and renewal dates live here only for HQ's economics and renewal flags;
nothing in this file leaves the machine.
"""
import base64
import datetime
import re
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from .. import config

AGENCY = "agency.toml"
STATUSES = ("prospect", "active", "paused", "churned")
CLIENTS, PITCHES = "clients", "pitches"
_COLOUR = re.compile(r"^#[0-9a-fA-F]{6}$")
_LOGO_TYPES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".svg": "image/svg+xml", ".webp": "image/webp"}
LOGO_MAX = 512 * 1024                   # bytes: a logo is inlined into every client report, so it must stay small

TEMPLATE = '''# Agency Mode: the agency, its brand, its budget and its clients. `marmalade agency hq` reads it.

[agency]
name = {name}
logo = ""                     # a PNG, JPG, SVG or WebP file in this folder, shown on client reports and snapshots
colour = ""                   # a hex colour such as "#d9480f", used for accents on client reports
contact = ""                  # an email address or site, shown on client reports and snapshots
whitelabel = false            # true drops the small "made with Marmalade" line from everything a client sees

[budget]
monthly_cap = 100.00          # dollars a calendar month across every client: `agency run` starts nothing past it
per_client_cap = 10.00        # dollars a calendar month for any one client

# One [[client]] per client. `marmalade agency add yoursite.com` (or a CSV of sites) writes these.
'''

CLIENT = '''[[client]]
folder = {folder}
name = {name}
owner = {owner}
status = "active"             # prospect, active, paused or churned
retainer = {retainer}               # what the client pays a month, in your currency: only HQ reads it
renews = {renews}             # YYYY-MM-DD, or empty: HQ flags a renewal 45 days out

'''


@dataclass
class Client:
    folder: str
    name: str
    owner: str = ""
    status: str = "active"
    retainer: float = 0.0
    renews: datetime.date | None = None
    path: Path = field(default_factory=Path)


@dataclass
class Agency:
    root: Path
    name: str
    logo: str = ""
    colour: str = ""
    contact: str = ""
    whitelabel: bool = False
    monthly_cap: float = 100.0
    per_client_cap: float = 10.0
    clients: list = field(default_factory=list)


def find_root(start=".", levels=3):
    """The agency workspace that holds `start`: this folder or one of the `levels` above it with an agency.toml, else None."""
    p = Path(start).resolve()
    for folder in [p, *p.parents][:levels + 1]:
        if (folder / AGENCY).is_file():
            return folder
    return None


def _date(v, where):
    if v in (None, ""):
        return None
    if isinstance(v, datetime.date):
        return v
    try:
        return datetime.date.fromisoformat(str(v))
    except ValueError:
        raise SystemExit(f"{AGENCY}: {where} renews = {v!r} is not a date. Write it as YYYY-MM-DD, or leave it empty.") from None


def _money(v, where, key):
    if isinstance(v, bool) or not isinstance(v, (int, float)) or v < 0:
        raise SystemExit(f"{AGENCY}: {where} {key} = {v!r} must be a number of 0 or more.")
    return float(v)


def load(root):
    """Read agency.toml -> Agency. A mistake in it stops with the line to fix, as a broken marmalade.toml does."""
    root = Path(root).resolve()
    path = root / AGENCY
    try:
        d = tomllib.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise SystemExit(f"No {AGENCY} here. `marmalade agency init` starts an agency workspace in this folder.") from None
    except tomllib.TOMLDecodeError as err:
        raise SystemExit(f"{AGENCY} has a mistake in it: {err}.") from None
    a, b = d.get("agency") or {}, d.get("budget") or {}
    name = str(a.get("name") or "").strip()
    if not name:
        raise SystemExit(f"{AGENCY}: name under [agency] is empty. Put your agency's name there.")
    colour = str(a.get("colour") or "").strip()
    if colour and not _COLOUR.match(colour):
        raise SystemExit(f'{AGENCY}: colour = "{colour}" is not a hex colour such as "#d9480f".')
    agency = Agency(root=root, name=name[:80], logo=str(a.get("logo") or "").strip(), colour=colour, contact=str(a.get("contact") or "").strip()[:120],
                    whitelabel=bool(a.get("whitelabel", False)),
                    monthly_cap=_money(b.get("monthly_cap", 100.0), "[budget]", "monthly_cap"),
                    per_client_cap=_money(b.get("per_client_cap", 10.0), "[budget]", "per_client_cap"))
    seen = set()
    for i, c in enumerate(d.get("client") or [], 1):
        where = f"client {i}"
        folder = str(c.get("folder") or "").strip()
        if not folder:
            raise SystemExit(f"{AGENCY}: {where} has no folder.")
        p = (root / folder).resolve()
        if root not in p.parents:
            raise SystemExit(f"{AGENCY}: {where} folder = {folder!r} must be a folder inside this workspace.")
        if p in seen:
            raise SystemExit(f"{AGENCY}: the folder {folder} is listed twice.")
        seen.add(p)
        status = str(c.get("status") or "active").strip().lower()
        if status not in STATUSES:
            raise SystemExit(f"{AGENCY}: {where} status = {status!r} must be one of {', '.join(STATUSES)}.")
        agency.clients.append(Client(folder=folder, name=str(c.get("name") or Path(folder).name)[:80], owner=str(c.get("owner") or "")[:40], status=status,
                                     retainer=_money(c.get("retainer", 0), where, "retainer"), renews=_date(c.get("renews"), where), path=p))
    return agency


def logo_uri(agency):
    """The agency's logo as a data: URI to inline in a page, or "" when there is none, it is missing or too large."""
    if not agency.logo:
        return ""
    p = (agency.root / agency.logo).resolve()
    kind = _LOGO_TYPES.get(p.suffix.lower())
    if not kind or agency.root not in p.parents or not p.is_file() or p.stat().st_size > LOGO_MAX:
        return ""
    return f"data:{kind};base64,{base64.b64encode(p.read_bytes()).decode()}"


def brand_for(folder):
    """The agency brand for a client project, when the project sits inside an agency workspace -> dict or None. The client
    report and the snapshot use it for the agency's logo, name, colour and contact, and to drop Marmalade's own line when
    the agency is white-label. A workspace that cannot be read gives no brand rather than a broken report."""
    root = find_root(folder)
    if not root:
        return None
    try:
        a = load(root)
    except SystemExit:
        return None
    return {"name": a.name, "logo": logo_uri(a), "colour": a.colour, "contact": a.contact, "whitelabel": a.whitelabel}


def slug(domain):
    """A client folder name from a site: acme.com -> acme-com."""
    return re.sub(r"[^a-z0-9]+", "-", config._dom(domain)).strip("-") or "client"


def init(root, name):
    """Make the workspace here: agency.toml, AGENTS.md, clients/, pitches/ and a .gitignore -> the files written."""
    root = Path(root)
    if (root / AGENCY).exists():
        raise SystemExit(f"{AGENCY} is already here. Edit it, or start another agency in another folder.")
    root.mkdir(parents=True, exist_ok=True)
    (root / CLIENTS).mkdir(exist_ok=True)
    (root / PITCHES).mkdir(exist_ok=True)
    (root / AGENCY).write_text(TEMPLATE.format(name=config.quote(name.strip()[:80] or "Your Agency")), encoding="utf-8")
    (root / "AGENTS.md").write_text(AGENTS_MD, encoding="utf-8")
    from .. import connect  # the agent settings: Claude Code, Cursor and VS Code start the MCP server here
    connect.write(root)
    ignore = root / ".gitignore"
    have = ignore.read_text(encoding="utf-8").splitlines() if ignore.exists() else []
    want = [x for x in (".env", "**/.env", "**/marmalade.log", "**/marmalade.db-wal", "**/marmalade.db-shm", *connect.IGNORE) if x not in have]
    if want:
        ignore.write_text("\n".join(have + want) + "\n", encoding="utf-8")
    return [AGENCY, "AGENTS.md", ".mcp.json", CLIENTS + "/", PITCHES + "/"]


def set_brand(root, **fields):
    """Fill name, logo, colour or contact under [agency] in agency.toml, keeping every other line and comment."""
    path = Path(root) / AGENCY
    text = path.read_text(encoding="utf-8")
    for key, value in fields.items():
        if value is None:
            continue
        line = f"{key} = {config.quote(str(value))}"
        text, n = re.subn(rf'(?m)^{key} = "[^"\n]*"', lambda _m, line=line: line, text, count=1)
        if not n:
            raise SystemExit(f"{AGENCY} has no {key} line under [agency] to fill. Add `{key} = \"\"` there.")
    before = path.read_text(encoding="utf-8")
    path.write_text(text, encoding="utf-8")
    try:
        load(root)                              # a wrong colour or name stops here, with the line to fix
    except SystemExit:
        path.write_text(before, encoding="utf-8")   # and leaves agency.toml as it was
        raise


def add_client(root, folder, name, owner="", retainer=0, renews=None):
    """Append one [[client]] to agency.toml, keeping every comment and line already in it."""
    path = Path(root) / AGENCY
    text = path.read_text(encoding="utf-8")
    block = CLIENT.format(folder=config.quote(folder), name=config.quote(name[:80]), owner=config.quote(owner[:40]),
                          retainer=f"{float(retainer):g}", renews=config.quote(renews.isoformat() if renews else ""))
    path.write_text(text.rstrip("\n") + "\n\n" + block, encoding="utf-8")
    load(root)                                  # fail loudly now if what was written does not parse


def month_start(today=None):
    today = today or datetime.date.today()
    return today.replace(day=1)


def spend_this_month(conn, today=None):
    """Dollars billed for this client's answers since the first of this month."""
    row = conn.execute("select coalesce(sum(cost), 0) from answers where day >= ?", (month_start(today).isoformat(),)).fetchone()
    return float(row[0] or 0)


AGENTS_MD = """# Notes for AI agents: this is an agency workspace

This folder runs an agency's AI search practice with Marmalade's Agency Mode. You are the agency's AEO analyst:
you keep every client's numbers current, find what needs attention, and prepare the work, and the people at the
agency decide what is spent and what is sent.

## Where things are

- `agency.toml`: the agency, its brand, its spend caps and its clients (folder, owner, status, retainer, renewal).
- `clients/NAME/`: one ordinary Marmalade project per client. Every `marmalade` command works inside it, and
  `marmalade -C clients/NAME COMMAND` works from here.
- `pitches/DOMAIN/`: one prospect snapshot per pitch (`snapshot.html`).
- `hq.html` and `hq.json`: HQ, the agency's dashboard. Read `hq.json`, not the HTML.

## Monday

With Marmalade's MCP tools (this folder's .mcp.json starts them): `get_hq`, then `read_actions` with `client` for each
client that needs attention, and `price_agency_run`. From the command line:

1. `marmalade agency hq --json`: who needs attention and why, the portfolio, spend against the caps.
2. For each client in `attention`, read its plan: `marmalade -C clients/NAME next --json`.
3. Propose the week's work to the person you work for: which action, for which client, and who does it.

## Money and messages

- These cost money, and each one prints its price first: `marmalade agency setup` and `agency add` with clients (drafting
  a client's questions), `marmalade agency run`, `marmalade agency pitch`, and `marmalade scan`, `run`, `volume`, `draft` or `init --site`
  inside a client folder. Tell the person the command and the price, and run it only after their yes, adding
  `--yes` to the agency commands.
- `agency run` keeps `monthly_cap` and `per_client_cap` from `agency.toml`; never raise a cap to make a run fit.
- `marmalade agency schedule` puts `agency run --yes` on a Monday timer: switch it on only after the person agrees to
  the monthly price it prints.
- Never send anything to a client, and never post to a client's channel, without the person's yes.
- Each client's data stays in its own folder. Never put one client's names, answers or facts into another's work.
"""
