"""A made-up project with 30 days of made-up answers, so the report and the plan can be seen without a key.

Every brand here is fictional. The answers are generated, not fetched: nothing in the demo says
anything about a real product.
"""
import datetime
import json
import random
from pathlib import Path

from . import config, engines, research, score, traffic

TOML = '''[brand]
name = "Lumen"
domain = "lumen.example"
aliases = ["Lumen CRM"]
packages = ["lumen-sdk"]

[[competitor]]
name = "Harborline"
domain = "harborline.example"
packages = ["harborline-sdk"]

[[competitor]]
name = "Pipewell"
domain = "pipewell.example"
packages = ["pipewell-js"]

[[competitor]]
name = "Folio Desk"
domain = "foliodesk.example"
aliases = ["FolioDesk"]

[[competitor]]
name = "Tallyrow"
domain = "tallyrow.example"

[scan]
engines = ["chatgpt", "gemini", "perplexity", "aimode", "overview", "copilot"]
max_cost = 2.00

'''
def is_demo(cfg):
    """Is this project the made-up one `marmalade demo` builds? Its domain cannot exist: .example is reserved."""
    return cfg.brand.name == "Lumen" and cfg.brand.domain == "lumen.example"


PROMPTS = [
    ("best crm for a five person agency", "CRM for agencies", "shopper", 0.55),
    ("crm that agencies use to track client work", "CRM for agencies", "newcomer", 0.45),
    ("crm that syncs with gmail", "Gmail CRM", "shopper", 0.12),
    ("which crm works inside the gmail inbox", "Gmail CRM", "expert", 0.08),
    ("crm with a good api", "CRM with an API", "expert", 0.40),
    ("developer friendly crm for a startup", "CRM with an API", "newcomer", 0.30),
    ("cheap crm for a small business", "Cheap CRM", "shopper", 0.15),
    ("free crm with no user limit", "Cheap CRM", "newcomer", 0.05),
    ("simple crm for freelancers", "Cheap CRM", "newcomer", 0.22),
    ("harborline alternatives", "Alternatives", "names_competitor", 0.50),
    ("is lumen crm any good", "Brand", "names_you", 1.0),
]
# A question whose answers give advice and name no product: the plan lists it as an open question, a page nobody wins yet
OPEN = ("how can a small agency keep track of client follow-ups", "Client follow-ups", "newcomer")
OPEN_URLS = ["https://agencyplaybook.example/client-follow-ups", "https://smallagencyhq.example/blog/follow-up-system"]
RIVAL_BASE = {"Harborline": 0.62, "Pipewell": 0.44, "Folio Desk": 0.30, "Tallyrow": 0.18}
# How an answer to a developer's question installs each made-up package, for "What AI answers install"
INSTALL = {"Lumen": "pip install lumen-sdk", "Harborline": "pip install harborline-sdk", "Pipewell": "npm install pipewell-js"}
# What `marmalade audit --all --pages 40` would leave for lumen.example: the first 40 of the 212 pages its sitemap lists.
# robots.txt keeps two answer bots out of every one of them, as the site check says, and four have a fault of their own.
# Every page the read counts is here, in the order a project keeps them. (path, what else is wrong)
LISTED = 212
KEPT_OUT = "robots.txt keeps out Claude-SearchBot, Claude-User"
PAGES = [("/old-pricing", {"status": "answers 404"}), ("/blog/launch-week", {"noindex": "noindex in a meta tag"}), ("/docs/changelog", {"thin": "34 words of its own"}),
         ("/pricing-2025", {"redirect": "goes to https://lumen.example/pricing"}),
         *((path, {}) for path in (
             "/", "/pricing", "/agencies", "/docs/api", "/blog/crm-for-small-agencies", "/compare/harborline", "/docs", "/docs/quickstart", "/docs/install",
             "/docs/api/authentication", "/docs/api/contacts", "/docs/api/deals", "/docs/api/pipelines", "/docs/api/webhooks", "/docs/api/rate-limits",
             "/docs/api/errors", "/docs/sdk/python", "/docs/sdk/javascript", "/docs/guides/import-from-a-spreadsheet", "/docs/guides/inbox-sync",
             "/docs/guides/client-follow-ups", "/docs/guides/team-permissions", "/docs/guides/reports", "/docs/integrations/email", "/docs/integrations/chat",
             "/docs/integrations/webhooks", "/features", "/features/pipeline", "/features/client-portal", "/integrations", "/customers", "/compare/pipewell",
             "/blog", "/blog/inbox-sync-is-here", "/about", "/contact"))]
