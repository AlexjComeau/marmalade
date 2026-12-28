"""AI bot analytics from your own server logs: which AI bots read your site, and how many people arrive
from AI answers.

`read` streams access logs one line at a time: the combined and common formats of nginx, Apache and Caddy,
JSON lines as log drains write them (Vercel, Cloudflare Logpush, Netlify, Caddy), the W3C extended format of
IIS, and CSV with a header row.
Any of them may be gzipped. `classify` names each request: an AI bot by its user agent, or a visit from an
AI assistant by its referrer or its utm_source. `tally` counts them by day and page, `save` stores the counts
in marmalade.db, and `summary` and `text` read them back. Nothing is sent anywhere and nothing costs money.

A user agent is whatever the client says it is: anyone can send "GPTBot". So when the log holds the client's
address, each bot with a list in RANGES, published by its company, is checked against it: a request from a
listed address is verified, one from any other address is fake and left out of the counts. The lists are
fetched from the addresses the companies give and kept for a week. The other bots, and every referrer, are
counted from what the request says.
"""
import csv
import datetime
import functools
import gzip
import ipaddress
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
    ("Claude-Agent", "Claude-Agent", "Anthropic", "answer"),
    ("Perplexity-User", "Perplexity-User", "Perplexity", "answer"),
    ("MistralAI-User", "MistralAI-User", "Mistral", "answer"),
    ("DuckAssistBot", "DuckAssistBot", "DuckDuckGo", "answer"),
    ("Amzn-User", "Amzn-User", "Amazon", "answer"),
    ("Google-Agent", "Google-Agent", "Google", "answer"),
    ("Google-GeminiNotebook", "Google-GeminiNotebook", "Google", "answer"),
    ("Google-NotebookLM", "Google-GeminiNotebook", "Google", "answer"),         # its name until August 2026
    ("meta-externalfetcher", "meta-externalfetcher", "Meta", "answer"),
    ("OAI-SearchBot", "OAI-SearchBot", "OpenAI", "search"),
    ("Claude-SearchBot", "Claude-SearchBot", "Anthropic", "search"),
    ("PerplexityBot", "PerplexityBot", "Perplexity", "search"),
    ("Amzn-SearchBot", "Amzn-SearchBot", "Amazon", "search"),
    ("MistralAI-Index", "MistralAI-Index", "Mistral", "search"),
    ("meta-webindexer", "meta-webindexer", "Meta", "search"),
    ("GPTBot", "GPTBot", "OpenAI", "training"),
    ("ClaudeBot", "ClaudeBot", "Anthropic", "training"),
    ("anthropic-ai", "anthropic-ai", "Anthropic", "training"),
    ("CCBot", "CCBot", "Common Crawl", "training"),
    ("Bytespider", "Bytespider", "ByteDance", "training"),
    ("Amazonbot", "Amazonbot", "Amazon", "training"),
    ("meta-externalagent", "meta-externalagent", "Meta", "training"),
    ("MistralAI-Training", "MistralAI-Training", "Mistral", "training"),
    ("cohere-ai", "cohere-ai", "Cohere", "training"),
]
# These drive a whole browser, so one page read also asks for its stylesheets, scripts and images: not counted.
_BROWSERS = frozenset({"Claude-Agent", "Google-Agent"})
PURPOSES = {"answer": "fetched live to answer someone's question", "search": "crawled for an AI search index",
            "training": "crawled to train models"}

