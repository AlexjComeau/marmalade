"""The numbers on the report, all computed from stored answers.

visibility      answers that name the brand / answers given
citation share  answers that cite the brand's site / answers given
avg position    where the brand comes among the tracked brands an answer names, when it is named
recommended     graded answers that put the brand first / graded answers (needs grading, which is on
                unless judge = false in marmalade.toml)
share of voice  answers that name the brand / the same count summed over every tracked brand
A question that already names one of the tracked brands, your own included, is kept but left out of these scores.
"""
import datetime
import math
import re
from collections import Counter, defaultdict

from . import config, engines as engines_, score
from .engines import ENGINES, SURFACES
from .engines import surface as asked_through

QUIET = "no AI answer shown"


def _since(days, today=None):
    today = today or datetime.date.today()
    return (today - datetime.timedelta(days=days - 1)).isoformat(), today.isoformat()


def window(conn, days, today=None, offset=0):
    today = today or datetime.date.today()
    lo, hi = _since(days, today - datetime.timedelta(days=offset))
    return config.rows(conn, "select * from answers where answered = 1 and day between ? and ? order by day, id", (lo, hi))


def scored(answers, cfg):
    """Answers that count toward the scores: those to prompts that name no tracked brand."""
    memo = {}
    def ok(a):
        k = (a["prompt"], a["persona"])
        if k not in memo:
            memo[k] = score.why_left_out(a["prompt"], a["persona"], cfg) is None
        return memo[k]
    return [a for a in answers if ok(a)]


def margin(p, n, groups=None):
    """How far a share measured over n answers could move by chance: the farther edge of its 95% Wilson
    interval from the share. A move smaller than this is not evidence of a change. Unlike the plain
    1.96 * sqrt(p * (1 - p) / n), it is not zero when no answer, or every answer, named the brand.
    `groups` is (named, answers) for each question. Answers to one question agree with each other far more than
    answers to different questions do, so n answers to a few questions are worth fewer than n separate draws; with
    groups the interval uses that smaller, effective count, and is wider."""
    if not n:
        return None
    n = effective(p, n, groups) if groups else n
    z2 = 1.96 ** 2
    centre = (p + z2 / (2 * n)) / (1 + z2 / n)
    half = 1.96 * math.sqrt(p * (1 - p) / n + z2 / (4 * n * n)) / (1 + z2 / n)
    return max(p - (centre - half), centre + half - p)


def band(stats):
    """The band to show next to a share: the range across questions when there is one, else the plain margin."""
    return stats.get("range") or stats.get("margin")


def effective(p, n, groups):
    """How many separate draws n answers grouped by question are worth: n divided by the design effect, the
    between-question variance of the share over the variance n separate draws would give. Never more than n, never
    fewer than the number of questions. With one question, or a share of 0 or 1, it is n."""
    k = len(groups)
    if k < 2 or not 0 < p < 1:
        return n
    spread = k / (k - 1) * sum((h - p * t) ** 2 for h, t in groups) / (n * n)
    deff = max(1.0, spread / (p * (1 - p) / n))
    return min(n, max(k, n / deff))


def _groups(answers, hit):
    """(hits, answers) for each question in `answers`."""
    by = defaultdict(lambda: [0, 0])
    for a in answers:
        g = by[a.get("prompt")]
        g[0] += 1 if hit(a) else 0
        g[1] += 1
    return [tuple(v) for v in by.values()]


def _clip(text, limit=6000):
    """An answer short enough to keep in the report: whole when it fits, else up to the last line or sentence
    that fits. -> (text, was it shortened)."""
    if len(text) <= limit:
        return text, False
    end = max(text.rfind("\n", 0, limit), text.rfind(". ", 0, limit) + 1)
    return text[:end if end > limit * 0.7 else limit].rstrip(), True


def _brand_stats(answers, b):
    n = len(answers)
    named = [a for a in answers if b.name in a["brands"]]
    cited = [a for a in answers if score.cites(a["urls"], b.domain)]
    pos = [a["brands"].index(b.name) + 1 for a in named]
    judged = [a for a in answers if isinstance((a.get("grade") or {}).get("tones"), dict)]
    tones = [a["grade"]["tones"][b.name] for a in judged if b.name in a["grade"]["tones"] and b.name in a["brands"]]   # not for a namesake
    vis = len(named) / n if n else 0.0
    return {"brand": b.name, "own": b.own, "answers": n, "named": len(named), "cited": len(cited),
            "named_any": sum(1 for a in answers if a["brands"]),
            "visibility": vis, "citation": len(cited) / n if n else 0.0, "margin": margin(vis, n), "range": margin(vis, n, _groups(answers, lambda a: b.name in a["brands"])),
            "position": sum(pos) / len(pos) if pos else None,
            "judged": len(judged), "recommended": sum(1 for a in judged if a["grade"].get("recommended") == b.name and b.name in a["brands"]) / len(judged) if judged else None,
            "toned": len(tones), "positive": sum(1 for t in tones if t == "positive") / len(tones) if tones else None}


def openings(m, cfg):
    """The topics where you trail the brand named most, biggest first -> [{"topic", "answers", "visibility", "leader",
    "leader_visibility", "gap", "searches", "missed", "worth"}]. "searches" is the topic's AI searches a month from the
    last `marmalade volume` (None without one); "missed" is searches times the gap, the searches a month where the
    leader's share of answers runs ahead of yours; "worth" is missed times [report] search_value, when one is set.
    Long questions rarely carry a search volume of their own, so openings are sized by topic."""
    vol = (m.get("demand") or {}).get("topics") or {}
    out = []
    for t in m.get("topics") or []:
        if t["leader"] in (None, m["brand"]) or t["answers"] < 3:
            continue
        gap = max(0.0, (t["leader_visibility"] or 0) - t["visibility"])
        if gap <= 0:
            continue
        v = vol.get(t["topic"].lower()) if vol else None
        missed = round(v * gap) if v is not None else None
        out.append({"topic": t["topic"], "answers": t["answers"], "visibility": t["visibility"], "leader": t["leader"],
                    "leader_visibility": t["leader_visibility"], "gap": gap, "searches": v, "missed": missed,
                    "worth": round(missed * cfg.search_value, 2) if missed is not None and cfg.search_value else None})
    out.sort(key=lambda o: (-(o["missed"] if o["missed"] is not None else -1), -o["gap"], o["topic"]))
    return out


