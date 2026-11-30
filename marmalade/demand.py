"""How often people ask AI tools about your topics and the brands you track: AI search volume, through Treg.

`marmalade volume` makes one paid call (about a cent) for up to 1,000 phrases. The provider, DataForSEO,
estimates how many times a month each phrase is typed into AI tools, with twelve months of history.
Long questions nearly always come back as 0, because people word them in endless ways. Short phrases
carry the signal, so the call asks for every topic and every brand name as well as every question, and
the report shows whatever has volume. The numbers are estimates from one provider: compare them with
each other, not with anything else.
"""
import datetime
import json

from . import config, engines

TOOL = "dataforseo.x.ai-optimization-ai-keyword-data-keywords-search-volume-live"
EST = 0.012                     # dollars a call of up to 1,000 phrases ($0.0114 measured for 14 phrases on 26 Nov 2026)
MAX = 1000
LOCATIONS = {"US": 2840, "GB": 2826, "UK": 2826, "CA": 2124, "AU": 2036, "NZ": 2554, "IE": 2372, "IN": 2356, "SG": 2702,
             "ZA": 2710, "DE": 2276, "FR": 2250, "ES": 2724, "IT": 2380, "NL": 2528, "BE": 2056, "CH": 2756, "AT": 2040,
             "SE": 2752, "NO": 2578, "DK": 2208, "FI": 2246, "PL": 2616, "PT": 2620, "BR": 2076, "MX": 2484, "AR": 2032,
             "JP": 2392, "KR": 2410, "AE": 2784, "IL": 2376}
SCHEMA = """create table if not exists demand (phrase text, kind text, volume integer, monthly text, location text, checked text,
            primary key (phrase, kind))"""


def phrases(cfg, country=None):
    """-> [(phrase, kind)]: every topic, every tracked brand name and every live question asked in `country` (the
    project's country when none is given), no repeats. Volumes are per country, so a question for another market
    waits for a run with that country."""
    out, seen = [], set()
    where = (country or cfg.country).upper()
    live = [p for p in cfg.prompts if not p.get("paused") and (p.get("country") or cfg.country).upper() == where]
    for text, kind in ([(p["topic"], "topic") for p in live] + [(b.name, "brand") for b in cfg.brands]
                       + [(p["text"], "question") for p in live]):
        text = " ".join(str(text).split())
        if text and len(text) <= 250 and (text.lower(), kind) not in seen:
            seen.add((text.lower(), kind))
            out.append((text, kind))
    return out


def estimate(cfg, country=None):
    """-> (phrases, dollars) for one refresh."""
    n = len(phrases(cfg, country))
    return n, EST * max(1, -(-n // MAX))


def location(cfg, country=None):
    """The provider's location code for a country, the project's when none is given. Stops with the list of covered
    countries when there is none."""
    where = (country or cfg.country).upper()
    code = LOCATIONS.get(where)
    if not code:
        raise SystemExit(f"AI search volume is not available for the country {where}. It covers {', '.join(sorted(LOCATIONS))}.")
    return code


def language_for(cfg, country=None):
    """The language the questions in `country` are asked in: the project's, unless every question there has another."""
    where = (country or cfg.country).upper()
    tongues = {p.get("language") or cfg.language for p in cfg.prompts if not p.get("paused") and (p.get("country") or cfg.country).upper() == where}
    return (tongues.pop() if len(tongues) == 1 else cfg.language).lower()


def fetch(cfg, call=engines.call, country=None):
    """One paid call per 1,000 phrases. -> (rows, dollars billed); each row is
    {"phrase", "kind", "volume" (None when the provider has no figure), "monthly": [[YYYY-MM, volume], ...] oldest first}."""
    code, rows, cost = location(cfg, country), [], 0.0
    todo = phrases(cfg, country)
    for i in range(0, len(todo), MAX):
        batch = todo[i:i + MAX]
        raw, billed = call(TOOL, [{"language_code": language_for(cfg, country), "location_code": code, "keywords": [p for p, _ in batch]}],
                           "POST", cfg.tag, max_cost=0.05)
        cost += billed
        try:
            d = json.loads(raw)
            items = d["tasks"][0]["result"][0]["items"] or []
        except (ValueError, KeyError, IndexError, TypeError):
            raise engines.TregError(f"The volume tool did not answer in the expected shape (billed ${billed:.4f}): {raw[:160]}")
        found = {str(it.get("keyword") or "").lower(): it for it in items if isinstance(it, dict)}
        for phrase, kind in batch:
            it = found.get(phrase.lower()) or {}
            months = sorted((f'{m["year"]:04d}-{m["month"]:02d}', m.get("ai_search_volume"))
                            for m in it.get("ai_monthly_searches") or [] if isinstance(m, dict) and m.get("year") and m.get("month"))
            rows.append({"phrase": phrase, "kind": kind, "volume": it.get("ai_search_volume"), "monthly": [list(m) for m in months]})
    return rows, cost


def save(conn, rows, country, today=None):
    """Store a refresh. It replaces the last one whole, so a topic or competitor you removed stops showing."""
    conn.execute(SCHEMA)
    conn.execute("delete from demand")
    day = (today or datetime.date.today()).isoformat()
    for r in rows:
        conn.execute("insert or replace into demand values (?,?,?,?,?,?)",
                     (r["phrase"], r["kind"], r["volume"], json.dumps(r["monthly"]), country.upper(), day))
    conn.commit()


def stored(conn):
    """What the last refresh found -> {"checked", "location", "topics", "brands", "questions": {phrase lower: volume}, "rows"}
    or None before the first `marmalade volume`."""
    if not conn.execute("select 1 from sqlite_master where name = 'demand'").fetchone():
        return None
    rows = config.rows(conn, "select * from demand order by kind, volume desc, phrase")
    if not rows:
        return None
    for r in rows:
        r["monthly"] = json.loads(r["monthly"] or "[]")
    pick = lambda kind: {r["phrase"].lower(): r["volume"] for r in rows if r["kind"] == kind}
    return {"checked": max(r["checked"] for r in rows), "location": rows[0]["location"],
            "topics": pick("topic"), "brands": pick("brand"), "questions": pick("question"), "rows": rows}


def text(d, cfg):
    """A short read-out for the terminal."""
    if not d:
        return "No AI search volume yet. `marmalade volume` fetches it in one call (about a cent)."
    fmt = lambda v: "-" if v is None else f"{v:,}"
    out = [f"Estimated searches a month in AI tools ({d['location']}, checked {d['checked']}):", "", "Topics:"]
    out += [f"  {fmt(v):>9}  {r['phrase']}" for r in d["rows"] if r["kind"] == "topic" for v in [r["volume"]]]
    out += ["", "Brand names:"] + [f"  {fmt(r['volume']):>9}  {r['phrase']}" for r in d["rows"] if r["kind"] == "brand"]
    asked = [r for r in d["rows"] if r["kind"] == "question" and r["volume"]]
    out += ["", "Questions with volume:" if asked else "Your questions as written: no measurable volume. That is normal; the topics carry the signal."]
    out += [f"  {r['volume']:>9,}  {r['phrase']}" for r in asked]
    return "\n".join(out)
