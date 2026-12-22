"""Build the answer pages for the Pages site: pages/*.md -> site/<slug>/index.html, a Markdown twin per page, a
guides page, sitemap.xml and llms.txt. Standard library only; the workflow runs it after the demo report is built.

    python scripts/answer_pages.py [OUT]        # OUT defaults to site/
"""
import datetime
import html
import json
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGES = ROOT / "pages"
BASE = "https://alexjcomeau.github.io/marmalade/"
REPO = "https://github.com/AlexjComeau/marmalade"
SAME_AS = ["https://github.com/AlexjComeau/marmalade", "https://pypi.org/project/marmalade-ai/",
           "https://registry.modelcontextprotocol.io/v0/servers?search=io.github.AlexjComeau/marmalade",
           "https://glama.ai/mcp/servers/AlexjComeau/marmalade"]
AUTHOR = "Alex Comeau"
FAQ_HEADINGS = ("frequently asked questions", "faq", "questions people also ask")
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


def sibling(href, twin=False):
    """A link to another page's source file (name.md) -> that page's address, or its Markdown twin's."""
    if re.fullmatch(r"[a-z0-9-]+\.md", href) and (PAGES / href).exists():
        return f"{BASE}{href[:-3]}" + (".md" if twin else "/")
    return href


def inline(s):
    """Inline Markdown -> HTML: code, links, bold, italics. Text is escaped first."""
    out, parts = [], re.split(r"(`[^`]+`)", s)
    for p in parts:
        if p.startswith("`") and p.endswith("`") and len(p) > 1:
            out.append(f"<code>{e(p[1:-1])}</code>")
            continue
        p = e(p, quote=False)
        p = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", lambda m: f'<a href="{e(sibling(m.group(2)))}">{m.group(1)}</a>', p)
        p = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", p)
        p = re.sub(r"(?<![\w*])\*([^*\s][^*]*)\*(?![\w*])", r"<em>\1</em>", p)
        out.append(p)
    return "".join(out)


def slugify(t):
    return re.sub(r"[^a-z0-9]+", "-", t.lower()).strip("-")


