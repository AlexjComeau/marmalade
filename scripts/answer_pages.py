"""Build the Pages site: the home page, the docs (docs/*.md, AGENTS.md, CONTRIBUTING.md), the answer pages
(pages/*.md), a guides page, a Markdown twin per page, sitemap.xml, llms.txt and llms-full.txt. Standard library only;
the workflow runs it after it has copied the demo report to demo/ and the real example to posthog/.

    python scripts/answer_pages.py [OUT]                                   # OUT defaults to site/
    python scripts/answer_pages.py OUT --base http://localhost:8765/       # to preview it on your machine
"""
import argparse
import datetime
import html
import json
import posixpath
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGES = ROOT / "pages"
BASE = "https://alexjcomeau.github.io/marmalade/"
REPO = "https://github.com/AlexjComeau/marmalade"
PYPI = "https://pypi.org/project/marmalade-ai/"
SAME_AS = [REPO, PYPI,
           "https://registry.modelcontextprotocol.io/v0/servers?search=io.github.AlexjComeau/marmalade",
           "https://glama.ai/mcp/servers/AlexjComeau/marmalade"]
AUTHOR = "Alex Comeau"
PERSON = {"@type": "Person", "name": AUTHOR, "url": "https://github.com/AlexjComeau"}
FAQ_HEADINGS = ("frequently asked questions", "faq", "questions people also ask")
OUTSIDE_DOCS = {"AGENTS.md": "agents", "CONTRIBUTING.md": "contributing"}     # rendered under docs/ with the rest
NOT_DOCS = ("docs/pypi.md",)                       # the PyPI long description: a second pitch, not a doc
DESCRIPTIONS = {                                   # these three open on notes to whoever edits them
    "docs/commands.md": "Every Marmalade command, what it does and the options it takes.",
    "AGENTS.md": "The steps your coding agent follows to set Marmalade up for your site, starting with what is free.",
    "CONTRIBUTING.md": "How to report a new AI bot, add a question pack or send a fix to Marmalade.",
}
IMAGES = (".svg", ".png", ".gif", ".jpg")
e = html.escape


def front(text):
    """Split '---' front matter from the body -> (dict, body)."""
    if not text.startswith("---\n"):
        raise ValueError("a page must start with front matter")
    head, body = text[4:].split("\n---\n", 1)
    meta = {}
    for line in head.splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            meta[k.strip()] = v.strip()
    for k in ("title", "description", "updated"):
        if not meta.get(k):
            raise ValueError(f"front matter needs {k}")
    return meta, body.strip() + "\n"


def address(rel):
    """A source file in the repo -> the path of its page under the site's root, or None when it has no page."""
    if rel == "docs/README.md":
        return "docs"
    if rel in OUTSIDE_DOCS:
        return f"docs/{OUTSIDE_DOCS[rel]}"
    if re.fullmatch(r"(docs|pages)/[\w-]+\.md", rel) and rel not in NOT_DOCS and (ROOT / rel).exists():
        return rel.removeprefix("pages/")[:-3]
    return None


def link(href, src, twin=False):
    """A link as written in the source file `src` -> where it goes from the site: another page (or its Markdown twin),
    a copied image, or the file on GitHub."""
    if href.startswith(f"{REPO}/blob/main/docs/"):
        href, src = href.removeprefix(f"{REPO}/blob/main/"), ""
    if re.match(r"[a-z][a-z0-9+.-]*:|#|//", href, re.I):
        return href
    path, mark, anchor = href.partition("#")
    rel = posixpath.normpath(posixpath.join(posixpath.dirname(src), path))
    page_at = address(rel)
    if page_at:
        url = BASE + page_at + (".md" if twin else "/")
    elif rel.endswith(IMAGES):
        url = BASE + rel
    else:
        url = f"{REPO}/{'tree' if (ROOT / rel).is_dir() else 'blob'}/main/{rel}"
    return url + mark + anchor


def inline(s, src="pages/"):
    """Inline Markdown -> HTML: code, images, links, bare addresses, bold, italics. Text is escaped."""
    kept = []

    def keep(markup):
        kept.append(markup)
        return f"\x00{len(kept) - 1}\x00"

    s = re.sub(r"(`+)(.+?)\1", lambda m: keep(f"<code>{e(m[2].strip())}</code>"), s)
    s = e(s, quote=False)
    s = re.sub(r"!\[([^\]]*)\]\(([^)\s]+)\)", lambda m: keep(f'<img src="{e(link(m[2], src))}" alt="{e(m[1])}">'), s)
    s = re.sub(r"\[((?:[^\[\]]|\[[^\]]*\])+)\]\(([^)\s]+)\)",
               lambda m: keep(f'<a href="{e(link(html.unescape(m[2]), src))}">') + m[1] + keep("</a>"), s)
    s = re.sub(r"(?<![\w/=])https?://[^\s<\x00]*[^\s<\x00.,;:)\"']", lambda m: keep(f'<a href="{m[0]}">{m[0]}</a>'), s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"(?<![\w*])\*([^*\s][^*]*)\*(?![\w*])", r"<em>\1</em>", s)
    while "\x00" in s:
        s = re.sub(r"\x00(\d+)\x00", lambda m: kept[int(m[1])], s)
    return s


