"""Visits from AI assistants, read from the referrer or source export of an analytics tool.

`traffic` counts them from server logs, which many small sites cannot get. Most can download a CSV from their
analytics instead, so `parse` reads one, `ai_rows` keeps the rows an AI assistant sent, and `totals` and `text` add
them up. Nothing is stored or sent anywhere.

A file is recognised by its column names, never its file name:

  Google Analytics 4   "#" comment lines, then "Session source / medium" or "Page referrer" with "Sessions" or users
  Plausible            sources.csv and referrers.csv: "name,visitors,bounce_rate,visit_duration"
  Fathom               "Referrer Hostname" with "Visits"
  Matomo               "Label" with "Visits" (or "nb_visits") and the actions columns
  Simple Analytics     the raw export: "referrer_hostname" or "document_referrer", with "is_unique"
  anything else        a source or referrer column and a column of visits, sessions or visitors

Plausible's sources.csv and referrers.csv describe the same visitors, so add up one of them, not both.
"""
import csv
import io
import re
import urllib.parse
from collections import Counter

from . import traffic, webmaster

TOOLS = {"ga4": "Google Analytics 4", "plausible": "Plausible", "fathom": "Fathom", "matomo": "Matomo",
         "simpleanalytics": "Simple Analytics", "generic": "the export"}
TOP = 10                    # landing pages that `text` lists

# How an assistant is written when an export gives its name and not its host.
_NAMES = {name.lower(): name for name in traffic.ASSISTANTS.values()}
_NAMES.update({"google gemini": "Gemini", "microsoft copilot": "Copilot", "le chat": "Mistral"})

# Column names as `_key` leaves them, the one to prefer first.
_SOURCES = ("sessionsourcemedium", "sessionsource", "sessionmanualsource", "sourcemedium", "pagereferrer", "source",
            "referrer", "referer", "referrerurl", "referrerhostname", "referringsite", "referrersource", "trafficsource")
_COUNTS = ("sessions", "visits", "visitors", "uniquevisitors")
_GA4_COUNTS = ("sessions", "totalusers", "activeusers")
_LANDINGS = ("landingpagequerystring", "landingpage", "entrypage")
_PLAUSIBLE = {"name", "visitors", "bouncerate", "visitduration"}


def _key(name):
    return re.sub(r"[^a-z0-9%]", "", name.lower())      # "%" stays: Matomo has "Visits" and "Visits (%)"


def _first(columns, names):
    return next((n for n in names if n in columns), None)


def _layout(columns, commented):
    """The normalized header of a table -> (tool, source column, count column, metric), or None when it is not a
    referrer export. `commented` says the file opens with "#" lines, as GA4's downloads do."""
    have = set(columns)
    if have == _PLAUSIBLE:
        return "plausible", "name", "visitors", "visitors"
    if "isunique" in have:
        source = _first(columns, ("referrerhostname", "documentreferrer", "utmsource"))
        return ("simpleanalytics", source, "isunique", "unique visits") if source else None
    if "eventname" in have:
        return None                             # one session is on a row for each of its events: adding them overcounts
    if "label" in have and have & {"actions", "nbactions", "maximumactionsinonevisit"}:
        count = _first(columns, ("visits", "nbvisits"))
        if count and not have & {"pageviews", "nbhits"}:        # the page reports have a Label too
            return "matomo", "label", count, "visits"
    source = _first(columns, _SOURCES)
    if not source:
        return None
    ga4 = commented or source.startswith("session") or source == "pagereferrer"
    count = _first(columns, _GA4_COUNTS if ga4 else _COUNTS)
    if not count:
        return None
    tool = "ga4" if ga4 else "fathom" if source == "referrerhostname" else "generic"
    metric = {"totalusers": "users", "activeusers": "active users", "uniquevisitors": "unique visitors"}.get(count, count)
    return tool, source, count, metric


def _tables(lines):
    """CSV rows -> the tables in them. A GA4 download can hold several, each under its own "#" lines; any other
    file is one table, blank lines and all."""
    commented = bool(lines) and bool(lines[0]) and lines[0][0].startswith("#")
    tables, table = [], []
    for row in lines:
        blank = not any(c.strip() for c in row)
        if commented and (blank or row[0].startswith("#")):
            if table:
                tables.append(table)
            table = []
        elif not blank:
            table.append(row)
    return commented, tables + ([table] if table else [])


def _assistant(source):
    """A host, "host / medium", a URL or a display name -> the assistant's name, or None."""
    value = source.split(" / ")[0].strip()
    return traffic._assistant(value) or _NAMES.get(value.lower())


def _path(value):
    """A landing page as an export writes it -> its path, without the query string."""
    value = value.strip()
    if not value or value.startswith("("):      # GA4 writes "(not set)"
        return ""
    try:
        return urllib.parse.urlsplit(value).path or "/"
    except ValueError:                          # a broken address in one row is no reason to lose the file
        return ""


def _day(value):
    value = value.strip()
    if re.fullmatch(r"\d{8}", value):           # GA4's Date dimension: 20261224
        value = f"{value[:4]}-{value[4:6]}-{value[6:]}"
    return webmaster._day(value)


