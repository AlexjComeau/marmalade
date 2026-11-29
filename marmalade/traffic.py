"""AI bot analytics from your own server logs: which AI bots read your site, and how many people arrive
from AI answers.

`read` streams access logs one line at a time: the combined and common formats of nginx, Apache and Caddy,
JSON lines as log drains write them (Vercel, Cloudflare Logpush, Netlify, Caddy), and CSV with a header row.
Any of them may be gzipped. `classify` names each request: an AI bot by its user agent, or a visit from an
AI assistant by its referrer or its utm_source. `tally` counts them by day and page, `save` stores the counts
in marmalade.db, and `summary` and `text` read them back. Nothing is sent anywhere and nothing costs money.

A user agent is whatever the client says it is. Anyone can send "GPTBot", and this module does not check bot
IP addresses against the ranges the vendors publish, so the counts are what the log says, not proof of who
asked. A referrer can be faked the same way.
"""
import csv
import datetime
import functools
import gzip
import json
import os
import re
import textwrap
import urllib.parse
import zlib
from collections import Counter, defaultdict

# (user agent substring, name, owner, purpose), matched without regard to case. The first entry that matches
# wins, so a name that contains another must come before it.
#   answer    fetches a page live because a person asked an assistant a question
#   search    builds the index an assistant searches
#   training  collects pages to train models
# Googlebot and Bingbot are left out: they are ordinary search crawlers. So is Applebot. Apple's opt-out from
# AI training is the robots.txt token Applebot-Extended, which no request carries, so a log cannot tell
# Applebot's search work from its AI use. Google-Extended is a robots.txt token in the same way.
BOTS = [
    ("ChatGPT-User", "ChatGPT-User", "OpenAI", "answer"),
    ("Claude-User", "Claude-User", "Anthropic", "answer"),
    ("Perplexity-User", "Perplexity-User", "Perplexity", "answer"),
    ("MistralAI-User", "MistralAI-User", "Mistral", "answer"),
    ("DuckAssistBot", "DuckAssistBot", "DuckDuckGo", "answer"),
    ("OAI-SearchBot", "OAI-SearchBot", "OpenAI", "search"),
    ("Claude-SearchBot", "Claude-SearchBot", "Anthropic", "search"),
    ("PerplexityBot", "PerplexityBot", "Perplexity", "search"),
    ("GPTBot", "GPTBot", "OpenAI", "training"),
    ("ClaudeBot", "ClaudeBot", "Anthropic", "training"),
    ("anthropic-ai", "anthropic-ai", "Anthropic", "training"),
    ("CCBot", "CCBot", "Common Crawl", "training"),
    ("Bytespider", "Bytespider", "ByteDance", "training"),
    ("Amazonbot", "Amazonbot", "Amazon", "training"),
    ("meta-externalagent", "meta-externalagent", "Meta", "training"),
    ("cohere-ai", "cohere-ai", "Cohere", "training"),
]
PURPOSES = {"answer": "fetched live to answer someone's question", "search": "crawled for an AI search index",
            "training": "crawled to train models"}

# Referrer hosts of AI assistants. A subdomain counts too: www.perplexity.ai is Perplexity.
ASSISTANTS = {
    "chatgpt.com": "ChatGPT", "chat.openai.com": "ChatGPT", "perplexity.ai": "Perplexity",
    "gemini.google.com": "Gemini", "bard.google.com": "Gemini", "copilot.microsoft.com": "Copilot",
    "claude.ai": "Claude", "chat.mistral.ai": "Mistral", "chat.deepseek.com": "DeepSeek", "grok.com": "Grok",
    "meta.ai": "Meta AI", "you.com": "You.com", "phind.com": "Phind",
}

SCHEMA = """create table if not exists traffic (day text, kind text, name text, path text, hits integer, errors integer,
            primary key (day, kind, name, path))"""
TOP = 20                    # entries in each list that `summary` returns

_PATH_MAX = 300             # characters kept of a path
_LINE_MAX = 1 << 20         # characters: a longer line is skipped, so one broken line cannot fill memory
_ASSETS = frozenset("css js mjs map png jpg jpeg gif svg webp avif ico woff woff2 ttf otf eot".split())