def grid(answers, cfg):
    """Each question against each engine -> {"engines", "rows": [{"prompt", "country", "topic", "visibility", "cells":
    {engine: {"n", "named", "visibility", "leader"}}}]}, questions ordered as marmalade.toml lists them. A cell's
    "leader" is the brand named most in that cell's answers: yours when you tie for most, none when rivals tie or the
    cell holds fewer than 3 answers."""
    me = cfg.brand.name
    cells, eng = defaultdict(lambda: {"n": 0, "named": 0, "names": Counter()}), set()
    for a in answers:
        c = cells[(a["prompt"], a["country"], a["engine"])]
        c["n"] += 1
        c["named"] += me in a["brands"]
        c["names"].update(set(a["brands"]))
        eng.add(a["engine"])
    order = {p["text"]: i for i, p in enumerate(cfg.prompts)}
    rows = {}
    for (prompt, country, engine), c in cells.items():
        r = rows.setdefault((prompt, country), {"prompt": prompt, "country": country, "topic": "", "cells": {}, "n": 0, "named": 0})
        top = c["names"].most_common()
        best = [n for n, k in top if k == top[0][1]] if top else []
        leader = None if c["n"] < 3 or not best else me if me in best else best[0] if len(best) == 1 else None   # a tie between rivals names none
        r["cells"][engine] = {"n": c["n"], "named": c["named"], "visibility": c["named"] / c["n"], "leader": leader}
        r["n"] += c["n"]
        r["named"] += c["named"]
    topics = {(a["prompt"], a["country"]): a["topic"] for a in answers}
    out = []
    for key, r in sorted(rows.items(), key=lambda kv: (order.get(kv[0][0], 999), kv[0])):
        r["topic"] = topics.get(key, "")
        r["visibility"] = r["named"] / r["n"] if r["n"] else 0.0
        out.append({k: r[k] for k in ("prompt", "country", "topic", "visibility", "cells")})
    return {"engines": sorted(eng), "rows": out}


def _pasted(answers):
    """How many of these answers a person pasted in with `marmalade paste` rather than Marmalade asking for them."""
    return sum(1 for a in answers if isinstance(a.get("via"), dict) and a["via"].get("paste"))


def _searched(answers):
    """For a model asked through a router: was web search asked for, in how many answers did the model use it, and
    how many answers ran into the length limit -> {"search", "searched", "search_known", "cut", "via_known"}, or {}
    for every other engine and for answers stored before this was kept."""
    known = [a["via"] for a in answers if isinstance(a.get("via"), dict)]
    if not known:
        return {}
    return {"search": any(v.get("search") for v in known), "searched": sum(1 for v in known if (v.get("searches") or 0) > 0),
            "search_known": sum(1 for v in known if "searches" in v), "cut": sum(1 for v in known if v.get("cut")), "via_known": len(known)}


def _describing(name, answers, used, cfg):
    """The sentence that best describes `name` in the newest 40 answers: one that starts with the name or
    says what it is or does beats one that only lists it among competitors."""
    pat, best, top = score._pattern(name), None, None
    says = re.compile(r"%s\W{0,3}\s+(is|are|was|offers|has|lets|gives|provides|focuses|stands out|works|combines|includes|helps|bundles)\b" % re.escape(name), re.I)
    for a in sorted(answers, key=lambda a: a["day"], reverse=True)[:40]:
        for s in score.sentences(a["text"]):
            if s in used or not 40 <= len(s) <= 320 or len(s.split()) < 7 or not pat.search(s):
                continue
            mark = (3 * bool(re.match(r"\W*%s\b" % re.escape(name), s, re.I)) + 2 * bool(says.search(s))
                    - max(0, len(score.brands_in(s, cfg.brands)) - 2) - (not s.endswith((".", "!", "?"))))
            if top is None or mark > top:
                best, top = s, mark
    return best


def profile(answers, cfg, limit=6):
    """How the engines describe your brand: the newest sentence naming you from each engine that names
    you, busiest engine first, and the tone mix when answers were graded."""
    me = cfg.brand.name
    mine = [a for a in answers if me in a["brands"]]
    by_engine = defaultdict(list)
    for a in mine:
        by_engine[a["engine"]].append(a)
    quotes, used = [], []
    for engine, rows in sorted(by_engine.items(), key=lambda kv: (-len(kv[1]), kv[0])):
        sentence = _describing(me, rows, used, cfg)
        if sentence:
            used.append(sentence)
            quotes.append({"engine": engine, "label": ENGINES.get(engine, {}).get("label", engine), "sentence": sentence, "answers": len(rows)})
    tones = Counter(a["grade"]["tones"][me] for a in mine if isinstance((a.get("grade") or {}).get("tones"), dict) and me in a["grade"]["tones"])
    return {"named": len(mine), "quotes": quotes[:limit], "tones": dict(tones), "toned": sum(tones.values())}


COUNTRIES = {"US": "the US", "GB": "the UK", "UK": "the UK", "CA": "Canada", "AU": "Australia", "NZ": "New Zealand", "IE": "Ireland", "IN": "India",
             "SG": "Singapore", "ZA": "South Africa", "DE": "Germany", "FR": "France", "ES": "Spain", "IT": "Italy", "NL": "the Netherlands",
             "BE": "Belgium", "CH": "Switzerland", "AT": "Austria", "SE": "Sweden", "NO": "Norway", "DK": "Denmark", "FI": "Finland",
             "PL": "Poland", "PT": "Portugal", "BR": "Brazil", "MX": "Mexico", "AR": "Argentina", "JP": "Japan", "KR": "South Korea",
             "AE": "the United Arab Emirates", "IL": "Israel"}
