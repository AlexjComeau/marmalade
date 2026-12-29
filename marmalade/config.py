"""Project config (marmalade.toml) and the SQLite store (marmalade.db)."""
import contextlib
import contextvars
import json
import math
import os
import re
import sqlite3
import tomllib
import urllib.parse
from dataclasses import dataclass, field
from pathlib import Path

from .engines import ROUTER_KEY, declare_surface

CONFIG, DB = "marmalade.toml", "marmalade.db"
PERSONAS = ("newcomer", "shopper", "expert", "names_competitor", "names_you")
INTENTS = {"problem": "Has a problem", "shortlist": "Making a shortlist", "choosing": "Choosing now",
           "versus": "Head to head", "checking_you": "Checking you out"}
UNSCORED = ("names_competitor", "names_you")     # asked and kept, but left out of the scores

TEMPLATE = '''# Marmalade project. Run `marmalade doctor` after editing.

[brand]
name = "Your Product"
domain = "example.com"
# path = "/your-product"     # when only part of the site is yours (a GitHub Pages project, a repo, one product on a bigger site): citations count under it alone
aliases = []                 # other spellings an answer might use
niche = []                   # the platform, place or kind of customer you serve, as buyers write it, such as ["Shopify"]
# packages = ["your-package"]  # if you ship packages: their names as installed, so `marmalade picks` knows which are yours

[[competitor]]
name = "Competitor One"
domain = "competitor-one.example"
aliases = []
# packages = ["their-package"]

[scan]
engines = ["chatgpt", "gemini", "perplexity", "aimode", "overview", "copilot"]   # add "claude" if you want it, or "claude_code", "codex" or "gemini_cli" to ask your own coding agents
country = "US"
language = "en"
max_cost = 2.00              # dollars: the cap on one scan. No call starts unless its estimate still fits
facts = "facts.md"           # what is true about your product: graded answers are checked against it
repeats = 1                  # ask each question this many times per scan: answers vary, repeats show by how much
search_queries = false       # experimental: ask for the web searches ChatGPT ran (adds about $0.0008 an answer)
judge = true                 # grade each answer with Jev, a model that checks which brand it means and how it describes it (about $0.0001 an answer). false turns grading off

[report]
url = ""                     # where you publish the report, if anywhere: the Slack message links to it
title = ""                   # a line under the report's heading, such as "Prepared for Acme by Bright Agency"; `marmalade overview` shows it too
language = ""                # the report's own language: en, es, fr, de, pt, ja or zh. Empty means the [scan] language above
search_value = 0             # optional: what one AI search on your topics is worth to you, so the report sizes openings in money
currency = "$"               # the sign for search_value
goals = []                   # optional: pages that mean a win, such as ["/thank-you", "/signup/done"]; `marmalade traffic` counts visitors from AI answers who reach one
goal_value = 0               # optional: what reaching a goal page is worth, to show AI visits in money

# For the engines asked through Treg (treg.to): the apps buyers use. Your key goes in .env, not here.
[treg]
tag = "marmalade"            # shows up in your Treg usage report

# A router of your own, for engines named "api:MODEL" in the list above, such as "api:perplexity/sonar". No Treg key is
# needed for those. They are API answers: what a model says to software, not what its maker's app shows a buyer.
# [router]
# base_url = "https://openrouter.ai/api/v1"   # OpenRouter, or any address that speaks the OpenAI chat format
# key_env = "OPENROUTER_API_KEY"              # the NAME of the variable in .env that holds the key. Never the key itself
# search = true                               # let the model search the web (an OpenRouter feature); false asks from its memory
# est = 0.03                                  # dollars per answer, for the price shown before a scan
# surface = "api"                             # "app" only for a gateway that returns what the AI apps themselves show: its engines are then labelled as apps

# Same name as another product? Describe it here, and answers about that one are left out.
# [[namesake]]
# name = "Your Product (the other one)"
# domain = "other.example"
# terms = ["a phrase only the other product would get"]

# Each question as a buyer would put it to an AI assistant, with no brand in it.
# persona is who is asking: newcomer (default, new to the category), shopper (comparing options) or expert. It is a label and does not change the scores.
# A question with your name or a competitor's in it is still asked, but left out of the scores, whatever its persona. Add `paused = true` to skip one.
# Optional: intent (problem, shortlist, choosing, versus, checking_you) and audience (who is asking).
# The report breaks your numbers down by both. `marmalade suggest` writes a brief for your agent to draft these.
# A question for another market takes its own country and language (country = "DE", language = "de");
# without them a question is asked as [scan] says. The report splits the numbers by country.
# Each question is one entry named prompt. `marmalade add-prompt` adds one without opening this file.
[[prompt]]
text = "best tool for the job you do"
topic = "General"
persona = "shopper"
intent = "shortlist"
'''

FACTS_TEMPLATE = '''# Facts about your product

Plain statements an answer can be checked against. Keep it short and current.

- What it is, in one sentence.
- Pricing: plan names and prices.
- Free trial: length and limits.
- What it does not do.
'''
_FACTS_HINTS = {x.strip() for x in FACTS_TEMPLATE.splitlines() if x.strip()}


