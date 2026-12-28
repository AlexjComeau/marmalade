"""`marmalade twins`: a plain Markdown copy of each page, for AI bots and agents to read.

An assistant that fetches a page gets a few lines of text inside a lot of markup, menus and scripts. A Markdown twin
is the same page as plain text at the same address with .md on the end (/pricing has /pricing.md, the home page has
/index.md), the convention docs sites and llms.txt use. This writes them:

- from a live site, reading the pages its sitemap lists (`marmalade twins yoursite.com`), into a folder to upload; or
- from your own build (`marmalade twins --from dist`), with no network: each .html file gets its .md beside it, so the
  twins ship with every deploy.

It keeps the page's main content (the <main> or <article>, else the body without menus, footers and scripts), with
its headings, lists, links, tables and code. A page with almost no text without JavaScript is skipped and named: build
its twin from your build folder instead. `--host` prints the setup for your server, and `--check` asks a few twins as
GPTBot to see that they are served as text. In a project, the site audit repeats that check.
"""
import html
import os
import re
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from pathlib import Path

from . import research

PAGE_LIMIT = 5_000_000          # characters of a page read
THIN = 50                       # words: a page with fewer has no text without JavaScript
MOST_PAGES = 1000
SKIP = {"script", "style", "noscript", "svg", "template", "iframe", "button", "select", "textarea", "input", "nav", "footer",
        "aside", "dialog", "canvas", "video", "audio", "object", "embed", "head", "title", "math"}
VOID = {"br", "hr", "img", "input", "meta", "link", "source", "wbr", "area", "base", "col", "param", "track"}
BLOCK = {"p", "div", "section", "article", "main", "header", "figure", "figcaption", "details", "summary", "address", "dl", "dt", "dd",
         "fieldset", "center", "hgroup", "form", "legend"}
OPTIONAL_END = {"p", "li", "dt", "dd", "td", "th", "tr", "option"}     # closed by the next one: never skipped, or an unclosed one hides the rest
# A class or id, as a whole word, that marks a cookie banner, a pop-up or text for screen readers only
NOISE = re.compile(r"(?i)(?:cookie|consent|gdpr)(?:[-_](?:banner|bar|notice|popup|modal|wall))?|modal|popup|newsletter[-_]popup|skip[-_]link|"
                   r"visually[-_]hidden|sr[-_]only|breadcrumbs?")
MARK = "<!-- written by marmalade twins: it rewrites this file -->"     # how a twin is told from a Markdown file of your own