LANGUAGE_NAMES = {"en": "English", "fr": "French", "de": "German", "es": "Spanish", "it": "Italian", "nl": "Dutch", "pt": "Portuguese",
                  "sv": "Swedish", "no": "Norwegian", "da": "Danish", "fi": "Finnish", "pl": "Polish", "ja": "Japanese", "ko": "Korean",
                  "he": "Hebrew", "ar": "Arabic"}


def date_text(iso):
    """2026-11-20 -> "20 November 2026", the date style for text a person reads."""
    d = datetime.date.fromisoformat(iso)
    return f"{d.day} {d:%B %Y}"                     # no %-d: Windows' strftime refuses it


def market(country, language):
    """US, en -> "a buyer in the US, in English"."""
    return f"a buyer in {COUNTRIES.get(country.upper(), country.upper())}, in {LANGUAGE_NAMES.get(language.lower(), language)}"


def markets_text(markets):
    """[{"country", "language"}, ...] -> "a buyer in the US, in English" for one market; for several, "buyers in the US
    and Germany, in English" when the language is shared, else "buyers in the US (English) and Germany (German)"."""
    pairs = list(dict.fromkeys((m["country"].upper(), m["language"].lower()) for m in markets))
    if not pairs:
        return ""
    if len(pairs) == 1:
        return market(*pairs[0])
    where = lambda c: COUNTRIES.get(c, c)
    tongue = lambda l_: LANGUAGE_NAMES.get(l_, l_)
    both = lambda items: items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]
    if len({l_ for _, l_ in pairs}) == 1:
        return f"buyers in {both([where(c) for c, _ in pairs])}, in {tongue(pairs[0][1])}"
    return "buyers in " + both([f"{where(c)} ({tongue(l_)})" for c, l_ in pairs])


def niche_terms(cfg):
    """What buyers in your niche write: [brand] niche in marmalade.toml or, when it is not set, the capitalised word
    that 40% or more of your questions share (Foundry, Shopify). -> (terms, True when it was found that way)."""
    if cfg.niche:
        return list(cfg.niche), False
    qs = [p["text"] for p in cfg.prompts if not p.get("paused")]
    if len(qs) < 5:
        return [], False
    known = {t.lower() for b in cfg.brands for t in [b.name, *b.aliases]}
    skip = score._GENERIC | score._NOT_NAMES                # common words and non-brand names are never the niche
    count = Counter()
    for q in qs:
        words = re.findall(r"[A-Za-z][A-Za-z0-9&+.-]*[A-Za-z0-9]|[A-Za-z]", q)
        count.update({w for w in words[1:] if w[0].isupper() and len(w) >= 3 and not w.isupper() and w.lower() not in known and w.lower() not in skip})
    word, n = count.most_common(1)[0] if count else ("", 0)
    return ([word], True) if n >= 0.4 * len(qs) else ([], False)


def names_niche(question, terms):
    return any(re.search(r"(?<![A-Za-z0-9])" + re.escape(t) + r"(?![A-Za-z0-9])", question, re.I) for t in terms)


def share_of_voice(board):
    """Adds "sov" to each brand on the board: the answers that name it over that count summed for every tracked brand,
    so the shares add up to 1. Visibility is a share of answers; this is a share of mentions. 0 for all when none is named."""
    total = sum(s["named"] for s in board)
    for s in board:
        s["sov"] = s["named"] / total if total else 0.0
    return board


# Who is asking, for the persona split. names_competitor and names_you questions are never scored, so they never show.
PERSONA_LABELS = {"newcomer": "Newcomer (new to the category)", "shopper": "Shopper (comparing options)", "expert": "Expert"}