@dataclass
class Brand:
    name: str
    domain: str = ""
    aliases: list = field(default_factory=list)
    own: bool = False
    packages: list = field(default_factory=list)     # package names this brand ships, for `marmalade picks`


@dataclass
class Config:
    root: Path
    brand: Brand
    competitors: list
    prompts: list            # dicts: text, topic, persona, paused, intent, audience, country, language
    engines: list
    country: str = "US"
    max_cost: float = 2.0
    facts: str = "facts.md"
    tag: str = "marmalade"
    language: str = "en"
    namesakes: list = field(default_factory=list)     # dicts: name, domain, terms
    repeats: int = 1                 # ask each question this many times per scan
    search_queries: bool = False     # ask for the web searches ChatGPT ran (about $0.0008 more an answer; often empty)
    judge: bool = True               # every scan grades its answers with Jev (`--no-judge` skips it once)
    report_url: str = ""             # where the report is published, for the link in the Slack message
    report_title: str = ""           # a line under the report's heading, such as the client's name; the overview shows it too
    report_language: str = "en"      # the language of the report's labels and sentences: [report] language, else `language`
    search_value: float = 0.0        # [report] search_value: what one AI search on your topics is worth, to size openings in money
    currency: str = "$"              # [report] currency: the sign shown with search_value
    goals: list = field(default_factory=list)   # [report] goals: pages that mean a win ("/thank-you", "/app/*")
    goal_value: float = 0.0          # [report] goal_value: what reaching a goal page is worth
    niche: list = field(default_factory=list)   # what buyers in your niche write ("Shopify"): the report splits the numbers by it
    router: dict = field(default_factory=dict)  # [router]: base_url, key_env, search, est, surface, for the engines named api:MODEL

    @property
    def brands(self):
        return [self.brand] + self.competitors

    def facts_text(self):
        """facts.md without the template's own heading, hint and placeholder lines, so an answer is never
        graded against "What it is, in one sentence.". "" until a real fact is written."""
        p = self.root / self.facts
        text = p.read_text(encoding="utf-8-sig", errors="replace") if p.is_file() else ""
        lines = [x for x in text.splitlines() if x.strip() not in _FACTS_HINTS]
        return "\n".join(lines).strip() if any(x.strip() and not x.lstrip().startswith("#") for x in lines) else ""


ENV_FILE = ".env"


def load_env(root=".", also=(ROUTER_KEY,)):
    """Read TREG_* and MARMALADE_* from the project's .env, and the key of a router of your own (`also`), so cron and
    launchd need no shell setup. Values already in the environment win. Returns the names it set."""
    path, got = Path(root) / ENV_FILE, []
    if not path.exists():
        return got
    for line in path.read_text(encoding="utf-8-sig", errors="replace").splitlines():
        line = line.strip().removeprefix("export ").strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key, value = key.strip(), value.strip().strip("'\"")
        if (key.startswith(("TREG_", "MARMALADE_")) or key in also) and value and key not in os.environ:
            os.environ[key] = value
            got.append(key)
    return got


def _text(path):
    """A project file as text: UTF-8, with or without a byte-order mark."""
    try:
        return path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        raise SystemExit(f"{path.name} is not saved as UTF-8. Save it as UTF-8 and run the command again.")


def _table(d, key):
    v = d.get(key) or {}
    if not isinstance(v, dict):
        raise SystemExit(f"{CONFIG}: [{key}] is a single table. Write it once, as [{key}] in single brackets.")
    return v


def _tables(d, key):
    v = d.get(key) or []
    if not isinstance(v, list) or not all(isinstance(x, dict) for x in v):
        raise SystemExit(f"{CONFIG}: every {key} starts with [[{key}]] in double brackets.")
    return v


def _str(table, key, where, default=""):
    v = table.get(key, default)
    if not isinstance(v, str):
        raise SystemExit(f"{CONFIG}: {where} must be text in quotes.")
    return v.strip()


def _code(table, key, where, default):
    """A country or language code on a question: two letters, or two letters, a hyphen and two more (pt-BR).
    `default` is the project's own code, used when the key is absent."""
    if table.get(key) is None:
        return default
    v = _str(table, key, where)
    if not re.fullmatch(r"[A-Za-z]{2}(-[A-Za-z]{2})?", v):
        raise SystemExit(f"{CONFIG}: {where} must be a two-letter code such as {default}, not '{v}'.")
    return v


def _strings(v, where):
    """A list of strings, empty ones dropped. `aliases = "Acme"` would otherwise be read letter by letter."""
    if v is None:
        return []
    if not isinstance(v, list) or not all(isinstance(x, str) for x in v):
        raise SystemExit(f'{CONFIG}: {where} must be a list in square brackets, such as ["one", "two"].')
    return [x.strip() for x in v if x.strip()]


def _packages(v, where):
    """A brand's package names, as they are installed or imported: no version, no spaces."""
    names = _strings(v, where)
    for n in names:
        if not re.fullmatch(r"(github:)?@?[A-Za-z0-9_][\w.+\-]*(/[\w.+\-]+)*", n, re.ASCII):
            raise SystemExit(f'{CONFIG}: {where} takes package names alone, such as "quillbase" or "@scope/name", not "{n}".')
    return names


