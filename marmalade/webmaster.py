"""`marmalade webmaster FILE...`: what Bing and Google themselves say about you in their AI answers, from your exports.

Bing Webmaster Tools' AI Performance report counts how often Copilot and Bing's AI answers cited your pages, and lists
the grounding queries: the searches the AI ran before it answered. Search Console's generative AI report counts the
impressions and clicks your pages had in Google's AI features. Neither has an API for this yet, so you download the
export (CSV, or Search Console's zip) and Marmalade reads it. Nothing leaves your machine and nothing is spent.

The files are recognised by their column names, not their file names, and neither company documents its layout, so
the readers accept the spellings seen in real exports (Bing: "Grounding Query", "Intent", "Topic", "Citations",
"Citation Share", "Page", "Date", "Cited Pages"; Search Console: "Top pages", "Top queries", "Date", "Clicks",
"Impressions", "CTR", "Position"). A file it cannot place is named, with its columns, and skipped.

Each import of a list (queries or pages) replaces the last one from the same source, since an export covers the period
it was downloaded for. Daily rows are kept day by day, so a new export adds the days it has.
"""
import csv
import datetime
import io
import json
import re
import shlex
import sqlite3
import zipfile
from pathlib import Path

from . import config, research

SCHEMA = """create table if not exists webmaster (source text, kind text, day text, item text, page text default '',
            clicks real, impressions real, citations real, share real, intent text, topic text, imported text,
            primary key (source, kind, day, item, page))"""
SOURCES = {"bing": "Bing (Copilot and Bing's AI answers)", "google": "Google (Search Console)"}
SCOPE_FILTERS = ("search type", "search appearance", "type", "report", "surface")     # the Filters.csv rows that say which report it is
AI_FILTER = re.compile(r"(?i)\bai\b|generative|ai mode|ai overview")     # a Search Console export's Filters.csv when it came from the AI report
TOP = 15
MOST_BYTES = 50 * 1024 * 1024       # a file bigger than this is not an export

# Column names in lower case with spaces squeezed -> the field they hold
_COLUMNS = {
    "query": ("grounding query", "grounding queries", "top queries", "query", "queries", "search query", "keyword"),
    "page": ("page", "pages", "top pages", "url", "cited page", "cited url", "address", "landing page"),
    "day": ("date", "day"),
    "citations": ("citations", "total citations", "total_citations", "citation count", "cited", "times cited"),
    "cited_pages": ("cited pages", "cited_pages", "pages cited"),
    "share": ("citation share", "citation_share", "share of citations", "share"),
    "clicks": ("clicks", "url clicks"),
    "impressions": ("impressions",),
    "intent": ("intent", "query intent"),
    "topic": ("topic", "query topic"),
}


def _norm(h):
    return " ".join((h or "").replace("\ufeff", "").strip().strip('"').lower().replace("_", " ").split())


def _field_map(header):
    """{field: column index} for a header row."""
    names = [_norm(h) for h in header]
    out = {}
    for field, aliases in _COLUMNS.items():
        for a in aliases:
            a = _norm(a)
            if a in names and field not in out:
                out[field] = names.index(a)
    return out


def kind_of(fields):
    """What a file holds, from its fields -> (source, kind) or None. Citations mean Bing; clicks or impressions mean
    Search Console."""
    bing = "citations" in fields or "share" in fields or "cited_pages" in fields
    google = "clicks" in fields or "impressions" in fields
    if bing == google:
        return None
    source = "bing" if bing else "google"
    if "query" in fields and "page" in fields:
        return source, "pair"
    for kind in ("query", "page", "day"):
        if kind in fields:
            return source, kind
    return source, None                         # a breakdown this does not use: countries, devices, search appearance


