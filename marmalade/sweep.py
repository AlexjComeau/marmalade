"""`audit --all`: read every page of a site and name the ones AI bots cannot read or will not use, with the reason.

The site audit judges a handful of pages and gives the score. This reads the rest: the pages the sitemap lists, or the
ones linked from the home page when there is none, and holds each to the audit's own rules. It changes no score.
"""
import csv
import html
import re
import urllib.parse
from array import array
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

from . import ready, report, research, robotstxt, score

DEFAULT_PAGES, MOST_PAGES = 500, 5000
AT_ONCE = 4                     # requests to the site at any moment
FEW_WORDS = 50                  # fewer words than this before JavaScript runs and there is nothing to read
PAGE_LIMIT = 2_000_000          # characters read of each page
SITEMAP_LIMIT = 12_000_000      # and of each sitemap: a full one runs to several megabytes
SITEMAPS = 200                  # sitemaps read out of one index
MOST_LISTED = 100_000           # addresses counted before the count stops
MENU_PAGES = 5                  # on a large set, a line of text is the site's menu or footer when this many pages show it
GIVE_UP = 40                    # pages in a row with no answer, or "too many requests", before the run stops
ANSWERING = [b for b in research.AI_BOTS if b not in research.TRAINING_BOTS]

# kind -> the CSV column, the heading in the text, and the part of the text it sits in. In order, worst first.
KINDS = {"status": ("not_answering", "Do not answer", 0), "robots": ("robots_txt", "robots.txt keeps answer bots out", 0),
         "noindex": ("noindex", "Marked noindex", 0), "empty": ("no_text", "Almost no text before JavaScript runs", 0),
         "canonical": ("canonical", "Their canonical names another page", 0), "quote": ("quoting", "May not be quoted", 1),
         "thin": ("thin", "Little text of their own", 2), "redirect": ("redirect", "Redirect to another address", 2)}
PARTS = ("AI cannot read these, or will not use them", "AI may not quote these", "Worth a look")


def _n(count, one, many=None):
    return f"{count:,} {one if count == 1 else many or one + 's'}"


def _clean(text):
    """One line of plain text: what a site sends must not move the cursor or start a new line in the terminal."""
    return " ".join(research._CTRL.sub("", str(text)).split())


def _plain(url):
    """An address as it goes over the wire, so an address written in two alphabets compares as one."""
    try:
        return research._ascii(url)
    except ValueError:
        return url


def _same(a, b):
    return research._same_page(_plain(a), _plain(b))


def _key(url):
    """What makes two listed addresses one page: the host without www., the path without its last slash, the query."""
    parts = urllib.parse.urlsplit(_plain(url))
    return score.domain(url), urllib.parse.unquote(parts.path).removesuffix("/"), parts.query


def _listed(base, root, section, robots, read, inside):
    """The pages the sitemaps list -> (addresses, notes). The sitemaps robots.txt names come first, then the names the
    audit itself tries (research.SITEMAPS), under the site's folder and at the host's root."""
    named = [urllib.parse.urljoin(root + "/", s) for s in re.findall(r"(?im)^sitemap:\s*(\S+)", robots)]
    guesses = [[f"{where}/{name}"] for name in research.SITEMAPS for where in dict.fromkeys((base, root) if section else (base,))]
    locs = lambda body: [u for u in map(html.unescape, re.findall(r"<loc>\s*([^<\s]+)", body)) if research._parses(u)]
    for group, guessed in [(named, False)] * bool(named) + [(g, True) for g in guesses]:
        urls, seen, failed, elsewhere, over, full = [], set(), [], set(), 0, False
        files = list(dict.fromkeys(group))
        for at, address in enumerate(files):                # the list grows: an index adds its sitemaps to the end
            if len(urls) >= MOST_LISTED or at >= SITEMAPS + len(group):
                full = len(urls) >= MOST_LISTED
                over += 0 if full else len(files) - at
                break
            status, body = read(address)
            if status != 200 or "<loc>" not in body:
                if not (guessed and address in group and status in (404, 410)):
                    failed.append(address)
                continue
            elsewhere.update(u for u in locs(body) if not research._same_site(u, base))
            if "<sitemapindex" in body[:2000].lower():
                files += [u for u in locs(body) if research._same_site(u, base) and u not in files]
                continue
            for u in (u for g in research.sitemap_urls(base, body, read, cap=MOST_LISTED) for u in g):
                if inside(u) and _key(u) not in seen and len(urls) < MOST_LISTED:
                    seen.add(_key(u))
                    urls.append(u)
        notes = []
        if failed:
            notes.append(f"{_n(len(failed), 'sitemap file')} could not be read, such as {_clean(failed[0])}, so pages may be missing from this list.")
        if over:
            notes.append(f"Only {SITEMAPS} of the sitemaps were read; {over:,} more were not.")
        if full:
            notes.append(f"The sitemaps list more than {MOST_LISTED:,} pages; the count stops there.")
        if elsewhere:
            notes.append(f"The sitemap lists pages on other hosts: {_n(len(elsewhere), 'address on another host was', 'addresses on other hosts were')}"
                         f" left out, such as {_clean(min(elsewhere))}.")
        if urls or (not guessed and elsewhere):
            return urls, notes
    return [], notes


