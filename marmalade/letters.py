"""Letters: the email behind a "Get listed" or "Correct what AI says" action, written from stored answers.

`listing` asks a third-party page's author to add you; `correction` asks them to fix what their page says about you.
Both read the page once for its title and author. Nothing is sent and no address is guessed: a draft carries only
what the page itself gives, for you to check and send.
"""
import html
import json
import re
import urllib.parse
from collections import Counter

from . import config, metrics, research, score

_ROUTES = ("contact", "write for us", "submit", "suggest", "about")     # the likeliest way to reach someone first
_ROUTE_TEXT = re.compile(r"(contact( us| me)?|write for us|submit( a| your)?( \w+)?|suggest( a| an)?( \w+)?|about( us| me)?)")
_NOT_A_PERSON = {"the", "team", "staff", "editors", "editor", "editorial", "admin", "magazine", "media", "blog", "news",
                 "reviews", "crew", "group", "inc", "llc", "ltd"}
# A video, a thread, a social page, a review site (a vendor adds its own profile there) and a reference site (a pull
# request or an edit, not an email) have no author to write to.
_NO_AUTHOR = (*score.COMMUNITY, *score.REVIEW, *score.VIDEO, *score.REFERENCE, "instagram.com")
_ATTR = re.compile(r"""([\w:-]+)\s*=\s*(?:"([^"]*)"|'([^']*)')""")


def _line(text):
    """Text from a page or an answer as one plain line."""
    return re.sub(r"\s+", " ", research._CTRL.sub("", html.unescape(research._TAG.sub(" ", text or "")))).strip()


def _attrs(tag):
    return {k.lower(): a or b for k, a, b in _ATTR.findall(tag)}


def _read(url, get):
    """The page's HTML, or "" when it cannot be read: a refusal or a challenge page is not the page."""
    try:
        status, body = (get or research._get)(url)
    except Exception:       # whatever a broken page or network does, the draft is written without it
        return ""
    return body if status == 200 and body and not research._turned_away(status, body) else ""


def _ld_authors(node):
    if isinstance(node, list):
        for item in node:
            yield from _ld_authors(item)
    elif isinstance(node, dict):
        who = node.get("author")
        for a in who if isinstance(who, list) else [who]:
            name = a.get("name") if isinstance(a, dict) else a
            if isinstance(name, str):
                yield name
        for value in node.values():
            yield from _ld_authors(value)


def _author(page):
    """The author the page names: JSON-LD first, then the author meta tag, then a rel="author" link."""
    names = []
    for block in re.findall(r"""(?is)<script[^>]*?type\s*=\s*["']application/ld\+json["'][^>]*>(.*?)</script>""", page):
        try:
            names += _ld_authors(json.loads(block))
        except (ValueError, RecursionError):
            continue
    names += [a.get("content") for a in map(_attrs, re.findall(r"(?is)<meta\s[^>]{0,500}>", page)) if a.get("name", "").lower() == "author"]
    names += [text for tag, text in re.findall(r"(?is)<a(\s[^>]{0,500})>(.{0,200}?)</a>", page) if "author" in _attrs(tag).get("rel", "").lower().split()]
    for name in map(_line, names):
        if name and len(name) <= 80 and not name.startswith(("http", "{")):
            return name
    return None


def _route(page, url):
    """(email, link): the first mailto address on the page, else its best same-site contact link."""
    links = [(_attrs(tag).get("href", ""), _line(text).lower()) for tag, text in re.findall(r"(?is)<a(\s[^>]{0,500})>(.{0,200}?)</a>", page)]
    for href, _ in links:
        href = html.unescape(href).strip()
        if href.lower().startswith("mailto:"):
            address = urllib.parse.unquote(href[7:].split("?")[0]).split(",")[0].strip()
            if re.fullmatch(r"[^@\s<>]+@[^@\s<>]+\.[a-zA-Z]{2,}", address):
                return address, None
    found = {}
    for href, text in links:
        try:
            full = urllib.parse.urljoin(url, html.unescape(href).strip())
            parts = urllib.parse.urlsplit(full)
        except ValueError:
            continue
        if parts.scheme not in ("http", "https") or score.domain(full) != score.domain(url) or full.split("#")[0] == url:
            continue
        for word in _ROUTES:
            slug = word.replace(" ", "-")
            said = _ROUTE_TEXT.fullmatch(text) and text.startswith(word)
            if said or re.search(rf"/{slug}(-us|-me)?(\.\w+)?/?$", parts.path.lower()):
                found.setdefault(word, full)
    return None, next((found[w] for w in _ROUTES if w in found), None)