def parse(name, raw):
    """One export -> {"name", "tool", "metric", "rows", "columns"}. `tool` is None, with no rows, for a file that is
    not a referrer export. Each row is {"day", "source", "assistant", "landing", "visits"}."""
    if raw.startswith(b"PK\x03\x04"):
        raise SystemExit(f"Could not read {name} as CSV: it is a zip or an Excel file. Unzip it, or download CSV.")
    try:
        text = webmaster._decode(raw)
        first = next((line for line in text.splitlines() if line.strip() and not line.lstrip('"').startswith("#")), "")
        delim = max((",", ";", "\t"), key=first.count)
        commented, tables = _tables(list(csv.reader(io.StringIO(text, newline=""), delimiter=delim)))
    except (csv.Error, UnicodeError) as err:
        raise SystemExit(f"Could not read {name} as CSV ({err}). Download the export again as CSV.") from None
    out = {"name": name, "tool": None, "metric": "", "rows": [], "columns": tables[0][0] if tables else []}
    for table in tables:
        columns = [_key(c) for c in table[0]]
        layout = _layout(columns, commented)
        if layout:
            out.update(tool=layout[0], metric=layout[3], columns=table[0],
                       rows=_rows(columns, table[1:], layout, delim == ";"))
            break
    return out


def _rows(columns, lines, layout, decimal_comma):
    tool, source_column, count_column, _ = layout
    out = []
    for line in lines:
        cells = dict(zip(columns, (c.strip() for c in line)))
        source = cells.get(source_column, "")
        landing = cells.get(_first(columns, _LANDINGS), "")
        day = cells.get("date", "")
        if tool == "simpleanalytics":
            # One row per page view or event. A "unique" page view is one that began a visit.
            if (cells.get("isunique", "").lower() not in ("true", "1") or cells.get("isrobot", "").lower() in ("true", "1")
                    or cells.get("datapoint", "pageview") not in ("", "pageview")):
                continue
            utm = cells.get("utmsource", "")      # ChatGPT adds it to its links, with or without a referrer
            if not _assistant(source) and (_assistant(utm) or not source):
                source = utm
            visits, landing = 1.0, cells.get("path", "")
            day = (cells.get("addediso") or cells.get("addeddate", ""))[:10]
        else:
            visits = webmaster._number(cells.get(count_column, ""), decimal_comma)
            if tool == "fathom":
                day = cells.get("timestamp", day)[:10]
            total = any(c.lower() == "grand total" for c in cells.values()) or source.lower() in ("total", "totals")
            if not source or total or not visits or not 0 < visits < float("inf"):     # nan fails both comparisons
                continue
        out.append({"day": _day(day), "source": source, "assistant": _assistant(source), "landing": _path(landing),
                    "visits": visits})
    return out


def ai_rows(parsed):
    """The rows an AI assistant sent."""
    return [r for r in parsed["rows"] if r["assistant"]]


def totals(rows):
    """Visits from AI assistants: the sum, by assistant, by landing page (biggest first) and the days covered."""
    by_assistant, by_landing = Counter(), Counter()
    days = []
    for r in rows:
        if not r["assistant"]:
            continue
        by_assistant[r["assistant"]] += r["visits"]
        if r["landing"]:
            by_landing[r["landing"]] += r["visits"]
        if r["day"]:
            days.append(r["day"])
    ordered = lambda counts: dict(sorted(counts.items(), key=lambda kv: (-kv[1], kv[0])))
    return {"visits": sum(by_assistant.values()), "by_assistant": ordered(by_assistant),
            "by_landing": ordered(by_landing), "from": min(days, default=None), "to": max(days, default=None)}


def text(parsed, totals):
    """What the command prints for one file."""
    name, tool = parsed["name"], parsed["tool"]
    if not tool:
        columns = [_key(c) for c in parsed["columns"]]
        hint = ("Export it again without the event name column." if "eventname" in columns else
                "In Simple Analytics, include the is_unique and referrer_hostname fields." if "referrerhostname" in columns
                else "Download the sources or referrers report as CSV.")
        return (f"Skipped {name}: its columns ({', '.join(c for c in parsed['columns'][:8] if c) or 'none'}) do not "
                f"give a source with a count of visits. {hint}")
    metric = parsed["metric"]
    if round(totals["visits"]) < 1:
        out = [f"{name}: no source in it is an AI assistant (rows read: {len(parsed['rows']):,})."]
    else:
        span = f", {totals['from']} to {totals['to']}" if totals["from"] else ""
        one = metric[:-1] if totals["visits"] == 1 else metric
        out = [f"{totals['visits']:,.0f} {one} from AI assistants ({name}{span}).", "", "By assistant:"]
        out += [f"  {n:>8,.0f}  {a}" for a, n in totals["by_assistant"].items()]
        if totals["by_landing"]:
            out += ["", "Top landing pages:"]
            out += [f"  {n:>8,.0f}  {p}" for p, n in list(totals["by_landing"].items())[:TOP]]
    who = "the export's" if tool == "generic" else f"{TOOLS[tool]}'" if TOOLS[tool].endswith("s") else f"{TOOLS[tool]}'s"
    out += ["", f"This is {who} own count of {metric} whose source was an AI assistant; visits that arrive with no "
                "referrer are not in it."]
    return "\n".join(out)