def compute(conn, cfg, days=30, today=None, with_picks=False):
    """Every number on the report for the last `days` days, from the stored answers -> one dict, grouped by report
    section. The report, the digest and the alerts all read this dict. `with_picks` adds the packages the answers install
    or import, under "picks". Only the report shows them, and finding them reads the whole text of every answer, about
    as much work as all the rest, so only the report asks."""
    today = today or datetime.date.today()
    everything = window(conn, days, today)
    scored_ = scored(everything, cfg)
    others = untracked(everything, cfg)
    also = defaultdict(Counter)                      # per question and country, the untracked names its answers list
    for a in everything:
        if others and a.get("text"):
            also[(a["prompt"], a["country"])].update({u["name"] for u in others} & score.names_in_lists(a["text"]))
    prev = scored(window(conn, days, today, offset=days), cfg)
    me = _brand_stats(scored_, cfg.brand)
    before = _brand_stats(prev, cfg.brand) if prev else None
    board = share_of_voice(sorted((_brand_stats(scored_, b) for b in cfg.brands), key=lambda s: (-s["visibility"], s["brand"])))

    by_engine = defaultdict(list)
    by_topic = defaultdict(list)
    by_prompt = defaultdict(list)                    # keyed (question, country): the same words asked in two countries are two questions
    by_country = defaultdict(list)
    by_day = defaultdict(list)
    for a in scored_:
        by_engine[a["engine"]].append(a)
        by_topic[a["topic"]].append(a)
        by_prompt[(a["prompt"], a["country"])].append(a)
        by_country[a["country"]].append(a)
        by_day[a["day"]].append(a)

    engines = [dict(_brand_stats(v, cfg.brand), engine=k, surface=asked_through(k), pasted=_pasted(v), **_searched(v)) for k, v in sorted(by_engine.items())]
    by_lane = defaultdict(list)                      # how each answer was asked: the app a buyer uses, the maker's API, a coding agent here
    for a in scored_:
        by_lane[asked_through(a["engine"])].append(a)
    lanes = [dict(_brand_stats(by_lane[k], cfg.brand), lane=k, engines=len({a["engine"] for a in by_lane[k]})) for k in SURFACES if by_lane.get(k)]
    meta = {(p["text"], p["country"]): p for p in cfg.prompts}
    tongue = lambda key: (meta.get(key) or {}).get("language") or cfg.language.lower()
    countries = [dict(_brand_stats(v, cfg.brand), country=k, languages=sorted({tongue((a["prompt"], k)) for a in v}),
                      questions=len({a["prompt"] for a in v})) for k, v in sorted(by_country.items())]
    segments = {}
    for key in ("intent", "audience", "persona"):
        groups = defaultdict(list)
        for a in scored_:
            label = a["persona"] if key == "persona" else (meta.get((a["prompt"], a["country"])) or {}).get(key)    # persona is stored with each answer
            if label:
                groups[label].append(a)
        names = {"intent": config.INTENTS, "persona": PERSONA_LABELS}.get(key, {})
        first = [k for k in PERSONA_LABELS if k in groups] if key == "persona" else []          # newcomer, shopper, expert, in that order
        segments[key] = [dict(_brand_stats(groups[k], cfg.brand), label=names.get(k, k)) for k in first + sorted(k for k in groups if k not in first)]
    topics = []
    cmap = competitor_map(by_topic, scored_, cfg, others)
    for t, v in sorted(by_topic.items()):
        ranks = sorted((_brand_stats(v, b) for b in cfg.brands), key=lambda s: (-s["visibility"], s["brand"]))
        mine = next(i for i, s in enumerate(ranks) if s["own"])
        row = {"topic": t, "answers": len(v), "visibility": ranks[mine]["visibility"], "rank": mine + 1,
               "leader": ranks[0]["brand"], "leader_visibility": ranks[0]["visibility"], "other": None}
        if not cfg.competitors and cmap:            # you track no competitors: a rank of 1 of 1 says nothing, so name who else is named
            best = max((r for r in cmap["rows"] if not r["tracked"]), key=lambda r: (r["share"].get(t, 0), r["all"]), default=None)
            if best and best["share"].get(t):
                row["other"] = {"brand": best["brand"], "visibility": best["share"][t]}
        topics.append(row)
    prompts = []
    for (p, country), v in by_prompt.items():
        ranks = sorted((_brand_stats(v, b) for b in cfg.brands), key=lambda s: (-s["visibility"], s["brand"]))
        mine = next(s for s in ranks if s["own"])
        prompts.append({"prompt": p, "country": country, "language": tongue((p, country)), "topic": v[0]["topic"], "persona": v[0]["persona"],
                        "answers": len(v), "visibility": mine["visibility"], "citation": mine["citation"],
                        "winner": ranks[0]["brand"] if ranks[0]["visibility"] > 0 else None,
                        "winner_visibility": ranks[0]["visibility"],
                        "named": [{"brand": r["brand"], "visibility": r["visibility"], "own": r["own"]} for r in ranks if r["named"]],
                        "also": [n for n, _ in sorted(also[(p, country)].items(), key=lambda kv: (-kv[1], kv[0]))[:3]]})
    prompts.sort(key=lambda r: (r["visibility"], -r["answers"], r["prompt"], r["country"]))
    misses = closest_misses(prompts, cfg.brand.name)

    top = [s["brand"] for s in board if not s["own"]][:3]
    trend, mood = [], []
    for day in sorted(by_day):
        v = by_day[day]
        row, tone_row = {"day": day}, {"day": day}
        for name in [cfg.brand.name] + top:
            s = _brand_stats(v, next(b for b in cfg.brands if b.name == name))
            row[name] = s["visibility"]
            if s["positive"] is not None:        # a brand with no graded mention that day has no point on the mood line
                tone_row[name] = s["positive"]
        trend.append(row)
        mood.append(tone_row)
    mood = [r for r in mood if len(r) > 1]

    doms, kinds, pages, own_pages = Counter(), Counter(), Counter(), Counter()
    engine_kinds = defaultdict(Counter)              # where each engine gets its answers: its citations by kind of site
    beside = defaultdict(Counter)                    # per cited page, the tracked brands named by the answers that cite it
    for a in scored_:
        seen = set()
        for u in a["urls"]:
            d = score.domain(u)
            k = score.kind_of(u, cfg)
            pages[u] += 1
            if k == "own":
                own_pages[u] += 1
            if d not in seen:
                seen.add(d)
                doms[d] += 1
                kinds[k] += 1
                engine_kinds[a["engine"]][k] += 1
        for u in set(a["urls"]):
            beside[u].update(a["brands"])
    total_kinds = sum(kinds.values()) or 1
    sources = {"kinds": [{"kind": k, "label": score.KIND_LABEL[k], "share": n / total_kinds, "answers": n} for k, n in kinds.most_common()],
               "domains": [{"domain": d, "answers": n, "kind": score.kind_of(d, cfg)} for d, n in doms.most_common(25)],
               "pages": [{"url": u, "answers": n, "kind": score.kind_of(u, cfg), "names": dict(beside[u].most_common())} for u, n in pages.most_common(25)],
               "own_pages": [{"url": u, "answers": n} for u, n in own_pages.most_common(25)]}
    for s in engines:
        total = sum(engine_kinds[s["engine"]].values())
        s["sources"] = [{"kind": k, "label": score.KIND_LABEL[k], "share": n / total, "answers": n} for k, n in engine_kinds[s["engine"]].most_common()]

    graded = [a for a in everything if a.get("grade") and cfg.brand.name in (a.get("brands") or [])
              and ("tone" in a["grade"] or "wrong_fact" in a["grade"] or "wrong_product" in a["grade"])]
    flags = [{"day": a["day"], "engine": a["engine"], "prompt": a["prompt"], "id": a["id"],
              "wrong_fact": a["grade"].get("wrong_fact"), "wrong_product": a["grade"].get("wrong_product"),
              "lines": wrong_lines(a["grade"])[:3], "says": said_about(a.get("text"), (wrong_lines(a["grade"]) or [""])[0])}
             for a in graded if contradicts(a["grade"])]
    unsure = [{"day": a["day"], "engine": a["engine"], "prompt": a["prompt"], "id": a["id"], "p": unsure_fact(a["grade"])}
              for a in graded if unsure_fact(a["grade"]) is not None]
    tone = Counter(a["grade"].get("tone") for a in graded)

    repeats = defaultdict(list)                      # the same question asked more than once in one scan
    for a in scored_:
        repeats[(a["day"], a["prompt"], a["engine"])].append(cfg.brand.name in a["brands"])
    twice = [v for v in repeats.values() if len(v) > 1]
    last_day = max(by_day) if by_day else None
    latest = defaultdict(list)
    for a in by_day.get(last_day, []):
        text, cut = _clip(a["text"] or "")
        latest[a["prompt"]].append({"engine": a["engine"], "country": a["country"], "brands": a["brands"], "text": text, "cut": cut,
                                    "urls": a["urls"][:10], "queries": a.get("queries") or []})

    m = {"brand": cfg.brand.name, "days": days, "from": _since(days, today)[0], "to": today.isoformat(),
         "answers": len(scored_), "engines_n": len(by_engine), "prompts_n": len(by_prompt),
         "roster": [{"name": b.name, "aliases": list(b.aliases), "own": b.own} for b in cfg.brands],
         "health": health(conn), "changes": changes(conn, cfg), "untracked": others,
         "confused": sum(1 for a in everything if (a.get("grade") or {}).get("confused_with")),
         "me": me, "before": before, "board": board, "engines": engines, "lanes": lanes, "countries": countries, "segments": segments, "topics": topics, "prompts": prompts,
         "trend": trend, "trend_names": [cfg.brand.name] + top, "tone_trend": mood, "misses": misses, "sources": sources, "searches": searches(scored_),
         "stability": {"groups": len(twice), "agree": sum(1 for v in twice if len(set(v)) == 1) / len(twice)} if twice else None,
         "latest": {"day": last_day, "answers": dict(latest)},
         "last_scan": last_scan(conn),
         "accuracy": {"graded": len(graded), "flags": flags, "unsure": unsure, "tone": dict(tone)},
         "map": cmap, "jev": jev(everything), "rivals_n": len(cfg.competitors), "coverage": coverage(cfg, by_prompt, by_engine, tongue),
         "niche": niche_split(cfg, scored_),
         "cost": sum(a["cost"] or 0 for a in everything),
         "profile": profile(scored_, cfg)}
    from . import demand, proof, traffic, webmaster  # imported here: they read optional tables
    m["demand"] = demand.stored(conn)
    m["proof"] = proof.compute(conn, cfg, today)
    m["grid"] = grid(scored_, cfg)
    m["openings"] = openings(m, cfg)
    m["currency"] = cfg.currency
    m["rival_domains"] = {c.name: c.domain for c in cfg.competitors}
    m["goal_value"] = cfg.goal_value
    swept = config.get_meta(conn, "pages_read")          # what `audit --all` found, in the report only for the site it read
    if swept and swept.get("site") == cfg.brand.domain:
        m["swept"] = swept
    if with_picks:
        from . import picks                              # here, because picks reads metrics
        found = picks.board(cfg, everything, days)
        if found["coding_agents"]["packages"] or found["others"]["packages"]:
            # Has a coding agent answered in this project at all? Counted over every stored answer, before the period and
            # the questions narrow them, so the report can tell "never asked" from "asked, and nothing counted here".
            agents = sum(r["n"] for r in config.rows(conn, "select engine, count(*) n from answers where answered = 1 group by engine")
                         if asked_through(r["engine"]) == "agent")
            m["picks"] = {**found, "agent_answers_stored": agents}
    seen = config.get_meta(conn, "watch")                # `marmalade watch`, when it has run on this site
    if seen and seen.get("site") == cfg.brand.domain and seen.get("day"):
        change = config.get_meta(conn, "watch_change")
        m["watch"] = {"day": seen["day"], "checks": len(seen.get("checks") or {}), "unreadable": bool(seen.get("unreadable")),
                      "change": change if change and change.get("site") == seen["site"] else None}
    m["traffic"] = traffic.summary(conn, days, today)
    m["webmaster"] = webmaster.summary(conn, cfg, days, today if isinstance(today, datetime.date) else None)
    m["alerts"] = alerts(m)
    m["alert_items"] = [{"code": alert_code(a), "text": a} for a in m["alerts"]]
    return m


