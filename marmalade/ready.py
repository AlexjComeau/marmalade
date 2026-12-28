"""The AI-readiness score: every check of the site audit with its group, its weight and its fix, and one number out of 100.

`research.audit_site` runs the checks it always has (robots.txt, the CDN, llms.txt, the sitemap, text without JavaScript,
structured data, thin pages, docs as Markdown). `more` adds the rest from what that audit already read, plus a few requests:
limits on quoting, pages kept out of the index, robots.txt signals against AI answers, who the site says it is, a description,
llms-full.txt, Markdown twins, and a sitemap that is named in robots.txt and dated.

The score is the weight of the checks that pass over the weight of the checks that could be judged, times 100. A check that
could not be judged counts for neither side. Two facts cap it, because nothing else helps until they are fixed: a site that
turns the answer bots away scores at most 30, and a home page with almost no text before JavaScript runs scores at most 50.
Blocking the bots that only collect training data is a choice and costs nothing.
"""
import re
import shlex

from . import research

GROUPS = (("access", "Can AI bots get in?"), ("content", "Is the text there without JavaScript?"),
          ("identity", "Does the site say who you are?"), ("agents", "Can agents read it as plain text?"),
          ("discovery", "Can your pages be found?"))

# key -> group, label, weight, and the command that drafts the fix ({site} is filled in) or None when the fix is a setting
CHECKS = {
    "robots":        ("access", "robots.txt", 95, "marmalade robots {site}"),
    "bots":          ("access", "CDN or firewall", 90, None),
    "signals":       ("access", "signals against AI answers", 60, None),
    "snippets":      ("access", "limits on quoting", 60, None),
    "indexable":     ("access", "pages kept out of the index", 50, None),
    "renders":       ("content", "text without JavaScript", 85, None),
    "thin":          ("content", "pages with their own text", 40, None),
    "pricing":       ("content", "prices without JavaScript", 60, None),
    "schema":        ("identity", "structured data", 18, "marmalade identity {site}"),
    "identity":      ("identity", "names who runs the site", 20, "marmalade identity {site}"),
    "profiles":      ("identity", "links to your other profiles", 12, "marmalade identity {site}"),
    "one_name":      ("identity", "one name everywhere", 15, "marmalade identity {site}"),
    "description":   ("identity", "a description", 12, "marmalade identity {site}"),
    "llms_txt":      ("agents", "llms.txt", 22, "marmalade llms-txt {site}"),
    "llms_full":     ("agents", "llms-full.txt", 10, "marmalade twins {site} --full"),
    "twins":         ("agents", "Markdown twins", 14, "marmalade twins {site}"),
    "agent_docs":    ("agents", "docs for coding agents", 15, "marmalade twins {site}"),
    "sitemap":       ("discovery", "sitemap", 20, None),
    "sitemap_named": ("discovery", "sitemap named in robots.txt", 6, "marmalade robots {site}"),
    "lastmod":       ("discovery", "dates in the sitemap", 8, None),
}
LABELS = {k: v[1] for k, v in CHECKS.items()}
# A failed check here holds the score to this much, whatever else passes. The last two only when it is the home page
# that is marked: one inner page kept out of the index or out of quotes is a small thing, the home page is not.
CAPS = (("robots", 30), ("bots", 30), ("renders", 50), ("signals", 40))
HOME = "the home page"
HOME_CAPS = (("indexable", 30, "noindex on " + HOME), ("snippets", 40, HOME))
# what to do about a failed check that has no entry in research.TECH
TITLES = {"profiles": "Link your other profiles", "one_name": "Use one name everywhere", "description": "Add a description",
          "llms_full": "Write llms-full.txt", "sitemap_named": "Name the sitemap in robots.txt",
          "lastmod": "Date the entries in your sitemap"}
SAMPLE = 3                  # pages read besides the home page for the quoting and index checks
_SIGNAL = re.compile(r"(?i)\s*content-signal\s*:\s*(.+?)\s*(?:#.*)?$")     # held to one line at a time
_QUOTE = re.compile(r"(?i)\bnosnippet\b|\bmax-snippet\s*:\s*0\b")


def typed(site):
    """A site as it must be typed in a command: a site in a folder keeps the slash at its end (pages.example/tracker/),
    which is what tells a folder from a pasted page address."""
    return site + "/" if "/" in site.strip("/") and not site.endswith("/") else site