def plain(s):
    """Inline Markdown -> its words alone."""
    return re.sub(r"\[((?:[^\[\]]|\[[^\]]*\])+)\]\([^)]+\)", r"\1", s).replace("**", "").replace("`", "")


ITEM = re.compile(r"( *)([-*]|\d+\.)( +)(.*)")
BLOCK_START = re.compile(r"#{1,6} |\s*(\||```|>|[-*] |1\. |<(p|picture|div|img|details|!--)\b)")


def indent(line):
    return len(line) - len(line.lstrip())


def alone(markup):
    """A line that is one piece of code, such as a command's usage -> a block that scrolls instead of breaking mid-flag."""
    return re.sub(r"\A<code>([^<]*)</code>\Z", r'<code class="usage" tabindex="0">\1</code>', markup)


class Renderer:
    """The Markdown the pages and docs use -> HTML: headings, fenced code, tables, nested lists, quotes and the HTML
    blocks the docs keep images in. It collects the questions and answers of an FAQ section on the way."""

    def __init__(self, src):
        self.src, self.faq, self.in_faq, self.question, self.ids = src, [], False, False, {}

    def answer(self, text):
        if self.in_faq and self.question:
            self.faq[-1][1] = f"{self.faq[-1][1]} {text}".strip()

    def heading(self, level, text):
        slug = re.sub(r"[^\w\- ]", "", plain(text).lower()).replace(" ", "-")        # the anchor GitHub gives it
        seen = self.ids.get(slug, 0)
        self.ids[slug] = seen + 1
        if level == 2:
            self.in_faq, self.question = text.lower() in FAQ_HEADINGS, False
        if level == 3 and self.in_faq:
            self.question = True
            self.faq.append([text, ""])
        return f'<h{level} id="{slug}{f"-{seen}" if seen else ""}">{alone(inline(text, self.src))}</h{level}>'

    def table(self, lines):
        rows = []
        for line in lines:
            held = re.sub(r"`[^`]*`|\\\|", lambda m: m[0].replace("\\|", "|").replace("|", "\x01"), line.strip())
            cells = [c.strip().replace("\x01", "|") for c in held.strip("|").split("|")]
            if not all(re.fullmatch(r":?-+:?", c) for c in cells):
                rows.append(cells)
        cell = lambda tag, row: "<tr>" + "".join(f"<{tag}>{inline(c, self.src)}</{tag}>" for c in row) + "</tr>"
        return (f'<div class="table"><table><thead>{cell("th", rows[0])}</thead><tbody>'
                + "".join(cell("td", r) for r in rows[1:]) + "</tbody></table></div>")

    def blocks(self, lines, top=True, tight=False):
        out, i, n = [], 0, len(lines)
        while i < n:
            line = lines[i]
            bare = line.lstrip()
            if not bare:
                i += 1
            elif bare.startswith("```"):
                fence, j = re.match(r"`+", bare)[0], i + 1
                while j < n and not lines[j].lstrip().startswith(fence):
                    j += 1
                code = "\n".join(x[min(indent(x), indent(line)):] for x in lines[i + 1:j])
                out.append(f'<pre tabindex="0"><code>{e(code)}</code></pre>')
                self.answer(" ".join(code.split()))          # a command in an FAQ answer stays in the answer engines read
                i = j + 1
            elif top and (m := re.match(r"(#{1,6}) (.+)", line)):
                out.append(self.heading(len(m[1]), m[2].strip()))
                i += 1
            elif bare.startswith("<!--"):
                while i < n and "-->" not in lines[i]:
                    i += 1
                i += 1
            elif re.match(r"<(p|picture|div|img|details)\b", bare):
                j = i
                while j < n and lines[j].strip():
                    j += 1
                out.append(re.sub(r'\b(src|srcset|href)="([^"]*)"', lambda m: f'{m[1]}="{e(link(m[2], self.src))}"', "\n".join(lines[i:j])))
                i = j
            elif bare.startswith(">"):
                j = i
                while j < n and lines[j].lstrip().startswith(">"):
                    j += 1
                quoted = [re.sub(r"^\s*> ?", "", x) for x in lines[i:j]]
                out.append(f"<blockquote>{self.blocks(quoted, top=False)}</blockquote>")
                i = j
            elif bare.startswith("|"):
                j = i
                while j < n and lines[j].lstrip().startswith("|"):
                    j += 1
                out.append(self.table(lines[i:j]))
                i = j
            elif ITEM.match(line):
                markup, i = self.list(lines, i)
                out.append(markup)
            else:
                j = i + 1
                while j < n and lines[j].strip() and not BLOCK_START.match(lines[j]):
                    j += 1
                text = " ".join(x.strip() for x in lines[i:j])
                out.append(inline(text, self.src) if tight else f"<p>{alone(inline(text, self.src))}</p>")
                self.answer(text)
                i = j
        return "\n".join(out)

    def list(self, lines, i):
        """The list that starts at lines[i] -> (HTML, the line after it). An item is rendered like a page of its own, so
        a code block or a list inside it works."""
        first = ITEM.match(lines[i])
        margin, ordered = first[1], first[2][0].isdigit()

        def sibling(k):
            m = ITEM.match(lines[k]) if k < len(lines) else None
            return m if m and m[1] == margin and m[2][0].isdigit() == ordered else None

        def next_text(k):
            while k < len(lines) and not lines[k].strip():
                k += 1
            return k

        items = []
        while m := sibling(i):
            pad, item = len(m[1] + m[2] + m[3]), [m[4]]
            i += 1
            while i < len(lines):
                line = lines[i]
                if not line.strip():
                    k = next_text(i)
                    if k == len(lines) or indent(lines[k]) <= len(margin):
                        break
                    item.append("")
                elif indent(line) > len(margin):
                    item.append(line[min(indent(line), pad):])
                elif item[-1] and not BLOCK_START.match(line) and not ITEM.match(line):
                    item.append(line)
                else:
                    break
                i += 1
            items.append(item)
            if sibling(next_text(i)):
                i = next_text(i)
        tag = "ol" if ordered else "ul"
        start = f' start="{first[2][:-1]}"' if ordered and first[2] != "1." else ""
        markup = f"<{tag}{start}>" + "".join(f"<li>{self.blocks(x, top=False, tight='' not in x)}</li>" for x in items) + f"</{tag}>"
        return markup, i


