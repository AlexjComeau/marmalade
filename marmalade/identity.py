"""`marmalade identity [SITE]`: does your site tell AI which company you are?

It reads your home page, as plain HTTP with no key, and checks four things: structured data that names you, links
from that structured data to your other profiles (sameAs), one name used everywhere, and a description. Then it looks
for sites that share your name, which an engine can mix up with you: in a project, the sites the stored answers cite
that carry your name and are not yours or a tracked brand; and your name at the common endings (.com, .ai, .io and so
on) that answer. It drafts the JSON-LD to paste into your home page, built from what the page already says, with every
profile it links. Free: one page, plus a few lookups for the same-name sites.
"""
import html
import json
import re
import socket
import unicodedata
import urllib.parse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

from . import config, research, score

# Where a business keeps its other profiles: host -> the label shown. A link counts when it has a path past the host.
PROFILES = {"github.com": "GitHub", "linkedin.com": "LinkedIn", "x.com": "X", "twitter.com": "X", "youtube.com": "YouTube",
            "facebook.com": "Facebook", "instagram.com": "Instagram", "tiktok.com": "TikTok", "crunchbase.com": "Crunchbase",
            "wikipedia.org": "Wikipedia", "wikidata.org": "Wikidata", "pypi.org": "PyPI", "npmjs.com": "npm",
            "producthunt.com": "Product Hunt", "g2.com": "G2", "capterra.com": "Capterra", "trustpilot.com": "Trustpilot",
            "apps.apple.com": "App Store", "play.google.com": "Google Play", "bsky.app": "Bluesky", "threads.net": "Threads",
            "medium.com": "Medium", "huggingface.co": "Hugging Face", "glama.ai": "Glama", "yelp.com": "Yelp",
            "registry.modelcontextprotocol.io": "MCP Registry", "chromewebstore.google.com": "Chrome Web Store",
            "marketplace.visualstudio.com": "VS Code Marketplace", "mastodon.social": "Mastodon", "discord.gg": "Discord"}
# Paths that share, search or sign in rather than point at a profile
NOT_PROFILE = re.compile(r"(?i)^/(?:(?:share|sharer|sharer\.php|sharearticle|intent|home|hashtag|search|login|signup|sign_up|dialog|plugins|"
                         r"embed|watch|i|explore|settings|legal|privacy|terms|help|policies)(?=[/?]|$)|(?:about|business|marketplace)/?$)"
                         r"|/(?:status|statuses|posts|post|p|reel|videos|issues|pull|discussions)/")     # a single post or thread, not the profile
ORG_TYPES = {"organization", "corporation", "localbusiness", "professionalservice", "legalservice", "attorney", "dentist",
             "medicalbusiness", "store", "onlinestore", "onlinebusiness", "ngo", "educationalorganization", "brand",
             "softwareapplication", "webapplication", "mobileapplication", "product", "website", "person"}
FOLLOW = ("@graph", "publisher", "mainEntity", "about", "provider", "isPartOf", "parentOrganization", "brand")   # never review or author: those name others
PAGE_LIMIT = 5_000_000      # characters of the home page read: some put their structured data after a megabyte of scripts
ENDINGS = ("com", "ai", "io", "app", "co", "net", "org")
LEGAL = re.compile(r"(?i)[\s,]+(?:inc|llc|ltd|limited|corp|corporation|co|company|gmbh|ag|sa|sas|bv|pty|plc|pllc|llp|pc|pa)\.?$")
PARKED = re.compile(r"(?i)for sale|buy this domain|domain (?:is )?(?:available|parked|owner)|parked (?:free|domain|page)|"
                    r"this domain (?:may be|is) for|make an offer|\b(?:hugedomains|sedo|afternic|dan\.com|epik|undeveloped)\b")
SEPARATORS = r"\s+[|\-\u2013\u2014:\u00b7]\s+"