def _number(table, key, where, default, kind=float):
    v = table.get(key, default)
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise SystemExit(f"{CONFIG}: {where} must be a number without quotes.")
    if not math.isfinite(v):                   # TOML allows nan and inf; a nan cap would never stop a scan
        raise SystemExit(f"{CONFIG}: {where} must be an ordinary number, not {v}.")
    return kind(v)


def _bool(table, key, where, default):
    v = table.get(key, default)
    if not isinstance(v, bool):                # "false" in quotes is text, and text reads as true
        raise SystemExit(f"{CONFIG}: {where} must be true or false, without quotes.")
    return v


def _nth(i):
    """1 -> "1st", 2 -> "2nd", 11 -> "11th": a position in a message."""
    return f"{i}{'th' if 10 <= i % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(i % 10, 'th')}"


def _router(d):
    """[router] -> the settings for engines asked through a router of your own, each checked. The key is never written
    here: `key_env` is the name of the variable that holds it, and a value that looks like a key is refused."""
    t = _table(d, "router")
    out = {}
    url = _str(t, "base_url", "[router] base_url")
    if url:
        parts = urllib.parse.urlsplit(url)
        local = (parts.hostname or "") in ("localhost", "127.0.0.1", "::1")
        if parts.scheme not in ("http", "https") or not parts.hostname or parts.username or parts.password or parts.query or parts.fragment:
            raise SystemExit(f'{CONFIG}: [router] base_url must be an address such as "https://openrouter.ai/api/v1".')
        if parts.scheme == "http" and not local:
            raise SystemExit(f"{CONFIG}: [router] base_url must start with https, so the key is never sent in the clear. Plain http is for a router on this machine.")
        out["base_url"] = url.rstrip("/")
    name = _str(t, "key_env", "[router] key_env")
    if name:
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{1,63}", name) or name.lower().startswith(("sk_", "sk-")):
            raise SystemExit(f'{CONFIG}: [router] key_env is the name of the variable that holds the key, such as "OPENROUTER_API_KEY". '
                             "Put the key itself in .env, never in this file.")
        if name.upper().startswith(("TREG_", "MARMALADE_")):       # the Treg key and the webhook addresses go to their own hosts only
            raise SystemExit(f"{CONFIG}: [router] key_env cannot be {name}. That variable is sent to its own service and never to a router. "
                             "Give the router's key a name of its own.")
        out["key_env"] = name
    if "search" in t:
        out["search"] = _bool(t, "search", "[router] search", True)
    if "est" in t:
        est = _number(t, "est", "[router] est", 0.03)
        if est < 0:
            raise SystemExit(f"{CONFIG}: [router] est is dollars per answer and cannot be below zero.")
        out["est"] = est
    surface = _str(t, "surface", "[router] surface")
    if surface:
        if surface not in ("api", "app"):
            raise SystemExit(f'{CONFIG}: [router] surface is "api" (what a model says to software, the default) or "app" (the router returns what the AI apps show).')
        out["surface"] = surface
    return out


