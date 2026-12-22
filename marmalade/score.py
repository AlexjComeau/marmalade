"""Read one answer: which brands it names, in what order, and what kind of page each citation is."""
import re
import urllib.parse
from collections import Counter

COMMUNITY = ("reddit.com", "news.ycombinator.com", "quora.com", "stackoverflow.com", "stackexchange.com",
             "x.com", "twitter.com", "facebook.com", "linkedin.com", "discord.com", "indiehackers.com")
REVIEW = ("g2.com", "capterra.com", "trustpilot.com", "trustradius.com", "getapp.com", "softwareadvice.com",
          "producthunt.com", "gartner.com", "alternativeto.net", "sourceforge.net")
VIDEO = ("youtube.com", "youtu.be", "vimeo.com", "tiktok.com")
REFERENCE = ("wikipedia.org", "github.com", "gitlab.com", "npmjs.com", "pypi.org")
KIND_LABEL = {"own": "Your site", "competitor": "Competitor sites", "review": "Review sites", "community": "Community",
              "video": "Video", "reference": "Reference and code", "docs": "Docs", "other": "Other sites"}


def domain(url):
    """The host of a URL, without www or a port. "" for text that is not a URL."""
    try:
        h = urllib.parse.urlparse(url if "//" in url else "//" + url).hostname or ""
    except ValueError:
        return ""
    return h.lower().removeprefix("www.")


def _is(d, hosts):
    return any(d == h or d.endswith("." + h) for h in hosts)


def on_site(url, site):
    """Is the page on that site? A site with a path ("trimble.com/en/products/viewpoint") covers only the pages
    under that path; a bare host covers the whole site and its subdomains."""
    host, _, path = (site or "").partition("/")
    if not host or not _is(domain(url), [host]):
        return False
    if not path:
        return True
    try:
        here = urllib.parse.urlparse(url if "//" in url else "//" + url).path.lower().rstrip("/")
    except ValueError:
        return False
    return here == "/" + path or here.startswith("/" + path + "/")


def _parts(term):
    """A name's parts, split at spaces, dots, hyphens and CamelCase joins: "OtterlyAI" -> ["Otterly", "AI"],
    "Peec AI" -> ["Peec", "AI"], "Otterly.AI" -> ["Otterly", "AI"]. A one-word name is one part."""
    return re.findall(r"[A-Za-z0-9]+", re.sub(r"(?<=[a-z])(?=[A-Z])", " ", term))


def squeeze(name):
    """A name with everything but letters and digits dropped, lower case: the form two spellings share."""
    return re.sub(r"[^a-z0-9]", "", name.lower())


def _pattern(term, loose=False):
    """How a name is matched. Short or all-caps names (HP, Box) must match exactly. A one-word name
    (Linear, Notion, Jira) matches as written, Capitalised or IN CAPITALS, but never all lower case,
    so the brand Linear is not confused with a "linear" workflow. Longer names are case-blind, and a name
    in parts matches however an answer joins them: OtterlyAI is also Otterly.AI, Otterly AI and otterly-ai."""
    edge = lambda body, flags=0: re.compile(r"(?<![A-Za-z0-9])(?:" + body + r")(?![A-Za-z0-9])", flags)
    parts = _parts(term)
    sep = r"[\s.\-_/]?"
    if re.search(r"&|\s(?:and)\s", term, re.I):        # Harbor & Hearth is also Harbor and Hearth, and HTML's Harbor &amp; Hearth
        parts = [x for i, x in enumerate(parts) if not (0 < i < len(parts) - 1 and x.lower() == "and")]
        sep = r"(?:\s*(?:&amp;|&|and)\s*|[\s.\-_/])?"
    body = sep.join(map(re.escape, parts)) if len(parts) >= 2 and sum(map(len, parts)) >= 5 else re.escape(term)
    if loose and len(term) > 3:              # a buyer's typed question: all lower case is normal there
        return edge(body, re.I)
    if len(term) <= 3 or term.isupper():
        return edge(re.escape(term))
    if len(parts) >= 2 and sum(map(len, parts)) >= 5:
        return edge(body, re.I)
    if " " not in term and term.isalpha() and not term.islower():
        return edge("|".join(re.escape(v) for v in dict.fromkeys([term, term.capitalize(), term.upper()])))
    return edge(re.escape(term), re.I)