def title(key):
    """What to do about a failed check, in a few words, or ""."""
    return research.TECH[key][0] if key in research.TECH else TITLES.get(key, "")


def fix(key, site):
    """The command that drafts the fix for a failed check, or "" when the fix is a setting only the owner can change.
    It is made to be pasted into a shell, so a site that holds anything a shell would act on is quoted."""
    command = CHECKS.get(key, (None, None, 0, None))[3]
    return command.format(site=shlex.quote(typed(site))) if command else ""


def score(results):
    """{key: (ok, detail)} -> {"score", "passed", "failed", "skipped", "checks", "capped_by", "held"}, or None when no
    check could be judged. `held` is every fault that holds the score under what the checks earned, [limit, key], lowest
    limit first: `capped_by` is one of those with the lowest limit, and the rest would hold it next."""
    judged = {k: bool(ok) for k, (ok, _) in results.items() if ok is not None and k in CHECKS}     # a stored result is 0 or 1
    if not judged:
        return None
    weight = lambda keys: sum(CHECKS[k][2] for k in keys)
    passed = [k for k, ok in judged.items() if ok]
    value = round(100 * weight(passed) / weight(judged))
    caps = [(limit, k) for k, limit in CAPS if judged.get(k) is False]
    caps += [(limit, k) for k, limit, start in HOME_CAPS if judged.get(k) is False and results[k][1].startswith(start)]
    cap = min(caps, default=None)
    capped = cap is not None and value > cap[0]
    return {"score": cap[0] if capped else value, "passed": len(passed), "failed": len(judged) - len(passed),
            "skipped": sum(1 for k, (ok, _) in results.items() if ok is None and k in CHECKS), "checks": len(judged),
            "capped_by": cap[1] if capped else None, "held": [[limit, k] for limit, k in sorted(caps, key=lambda c: c[0]) if value > limit]}


def held_line(s, who="The score"):
    """Why a score is held down, as a sentence with no full stop, or "" when no fault holds it. Faults with the same
    limit are named together, because fixing one of them alone frees nothing."""
    held = (s or {}).get("held")
    if not held:
        return ""
    low = held[0][0]
    first = [f'"{LABELS[k]}"' for limit, k in held if limit == low]
    said = f"{who} is held at {low} until {' and '.join(first)} {'is' if len(first) == 1 else 'are'} fixed"
    for limit in sorted({limit for limit, _ in held if limit > low}):
        names = [f'"{LABELS[k]}"' for at, k in held if at == limit]
        said += f", then at {limit} until {' and '.join(names)} {'is' if len(names) == 1 else 'are'}"
    return said


def groups(results):
    """The results in reading order -> [(group title, [(key, ok, detail)])], failed checks first inside a group."""
    out = []
    for group, title in GROUPS:
        rows = [(k, *results[k]) for k, v in CHECKS.items() if v[0] == group and k in results]
        if rows:
            out.append((title, sorted(rows, key=lambda r: (r[1] is None or bool(r[1]), list(CHECKS).index(r[0])))))
    return out