# The address lists companies publish for their bots, in the {"prefixes": [{"ipv4Prefix": ...}]} form. Anthropic
# publishes one list for its three crawlers. A bot with no entry here is counted unchecked: those of Meta, ByteDance
# and Cohere, and Claude-Agent, Google-GeminiNotebook and MistralAI-Training.
_OPENAI, _PPLX, _ANTHROPIC = "https://openai.com/", "https://www.perplexity.ai/", "https://claude.com/crawling/bots.json"
_AMAZON = "https://amzndevresources.com/amazonbot/"
RANGES = {
    "GPTBot": _OPENAI + "gptbot.json", "OAI-SearchBot": _OPENAI + "searchbot.json", "ChatGPT-User": _OPENAI + "chatgpt-user.json",
    "PerplexityBot": _PPLX + "perplexitybot.json", "Perplexity-User": _PPLX + "perplexity-user.json",
    "ClaudeBot": _ANTHROPIC, "Claude-User": _ANTHROPIC, "Claude-SearchBot": _ANTHROPIC, "anthropic-ai": _ANTHROPIC,
    "MistralAI-User": "https://mistral.ai/mistralai-user-ips.json", "DuckAssistBot": "https://duckduckgo.com/duckassistbot.json",
    "MistralAI-Index": "https://mistral.ai/mistralai-index-ips.json", "CCBot": "https://index.commoncrawl.org/ccbot.json",
    "Amazonbot": _AMAZON + "amazonbot-ip-addresses.json", "Amzn-SearchBot": _AMAZON + "searchbot-ip-addresses.json",
    "Amzn-User": _AMAZON + "amznuser-ip-addresses.json",
    "Google-Agent": "https://developers.google.com/static/crawling/ipranges/user-triggered-agents.json",
}
RANGES_DAYS = 7             # a stored list younger than this is used without fetching it again
RANGES_SCHEMA = "create table if not exists bot_ranges (url text primary key, fetched text, body text)"

# Referrer hosts of AI assistants. A subdomain counts too: www.perplexity.ai is Perplexity.
ASSISTANTS = {
    "chatgpt.com": "ChatGPT", "chat.openai.com": "ChatGPT", "perplexity.ai": "Perplexity",
    "gemini.google.com": "Gemini", "bard.google.com": "Gemini", "copilot.microsoft.com": "Copilot",
    "claude.ai": "Claude", "chat.mistral.ai": "Mistral", "chat.deepseek.com": "DeepSeek", "grok.com": "Grok",
    "meta.ai": "Meta AI", "you.com": "You.com", "phind.com": "Phind",
}

SCHEMA = """create table if not exists traffic (day text, kind text, name text, path text, hits integer, errors integer,
            verified integer default 0, fake integer default 0, primary key (day, kind, name, path))"""
TOP = 20                    # entries in each list that `summary` returns

_PATH_MAX = 300             # characters kept of a path
_LINE_MAX = 1 << 20         # characters: a longer line is skipped, so one broken line cannot fill memory
_ASSETS = frozenset("css js mjs map png jpg jpeg gif svg webp avif ico woff woff2 ttf otf eot".split())

# Field names in JSON and CSV logs, in lower case with "_" and "-" removed, most specific first.
_FIELDS = {
    "agent": ("useragent", "ua", "httpuseragent", "clientrequestuseragent"),
    "ip": ("clientip", "clientipaddress", "remoteip", "remoteaddr", "remoteaddress", "realip", "xrealip", "cfconnectingip",
           "truclientip", "xforwardedfor", "sourceip", "remotehost", "ip", "ipaddress", "clientaddr", "caddr"),
    "path": ("path", "url", "uri", "requesturi", "requestpath", "requesturl", "clientrequesturi", "clientrequestpath"),
    "referrer": ("referer", "referrer", "httpreferer", "httpreferrer", "clientrequestreferer"),
    "status": ("status", "statuscode", "httpstatus", "edgeresponsestatus"),
    "time": ("time", "timestamp", "date", "datetime", "ts", "edgestarttimestamp", "timelocal", "timeiso8601"),
}
# The columns an IIS log names in its own way -> the names above. The client's address becomes "ip", the plainest
# one, so a logged X-Forwarded-For comes before it.
_W3C = {"cs(user-agent)": "useragent", "cs(referer)": "referer", "cs-uri-stem": "path", "sc-status": "status", "c-ip": "ip"}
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
_IPISH = re.compile(r"^\[?(?:\d{1,3}(?:\.\d{1,3}){3}|[0-9A-Fa-f]{0,4}(?::[0-9A-Fa-f.]{0,15}){2,8})\]?$")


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
        header, fields, first = None, None, True
        try:
            for line in _lines(f):
                line = line.strip()
                if not line:
                    continue
                if header:
                    rec = _csv_row(line, header)
                elif line.startswith("#Fields:"):           # IIS writes it again when it restarts or the fields change
                    fields, rec = [_W3C.get(n.lower()) or _norm(n) for n in line.split()[1:]], None
                elif fields:
                    rec = _w3c_row(line, fields)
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
    ip = next((t for t in line[:m.start()].split() if _IPISH.match(t)), "")    # the client: the first address before the time
    return _record(_day(when), parts[1] if len(parts) > 1 else "", _status(status), referrer, agent, ip)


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