def _ld_items(page):
    """Every object in the page's JSON-LD blocks, @graph lists opened. A block that does not parse is skipped."""
    out = []
    for raw in re.findall(r'(?is)<script[^>]*type\s*=\s*["\']application/ld\+json["\'][^>]*>(.*?)</script>', research._uncomment(page or "")):
        try:
            data = json.loads(html.unescape(raw.strip()) if "&quot;" in raw else raw.strip())
        except (ValueError, RecursionError):
            continue
        stack = data if isinstance(data, list) else [data]
        while stack:
            d = stack.pop(0)
            if isinstance(d, dict):
                out.append(d)
                stack += [v for k, v in d.items() if k in FOLLOW and isinstance(v, (dict, list))]
            elif isinstance(d, list):
                stack += [x for x in d if isinstance(x, (dict, list))]
        out = out[:200]
    return out


def key(name):
    """A name in the form two spellings share, legal endings dropped: "Acme Desk, Inc." and "AcmeDesk" are one name.
    Accents are folded ("Müller" is "muller") and letters outside Latin are kept, so two Japanese names stay apart."""
    folded = "".join(c for c in unicodedata.normalize("NFKD", LEGAL.sub("", (name or "").strip()).casefold()) if not unicodedata.combining(c))
    return re.sub(r"[\W_]", "", folded)


def _types(item):
    t = item.get("@type")
    return {str(x).lower() for x in (t if isinstance(t, list) else [t]) if x}


def _strings(v):
    return [x for x in (v if isinstance(v, list) else [v]) if isinstance(x, str) and x.strip()]


def _org(items):
    """The object that says who runs the site: an organisation or business first, then an app or product, then the
    website itself. None when the page has none."""
    rank = lambda i: (0 if _types(i) & (ORG_TYPES - {"softwareapplication", "webapplication", "mobileapplication", "product", "website", "person"})
                      else 1 if _types(i) & {"softwareapplication", "webapplication", "mobileapplication", "product"} else 2 if _types(i) & {"website"} else 3)
    named = [i for i in items if _name(i) and (rank(i) < 3 or "sameAs" in i or "logo" in i or "address" in i)]
    if not named:
        return None
    best = dict(min(named, key=lambda i: (rank(i), 0 if i.get("sameAs") else 1)))
    best["name"] = _name(best)
    return best


def _name(item):
    """An object's name as one string: the first of a list, or "" when it has none."""
    n = item.get("name")
    n = next((x for x in n if isinstance(x, str)), "") if isinstance(n, list) else n
    return n.strip() if isinstance(n, str) else ""


def profile(url):
    """-> the profile's label ("GitHub") when `url` points at a profile on a site in PROFILES, else None."""
    try:
        u = urllib.parse.urlsplit(url)
    except ValueError:
        return None
    host = (u.hostname or "").removeprefix("www.").removeprefix("m.")
    label = PROFILES.get(host) or next((v for k, v in PROFILES.items() if host.endswith("." + k) and k in ("wikipedia.org", "substack.com")), None)
    path = u.path.rstrip("/")
    if not label or not path or NOT_PROFILE.search(path + "/"):
        return None
    return label


def _clean_profile(url):
    """A profile link without tracking, and a GitHub link cut to the owner or the repository."""
    u = urllib.parse.urlsplit(url)
    path = u.path.rstrip("/")
    if (u.hostname or "").removeprefix("www.") == "github.com":
        path = "/" + "/".join(path.strip("/").split("/")[:2])
    ident = urllib.parse.parse_qs(u.query).get("id")       # play.google.com/store/apps/details?id=..., facebook.com/profile.php?id=...
    return urllib.parse.urlunsplit(("https", (u.hostname or "").removeprefix("www."), path, f"id={urllib.parse.quote(ident[0])}" if ident else "", ""))


