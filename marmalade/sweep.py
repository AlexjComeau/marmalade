"""`audit --all`: read every page of a site and name the ones AI bots cannot read or will not use, with the reason.

The site audit judges a handful of pages and gives the score. This reads the rest: the pages the sitemap lists, or the
ones linked from the home page when there is none, and holds each to the audit's own rules. It changes no score.
"""
import csv
import datetime
import html
import os
import re
import textwrap
import threading
import time
import urllib.parse
from array import array
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import config, ready, report, research, robotstxt, score

DEFAULT_PAGES, MOST_PAGES = 500, 5000
AT_ONCE = 4                     # requests to the site at any moment
FEW_WORDS = 50                  # fewer words than this before JavaScript runs and there is nothing to read
PAGE_LIMIT = 2_000_000          # characters read of each page
SITEMAP_LIMIT = 12_000_000      # and of each sitemap: a full one runs to several megabytes
SITEMAPS = 200                  # sitemaps read out of one index
MOST_LISTED = 100_000           # addresses counted before the count stops
MENU_PAGES = 5                  # on a large set, a line of text is the site's menu or footer when this many pages show it
GIVE_UP = 40                    # pages in a row with no answer: the run pauses and tries them once more, then stops
STRETCH = 3                     # this many in a row with no answer is the connection or the server, not those pages
BUSY_LIMIT = 5                  # pages in a row still "too many requests" after waiting before the run stops
GAP, WAIT, PAUSE = 1, 10, 30    # seconds: between pages once told to slow down, after a 429, and after GIVE_UP silent pages
WIDE = 100                      # columns of the text
KEPT_PAGES = 500                # pages with a problem kept for the report
UNREAD = "could not be read this time: "
STOPPED = "Stopped after "      # how the note of a run that ended early starts
ANSWERING = [b for b in research.AI_BOTS if b not in research.TRAINING_BOTS]

# kind -> the CSV column, the heading in the text, and the part of the text it sits in. In order, worst first.
KINDS = {"status": ("not_answering", "Do not answer", 0), "robots": ("robots_txt", "robots.txt keeps answer bots out", 0),
         "noindex": ("noindex", "Marked noindex", 0), "empty": ("no_text", "Almost no text before JavaScript runs", 0),
         "canonical": ("canonical", "Their canonical names another page", 0), "quote": ("quoting", "May not be quoted", 1),
         "thin": ("thin", "Little text of their own", 2), "redirect": ("redirect", "Redirect to another address", 2)}
PARTS = ("AI cannot read these, or will not use them", "AI may not quote these", "Worth a look")
UNREAD_TITLE = "Could not be read this time (not counted as problems)"
UNCHANGED = "The score above comes from the site checks and does not change with this list."
COLUMNS = ["address", "status", "words", "words_of_its_own", "title", *(k[0] for k in KINDS.values()), "not_judged"]
# an address in a sitemap (its CDATA taken off first), read whole so that one holding a space is not lost
_LOC = re.compile(r"<loc>([^<]*)</loc>")
_ROOT = re.compile(r"(?i)<(?:[\w-]+:)?(urlset|sitemapindex)\b")
_END = re.compile(r"(?i)</(?:[\w-]+:)?(?:urlset|sitemapindex)\s*>")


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
    """What makes two listed addresses one page: the audit's own rule (research._page_key), in one alphabet."""
    return research._page_key(_plain(url))


def _short(url):
    url = _clean(url)
    return url if len(url) <= 70 else url[:45] + "..." + url[-22:]