# Field names in JSON and CSV logs, in lower case with "_" and "-" removed, most specific first.
_FIELDS = {
    "agent": ("useragent", "ua", "httpuseragent", "clientrequestuseragent"),
    "path": ("path", "url", "uri", "requesturi", "requestpath", "requesturl", "clientrequesturi", "clientrequestpath"),
    "referrer": ("referer", "referrer", "httpreferer", "httpreferrer", "clientrequestreferer"),
    "status": ("status", "statuscode", "httpstatus", "edgeresponsestatus"),
    "time": ("time", "timestamp", "date", "datetime", "ts", "edgestarttimestamp", "timelocal", "timeiso8601"),
}
# Objects that hold the request: Vercel's proxy, Caddy's request and its headers, Google Cloud's httpRequest.
_NESTED = frozenset({"proxy", "request", "httprequest", "headers", "requestheaders"})

# [time] "request" status size, then "referrer" "user agent" when the log has them. Whatever comes before the
# time (address, user, a syslog or vhost prefix) and after the user agent is ignored. The second pattern keeps
# an escaped quote (\", as Apache writes one) inside its field. It is ten times slower, so it is used only on
# a line that has one. The possessive quantifiers (*+) never backtrack.
_ACCESS, _ACCESS_ESCAPED = (re.compile(r'\[([^\[\]"]{1,64})\] ' + q + r' (\d{3}|-) \S+(?: ' + q + " " + q + ")?")
                            for q in (r'"([^"]*+)"', r'"((?:[^"\\]|\\.)*+)"'))
_CLF_TIME = re.compile(r"(\d{1,2})/([A-Za-z]{3})/(\d{4}):(\d{1,2}):(\d{1,2}):(\d{1,2})(?: ?([+-])(\d{2}):?(\d{2}))?")
_MONTHS = {m: i for i, m in enumerate(("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"), 1)}
_EPOCH = datetime.date(1970, 1, 1)


# ------------------------------------------------------------------ reading logs
def read(paths):
    """Every request in the given log files -> records {"day", "path", "status", "referrer", "agent", "query"}.

    Streams one line at a time, opens gzipped files whatever their name, reads UTF-8 and replaces bytes that
    are not, and skips any line it cannot parse. "day" is the UTC date of the request (a time with no zone is
    taken as written). "path" has no query string or fragment and is cut to 300 characters; the query string
    is in "query". "status" is an int, or None when the log has none. A file that cannot be opened raises
    OSError when the reader reaches it. A path given twice is read once."""
    if isinstance(paths, (str, os.PathLike)):
        paths = [paths]
    seen = set()
    for path in paths:
        real = os.path.realpath(path)
        if real not in seen:
            seen.add(real)
            yield from _file(path)


def _file(path):
    with open(path, "rb") as f:
        packed = f.read(2) == b"\x1f\x8b"
    with (gzip.open if packed else open)(path, "rt", encoding="utf-8-sig", errors="replace") as f:
        header, first = None, True
        try:
            for line in _lines(f):
                line = line.strip()
                if not line:
                    continue
                if header:
                    rec = _csv_row(line, header)
                elif line[0] == "{":
                    rec = _json_line(line)
                else:
                    rec = _access_line(line)
                    if rec is None and first:
                        header = _csv_header(line)
                first = False
                if rec:
                    yield rec
        except (EOFError, gzip.BadGzipFile, zlib.error):      # a gzip file cut short or damaged: keep what was read
            return


def _lines(f):
    """The lines of a text file. A line longer than _LINE_MAX is dropped whole, without holding it in memory."""
    while line := f.readline(_LINE_MAX):
        if len(line) == _LINE_MAX and not line.endswith("\n"):
            while (rest := f.readline(_LINE_MAX)) and not rest.endswith("\n"):
                pass
            continue
        yield line


def _access_line(line):
    m = (_ACCESS_ESCAPED if '\\"' in line else _ACCESS).search(line)
    if not m:
        return None
    when, request, status, referrer, agent = m.groups()
    parts = request.split(" ", 2)                           # method, target, protocol
    return _record(_day(when), parts[1] if len(parts) > 1 else "", _status(status), referrer, agent)