def profiles_on(page, base, names=()):
    """The profile links a page carries, one per site, in page order -> [(label, url)]. A link counts when it sits in
    the page's header, footer or navigation, where a business keeps its own, or when its address carries one of
    `names`: a link in the body text is more often to someone else's page."""
    keys = [k for k in map(key, names) if len(k) >= 3]
    page = research._uncomment(page or "")
    chrome = " ".join(m.group(0) for m in re.finditer(r"(?is)<(header|footer|nav)\b.*?</\1>", page or ""))
    out, seen = [], set()
    for href in re.findall(r'(?i)<a\s[^>]*?href\s*=\s*["\']([^"\'#]+)', page or ""):
        url = urllib.parse.urljoin(base, html.unescape(href.strip()))
        label = profile(url)
        segments = [key(s) for s in urllib.parse.urlsplit(url).path.split("/") if s] + [key(v) for v in urllib.parse.parse_qs(urllib.parse.urlsplit(url).query).get("id", [])]
        ours = href in chrome or any(s == k or (len(k) >= 5 and s.startswith(k)) or s.endswith("." + k) for s in segments for k in keys)
        if label and ours and label not in seen:
            seen.add(label)
            out.append((label, _clean_profile(url)))
    return out


def _title_name(title, hint=""):
    """The brand in a page title: the part that matches `hint`, else the first part, or the last when the first reads
    like a headline ("Best CRM for agencies | Acme")."""
    parts = [p.strip() for p in re.split(SEPARATORS, title or "") if p.strip()]
    if not parts:
        return ""
    if hint:
        hit = next((p for p in parts if score.squeeze(p) == score.squeeze(hint)), None) or next((p for p in parts if score.squeeze(hint) in score.squeeze(p)), None)
        if hit:
            return hit
    return parts[-1] if len(parts) > 1 and len(parts[0].split()) > 4 else parts[0]


def _meta(page, key):
    for t in research._head_tags(page, "meta"):
        if (t.get("property") or t.get("name") or "").lower() == key:
            return " ".join((t.get("content") or "").split())
    return ""


def _logo(org, page, base):
    if org:
        logo = org.get("logo")
        logo = logo.get("url") if isinstance(logo, dict) else logo
        if isinstance(logo, str) and logo.strip():
            return urllib.parse.urljoin(base, logo.strip())
    for rel in ("apple-touch-icon", "icon"):
        for t in research._head_tags(page, "link"):
            if rel in (t.get("rel") or "").lower().split() and t.get("href"):
                return urllib.parse.urljoin(base, t["href"])
    return ""


def _resolves(host):
    try:
        return bool(research._resolve(host, 443, proto=socket.IPPROTO_TCP))
    except (OSError, UnicodeError, ValueError):
        return False