THIRD = ["https://www.g2.com/demo/best-small-business-crm", "https://www.capterra.com/demo/crm-for-agencies",
         "https://www.reddit.com/r/crm/comments/demo1/crm_that_actually_syncs_with_gmail", "https://www.reddit.com/r/smallbusiness/comments/demo2/what_do_small_agencies_use",
         "https://crmroundup.example/best-crm-2026", "https://agencytools.example/crm-comparison", "https://harborline.example/blog/gmail-crm-guide",
         "https://pipewell.example/compare/harborline", "https://www.youtube.com/watch?v=demo-crm-review", "https://docs.tallyrow.example/api"]
OWN = ["https://lumen.example/pricing", "https://lumen.example/agencies", "https://lumen.example/docs/api"]
SITE = {"robots": (False, "blocks Claude-SearchBot, Claude-User"), "llms_txt": (False, "not found"), "sitemap": (True, "212 URLs listed"),
        "renders": (True, "640 words readable without JavaScript"), "schema": (False, "no structured data on the home page"),
        # the checks that put no action on the plan, so the page shows the whole audit and the plan stays as it was
        "bots": (True, "a request that says it is GPTBot, OAI-SearchBot, ClaudeBot or PerplexityBot gets the page"),
        "signals": (True, "nothing asks AI to stay out of answers"), "snippets": (True, "no limit on quoting in the 4 pages read"),
        "indexable": (True, "the 4 pages read can be indexed"), "one_name": (True, '"Lumen" throughout'), "description": (True, "found"),
        "profiles": (False, "links no other profiles (sameAs)"), "llms_full": (False, "not found"),
        "sitemap_named": (True, "robots.txt names the sitemap"), "lastmod": (True, "212 of 212 entries carry a date")}


def _answer(rng, prompt, base, engine, lift):
    p_me = min(0.95, base + lift + {"chatgpt": 0.06, "perplexity": 0.03, "copilot": -0.04}.get(engine, 0))
    names = [n for n, p in RIVAL_BASE.items() if rng.random() < p * (0.7 if "gmail" in prompt and n == "Tallyrow" else 1.0)]
    rng.shuffle(names)
    me = rng.random() < p_me
    if me:
        names.insert(rng.randrange(0, len(names) + 1) if names else 0, "Lumen")
    urls = rng.sample(THIRD, rng.randint(1, 4))
    if me and rng.random() < 0.5 or (not me and rng.random() < 0.07):
        urls.append(rng.choice(OWN))
    listed = ", ".join(names[:-1]) + (" and " + names[-1] if len(names) > 1 else (names[0] if names else ""))
    text = (f"For \"{prompt}\", the options that come up most are {listed}. " if names else f"There is no single best answer for \"{prompt}\". ") + \
        "Teams usually weigh price, how well it fits their inbox and how much setup it needs before choosing. " \
        "It is worth trying two of them on a real client before committing."
    return text, urls


def _open_answer(rng):
    """An answer to the open question: advice that names no product, and now and then Lumen."""
    text = ("Keep one list of every client conversation, with a follow-up date on each, and go through it together once a week. "
            "Note what was promised and who owns it, so anyone on the team can pick up the thread.")
    if rng.random() < 0.12:
        text += " Lumen has a follow-up view built for this."
    return text, rng.sample(OPEN_URLS, rng.randint(0, 2))