def _json_line(line):
    try:
        obj = json.loads(line)
    except (ValueError, RecursionError):                    # RecursionError: a line of thousands of nested brackets
        return None
    return _from_fields(_flat(obj, {})) if isinstance(obj, dict) else None


def _csv_header(line):
    """The first line of a CSV log -> its field names, normalized, or None when it does not look like a header."""
    try:
        names = [_norm(n.strip()) for n in next(csv.reader([line]))]
    except (csv.Error, StopIteration):
        return None
    have = set(names)
    known = sum(1 for kind in _FIELDS.values() if have.intersection(kind))
    return names if len(names) > 1 and known >= 2 else None


def _csv_row(line, header):
    try:
        row = next(csv.reader([line]))                      # one line at a time: a broken row cannot swallow the next
    except (csv.Error, StopIteration):
        return None
    return _from_fields(dict(zip(header, row)))


def _norm(key):
    """userAgent, user_agent, User-Agent, "User Agent" and proxy.userAgent all become useragent. The same names
    come back on every line, so short ones are remembered. A long one is not: only a hostile log has those."""
    return _norm_short(key) if len(key) <= 64 else _norm_short.__wrapped__(key)


@functools.lru_cache(maxsize=4096)
def _norm_short(key):
    key = key.rpartition(".")[2].lower()
    for c in "_- @":
        key = key.replace(c, "")
    return key


def _flat(obj, out, depth=0):
    """A JSON log object -> {normalized name: value}. Fields of the objects that hold the request come before
    fields of the same name at the top level."""
    items = [(_norm(k), v) for k, v in obj.items()]
    if depth < 2:
        for k, v in items:
            if isinstance(v, dict) and k in _NESTED:
                _flat(v, out, depth + 1)
    for k, v in items:
        out.setdefault(k, v)
    return out


def _from_fields(d):
    target = _pick(d, "path")
    if not target and isinstance(d.get("request"), str):    # nginx JSON logs often keep only "GET /path HTTP/1.1"
        parts = d["request"].split(" ", 2)
        target = parts[1] if len(parts) > 1 else ""
    day = next((v for k in _FIELDS["time"] if k in d for v in [_day(d[k])] if v), None)
    status = next((v for k in _FIELDS["status"] if k in d for v in [_status(d[k])] if v is not None), None)
    return _record(day, target, status, _pick(d, "referrer"), _pick(d, "agent"))


def _pick(d, kind):
    """The first field of this kind that holds text. Vercel and Caddy log headers as lists: the first item counts."""
    for k in _FIELDS[kind]:
        v = d.get(k)
        if isinstance(v, list):
            v = next((x for x in v if isinstance(x, str)), "")
        if isinstance(v, str) and v.strip() not in ("", "-"):
            return v.strip()
    return ""


def _record(day, target, status, referrer, agent):
    split = _target(target) if day and target else None
    if not split:
        return None
    clean = lambda v: "" if not v or v == "-" else v
    return {"day": day, "path": split[0], "status": status, "referrer": clean(referrer), "agent": clean(agent), "query": split[1]}


def _target(target):
    """A request target or an absolute URL -> (path, query string), with no scheme, host or fragment. None for a
    target that is neither, such as the "*" of OPTIONS or the host of CONNECT."""
    t = target.strip()
    if t[:8].lower().startswith(("http://", "https://")):
        rest = t.split("//", 1)[1]
        cut = min((i for i in (rest.find("/"), rest.find("?"), rest.find("#")) if i >= 0), default=len(rest))
        t = rest[cut:] if rest[cut:].startswith("/") else "/" + rest[cut:]
    elif not t.startswith("/"):
        return None
    path, _, query = t.partition("#")[0].partition("?")
    return path[:_PATH_MAX], query


def _status(v):
    if isinstance(v, str):
        v = v.strip()
        v = int(v) if len(v) == 3 and v.isascii() and v.isdigit() else None
    elif isinstance(v, float) and v.is_integer():
        v = int(v)
    return v if type(v) is int and 100 <= v <= 999 else None