def same_name_sites(names, own, conn=None, cfg=None, get=None, days=90, lookups=True, limit=6):
    """Sites that carry one of your names and are not yours -> [{"domain", "answers", "title"}]: the ones the stored
    answers cite (most first), then each name at the common endings that answer. A tracked brand's or a namesake's site
    is left out, since it is already kept apart."""
    keys = list(dict.fromkeys(k for k in map(key, [names] if isinstance(names, str) else names) if len(k) >= 3))
    if not keys:
        return []
    known = {own}
    if cfg is not None:
        known |= {b.domain for b in cfg.brands if b.domain} | {n["domain"] for n in cfg.namesakes if n.get("domain")}
    mine = lambda d: any(d == k or d.endswith("." + k) or k.endswith("." + d) for k in known if k)
    cited = Counter()
    if conn is not None:
        for r in config.rows(conn, "select urls from answers where answered = 1 and day >= date('now', ?)", (f"-{days} days",)):
            for d in {score.domain(u) for u in r["urls"]}:
                if d and not mine(d) and any(score.squeeze(label) in keys for label in d.split(".")[:-1]):   # quillbase.co.uk, quillbase.substack.com
                    cited[d] += 1
    out = [{"domain": d, "answers": n, "title": ""} for d, n in cited.most_common(5)]
    guessed = []
    if lookups:
        plain = [k for k in keys if re.fullmatch(r"[a-z0-9]+", k)][:2]       # a name in another script has no address to guess
        guessed = [{"domain": d, "answers": 0, "title": ""} for d in dict.fromkeys(f"{k}.{end}" for k in plain for end in ENDINGS)
                   if not mine(d) and d not in cited and _resolves(d)][:8]
    get = get or research._get

    def look(row):                              # -> the row with the site's title, or None when it is yours or has no page
        where = {}
        try:
            status, page = get(f"https://{row['domain']}/", timeout=6, into=where)
        except TypeError:                       # a stand-in for research._get that takes no `into`
            status, page = get(f"https://{row['domain']}/", timeout=6)
        final = score.domain(where.get(":url") or "")
        if final and mine(final):
            return None                         # it sends visitors to your own site: it is yours
        row["title"] = research._page_title(page) if status == 200 else ""
        if not row["answers"] and PARKED.search(row["title"] + " " + (page or "")[:3000] if row["title"] else ""):
            return None                         # a domain for sale or parked: no company to mix you up with
        return row if row["answers"] or row["title"] else None
    with ThreadPoolExecutor(max_workers=6) as pool:
        found = list(pool.map(look, out + guessed))
    return [r for r in found if r][:limit]


def read(site, get=None, conn=None, cfg=None, lookups=True):
    """Check how a site names itself -> {"site", "name", "checks": [{"key", "ok", "detail"}], "profiles", "same_name",
    "draft", "reached"}. ok is True, False, or None for a finding to look at rather than a failure."""
    get = get or research._get
    base = f"https://{site.strip('/')}/"
    try:
        status, page = get(base, limit=PAGE_LIMIT)
    except TypeError:                           # a stand-in for research._get that takes no limit
        status, page = get(base)
    if status != 200 or not page:
        return {"site": site, "reached": False, "status": status, "checks": [], "profiles": [], "same_name": [], "draft": "", "name": ""}
    items = _ld_items(page)
    org = _org(items)
    brand = cfg.brand.name if cfg is not None else ""
    site_name = _meta(page, "og:site_name") or _meta(page, "application-name")
    m = re.search(r"(?is)<title[^>]*>(.*?)</title>", page[:400_000])
    title = " ".join(html.unescape(m.group(1)).split())[:160] if m else ""
    names = {}
    if org:
        names["structured data"] = LEGAL.sub("", org["name"].strip())
    if site_name:
        names["og:site_name"] = site_name
    if title:
        names["page title"] = _title_name(title, brand or site_name or (org or {}).get("name", ""))
    if brand:
        names["marmalade.toml"] = brand
    name = brand or (org or {}).get("name", "").strip() or site_name or names.get("page title") or site.split(".")[0].title()
    same = {key(a) for a in ([brand] + list(cfg.brand.aliases) if cfg is not None else []) if a}
    distinct = {}                                   # one entry per name, an alias counting as the brand's own name
    for src, n in names.items():
        k = key(n)
        k = key(brand) if k in same else k
        if k and k not in distinct:
            distinct[k] = (src, n)
    found = profiles_on(page, base, [n for _, n in distinct.values()] + [site.split("/")[0].split(".")[-2] if site.count(".") else site])
    linked = [u for u in _strings((org or {}).get("sameAs")) if u.startswith("http")]
    linked_labels = {profile(u) for u in linked}
    missing = [(lab, u) for lab, u in found if lab not in linked_labels]
    about = (org or {}).get("description") if isinstance((org or {}).get("description"), str) else ""
    about = about or research._meta_description(page)
    checks = [
        {"key": "structured_data", "ok": bool(org),
         "detail": f'{"/".join(sorted(t for t in _types(org) if t)) or "an object"} named "{org["name"].strip()}"' if org else
                   "no JSON-LD on the home page says which company runs it"},
        {"key": "profiles", "ok": bool(linked) and not missing,
         "detail": (f"links {len(linked)} profile{'s' if len(linked) != 1 else ''}" if linked else "links no other profiles (sameAs)")
                   + (f"; the page also links {', '.join(lab for lab, _ in missing)}, which it leaves out" if missing else "")
                   + ("" if found or linked else "; the HTML a bot gets links none either: add your GitHub, LinkedIn or the like")},
        {"key": "one_name", "ok": len(distinct) <= 1,
         "detail": f'"{name}" throughout' + ("; it reads like a headline, so check it is the name you go by" if len(name.split()) >= 4 else "")
                   if len(distinct) <= 1 else
                   "several names: " + ", ".join(f'"{n}" ({src})' for src, n in distinct.values()) + ". Pick one and use it in each place"},
        {"key": "description", "ok": bool(about), "detail": f'"{about[:140]}"' if about else "no meta description or structured description"},
    ]
    sites = same_name_sites([n for _, n in distinct.values()] or [name], score.domain(base), conn, cfg, get, lookups=lookups)
    if sites:
        checks.append({"key": "same_name", "ok": None,
                       "detail": "; ".join(s["domain"] + (f" ({s['title']})" if s["title"] else "") + (f", cited in {s['answers']} answers" if s["answers"] else "")
                                           for s in sites)})
    return {"site": site, "reached": True, "name": name, "checks": checks, "profiles": [u for _, u in found],
            "same_name": sites, "draft": draft(name, base, org, page, linked, missing, about)}