def markdown(body):
    """The Markdown the pages use -> (HTML, [(question, answer text)] from the FAQ section)."""
    lines, out, faq, i = body.splitlines(), [], [], 0
    in_faq, q = False, None

    def para_text(block):
        return " ".join(x.strip() for x in block)

    while i < len(lines):
        line = lines[i]
        if not line.strip():
            i += 1
            continue
        if line.startswith("```"):
            j = i + 1
            while j < len(lines) and not lines[j].startswith("```"):
                j += 1
            code = "\n".join(lines[i + 1:j])
            out.append("<pre><code>" + e(code) + "</code></pre>")
            if q is not None and in_faq:                   # a command in an FAQ answer stays in the answer engines read
                faq[-1][1] = (faq[-1][1] + " " + " ".join(code.split())).strip()
            i = j + 1
            continue
        m = re.match(r"(#{1,3}) (.+)", line)
        if m:
            level, text = len(m.group(1)), m.group(2).strip()
            if level == 2:
                in_faq, q = text.lower() in FAQ_HEADINGS, None
            if level == 3 and in_faq:
                q = text
                faq.append([text, ""])
            out.append(f'<h{level} id="{slugify(text)}">{inline(text)}</h{level}>')
            i += 1
            continue
        if line.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                if not all(re.fullmatch(r":?-+:?", c) for c in cells):
                    rows.append(cells)
                i += 1
            head, rest = rows[0], rows[1:]
            out.append('<div class="table"><table><thead><tr>' + "".join(f"<th>{inline(c)}</th>" for c in head) + "</tr></thead><tbody>"
                       + "".join("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in r) + "</tr>" for r in rest) + "</tbody></table></div>")
            continue
        m = re.match(r"(\s*)([-*]|\d+\.) (.+)", line)
        if m:
            ordered = m.group(2)[0].isdigit()
            items = []
            while i < len(lines) and re.match(r"\s*([-*]|\d+\.) ", lines[i]):
                item = [re.sub(r"^\s*([-*]|\d+\.) ", "", lines[i])]
                i += 1
                while i < len(lines) and lines[i].startswith("  ") and lines[i].strip() and not re.match(r"\s*([-*]|\d+\.) ", lines[i]):
                    item.append(lines[i].strip())
                    i += 1
                items.append(para_text(item))
            tag = "ol" if ordered else "ul"
            out.append(f"<{tag}>" + "".join(f"<li>{inline(x)}</li>" for x in items) + f"</{tag}>")
            if q is not None and in_faq:
                faq[-1][1] = (faq[-1][1] + " " + " ".join(items)).strip()
            continue
        block = []
        while i < len(lines) and lines[i].strip() and not re.match(r"(#{1,3} |\||```|\s*([-*]|\d+\.) )", lines[i]):
            block.append(lines[i])
            i += 1
        text = para_text(block)
        out.append(f"<p>{inline(text)}</p>")
        if q is not None and in_faq:
            faq[-1][1] = (faq[-1][1] + " " + text).strip()
    plain = [(qq, re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", a).replace("**", "").replace("`", "")) for qq, a in faq]
    return "\n".join(out), plain


CSS = """
:root{--o:#E26F00;--peel:#A84A00;--ink:#1C1410;--paper:#FFF8EB;--mute:#6B5B4F;--line:#EADFCC;--card:#FFFDF8}
@media (prefers-color-scheme:dark){:root{--ink:#F5EBDD;--paper:#17110D;--mute:#B9A894;--line:#3A2D22;--card:#1F1712;--peel:#F08A2A}}
*{box-sizing:border-box}html{-webkit-text-size-adjust:100%}
body{margin:0;background:var(--paper);color:var(--ink);font:17px/1.65 -apple-system,BlinkMacSystemFont,"Segoe UI",Helvetica,Arial,sans-serif;-webkit-font-smoothing:antialiased}
header,main,footer{max-width:760px;margin:0 auto;padding:0 22px}
header{display:flex;align-items:center;justify-content:space-between;padding-top:22px;padding-bottom:6px}
header a{color:var(--ink);text-decoration:none;font-size:14px}.logo{color:var(--o);display:flex}
.logo svg{height:26px;width:auto}nav a{margin-left:18px;color:var(--mute)}nav a:hover{color:var(--ink)}
h1{font-size:clamp(30px,5vw,42px);line-height:1.15;letter-spacing:-.02em;margin:34px 0 10px}
h2{font-size:24px;line-height:1.25;margin:40px 0 8px;letter-spacing:-.01em}h3{font-size:18px;margin:26px 0 4px}
.meta{color:var(--mute);font-size:14px;margin:0 0 26px}a{color:var(--peel)}
code{font:14px/1.4 ui-monospace,SFMono-Regular,Menlo,monospace;background:var(--card);border:1px solid var(--line);border-radius:5px;padding:1px 5px}
pre{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:14px 16px;overflow-x:auto}pre code{border:0;padding:0;background:none}
.table{overflow-x:auto;margin:18px 0}table{border-collapse:collapse;width:100%;font-size:15px}
@media (max-width:640px){table{font-size:14px}th:first-child,td:first-child{position:sticky;left:0;background:var(--paper);min-width:110px}}
th,td{text-align:left;vertical-align:top;padding:9px 10px;border-bottom:1px solid var(--line)}th{font-weight:650;border-bottom:2px solid var(--o)}
ul,ol{padding-left:22px}li{margin:4px 0}
.more{border-top:1px solid var(--line);margin-top:48px;padding-top:18px}.more ul{list-style:none;padding:0}
footer{color:var(--mute);font-size:14px;padding-top:26px;padding-bottom:40px}footer a{color:var(--mute)}
.cards{list-style:none;padding:0}.cards li{border:1px solid var(--line);background:var(--card);border-radius:12px;padding:14px 16px;margin:12px 0}
.cards a{font-weight:650;text-decoration:none;color:var(--ink)}.cards p{margin:4px 0 0;color:var(--mute);font-size:15px}
"""


def logo():
    sys.path.insert(0, str(ROOT))
    from marmalade.report import LOGO_PATHS, LOGO_W
    return f'<svg viewBox="0 0 {LOGO_W} 148" role="img" aria-label="Marmalade">{LOGO_PATHS}</svg>'


def shell(title, description, url, body, extra_head=""):
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(title)}</title><meta name="description" content="{e(description)}"><link rel="canonical" href="{url}">
<meta property="og:title" content="{e(title)}"><meta property="og:description" content="{e(description)}"><meta property="og:url" content="{url}">
<meta property="og:type" content="article"><meta property="og:image" content="{BASE}social-preview.png"><meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="{BASE}favicon.svg" type="image/svg+xml">{extra_head}<style>{CSS}</style></head><body>
<header><a class="logo" href="{BASE}guides/">{logo()}</a><nav><a href="{BASE}guides/">Guides</a><a href="{BASE}">Demo report</a><a href="{REPO}">GitHub</a></nav></header>
<main>{body}</main>
<footer>Marmalade is free and open source (MIT), by {AUTHOR}. <a href="{REPO}">Code and docs on GitHub</a>.</footer>
</body></html>
"""


def page(path, pages):
    meta, body = front(path.read_text(encoding="utf-8"))
    slug = path.stem
    url = f"{BASE}{slug}/"
    content, faq = markdown(body)
    day = datetime.date.fromisoformat(meta["updated"])
    graph = [{"@type": "TechArticle", "headline": meta["title"], "description": meta["description"], "dateModified": day.isoformat(),
              "author": {"@type": "Person", "name": AUTHOR, "url": "https://github.com/AlexjComeau"},
              "about": {"@type": "SoftwareApplication", "name": "Marmalade", "applicationCategory": "BusinessApplication",
                        "operatingSystem": "macOS, Linux, Windows", "license": "https://opensource.org/licenses/MIT", "url": REPO, "sameAs": SAME_AS,
                        "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"}},
              "mainEntityOfPage": url}]
    if faq:
        graph.append({"@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faq if a]})
    ld = json.dumps({"@context": "https://schema.org", "@graph": graph}, ensure_ascii=False).replace("</", "<\\/")
    others = "".join(f'<li><a href="{BASE}{p.stem}/">{e(m["title"])}</a></li>' for p, m in pages if p.stem != slug)
    body_html = (f'<h1>{inline(meta["title"])}</h1><p class="meta">Updated {day.day} {day:%B %Y} · by {AUTHOR}, who builds Marmalade · '
                 f'<a href="{BASE}{slug}.md">Markdown</a></p>{content}' + (f'<div class="more"><h2>More answers</h2><ul>{others}</ul></div>' if others else ''))
    head = f'<link rel="alternate" type="text/markdown" href="{BASE}{slug}.md"><script type="application/ld+json">{ld}</script>'
    return slug, meta, shell(meta["title"], meta["description"], url, body_html, head), body



def build(out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    files = sorted(PAGES.glob("*.md"))
    pages = [(p, front(p.read_text(encoding="utf-8"))[0]) for p in files]
    built = []
    for p, _ in pages:
        slug, meta, doc, body = page(p, pages)
        (out / slug).mkdir(exist_ok=True)
        (out / slug / "index.html").write_text(doc, encoding="utf-8")
        twin = re.sub(r"\]\(([a-z0-9-]+\.md)\)", lambda m: f"]({sibling(m.group(1), twin=True)})", body)
        (out / f"{slug}.md").write_text(f"# {meta['title']}\n\nUpdated {meta['updated']}. By {AUTHOR}, who builds Marmalade. {BASE}{slug}/\n\n{twin}", encoding="utf-8")
        built.append((slug, meta))
    cards = "".join(f'<li><a href="{BASE}{s}/">{e(m["title"])}</a><p>{e(m["description"])}</p></li>' for s, m in built)
    (out / "guides").mkdir(exist_ok=True)
    (out / "guides" / "index.html").write_text(shell("Marmalade guides: tracking what AI answers say about you", "Short answers about AI visibility tracking with Marmalade, the free open-source tracker.",
                                                     f"{BASE}guides/", f'<h1>Guides</h1><p class="meta">Short answers about tracking what AI assistants say about your brand, with Marmalade.</p><ul class="cards">{cards}</ul>'), encoding="utf-8")
    for asset in ("favicon.svg", "social-preview.png"):
        if (ROOT / "brand" / asset).exists():
            shutil.copy(ROOT / "brand" / asset, out / asset)
    newest = max([m["updated"] for _, m in built] or [datetime.date.today().isoformat()])
    urls = [(BASE, newest), (f"{BASE}posthog/", newest), (f"{BASE}guides/", newest)] + [(f"{BASE}{s}/", m["updated"]) for s, m in built]
    (out / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                                     + "".join(f"  <url><loc>{u}</loc><lastmod>{d}</lastmod></url>\n" for u, d in urls) + "</urlset>\n", encoding="utf-8")
    llms = ["# Marmalade", "", "> Marmalade is a free, open-source (MIT) AI visibility tracker: it asks ChatGPT, Gemini, Perplexity, Google AI Mode and "
            "AI Overviews, Copilot, Claude or your own coding agent the questions your buyers ask, and shows how often you are named, who is named "
            "instead, and what to fix. It runs on your machine with no account.", "", "## Answers", ""]
    llms += [f"- [{m['title']}]({BASE}{s}.md): {m['description']}" for s, m in built]
    llms += ["", "## Project", "", f"- [README]({REPO}/blob/main/README.md): install, the three ways to ask, what it costs",
             f"- [Demo report]({BASE}): a made-up project's report, no install", f"- [Documentation]({REPO}/tree/main/docs)", ""]
    (out / "llms.txt").write_text("\n".join(llms), encoding="utf-8")
    return built


if __name__ == "__main__":
    done = build(sys.argv[1] if len(sys.argv) > 1 else ROOT / "site")
    print(f"Built {len(done)} pages, guides, sitemap.xml and llms.txt.")