def _listed(base, root, section, robots, read, inside, late=lambda: False):
    """The pages the sitemaps list -> (addresses, notes, whether part of the list is missing). The sitemaps robots.txt
    names come first, then the names the audit itself tries (research.SITEMAPS), under the site's folder and at the host's
    root. Every sitemap that is named or found and cannot be read is said. Once `late()` is true no more are asked for."""
    named = [urllib.parse.urljoin(root + "/", s) for s in research._named_sitemaps(robots)]
    guesses = [[f"{where}/{name}"] for name in research.SITEMAPS for where in dict.fromkeys((base, root) if section else (base,))]
    failed, short = {}, {}                              # {address: None}: not read, and read only in part
    urls, over, full, elsewhere, odd, timed = [], 0, False, set(), 0, False
    for group, guessed in [(named, False)] * bool(named) + [(g, True) for g in guesses]:
        urls, seen, elsewhere, over, full, odd = [], set(), set(), 0, False, 0
        files = list(dict.fromkeys(group))
        for at, address in enumerate(files):                # the list grows: an index adds its sitemaps to the end
            if late():
                timed = True
                break
            if len(urls) >= MOST_LISTED or at >= SITEMAPS + len(group):
                full = full or len(urls) >= MOST_LISTED
                over += 0 if full else len(files) - at
                break
            status, body = read(address)
            maybe = guessed and address in group            # a name we made up: nothing there is no fault of the site's
            if status != 200:
                if not (maybe and status in (404, 410)):
                    failed[address] = None
                continue
            body = research._plain_xml(body)
            top = _ROOT.search(body[:5000])
            locs = [u for u in (html.unescape(a.strip()) for a in _LOC.findall(body)) if u]
            if not locs and (not top or "<loc" in body or ":loc>" in body):
                if not (maybe and body.lstrip()[:100].lower().startswith(("<!doctype html", "<html"))):   # an app answers every address
                    failed[address] = None
                continue
            if top and not _END.search(body):
                short[address] = None
            parsed = [u for u in locs if research._parses(u)]
            odd += len(locs) - len(parsed)
            elsewhere.update(u for u in parsed if not research._same_site(u, base))
            if top and top[1].lower() == "sitemapindex":
                files += [u for u in parsed if research._same_site(u, base) and u not in files]
                continue
            for u in parsed:
                if inside(u) and not research._SKIP.search(research._path(u)) and _key(u) not in seen:
                    if len(urls) >= MOST_LISTED:
                        full = True
                        break
                    seen.add(_key(u))
                    urls.append(u)
        if urls or timed or (not guessed and elsewhere):
            break
    notes = []
    for files, what in ((failed, "could not be read"), (short, "arrived cut short or damaged")):
        if files:
            notes.append(f"{_n(len(files), 'sitemap file')} {what}, such as {_short(next(iter(files)))}, so pages may be missing from this list.")
    if over:
        notes.append(f"Only {SITEMAPS} of the sitemaps were read; {over:,} more were not.")
    if full:
        notes.append(f"The sitemaps list more than {MOST_LISTED:,} pages; the count stops there.")
    if odd:
        notes.append(f"Left out of the sitemap's list: {_n(odd, 'entry', 'entries')} that could not be understood as a web address.")
    if timed:
        notes.append("The time for this read ran out while the sitemaps were being read, so pages may be missing from this list.")
    partial = bool(failed or short or over or full or odd or timed)
    if elsewhere:
        notes.append(f"The sitemap lists pages on other hosts: {_n(len(elsewhere), 'address on another host was', 'addresses on other hosts were')}"
                     f" left out, such as {_short(min(elsewhere))}.")
    return urls, notes, partial


class _Reader:
    """Asks the site for its pages, politely. After "429, too many requests" it waits, goes on one request at a time,
    and stops when that keeps happening. A page with no answer is asked again by `sweep` itself, which sees the pages
    in order: several readers at once cannot tell one lost page from an outage. Once `late()` is true it asks for nothing."""

    def __init__(self, fetch, wait, late=lambda: False):
        self.fetch, self.wait, self.late = fetch, wait, late
        self.slow = self.stopped = False
        self.busy = 0
        self.turn = threading.Lock()

    def __call__(self, url):
        """-> (status, text, headers), or None when the run has stopped or its time is up and the page was not asked for."""
        if self.late():
            return None
        if not self.slow:
            got = self.fetch(url)
            if got[0] != 429:
                return got
            self.slow = True
        with self.turn:
            if self.stopped or self.late():
                return None
            self.wait(GAP)
            if self.late():
                return None
            got = self.fetch(url)
            if got[0] == 429:
                self.wait(WAIT)
                got = got if self.late() else self.fetch(url)
            self.busy = self.busy + 1 if got[0] == 429 else 0
            self.stopped = self.busy >= BUSY_LIMIT
            return got