class _Markdown(HTMLParser):
    """HTML -> Markdown, by hand, with the standard library only. It writes blocks (paragraphs, headings, list items,
    quotes, code, tables) and inline marks (bold, italics, code, links, images)."""

    def __init__(self, base):
        super().__init__(convert_charrefs=True)
        self.base = base
        self.blocks = []            # finished blocks as (kind, text), joined with blank lines (list items with one newline)
        self.inline = []            # text of the block being written
        self.prefix = ""            # "## ", "- ", "> " and the like, for the block being written
        self.skip = []              # tags being skipped, innermost last
        self.lists = []             # ["ul" or "ol", count] for each open list
        self.quote = 0
        self.pre = None             # the text of a <pre> being read
        self.links = []             # [href, index in inline, spans blocks] for each open link
        self.table = None           # rows of cells while a table is read
        self.nested = 0             # tables inside a table: their cells are read as text
        self.cell = False
        self.cell_li = False        # a list item already in this cell: the next is set off with "; "

    # ---------------------------------------------------------------- blocks
    def _has_text(self):
        return bool("".join(self.inline).strip())

    def _flush(self):
        text = re.sub(r"[ \t]+", " ", "".join(self.inline)).strip()
        text = re.sub(r" *\n *", "\n", text)
        if text and self.links and self.links[-1][0] and (self.links[-1][1] == 0 or self.links[-1][2]) and "](" not in text:
            text = f"[{text}]({self.links[-1][0]})"           # a link around a heading or a card: the block is the link
        for link in self.links:
            link[1], link[2] = 0, True
        if text:
            quote = "> " * self.quote
            lines = text.split("\n")
            self.blocks.append(("li" if re.match(r"\s*(?:- |\d+\. )", self.prefix) else "p",
                                "\n".join(quote + (self.prefix if i == 0 else " " * len(self.prefix)) + ln for i, ln in enumerate(lines))))
        self.inline, self.prefix = [], ""

    def _block(self):
        """A block starts: finish the one before, unless it holds no text yet (a <p> inside an <li> keeps its bullet)."""
        if self._has_text():
            self._flush()

    def _url(self, href):
        href = html.unescape((href or "").strip())
        if not href or href.startswith(("javascript:", "data:", "#")):
            return ""
        if href.startswith(("mailto:", "tel:")):
            return href
        try:
            return urllib.parse.urljoin(self.base, href).replace(" ", "%20")
        except ValueError:                          # a broken address: keep the text, drop the link
            return ""

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if self.skip:
            if tag not in VOID:
                self.skip.append(tag)
            return
        hidden = tag not in OPTIONAL_END and ("hidden" in a or a.get("aria-hidden") == "true")
        noisy = tag in ("div", "section") and any(NOISE.fullmatch(t) for t in f'{a.get("class") or ""} {a.get("id") or ""}'.split())
        if tag in SKIP or hidden or noisy:
            if tag not in VOID:
                self.skip.append(tag)
            return
        if self.pre is not None:
            ends = "".join(self.pre[-1:]).endswith("\n") or not self.pre
            if tag == "br" or (tag == "span" and "line" in (a.get("class") or "").split() and not ends):
                self.pre.append("\n")          # highlighters wrap each line of code in <span class="line">
            return
        if self.table is not None:
            if tag == "table":
                self.nested += 1
            elif self.nested:
                if tag in ("td", "th", "br", "li", "p", "div"):
                    self.inline.append(" ")
                return
            elif tag == "tr":
                self._end_cell()
                self.table.append([])
                return
            elif tag in ("td", "th"):
                self._end_cell()                # a cell whose end tag was left out, as HTML allows
                if not self.table:
                    self.table.append([])
                self.inline, self.cell, self.cell_li = [], True, False
                return
            elif tag in ("br", "p", "div", "ul", "ol") or re.fullmatch(r"h[1-6]", tag):
                self.inline.append(" ")
                return
            elif tag == "li":
                self.inline.append("; " if self.cell_li else " ")
                self.cell_li = True
                return
        if re.fullmatch(r"h[1-6]", tag):
            self._block()
            self.prefix = "#" * int(tag[1]) + " "
        elif tag in BLOCK:
            self._block()
        elif tag in ("ul", "ol"):
            self._block()
            self.lists.append([tag, int(a["start"]) - 1 if (a.get("start") or "").isdigit() else 0])
        elif tag == "li":
            self._flush()
            depth = max(len(self.lists) - 1, 0)
            kind = self.lists[-1] if self.lists else ["ul", 0]
            if kind[0] == "ol":
                kind[1] += 1
            self.prefix = "  " * depth + (f"{kind[1]}. " if kind[0] == "ol" else "- ")
        elif tag == "blockquote":
            self._flush()
            self.quote += 1
        elif tag == "pre":
            self._flush()
            self.pre = []
        elif tag == "table":
            self._flush()
            self.table = []
        elif tag == "br":
            self.inline.append("\n")
        elif tag == "hr":
            self._flush()
            self.blocks.append(("p", "---"))
        elif tag in ("strong", "b"):
            self.inline.append("**")
        elif tag in ("em", "i"):
            self.inline.append("*")
        elif tag == "code":
            self.inline.append("`")
        elif tag == "a":
            if self.inline and self.inline[-1].endswith(")") and re.search(r"\]\([^)]*\)$", self.inline[-1]):
                self.inline.append(" ")                 # two links side by side stay two words
            self.links.append([self._url(a.get("href")), len(self.inline), False])
        elif tag == "img":
            alt = " ".join((a.get("alt") or "").split()).replace("]", "")
            src = self._url(a.get("src"))
            if alt and src:
                self.inline.append(f"![{alt}]({src})")

    def handle_endtag(self, tag):
        if self.skip:
            if tag == self.skip[-1]:
                self.skip.pop()
            elif tag in self.skip:              # a tag left open inside: close back to it
                del self.skip[self.skip.index(tag):]
            return
        if self.pre is not None:
            if tag == "pre":
                code = "".join(self.pre).strip("\n")
                fence = "````" if "```" in code else "```"
                if code.strip():
                    self.blocks.append(("p", ("> " * self.quote) + f"{fence}\n{code}\n{fence}"))
                self.pre = None
            elif tag in ("div", "p", "li", "tr"):       # a line wrapper inside the code
                self.pre.append("\n")
            return
        if self.table is not None:
            if tag == "table" and self.nested:
                self.nested -= 1
            elif self.nested:
                return
            elif tag in ("td", "th") and self.cell:
                self._end_cell()
                return
            elif tag == "table":
                self._end_cell()
                rows = [r for r in self.table if any(c for c in r)]
                self.table, self.inline, self.cell = None, [], False
                if rows:
                    width = max(len(r) for r in rows)
                    rows = [r + [""] * (width - len(r)) for r in rows]
                    lines = ["| " + " | ".join(rows[0]) + " |", "|" + "---|" * width] + ["| " + " | ".join(r) + " |" for r in rows[1:]]
                    self.blocks.append(("p", "\n".join(lines)))
                return
            elif tag not in ("strong", "b", "em", "i", "code", "a"):
                return
        if re.fullmatch(r"h[1-6]", tag) or tag in BLOCK or tag in ("p", "li"):
            self._flush()
        elif tag in ("ul", "ol"):
            self._flush()
            if self.lists:
                self.lists.pop()
        elif tag == "blockquote":
            self._flush()
            self.quote = max(self.quote - 1, 0)
        elif tag in ("strong", "b"):
            self._close_mark("**")
        elif tag in ("em", "i"):
            self._close_mark("*")
        elif tag == "code":
            self._close_mark("`")
        elif tag == "a" and self.links:
            href, start, spans = self.links.pop()
            text = "".join(self.inline[start:]).strip()
            if href and text and not spans and not text.startswith("!["):
                self.inline[start:] = [f"[{text}]({href})"]

    def _end_cell(self):
        """Finish the cell being read, if there is one."""
        if self.cell:
            if not self.table:
                self.table.append([])
            self.table[-1].append(" ".join("".join(self.inline).split()).replace("|", "\\|"))
            self.inline, self.cell = [], False

    def _close_mark(self, mark):
        """Close a bold, italic or code mark, or drop it when it holds no text."""
        for i in range(len(self.inline) - 1, -1, -1):
            if self.inline[i] == mark:
                inner = "".join(self.inline[i + 1:])
                if inner.strip():
                    lead, body, trail = re.match(r"^(\s*)(.*?)(\s*)$", inner, re.S).groups()
                    self.inline[i:] = [f"{lead}{mark}{body}{mark}{trail}"]
                else:
                    self.inline[i:] = [inner]
                return

    def handle_data(self, data):
        if self.skip:
            return
        if self.pre is not None:
            self.pre.append(data)
        elif self.table is None or self.cell or self.nested:
            self.inline.append(re.sub(r"\s+", " ", data))

    def markdown(self):
        self._flush()
        out, last = [], None
        for kind, b in self.blocks:
            if b.strip():
                out.append(("\n" if kind == "li" and last == "li" else "\n\n") + b if out else b)
                last = kind
        return re.sub(r"\n{3,}", "\n\n", "".join(out)).strip() + "\n"