def _pages(base, urls, home, get, home_at):
    """The home page (at `home_at`: the site's "/", or where that only forwards to) and a spread of up to SAMPLE pages from the sitemap -> {url: (html, headers)}. Headers are only
    known when the real fetch is in use; a stand-in gives none. The home page is asked once more for its headers: they
    say where a redirect ended, and may carry a noindex of their own."""
    home_url = home_at
    rest = [u for u in dict.fromkeys(urls) if u.rstrip("/") not in (base.rstrip("/"), home_at.rstrip("/"))]
    step = max(1, len(rest) // SAMPLE)
    out = {home_url: (home, {})}
    if get is research._get:
        status, page, headers = research._get_page(home_url)
        if status == 200 and page:
            out[home_url] = (page, headers)
    for u in rest[::step][:SAMPLE]:
        if get is research._get:
            status, page, headers = research._get_page(u)
        else:
            (status, page), headers = get(u), {}
        if status == 200 and page:
            out[u] = (page, headers)
    return out


def _signals(robots):
    """robots.txt may carry Content-Signal lines (search, ai-input, ai-train). `ai-input=no` or `search=no` asks AI
    not to use the site in answers; `ai-train=no` is the owner's choice and passes."""
    found = {}
    for line in [m[1] for m in map(_SIGNAL.match, (robots or "").removeprefix("\ufeff").splitlines()) if m]:
        for part in line.split(","):
            name, _, value = part.partition("=")
            if value:
                found[name.strip().lower()] = value.strip().lower()
    against = [f"{k}=no" for k in ("ai-input", "search") if found.get(k) == "no"]
    if against:
        return False, f"robots.txt says Content-Signal {', '.join(against)}, which asks AI not to use your pages in answers"
    if found.get("ai-train") == "no":
        return True, "robots.txt keeps your pages out of training (ai-train=no) and leaves AI answers alone"
    return True, "nothing asks AI to stay out of answers"


def _name(url, pages):
    """A page in a finding: the home page (the first one read) by that name, any other by its address."""
    return HOME if url == next(iter(pages)) else research._short(url)


def _snippets(pages):
    """A page with `nosnippet` or `max-snippet:0` (a robots meta tag or the X-Robots-Tag header) may not be quoted, which
    keeps it out of Google's AI answers."""
    hit = []
    for url, (page, headers) in pages.items():
        metas = " ".join(t.get("content", "") for t in research._tags(page, "meta")
                         if t.get("name", "").strip().lower() in ("robots", "googlebot"))
        if _QUOTE.search(metas) or _QUOTE.search(research._for_readers(headers.get("x-robots-tag", ""))):
            hit.append(_name(url, pages))
    n = len(pages)
    if hit:
        return False, f"{', '.join(hit[:3])} {'carries' if len(hit) == 1 else 'carry'} nosnippet or max-snippet:0, so AI answers may not quote {'it' if len(hit) == 1 else 'them'}"
    return True, f"no limit on quoting in the {n} page{'s' if n != 1 else ''} read"


def _indexable(pages, also=""):
    """A page marked noindex, or whose canonical names another page, is left out of the indexes AI answers draw on.
    `also` is a second address the home page may name as its own: the "/" that forwards to it."""
    hidden, moved = [], []
    for url, (page, headers) in pages.items():
        if research._noindex(page, headers):
            hidden.append(_name(url, pages))
        else:
            landed = headers.get(":url") or url
            canonical = research._canonical_href(landed, page)
            mine = [url, landed] + ([also] if also and url == next(iter(pages)) else [])     # the address asked for is its own too
            if canonical and not any(research._same_page(canonical, a) for a in mine):
                moved.append(_name(url, pages))
    if hidden or moved:
        parts = ([f"noindex on {', '.join(hidden[:3])}"] if hidden else []) + ([f"a canonical that names another page on {', '.join(moved[:3])}"] if moved else [])
        return False, "; ".join(parts)
    n = len(pages)
    return True, f"the {n} page{'s' if n != 1 else ''} read can be indexed"


def _lastmod(sitemap, where=""):
    """A sitemap that dates its entries tells a crawler what changed. -> (ok, detail), or None with no sitemap. `where`
    names the sitemap when it is one of those an index lists."""
    sitemap = research._plain_xml(sitemap or "")               # some plugins wrap every date in CDATA
    entries = len(re.findall(r"<loc>", sitemap))
    if not entries:
        return None
    dates = sorted(re.findall(r"<lastmod>\s*(\d{4}-\d{2}-\d{2})", sitemap))
    of = f" in {where}, the first sitemap of the index that could be read" if where else ""
    if len(dates) * 2 >= entries:
        return True, f"{len(dates)} of {entries} entries carry a date, the newest {dates[-1]}{of}"
    return False, (f"{len(dates)} of {entries} entries carry a date{of}" if dates else f"none of the {entries} entries carries a date" if not where
                   else f"no entry carries a date{of} ({entries} read)")


def more(domain, base, root, home, robots, sitemap, urls, get, home_at, dates=None):
    """The checks beyond the original audit -> {key: (ok, detail)}. `robots` and `sitemap` are the texts the audit read
    ("" when there is none), `home` the page judged as the home page and `home_at` its address. When `sitemap` is an index,
    `dates` is the sitemap it lists whose dates are judged, (address, text), or ("", why) when there is none to judge."""
    from . import identity, twins
    out = {}
    pages = _pages(base, urls, home, get, home_at)
    front = base + "/"
    out["signals"] = _signals(robots)
    out["snippets"] = _snippets(pages)
    out["indexable"] = _indexable(pages, front if home_at != front else "")
    ask = lambda url, **kw: get(home_at if url == front else url, **kw)     # identity reads the home page too
    who = identity.read(domain, get=get if home_at == front else ask, lookups=False)
    if who["reached"]:
        by = {c["key"]: c for c in who["checks"]}
        out["identity"] = (by["structured_data"]["ok"], by["structured_data"]["detail"])
        out["profiles"] = (by["profiles"]["ok"], by["profiles"]["detail"])
        out["one_name"] = (by["one_name"]["ok"], by["one_name"]["detail"])
        out["description"] = (by["description"]["ok"], "found" if by["description"]["ok"] else by["description"]["detail"])
    is_text = lambda status, body: status == 200 and body.strip() and not body.lstrip().startswith("<")
    at, asked = base, [get(base + "/llms-full.txt")]
    if base != root and not is_text(*asked[0]):
        at, asked = root, asked + [get(root + "/llms-full.txt")]
    status, full = asked[-1]
    has_full = bool(is_text(status, full)) and len(full.strip()) > 300
    refused = next(((s, w) for (s, _), w in zip(asked, (base, root) if at == root else (base,)) if s not in (200, 404, 410)), None)
    if has_full or not refused:                 # as for llms.txt: a refusal or an outage says nothing about the file
        out["llms_full"] = (has_full, "found" if has_full else "not found")
    else:
        out["llms_full"] = (None, f"could not check: {research._path(refused[1] + '/llms-full.txt')} answered {refused[0] or 'nothing'}")
    sample = [home_at] + [u for u in pages if u != home_at][:1]
    ok, detail = twins.check([twins.twin_url(u, domain) for u in sample], get=get)
    if ok is not None:
        out["twins"] = (ok, detail if ok else "no Markdown twin answers for " + " or ".join(research._short(u) for u in sample))
    elif detail.startswith("could not check"):
        out["twins"] = (None, detail)
    if sitemap:
        named = bool(research._named_sitemaps(robots))
        out["sitemap_named"] = (named, "robots.txt names the sitemap" if named else "robots.txt does not name the sitemap")
        if dates and not dates[0]:           # an index dates its sitemaps, not the pages: it says nothing about them
            out["lastmod"] = (None, dates[1] or "could not check: none of the sitemaps in the index could be read")
        else:
            dated = _lastmod(dates[1], research._path(dates[0])) if dates else _lastmod(sitemap)
            if dated:
                out["lastmod"] = dated
    return out


COLUMNS = ["site", "score", "capped_by", "passed", "failed", "skipped", *CHECKS]


def row(site, results):
    """One site's audit as a CSV row: the score, the check that caps it (or ""), the counts, and for each check "pass",
    "fix", "skip" or "" (not run)."""
    s = score(results) or {"score": "", "passed": 0, "failed": 0, "skipped": sum(1 for ok, _ in results.values() if ok is None)}
    word = lambda v: "" if v is None else "skip" if v[0] is None else "pass" if v[0] else "fix"
    return {"site": site, "score": s["score"], "capped_by": s.get("capped_by") or "", "passed": s["passed"], "failed": s["failed"],
            "skipped": s["skipped"], **{k: word(results.get(k)) for k in CHECKS}}


def summary(rows):
    """What a batch found, as plain lines: how many sites could be scored, the middle score, and the checks that fail
    most often with the share of judged sites that fail each."""
    scored = sorted(int(r["score"]) for r in rows if str(r["score"]) != "")
    if not scored:
        return f"None of the {len(rows)} sites could be checked."
    lines = [f"{len(scored)} of {len(rows)} site{'s' if len(rows) != 1 else ''} scored; {len(rows) - len(scored)} could not be checked.",
             f"Middle score {scored[len(scored) // 2]} of 100, lowest {scored[0]}, highest {scored[-1]}."]
    fails = []
    for k in CHECKS:
        judged = [r[k] for r in rows if r.get(k) in ("pass", "fix")]
        if judged and judged.count("fix"):
            fails.append((judged.count("fix") / len(judged), judged.count("fix"), len(judged), k))
    if fails:
        lines.append("Failed most often:")
        lines += [f"  {LABELS[k]:<30} {n} of {of} site{'s' if of != 1 else ''} ({share:.0%})" for share, n, of, k in sorted(fails, reverse=True)[:8]]
    return "\n".join(lines)