def _judge(url, rules, fetch, inside, links):
    """One page -> (its row, what is left of its text). The text is kept as a number per block and its word count, so a
    large site does not hold every page in memory."""
    row = {"url": url, "status": None, "words": None, "own": None, "title": "", "findings": {}, "not_judged": ""}
    kept = [b for b in ANSWERING if rules and not rules.allowed(b, url)]
    if kept:
        row["findings"]["robots"] = "robots.txt keeps out " + (", ".join(kept) if len(kept) < len(ANSWERING) else "every bot that answers questions")
    if rules and not rules.allowed(research.UA, url):
        if not kept:
            row["not_judged"] = "not opened: robots.txt asks crawlers it does not name to stay out"
        return row, None
    status, body, headers = fetch(url)
    row["status"], body = status, body or ""
    if status != 200 or research._turned_away(status, body):
        row["findings"]["status"] = "no answer" if not status else "a challenge page" if status == 200 else f"answers {status}"
        return row, None
    landed = headers.get(":url") or url
    if not _same(landed, url):
        row["findings"]["redirect"] = f"goes to {_clean(landed)}"
        if not inside(landed):
            return row, None
    kind = headers.get("content-type", "").lower()
    if kind and "html" not in kind and not kind.startswith("text/"):
        row["not_judged"] = f"not a web page ({_clean(kind.split(';')[0])})"
        return row, None
    found = row["findings"]
    row["title"] = research._page_title(body)
    where = research._noindex(body, headers)
    if where:
        found["noindex"] = "noindex in a meta tag" if where == "meta" else "noindex in the X-Robots-Tag header"
    canonical = research._canonical_href(landed, body)
    if canonical and not _same(canonical, url) and not _same(canonical, landed):
        found["canonical"] = f"canonical names {_clean(canonical)}"
    if not ready._snippets({url: (body, headers)})[0]:
        found["quote"] = "nosnippet or max-snippet:0"
    if links is not None:
        links.extend(research._links(body, landed))
    blocks = research._blocks(body)
    row["words"] = research._words(blocks)
    if row["words"] < FEW_WORDS:
        if len(body) >= PAGE_LIMIT // 2 and "</html" not in body.lower():       # cut off before its text: judge nothing from it
            row["not_judged"], row["words"] = "too large to read to the end", None
            return row, None
        found["empty"] = f"{_n(row['words'], 'word')} before JavaScript runs"
    once = dict.fromkeys(blocks)
    return row, (array("q", map(hash, once)), array("L", (len(b.split()) for b in once)))


def _own_words(rows, texts, home, home_blocks):
    """Count each page's words of its own. For a handful of pages this is research.own_text's rule: a block that another
    page or the home page also shows is the menu or the footer. Across hundreds of pages that rule fails, because one
    list page that reprints every post would leave each post with no words, so there a block has to be on MENU_PAGES
    pages. A redirect or a page whose canonical names another is a copy by design and takes no part."""
    mine = [(row, text) for row, text in zip(rows, texts) if text and not {"canonical", "redirect"} & set(row["findings"])]
    shared = Counter(h for _, (hashes, _) in mine for h in hashes)
    few = len(mine) <= research.SAMPLE
    if not few and all(_key(row["url"]) != home for row, _ in mine):
        shared.update(home_blocks)
    for row, (hashes, counts) in mine:
        elsewhere = home_blocks if few and _key(row["url"]) != home else ()
        row["own"] = sum(c for h, c in zip(hashes, counts) if shared[h] < (2 if few else MENU_PAGES) and h not in elsewhere)
        if row["own"] < research.THIN and "empty" not in row["findings"]:
            row["findings"]["thin"] = f"{_n(row['own'], 'word')} of its own"