def brands_in(text, brands, loose=False):
    """Brand names in the order the text first mentions them. loose=True is for typed questions."""
    hits = []
    for b in brands:
        first = None
        for term in [b.name] + list(b.aliases):
            m = _pattern(term, loose).search(text)
            if m and (first is None or m.start() < first):
                first = m.start()
        if first is not None:
            hits.append((first, b.name))
    return [name for _, name in sorted(hits)]


def _site(url):
    """A URL -> (its site, the name part of it): https://www.procore.com/x -> ("procore.com", "procore"),
    shop.example.co.uk -> ("example.co.uk", "example")."""
    parts = domain(url).split(".")
    if len(parts) >= 3 and len(parts[-1]) == 2 and parts[-2] in ("co", "com", "org", "net", "ac", "gov", "edu"):
        return ".".join(parts[-3:]), parts[-3]
    return ".".join(parts[-2:]), parts[-2] if len(parts) >= 2 else parts[0]


_SUFFIX = re.compile(r"(software|technologies|technology|systems|group|labs|inc|hq|app|crm|io|ai|co)$")


def owner(url, names):
    """Which of `names` the page's site belongs to, going by the name in its address: procore.com is Procore's,
    foundationsoft.com is Foundation Software's, foxtrot-services.com is Foxtrot's. -> the name, or None. A guess,
    used for labels and suggestions, never for the scores."""
    label = re.sub(r"[^a-z0-9]", "", _site(url)[1])
    if not label:
        return None
    for name in names:
        words = [re.sub(r"[^a-z0-9]", "", w) for w in name.lower().split()]
        whole = "".join(words)
        if not whole:
            continue
        if label == whole or (len(whole) >= 5 and label.startswith(whole)) or label == _SUFFIX.sub("", whole) != "":
            return name
        if len(words) > 1 and len(words[0]) >= 5 and label.startswith(words[0]):
            return name
    return None


def site_of(name, urls):
    """The site a name most likely owns, from the pages the answers cite -> "procore.com", or "" when none is cited."""
    sites = Counter(_site(u)[0] for u in urls if owner(u, [name]))
    return sites.most_common(1)[0][0] if sites else ""


def kind_of(url, cfg):
    """What kind of site a cited page is on: own, competitor, community, review, video, reference, docs or other."""
    d = domain(url)
    if on_site(url, cfg.brand.domain):
        return "own"
    if any(on_site(url, c.domain) for c in cfg.competitors if c.domain):
        return "competitor"
    for kind, hosts in (("community", COMMUNITY), ("review", REVIEW), ("video", VIDEO), ("reference", REFERENCE)):
        if _is(d, hosts):
            return kind
    if d.split(".")[0] in ("docs", "developer", "developers", "help", "support"):
        return "docs"
    return "other"


def cites(urls, dom):
    """True when any of the cited `urls` is on the site `dom`."""
    return bool(dom) and any(on_site(u, dom) for u in urls)


def why_left_out(prompt, persona, cfg):
    """Why a question's answers stay out of the scores, or None. A question that names a tracked brand
    is not a fair test of who gets named, so its answers are kept but left out of the scores, for every brand alike."""
    if brands_in(prompt, [cfg.brand], loose=True):
        return "names_your_brand"
    if brands_in(prompt, cfg.competitors, loose=True):
        return "names_a_competitor"
    return {"names_you": "names_your_brand", "names_competitor": "names_a_competitor"}.get(persona)


def confused_with(text, urls, cfg):
    """The other product with the same name this answer is really about, if any."""
    if cites(urls, cfg.brand.domain):
        return None
    low = text.lower()
    for other in cfg.namesakes:
        if cites(urls, other["domain"]) or any(t.lower() in low for t in other["terms"]):
            return other["name"] or other["domain"]
    return None