def _day(v):
    """A time as logs write it -> "YYYY-MM-DD" in UTC, or None. Takes ISO 8601, epoch seconds, milliseconds,
    microseconds or nanoseconds (told apart by size), and the 26/Nov/2026:10:00:00 +0000 form of access logs."""
    if isinstance(v, str):
        s = v.strip().strip("[]")
        return _day_text(s) if 0 < len(s) <= 64 else None
    if type(v) not in (int, float):
        return None
    try:
        secs = v / 1e9 if v >= 1e17 else v / 1e6 if v >= 1e14 else v / 1e3 if v >= 1e11 else v
        return (_EPOCH + datetime.timedelta(seconds=secs)).isoformat() if secs > 0 else None
    except (OverflowError, ValueError):
        return None


@functools.lru_cache(maxsize=4096)          # a busy log writes the same second on many lines in a row
def _day_text(s):
    if s.isascii() and s.replace(".", "", 1).isdigit() and len(s) > 8:
        return _day(float(s))
    if m := _CLF_TIME.match(s):
        return _clf_day(m)
    try:
        t = datetime.datetime.fromisoformat(s)
        return (t.astimezone(datetime.UTC) if t.tzinfo else t).date().isoformat()
    except (ValueError, OverflowError):
        return None


def _clf_day(m):
    d, mon, y, hh, mm, ss, sign, oh, om = m.groups()
    try:
        t = datetime.datetime(int(y), _MONTHS[mon.lower()], int(d), int(hh), int(mm), min(int(ss), 59))
        if sign:
            shift = datetime.timedelta(hours=int(oh), minutes=int(om))
            t = t - shift if sign == "+" else t + shift
        return t.date().isoformat()
    except (KeyError, ValueError, OverflowError):
        return None


# ------------------------------------------------------------------ naming and counting
def classify(rec):
    """One record -> ("bot", name, owner, purpose), ("referral", assistant) or None.

    An AI bot is known by its user agent: the first entry of BOTS it contains. A visit from an AI answer is
    known by its referrer, or by a utm_source naming an assistant's host (ChatGPT adds utm_source=chatgpt.com
    to the links it cites), with or without a referrer. A request for a stylesheet, script, image or font is
    part of a page, not a visit, so it is never a referral."""
    return _classify(rec, _lowered())


def _lowered():
    return [(sub.lower(), name, owner, purpose) for sub, name, owner, purpose in BOTS]


def _classify(rec, bots):
    agent = (rec.get("agent") or "").lower()
    if agent:
        for sub, name, owner, purpose in bots:
            if sub in agent:
                return ("bot", name, owner, purpose)
    if _asset(rec.get("path") or ""):
        return None
    if 300 <= (rec.get("status") or 0) < 400 and rec.get("status") != 304:
        return None                     # a redirect: the browser asks again with the same referrer, so the visit counts there
    name = _assistant(rec.get("referrer") or "") or _assistant(_utm(rec.get("query") or ""))
    return ("referral", name) if name else None


def _asset(path):
    name = path.rpartition("/")[2]
    return "." in name and name.rpartition(".")[2].lower() in _ASSETS


def _utm(query):
    """The utm_source of a query string, or ""."""
    if "utm_source=" not in query.lower():
        return ""
    for part in query.split("&"):
        key, _, value = part.partition("=")
        if key.strip().lower() == "utm_source":
            return urllib.parse.unquote_plus(value)
    return ""


def _assistant(value):
    """A referrer URL or a bare host -> the assistant it belongs to, or None."""
    v = value.strip().lower()
    if "//" in v:
        v = v.split("//", 1)[1]
    for sep in "/?#":
        v = v.partition(sep)[0]
    host = v.rpartition("@")[2].partition(":")[0].rstrip(".")
    if not host:
        return None
    for h, name in ASSISTANTS.items():
        if host == h or host.endswith("." + h):
            return name
    return None