def markdown(body, src="pages/"):
    """Markdown -> (HTML, [(question, answer text)] from the FAQ section)."""
    r = Renderer(src)
    markup = r.blocks(body.splitlines())
    return markup, [(q, plain(a)) for q, a in r.faq]


def twin_links(body, src):
    """A source file's Markdown with its links made absolute, to the twins of the pages they name. Code is left alone."""
    out, fenced = [], False
    for line in body.splitlines():
        if line.lstrip().startswith("```"):
            fenced = not fenced
        elif not fenced:
            line = re.sub(r"\]\(([^)\s]+)\)", lambda m: f"]({link(m[1], src, twin=True)})", line)
            line = re.sub(r'\b(src|srcset|href)="([^"]*)"', lambda m: f'{m[1]}="{link(m[2], src, twin=True)}"', line)
        out.append(line)
    return "\n".join(out) + "\n"


CSS = """
:root{--o:#E26F00;--peel:#A84A00;--ink:#1C1410;--paper:#FFF8EB;--mute:#6B5B4F;--line:#EADFCC;--card:#FFFDF8}
@media (prefers-color-scheme:dark){:root{--ink:#F5EBDD;--paper:#17110D;--mute:#B9A894;--line:#3A2D22;--card:#1F1712;--peel:#F08A2A}}
*{box-sizing:border-box}html{-webkit-text-size-adjust:100%}
body{margin:0;background:var(--paper);color:var(--ink);font:17px/1.65 -apple-system,BlinkMacSystemFont,"Segoe UI",Helvetica,Arial,sans-serif;-webkit-font-smoothing:antialiased;overflow-wrap:break-word}
header,main,footer{max-width:760px;margin:0 auto;padding:0 22px}
header{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:8px 20px;padding-top:22px;padding-bottom:6px}
header a{color:var(--ink);text-decoration:none;font-size:14px}header .logo{color:var(--o);display:flex}
.logo svg{height:26px;width:auto}header nav{display:flex;flex-wrap:wrap;gap:4px 18px}header nav a{color:var(--mute)}header nav a:hover{color:var(--ink)}
:focus-visible{outline:2px solid var(--o);outline-offset:3px;border-radius:3px}
h1{font-size:clamp(30px,5vw,42px);line-height:1.15;letter-spacing:-.02em;margin:34px 0 10px}
h2{font-size:24px;line-height:1.25;margin:40px 0 8px;letter-spacing:-.01em}h3{font-size:18px;margin:26px 0 4px}h4{font-size:16px;margin:22px 0 4px}
.meta{color:var(--mute);font-size:14px;margin:0 0 26px}a{color:var(--peel)}
code{font:14px/1.4 ui-monospace,SFMono-Regular,Menlo,monospace;background:var(--card);border:1px solid var(--line);border-radius:5px;padding:1px 5px}
.usage{display:block;white-space:pre;overflow-x:auto;overflow-wrap:normal}
pre{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:14px 16px;overflow-x:auto}pre code{border:0;padding:0;background:none;overflow-wrap:normal}
img{max-width:100%;height:auto}blockquote{margin:16px 0;padding:0 0 0 16px;border-left:3px solid var(--line);color:var(--mute)}
.table{overflow-x:auto;margin:18px 0}table{border-collapse:collapse;width:100%;font-size:15px}
th,td{text-align:left;vertical-align:top;padding:9px 10px;border-bottom:1px solid var(--line);overflow-wrap:normal}th{font-weight:650;border-bottom:2px solid var(--o)}
@media (max-width:640px){table{font-size:14px}th:first-child,td:first-child{position:sticky;left:0;background:var(--paper);min-width:110px;max-width:42vw;overflow-wrap:anywhere}}
ul,ol{padding-left:22px}li{margin:4px 0}
.more{border-top:1px solid var(--line);margin-top:48px;padding-top:18px}.more ul{list-style:none;padding:0}
footer{color:var(--mute);font-size:14px;padding-top:26px;padding-bottom:40px;margin-top:24px}footer a{color:var(--mute)}
.cards{list-style:none;padding:0}.cards li{border:1px solid var(--line);background:var(--card);border-radius:12px;padding:14px 16px;margin:12px 0}
.cards a{font-weight:650;text-decoration:none;color:var(--ink)}.cards p{margin:4px 0 0;color:var(--mute);font-size:15px}
.home h1{font-size:clamp(34px,6vw,52px);margin-top:52px;max-width:15em;text-wrap:balance}.home h1+p{font-size:20px;line-height:1.55}.home h1+p strong{font-weight:500}.home h2{margin-top:56px}
.paste{display:flex;gap:10px;align-items:stretch;margin:14px 0 18px}.paste pre{flex:1;margin:0;white-space:pre-wrap;border-color:var(--o);min-width:0}
.paste button{font:600 15px/1 inherit;font-family:inherit;color:var(--ink);background:var(--card);border:1px solid var(--line);border-radius:10px;padding:0 18px;min-height:44px;cursor:pointer}
.paste button:hover{border-color:var(--o)}.paste button[hidden]{display:none}
.shot{display:block;margin:18px 0;border:1px solid var(--line);border-radius:12px;overflow:hidden}
.shot img{display:block;width:100%;aspect-ratio:1100/760;object-fit:cover;object-position:top}
@media (max-width:640px){.paste{flex-direction:column}.shot img{aspect-ratio:1100/1150}
.home table,.home tbody,.home tr,.home td{display:block}.home thead{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%)}
.home td{border:0;padding:2px 0}.home td:first-child{position:static;max-width:none;padding-top:12px}.home td:last-child{border-bottom:1px solid var(--line);padding-bottom:12px}}
.docs header,.docs footer{max-width:1100px}.layout{max-width:1100px;margin:0 auto;display:grid;grid-template-columns:250px minmax(0,1fr)}
.layout main{grid-column:2;grid-row:1;width:100%;margin:0;max-width:804px}
.side{grid-column:1;grid-row:1;padding:30px 0 0 22px;font-size:14px;line-height:1.45}.side p{font-weight:650;margin:22px 0 6px}
.side ul{list-style:none;padding:0;margin:0}.side li{margin:0}.side a{display:block;padding:4px 8px;margin-left:-8px;color:var(--mute);text-decoration:none;border-radius:6px}
.side a:hover{color:var(--ink)}.side a[aria-current]{color:var(--ink);font-weight:650;background:var(--card);box-shadow:inset 2px 0 0 var(--o)}
.jump{display:block;font-size:14px;margin:18px 0 0}
@media (min-width:861px){.jump:not(:focus){position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%)}}
@media (max-width:860px){.layout{display:block}.layout main{max-width:760px;margin:0 auto}.side{padding:18px 22px 0;margin:36px auto 0;max-width:760px;border-top:1px solid var(--line)}.jump+h1{margin-top:12px}}
"""