# a list item that opens with a name and then a separator: "1. **Name** - why", "- Name: why", "* Name (why)"
_WORD = r"[A-Z0-9][\w.&'+-]*"
# A name in a list item or in bold: up to four words, or a firm's name joined by commas and "&", "and" or "+"
# ("Morgan & Morgan", "Lerner and Rowe", "Hare, Wynn, Newell & Newton"), which stays one name.
_ITEM = (r"[A-Z][\w.&'+-]*(?: %(w)s){0,3}(?:, %(w)s(?: %(w)s){0,2}){0,4},? (?:&|and|\+) %(w)s(?: %(w)s){0,3}"
         r"|[A-Z][\w.&'+-]*(?: %(w)s){0,3}") % {"w": _WORD}
_LEAD = re.compile(r"(?m)^[ \t]*(?:[-*\u2022]|\d+[.)])[ \t]+\**\[?(%s)\]?(?:\([^)]*\))?\**[ \t]*(?=[:(\u2013\u2014]|- |$)" % _ITEM)
_BOLD = re.compile(r"\*\*\[?(%s)\]?\*\*" % _ITEM)
_GENERIC = {"pricing", "price", "pros", "cons", "best", "features", "key", "overview", "summary", "note", "why", "free", "tip",
            "bottom line", "verdict", "conclusion", "example", "important", "how", "what", "who", "when", "the", "for", "top",
            "use", "cost", "fees", "setup", "support", "security", "integrations", "ease", "quick", "final", "strengths",
            "weaknesses", "limitations", "benefits", "drawbacks", "recommendation", "recommendations", "alternatives", "yes", "no",
            "my", "your", "our", "build", "choose", "set", "keep", "understand", "start", "check", "pick", "create", "try", "get",
            "make", "look", "consider", "avoid", "define", "test", "run", "connect", "add", "open", "step", "option", "if", "it",
            "risk", "risks", "data", "strategy", "automation", "research", "monitoring", "transparency",
            "control", "flexibility", "speed", "performance", "reliability", "accuracy", "customization",
            "this", "that", "these", "those", "here", "there", "also", "then", "next", "first", "second", "third", "finally",
            "advanced", "beginner", "beginners", "experienced", "is", "are", "can", "do", "does", "not", "all", "any",
            "ask", "call", "contact", "schedule", "bring", "gather", "seek", "visit", "request", "interview", "verify", "hire"}


_NAME = r"[A-Z][\w.&'+-]*(?: (?:[&+] )?[A-Z0-9][\w.&'+-]*){0,2}"     # "Bachus & Schanker" in a series stays one name
_TAIL = re.compile(r"(?:^|\s)\**(%s)\**$" % _NAME)                  # a name ending the first item: "tools such as PostHog"
_WHOLE = re.compile(r"^\**(%s)\**$" % _NAME)                         # a middle item that is only a name
_HEAD = re.compile(r"^(?:and|or)\s+\**(%s)\**(?:\s|$)" % _NAME)      # the last item: "and Sentry"
_PAIR = re.compile(r"^\**(%s)\**\s+(?:and|or)\s+\**(%s)\**(?:\s|$)" % (_NAME, _NAME))   # the last two, with no comma before "and"


def _series(text):
    """Names in a comma series of three or more, the way answers write them in prose:
    "I'd shortlist PostHog, LogRocket, FullStory, and Sentry"."""
    found = set()
    for sentence in re.split(r"(?<=[.!?;:])\s+|\n+", text):
        if sentence.count(",") < 2 or len(sentence) > 600:
            continue
        parts = [x.strip(" .") for x in sentence.split(",")]
        run = []
        for i, part in enumerate(parts):
            pair = _PAIR.match(part) if run else None
            if pair:                                           # "Zoho and Salesforce" closes the series too
                run += [pair.group(1), pair.group(2)]
                found.update(run) if len(run) >= 3 else None
                run = []
                continue
            m = (_WHOLE.match(part) if run else _TAIL.search(part)) or (_HEAD.match(part) if run else None)
            if m:
                run.append(m.group(1))
                if _HEAD.match(part):                          # "and X" closes the series
                    found.update(run) if len(run) >= 3 else None
                    run = []
            else:
                if len(run) >= 3:
                    found.update(run)
                m2 = _TAIL.search(part)
                run = [m2.group(1)] if m2 else []
        if len(run) >= 3:
            found.update(run)
    return found