def closest_misses(prompts, me, gap=0.25, limit=20):
    """The questions nearly won, from the per-question rows: the engines cite your site but none names you, or a
    rival is named only a little more often than you (within `gap`). Cited-not-named first, then the smallest gap.
    -> [{"prompt", "country", "topic", "answers", "visibility", "citation", "winner", "winner_visibility", "reason"}]"""
    out = []
    for r in prompts:
        if r["citation"] > 0 and r["visibility"] == 0:
            out.append(dict(r, reason="cited"))
        elif r["winner"] and r["winner"] != me and r["visibility"] > 0 and r["winner_visibility"] - r["visibility"] <= gap:
            out.append(dict(r, reason="close"))
    out.sort(key=lambda r: (r["reason"] != "cited", -r["citation"] if r["reason"] == "cited" else r["winner_visibility"] - r["visibility"], r["prompt"], r["country"]))
    keep = ("prompt", "country", "topic", "answers", "visibility", "citation", "winner", "winner_visibility", "reason")
    return [{k: r[k] for k in keep} for r in out[:limit]]


def coverage(cfg, by_prompt, by_engine, tongue=None):
    """How much of the project the answers cover: questions asked of those there are to score, engines used of
    those set up, and the markets they were asked in. `country` and `language` are the project's; `markets` lists every
    (country, language) the answered questions were asked in, the project's first."""
    scorable = [p for p in cfg.prompts if not p.get("paused") and score.why_left_out(p["text"], p["persona"], cfg) is None]
    tongue = tongue or (lambda key: cfg.language.lower())
    pairs = sorted({(key[1], tongue(key)) for key in by_prompt}, key=lambda m: (m != (cfg.country.upper(), cfg.language.lower()), m))
    return {"asked": len(by_prompt), "questions": len(scorable), "engines": len(by_engine), "engines_set": len(cfg.engines),
            "country": cfg.country, "language": cfg.language, "repeats": cfg.repeats,
            "markets": [{"country": c, "language": l_} for c, l_ in pairs] or [{"country": cfg.country.upper(), "language": cfg.language.lower()}]}