def sweep(site, limit=DEFAULT_PAGES, get=None, say=None):
    """Read up to `limit` pages of `site` ("host" or "host/folder") -> what was found. `get(url)` is a stand-in for the
    real fetch and gives (status, text) or (status, text, headers); `say(read, total)` hears how far it has got."""
    host, _, section = site.partition("/")
    section = section.strip("/")
    root = f"https://{host}"
    base = root + (f"/{section}" if section else "")
    fetch = (lambda u: (*get(u), {})[:3]) if get else (lambda u: research._get_page(u, limit=PAGE_LIMIT))
    read = (lambda u: tuple(get(u)[:2])) if get else (lambda u: research._get(u, limit=SITEMAP_LIMIT))

    def inside(url):
        if not research._parses(url) or not research._same_site(url, base):
            return False
        path = urllib.parse.unquote(research._path(url))
        folder = "/" + urllib.parse.unquote(section)
        return not section or path == folder or path.startswith(folder + "/")

    notes, rules = [], None
    status, robots = read(root + "/robots.txt")
    robots = robots if status == 200 and not robots.lstrip().startswith("<") else ""
    if robots:
        rules = robotstxt.parse(robots)
    elif status not in (200, 404, 410):
        notes.append(f"robots.txt answered {status or 'nothing'}, so its rules were not checked.")
    urls, said = _listed(base, root, section, robots, read, inside)
    notes += said
    source = "sitemap" if urls else "links"
    home_url = base + "/"
    home = _key(home_url)
    ask = lambda u: fetch(u) if not rules or rules.allowed(research.UA, u) else (0, "", {})
    got = ask(home_url)
    # a home page that is only a forward: the page it names is the home page, as in the site check
    forward = research._forwards_to(got[1], got[2].get(":url") or home_url, base) if got[0] == 200 and got[1] else ""
    if forward:
        landed = ask(forward)
        if landed[0] == 200 and landed[1] and not research._turned_away(*landed[:2]) and inside(landed[2].get(":url") or forward):
            got, home = landed, _key(forward)
        else:
            forward = ""
    home_blocks = set(map(hash, research._blocks(got[1]))) if got[0] == 200 else set()
    one = lambda u: got if _key(u) == home else fetch(u)
    queue = list(urls) if urls else list(dict.fromkeys([home_url, forward or home_url]))
    seen = {_key(u) for u in queue}
    rows, texts, silent, stopped, at = [], [], 0, False, 0

    def judge(url):
        links = [] if source == "links" else None
        if forward and _key(url) == _key(home_url):         # the forward itself: all there is to say is where it goes
            return (*_judge(url, rules, lambda _: (200, "", {":url": forward}), lambda _: False, None), links)
        row, text = _judge(url, rules, one, inside, links)
        return row, text, links

    with ThreadPoolExecutor(max_workers=AT_ONCE) as pool:
        while at < len(queue) and len(rows) < limit and not stopped:
            batch = queue[at:at + min(GIVE_UP, limit - len(rows))]
            at += len(batch)
            for row, text, links in pool.map(judge, batch):
                rows.append(row)
                texts.append(text)
                silent = silent + 1 if row["status"] in (0, 429) else 0
                stopped = stopped or silent >= GIVE_UP
                for u in links or ():
                    if inside(u) and "/cdn-cgi/" not in u and _key(u) not in seen and len(queue) < MOST_LISTED:
                        seen.add(_key(u))
                        queue.append(u)
            if say:
                say(len(rows), min(len(queue), limit))
    _own_words(rows, texts, home, home_blocks)
    busy = sum(r["status"] == 429 for r in rows)
    if busy:
        notes.append(f"{_n(busy, 'page')} answered 429, too many requests. That can be the pace of this check rather than a block on AI bots: "
                     "run it again later.")
    if stopped:
        notes.append(f"Stopped early: {GIVE_UP} pages in a row got no answer or 429 (too many requests).")
    problems = sum(bool(r["findings"]) for r in rows)
    unjudged = sum(bool(r["not_judged"]) and not r["findings"] for r in rows)
    return {"source": source, "listed": len(queue), "read": sum(r["status"] is not None for r in rows), "fine": len(rows) - problems - unjudged,
            "with_a_problem": problems, "not_judged": unjudged, "limit": limit, "cut": len(rows) < len(queue), "stopped": stopped,
            "notes": notes, "pages": rows}