def logo():
    sys.path.insert(0, str(ROOT))
    from marmalade.report import LOGO_PATHS, LOGO_W
    return f'<svg viewBox="0 0 {LOGO_W} 148" role="img" aria-label="Marmalade">{LOGO_PATHS}</svg>'


def data(*graph):
    """schema.org objects -> the script tag that carries them."""
    ld = graph[0] if len(graph) == 1 else {"@graph": list(graph)}
    ld = json.dumps({"@context": "https://schema.org", **ld}, ensure_ascii=False).replace("</", "<\\/")
    return f'<script type="application/ld+json">{ld}</script>'


def shell(title, description, path, body, extra_head="", kind="article", body_class="", side=""):
    """One page of the site. `path` is its address under the root: "" for the home page, else "guides", "docs/faq"."""
    url = BASE + (f"{path}/" if path else "")
    main = f"<main>{body}</main>"
    if side:
        main = f'<div class="layout">{main}{side}</div>'
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(title)}</title><meta name="description" content="{e(description)}"><link rel="canonical" href="{url}">
<meta property="og:title" content="{e(title)}"><meta property="og:description" content="{e(description)}"><meta property="og:url" content="{url}">
<meta property="og:site_name" content="Marmalade"><meta property="og:type" content="{kind}"><meta property="og:image" content="{BASE}social-preview.png"><meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="{BASE}favicon.svg" type="image/svg+xml"><link rel="alternate" type="text/markdown" href="{BASE}{path or "index"}.md">{extra_head}
<style>{CSS}</style></head><body{f' class="{body_class}"' if body_class else ""}>
<header><a class="logo" href="{BASE}">{logo()}</a><nav aria-label="Site"><a href="{BASE}docs/">Docs</a><a href="{BASE}guides/">Guides</a><a href="{BASE}demo/">Demo report</a><a href="{REPO}">GitHub</a></nav></header>
{main}
<footer>Marmalade is free and open source (MIT), by {AUTHOR}. <a href="{REPO}">Code on GitHub</a>. <a href="{BASE}{path or "index"}.md">This page in Markdown</a>.</footer>
</body></html>
"""


def write(out, path, doc, twin):
    """A page and its Markdown twin: path/index.html and path.md (index.html and index.md for the home page)."""
    (out / path).mkdir(parents=True, exist_ok=True)
    (out / path / "index.html").write_text(doc, encoding="utf-8")
    (out / f"{path or 'index'}.md").write_text(twin, encoding="utf-8")


AGENT_LINE = "Set up Marmalade for mysite.com from github.com/AlexjComeau/marmalade"
HOME_TITLE = "Marmalade - free, open source AI visibility tracker"
HOME_DESCRIPTION = ("Marmalade is a free, open source AI visibility tracker. See which brands AI assistants recommend to your "
                    "buyers, and what to write or fix so they name you too.")
APP = {"@type": "SoftwareApplication", "name": "Marmalade", "url": BASE, "description": HOME_DESCRIPTION,
       "applicationCategory": "BusinessApplication", "operatingSystem": "macOS, Linux, Windows",
       "license": "https://opensource.org/licenses/MIT", "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"},
       "author": PERSON, "sameAs": SAME_AS}
HOME = """# Stop paying hundreds for AEO / GEO.