def _w3c_row(line, fields):
    """A row of an IIS log. Its values hold no spaces, and its date is in UTC."""
    row = line.split()
    if line[0] == "#" or len(row) != len(fields):
        return None
    d = dict(zip(fields, row))
    if d.get("csuriquery", "-") != "-":
        d["path"] = d.get("path", "") + "?" + d["csuriquery"]
    return _from_fields(d)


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
    return _record(day, target, status, _pick(d, "referrer"), _pick(d, "agent"), _pick(d, "ip").split(",")[0])


def _pick(d, kind):
    """The first field of this kind that holds text. Vercel and Caddy log headers as lists: the first item counts."""
    for k in _FIELDS[kind]:
        v = d.get(k)
        if isinstance(v, list):
            v = next((x for x in v if isinstance(x, str)), "")
        if isinstance(v, str) and v.strip() not in ("", "-"):
            return v.strip()
    return ""


def _record(day, target, status, referrer, agent, ip=""):
    split = _target(target) if day and target else None
    if not split:
        return None
    clean = lambda v: "" if not v or v == "-" else v
    return {"day": day, "path": split[0], "status": status, "referrer": clean(referrer), "agent": clean(agent), "query": split[1],
            "ip": clean(ip.strip())}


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
                if name in _BROWSERS and _asset(rec.get("path") or ""):
                    return None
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


class Rows(list):
    """tally's rows, with `note`: a sentence to show when the address check could not tell real from fake."""
    note = None


GOAL_DAYS = 7               # a goal page reached up to this many days after a visit from an AI answer counts for that answer


def _goal_match(path, goals):
    """Which goal a path reaches: an exact page ("/thank-you", with or without its last slash) or a prefix ending in "*"."""
    p = (path or "").rstrip("/") or "/"
    for g in goals:
        if g.endswith("*") and p.startswith(g[:-1]):
            return g
        if p == (g.rstrip("/") or "/"):
            return g
    return None


def tally(records, ranges=None, goals=()):
    """Records -> rows (day, kind, name, path, hits, errors, verified, fake), counted in one pass: one row for each
    day, kind ("bot" or "referral"), name and page. errors counts the responses with status 400 or above, fakes left out. With
    `ranges` (from load_ranges), a bot request from an address its company lists is verified, and one from a
    public address it does not list is fake. A request with no address, a private one, or from a bot with no
    list is neither. When no request at all is verified, nothing is called fake either: a log that records a
    proxy's or CDN's address in place of the visitor's would otherwise make every bot look fake."""
    counts, bots, check = defaultdict(lambda: [0, 0, 0, 0]), _lowered(), _Check(ranges or {})
    arrived, reached = {}, []                            # visitors from an AI answer, and goal pages anyone reached
    for rec in records:
        c = _classify(rec, bots)
        if goals and rec.get("ip"):
            who = (rec["ip"], rec.get("agent") or "")
            if c and c[0] == "referral":
                arrived.setdefault(who, []).append((rec["day"], c[1]))
            g = _goal_match(rec["path"], goals)
            if g and (rec.get("status") or 200) < 400:
                reached.append((who, rec["day"], g))
        if c:
            n = counts[(rec["day"], c[0], c[1], rec["path"])]
            n[0] += 1
            ok = check(c[1], rec.get("ip")) if c[0] == "bot" and ranges else None
            if ok is not None:
                n[2 if ok else 3] += 1
            if (rec.get("status") or 0) >= 400 and ok is not False:     # a fake bot's errors are not the bot's
                n[1] += 1
    done = set()
    for who, day, g in reached:                          # a goal reached by someone who came from an AI answer in the days before
        came = [(d, a) for d, a in arrived.get(who, []) if d <= day and (datetime.date.fromisoformat(day) - datetime.date.fromisoformat(d)).days <= GOAL_DAYS]
        if came and who not in done:                      # each visitor once, at the first goal they reach
            done.add(who)
            counts[(day, "goal", max(came)[1], g)][0] += 1
    rows = Rows((*key, *n) for key, n in sorted(counts.items()))
    verified, fake = sum(r[6] for r in rows), sum(r[7] for r in rows)
    if fake and not verified:
        rows[:] = [(*r[:6], 0, 0) for r in rows]
        rows.note = (f"None of the {fake:,} requests from bots whose companies publish their addresses came from those addresses. "
                     "Either the log records a proxy's or CDN's address in place of the visitor's, or every one was fake, "
                     "so they are counted unchecked. Log the client address (X-Forwarded-For or CF-Connecting-IP) to check them.")
    return rows