def _main_part(page):
    """The page's main content: its <main>, else its only <article>, else its <body>. Comments, scripts and styles go
    first, so a <main> written inside one does not count."""
    page = re.sub(r"(?is)<!--.*?-->|<(script|style|template)\b.*?</\1\s*>", " ", page)
    for tag in ("main", "article"):
        found = re.findall(r"(?is)<" + tag + r"\b[^>]*>(.*)</" + tag + r">", page)
        if found and (tag == "main" or len(re.findall(r"(?i)<article\b", page)) == 1):
            return found[0]
    m = re.search(r"(?is)<body\b[^>]*>(.*)", page)
    return m.group(1) if m else page


def to_markdown(page, url):
    """One HTML page -> (markdown, words, title). The twin opens with the page's title as a heading, when its content
    does not already, and its description as a quote; it ends with the address it was made from."""
    title = research._page_title(page)
    about = research._meta_description(page)
    parser = _Markdown(url)
    try:
        parser.feed(_main_part(page))
        parser.close()
    except (AssertionError, ValueError):            # badly broken markup: keep what was read
        pass
    body = parser.markdown()
    words = research.count_words(" ".join(re.findall(r"\w+", body)))
    body = body.strip()
    if not body.startswith("# "):
        body = (f"# {title}\n\n" if title else "") + body
    if about and about not in body:                  # the description as a quote under the first heading
        first, _, rest = body.partition("\n\n") if body.startswith("# ") else ("", "", body)
        body = "\n\n".join(x for x in (first, f"> {about}", rest) if x)
    text = f"{body.strip()}\n\nSource: {url}\n\n{MARK}\n"
    return text, words, title