def _traffic(rng, today):
    """A month of what a server log would show: AI bots reading lumen.example, and people arriving from AI answers."""
    pages = ["/", "/pricing", "/agencies", "/docs/api", "/blog/crm-for-small-agencies", "/compare/harborline", "/old-pricing"]
    bots = [("GPTBot", 9), ("ClaudeBot", 6), ("OAI-SearchBot", 5), ("PerplexityBot", 4), ("ChatGPT-User", 7), ("Perplexity-User", 3), ("Bytespider", 2)]
    rows = []
    for back in range(30):
        day = (today - datetime.timedelta(days=back)).isoformat()
        for name, rate in bots:
            for path in pages:
                hits = rng.randint(0, rate)
                if hits:
                    rows.append((day, "bot", name, path, hits, hits if path == "/old-pricing" else 0))
        for name, rate in (("ChatGPT", 6), ("Perplexity", 3), ("Gemini", 1), ("Copilot", 1)):
            for path in ("/", "/pricing", "/agencies", "/blog/crm-for-small-agencies"):
                visits = rng.randint(0, rate)
                if visits:
                    rows.append((day, "referral", name, path, visits, 0))
        for name, rate in (("ChatGPT", 2), ("Perplexity", 1)):    # visitors from AI answers who went on to start a trial
            won = rng.randint(0, rate) if back % 2 else 0
            if won:
                rows.append((day, "goal", name, "/signup/done", won, 0))
    return rows


def build(root):
    """Write the demo project into `root` and fill its database. Returns (cfg, conn): the loaded Config and an open connection to the database."""
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    toml = TOML + "".join(f'[[prompt]]\ntext = "{t}"\ntopic = "{topic}"\npersona = "{persona}"\n\n' for t, topic, persona in [q[:3] for q in PROMPTS] + [OPEN])
    (root / config.CONFIG).write_text(toml, encoding="utf-8")
    (root / "facts.md").write_text("# Facts about Lumen (demo)\n\n- Lumen is a CRM for small agencies.\n- Plans: Solo $12 a month, Team $29 a user a month.\n- 14-day free trial.\n- It does not include email marketing.\n", encoding="utf-8")
    db_file = root / config.DB
    if db_file.exists():
        db_file.unlink()
    cfg, conn = config.load(root), config.db(root)
    rng = random.Random(42)
    code = random.Random(11)                             # which answers install a package: its own draws, so the rest stay as they were
    today = datetime.date.today()
    base = {t: b for t, _, _, b in PROMPTS}
    for back in range(58, -1, -2):                       # a scan every other day, two 30-day periods
        day = today - datetime.timedelta(days=back)
        for p in cfg.prompts:
            if p["text"] == OPEN[0]:
                continue                                 # its answers come below, from their own draws
            for engine in cfg.engines:
                if rng.random() < 0.04:                  # the odd engine failure
                    continue
                lift = 0.0 if back > 30 else 0.10 + (0.25 if p["topic"] == "CRM with an API" and back < 16 else 0.0)
                text, urls = _answer(rng, p["text"], base[p["text"]], engine, lift)
                grade = None
                named = score.brands_in(text, cfg.brands)
                offered = [n for n in named if n in INSTALL]
                if p["topic"] == "CRM with an API" and offered and code.random() < 0.5:
                    text += f" From code, start with `{INSTALL[code.choice(offered)]}`."
                if named and rng.random() < 0.6:        # as if Jev had graded the answer
                    tones = {n: rng.choice(["positive", "positive", "neutral", "neutral", "mixed"]) for n in named}
                    grade = {"tones": tones, "recommended": named[0] if rng.random() < 0.6 else None, "model": engines.JUDGE_MODEL,
                             "mention": {n: 0.97 for n in named}}
                    if "Lumen" in named:
                        grade.update(tone=tones["Lumen"], wrong_product=False, pick="brand" if grade["recommended"] == "Lumen" else "none",
                                     wrong_fact=p["topic"] == "Cheap CRM" and rng.random() < 0.3)
                conn.execute("insert or replace into answers (day, prompt, country, topic, persona, engine, answered, text, brands, urls, queries, cost, grade) values (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                             (day.isoformat(), p["text"], p["country"], p["topic"], p["persona"], engine, 1, text,
                              json.dumps(named), json.dumps(urls), None, engines.ENGINES[engine]["est"],     # what a real scan would have been billed
                              json.dumps(grade) if grade else None))
    calm = random.Random(7)                              # the open question's own draws, so every other answer stays as it was
    for back in range(58, -1, -2):
        day = today - datetime.timedelta(days=back)
        for engine in cfg.engines:
            if calm.random() < 0.04:
                continue
            text, urls = _open_answer(calm)
            conn.execute("insert or replace into answers (day, prompt, country, topic, persona, engine, answered, text, brands, urls, queries, cost, grade) values (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                         (day.isoformat(), OPEN[0], cfg.country.upper(), *OPEN[1:], engine, 1, text, json.dumps(score.brands_in(text, cfg.brands)), json.dumps(urls), None,
                          engines.ENGINES[engine]["est"], None))
    conn.commit()
    traffic.save(conn, _traffic(rng, today))
    research.save_audit(conn, SITE)
    _checked(conn, today)
    research.write_plan(conn, cfg)
    _shipped(conn, cfg, today)
    return cfg, conn