def parse_ranges(text):
    """A published address list ({"prefixes": [{"ipv4Prefix": "1.2.3.0/24"}, {"ipv6Prefix": ...}]}) -> networks,
    or None when it is not one."""
    try:
        data = json.loads(text)
    except (ValueError, TypeError, RecursionError):
        return None
    nets = []
    for p in (data.get("prefixes") if isinstance(data, dict) else None) or []:
        for key in ("ipv4Prefix", "ipv6Prefix"):
            if isinstance(p, dict) and isinstance(p.get(key), str):
                try:
                    nets.append(ipaddress.ip_network(p[key].strip(), strict=False))
                except ValueError:
                    pass
    return nets or None


def load_ranges(conn=None, get=None, today=None):
    """-> {bot name: [networks]} for the bots whose companies publish their addresses. Each list is fetched from
    the company's site and stored in marmalade.db; a stored list younger than RANGES_DAYS is used as it is, and a
    stale one when the fetch fails. A list that cannot be had at all leaves its bots unchecked."""
    today = today or datetime.date.today()
    if get is None:
        from .research import _get as get
    if conn is not None:
        conn.execute(RANGES_SCHEMA)
    have = {}
    for url in sorted(set(RANGES.values())):
        row = conn.execute("select fetched, body from bot_ranges where url = ?", (url,)).fetchone() if conn is not None else None
        try:
            fresh = row is not None and (today - datetime.date.fromisoformat(row[0])).days < RANGES_DAYS
        except (TypeError, ValueError):
            fresh = False
        nets = parse_ranges(row[1]) if fresh else None
        if nets is None:
            status, body = get(url)
            nets = parse_ranges(body) if status == 200 else None
            if nets and conn is not None:
                conn.execute("insert or replace into bot_ranges values (?, ?, ?)", (url, today.isoformat(), body))
            elif row is not None:
                nets = parse_ranges(row[1])
        if nets:
            have[url] = nets
    if conn is not None:
        conn.commit()
    return {name: have[url] for name, url in RANGES.items() if url in have}


def _address(text):
    """An address as logs write it (1.2.3.4, 1.2.3.4:5678, [2001:db8::1]:443, ::ffff:1.2.3.4) -> a public address, or None."""
    t = (text or "").strip()
    if t.startswith("[") and "]" in t:
        t = t[1:t.index("]")]
    elif t.count(":") == 1 and "." in t:
        t = t.partition(":")[0]
    try:
        a = ipaddress.ip_address(t)
    except ValueError:
        return None
    if a.version == 6 and a.ipv4_mapped:
        a = a.ipv4_mapped
    return a if a.is_global else None