def niche_split(cfg, answers):
    """Visibility on the questions that name your niche and on the rest -> dict, or None without a niche."""
    terms, found = niche_terms(cfg)
    if not terms or not answers:
        return None
    inside = [a for a in answers if names_niche(a["prompt"], terms)]
    outside = [a for a in answers if not names_niche(a["prompt"], terms)]
    side = lambda rows: dict(_brand_stats(rows, cfg.brand), questions=len({a["prompt"] for a in rows})) if rows else None
    return {"terms": terms, "detected": found, "in": side(inside), "out": side(outside)}


def _yes(v):
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return v >= engines_.FACT_MIN
    return v in (True, "true", "yes")


def _unsure(v):
    """Is this one of Jev's scores it was unsure about: inside the band, so neither a clear yes nor a clear no?"""
    return isinstance(v, (int, float)) and not isinstance(v, bool) and engines_.UNSURE[0] < v < engines_.UNSURE[1]


def wrong_lines(grade):
    """The lines of facts.md an answer contradicts, by Jev's question about each line -> [line], the surest first."""
    return [w["line"] for w in (grade or {}).get("wrong_lines") or [] if isinstance(w, dict) and _yes(w.get("p")) and w.get("line")]


def contradicts(grade):
    """Does an answer get something about you wrong: a fact, a line of facts.md, or the product itself?"""
    return bool(grade) and (_yes(grade.get("wrong_fact")) or _yes(grade.get("wrong_product")) or bool(wrong_lines(grade)))


def unsure_fact(grade):
    """An answer that is not flagged, but where Jev was unsure whether it contradicts facts.md -> the score, or None."""
    if not grade or contradicts(grade):
        return None
    scores = [grade.get("wrong_fact"), grade.get("wrong_product")] + [w.get("p") for w in grade.get("wrong_lines") or [] if isinstance(w, dict)]
    inside = [v for v in scores if _unsure(v)]
    return max(inside) if inside else None


_WORD = re.compile(r"[^\W\d_]{4,}", re.UNICODE)


def said_about(text, line):
    """The sentence of an answer closest to a line of facts.md, by the words they share -> the sentence, or "" when
    none shares at least two. Jev says that a line is contradicted, never where, so this is a pointer, not a finding."""
    want = {w.lower() for w in _WORD.findall(line or "")}
    best, most = "", 1
    for s in re.split(r"(?<=[.!?。！？])\s+|\n+", text or ""):
        shared = len(want & {w.lower() for w in _WORD.findall(s)})
        if shared > most:
            best, most = s.strip(" -*#>\t"), shared
    return best[:240]


def searches(answers, top=25):
    """The web searches ChatGPT ran before answering: the phrases worth having a page for."""
    count, where = Counter(), defaultdict(set)
    for a in answers:
        for q in a.get("queries") or []:
            k = q.lower()
            count[k] += 1
            where[k].add(a["prompt"])
    ranked = sorted(count.items(), key=lambda kv: (-kv[1], kv[0]))[:top]
    return [{"query": q, "answers": n, "prompts": sorted(where[q])[:3]} for q, n in ranked]


def last_scan(conn):
    """The most recent scan day: how many questions were asked, how many answered, and what it cost."""
    r = conn.execute("select day, count(*), sum(answered), sum(cost) from answers where day = (select max(day) from answers)").fetchone()
    return {"day": r[0], "asked": r[1], "answers": r[2] or 0, "cost": r[3] or 0.0} if r and r[0] else None


def health(conn):
    """The latest scan, per engine: how many questions it answered and how many failed."""
    last = conn.execute("select max(day) from answers").fetchone()[0]
    out = []
    for r in config.rows(conn, "select engine, sum(answered) as answered, count(*) as asked from answers where day = ? group by engine order by engine", (last,)) if last else []:
        failed = r["asked"] - (r["answered"] or 0)
        why = Counter((x["grade"] or {}).get("error", "unknown") for x in config.rows(conn, "select grade from answers where day = ? and engine = ? and answered = 0", (last, r["engine"])))
        out.append({"engine": r["engine"], "day": last, "asked": r["asked"], "failed": failed, "degraded": r["asked"] > 0 and failed / r["asked"] >= 0.5,
                    "reasons": dict(why.most_common(3))})
    return out


def _by_question(rows, me):
    """One verdict per (question, country, engine) for a scan day. With repeats, named means named in at least half."""
    groups = defaultdict(list)
    for a in rows:
        groups[(a["prompt"], a["country"], a["engine"])].append(a)
    return {k: {"named": sum(me in a["brands"] for a in v) * 2 >= len(v), "urls": [u for a in v for u in a["urls"]]} for k, v in groups.items()}