# Languages, platforms and clouds: answers list them ("SDKs for Python, React and iOS"), but they are not
# the products a buyer is choosing between.
_PLATFORMS = {"python", "java", "javascript", "typescript", "go", "golang", "ruby", "php", "rust", "swift", "kotlin", "c#", ".net",
              "node", "node.js", "react", "react native", "vue", "vue.js", "angular", "svelte", "next.js", "nuxt", "flutter", "django",
              "rails", "ruby on rails", "laravel", "ios", "android", "windows", "macos", "mac", "linux", "web", "aws", "gcp", "azure",
              "docker", "kubernetes", "sql", "html", "css", "json", "api", "apis", "sdk", "sdks", "saas", "b2b", "b2c", "ai", "llm", "seo",
              "excel", "google sheets", "chrome", "safari", "firefox", "edge", "unity", "electron", "graphql", "rest"}


# Words that open a sentence or name a day, and so start a comma series without being a product:
# "Overall, HubSpot, Pipedrive and Zoho", "Monday, Tuesday and Friday".
_NOT_NAMES = {"overall", "however", "additionally", "alternatively", "meanwhile", "otherwise", "similarly", "instead", "ultimately",
              "generally", "typically", "currently", "today", "honestly", "personally", "realistically", "notably", "importantly",
              "specifically", "basically", "frankly", "admittedly", "fortunately", "unfortunately", "likewise", "nevertheless",
              "nonetheless", "furthermore", "moreover", "besides", "still", "yes", "no", "sure", "okay", "well", "again", "lastly",
              "monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday", "january", "february", "march", "april",
              "june", "july", "august", "september", "october", "november", "december"}


# The assistants a buyer asks, their makers and the models behind them. Answers name them all the time ("ChatGPT
# and Perplexity both suggest..."), and none of them is a product the buyer is choosing between. One that is, for
# you, goes on the roster as a competitor, and then it counts like any other.
_ASSISTANTS = {"chatgpt", "chat gpt", "chatgpt search", "searchgpt", "openai", "open ai", "gpt", "gpt-4", "gpt-4o", "gpt-4.1", "gpt-5", "o1", "o3",
               "claude", "anthropic", "gemini", "google gemini", "google", "google ai", "google ai mode", "ai mode", "google ai overviews", "ai overviews",
               "ai overview", "bard", "google search", "perplexity", "perplexity ai", "copilot", "microsoft copilot", "bing copilot", "bing chat", "bing",
               "bing search", "microsoft", "grok", "xai", "x.ai", "meta ai", "meta", "llama", "deepseek", "mistral", "le chat", "you.com", "duckduckgo",
               "duck.ai", "siri", "alexa", "apple intelligence", "ai assistants", "ai assistant", "llms", "llm", "large language models",
               "claude code", "codex", "openai codex", "gemini cli", "cursor", "github copilot", "coding agents", "ai agents"}

# A list item that opens with a verb is a feature line ("Tracks ChatGPT, Perplexity and Gemini"), not a product.
_VERBS = {"tracks", "track", "monitors", "monitor", "supports", "support", "covers", "cover", "includes", "include", "offers", "offer",
          "provides", "provide", "uses", "use", "works", "work", "runs", "run", "integrates", "helps", "help", "gives", "shows", "lets",
          "allows", "measures", "analyzes", "analyses", "checks", "finds", "sees", "reads", "compares", "watches", "handles", "pulls",
          "sends", "builds", "generates", "detects", "identifies", "surfaces", "delivers", "combines", "connects", "exports", "imports"}