def twin_path(url_path):
    """A page's address -> its twin's address: /pricing and /pricing/ -> /pricing.md, / -> /index.md."""
    p = urllib.parse.unquote(url_path or "/").split("?")[0].split("#")[0]
    p = p.rstrip("/")
    if p.endswith((".html", ".htm")):
        p = p.rsplit(".", 1)[0]
        p = p[:-len("/index")] if p.endswith("/index") else p
    return (p or "/index") + ".md"


def _safe(out, rel):
    """The file for a twin's address inside `out`, or None when the address would lead outside it."""
    parts = [x for x in rel.strip("/").split("/") if x not in ("", ".")]
    if not parts or ".." in parts or any(len(x) > 150 or "\\" in x or ":" in x or re.search(r"[\x00-\x1f\x7f]", x) for x in parts):
        return None
    target = (Path(out) / Path(*parts)).resolve()
    return target if str(target).startswith(str(Path(out).resolve()) + os.sep) else None


def page_urls(site, get=None, pages=100):
    """A live site's pages, the home page first -> ([url], source). They come from the sitemap, or from the home page's
    links when there is none."""
    get = get or research._get
    host, _, section = site.partition("/")
    base = f"https://{site}".rstrip("/")
    s0, front = get(base + "/")
    s1, robots = get(f"https://{host}/robots.txt")
    s2, sm, _ = research.find_sitemap(base, f"https://{host}", robots if s1 == 200 and not robots.lstrip().startswith("<") else "", get)
    urls = [u for g in research.sitemap_urls(base, sm, get, cap=MOST_PAGES) for u in g] if s2 == 200 else []
    source = "sitemap" if urls else "home page"
    if not urls and s0 == 200:
        urls = research._links(front, base + "/")
    urls = [base + "/"] + [u for u in dict.fromkeys(urls) if u.rstrip("/") != base]
    if section:
        urls = [u for u in urls if urllib.parse.urlsplit(u).path.startswith("/" + section.strip("/"))]
    return urls[:max(1, pages)], source


def _write(target, text, rel, taken):
    """Write a twin, unless another page of this run took the address or a file of your own is there -> the reason it
    was not written, or ""."""
    key = str(target).lower()                   # README.md and readme.md are one file on most Macs and Windows
    if key in taken:
        return "two pages share this twin's address"
    if target.exists():
        try:
            if MARK not in target.read_text(encoding="utf-8", errors="replace"):
                return "a file of your own is there"
        except OSError:
            return "a file of your own is there"
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8", newline="\n")
    except OSError as err:
        return err.strerror or "it could not be written"
    taken.add(key)
    return ""