def draft(name, base, org, page, linked, found, about):
    """The JSON-LD to paste: the page's own organisation object kept, with its name, address, logo and description,
    and sameAs filled with every profile it links."""
    keep = ("@type", "name", "alternateName", "legalName", "url", "logo", "description", "email", "telephone", "address", "founder",
            "foundingDate", "areaServed", "priceRange", "geo", "openingHours", "applicationCategory", "operatingSystem", "offers")
    node = {"@context": "https://schema.org"}
    node.update({k: org[k] for k in keep if org and k in org})
    if not org or not (_types(org) - {"website", "person"}):
        node["@type"] = "Organization"
    node["name"] = name
    node["url"] = node.get("url") or base
    logo = _logo(org, page, base)
    if logo:
        node["logo"] = logo
    if about and "description" not in node:
        node["description"] = about
    same = list(dict.fromkeys(linked + [u for _, u in found]))
    if same:
        node["sameAs"] = same
    body = json.dumps(node, indent=2, ensure_ascii=False).replace("</", "<\\/")
    return f'<script type="application/ld+json">\n{body}\n</script>'


LABELS = {"structured_data": "Structured data", "profiles": "Other profiles", "one_name": "One name", "description": "Description",
          "same_name": "Sites with your name"}


def text(res):
    """The result as plain lines."""
    if not res["reached"]:
        return (f"Could not read https://{res['site']}/ (status {res['status'] or 'no answer'}). "
                "Check the address, or try again later: some sites turn away automated requests.")
    out = [f"How {res['site']} tells AI who you are", ""]
    for c in res["checks"]:
        out.append(f"  {'ok  ' if c['ok'] else 'LOOK' if c['ok'] is None else 'FIX '}  {LABELS[c['key']]:<21} {c['detail']}")
    if res["same_name"]:
        out += ["", "A site with your name can be mixed up with you. If one is another company, add it to marmalade.toml so",
                "its answers are kept apart from yours:", "",
                "  [[namesake]]", f'  name = "{res["name"]} (the other one)"', f'  domain = "{res["same_name"][0]["domain"]}"',
                '  terms = ["a phrase only the other one would get"]']
    out += ["", "Paste this into your home page's <head>, after checking each link is yours:", "", res["draft"]]
    return "\n".join(out)