class _Check:
    """(bot name, address) -> True when the company lists the address, False when it publishes a list that does not
    hold it, None when it cannot be told. Answers are remembered: a busy log repeats the same few addresses."""
    def __init__(self, ranges):
        self.ranges = {n: ([x for x in nets if x.version == 4], [x for x in nets if x.version == 6]) for n, nets in ranges.items()}
        self.seen = {}

    def __call__(self, name, text):
        nets = self.ranges.get(name)
        if not nets or not text:
            return None
        key = (name, text)
        if key not in self.seen:
            a = _address(text)
            self.seen[key] = None if a is None else any(a in x for x in nets[0 if a.version == 4 else 1])
        return self.seen[key]


def save(conn, rows):
    """Store tally rows. For each day, bot or assistant and page, the larger of the stored count and this
    import's count is kept. So importing the same log twice never counts it twice, and an import that holds
    only part of a day (its other hours rotated away) never shrinks what an earlier import found. A day split
    across two files is counted whole when both are passed in one import. Returns the number of days written."""
    merged = defaultdict(lambda: [0, 0, 0, 0])              # rows of one import with the same key add up first
    for r in rows:
        n = merged[(r[0], r[1], r[2], r[3])]
        for i, v in enumerate(r[4:8]):
            n[i] += int(v or 0)
    days = sorted({key[0] for key in merged})
    _schema(conn)
    try:
        conn.executemany("insert into traffic (day, kind, name, path, hits, errors, verified, fake) values (?,?,?,?,?,?,?,?) "
                         "on conflict (day, kind, name, path) do update set hits = max(hits, excluded.hits), "
                         "errors = max(errors, excluded.errors), verified = max(coalesce(verified, 0), excluded.verified), "
                         "fake = max(coalesce(fake, 0), excluded.fake)",
                         [(*key, *n) for key, n in merged.items()])
        conn.commit()
    except BaseException:                                   # all or nothing: half a day would look like a quiet one
        conn.rollback()
        raise
    return len(days)


def _schema(conn):
    """The traffic table, with the verified and fake columns added to one made before they existed."""
    conn.execute(SCHEMA)
    have = {r[1] for r in conn.execute("pragma table_info(traffic)")}
    for col in ("verified", "fake"):
        if col not in have:
            conn.execute(f"alter table traffic add column {col} integer default 0")