def from_site(site, out, get=None, pages=100, workers=6):
    """Twins for a live site's pages -> {"written": [{"url", "twin", "file", "words"}], "thin": [url], "failed": [url],
    "source"}."""
    get = get or research._get
    urls, source = page_urls(site, get, pages)
    folder = "/" + site.partition("/")[2].strip("/") if "/" in site.strip("/") else ""
    base = f"https://{site.strip('/')}"
    reasons = {}

    def one(u):
        try:
            status, page = get(u, limit=PAGE_LIMIT)
        except TypeError:                       # a stand-in for research._get that takes no limit
            status, page = get(u)
        return u, status, page
    written, thin, failed, taken = [], [], [], set()
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for u, status, page in pool.map(one, urls):
            if status != 200 or not page or not page.lstrip()[:200].lower().startswith(("<!doctype html", "<html", "<")):
                failed.append(u)
                continue
            text, words, _ = to_markdown(page, u)
            if words < THIN:
                thin.append(u)
                continue
            path = urllib.parse.urlsplit(u).path
            rel = twin_path(path[len(folder):] if folder and (path + "/").startswith(folder + "/") else path)   # relative to a site in a folder
            target = _safe(out, rel)
            why = "its address cannot be a file name" if target is None else _write(target, text, rel, taken)
            if why:
                failed.append(u)
                reasons[u] = why
                continue
            written.append({"url": u, "twin": base + rel, "file": str(target), "words": words})
    return {"written": written, "thin": thin, "failed": failed, "reasons": reasons, "source": source}


def full(written, site):
    """llms-full.txt: every twin in one Markdown file, each under a rule, for an agent that wants the whole site at once.
    `written` is the list `from_site` or `from_build` returns."""
    bodies = []
    for w in written:
        try:
            bodies.append(Path(w["file"]).read_text(encoding="utf-8", errors="replace").replace(MARK, "").strip())
        except OSError:
            continue
    n = len(bodies)
    top = [f"# {site}: {n} page{'s' if n != 1 else ''} as Markdown",
           "Written by `marmalade twins`. Each page starts with its own heading and ends with its address."]
    return "\n\n---\n\n".join(["\n\n".join(top)] + bodies) + "\n"


def from_build(folder, site=None):
    """Twins for a built site on disk: each .html file gets a .md beside it, with no network -> the same dict as
    from_site. `site` makes the Source lines and twin addresses absolute."""
    root = Path(folder).resolve()
    if not root.is_dir():
        raise SystemExit(f"There is no folder {folder}.")
    files = sorted(p for p in root.rglob("*.html") if p.is_file() and not p.is_symlink() and p.name not in ("404.html", "500.html", "200.html")
                   and not any(part.startswith((".", "_")) for part in p.relative_to(root).parts[:-1]))[:MOST_PAGES]
    base = f"https://{site}".rstrip("/") if site else ""
    written, thin, failed, taken, reasons = [], [], [], set(), {}
    for p in files:
        rel_html = "/" + p.relative_to(root).as_posix()
        path = rel_html[:-len("index.html")] if rel_html.endswith("/index.html") else rel_html[:-5] if rel_html.endswith(".html") else rel_html
        url = (base or "") + path
        try:
            page = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            failed.append(url)
            continue
        text, words, _ = to_markdown(page, url if base else path)
        if words < THIN:
            thin.append(url)
            continue
        rel = twin_path(path)
        target = _safe(root, rel)
        why = "its address cannot be a file name" if target is None else _write(target, text, rel, taken)
        if why:
            failed.append(url)
            reasons[url] = why
            continue
        written.append({"url": url, "twin": (base or "") + rel, "file": str(target), "words": words})
    return {"written": written, "thin": thin, "failed": failed, "reasons": reasons, "source": "build folder"}


def twin_url(url, site=""):
    """A page's address -> its twin's address, as `from_site` writes them: relative to the site's folder when `site`
    has one, so the home page of example.com/docs/ has its twin at /docs/index.md."""
    parts = urllib.parse.urlsplit(url)
    folder = "/" + site.partition("/")[2].strip("/") if "/" in site.strip("/") else ""
    path = parts.path[len(folder):] if folder and (parts.path + "/").startswith(folder + "/") else parts.path
    return urllib.parse.urlunsplit((parts.scheme, parts.netloc, urllib.parse.quote(folder + twin_path(path)), "", ""))