def load(root="."):
    """marmalade.toml -> Config. Every mistake a person can make in the file ends in one plain sentence."""
    root = Path(root)
    path = root / CONFIG
    if not path.exists():
        near = sorted(p.parent.name for p in root.glob(f"*/{CONFIG}"))[:3]   # `marmalade start` and `demo` make a folder for it
        if near:
            raise SystemExit(f"No {CONFIG} here, but there is a project in {', '.join(n + '/' for n in near)}. "
                             f"`cd {near[0]}` first, or put `-C {near[0]}` before the command.")
        raise SystemExit(f"No {CONFIG} here. Run `marmalade start yoursite.com`, `marmalade init` or `marmalade demo` first.")
    try:
        d = tomllib.loads(_text(path))
    except tomllib.TOMLDecodeError as e:
        raise SystemExit(f"{CONFIG} has a mistake in it: {e}. Fix that line and run the command again.")
    b = _table(d, "brand")
    if not isinstance(b.get("name"), str) or not b["name"].strip():
        raise SystemExit(f"{CONFIG}: [brand] needs a name.")
    host = _dom(_str(b, "domain", "[brand] domain"))        # a path narrows the site to the part that is yours: a Pages project, a repo
    brand = Brand(b["name"].strip(), host + (_section(_str(b, "path", "[brand] path")) if host else ""), _strings(b.get("aliases"), "[brand] aliases"), own=True,
                  packages=_packages(b.get("packages"), "[brand] packages"))
    comps = []
    for c in _tables(d, "competitor"):
        if not isinstance(c.get("name"), str) or not c["name"].strip():
            raise SystemExit(f"{CONFIG}: every [[competitor]] needs a name.")
        name = c["name"].strip()
        host = _dom(_str(c, "domain", f"the domain of {name}"))   # a path narrows it to one product of a big vendor's site
        comps.append(Brand(name, host + (_section(_str(c, "path", f"the path of {name}")) if host else ""), _strings(c.get("aliases"), f"the aliases of {name}"),
                           packages=_packages(c.get("packages"), f"the packages of {name}")))
    listed = {}
    for x in [brand] + comps:                   # one package has one owner, or nothing could say whose a pick was
        for n in x.packages:
            k = n.lower() if n.startswith("@") else re.sub(r"[-_.]", "-", n.lower())
            if listed.setdefault(k, x.name) != x.name:
                raise SystemExit(f'{CONFIG}: the package "{n}" is listed under both {listed[k]} and {x.name}. Keep it under one.')
    scan, treg = _table(d, "scan"), _table(d, "treg")
    home = (_str(scan, "country", "[scan] country", "US") or "US", _str(scan, "language", "[scan] language", "en") or "en")
    prompts = []
    for i, p in enumerate(_tables(d, "prompt"), 1):
        if not isinstance(p.get("text"), str) or not p["text"].strip():
            raise SystemExit(f"{CONFIG}: question {i} (the {_nth(i)} [[prompt]]) needs a text.")
        which = f'the question "{p["text"].strip()[:40]}"'
        persona = p.get("persona", "newcomer")
        if not isinstance(persona, str) or persona not in PERSONAS:
            raise SystemExit(f"{CONFIG}: persona '{persona}' on {which} is not one of {', '.join(PERSONAS)}.")
        if p.get("intent") and (not isinstance(p["intent"], str) or p["intent"] not in INTENTS):
            raise SystemExit(f"{CONFIG}: intent '{p['intent']}' on {which} is not one of {', '.join(INTENTS)}.")
        prompts.append({"text": p["text"].strip(), "topic": _str(p, "topic", f"the topic of {which}", "General") or "General", "persona": persona,
                        "paused": _bool(p, "paused", f"paused on {which}", False), "intent": p.get("intent") or None, "audience": _str(p, "audience", f"the audience of {which}") or None,
                        "country": _code(p, "country", f"the country of {which}", home[0]).upper(),      # the market it is asked in: its own, else the project's
                        "language": _code(p, "language", f"the language of {which}", home[1]).lower()})
    seen = set()
    for q in prompts:                           # each copy would be asked and paid for, and only one answer kept; in another country it is another question
        if (q["text"], q["country"]) in seen:
            raise SystemExit(f'{CONFIG}: the question "{q["text"][:60]}" is written twice' + ("" if q["country"] == home[0].upper() else f" for {q['country']}") + ". Keep one.")
        seen.add((q["text"], q["country"]))
    facts = _str(scan, "facts", "[scan] facts", "facts.md")
    if not (root / facts).resolve().is_relative_to(root.resolve()):
        raise SystemExit(f'{CONFIG}: [scan] facts must be a file inside this project folder, such as "facts.md".')
    router = _router(d)
    if router.get("key_env"):                   # a router key under a name of your own may also live in this project's .env
        load_env(root, also=(router["key_env"],))
    declare_surface(router)
    return Config(root, brand, comps, prompts, _strings(scan.get("engines"), "[scan] engines") or ["chatgpt", "gemini", "perplexity"],
                  home[0], _number(scan, "max_cost", "[scan] max_cost", 2.0), facts,
                  _str(treg, "tag", "[treg] tag", "marmalade"), home[1],
                  [{"name": _str(n, "name", "a namesake name"), "domain": _dom(_str(n, "domain", "a namesake domain")),
                    "terms": _strings(n.get("terms"), "namesake terms")} for n in _tables(d, "namesake")],
                  max(1, min(5, _number(scan, "repeats", "[scan] repeats", 1, int))), _bool(scan, "search_queries", "[scan] search_queries", False),
                  judge=_bool(scan, "judge", "[scan] judge", True), report_url=_str(_table(d, "report"), "url", "[report] url"),
                  report_title=_str(_table(d, "report"), "title", "[report] title")[:120],
                  search_value=max(0.0, _number(_table(d, "report"), "search_value", "[report] search_value", 0.0)),
                  currency=(_str(_table(d, "report"), "currency", "[report] currency") or "$")[:4],
                  goals=[g if g.startswith("/") else "/" + g for g in _strings(_table(d, "report").get("goals"), "[report] goals")],
                  goal_value=max(0.0, _number(_table(d, "report"), "goal_value", "[report] goal_value", 0.0)),
                  report_language=(_str(_table(d, "report"), "language", "[report] language") or _str(scan, "language", "[scan] language", "en") or "en").strip().lower()[:8],
                  niche=[b["niche"].strip()] if isinstance(b.get("niche"), str) and b["niche"].strip() else _strings(b.get("niche") or None, "[brand] niche"),
                  router=router)


def quote(v):
    """A TOML basic string. A line break becomes a space, and every other control character, which TOML does not allow raw
    (a tab it does), is written as its escape."""
    text = str(v).replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ")
    return '"' + re.sub(r"[\x00-\x08\x0b-\x1f\x7f]", lambda m: f"\\u{ord(m.group()):04x}", text) + '"'


def _section(p):
    """A competitor's part of a site as typed -> "/en/products/viewpoint" ("" for the whole site)."""
    p = (p or "").strip().split("?")[0].split("#")[0].strip("/").lower()
    return f"/{p}" if p else ""