def _judge(url, rules, fetch, inside, links):
    """One page -> (its row, what is left of its text), or None when the run stopped before it was asked for. The text is
    kept as a number per block and its word count, so a large site does not hold every page in memory."""
    row = {"url": url, "status": None, "words": None, "own": None, "title": "", "findings": {}, "not_judged": ""}
    kept = [b for b in ANSWERING if rules and not rules.allowed(b, url)]
    if kept:
        row["findings"]["robots"] = "robots.txt keeps out " + (", ".join(kept) if len(kept) < len(ANSWERING) else "every bot that answers questions")
    if rules and not rules.allowed(research.UA, url):
        if not kept:
            row["not_judged"] = "not opened: robots.txt asks this check to stay out"
        return row, None
    got = fetch(url)
    if got is None:
        return None
    status, body, headers = got
    row["status"], body = status, body or ""
    if status == 429:                                       # that may be the pace of this check: it says nothing about the page
        row["not_judged"] = UNREAD + "answered 429, too many requests"
        return row, None
    if status != 200 or research._turned_away(status, body):
        row["findings"]["status"] = ("no answer" if not status else "a challenge page" if status == 200
                                     else f"answers {status}, a redirect that does not end or could not be followed" if 300 <= status < 400
                                     else f"answers {status}")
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
    cut = headers.get(":cut")
    if cut == "time" or cut and row["words"] < FEW_WORDS:     # part of a page: its text is not judged
        row["not_judged"] = UNREAD + "it did not arrive in full in time" if cut == "time" else "it arrived damaged" if cut == "damaged" else "too large to read to the end"
        row["words"] = None
        return row, None
    if row["words"] < FEW_WORDS:
        found["empty"] = f"{_n(row['words'], 'word')} before JavaScript runs"
    once = dict.fromkeys(blocks)
    return row, (array("q", map(hash, once)), array("L", map(research.count_words, once)))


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


def _no_answer_stretches(rows):
    """Several pages in a row with no answer say more about the connection or the server than about each page: they are
    listed as not read, not as problems."""
    run = []
    for row in [*rows, None]:
        if row and row["status"] in (0, 429):
            run.append(row)
            continue
        if len(run) >= STRETCH:
            for r in run:
                if r["findings"].pop("status", None):
                    r["not_judged"] = UNREAD + "no answer"
        run = []


def _readers(get):
    """How `sweep` reads -> (a page, robots.txt or a sitemap, robots.txt asked as an answer bot). A stand-in `get` serves
    the first two, and there is no bot to ask as."""
    if get:
        return lambda u: (*get(u), {})[:3], lambda u: tuple(get(u)[:2]), None
    return (lambda u: research._get_page(u, limit=PAGE_LIMIT), lambda u: research._get(u, limit=SITEMAP_LIMIT),
            lambda u, ua: research._get(u, ua=ua, limit=SITEMAP_LIMIT))