def check(twin_urls, get=None, n=3):
    """Ask up to `n` twins as GPTBot -> (ok, detail). A twin counts when it answers 200 with text that is not HTML, sent
    as Markdown or plain text. Only 200, 404 and 410 are answers: ok is None when a twin was refused and none is known
    to be wrong."""
    get = get or research._get
    tried, good, why, refused = 0, 0, [], []
    for u in list(twin_urls)[:n]:
        tried += 1
        seen = {}
        try:
            status, body = get(u, ua=research.BOT_UAS["GPTBot"], into=seen)
        except TypeError:                           # a stand-in for research._get with fewer options
            status, body = get(u)
        kind = (seen.get("content-type") or "").split(";")[0].strip().lower()
        if status not in (200, 404, 410):           # a refusal or an outage: not an answer about the twin
            refused.append(f"{_short(u)} answered {status or 'nothing'}")
        elif status != 200:
            why.append(f"{_short(u)} answers {status or 'nothing'}")
        elif body.lstrip().startswith("<") and MARK not in body[:200]:
            why.append(f"{_short(u)} comes back as a web page, not Markdown")
        elif len(body) < 1500 and MARK not in body and re.search(r"(?i)\b404\b|not found|page (?:does not|doesn't) exist", body[:300]):
            why.append(f"{_short(u)} is a not-found page sent as text")
        elif kind and not (kind.startswith("text/markdown") or kind.startswith("text/plain") or kind == "text/x-markdown"):
            why.append(f"{_short(u)} is sent as {kind}")
        else:
            good += 1
    if not tried:
        return None, "no twins to check"
    if refused and not why:                         # nothing is known to be wrong, and not everything is known
        return None, "could not check: " + "; ".join(refused[:3])
    if good == tried:
        return True, f"GPTBot gets {good} of {tried} twins as text"
    return False, f"{good} of {tried} twins reach GPTBot as text: " + "; ".join((why + refused)[:3])


# ------------------------------------------------------------------ server setups
HOSTS = ("static", "github", "netlify", "cloudflare", "vercel", "nextjs", "nginx")

LINK = '<link rel="alternate" type="text/markdown" href="/pricing.md">'