# ------------------------------------------------------------------ reading it back
def summary(conn, days=30, today=None):
    """The last `days` days of stored traffic -> dict. Every key is there even when nothing is stored.

    "bots": one entry per AI bot, most requests first, with "pages" the number of distinct paths it asked
    for. "answer_fetches": requests from bots whose purpose is "answer", the plainest sign that assistants
    read you for real questions. "top_pages", "landing" and "broken" hold at most TOP entries each.

    A bot's "hits" leave out the requests shown to be fake; "verified" and "fake" count the ones checked against its
    company's addresses. "never_read", when the site audit has read the sitemap, holds the sitemap's pages that no
    AI bot asked for in the period (fakes do not count as reading a page)."""
    today = today or datetime.date.today()
    if isinstance(today, str):
        today = datetime.date.fromisoformat(today)
    if isinstance(today, datetime.datetime):
        today = today.date()
    lo, hi = (today - datetime.timedelta(days=max(1, int(days)) - 1)).isoformat(), today.isoformat()
    out = {"from": lo, "to": hi, "days_with_data": 0, "bot_hits": 0, "referrals": 0, "bots": [], "answer_fetches": 0,
           "verified_hits": 0, "fake_hits": 0, "top_pages": [], "assistants": [], "landing": [], "broken": [], "never_read": None,
           "goals": 0, "goals_by": []}
    if not conn.execute("select 1 from sqlite_master where type = 'table' and name = 'traffic'").fetchone():
        return out
    cols = {r[1] for r in conn.execute("pragma table_info(traffic)")}
    checked = "coalesce(verified, 0), coalesce(fake, 0)" if {"verified", "fake"} <= cols else "0, 0"
    rows = conn.execute(f"select day, kind, name, path, hits, errors, {checked} from traffic where day between ? and ?", (lo, hi)).fetchall()
    info = {name: (owner, purpose) for _, name, owner, purpose in BOTS}
    bots = defaultdict(lambda: {"hits": 0, "errors": 0, "verified": 0, "fake": 0, "pages": set()})
    read_by, broken, people, landed, landed_errors, seen = defaultdict(Counter), defaultdict(Counter), Counter(), defaultdict(Counter), Counter(), set()
    goals_by = Counter()
    for day, kind, name, path, hits, errors, verified, fake in rows:
        hits, errors = hits or 0, errors or 0
        seen.add(day)
        if kind == "bot":
            real = max(0, hits - fake)
            b = bots[name]
            b["hits"] += real
            b["errors"] += errors
            b["verified"] += verified
            b["fake"] += fake
            if real:
                b["pages"].add(path)
                read_by[path][name] += real
            if errors:
                broken[path][name] += errors
        elif kind == "goal":
            goals_by[name] += hits
        elif kind == "referral":
            people[name] += hits
            landed[path][name] += hits
            landed_errors[path] += errors
    names = lambda c: [n for n, _ in sorted(c.items(), key=lambda x: (-x[1], x[0]))]
    ranked = lambda d: sorted(d.items(), key=lambda x: (-sum(x[1].values()), x[0]))[:TOP]
    out["days_with_data"] = len(seen)
    out["bots"] = [{"name": n, "owner": info.get(n, ("", ""))[0], "purpose": info.get(n, ("", ""))[1], "hits": b["hits"],
                    "errors": b["errors"], "pages": len(b["pages"]), "verified": b["verified"], "fake": b["fake"], "checkable": n in RANGES}
                   for n, b in sorted(bots.items(), key=lambda x: (-x[1]["hits"], x[0]))]
    out["bot_hits"] = sum(b["hits"] for b in out["bots"])
    out["verified_hits"] = sum(b["verified"] for b in out["bots"])
    out["fake_hits"] = sum(b["fake"] for b in out["bots"])
    out["answer_fetches"] = sum(b["hits"] for b in out["bots"] if b["purpose"] == "answer")
    out["top_pages"] = [{"path": p, "hits": sum(c.values()), "bots": names(c)} for p, c in ranked(read_by)]
    out["assistants"] = [{"name": n, "visits": v} for n, v in sorted(people.items(), key=lambda x: (-x[1], x[0]))]
    out["referrals"] = sum(people.values())
    out["landing"] = [{"path": p, "visits": sum(c.values()), "assistants": names(c), "errors": landed_errors[p]} for p, c in ranked(landed)]
    out["broken"] = [{"path": p, "errors": sum(c.values()), "bots": names(c)} for p, c in ranked(broken)]
    out["goals"] = sum(goals_by.values())
    out["goals_by"] = [{"name": n, "goals": g, "visits": people.get(n, 0)} for n, g in sorted(goals_by.items(), key=lambda x: (-x[1], x[0]))]
    if out["bot_hits"]:
        out["never_read"] = _never_read(conn, read_by)
    return out


def _page_key(path):
    p = urllib.parse.unquote(path or "/").rstrip("/")
    return p or "/"


def _never_read(conn, read_by):
    """The sitemap's pages (as the site audit last read it) that no AI bot asked for -> dict, or None with no sitemap."""
    try:
        r = conn.execute("select value from meta where key = 'sitemap'").fetchone()
        sm = json.loads(r[0]) if r else None
    except Exception:                       # no meta table yet, or a value that is not JSON
        return None
    urls = [u for u in (sm or {}).get("urls") or [] if isinstance(u, str)]
    if not urls:
        return None
    read = {_page_key(p) for p in read_by}
    pages, seen = [], set()
    for u in urls:
        key = _page_key(urllib.parse.urlsplit(u).path)
        if key not in seen:
            seen.add(key)
            pages.append((key, u))
    unread = [u for key, u in pages if key not in read]
    return {"sitemap": len(pages), "read": len(pages) - len(unread), "unread": len(unread), "pages": unread[:TOP], "checked": sm.get("checked")}