def sweep(site, limit=DEFAULT_PAGES, get=None, say=None, wait=time.sleep, deadline=None, clock=time.monotonic):
    """Read up to `limit` pages of `site` ("host" or "host/folder") -> what was found. `get(url)` is a stand-in for the
    real fetch and gives (status, text) or (status, text, headers); `say(read, total)` hears how far it has got;
    `wait(seconds)` is how it pauses. With `deadline`, a number of seconds, it asks for nothing more once they have
    passed, lets the requests under way finish and returns what it has read; `clock()` tells the time."""
    host, _, section = site.partition("/")
    section = section.strip("/")
    root = f"https://{host}"
    base = root + (f"/{section}" if section else "")
    end = None if deadline is None else clock() + deadline
    late = lambda: end is not None and clock() >= end
    if end is not None:                                     # no pause outlasts the time that is left
        pause = wait
        wait = lambda seconds: pause(max(0, min(seconds, end - clock())))
    fetch, ask_for, as_bot = _readers(get)

    def read(url):                                          # robots.txt and the sitemaps: one more try after "too many requests"
        got = ask_for(url)
        if got[0] == 429:
            wait(WAIT)
            got = got if late() else ask_for(url)
        return got

    def inside(url):
        if not research._parses(url) or not research._same_site(url, base):
            return False
        path = urllib.parse.unquote(research._path(url))
        folder = "/" + urllib.parse.unquote(section)
        return not section or path == folder or path.startswith(folder + "/")

    notes, rules = [], None
    status, robots = read(root + "/robots.txt")
    status, robots, settled = research._robots_answer(root, status, robots, as_bot)
    robots = research._robots_file(status, robots)
    if robots:
        rules = robotstxt.parse(robots)
    elif status not in (200, 404, 410) and not (settled and settled[0]):
        notes.append(f"robots.txt answered {status or 'nothing'}, so its rules were not checked.")
    urls, said, partial = _listed(base, root, section, robots, read, inside, late)
    notes += said
    source = "sitemap" if urls else "links"
    reader = _Reader(fetch, wait, late)
    home_url = base + "/"
    home = _key(home_url)
    ask = lambda u: reader(u) if not rules or rules.allowed(research.UA, u) else (0, "", {})
    got = ask(home_url) or (0, "", {})
    # a home page that is only a forward: the page it names is the home page, as in the site check
    forward = research._forwards_to(got[1], got[2].get(":url") or home_url, base) if got[0] == 200 and got[1] else ""
    if forward:
        landed = ask(forward)
        if landed and landed[0] == 200 and landed[1] and not research._turned_away(*landed[:2]) and inside(landed[2].get(":url") or forward):
            got, home = landed, _key(forward)
        else:
            forward = ""
    home_blocks = set(map(hash, research._blocks(got[1]))) if got[0] == 200 else set()
    one = lambda u: got if got[0] not in (0, 429) and _key(u) == home else reader(u)
    queue = list(urls) if urls else list(dict.fromkeys([home_url, forward or home_url]))
    seen = {_key(u) for u in queue}
    rows, texts, silent, paused, stopped, at = [], [], 0, False, "", 0

    def judge(url):
        if reader.stopped or late():
            return None
        links = [] if source == "links" else None
        # the forward itself: all there is to say is where it goes
        if forward and _key(url) == _key(home_url) and _plain(url) != _plain(forward):
            done = _judge(url, rules, lambda _: (200, "", {":url": forward}), lambda _: False, None)
        else:
            done = _judge(url, rules, one, inside, links)
        return done and (*done, links)

    with ThreadPoolExecutor(max_workers=AT_ONCE) as pool:
        while at < len(queue) and len(rows) < limit and not stopped:
            batch = queue[at:at + min(GIVE_UP, limit - len(rows))]
            at += len(batch)
            results = list(pool.map(judge, batch))
            quiet = [i for i, done in enumerate(results) if done and done[0]["status"] == 0]
            if quiet and len(quiet) < GIVE_UP and not reader.stopped and not late():    # a few lost pages, not an outage: ask those once more
                wait(GAP)
                for i, done in zip(quiet, pool.map(judge, [batch[i] for i in quiet])):
                    if done is not None:
                        results[i] = done
            for done in results:
                if done is None:
                    continue
                row, text, links = done
                rows.append(row)
                texts.append(text)
                silent = silent + 1 if row["status"] == 0 else 0
                for u in links or ():
                    if inside(u) and "/cdn-cgi/" not in u and _key(u) not in seen and len(queue) < MOST_LISTED:
                        seen.add(_key(u))
                        queue.append(u)
            if reader.stopped:
                stopped = "the site kept answering 429 (too many requests)"
            elif late() and len(rows) < min(len(queue), limit):
                stopped = f"the {deadline:g} seconds this read is given ran out"
            elif silent >= GIVE_UP and not paused:          # a short outage: wait, and ask for that stretch once more
                wait(PAUSE)
                del rows[-silent:], texts[-silent:]
                at, silent, paused = len(rows), 0, True
            elif silent >= GIVE_UP:
                stopped = f"{GIVE_UP} pages in a row got no answer, again after a pause"
            if say:
                say(len(rows), min(len(queue), limit))
    _no_answer_stretches(rows)
    _own_words(rows, texts, home, home_blocks)
    if reader.slow:
        notes.append("The site answered 429 (too many requests), so this run waited and went on one page at a time.")
    if stopped:
        left = len(queue) - len(rows)
        notes.append(f"{STOPPED}{len(rows):,} of {len(queue):,} pages: {stopped}. "
                     + (f"The other {left:,} were not tried." if left > 1 else "The last one was not tried." if left else ""))
    problems = sum(bool(r["findings"]) for r in rows)
    unread = sum(r["not_judged"].startswith(UNREAD) and not r["findings"] for r in rows)
    unjudged = sum(bool(r["not_judged"]) and not r["findings"] for r in rows) - unread
    return {"source": source, "listed": len(queue), "read": sum(r["status"] is not None and not r["not_judged"].startswith(UNREAD) for r in rows),
            "fine": len(rows) - problems - unjudged - unread, "with_a_problem": problems, "not_judged": unjudged, "unread": unread,
            "limit": limit, "cut": len(rows) < len(queue), "stopped": bool(stopped), "partial": partial, "notes": notes, "pages": rows}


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


def _wrap(line, after="    "):
    """A line kept to WIDE columns; an address is never broken."""
    return textwrap.wrap(line, WIDE, subsequent_indent=after, break_long_words=False, break_on_hyphens=False) or [line]