SETUP = {
    "static": """Upload the twins with your site, each beside its page: /pricing.md next to /pricing. Most hosts send .md files as
text, which is all a bot needs. Check one: curl -sI https://YOURSITE/index.md (look for 200 and text/markdown or text/plain).""",
    "github": """GitHub Pages runs Jekyll, which turns .md files into web pages. For a site you build with something else (a branch of built
files, or an Actions workflow that uploads your build), add an empty file named .nojekyll at the root of what you publish, and
upload the twins beside their pages: Pages then sends them as text/markdown. For a Jekyll site, leave .nojekyll out, as it would
stop your build: publish with an Actions workflow that runs Jekyll, then copies the twins into _site before the upload.""",
    "netlify": """Put the twins in your publish folder, beside their pages. Check what Netlify sends with
curl -sI https://YOURSITE/index.md: text/markdown or text/plain is right.

Optional: give the twin to agents that ask for Markdown, at the page's own address. Save as netlify/edge-functions/twins.js:

export default async (request, context) => {
  if (!(request.headers.get("accept") || "").includes("text/markdown")) return;
  const url = new URL(request.url);
  const path = url.pathname.replace(/\\/$/, "") || "/index";
  if (path.endsWith(".md")) return;
  const twin = await fetch(new URL(path + ".md", url));
  const text = /^text\\/(markdown|plain)/.test(twin.headers.get("content-type") || "");
  return twin.ok && text ? new Response(twin.body, { headers: { "content-type": "text/markdown; charset=utf-8", "vary": "Accept" } }) : undefined;
};
export const config = { path: "/*", excludedPath: ["/*.md", "/*.*"] };""",
    "cloudflare": """Cloudflare Pages: put the twins in your build output, beside their pages, and add a file named _headers there:

/*.md
  Content-Type: text/markdown; charset=utf-8

Optional: give the twin to agents that ask for Markdown, at the page's own address. As functions/_middleware.js:

export async function onRequest({ request, next, env }) {
  const url = new URL(request.url);
  if (!(request.headers.get("accept") || "").includes("text/markdown") || /\\.[a-z0-9]+$/i.test(url.pathname)) return next();
  const twin = await env.ASSETS.fetch(new URL((url.pathname.replace(/\\/$/, "") || "/index") + ".md", url));
  const text = /^text\\/(markdown|plain)/.test(twin.headers.get("content-type") || "");
  return twin.ok && text ? new Response(twin.body, { headers: { "content-type": "text/markdown; charset=utf-8", "vary": "Accept" } }) : next();
}""",
    "vercel": """Put the twins in your output (public/ for most frameworks), beside their pages, and add to vercel.json:

{ "headers": [ { "source": "/(.*)\\\\.md", "headers": [ { "key": "Content-Type", "value": "text/markdown; charset=utf-8" } ] } ] }""",
    "nextjs": """Put the twins in public/, beside where their pages live: public/pricing.md for /pricing. Next.js serves them as they are.

Optional: give the twin to agents that ask for Markdown, at the page's own address. As middleware.ts (src/middleware.ts with a src folder;
Next.js 16 names the file proxy.ts and the function proxy):

import { NextResponse, type NextRequest } from "next/server";
export async function middleware(req: NextRequest) {
  if (!(req.headers.get("accept") || "").includes("text/markdown")) return NextResponse.next();
  const path = req.nextUrl.pathname.replace(/\\/$/, "") || "/index";
  const twin = await fetch(new URL(path + ".md", req.url));
  if (!twin.ok || !/^text\\/(markdown|plain)/.test(twin.headers.get("content-type") || "")) return NextResponse.next();
  return new NextResponse(twin.body, { headers: { "content-type": "text/markdown; charset=utf-8", "vary": "Accept" } });
}
export const config = { matcher: ["/((?!_next|api|.*\\\\..*).*)"] };""",
    "nginx": """Upload the twins beside their pages in your web root, and send .md as Markdown. In the server block:

location ~ \\.md$ {
    types { }
    default_type "text/markdown; charset=utf-8";
    try_files $uri =404;
}

Then reload: sudo nginx -t && sudo nginx -s reload""",
}


def setup_text(host):
    """The setup for one host, plus the link tag each page should carry."""
    return (SETUP[host] + "\n\nOn each page, point to its twin in the <head>, so a reader that finds the page finds the text too:\n"
            + LINK.replace("/pricing.md", "/THIS-PAGE.md"))


def _short(u):
    """An address without its scheme, or a path from a build folder as it is."""
    return research._short(u) if "://" in u else u


def text(res, out=None, host=None):
    """What `twins` did, as plain lines."""
    w = res["written"]
    lines = [f"Wrote {len(w)} twin{'s' if len(w) != 1 else ''} from the {res['source']}" + (f" into {out}/" if out else ", each beside its page") + "."]
    if w:
        words = sorted(x["words"] for x in w)
        lines.append(f"Each holds the page's main text. A typical one has {words[len(words) // 2]:,} words.")
    if res["thin"]:
        lines.append(f"Skipped {len(res['thin'])} with almost no text before JavaScript runs, so a bot sees little there too: "
                     + ", ".join(_short(u) for u in res["thin"][:5]) + ("..." if len(res["thin"]) > 5 else "")
                     + (". They draw their text with JavaScript: prerender them, or write their twins by hand." if res["source"] == "build folder"
                        else ". Make their twins from your build folder with --from."))
    if res["failed"]:
        why = res.get("reasons") or {}
        own = any("of your own" in r for r in why.values())
        lines.append(f"Did not write {len(res['failed'])}: " + "; ".join(f"{_short(u)} ({why[u]})" if u in why else f"{_short(u)} (it could not be read)"
                                                                         for u in res["failed"][:5])
                     + (f"; and {len(res['failed']) - 5} more" if len(res["failed"]) > 5 else "")
                     + "." + (" A file of your own is never overwritten: only a twin this wrote is replaced." if own else ""))
    if w:
        lines += ["", setup_text(host or "static"), "",
                  "Once they are live, `marmalade twins --check` (or the site audit, in a project) asks a few as GPTBot."]
    return "\n".join(lines)