**Marmalade is a free, open source AI visibility tracker: it asks ChatGPT, Gemini, Perplexity and four other AI engines the questions your buyers ask, shows you which brands they recommend, and ranks what to write or fix so they name you too.**

## Hand it to your agent

Paste one line into Claude Code, Codex, Cursor or any coding agent:

```text
{line}
```

About 15 minutes later, for $0, your agent comes back with:

| What you get | What it tells you |
| - | - |
| **An AI-readiness score, with its fixes** | Up to 19 checks of whether AI bots can reach and read your site, one score out of 100 and where it sits among startup sites, and a draft of every fix it can write, with a checklist that ends in one pull request |
| **An identity check** | Whether your home page tells an engine which company you are, the sites that share your name, and the JSON-LD to paste |
| **A draft llms.txt** | The plain index of your key pages that agents read first, drafted from your sitemap |
| **Markdown twins** | A Markdown copy of each page, the text AI bots read most easily |
| **A first look** | Ten of your buyers' questions, asked through the coding agent you already have, and a report of who gets named |
| **The plan** | What to write or fix first, ranked by how many answers each action touches |

No account, no card and no key. The first look needs Claude Code, Codex or Gemini CLI signed in on your machine. It runs on the plan you have with it, so your agent asks before it starts. Its answers come from the agent's own model, which can differ from what the ChatGPT app shows, and the report labels them that way. A site that shows no text before JavaScript runs gets that fix first, and its Markdown twins after. Add a key when you want the apps' own answers. Your agent follows [the runbook](AGENTS.md), step by step.