def tally(records):
    """Records -> rows (day, kind, name, path, hits, errors), counted in one pass: one row for each day, kind
    ("bot" or "referral"), name and page. errors counts the responses with status 400 or above."""
    counts, bots = defaultdict(lambda: [0, 0]), _lowered()
    for rec in records:
        c = _classify(rec, bots)
        if c:
            n = counts[(rec["day"], c[0], c[1], rec["path"])]
            n[0] += 1
            if (rec.get("status") or 0) >= 400:
                n[1] += 1
    return [(*key, hits, errors) for key, (hits, errors) in sorted(counts.items())]


def save(conn, rows):
    """Store tally rows. For each day, bot or assistant and page, the larger of the stored count and this
    import's count is kept. So importing the same log twice never counts it twice, and an import that holds
    only part of a day (its other hours rotated away) never shrinks what an earlier import found. A day split
    across two files is counted whole when both are passed in one import. Returns the number of days written."""
    merged = defaultdict(lambda: [0, 0])                    # rows of one import with the same key add up first
    for r in rows:
        n = merged[(r[0], r[1], r[2], r[3])]
        n[0], n[1] = n[0] + int(r[4]), n[1] + int(r[5])
    days = sorted({key[0] for key in merged})
    conn.execute(SCHEMA)
    try:
        conn.executemany("insert into traffic values (?,?,?,?,?,?) on conflict (day, kind, name, path) "
                         "do update set hits = max(hits, excluded.hits), errors = max(errors, excluded.errors)",
                         [(*key, hits, errors) for key, (hits, errors) in merged.items()])
        conn.commit()
    except BaseException:                                   # all or nothing: half a day would look like a quiet one
        conn.rollback()
        raise
    return len(days)


# ------------------------------------------------------------------ reading it back
def summary(conn, days=30, today=None):
    """The last `days` days of stored traffic -> dict. Every key is there even when nothing is stored.

    "bots": one entry per AI bot, most requests first, with "pages" the number of distinct paths it asked
    for. "answer_fetches": requests from bots whose purpose is "answer", the plainest sign that assistants
    read you for real questions. "top_pages", "landing" and "broken" hold at most TOP entries each."""
    today = today or datetime.date.today()
    if isinstance(today, str):
        today = datetime.date.fromisoformat(today)
    if isinstance(today, datetime.datetime):
        today = today.date()
    lo, hi = (today - datetime.timedelta(days=max(1, int(days)) - 1)).isoformat(), today.isoformat()
    out = {"from": lo, "to": hi, "days_with_data": 0, "bot_hits": 0, "referrals": 0, "bots": [], "answer_fetches": 0,
           "top_pages": [], "assistants": [], "landing": [], "broken": []}
    if not conn.execute("select 1 from sqlite_master where type = 'table' and name = 'traffic'").fetchone():
        return out
    rows = conn.execute("select day, kind, name, path, hits, errors from traffic where day between ? and ?", (lo, hi)).fetchall()
    info = {name: (owner, purpose) for _, name, owner, purpose in BOTS}
    bots = defaultdict(lambda: {"hits": 0, "errors": 0, "pages": set()})
    read_by, broken, people, landed, landed_errors, seen = defaultdict(Counter), defaultdict(Counter), Counter(), defaultdict(Counter), Counter(), set()
    for day, kind, name, path, hits, errors in rows:
        hits, errors = hits or 0, errors or 0
        seen.add(day)
        if kind == "bot":
            b = bots[name]
            b["hits"] += hits
            b["errors"] += errors
            b["pages"].add(path)
            read_by[path][name] += hits
            if errors:
                broken[path][name] += errors
        elif kind == "referral":
            people[name] += hits
            landed[path][name] += hits
            landed_errors[path] += errors
    names = lambda c: [n for n, _ in sorted(c.items(), key=lambda x: (-x[1], x[0]))]
    ranked = lambda d: sorted(d.items(), key=lambda x: (-sum(x[1].values()), x[0]))[:TOP]
    out["days_with_data"] = len(seen)
    out["bots"] = [{"name": n, "owner": info.get(n, ("", ""))[0], "purpose": info.get(n, ("", ""))[1], "hits": b["hits"],
                    "errors": b["errors"], "pages": len(b["pages"])} for n, b in sorted(bots.items(), key=lambda x: (-x[1]["hits"], x[0]))]
    out["bot_hits"] = sum(b["hits"] for b in out["bots"])
    out["answer_fetches"] = sum(b["hits"] for b in out["bots"] if b["purpose"] == "answer")
    out["top_pages"] = [{"path": p, "hits": sum(c.values()), "bots": names(c)} for p, c in ranked(read_by)]
    out["assistants"] = [{"name": n, "visits": v} for n, v in sorted(people.items(), key=lambda x: (-x[1], x[0]))]
    out["referrals"] = sum(people.values())
    out["landing"] = [{"path": p, "visits": sum(c.values()), "assistants": names(c), "errors": landed_errors[p]} for p, c in ranked(landed)]
    out["broken"] = [{"path": p, "errors": sum(c.values()), "bots": names(c)} for p, c in ranked(broken)]
    return out