def _decode(raw):
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return raw.decode("utf-16")
    for enc in ("utf-8-sig", "cp1252"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("latin-1")


def _number(text, decimal_comma=False):
    """A count, a share or a CTR as written in an export -> float, or None. "12.5%" is 0.125; "1,234" is 1234, and
    with `decimal_comma` "0,5" is 0.5."""
    t = (text or "").strip().replace("\u00a0", "").replace(" ", "")
    if not t or t in ("-", "--", "n/a"):
        return None
    pct = t.endswith("%")
    t = t.rstrip("%")
    if decimal_comma:
        t = t.replace(".", "").replace(",", ".")
    else:
        t = t.replace(",", "")
    try:
        v = float(t)
    except ValueError:
        return None
    return v / 100 if pct else v


def _day(text):
    """A date as written in an export -> "YYYY-MM-DD", or "" when it is not one. A slashed date is month first, as
    both companies write it in English, unless the first part is over 12; a dotted date is day first."""
    t = (text or "").strip()
    m = re.match(r"^(\d{4})-(\d{1,2})-(\d{1,2})", t)
    if m:
        y, mo, d = map(int, m.groups())
    else:
        m = re.match(r"^(\d{1,2})([/.])(\d{1,2})[/.](\d{4})$", t)
        if m:
            a, sep, b, y = int(m[1]), m[2], int(m[3]), int(m[4])
            mo, d = (b, a) if a > 12 or sep == "." else (a, b)        # 01.02.2026 is written day first
        else:
            for fmt in ("%b %d, %Y", "%B %d, %Y", "%d %b %Y", "%d %B %Y"):
                try:
                    return datetime.datetime.strptime(t, fmt).date().isoformat()
                except ValueError:
                    continue
            return ""
    try:
        return datetime.date(y, mo, d).isoformat()
    except ValueError:
        return ""


def parse(name, raw):
    """One CSV export -> {"name", "source", "kind", "rows", "columns"}; source and kind are None for a file it cannot
    place. Rows are dicts with the fields found."""
    try:
        text = _decode(raw)
        first = text.split("\n", 1)[0]
        delim = max((";", ",", "\t"), key=first.count) if first else ","
        rows = list(csv.reader(io.StringIO(text), delimiter=delim))
    except (csv.Error, UnicodeError) as err:
        raise SystemExit(f"Could not read {name} as CSV ({err}). Download the export again as CSV.") from None
    rows = [r for r in rows if any(c.strip() for c in r)]
    if not rows:
        return {"name": name, "source": None, "kind": None, "rows": [], "columns": []}
    if [_norm(c) for c in rows[0][:2]] == ["filter", "value"]:     # Search Console's Filters.csv: which report and period
        return {"name": name, "source": None, "kind": "filters", "rows": [(_norm(r[0]), r[1] if len(r) > 1 else "") for r in rows[1:] if r], "columns": rows[0]}
    fields = _field_map(rows[0])
    placed = kind_of(fields)
    out = {"name": name, "source": placed[0] if placed else None, "kind": placed[1] if placed else None, "rows": [], "columns": rows[0]}
    if not placed or not placed[1]:
        return out
    comma = delim == ";"
    for r in rows[1:]:
        get = lambda f, r=r: r[fields[f]].strip() if f in fields and fields[f] < len(r) else ""
        row = {"query": get("query"), "page": get("page"), "day": _day(get("day")), "intent": get("intent"), "topic": get("topic")}
        for f in ("citations", "cited_pages", "share", "clicks", "impressions"):
            row[f] = _number(get(f), comma)
        if row["share"] is not None and not get("share").endswith("%"):
            row["share"] /= 100                     # Bing shows the share as a percentage: 3.2 is 3.2%, with or without the sign
        if out["kind"] == "day" and not row["day"]:
            continue                                # a total line under the days
        if out["kind"] in ("query", "pair") and not row["query"] or out["kind"] in ("page", "pair") and not row["page"]:
            continue
        out["rows"].append(row)
    return out


def read_files(paths):
    """Every export in `paths` (CSV files, Search Console's zip, or folders of them) -> [parse() results]. A file that
    cannot be read stops with its name."""
    out = []
    for p in map(Path, paths):
        if p.is_dir():
            out += read_files(sorted(x for x in p.iterdir() if x.suffix.lower() in (".csv", ".zip")))
            continue
        if not p.is_file():
            raise SystemExit(f"No such file: {p}.")
        if p.stat().st_size > MOST_BYTES:
            raise SystemExit(f"{p} is over 50 MB, which is more than an export holds.")
        if p.suffix.lower() in (".xlsx", ".xls"):
            raise SystemExit(f"{p} is an Excel file. Download the export as CSV instead and run this again.")
        if p.suffix.lower() == ".zip":
            try:
                with zipfile.ZipFile(p) as z:
                    for info in z.infolist():
                        if info.filename.lower().endswith(".csv") and info.file_size <= MOST_BYTES:
                            out.append(parse(f"{p.name}/{info.filename}", z.read(info)))
            except zipfile.BadZipFile:
                raise SystemExit(f"{p} is not a zip file that can be opened.") from None
        else:
            out.append(parse(p.name, p.read_bytes()))
    return out


def save(conn, parsed, today=None):
    """Store what was read -> {(source, kind): rows saved}. A list replaces the last list from the same source; daily
    rows replace the same days."""
    conn.execute(SCHEMA)
    now = (today or datetime.date.today()).isoformat()
    saved, cleared = {}, set()
    ai = any(f["kind"] == "filters" and any(k in SCOPE_FILTERS and AI_FILTER.search(v) for k, v in f["rows"]) for f in parsed)
    for f in parsed:
        if not f["source"] or not f["rows"]:
            continue
        src, kind = f["source"], f["kind"]
        if src == "google":                     # AI-report rows and every-search rows are never mixed in one list
            scope = "ai" if ai else "unknown"
            if config.get_meta(conn, f"webmaster:google:scope:{kind}") not in (None, scope):
                conn.execute("delete from webmaster where source = 'google' and kind = ?", (kind,))
            config.set_meta(conn, f"webmaster:google:scope:{kind}", scope)
        if kind != "day" and (src, kind) not in cleared:
            conn.execute("delete from webmaster where source = ? and kind = ?", (src, kind))      # once per import, not per file
            cleared.add((src, kind))
        for r in _per_item(f["rows"], kind):
            item = r["day"] if kind == "day" else r["query"] if kind in ("query", "pair") else r["page"]
            conn.execute("insert or replace into webmaster (source, kind, day, item, page, clicks, impressions, citations, share, intent, topic, imported) "
                         "values (?,?,?,?,?,?,?,?,?,?,?,?)",
                         (src, kind, r["day"] if kind == "day" else "", item, r["page"] if kind == "pair" else "",
                          r["clicks"], r["impressions"], r["citations"], r["share"], r["intent"], r["topic"], now))
        saved[(src, kind)] = saved.get((src, kind), 0) + len(f["rows"])
        config.set_meta(conn, f"webmaster:{src}:{kind}", json.dumps({"file": f["name"], "imported": now, "rows": len(f["rows"])}))
    conn.commit()
    return saved


def _per_item(rows, kind):
    """A list's rows, one per item: a page or query listed once a day is summed over the days (its share and labels
    are the first row's)."""
    if kind == "day":
        return rows
    out = {}
    for r in rows:
        k = (r["query"], r["page"])
        if k not in out:
            out[k] = dict(r, day="")
            continue
        for f in ("citations", "cited_pages", "clicks", "impressions"):
            if r[f] is not None:
                out[k][f] = (out[k][f] or 0) + r[f]
    return list(out.values())


def _similar(a, b):
    ka, kb = research.keys(a), research.keys(b)
    return bool(ka and kb) and len(ka & kb) / len(ka | kb) >= 0.5


def summary(conn, cfg, days=30, today=None):
    """What the stored exports say -> {"bing": {...} or None, "google": {...} or None}. Each holds the totals, the top
    pages with how many of the tracked answers in the last `days` days cite each, and the top queries; Bing's queries
    the questions do not cover yet are listed apart, as "untracked"."""
    try:
        rows = config.rows(conn, "select * from webmaster")
    except sqlite3.OperationalError:                # no table yet: nothing imported
        return {"bing": None, "google": None}
    today = today or datetime.date.today()
    since = (today - datetime.timedelta(days=days)).isoformat()
    cited = {}
    for a in config.rows(conn, "select urls from answers where answered = 1 and day >= ?", (since,)):
        for u in set(a["urls"]):
            k = _url_key(u)
            cited[k] = cited.get(k, 0) + 1
    asked = [p["text"] for p in cfg.prompts] if cfg is not None else []
    out = {}
    for src in SOURCES:
        mine = [r for r in rows if r["source"] == src]
        if not mine:
            out[src] = None
            continue
        daily = sorted((r for r in mine if r["kind"] == "day"), key=lambda r: r["day"])
        pages = sorted((r for r in mine if r["kind"] == "page"), key=lambda r: -(r["citations"] or r["impressions"] or 0))
        queries = sorted((r for r in mine if r["kind"] == "query"), key=lambda r: -(r["citations"] or r["impressions"] or 0))
        metric = "citations" if src == "bing" else "impressions"
        def total(f, lists=(daily, pages, queries)):     # the daily rows when there are any, else the pages, else the queries
            for rs in lists:
                vals = [r[f] for r in rs if r[f] is not None]
                if vals:
                    return sum(vals)
            return None
        d = {"label": SOURCES[src], "metric": metric,
             "from": daily[0]["day"] if daily else None, "to": daily[-1]["day"] if daily else None, "days": len(daily),
             "citations": total("citations"), "clicks": total("clicks"), "impressions": total("impressions"),
             "ai_only": src == "bing" or all(config.get_meta(conn, f"webmaster:google:scope:{k}") == "ai" for k in {r["kind"] for r in mine}),
             "pages": [{"url": r["item"], "citations": r["citations"], "clicks": r["clicks"], "impressions": r["impressions"],
                        "tracked_answers": cited.get(_url_key(r["item"]), 0)} for r in pages[:TOP]],
             "queries": [{"query": r["item"], "citations": r["citations"], "share": r["share"], "intent": r["intent"], "topic": r["topic"],
                          "clicks": r["clicks"], "impressions": r["impressions"], "tracked": any(_similar(r["item"], q) for q in asked)}
                         for r in queries[:TOP * 2]],
             "imported": max((r["imported"] for r in mine), default=None)}
        d["untracked"] = [q for q in d["queries"] if not q["tracked"]][:TOP]
        out[src] = d
    return out


def quoted(text):
    """A query as one shell argument, safe to paste: in double quotes when that is plain, else quoted for the shell."""
    return f'"{text}"' if re.fullmatch(r"[\w .,:'?&/+-]*", text) else shlex.quote(text)


def _url_key(url):
    """A page address in the form two spellings share: no scheme, no www, no query, no trailing slash."""
    u = (url or "").strip().lower()
    u = re.sub(r"^[a-z]+://", "", u).removeprefix("www.").split("#")[0].split("?")[0]
    return u.rstrip("/")


def text(s, saved=None, skipped=()):
    """The summary as plain lines."""
    out = []
    for name, cols in skipped:
        out.append(f"Skipped {name}: its columns ({', '.join(c for c in cols[:8] if c) or 'none'}) are not a Bing AI Performance or Search Console export.")
    if saved:
        out.append("Read " + ", ".join(f"{n:,} {k if k != 'pair' else 'query-page'} rows from {SOURCES[src].split(' (')[0]}" for (src, k), n in sorted(saved.items())) + ".")
    for src in SOURCES:
        d = s.get(src)
        if not d:
            continue
        out += ["", d["label"]]
        span = f" from {d['from']} to {d['to']}" if d["from"] else ""
        if src == "bing":
            if d["citations"]:
                out.append(f"  {d['citations']:,.0f} citations of your pages{span}.")
        elif d["impressions"] is not None:
            out.append(f"  {d['impressions']:,.0f} impressions and {d['clicks'] or 0:,.0f} clicks{span}"
                       + (" in AI features." if d["ai_only"] else
                          ". The export does not say it came from the generative AI report, so these may be every search, not only AI."))
        if d["pages"]:
            out.append("  Pages, with how many of your tracked answers cite each:")
            for p in d["pages"][:8]:
                n = p["citations"] if src == "bing" else p["impressions"]
                out.append(f"    {n or 0:>8,.0f}  {p['url']}  ({p['tracked_answers']} tracked)")
        if d["queries"]:
            out.append("  " + ("Grounding queries (what the AI searched before it answered):" if src == "bing" else "Queries:"))
            for q in d["queries"][:8]:
                n = q["citations"] if src == "bing" else q["impressions"]
                extra = ", ".join(x for x in (q["intent"], q["topic"]) if x)
                out.append(f"    {n or 0:>8,.0f}  {q['query']}" + (f"  [{extra}]" if extra else "") + ("" if q["tracked"] else "  (not tracked)"))
        if src == "bing" and d["untracked"]:
            out.append("  Questions you do not track yet. Add the ones a buyer would ask:")
            for q in d["untracked"][:5]:
                out.append(f"    marmalade add-prompt {quoted(q['query'])}")
    if not any(s.values()):
        out.append("Nothing imported yet. Download Bing Webmaster Tools' AI Performance export or Search Console's generative AI "
                   "report as CSV, then run `marmalade webmaster FILE`.")
    return "\n".join(out)