def site_parts(raw):
    """A site as typed -> (host, "/folder" or "", is it a project page). A folder is kept, with its capitals, when it is
    typed with a slash at its end (pages.example/tracker/) or the host serves project pages (name.github.io/project),
    where the host's own root belongs to someone else."""
    parts = urllib.parse.urlsplit(raw if "//" in raw else "//" + raw)
    first = parts.path.strip("/").split("/")[0]
    project = (parts.hostname or "").endswith((".github.io", ".gitlab.io")) and bool(first) and "." not in first
    folder = bool(first) and (parts.path.endswith("/") or project)
    return parts.hostname or "", ("/" + (parts.path if parts.path.endswith("/") else first).strip("/")) if folder else "", project


def _dom(d):
    """A site as someone typed it -> the bare host: no scheme, path, port or www."""
    d = d.lower().strip().removeprefix("https://").removeprefix("http://")
    for cut in "/?#":                           # yoursite.com?ref=1 and yoursite.com#top are yoursite.com
        d = d.split(cut)[0]
    return d.rsplit("@", 1)[-1].split(":")[0].removeprefix("www.")


SCHEMA = '''
create table if not exists answers (
  id integer primary key, day text, prompt text, topic text, persona text, engine text, rep integer default 0,
  answered int, text text, brands text, urls text, queries text, cost real default 0, grade text, country text not null,
  via text,
  unique (day, prompt, country, engine, rep));
create table if not exists actions (
  id text primary key, kind text, title text, why text, evidence text, prompts text, target text,
  score real, status text default 'open', handoff text, created text, updated text, baseline text);
create table if not exists site (key text primary key, ok int, detail text, checked text);
create table if not exists meta (key text primary key, value text);
create table if not exists pages (url text primary key, title text, words int, own int, checked text);
create table if not exists scans (id integer primary key, day text, started text, updated text, finished text,
  planned int, saved int default 0, cost real default 0, pid int);
'''


ANSWER_COLUMNS = ("id", "day", "prompt", "topic", "persona", "engine", "rep", "answered", "text", "brands", "urls", "queries", "cost", "grade")
ACTION_COLUMNS = ("id", "kind", "title", "why", "evidence", "prompts", "target", "score", "status", "handoff", "created", "updated", "baseline")
SCHEMA_VERSION = 4               # pragma user_version: 1 one answer per question and day, 2 repeats and queries, 3 countries and handoffs,
                                 # 4 where a router's answer came from (the via column)
LOCKED = (f"{DB} is in use by another Marmalade (a scan, the MCP server or a report). Wait for it to finish, or close it, "
          "and run the command again.")
NEEDED = {"day", "prompt", "engine", "answered", "text"}         # a table without these is not an answers history


def _project_country(root):
    """[scan] country from marmalade.toml, in capitals, for answers stored before each carried its own country.
    US when there is no file to read, as the key's default is US."""
    try:
        with open(os.path.join(root, CONFIG), "rb") as f:
            v = (tomllib.load(f).get("scan") or {}).get("country")
    except (OSError, ValueError):
        return "US"
    v = v.strip().upper() if isinstance(v, str) else ""
    return v if re.fullmatch(r"[A-Z]{2}(-[A-Z]{2})?", v) else "US"


def _migrate(c, root="."):
    """Older layouts are rebuilt in place, all or nothing: a half-moved history would look like an empty one.
    Before repeats there was one answer per question, engine and day, and no search queries; before countries, every
    answer was asked in the project's country, so those rows get it from marmalade.toml."""
    cols = {r[1] for r in c.execute("pragma table_info(answers)")}
    if {"rep", "country"} <= cols:
        if "via" not in cols:                   # added for answers asked through a router: one empty column, nothing rebuilt
            c.execute("alter table answers add column via text")
        return
    if not NEEDED <= cols:
        raise SystemExit(f"{DB} is in an older layout that could not be updated (its answers table has no {', '.join(sorted(NEEDED - cols))} column). The file was left as it was.")
    keep = ", ".join(k for k in ANSWER_COLUMNS if k in cols)
    try:
        c.executescript(f"begin; alter table answers rename to answers_old;{SCHEMA}"
                        f"insert into answers ({keep}, country) select {keep}, '{_project_country(root)}' from answers_old; drop table answers_old; commit;")
    except sqlite3.Error as e:
        c.rollback()
        raise SystemExit(f"{DB} is in an older layout that could not be updated ({e}). The file was left as it was.")


def private_file(path, newline=None):
    """Open `path` for writing, readable by your user alone (0600), replacing what was there. Reports, briefs and exports
    hold the full text of every answer; the database holds the same."""
    flags = os.O_WRONLY | os.O_CREAT | os.O_TRUNC | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(os.fspath(path), flags, 0o600)
    try:
        os.fchmod(fd, 0o600)                     # a file that existed keeps its old mode otherwise
    except (OSError, AttributeError):
        pass
    return os.fdopen(fd, "w", encoding="utf-8", newline=newline)


def write_private(path, text, newline=None):
    """Write `text` to a file readable by your user alone."""
    with private_file(path, newline) as f:
        f.write(text)


def locked(err):
    """Is this SQLite error the file being held by another process?"""
    return "locked" in str(err).lower() or "busy" in str(err).lower()


