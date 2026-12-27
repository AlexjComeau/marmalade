"""Start a project from a website.

`read_site` is free: it reads the home page for the name and the description. `draft` costs under a
cent: one Perplexity call through Treg that reads the site and proposes competitors, audiences and the
questions buyers ask. Nothing is scanned or paid for until you have read marmalade.toml.
"""
import html
import json
import re

from . import config, engines, research, score

DRAFT_MAX_COST = 0.10
# What makes a question worth tracking. A smaller brand gets named when the question names the niche it serves (the
# platform, ecosystem, place or kind of customer) and asks which product to use; a bare category question ("best crm")
# is a contest the biggest brands win, and a how-to question gets advice with no product in it. One wording is a coin
# flip, so each topic gets five, listed with the tool-seeking ones first: `scan --sample` takes them in file order.
# The reply nests the wordings under their topic. Asked for a flat list with a topic on every row, the live model read
# the five kinds of wording as the five topics and gave most wordings a topic of their own (28 Nov: 15 topics, not 5).
ASK = """Read https://{domain} ({name}). Reply with ONE compact JSON object and nothing else, no commentary and no code fence:
{{"description":"one plain sentence: what it sells and to whom","niche":["the platform, ecosystem, place or kind of customer it serves, in one to three words, as a buyer writes it"],"rivals":[["Name","domain.com"]],"audiences":["..."],"topics":[["shared inbox",[["which help desk should a five person shopify store use","shortlist"],["what should a shopify store use to answer order emails from one inbox","choosing"]]]]}}
Rules: 5 rivals, the products a buyer would compare it with. 3 audiences, two or three words each.
5 topics: five different needs a buyer brings to an AI assistant in this category, each named in two or three words.
Each topic holds 5 wordings of that one need, each a list of two strings, [question, intent], in this order:
a. names the niche and asks which product, app or service to use;
b. one specific case of the same need (a task, an integration, an asset or a situation), still asking what to use;
c. a "best ..." or comparison wording;
d. a chat-style wording of 12 to 20 words: the buyer's situation first, then the ask;
e. a how-to question about the problem itself, with no product in mind.
Name the niche in most questions, the way a buyer in it would. Plain words, lower case.
The intent is one of: problem, shortlist, choosing, versus.
No question may name {name} or any rival: any product must be able to be the answer."""


def _meta(page, *names):
    for n in names:
        key = r'(?:name|property)\s*=\s*["\']%s["\']' % re.escape(n)
        m = (re.search(r'<meta[^>]*%s[^>]*content\s*=\s*["\']([^"\']+)' % key, page, re.I)
             or re.search(r'<meta[^>]*content\s*=\s*["\']([^"\']+)["\'][^>]*%s' % key, page, re.I))
        if m:
            return html.unescape(m.group(1)).strip()
    return ""


def site_label(domain):
    """The name part of a site: posthog.com -> posthog, www.bbc.co.uk -> bbc."""
    bits = config._dom(domain).split("/")[0].split(".")
    return bits[-3] if len(bits) > 2 and bits[-2] in ("co", "com", "org", "net", "ac", "gov") else bits[-2] if len(bits) > 1 else bits[0]


def read_site(domain, get=None):
    """-> {"domain", "path", "name", "description", "ok"} from the home page. Never raises: a dead site gives a guess.
    A project page (name.github.io/project) is read where it lives, and "path" is its folder ("" for a whole site)."""
    try:
        _, section, project = config.site_parts(str(domain).strip())
    except ValueError:
        section, project = "", False
    section = section if project else ""
    domain = config._dom(domain).split("/")[0]
    status, page = (get or research._get)(f"https://{domain}{section}/")
    label = section.strip("/").split("/")[-1] if section else site_label(domain)
    title = html.unescape(re.sub(r"\s+", " ", (re.search(r"(?is)<title[^>]*>(.*?)</title>", page) or [None, ""])[1])).strip()
    parts = [p.strip() for p in re.split("\\s+[|\\-\\u2013\\u2014\\u00b7:\\u2022]\\s+", title) if p.strip()]
    squash = lambda s: re.sub(r"[^a-z0-9]", "", s.lower())
    name = _meta(page, "og:site_name", "application-name")
    if not name:
        match = [p for p in parts if squash(label) and squash(label) in squash(p)]
        name = min(match, key=len) if match else (parts[0] if parts and len(parts[0]) <= 30 else label.capitalize())
    desc = _meta(page, "description", "og:description", "twitter:description")
    if not desc:
        desc = next((p for p in parts if p != name), "")
    country, language = market(page, domain)
    return {"domain": domain, "path": section, "name": name[:60], "description": re.sub(r"\s+", " ", desc)[:300], "ok": status == 200,
            "country": country, "language": language}