## Three ways to ask

There is no Marmalade account, and you can mix all three in one project.

| How it asks | What answers | What it costs |
| - | - | - |
| **Your coding agent**: Claude Code, Codex or Gemini CLI | the agent's own model, from what it knows | nothing beyond your plan, no key |
| **Your router key**: OpenRouter or your own | any model by API | your router's prices |
| **A [Treg](https://treg.to) key** | the apps buyers use: ChatGPT, Gemini, Perplexity, Google AI Mode and AI Overviews, Copilot, Claude | per answer, most under a cent |

Only a Treg key reaches the apps themselves, so the report keeps a coding agent's answers apart ([what each way measures](docs/own-key.md)). With a Treg key, 50 questions on six engines every week cost about $4.80 a month.

## What the report looks like

This is the demo report. Lumen and its competitors are made up.

{shot}

[Open the demo report](demo/), or read [a real report on PostHog](posthog/), which took 118 answers from five engines and cost 20 cents.

## Run it yourself

It needs Python 3.12 or newer and no other dependencies.

```bash
pipx install marmalade-ai
marmalade demo --open
marmalade audit yoursite.com
```

The demo opens a report built from made-up data. The audit scores your site out of 100 for how well AI bots can read it, and needs no key and no project.

## Read more

- [Documentation](docs/README.md)
- [Guides](guides/): short answers about AI visibility tracking
- [The runbook for AI agents](AGENTS.md)
- [Marmalade on GitHub]({repo})
- [Marmalade on PyPI]({pypi})
"""
SHOT_ALT = "The demo report for a made-up brand: visibility 41%, citation share 24%, average position 1.8, and the three actions to take first."
COPY = """<button type="button" id="copy" aria-live="polite" hidden>Copy</button></div>
<script>var b=document.getElementById("copy"),l=document.getElementById("line");if(navigator.clipboard){b.hidden=false;b.onclick=function(){navigator.clipboard.writeText(l.textContent).then(function(){b.textContent="Copied"},function(){var r=document.createRange();r.selectNodeContents(l);var s=getSelection();s.removeAllRanges();s.addRange(r);b.textContent="Selected"})}}</script>"""


def home(out):
    """The home page. Its words follow the first screen of README.md."""
    def source(shot, demo, posthog, guides):
        return (HOME.replace("{line}", AGENT_LINE).replace("{repo}", REPO).replace("{pypi}", PYPI).replace("{shot}", shot)
                .replace("(demo/)", f"({demo})").replace("(posthog/)", f"({posthog})").replace("(guides/)", f"({guides})"))

    shot = (f'<a class="shot" href="{BASE}demo/"><picture><source media="(prefers-color-scheme: dark)" srcset="{BASE}docs/report-dark.png">'
            f'<img src="{BASE}docs/report-light.png" width="1100" height="2518" alt="{SHOT_ALT}"></picture></a>')
    content, _ = markdown(source("SHOT", f"{BASE}demo/", f"{BASE}posthog/", f"{BASE}guides/"), src="")
    content = content.replace("<p>SHOT</p>", shot).replace("AEO / GEO", "AEO\u00a0/\u00a0GEO")       # never break the pair over two lines
    content = content.replace(f'<pre tabindex="0"><code>{e(AGENT_LINE)}</code></pre>',
                              f'<div class="paste"><pre><code id="line">{e(AGENT_LINE)}</code></pre>{COPY}')
    twin = twin_links(source(f"![{SHOT_ALT}]({BASE}docs/report-light.png)", f"{BASE}demo.md", f"{BASE}posthog.md", f"{BASE}guides.md"), "")
    write(out, "", shell(HOME_TITLE, HOME_DESCRIPTION, "", content, data(APP), kind="website", body_class="home"), twin)


def doc_groups(sources):
    """The docs nav, grouped as docs/README.md groups them -> [(heading, [(title, source file)])]. A doc it does not
    list goes under "More"."""
    groups, listed = [], {"docs/README.md"}
    for line in (ROOT / "docs" / "README.md").read_text(encoding="utf-8").splitlines():
        if m := re.fullmatch(r"\*\*(.+?)\*\*\s*", line):
            groups.append((m[1], []))
        elif groups and (m := re.match(r"- \[([^\]]+)\]\(([^)#]+)", line)):
            rel = posixpath.normpath(f"docs/{m[2]}")
            if rel in sources:
                groups[-1][1].append((m[1], rel))
                listed.add(rel)
    rest = [(first_heading(rel), rel) for rel in sources if rel not in listed]
    return groups + ([("More", rest)] if rest else [])


def first_heading(rel):
    m = re.search(r"(?m)^# (.+)", (ROOT / rel).read_text(encoding="utf-8"))
    return plain(m[1]) if m else Path(rel).stem


def summary(body, limit=160):
    """A doc's first paragraph, cut at a word, for its description."""
    for block in re.split(r"\n\s*\n", body):
        if not re.match(r"\s*([#<>|`]|[-*] |\d+\. )", block):
            text = plain(" ".join(block.split()))
            return text if len(text) <= limit else text[:limit - 3].rsplit(" ", 1)[0].rstrip(",:;.") + "..."
    return ""


def side_nav(groups, current):
    """The list of docs beside a doc, with the page you are on marked."""
    def item(label, rel):
        here = ' aria-current="page"' if rel == current else ""
        return f'<li><a href="{BASE}{address(rel)}/"{here}>{e(label)}</a></li>'

    return (f'<nav class="side" id="all-docs" aria-label="Documentation"><ul>{item("All docs", "docs/README.md")}</ul>'
            + "".join(f"<p>{e(h)}</p><ul>{''.join(item(*x) for x in items)}</ul>" for h, items in groups) + "</nav>")


def docs(out):
    """Every doc as a page under docs/ -> [(address, title)] in nav order."""
    found = [p.relative_to(ROOT).as_posix() for p in sorted((ROOT / "docs").glob("*.md"))]
    sources = [rel for rel in found if rel not in NOT_DOCS] + list(OUTSIDE_DOCS)
    groups = doc_groups(sources)
    ordered = [("Documentation", "docs/README.md")] + [x for _, items in groups for x in items]
    for _, rel in ordered:
        body = (ROOT / rel).read_text(encoding="utf-8")
        path, title = address(rel), first_heading(rel)
        content = '<a class="jump" href="#all-docs">All docs</a>' + markdown(body, rel)[0]
        page_title = "Marmalade documentation" if path == "docs" else f"{title} - Marmalade docs"
        doc = shell(page_title, DESCRIPTIONS.get(rel) or summary(body) or title, path, content, body_class="docs", side=side_nav(groups, rel))
        write(out, path, doc, twin_links(body, rel))
    return [(address(rel), title) for title, rel in ordered]


def page(path, pages):
    meta, body = front(path.read_text(encoding="utf-8"))
    slug = path.stem
    url = f"{BASE}{slug}/"
    content, faq = markdown(body, f"pages/{path.name}")
    day = datetime.date.fromisoformat(meta["updated"])
    graph = [{"@type": "TechArticle", "headline": meta["title"], "description": meta["description"], "dateModified": day.isoformat(),
              "author": PERSON, "about": APP, "mainEntityOfPage": url}]
    if faq:
        graph.append({"@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faq if a]})
    others = "".join(f'<li><a href="{BASE}{p.stem}/">{e(m["title"])}</a></li>' for p, m in pages if p.stem != slug)
    body_html = (f'<h1>{inline(meta["title"])}</h1><p class="meta">Updated {day.day} {day:%B %Y} · by {AUTHOR}, who builds Marmalade · '
                 f'<a href="{BASE}{slug}.md">Markdown</a></p>{content}' + (f'<div class="more"><h2>More answers</h2><ul>{others}</ul></div>' if others else ''))
    twin = (f"# {meta['title']}\n\nUpdated {meta['updated']}. By {AUTHOR}, who builds Marmalade. {url}\n\n"
            + twin_links(body, f"pages/{path.name}"))
    return slug, meta, shell(meta["title"], meta["description"], slug, body_html, data(*graph)), twin


GUIDES_INTRO = "Short answers about tracking what AI assistants say about your brand, with Marmalade."


def guides(out, built):
    cards = "".join(f'<li><a href="{BASE}{s}/">{e(m["title"])}</a><p>{e(m["description"])}</p></li>' for s, m in built)
    doc = shell("Marmalade guides: tracking what AI answers say about you",
                "Short answers about AI visibility tracking with Marmalade, the free open source tracker.", "guides",
                f'<h1>Guides</h1><p class="meta">{GUIDES_INTRO}</p><ul class="cards">{cards}</ul>')
    twin = f"# Marmalade guides\n\n{GUIDES_INTRO}\n\n" + "".join(f"- [{m['title']}]({BASE}{s}.md): {m['description']}\n" for s, m in built)
    write(out, "guides", doc, twin)


def report_twins(out):
    """The two report pages the workflow copies in get twins too, made the way `marmalade twins` makes them. The link
    to the twin is the only change to the report."""
    sys.path.insert(0, str(ROOT))
    from marmalade import twins
    for path in ("demo", "posthog"):
        report = out / path / "index.html"
        if not report.exists():
            continue
        doc = report.read_text(encoding="utf-8")
        text = twins.to_markdown(doc, f"{BASE}{path}/")[0].replace(f"\n{twins.MARK}", "")
        (out / f"{path}.md").write_text(text, encoding="utf-8")
        tag = f'<link rel="alternate" type="text/markdown" href="{BASE}{path}.md">'
        if tag not in doc:
            report.write_text(doc.replace("</head>", f"{tag}</head>", 1), encoding="utf-8")


def indexes(out, built, documented):
    """sitemap.xml, llms.txt and llms-full.txt over everything above."""
    newest = max([m["updated"] for _, m in built] or [datetime.date.today().isoformat()])
    urls = [(BASE + (f"{p}/" if p else ""), newest) for p in ("", "demo", "posthog", "guides")]
    urls += [(f"{BASE}{s}/", m["updated"]) for s, m in built] + [(f"{BASE}{p}/", newest) for p, _ in documented]
    (out / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                                     + "".join(f"  <url><loc>{u}</loc><lastmod>{d}</lastmod></url>\n" for u, d in urls) + "</urlset>\n", encoding="utf-8")
    llms = ["# Marmalade", "", "> Marmalade is a free, open source (MIT) AI visibility tracker: it asks ChatGPT, Gemini, Perplexity, Google AI Mode and "
            "AI Overviews, Copilot, Claude or your own coding agent the questions your buyers ask, and shows how often you are named, who is named "
            "instead, and what to fix. It runs on your machine with no account.", "", "## Start here", "",
            f"- [Home]({BASE}index.md): what it does, the three ways to ask, how to install it",
            f"- [Demo report]({BASE}demo.md): a made-up project's report", f"- [A real report on PostHog]({BASE}posthog.md)",
            "", "## Answers", "", f"- [All guides]({BASE}guides.md)"]
    llms += [f"- [{m['title']}]({BASE}{s}.md): {m['description']}" for s, m in built]
    llms += ["", "## Documentation", ""] + [f"- [{t}]({BASE}{p}.md)" for p, t in documented]
    llms += ["", "## Project", "", f"- [Every page in one file]({BASE}llms-full.txt)", f"- [Code on GitHub]({REPO})",
             f"- [Package on PyPI]({PYPI})", ""]
    text = "\n".join(llms)
    (out / "llms.txt").write_text(text, encoding="utf-8")
    # every twin llms.txt lists, in its order; the two reports are about other brands, not pages about Marmalade
    full = [f"# {BASE}{twin}\n\n{(out / twin).read_text(encoding='utf-8').strip()}\n"
            for twin in dict.fromkeys(re.findall(rf"\]\({re.escape(BASE)}([^)\s]+\.md)\)", text))
            if twin not in ("demo.md", "posthog.md")]
    (out / "llms-full.txt").write_text("\n".join(full), encoding="utf-8")


def assets(out):
    """Copy the icon, the sharing card and every image a page shows."""
    for name in ("favicon.svg", "social-preview.png"):
        shutil.copy(ROOT / "brand" / name, out / name)
    shown = set()
    for doc in out.rglob("*.html"):
        shown.update(re.findall(re.escape(BASE) + r'((?:docs|brand)/[\w.-]+\.(?:svg|png|gif|jpg))', doc.read_text(encoding="utf-8")))
    for rel in sorted(shown):
        (out / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / rel, out / rel)


def build(out, base=BASE):
    """Write the site into `out` -> [(slug, front matter)] of the answer pages. `base` replaces the live address in
    everything written, for a preview."""
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    files = sorted(PAGES.glob("*.md"))
    pages = [(p, front(p.read_text(encoding="utf-8"))[0]) for p in files]
    built = []
    for p, _ in pages:
        slug, meta, doc, twin = page(p, pages)
        write(out, slug, doc, twin)
        built.append((slug, meta))
    home(out)
    documented = docs(out)
    guides(out, built)
    report_twins(out)
    indexes(out, built, documented)
    assets(out)
    if base != BASE:
        for f in out.rglob("*"):
            if f.suffix in (".html", ".md", ".xml", ".txt"):
                f.write_text(f.read_text(encoding="utf-8").replace(BASE, base.rstrip("/") + "/"), encoding="utf-8")
    return built


if __name__ == "__main__":
    args = argparse.ArgumentParser(description="Build the Pages site.")
    args.add_argument("out", nargs="?", default=ROOT / "site")
    args.add_argument("--base", default=BASE, help="the address the site will be served at, for a preview")
    a = args.parse_args()
    done = build(a.out, a.base)
    print(f"Built the home page, the docs, {len(done)} answer pages, guides, sitemap.xml, llms.txt and llms-full.txt in {a.out}.")