def pages_read():
    """What a project keeps of each page in PAGES after `audit --all`: the address, what was found, its words and the
    words of its own. A page that did not answer has no words, and one that redirects has none of its own."""
    rows = []
    for i, (path, more) in enumerate(PAGES):
        words = None if "status" in more else 380 + i * 23 % 410
        own = None if words is None or "redirect" in more else 34 if "thin" in more else words - 150
        rows.append({"url": "https://lumen.example" + path, "findings": {"robots": KEPT_OUT, **more}, "words": words, "own": own})
    return rows


def _checked(conn, today):
    """What `marmalade audit --all` and `marmalade watch` would have left in the project."""
    pages = pages_read()
    counts = {kind: n for kind in ("status", "robots", "noindex", "thin", "redirect") if (n := sum(kind in r["findings"] for r in pages))}
    config.set_meta(conn, "pages_read", {"site": "lumen.example", "day": (today - datetime.timedelta(days=3)).isoformat(), "source": "sitemap",
                                         "listed": LISTED, "read": len(pages), "fine": 0, "with_a_problem": len(pages), "unread": 0, "not_judged": 0,
                                         "whole": False, "covered": False, "counts": counts, "pages": pages})
    config.set_meta(conn, "watch", {"marmalade_watch": 1, "site": "lumen.example", "day": today.isoformat(), "checks": {k: ok for k, (ok, _) in SITE.items()}})
    config.set_meta(conn, "watch_change", {"site": "lumen.example", "day": (today - datetime.timedelta(days=9)).isoformat(), "broke": ["robots"], "worse": [],
                                           "fixed": [], "fell": None, "down": False, "back": False})


# Work the demo agency "shipped", on the days the answers above start to name Lumen more: the proof section shows
# visibility before and since, with quotes. (id, title, topic, days ago, page)
SHIPPED = [("demo-agency-guide", "Publish the guide: how a five person agency runs its clients in one CRM", "CRM for agencies", 30,
            "https://lumen.example/agencies"),
           ("demo-api-docs", "Publish API docs with working code samples", "CRM with an API", 16, "https://lumen.example/developers")]


def _shipped(conn, cfg, today):
    for id_, title, topic, back, url in SHIPPED:
        prompts = [t for t, tp, _, _ in PROMPTS if tp == topic]
        day = today - datetime.timedelta(days=back)
        vis, n = research._visibility(conn, cfg, prompts, (day - datetime.timedelta(days=29)).isoformat(), day.isoformat())
        conn.execute("insert or replace into actions (id, kind, title, why, evidence, prompts, target, score, status, handoff, created, updated, baseline) "
                     "values (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                     (id_, "write", title, "The answers to these questions named Lumen less than its rivals.", "[]", json.dumps(prompts), url, 0.0,
                      "worked", f"{title}. Live at {url}.", day.isoformat(), day.isoformat(), json.dumps({"day": day.isoformat(), "visibility": vis, "answers": n, "url": url})))
    conn.commit()