def _rows(pairs, pad):
    """Pages with what is said about each: on one line when it fits, else the reason goes under the address."""
    wide = min(44, max(len(name) for name, _ in pairs))
    out = []
    for name, why in pairs:
        line = f"{pad}{name:<{wide}}  {why}".rstrip()
        out += [line] if len(line) <= WIDE else [pad + name, *textwrap.wrap(why, WIDE, initial_indent=pad + "    ", subsequent_indent=pad + "    ",
                                                                             break_long_words=False, break_on_hyphens=False)]
    return out


def intro(result):
    """What was read and what came of it, a sentence each: the counts, where the list of pages came from, where it was
    cut and what could not be read."""
    rows = result["pages"]
    how = "listed in the sitemap" if result["source"] == "sitemap" else "found"
    fine, bad, unread = result["fine"], result["with_a_problem"], result["unread"]
    # "none has a problem" is only said of the whole site when the whole list was found and judged
    whole = not (result["partial"] or result["cut"] or result["stopped"] or unread or result["not_judged"])
    verdict = f"{bad:,} {'has' if bad == 1 else 'have'} a problem" if bad else "none has a problem" if whole else "none of those read has a problem"
    out = [f"{_n(result['listed'], 'page')} {how}, {result['read']:,} read. {fine:,} {'is' if fine == 1 else 'are'} fine, {verdict}."
           + (f" {unread:,} could not be read this time." if unread else "")]
    # a page robots.txt closes, or one cut off on the way, has a problem and is not counted as read: say so, or the counts look wrong
    if apart := sum(bool(r["findings"]) and (r["status"] is None or r["not_judged"].startswith(UNREAD)) for r in rows):
        out.append(f"{_n(apart, 'page')} with a problem {'was' if apart == 1 else 'were'} not read in full, so "
                   f"{'it is' if apart == 1 else 'they are'} not counted as read.")
    if result["source"] == "links":
        out.append("No sitemap with pages was read, so they come from following links from the home page.")
    if result["cut"] and not result["stopped"]:
        more = "raise --pages to read more" if result["limit"] < MOST_PAGES else f"{MOST_PAGES:,} is the most one run reads"
        verb = "Read" if result["read"] == len(rows) else "Looked at"
        out.append(f"{verb} {len(rows):,} of the {result['listed']:,} pages listed: {more}." if result["source"] == "sitemap"
                   else f"{verb} {len(rows):,} pages and more are linked: {more}.")
    return out + result["notes"]


def not_judged(result):
    """A sentence for each reason pages were left unjudged, with how many. Never wrapped: it names a content type."""
    skipped = Counter(r["not_judged"] for r in result["pages"] if r["not_judged"] and not r["not_judged"].startswith(UNREAD) and not r["findings"])
    return [f"{_n(n, 'page')} {why}." if why.startswith("not opened") else f"{_n(n, 'page')} not judged: {why}." for why, n in skipped.items()]


def problems(result, site):
    """Each kind of problem that was found, worst first -> [(part title, heading with its count, the reason when every
    page has the same one else "", [(address, short name, reason)])]."""
    out = []
    for kind, (_, heading, section) in KINDS.items():
        hit = [r for r in result["pages"] if kind in r["findings"]]
        if not hit:
            continue
        if kind in ("thin", "empty"):
            hit.sort(key=lambda r: r["own" if kind == "thin" else "words"])
        elif kind == "status":
            hit.sort(key=lambda r: r["findings"][kind])
        same = len({r["findings"][kind] for r in hit}) == 1 and len(hit) > 1 and kind not in ("thin", "empty")
        out.append((PARTS[section], f"{heading} ({len(hit):,})", _why(hit[0], kind, site).removeprefix("robots.txt keeps out ") if same else "",
                    [(r["url"], _where(r["url"], site), _why(r, kind, site)) for r in hit]))
    return out


def unread_pages(result, site):
    """The pages that could not be read this time -> [(address, short name, why)]."""
    later = [r for r in result["pages"] if r["not_judged"].startswith(UNREAD) and not r["findings"]]
    return [(r["url"], _where(r["url"], site), r["not_judged"].removeprefix(UNREAD)) for r in later]