def _migrate_actions(c):
    """An actions table from before handoffs is rebuilt with its rows: an action's status is the user's work and stays."""
    cols = {r[1] for r in c.execute("pragma table_info(actions)")}
    if "handoff" in cols:
        return
    keep = ", ".join(k for k in ACTION_COLUMNS if k in cols)
    try:
        c.executescript(f"begin; alter table actions rename to actions_old;{SCHEMA}"
                        f"insert into actions ({keep}) select {keep} from actions_old; drop table actions_old; commit;")
    except sqlite3.Error as e:
        c.rollback()
        raise SystemExit(f"{DB} is in an older layout that could not be updated ({e}). The file was left as it was.")


def _upgrade(c, root):
    """Create or upgrade the tables of an open database."""
    if c.execute("pragma user_version").fetchone()[0] != SCHEMA_VERSION:
        c.executescript(SCHEMA)
        _migrate(c, root)
        _migrate_actions(c)
        c.execute(f"pragma user_version={SCHEMA_VERSION}")
        c.commit()


_READING = contextvars.ContextVar("marmalade_reading", default=False)


@contextlib.contextmanager
def reading():
    """Inside this block `db` changes nothing on disk: for the agent tools that say they only read."""
    token = _READING.set(True)
    try:
        yield
    finally:
        _READING.reset(token)


def _file_uri(path):
    """The address SQLite opens a file by. It takes no server name in one, so a network path (//server/share/...) goes into
    the path part, after four slashes."""
    uri = path.as_uri()
    return uri if uri.startswith("file:///") else "file:////" + uri[len("file://"):]


def _open_to_read(path, timeout):
    """The database at `path`, opened read-only -> (connection, is it a snapshot). In a folder that cannot be written, SQLite
    cannot make the side file it wants beside a WAL database, so the file is read as it stands."""
    uri = _file_uri(path.resolve())
    for how, snapshot in (("?mode=ro", False), ("?immutable=1", True)):
        c = sqlite3.connect(uri + how, uri=True, timeout=timeout)
        try:
            c.execute("select count(*) from sqlite_master").fetchone()
            return c, snapshot
        except sqlite3.OperationalError as e:
            c.close()
            if locked(e):
                raise
    raise SystemExit(f"{DB} cannot be read: this folder does not let SQLite open it. Give yourself write access to the folder, or copy the project.")


def _db_to_read(root, timeout):
    """The database opened read-only. When there is none, or it is from an older version, a copy in memory: an empty
    one, or the file's rows upgraded there."""
    path = Path(root) / DB
    mem = None
    try:
        if path.exists():
            c, snapshot = _open_to_read(path, timeout)
            if not snapshot and c.execute("pragma user_version").fetchone()[0] == SCHEMA_VERSION:
                c.row_factory = sqlite3.Row
                return c
            mem = sqlite3.connect(":memory:")
            try:
                c.backup(mem)
            finally:
                c.close()
        mem = mem or sqlite3.connect(":memory:")
        mem.row_factory = sqlite3.Row
        _upgrade(mem, root)
    except sqlite3.OperationalError as e:
        if locked(e):
            raise SystemExit(LOCKED) from None
        raise
    return mem


def db(root=".", timeout=10):
    """Open marmalade.db in `root`, creating or upgrading its tables. Rows come back as sqlite3.Row. The file is kept in
    write-ahead mode, so a report or the MCP server can read while a scan writes, and a second writer waits up to ten
    seconds before it is told the file is in use. `pragma user_version` holds SCHEMA_VERSION once the layout is current."""
    if _READING.get():
        return _db_to_read(root, timeout)
    path = os.path.join(root, DB)
    c = sqlite3.connect(path, timeout=timeout)
    c.row_factory = sqlite3.Row
    try:
        try:
            os.chmod(path, 0o600)                # the answers are yours alone; the -wal and -shm files take the same mode
        except OSError:
            pass
        try:
            c.execute("pragma journal_mode=wal").fetchone()      # a read-only folder keeps the default journal: still fine
        except sqlite3.OperationalError:
            pass
        c.execute(f"pragma busy_timeout={int(timeout * 1000)}")
        _upgrade(c, root)
    except sqlite3.OperationalError as e:
        c.close()
        if locked(e):
            raise SystemExit(LOCKED) from None
        raise
    except BaseException:
        c.close()
        raise
    return c


def rows(conn, sql, args=()):
    """Run a query -> a list of dicts, with the JSON columns (brands, urls, grade and so on) already decoded."""
    out = []
    for r in conn.execute(sql, args):
        d = dict(r)
        for k in ("brands", "urls", "queries", "evidence", "prompts", "grade", "baseline", "via"):
            if k in d and isinstance(d[k], str):
                try:
                    d[k] = json.loads(d[k])
                except ValueError:
                    pass
        out.append(d)
    return out


def get_meta(conn, key):
    """One stored note about the project (the plan's last write, say) -> its value, or None."""
    r = conn.execute("select value from meta where key = ?", (key,)).fetchone()
    return json.loads(r[0]) if r else None


def set_meta(conn, key, value):
    conn.execute("insert or replace into meta (key, value) values (?, ?)", (key, json.dumps(value)))


def _append(root, block):
    """Add TOML to the end of marmalade.toml. The new file is parsed before anything on disk changes,
    then written whole and swapped in, so a failure leaves the old file as it was."""
    path = Path(root) / CONFIG
    _write(root, _text(path).rstrip("\n") + "\n" + block)