TLDS = {"ca": "CA", "uk": "GB", "au": "AU", "nz": "NZ", "ie": "IE", "in": "IN", "sg": "SG", "za": "ZA", "de": "DE", "fr": "FR", "es": "ES",
        "it": "IT", "nl": "NL", "be": "BE", "ch": "CH", "at": "AT", "se": "SE", "no": "NO", "dk": "DK", "fi": "FI", "pl": "PL", "pt": "PT",
        "br": "BR", "mx": "MX", "ar": "AR", "jp": "JP", "kr": "KR", "ae": "AE", "il": "IL"}
COUNTRY_NAMES = {"united states": "US", "usa": "US", "canada": "CA", "united kingdom": "GB", "uk": "GB", "australia": "AU", "new zealand": "NZ",
                 "ireland": "IE", "india": "IN", "singapore": "SG", "south africa": "ZA", "germany": "DE", "france": "FR", "spain": "ES",
                 "italy": "IT", "netherlands": "NL", "belgium": "BE", "switzerland": "CH", "austria": "AT", "sweden": "SE", "norway": "NO",
                 "denmark": "DK", "finland": "FI", "poland": "PL", "portugal": "PT", "brazil": "BR", "mexico": "MX", "argentina": "AR",
                 "japan": "JP", "south korea": "KR", "united arab emirates": "AE", "israel": "IL"}
LANGUAGES = {"en", "fr", "de", "es", "it", "nl", "pt", "sv", "no", "nb", "da", "fi", "pl", "ja", "ko", "he", "ar"}


def market(page, domain=""):
    """Where the site sells and in what language, from what the home page says about itself: the address in its
    structured data, its og:locale or html lang, then the country ending of its domain. -> (country or "", language or "")."""
    page = page or ""
    lang = (re.search(r"(?is)<html[^>]*\blang\s*=\s*[\"']?([a-zA-Z]{2,3})(?:[-_]([a-zA-Z]{2}))?", page[:5000]) or [None, None, None])
    locale = re.search(r"([a-z]{2})_([A-Z]{2})", _meta(page, "og:locale"))
    where = re.search(r'"addressCountry"\s*:\s*(?:\{[^}]*?"name"\s*:\s*)?"([^"]{2,40})"', page)
    country = ""
    if where:
        v = where.group(1).strip()
        country = v.upper() if len(v) == 2 else COUNTRY_NAMES.get(v.lower(), "")
    country = country or (locale.group(2) if locale else "") or (lang[2].upper() if lang[2] else "") or TLDS.get(config._dom(domain).rsplit(".", 1)[-1], "")
    language = (lang[1] or "").lower() if lang[1] else (locale.group(1) if locale else "")
    country = "GB" if country == "UK" else country
    return (country if country in set(TLDS.values()) | {"US"} else ""), ({"nb": "no"}.get(language, language) if language in LANGUAGES else "")


def _json_in(text):
    text = re.sub(r"```(?:json)?", "", text)
    a, b = text.find("{"), text.rfind("}")
    if a < 0:
        return None
    for candidate in (text[a:b + 1] if b > a else "", _salvage(text[a:])):
        try:
            d = json.loads(candidate)
        except ValueError:
            continue
        if isinstance(d, dict):
            return d
    return None


def _salvage(cut):
    """The tool caps a reply at 1,024 tokens. If the questions were cut off, keep the complete ones: cut after the last
    whole row and close every bracket still open."""
    end = max(cut.rfind('"]'), cut.rfind('"}'))
    if end <= 0:
        return ""
    cut, shut, quoted, escaped = cut[:end + 2], [], False, False
    for ch in cut:
        if escaped:                                     # the character after a backslash, inside a string
            escaped = False
        elif quoted:
            escaped, quoted = ch == "\\", ch != '"'
        elif ch == '"':
            quoted = True
        elif ch in "[{":
            shut.append("]" if ch == "[" else "}")
        elif ch in "]}" and shut:
            shut.pop()
    return cut + "".join(reversed(shut))