def text(result, site, csv_path=None):
    """The list a site owner works from: one line of counts, then each problem with up to ten pages."""
    out = [f"Every page of {site}"]
    for line in intro(result):
        out += _wrap(line, "")
    out += not_judged(result)
    part, cut = None, False
    for section, heading, same, hit in problems(result, site):
        if section != part:
            part = section
            out += ["", section]
        shown = hit[:10]
        out += _wrap(f"  {heading}" + (f": {same}" if same else ""))
        out += [f"    {name}" for _, name, _ in shown] if same else _rows([(name, why) for _, name, why in shown], "    ")
        if len(hit) > len(shown):
            cut = True
            out.append(f"    and {len(hit) - len(shown):,} more")
    later = unread_pages(result, site)
    if later:
        out += ["", UNREAD_TITLE]
        out += _rows([(name, why) for _, name, why in later[:10]], "  ")
        if len(later) > 10:
            cut = True
            out.append(f"  and {len(later) - 10:,} more")
    if result["with_a_problem"]:
        out += ["", UNCHANGED]
    if csv_path:
        out += ["", *_wrap(f"Wrote {csv_path}: one row for each page looked at.", "")]
    elif cut:
        out += ["", "`--csv FILE` writes one row for each page looked at, with what is wrong with it."]
    return "\n".join(out)


def check_csv(path):
    """Before any page is read: why `path` cannot take the list, or "". An existing file is replaced only when this
    command wrote it."""
    at = Path(path)
    name = path if len(str(path)) <= 120 else str(path)[:117] + "..."      # a name too long for the disk is not printed whole
    try:
        if at.is_dir() or not at.parent.is_dir():
            return f"Cannot write {name}: there is no folder to put it in, or it is a folder itself."
        there = os.path.lexists(path)
        if at.is_file() and at.stat().st_size:
            with open(path, encoding="utf-8-sig", errors="replace") as f:
                if f.readline().strip() != ",".join(COLUMNS):
                    return f"`--csv` would replace {path}, which `audit --all` did not write. Name another file."
        with open(path, "a", encoding="utf-8"):
            pass
        if not there:
            at.unlink()
    except (OSError, ValueError) as err:        # ValueError: a name with a NUL in it
        return f"Could not write {name}: {getattr(err, 'strerror', None) or err}."
    return ""


def write_csv(result, path):
    """One row for each page looked at. A title or an address that starts like a formula is kept from running in a
    spreadsheet."""
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(COLUMNS)
        for r in result["pages"]:
            cells = [r["url"], r["status"] or "", r["words"], r["own"], _clean(r["title"]), *(r["findings"].get(k, "") for k in KINDS), r["not_judged"]]
            w.writerow([report._csv("" if c is None else c) for c in cells])


def page_rows(result):
    """The pages that were read, in the shape research.save_pages stores."""
    return [{"url": r["url"], "title": r["title"], "words": r["words"], "own": r["own"]} for r in result["pages"] if r["own"] is not None]


def keep(conn, site, result):
    """What reading every page found in a project, for the report: the counts and the pages with a problem. At most 500
    pages, taken from each kind of problem in turn, so a long list of one kind does not crowd out the others. A run
    that read nothing keeps the last list, and so does a run that was cut short (by --pages, the time an agent gives it, or
    a site that said stop) when a fuller read of the same site is kept. `audit --all` and the agent tool both call this."""
    if not result["read"] and not result["with_a_problem"]:
        return
    covered = not (result["partial"] or result["cut"] or result["stopped"] or result["unread"])    # every page found was read
    last = config.get_meta(conn, "pages_read") or {}
    short = result["partial"] or result["cut"] or result["stopped"]
    if short and last.get("site") == site and last.get("read", 0) > result["read"]:
        return
    worst = {"thin": lambda r: r["own"], "empty": lambda r: r["words"], "status": lambda r: r["findings"]["status"]}
    hits = {k: sorted((r for r in result["pages"] if k in r["findings"]), key=worst.get(k, lambda r: 0)) for k in KINDS}
    kept = {}
    for turn in range(max(map(len, hits.values()))):
        for rows in hits.values():
            if turn < len(rows) and len(kept) < KEPT_PAGES:
                kept.setdefault(rows[turn]["url"], rows[turn])
    config.set_meta(conn, "pages_read", {
        "site": site, "day": datetime.date.today().isoformat(), **{k: result[k] for k in ("source", "listed", "read", "fine", "with_a_problem", "unread", "not_judged")},
        "whole": covered and not result["not_judged"], "covered": covered,
        "counts": {k: len(v) for k, v in hits.items() if v},
        "pages": [{"url": r["url"], "findings": r["findings"], "words": r["words"], "own": r["own"]} for r in kept.values()]})