def _where(url, site):
    """An address as short as it can be said: its path when it is on the site."""
    if research._parses(url) and score.domain(url) == score.domain("https://" + site):
        parts = urllib.parse.urlsplit(url)
        url = urllib.parse.unquote(parts.path or "/") + (f"?{parts.query}" if parts.query else "")
    url = _clean(url)
    return url if len(url) <= 70 else url[:45] + "..." + url[-22:]


def _why(row, kind, site):
    reason = row["findings"][kind]
    for start in ("goes to ", "canonical names "):
        if reason.startswith(start):
            return start + _where(reason[len(start):], site)
    return reason


def text(result, site, csv_path=None):
    """The list a site owner works from: one line of counts, then each problem with up to ten pages."""
    rows = result["pages"]
    how = "listed in the sitemap" if result["source"] == "sitemap" else "found"
    fine, bad = result["fine"], result["with_a_problem"]
    out = [f"Every page of {site}",
           f"{_n(result['listed'], 'page')} {how}, {result['read']:,} read. {fine:,} {'is' if fine == 1 else 'are'} fine, "
           + (f"{bad:,} {'has' if bad == 1 else 'have'} a problem." if bad else "none has a problem.")]
    if result["source"] == "links":
        out.append("No sitemap with pages was found, so they come from following links from the home page.")
    if result["cut"] and not result["stopped"]:
        more = "raise --pages to read more" if result["limit"] < MOST_PAGES else f"{MOST_PAGES:,} is the most one run reads"
        verb = "Read" if result["read"] == len(rows) else "Looked at"
        out.append(f"{verb} {len(rows):,} of the {result['listed']:,} pages listed: {more}." if result["source"] == "sitemap"
                   else f"{verb} {len(rows):,} pages and more are linked: {more}.")
    out += result["notes"]
    skipped = Counter(r["not_judged"] for r in rows if r["not_judged"] and not r["findings"])
    out += [f"{_n(n, 'page')} {why}." if why.startswith("not opened") else f"{_n(n, 'page')} not judged: {why}." for why, n in skipped.items()]
    part, cut = None, False
    for kind, (_, heading, section) in KINDS.items():
        hit = [r for r in rows if kind in r["findings"]]
        if not hit:
            continue
        if kind in ("thin", "empty"):
            hit.sort(key=lambda r: r["own" if kind == "thin" else "words"])
        elif kind == "status":
            hit.sort(key=lambda r: r["findings"][kind])
        if section != part:
            part = section
            out += ["", PARTS[section]]
        shown = hit[:10]
        names = [_where(r["url"], site) for r in shown]
        same = len({r["findings"][kind] for r in hit}) == 1 and len(hit) > 1 and kind not in ("thin", "empty")
        out.append(f"  {heading} ({len(hit):,})" + (f": {_why(hit[0], kind, site).removeprefix('robots.txt keeps out ')}" if same else ""))
        wide = min(44, max(map(len, names)))
        out += [f"    {name}" if same else f"    {name:<{wide}}  {_why(r, kind, site)}" for name, r in zip(names, shown)]
        if len(hit) > len(shown):
            cut = True
            out.append(f"    and {len(hit) - len(shown):,} more")
    if csv_path:
        out += ["", f"Wrote {csv_path}: one row for each page."]
    elif cut:
        out += ["", "`--csv FILE` writes every page and what is wrong with it."]
    if bad:
        out += ["", "The score above comes from the site checks and does not change with this list."]
    return "\n".join(out)


def write_csv(result, path):
    """One row for each page. A title or an address that starts like a formula is kept from running in a spreadsheet."""
    columns = ["address", "status", "words", "words_of_its_own", "title", *(k[0] for k in KINDS.values()), "not_judged"]
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(columns)
        for r in result["pages"]:
            cells = [r["url"], r["status"] or "", r["words"], r["own"], _clean(r["title"]), *(r["findings"].get(k, "") for k in KINDS), r["not_judged"]]
            w.writerow([report._csv("" if c is None else c) for c in cells])


def page_rows(result):
    """The pages that were read, in the shape research.save_pages stores."""
    return [{"url": r["url"], "title": r["title"], "words": r["words"], "own": r["own"]} for r in result["pages"] if r["own"] is not None]