def _rows(d):
    """The questions in a reply, each a row the flat reading below takes: nested under "topics" as
    [topic, [[question, intent], ...]] (or {"topic", "questions"}), or flat under "questions"."""
    rows = []
    for t in d.get("topics") or []:
        name, qs = "", None
        if isinstance(t, dict):
            name, qs = t.get("topic") or t.get("name"), t.get("questions") or t.get("wordings")
            if qs is None and len(t) == 1:                  # {"shared inbox": [[question, intent], ...]}
                name, qs = next(iter(t.items()))
        elif isinstance(t, (list, tuple)) and len(t) >= 2 and isinstance(t[1], list):
            name, qs = t[0], t[1]
        name = str(name or "").strip()
        for q in qs if isinstance(qs, list) else []:
            if isinstance(q, dict):
                rows.append({"text": q.get("text") or q.get("question"), "topic": name, "intent": q.get("intent"), "audience": q.get("audience")})
            elif isinstance(q, (list, tuple)) and q:
                rows.append([q[0], name, *q[1:]])
            elif isinstance(q, str):
                rows.append([q, name])
    return rows + list(d.get("questions") or [])


def _pair(item, keys):
    """A row the model wrote as a list or as an object -> a list of strings."""
    if isinstance(item, dict):
        return [str(item.get(k) or "").strip() for k in keys]
    if isinstance(item, (list, tuple)):
        return [str(x or "").strip() for x in item] + [""] * len(keys)
    return [str(item).strip()] + [""] * len(keys)


class AgentFailed(RuntimeError):
    """The coding agent asked to write the draft gave no answer: its own words say why."""


# A coding agent may not be allowed to open pages when it is asked from a script, so it gets what the home page says.
AGENT_NOTE = "\nIf you cannot open the site, work from what you know and its home page, which says: {home}"


def draft(site, call=engines.call, tag="marmalade", agent=None, ask_local=None):
    """One call -> ({"description", "rivals", "niche", "audiences", "prompts"} or None, dollars billed). "rivals" holds the
    competitors as Brand objects, and None means the reply held no usable questions. By default it is one paid
    Perplexity call through Treg. With `agent` (claude_code, codex or gemini_cli) the coding agent on this machine
    writes it, on the person's own plan, for 0.0 dollars, and AgentFailed says why when it gives no answer."""
    if agent:
        home = re.sub(r"\s+", " ", site.get("description") or "").strip()[:400]
        raw, cost = (ask_local or engines.ask_local)(ASK.format(**site) + (AGENT_NOTE.format(home=home) if home else ""), agent)
        why = engines.local_failure(raw)
        if why:
            raise AgentFailed(why)
        d = _json_in(engines.extract(agent, raw)[1])
    else:
        payload = {"preset": "low", "input": ASK.format(**site), "max_steps": 3, "max_output_tokens": 1024}     # 3 and 1,024 are the tool's limits
        raw, cost = call(engines.ENGINES["perplexity"]["tool"], payload, "POST", tag, max_cost=DRAFT_MAX_COST)
        d = _json_in(engines.extract("perplexity", raw)[1])
    if not d:
        return None, cost
    rivals, seen = [], {site["name"].lower()}
    for r in d.get("rivals") or []:
        name, domain = _pair(r, ("name", "domain"))[:2]
        if name and name.lower() not in seen:
            seen.add(name.lower())
            rivals.append(config.Brand(name[:60], config._dom(domain)))
    everyone = [config.Brand(site["name"], site["domain"], own=True)] + rivals
    prompts, asked = [], set()
    for q in _rows(d):
        text, topic, intent, audience = _pair(q, ("text", "topic", "intent", "audience"))[:4]
        if not isinstance(q, dict):                     # a list row: whichever part is an intent is the intent
            rest = [x for x in (topic, intent, audience) if x]
            intent = next((x for x in rest if x in config.INTENTS), "")
            other = [x for x in rest if x not in config.INTENTS]
            topic, audience = (other[0] if other else config.INTENTS.get(intent, "")), (other[1] if len(other) > 1 else "")
        text = re.sub(r"\s+", " ", text)
        if len(text) < 8 or text.lower() in asked or score.brands_in(text, everyone, loose=True):
            continue                                    # a question that names a brand would never be scored
        asked.add(text.lower())
        prompts.append({"text": text[:200], "topic": (topic or "General")[:60], "persona": "shopper",
                        "intent": intent if intent in config.INTENTS else None, "audience": audience[:60] or None})
    if not prompts:
        return None, cost
    niche = d.get("niche") or []
    niche = [n for n in dict.fromkeys(re.sub(r"\s+", " ", str(x)).strip()[:40] for x in ([niche] if isinstance(niche, str) else niche) if x)
             if n and not score.brands_in(n, everyone, loose=True)][:3]
    return {"description": str(d.get("description") or "").strip()[:300], "rivals": rivals[:8], "niche": niche,
            "audiences": [str(a)[:60] for a in d.get("audiences") or []][:5], "prompts": prompts[:50]}, cost