def text(s):
    """A short read-out of `summary` for the terminal. No line is wider than 100 characters."""
    s = s or {}
    span = f"{s.get('from', '?')} to {s.get('to', '?')}"
    if not s.get("bot_hits") and not s.get("referrals"):
        return "\n".join([f"No requests from AI bots and no visits from AI answers in the logs for {span}.",
                          "Marmalade reads access logs in the combined or common format (nginx, Apache, Caddy),",
                          "JSON lines (Vercel, Cloudflare Logpush, Netlify, Caddy) and CSV with a header row,",
                          "plain or gzipped."])
    days = s.get("days_with_data", 0)
    out = [f"AI traffic from {span} ({days:,} day{'' if days == 1 else 's'} with data).", ""]
    if s.get("bot_hits"):
        by = Counter()
        for b in s.get("bots", []):
            by[b.get("purpose")] += b.get("hits", 0)
        parts = [f"{by[p]:,} {label}" for p, label in PURPOSES.items() if by[p]]
        out += textwrap.wrap(f"AI bots made {s['bot_hits']:,} requests" + (": " + ", ".join(parts) if parts else "") + ".", 100)
    else:
        out.append("No requests from AI bots.")
    if s.get("referrals"):
        out += textwrap.wrap(f"People arrived from AI answers {s['referrals']:,} times: "
                             + ", ".join(f"{a['name']} {a['visits']:,}" for a in s.get("assistants", [])) + ".", 100)
    else:
        out.append("No visits from AI answers.")
    if s.get("bots"):
        out += ["", f"  {'AI bot':<18} {'Owner':<12} {'Purpose':<8} {'Requests':>9} {'Pages':>7} {'Errors':>7}"]
        out += [f"  {b['name'][:18]:<18} {b['owner'][:12]:<12} {b['purpose'][:8]:<8} {b['hits']:>9,} {b['pages']:>7,} {b['errors']:>7,}"
                for b in s["bots"][:10]]
        used = sorted({b["purpose"] for b in s["bots"][:10] if b["purpose"] in PURPOSES})
        if used:
            out += textwrap.wrap("Purpose: " + "; ".join(f"{p} = {PURPOSES[p]}" for p in used) + ".", 100, initial_indent="  ", subsequent_indent="    ")
    short = lambda p: p if len(p) <= 50 else p[:47] + "..."
    fit = lambda line: line if len(line) <= 100 else line[:97] + "..."
    for title, key, count, who in (("Pages AI bots read most:", "top_pages", "hits", "bots"),
                                   ("Where people from AI answers landed:", "landing", "visits", "assistants"),
                                   ("Pages where AI bots got an error (status 400 or above):", "broken", "errors", "bots")):
        if s.get(key):
            out += ["", title]
            for r in s[key][:5]:
                failed = f" ({r['errors']:,} got an error)" if key == "landing" and r.get("errors") else ""
                out.append(fit(f"  {r[count]:>9,}  {short(r['path'])}{failed}  {', '.join(r[who])}"))
    out += ["", "Counted from the user agent and referrer each request sent. Both can be faked."]
    return "\n".join(out)