def changes(conn, cfg):
    """What moved between the last two scans: answers gained and lost, pages cited for the first time (yours, third
    parties cited twice or more, and competitors' pages), and your pages that half or more of the answers citing
    them last time no longer cite ("fading_pages")."""
    days = [r[0] for r in conn.execute("select distinct day from answers where answered = 1 order by day desc limit 2")]
    if len(days) < 2:
        return None
    now, was = days
    get = lambda d: _by_question(scored(config.rows(conn, "select * from answers where answered = 1 and day = ?", (d,)), cfg), cfg.brand.name)
    new, old = get(now), get(was)
    both = [k for k in new if k in old]
    gained = sorted(k for k in both if new[k]["named"] and not old[k]["named"])
    lost = sorted(k for k in both if not new[k]["named"] and old[k]["named"])
    vis = lambda rows: (sum(rows[k]["named"] for k in both) / len(both)) if both else None    # over what both scans asked: a partial scan is not a fall
    seen = {u for r in config.rows(conn, "select urls from answers where answered = 1 and day < ?", (now,)) for u in r["urls"]}
    fresh = {}
    for a in new.values():
        for u in set(a["urls"]):
            if u not in seen:
                fresh[u] = fresh.get(u, 0) + 1
    kind = {u: score.kind_of(u, cfg) for u in fresh}
    own = sorted((u for u in fresh if kind[u] == "own"), key=lambda u: (-fresh[u], u))
    other = sorted((u for u in fresh if kind[u] not in ("own", "competitor") and fresh[u] >= 2), key=lambda u: (-fresh[u], u))[:5]
    rival = sorted((u for u in fresh if kind[u] == "competitor"), key=lambda u: (-fresh[u], u))[:5]
    owner = lambda u: next((b.name for b in cfg.competitors if b.domain and score.on_site(u, b.domain)), None)
    cited = lambda byq: Counter(u for k in both for u in byq[k]["urls"] if score.kind_of(u, cfg) == "own")    # answers citing each of your pages, over what both scans asked
    now_own, was_own = cited(new), cited(old)
    fading = sorted(({"url": u, "before": n, "now": now_own.get(u, 0)} for u, n in was_own.items() if n >= 2 and now_own.get(u, 0) * 2 <= n),
                    key=lambda r: (r["now"] - r["before"], r["url"]))[:5]
    v1, v0 = vis(new), vis(old)
    noise = math.hypot(margin(v1, len(both)) or 0, margin(v0, len(both)) or 0) if both else None
    return {"day": now, "previous": was, "visibility": v1, "visibility_before": v0, "noise": noise,
            "gained": [{"prompt": p, "country": c, "engine": e} for p, c, e in gained], "lost": [{"prompt": p, "country": c, "engine": e} for p, c, e in lost],
            "new_own_pages": own[:10], "new_sources": [{"url": u, "answers": fresh[u]} for u in other],
            "new_rival_pages": [{"url": u, "brand": owner(u), "answers": fresh[u]} for u in rival], "fading_pages": fading}


def competitor_map(by_topic, scored_, cfg, others, rivals=8, extra=5):
    """Who the answers name in each topic: you, the tracked brands they name most, and the names they list that
    you do not track yet. -> {"topics", "answers": {topic: n}, "rows": [{"brand", "own", "tracked", "share": {topic: v}, "all"}]}"""
    topics = sorted(by_topic)
    if not scored_ or not topics:
        return None
    def row(name, own, tracked, hit):
        return {"brand": name, "own": own, "tracked": tracked, "all": sum(1 for a in scored_ if hit(a)) / len(scored_),
                "share": {t: sum(1 for a in v if hit(a)) / len(v) for t, v in by_topic.items()}}
    rows = [row(b.name, b.own, True, lambda a, n=b.name: n in a["brands"]) for b in cfg.brands]
    rows = sorted((r for r in rows if r["all"] > 0 or r["own"]), key=lambda r: (-r["all"], r["brand"]))
    keep = [r for r in rows if not r["own"]][:rivals]
    rows = [r for r in rows if r["own"] or r in keep]
    for u in others[:extra]:
        pat = score._pattern(u["name"])
        r = row(u["name"], False, False, lambda a, p=pat: bool(p.search(a.get("text") or "")))
        if r["all"] > 0:
            rows.append(r)
    return {"topics": topics, "answers": {t: len(v) for t, v in by_topic.items()}, "rows": rows}


def jev(answers):
    """Which answers Jev graded, and with which model -> {"graded", "model", "namesakes": {brand: answers},
    "unsure": {brand: answers}}. A namesake scored a clear no. Unsure is a name whose score fell inside the band: it
    is not counted either, and the report says how many there were so they can be read."""
    models, namesakes, unsure = Counter(), Counter(), Counter()
    for a in answers:
        g = a.get("grade") or {}
        if g.get("model") or g.get("tones") or "mention" in g or "others" in g:
            models[g.get("model") or "typesafe/jev-1.13"] += 1       # grades from before the model was stored were Jev 1.13
        for b, p in (g.get("mention") or {}).items():
            if _unsure(p):
                unsure[b] += 1
            elif isinstance(p, (int, float)) and p < engines_.MENTION_MIN:
                namesakes[b] += 1
    return {"graded": sum(models.values()), "model": models.most_common(1)[0][0] if models else None, "namesakes": dict(namesakes), "unsure": dict(unsure)}


def untracked(answers, cfg, min_answers=None):
    """Names the engines keep listing that you do not track: likely competitors. A name counts once 3 answers from
    2 engines list it (in bold, as a list item or in a series of names). With under 100 answers, 2 answers from any
    engine are enough, so the first scan already shows who gets named.
    `answers` is every answer that names it anywhere, counted the way it will be once you track it.
    `site` is the site those answers cite for it, when there is one."""
    rows = [a for a in answers if a.get("text")]
    small = len(rows) < 100
    min_answers, min_engines = min_answers or (2 if small else 3), 1 if small else 2
    kinds = lambda a: (a.get("grade") or {}).get("others") or {}
    # the category's own words, as the buyer's questions put them ("ai visibility tracker"): a phrase of two words or more
    # that a question contains is the category, not a brand. Questions written to name a brand are left out of this.
    asked = [p["text"].lower() for p in cfg.prompts if p.get("text") and p.get("persona") not in config.UNSCORED]
    listed, where = Counter(), defaultdict(set)
    for a in rows:
        for name in score.untracked_in(a["text"], cfg.brands):
            if " " in name.strip() and any(name.lower() in q for q in asked):
                continue
            if kinds(a).get(name, "rival") == "rival":              # Jev said it is a tool used alongside, or not a product: skip it
                listed[name] += 1
                where[name].add(a["engine"])
    found = []
    for name, n in listed.items():
        if n < min_answers or len(where[name]) < min_engines:
            continue
        pat = score._pattern(name)
        hits = [a for a in rows if kinds(a).get(name, "rival") == "rival" and pat.search(a["text"])]
        found.append({"name": name, "answers": len(hits), "listed": n, "engines": len({a["engine"] for a in hits}),
                      "site": score.site_of(name, [u for a in hits for u in a.get("urls") or []])})
    words = lambda u: u["name"].lower().split()

    def shadowed(u):                            # "RANGR" counted inside every "RANGR Data": one name, listed once
        for v in found:
            a, b = words(u), words(v)
            if v is not u and ((len(a) < len(b) and b[:len(a)] == a and v["answers"] >= u["answers"])
                               or (len(a) > len(b) and a[:len(b)] == b and v["answers"] > u["answers"])):
                return True
        return False
    found = [u for u in found if not shadowed(u)]
    return sorted(found, key=lambda u: (-u["answers"], u["name"]))[:15]      # ties in name order, so the list is stable