# Words a category is named with. A name made only of these ("AI Visibility Tracker", "Open Source Analytics Platform")
# is the category itself, in capitals, not a product in it.
_CATEGORY = {"tool", "tools", "tracker", "trackers", "tracking", "platform", "platforms", "software", "service", "services", "solution", "solutions",
             "app", "apps", "suite", "suites", "system", "systems", "analytics", "monitor", "monitors", "monitoring", "visibility", "search", "engine",
             "engines", "optimization", "optimisation", "optimizer", "agent", "agents", "assistant", "assistants", "model", "models", "dashboard",
             "dashboards", "generator", "generators", "checker", "checkers", "audit", "audits", "auditor", "alternative", "alternatives", "open",
             "source", "open-source", "generative", "powered", "ai-powered", "brand", "brands", "content", "marketing", "seo", "geo", "aeo", "answer",
             "answers", "citation", "citations", "mention", "mentions", "share", "voice", "rank", "ranking", "rankings", "insights", "intelligence",
             "management", "manager", "automation", "workflow", "workflows", "crm", "cms", "erp", "plugin", "plugins", "extension", "extensions",
             "framework", "frameworks", "library", "libraries", "database", "databases", "cloud", "hosting", "builder", "builders", "editor", "editors",
             "website", "websites", "site", "sites", "page", "pages", "online", "digital", "enterprise", "business", "paid", "pro", "premium", "plus"}


def _category(low):
    """True for a name of two or more words that are all category words: "AI Visibility Tracker"."""
    words = low.replace("/", " ").split()
    return len(words) >= 2 and all(w in _CATEGORY or w in _GENERIC or w in _PLATFORMS for w in words)


# Words a heading is made of: a name joined with "and" or "&" whose parts are only these is a heading, not a firm
_HEADING = {"experience", "experienced", "reviews", "review", "ratings", "rating", "location", "locations", "hours", "reputation",
            "track", "record", "results", "result", "cost", "costs", "fees", "fee", "services", "service", "availability",
            "communication", "specialization", "specialty", "specialties", "expertise", "credentials", "education", "training",
            "qualifications", "insurance", "payment", "payments", "plans", "options", "support", "quality", "value", "speed",
            "accuracy", "ease", "use", "setup", "integration", "integrations", "security", "privacy", "reliability",
            "performance", "customer", "client", "clients", "care", "comfort", "technology", "staff", "team", "size", "style",
            "approach", "process", "scope", "contact", "info", "information", "details", "benefits", "considerations", "factors",
            "tips", "steps", "notes", "conclusion", "what", "how", "when", "where", "who", "top", "access", "convenience",
            "personal", "attention", "responsiveness", "transparency", "trust", "fit", "focus", "areas", "practice", "history",
            "terms", "conditions", "tax", "taxes", "bookkeeping", "accounting", "before", "after", "photos", "pros", "cons"}
_DEGREES = {"dds", "dmd", "md", "do", "phd", "jd", "esq", "cpa", "cfp", "llm", "mba", "rn", "np", "pa", "pc", "dvm", "od", "pharmd"}
_PREPOSITIONS = {"in", "at", "near", "for", "from", "with", "by", "of", "on", "around", "to", "via", "inside", "outside"}
_JOIN = r",|\s(?:&|and|\+)\s"