def _contact(page, url):
    email, link = _route(page, url)
    return {"author": _author(page), "contact": email or link, "email": email}


def contact(url, get=None):
    """Who to write to about a page, read once -> {"author", "contact", "email"}, each None when the page gives none.
    "contact" is the mailto address when there is one, else a contact page on the same site."""
    return _contact(_read(url, get), url)


def _title(page):
    """The page's title without the site's name after " | " or " - "."""
    return re.split(r" [|-] ", research._page_title(page))[0].strip()


def _quoted(text):
    """Text to put between double quotes: its own double quotes become single ones."""
    return re.sub(r'["“”]', "'", text)


def _ids(action):
    return (action.get("evidence") or {}).get("answers") or []


def _count(action):
    """How many answers the action stands on. Its evidence keeps only the first 12 ids; the reason has the full count."""
    said = re.match(r"(\d+) answer", action.get("why") or "")
    return max(len(_ids(action)), int(said.group(1)) if said else 0)


def _answers(conn, ids):
    marks = ",".join("?" * len(ids))
    return config.rows(conn, f"select * from answers where id in ({marks}) order by id", ids) if ids else []


def _who(found):
    """The To: line: the author and the way to reach them, "" when the page gave neither."""
    return ", ".join(x for x in (found["author"], found["contact"]) if x)


def _greeting(author):
    """"Hi Jane," for an author that reads as a person's name, else "Hi,": never "Hi The," to an editorial team."""
    words = (author or "").split()
    person = 2 <= len(words) <= 3 and all(w[0].isupper() for w in words) and not _NOT_A_PERSON & {w.lower().strip(".,") for w in words}
    return f"Hi {words[0]}," if person else "Hi,"


def _about(cfg):
    """What follows "I work on {Brand}": the first fact in facts.md, joined so the sentence reads right."""
    name = cfg.brand.name
    for line in cfg.facts_text().splitlines():
        fact = re.sub(r"^(?:[-*+]\s+|\d+\.\s+)", "", line.strip()).replace("**", "").strip().rstrip(".")
        if not fact or line.lstrip().startswith("#") or fact in ("-", "*", "+"):
            continue
        appositive = re.match(rf"{re.escape(name)} is ((?:a|an|the) .+)", fact)
        if appositive:
            return f", {appositive.group(1)}."
        if fact.startswith(name):
            return f". {fact}."
        return f", {fact if fact[1:2].isupper() else fact[0].lower() + fact[1:]}."
    return "."


def _body(author, *paragraphs):
    return "\n\n".join([_greeting(author), *(p for p in paragraphs if p), "Thanks,"]) + "\n"


def _writable(url):
    """Is there an author to write to?"""
    return not any(score.on_site(url, host) for host in _NO_AUTHOR)


def listing(cfg, action, conn, get=None):
    """The email asking a page's author to add you -> {"subject", "body", "to", "read"}. None when the action has no
    page, when the page already names you, or when it is a video, a thread or a social page. "read" is False when the
    page could not be read, so nothing in the email comes from it."""
    url, me = action.get("target"), cfg.brand.name
    if not url or not _writable(url):
        return None
    page = _read(url, get)
    shown = _line(research._strip(page))
    if score.brands_in(shown, [cfg.brand]):
        return None
    found, title = _contact(page, url), _quoted(_title(page))
    rows = _answers(conn, _ids(action))
    rivals = [n for n, _ in Counter(n for a in rows for n in a["brands"] if n in {c.name for c in cfg.competitors}).most_common()]
    # the answers name these; say the page does only when it could be read and it does
    rivals = [n for n in rivals if n in score.brands_in(shown, cfg.competitors)][:3] if page else []
    asked = Counter(a["prompt"] for a in rows).most_common(1)
    question, n = _quoted(asked[0][0]) if asked else "", _count(action)
    named = " and ".join(x for x in (", ".join(rivals[:-1]), rivals[-1]) if x) if rivals else ""
    cited = [f'AI assistants cite that page when people ask "{question}".' if question else "",
             "One answer I track links to it." if n == 1 else f"{n} of the answers I track link to it." if n else "",
             f"It names {named} and not {me}." if named else ""]
    page_ref = f'"{title}" ({url})' if title else f"({url})"
    body = _body(found["author"],
                 f"I work on {me}{_about(cfg)} I am writing about your page {page_ref}.",
                 " ".join(s for s in cited if s),
                 f"Would you consider adding {me}?" + (f" More about it is at https://{cfg.brand.domain}." if cfg.brand.domain else ""),
                 "I can send whatever helps you check it: a test account, screenshots, or the facts in the form that suits the page.")
    return {"subject": f"{me} for your {title or 'list'}", "body": body, "to": _who(found), "read": bool(page)}