def write_project(root, site, drafted=None, engines_=None):
    """Write marmalade.toml and facts.md for this site. Returns the two paths. With `engines_`, the project asks only
    those engines (coding agents on this machine) and grading is off, since Jev needs a Treg key."""
    from pathlib import Path
    q = config.quote
    rivals = (drafted or {}).get("rivals") or []
    prompts = (drafted or {}).get("prompts") or []
    head, rest = config.TEMPLATE.split("[[competitor]]", 1)
    scan_on = rest[rest.index("[scan]"):rest.index("[[prompt]]")]
    out = head.replace('name = "Your Product"', f"name = {q(site['name'])}").replace('domain = "example.com"', f"domain = {q(site['domain'])}")
    if site.get("path"):                        # a project page: only its own folder is yours
        out = re.sub(r'(?m)^# path = "/your-product" .*$', f"path = {q(site['path'])}        # the part of the site that is yours: citations count under it alone", out, count=1)
    if (drafted or {}).get("niche"):
        out = out.replace("niche = []", "niche = [" + ", ".join(q(n) for n in drafted["niche"]) + "]", 1)
    if rivals:
        out += "".join(f"[[competitor]]\nname = {q(r.name)}\ndomain = {q(r.domain)}\naliases = []\n\n" for r in rivals)
    else:
        out += '# Add the products a buyer would compare you with. `marmalade discover` finds them after a scan.\n# [[competitor]]\n# name = "Competitor One"\n# domain = "competitor-one.example"\n\n'
    if site.get("country"):                     # the market the home page says it sells in; the language stays as the questions are written
        scan_on = scan_on.replace('country = "US"', f"country = {q(site['country'])}", 1)
    out += scan_on
    if prompts:
        for p in prompts:
            out += f"[[prompt]]\ntext = {q(p['text'])}\ntopic = {q(p['topic'])}\npersona = {q(p['persona'])}\n"
            out += (f"intent = {q(p['intent'])}\n" if p.get("intent") else "") + (f"audience = {q(p['audience'])}\n" if p.get("audience") else "") + "\n"
    else:
        out += '[[prompt]]\ntext = "best tool for the job you do"\ntopic = "General"\npersona = "shopper"\nintent = "shortlist"\n'
    if engines_:
        names = ", ".join(q(e) for e in engines_)
        out = re.sub(r"^engines = \[.*$", f"engines = [{names}]   # on this machine, on your own plan. With a Treg key, add \"chatgpt\", \"gemini\", "
                     "\"perplexity\", \"aimode\", \"overview\" or \"copilot\" for the answers buyers get in those apps", out, count=1, flags=re.M)
        out = re.sub(r"^judge = true .*$", "judge = false                # grading answers with Jev needs a Treg key: set true once you have one", out, count=1, flags=re.M)
    root = Path(root)
    desc = (drafted or {}).get("description") or site.get("description") or "What it is, in one sentence."
    facts = config.FACTS_TEMPLATE.replace("- What it is, in one sentence.", f"- {desc}")
    (root / config.CONFIG).write_text(out, encoding="utf-8")
    (root / "facts.md").write_text(facts, encoding="utf-8")
    config.load(root)                                   # fail loudly now if what we wrote does not parse
    return root / config.CONFIG, root / "facts.md"


def fill(root, drafted, rivals=True, questions=True):
    """Add a draft to a project that is already here: with `rivals`, the drafted competitors it does not track yet; with
    `questions`, the drafted questions in place of the template's placeholder. Nothing already there changes.
    -> (competitors added, questions added)."""
    from pathlib import Path
    added_r = sum(1 for r in (drafted.get("rivals") or []) if rivals and config.add_competitor(root, r.name, r.domain))
    if drafted.get("niche") and not config.load(root).niche:
        config.set_brand(root, "niche", "[" + ", ".join(config.quote(n) for n in drafted["niche"]) + "]")
    added_q = 0
    if questions:
        added_q = config.add_prompts(root, drafted.get("prompts") or [], persona="shopper")[0]
        if added_q:                                     # the placeholder goes only once real questions are in
            config.drop_placeholder(root)
    facts = Path(root) / "facts.md"
    hint = "- What it is, in one sentence."
    if drafted.get("description") and (not facts.exists() or hint in facts.read_text(encoding="utf-8")):
        old = facts.read_text(encoding="utf-8") if facts.exists() else config.FACTS_TEMPLATE
        facts.write_text(old.replace(hint, f"- {drafted['description']}"), encoding="utf-8")
    return added_r, added_q