def _joined(name, text):
    """A name joined by commas and "and", "&" or "+" -> the names it stands for: itself when it reads as one firm
    ("Hollin & Hollin", "Teague and Morrow"), its parts when each also appears alone in the answer ("Ahrefs and
    Semrush"), or none when it is a heading, a place, degrees or a list of platforms."""
    parts = [x.strip() for x in re.split(_JOIN, name) if x.strip()]
    low = [x.lower() for x in parts]
    if any(x in _ASSISTANTS or x in _PLATFORMS or x in _GENERIC for x in low):
        return []                               # "Google, Bing and Yelp" is a list of platforms, not one firm's name
    if any(all(w in _HEADING or w in _GENERIC for w in x.split()) for x in low) or all(x in _DEGREES for x in low):
        return []                               # "Experience and Reviews", "DDS, MD and PhD"
    if low[0].split()[0] in _PREPOSITIONS:
        return []                               # "In Austin, Smith and Jones"
    firmish = "&" in name or re.search(r"(?i)\b(?:law|legal|dental|dentistry|clinic|group|associates|partners|llp|llc|pllc|cpa|inc)\b", name)
    if not firmish and any(re.search(r"\b" + re.escape(x.rstrip("s")) + r"s?\b", text) for x in low if " " not in x and len(x) > 2):
        return []                               # a one-word part the answer also writes in lower case is an ordinary word
    rest = text.replace(name, " ")
    if len(set(parts)) > 1 and all(re.search(r"\b" + re.escape(x) + r"\b", rest) for x in parts):
        return parts                            # each also named alone: two names listed together
    return [name]


def names_in_lists(text):
    """Product-looking names an answer puts in bold, at the start of a list item, or in a comma series. The
    assistants and their makers are left out, and so is a category written in capitals."""
    found = set()
    for name in [m.group(1) for m in list(_LEAD.finditer(text)) + list(_BOLD.finditer(text))] + list(_series(text)):
        name = name.strip(" .:-*")
        low = name.lower()
        words = low.split()
        if re.search(_JOIN, name):
            found |= {n for n in _joined(name, text) if n.lower() not in _GENERIC and n.lower() not in _PLATFORMS}
            continue
        if (len(name) >= 2 and low not in _GENERIC and words[0] not in _GENERIC and low not in _PLATFORMS and low not in _NOT_NAMES
                and low not in _ASSISTANTS and squeeze(low) not in _ASSISTANTS and not _category(low) and not (len(words) > 1 and words[0] in _VERBS)):
            found.add(name)
    whole = [n for n in found if re.search(_JOIN, n)]
    return {n for n in found if not any(n != w and n in w for w in whole)}     # "Hare" and "Newell & Newton" are pieces of "Hare, Wynn, Newell & Newton"


def untracked_in(text, brands):
    """The names an answer lists that are not on the roster, in the order the answer gives them. A name that
    contains a tracked name, or sits inside one, counts as tracked ("Lumen CRM", "Lumen"), and so does another
    spelling of one ("Otterly.AI" for OtterlyAI)."""
    known = {t.lower() for b in brands for t in [b.name] + list(b.aliases)}
    same = {squeeze(k) for k in known}
    names = [n for n in names_in_lists(text or "")
             if n.lower() not in known and squeeze(n) not in same and not any(k in n.lower().split() or n.lower() in k for k in known)]
    return sorted(names, key=lambda n: ((text or "").find(n), n))


def sentences(text):
    """The sentences of an answer. Each line is split on its own, so a heading or a list item never runs
    into the next one, and list markers and markdown are dropped."""
    out = []
    for line in (text or "").replace("*", "").replace("`", "").splitlines():
        line = re.sub(r"^\s*(?:#+|[-\u2022>]|\d+[.)])\s*", "", line)
        line = re.sub(r"\s+([,.;:)])", r"\1", re.sub(r"\s+", " ", line)).strip(" -#|")
        out += [s.strip(" -#|") for s in re.split(r"(?<=[.!?])\s+", line) if s.strip()]
    return out


def sentence_about(name, answers, used=()):
    """One sentence, from the newest answer that has one, saying what the engines say about `name`.
    -> (sentence, engine) or (None, None). Sentences already in `used` are skipped."""
    for a in sorted(answers, key=lambda a: a["day"], reverse=True):
        for s in sentences(a["text"]):
            if _pattern(name).search(s) and 40 <= len(s) <= 320 and len(s.split()) >= 7 and s not in used:
                return s, a["engine"]
    return None, None