def _said(conn, ids):
    """The answers' own words that went wrong -> the first one found, or "". Never a line of facts.md: that is the
    true statement the answer contradicts, not what it said."""
    for a in _answers(conn, ids):
        lines = metrics.wrong_lines(a["grade"])
        said = metrics.said_about(a["text"], lines[0]) if metrics.contradicts(a["grade"]) and lines else ""
        if said:
            return _quoted(_line(said)).rstrip(".")
    return ""


def correction(cfg, action, conn, get=None):
    """One email per cited page that could carry the mistake, at most three -> [{"subject", "body", "to", "read"}].
    A page gets one only when the wrong sentence can be quoted, the page was read and it names you: an email that
    cannot say what is wrong, or goes to a page that never mentions you, is one nobody can act on."""
    me, ids = cfg.brand.name, _ids(action)
    theirs = [c.domain for c in cfg.competitors if c.domain]         # a rival will not correct its own page for you
    pages = [u for u in (action.get("evidence") or {}).get("cited_pages") or []
             if not score.on_site(u, cfg.brand.domain) and not any(score.on_site(u, d) for d in theirs) and _writable(u)]
    if not pages:
        return []
    asked = re.search(r'"(.*)"', action.get("title") or "")
    question, n, said = _quoted(asked.group(1)) if asked else "", _count(action), _said(conn, ids)
    clause = f': {"it says" if n == 1 else "they say"} "{said}"' if said else ""
    wrong = (f"One answer I track gets a fact about {me} wrong{clause}." if n == 1
             else f"{n} of the answers I track get a fact about {me} wrong{clause}." if n else "")
    facts = f"The correct facts are at https://{cfg.brand.domain}." if cfg.brand.domain else ""
    drafts = []
    if not said:
        return []
    for url in pages:
        if len(drafts) == 3:
            break
        page = _read(url, get)
        if not page or not score.brands_in(_line(research._strip(page)), [cfg.brand]):
            continue
        found, title = _contact(page, url), _quoted(_title(page))
        page_ref = f'"{title}" ({url})' if title else f"({url})"
        source = f' is one of the sources AI assistants cite when people ask "{question}".' if question else " is one of the sources AI assistants cite."
        body = _body(found["author"],
                     f"I work on {me}. Your page {page_ref}{source}",
                     " ".join(s for s in (wrong, facts) if s),
                     "If your page says the same, would you update it? I can send a source for anything on the page that mentions us.")
        drafts.append({"subject": f"A correction for {title or score.domain(url)}", "body": body, "to": _who(found), "read": True})
    return drafts


def drafts(conn, cfg, action, get=None):
    """Every email a plan action calls for: one for a listing, up to three for a correction, none for any other action."""
    try:
        if action.get("kind") == "listing":
            one = listing(cfg, action, conn, get)
            return [one] if one else []
        if action.get("kind") == "fix" and (action.get("title") or "").startswith("Correct what AI says"):
            return correction(cfg, action, conn, get)
    except Exception:       # a draft is an extra: a damaged action or store must not break the plan that asks for it
        return []
    return []


def for_action(conn, cfg, action, get=None):
    """The draft for a plan action: the listing email, or the first correction. None for any other action."""
    made = drafts(conn, cfg, action, get)
    return made[0] if made else None


def text(draft):
    """A draft as it is shown and copied: To, Subject, then the body."""
    return f"To: {draft['to'] or 'find the author on the page'}\nSubject: {draft['subject']}\n\n{draft['body']}"