ALERT_CODES = (("Lost ", "question_lost"), ("Visibility fell", "visibility_fell"), ("Favourable mentions fell", "tone_fell"),
               ("contradicts facts.md", "wrong_fact"), ("failed on", "engine_failing"))


def alert_code(text):
    """A stable code for one alert sentence, for agents and scripts: question_lost, visibility_fell, tone_fell,
    wrong_fact or engine_failing. The sentence can change; the code does not."""
    for key, code in ALERT_CODES:
        if text.startswith(key) or key in text:
            return code
    return "other"


def alerts(m):
    """The few things worth interrupting someone for after a scan, as the "Needs a look" list. Five things raise one:
    a question lost on 3 or more engines since the previous scan, visibility down by more than 5 points and more
    than the normal swing between scans, favourable mentions down by more than 10 points against the period before
    (and more than the swing, with 5 or more graded mentions on each side), answers that contradict facts.md, and
    an engine that failed on half or more of its questions."""
    out, c = [], m["changes"]
    if c:
        for prompt, n in sorted(Counter(x["prompt"] for x in c["lost"]).items(), key=lambda kv: (-kv[1], kv[0])):
            if n >= 3:
                out.append(f'Lost "{prompt}" on {n} engines since {date_text(c["previous"])}.')
        if c["visibility"] is not None and c["visibility_before"] is not None and c["visibility_before"] - c["visibility"] > max(0.05, c["noise"] or 0):
            out.append(f"Visibility fell from {c['visibility_before'] * 100:.0f}% to {c['visibility'] * 100:.0f}% between the last two scans, more than the normal swing between scans.")
    me, before = m["me"], m.get("before")
    if before and me.get("positive") is not None and before.get("positive") is not None and min(me["toned"], before["toned"]) >= 5:
        swing = math.hypot(margin(me["positive"], me["toned"]) or 0, margin(before["positive"], before["toned"]) or 0)
        if before["positive"] - me["positive"] > max(0.1, swing):
            out.append(f"Favourable mentions fell from {before['positive'] * 100:.0f}% to {me['positive'] * 100:.0f}% of graded mentions against the period before, more than the normal swing.")
    last = c["day"] if c else m["to"]
    wrong = [f for f in m["accuracy"]["flags"] if f["day"] == last]
    if wrong:
        out.append(f"{len(wrong)} answer{'s' if len(wrong) != 1 else ''} in the latest scan {'say' if len(wrong) != 1 else 'says'} something about {m['brand']} that contradicts facts.md.")
    for h in m["health"]:
        if h["degraded"] and set(h["reasons"]) != {QUIET}:
            out.append(f"{ENGINES.get(h['engine'], {}).get('label', h['engine'])} failed on {h['failed']} of {h['asked']} questions in the latest scan.")
    return out


def digest(m):
    """A short plain-text read-out of the latest scan, for Slack or email."""
    c, me = m["changes"], m["me"]
    lines = [f"{m['brand']} on the AI shortlist, {date_text(m['to'])}: named in {me['visibility'] * 100:.0f}% and cited in {me['citation'] * 100:.0f}% of {m['answers']} answers over {m['days']} days."]
    lines += ["ALERT: " + a for a in m.get("alerts") or []]
    if c:
        if c["visibility"] is not None and c["visibility_before"] is not None:
            quiet = c.get("noise") is not None and abs(c["visibility"] - c["visibility_before"]) <= c["noise"]
            lines.append(f"Latest scan ({date_text(c['day'])}): {c['visibility'] * 100:.0f}% vs {c['visibility_before'] * 100:.0f}% on {date_text(c['previous'])}" + (", within the normal swing between scans." if quiet else "."))
        for label, key in (("Now naming you", "gained"), ("No longer naming you", "lost")):
            if c[key]:
                lines.append(f"{label} ({len(c[key])}): " + "; ".join(f"{x['prompt']} ({x['engine']})" for x in c[key][:5]) + (" ..." if len(c[key]) > 5 else ""))
        if c["new_own_pages"]:
            lines.append("First-time citations of your pages: " + ", ".join(c["new_own_pages"][:5]))
        if c.get("fading_pages"):
            lines.append("Your pages cited by fewer answers than in the previous scan: " + ", ".join(f"{f['url']} (was {f['before']}, now {f['now']})" for f in c["fading_pages"][:3]))
        if c.get("new_rival_pages"):
            lines.append("Competitor pages cited for the first time: " + ", ".join(f"{r['url']} ({r['brand']})" if r.get("brand") else r["url"] for r in c["new_rival_pages"][:3]))
    bad = [h for h in m["health"] if h["degraded"]]
    if bad:
        lines.append("Engines that mostly failed in the latest scan: " + ", ".join(h["engine"] for h in bad))
    if m["untracked"]:
        lines.append("Named but not tracked: " + ", ".join(u["name"] for u in m["untracked"][:5]))
    return "\n".join(lines)