def set_brand(root, key, value):
    """Set one key of [brand] in marmalade.toml (`value` is written as TOML), and change nothing else."""
    lines = _text(Path(root) / CONFIG).splitlines(keepends=True)
    start = next((i for i, x in enumerate(lines) if re.fullmatch(r"\[brand\]\s*(#.*)?", x.strip())), None)
    if start is None:
        raise SystemExit(f"{CONFIG} has no [brand] table.")
    end = next((j for j in range(start + 1, len(lines)) if lines[j].lstrip().startswith("[")), len(lines))
    line = f"{key} = {value}\n"
    at = next((j for j in range(start + 1, end) if re.match(rf"\s*{re.escape(key)}\s*=", lines[j])), None)
    if at is not None:
        lines[at] = line
    else:
        last = max((j for j in range(start + 1, end) if lines[j].strip() and not lines[j].lstrip().startswith("#")), default=start)
        lines.insert(last + 1, line)
    _write(root, "".join(lines))


PLACEHOLDER = "best tool for the job you do"      # the template's made-up question


def has_placeholders(cfg):
    """marmalade.toml still holds the template's made-up name, domain or question."""
    return cfg.brand.name == "Your Product" or cfg.brand.domain == "example.com" or any(p["text"] == PLACEHOLDER for p in cfg.prompts)


def drop_placeholder(root):
    """Take the template's made-up question out of marmalade.toml and leave everything else as it is.
    -> True when it was there."""
    lines = _text(Path(root) / CONFIG).splitlines(keepends=True)
    for i, line in enumerate(lines):
        if line.strip() != "[[prompt]]":
            continue
        j = i + 1
        while j < len(lines) and not lines[j].lstrip().startswith("["):
            j += 1
        while lines[j - 1].lstrip().startswith("#"):    # a comment above the next block is that block's
            j -= 1
        if re.search(r'(?m)^\s*text\s*=\s*"%s"\s*(#.*)?$' % re.escape(PLACEHOLDER), "".join(lines[i:j])):
            _write(root, "".join(lines[:i] + lines[j:]).rstrip("\n") + "\n")
            return True
    return False


def _write(root, new):
    """Replace marmalade.toml with `new`, parsed first and swapped in whole."""
    path = Path(root) / CONFIG
    try:
        tomllib.loads(new)
        data = new.encode("utf-8")
    except (tomllib.TOMLDecodeError, UnicodeEncodeError):
        raise SystemExit(f"That change would leave {CONFIG} unreadable (not valid TOML, or a character that cannot be saved), so nothing was changed. Type the text again as plain text.")
    tmp = path.with_name(CONFIG + ".tmp")
    try:
        os.unlink(tmp)              # a leftover, or a link someone planted: never written through
    except FileNotFoundError:
        pass
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_BINARY", 0), 0o666)
    with os.fdopen(fd, "wb") as f:
        f.write(data)
    os.replace(tmp, path)
    load(root)                      # and it must still load as a project


# Plain funnel words other trackers and spreadsheets use for the same stages, so an imported list keeps its tags.
INTENT_WORDS = {"problem": ("pain", "awareness"), "shortlist": ("consideration", "research", "options"),
                "choosing": ("decision", "purchase", "transactional"), "versus": ("vs", "comparison", "compare", "comparing"),
                "checking_you": ("brand", "branded", "navigational")}


def _intent(value):
    """An intent key from a key, its label or a plain funnel word, any case ("Has a problem" -> problem). None when it is none of these."""
    v = (value or "").strip().lower()
    for key, label in INTENTS.items():
        if v in (key, label.lower(), key.replace("_", " ")) or v in INTENT_WORDS[key]:
            return key
    return None


def market_codes(country, language, which):
    """A question's own country and language, checked -> (COUNTRY or None, language or None). `which` names the
    question in the error. Two-letter codes, or two letters, a hyphen and two more (pt-BR)."""
    out = []
    for value, what, example in ((country, "country", "US"), (language, "language", "en")):
        v = " ".join(str(value or "").split())
        if v and not re.fullmatch(r"[A-Za-z]{2}(-[A-Za-z]{2})?", v):
            raise SystemExit(f'The {what} "{v}" on {which} must be a two-letter code such as {example}.')
        out.append((v.upper() if what == "country" else v.lower()) or None)
    return tuple(out)