def text(s):
    """A short read-out of `summary` for the terminal. No line is wider than 100 characters."""
    s = s or {}
    span = f"{s.get('from', '?')} to {s.get('to', '?')}"
    if not s.get("bot_hits") and not s.get("referrals"):
        return "\n".join([f"No requests from AI bots and no visits from AI answers in the logs for {span}.",
                          "Marmalade reads access logs in the combined or common format (nginx, Apache, Caddy), the W3C",
                          "format of IIS, JSON lines (Vercel, Cloudflare Logpush, Netlify, Caddy) and CSV with a header",
                          "row, plain or gzipped."])
    days = s.get("days_with_data", 0)
    out = [f"AI traffic from {span} ({days:,} day{'' if days == 1 else 's'} with data).", ""]
    if s.get("bot_hits"):
        by = Counter()
        for b in s.get("bots", []):
            by[b.get("purpose")] += b.get("hits", 0)
        parts = [f"{by[p]:,} {label}" for p, label in PURPOSES.items() if by[p]]
        out += textwrap.wrap(f"AI bots made {s['bot_hits']:,} requests" + (": " + ", ".join(parts) if parts else "") + ".", 100)
        if s.get("verified_hits") or s.get("fake_hits"):
            unchecked = s["bot_hits"] - s.get("verified_hits", 0)
            out += textwrap.wrap(f"Checked against the addresses each company publishes: {s.get('verified_hits', 0):,} came from them"
                                 + (f", {unchecked:,} could not be checked" if unchecked else "")
                                 + (f". {s['fake_hits']:,} more used a bot's name from an address its company does not list: fake, and left out."
                                    if s.get("fake_hits") else "."), 100)
    else:
        out.append("No requests from AI bots.")
    if s.get("referrals"):
        out += textwrap.wrap(f"People arrived from AI answers {s['referrals']:,} times: "
                             + ", ".join(f"{a['name']} {a['visits']:,}" for a in s.get("assistants", [])) + ".", 100)
        if s.get("goals"):
            out += textwrap.wrap(f"About {s['goals']:,} visitors from AI answers went on to reach a goal page within {GOAL_DAYS} days: "
                                 + ", ".join(f"{g['name']} {g['goals']:,}" for g in s.get("goals_by", [])) + ". Visitors are matched by address and "
                                 "browser within one import, so people sharing a connection can merge: read it as an estimate.", 100)
    else:
        out.append("No visits from AI answers.")
    if s.get("bots"):
        checked = bool(s.get("verified_hits") or s.get("fake_hits"))
        head = f"  {'AI bot':<18} {'Owner':<12} {'Purpose':<8} {'Requests':>9} {'Pages':>7} {'Errors':>7}"
        out += ["", head + (f" {'Verified':>9} {'Fake':>6}" if checked else "")]
        cell = lambda b, k: f"{b.get(k, 0):,}" if b.get("checkable") else "-"
        out += [f"  {b['name'][:18]:<18} {b['owner'][:12]:<12} {b['purpose'][:8]:<8} {b['hits']:>9,} {b['pages']:>7,} {b['errors']:>7,}"
                + (f" {cell(b, 'verified'):>9} {cell(b, 'fake'):>6}" if checked else "")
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
    nr = s.get("never_read")
    if nr and nr.get("unread"):
        out += ["", f"Pages in your sitemap that no AI bot read in this period: {nr['unread']:,} of {nr['sitemap']:,}."]
        out += [fit(f"  {u}") for u in nr["pages"][:5]]
        if nr["unread"] > 5:
            out.append(f"  and {nr['unread'] - 5:,} more (`--json` lists {min(nr['unread'], TOP)}).")
    elif nr:
        out += ["", f"AI bots read every one of the {nr['sitemap']:,} pages in your sitemap in this period."]
    if s.get("verified_hits") or s.get("fake_hits"):
        out += [""] + textwrap.wrap("Bots are checked against the addresses their companies publish, where Marmalade has a list for them "
                                    "(- in the table: no list to check). The rest, and every referrer, are counted from what the request says.", 100)
    else:
        out += [""] + textwrap.wrap("Counted from the user agent and referrer each request sent. Both can be faked. When the log holds the "
                                    "client's address, bots are checked against the addresses their companies publish.", 100)
    return "\n".join(out)