def add_prompts(root, rows, topic="General", persona="newcomer", intent=None, audience=None, country=None, language=None):
    """Append questions to marmalade.toml in one write. `rows` are dicts with `text` and, optionally,
    topic, persona, intent, audience, country and language; the arguments are used where a row has none.
    A country or language is written only when given, so a question without one follows [scan]. Returns
    (added, skipped): skipped are blanks and questions already tracked in that country."""
    cfg = load(root)
    have = {(p["text"].lower(), p["country"]) for p in cfg.prompts}
    blocks, skipped = [], []
    for r in rows:
        text = " ".join(str(r.get("text") or "").split())
        where, tongue = market_codes(r.get("country") or country, r.get("language") or language, f'"{text[:40]}"')
        key = (text.lower(), where or cfg.country.upper())
        if not text or key in have or len(text) > 400:
            skipped.append(text)
            continue
        have.add(key)
        who = r.get("persona") if r.get("persona") in PERSONAS else persona if persona in PERSONAS else "newcomer"
        why, aud = _intent(r.get("intent") or intent), " ".join(str(r.get("audience") or audience or "").split())
        block = f"\n[[prompt]]\ntext = {quote(text)}\ntopic = {quote(' '.join(str(r.get('topic') or topic).split()) or 'General')}\npersona = {quote(who)}\n"
        blocks.append(block + (f"intent = {quote(why)}\n" if why else "") + (f"audience = {quote(aud)}\n" if aud else "")
                      + (f"country = {quote(where)}\n" if where else "") + (f"language = {quote(tongue)}\n" if tongue else ""))
    if blocks:
        _append(root, "".join(blocks))
    return len(blocks), skipped


def add_prompt(root, text, topic="General", persona="newcomer", intent=None, audience=None, country=None, language=None):
    """Append one [[prompt]] to marmalade.toml. Returns False when that text is already tracked in that country."""
    added, _ = add_prompts(root, [{"text": text, "topic": topic, "persona": persona, "intent": intent, "audience": audience,
                                   "country": country, "language": language}])
    return bool(added)


def add_competitor(root, name, domain="", aliases=(), path=""):
    """Append one [[competitor]] to marmalade.toml. Returns False when a brand of that name is already tracked.
    `path` narrows the competitor to one part of its site (a product of a vendor with several)."""
    name = " ".join(str(name or "").split())
    if not name:
        raise SystemExit("A competitor needs a name.")
    cfg = load(root)
    if any(b.name.lower() == name.lower() for b in cfg.brands):
        return False
    names = [" ".join(str(a).split()) for a in aliases if a and str(a).strip()]
    short = [a for a in names if len(a) < 3 or not any(ch.isalpha() for ch in a)]
    if short:                                  # "1" would match every numbered list, "AI" half of every answer
        raise SystemExit(f"Too short to match safely: {', '.join(short)}. An alias needs three or more characters, one of them a letter.")
    alias = ", ".join(quote(a) for a in names)
    part = f"path = {quote(_section(path))}\n" if _section(path) and _dom(domain or "") else ""
    _append(root, f"\n[[competitor]]\nname = {quote(name)}\ndomain = {quote(_dom(domain or ''))}\n{part}aliases = [{alias}]\n")
    return True


QUESTION_COLUMNS = ("question", "questions", "prompt", "prompts", "text", "query", "queries", "keyword")
OTHER_COLUMNS = ("topic", "category", "tag", "group", "intent", "stage", "audience", "persona", "country", "market", "language")


def _col(name):
    """A column name as it is compared: "Prompt_Text" -> "prompt text"."""
    return " ".join(str(name).strip().strip('"').lower().replace("_", " ").replace("-", " ").split())


def _question_col(name):
    c = _col(name)
    return c in QUESTION_COLUMNS or (c.endswith(" text") and c[:-5] in QUESTION_COLUMNS)


def read_questions(path):
    """Questions from a file you already have: a CSV or TSV export with a header row (a column called
    question, prompt, text or query, and optionally topic, intent, audience, country and language), or
    plain text with one question per line. Lines starting with # are skipped.
    -> [{"text", "topic", "intent", "audience", "country", "language"}]"""
    import csv
    import io
    try:
        raw = Path(path).read_text(encoding="utf-8-sig")
    except OSError as e:
        raise SystemExit(f"Could not read {path}: {e.strerror}.")
    except UnicodeDecodeError:
        raise SystemExit(f"{path} is not saved as UTF-8. Save it as UTF-8 and run the command again.")
    lines = [line for line in raw.splitlines() if line.strip()]
    if not lines:
        return []
    head = lines[0].lower()
    delim = max((",", "\t", ";"), key=head.count)
    cols = [_col(c) for c in head.split(delim)] if head.count(delim) else [_col(head)]
    if len(cols) == 1 and _question_col(cols[0]):           # one column, under a header such as "Prompt"
        return [{"text": line.strip().strip('"')} for line in lines[1:] if not line.lstrip().startswith("#")]
    if any(_question_col(c) for c in cols):
        rows = []
        for r in csv.DictReader(io.StringIO("\n".join(lines)), delimiter=delim):
            low = {_col(k): (v or "").strip() for k, v in r.items() if k}
            text = next((v for k, v in low.items() if _question_col(k) and v), "")
            rows.append({"text": text, "topic": low.get("topic") or low.get("category") or low.get("tag") or low.get("group") or None,
                         "intent": low.get("intent") or low.get("stage") or None, "audience": low.get("audience") or low.get("persona") or None,
                         "country": low.get("country") or low.get("market") or None, "language": low.get("language") or None})
        return rows
    if len(cols) > 1 and any(c in OTHER_COLUMNS for c in cols):
        raise SystemExit(f"{path} has a header row ({', '.join(c for c in cols if c)}) but no column of questions. "
                         "Name that column question, prompt, text or query and run the command again.")
    return [{"text": line.strip().strip('"')} for line in lines if not line.lstrip().startswith("#")]
