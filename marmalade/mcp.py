"""A small MCP server over stdio, so your own agent can read the numbers and work the plan.

    claude mcp add marmalade -- marmalade mcp

It speaks JSON-RPC 2.0, one message per line. The tools set up a project (status, prices, questions,
competitors, the site check), read the stored answers and the report, work the plan, write briefs and check drafts, set the
site beside rivals, and show what the watch and `marmalade fix` would say without posting or writing. No tool here spends money. Every paid command stays on the command line, which prints the price before it
asks anything.
"""
import json
import math
import re
import shlex
import sys

from . import __version__, build, config, engines, metrics, paste, research, scan, services

PAGES, MOST_PAGES = 100, 500    # pages run_site_check reads with all_pages unless told, and at most: more is a job for a terminal
PAGE_SECONDS = 45               # how long that read asks for pages; a client that waits a minute for a tool still gets the reply
COMPARE_SECONDS = 45            # and how long compare_sites waits for the sites
FILE_CHARS = 4000               # of any one text in plan_site_fixes (a file, a diff, a step for a person): an llms-full.txt can run to megabytes
NAME_CHARS = 2000               # of a site or a folder a caller names: nothing longer is a name
ECHO = 200                      # characters of the caller's own text that an error repeats
ERROR_CHARS = 2000              # and of a whole error

TOOLS = {
    "get_overview": ("Visibility, citation share, average position, the leaderboard, engines (each with where its citations come from, by kind of site), topics and the closest misses (questions nearly won) for the last N days.",
                     {"days": {"type": "integer", "description": "how many days back to read, 1 to 3650", "default": 30}}, []),
    "get_report": ("The report: one self-contained HTML page in html, with its card beside it (the headline, the numbers with their noise band, the leaderboard, alerts, the next steps with prices, and where the file is). It also writes marmalade-report.html in the project. If your interface can show an interactive page (an artifact, a canvas, a preview pane), show the html there; otherwise tell the user where the file is. The page loads nothing from the network. Free.",
                   {"days": {"type": "integer", "description": "the period to report on, 7, 30 or 90 days", "default": 30},
                    "html": {"type": "boolean", "description": "include the page itself (default true; false returns the card alone, a few KB)", "default": True}}, []),
    "read_questions": ("Every tracked question with your visibility on it and who wins it, weakest first.",
                     {"days": {"type": "integer", "description": "how many days back to read, 1 to 3650", "default": 30}}, []),
    "read_answers": ("Stored AI answers, newest first: full text, brands named in order, and cited URLs.",
                     {"prompt": {"type": "string", "description": "only answers to this exact question (the question text)"}, "engine": {"type": "string", "description": "only this engine, by its key: chatgpt, gemini, perplexity, aimode, overview, copilot or claude"}, "limit": {"type": "integer", "default": 10}}, []),
    "read_sources": ("What the engines cite: kinds of site, top sites, top pages, and your own cited pages.",
                     {"days": {"type": "integer", "description": "how many days back to read, 1 to 3650", "default": 30}}, []),
    "read_actions": ("The plan, highest impact first. Filter by status (open, doing, pitched, shipped, worked, no_change, skipped or stale) or by kind (write, fix, setup, listing or thread).",
                     {"status": {"type": "string"}, "kind": {"type": "string"}}, []),
    "read_action": ("Read one action by its id: the evidence behind it, and handoff, the instructions to hand a coding agent.", {"id": {"type": "string"}}, ["id"]),
    "set_action_status": ("Set an action's status. The values are open, doing, pitched, shipped, worked, no_change, skipped and stale. Use shipped when the work is live and pass its url: that records the baseline verify_actions compares against.",
                          {"id": {"type": "string"}, "status": {"type": "string"}, "url": {"type": "string", "description": "where the finished work lives"}}, ["id", "status"]),
    "run_analysis": ("Re-read the stored answers and rewrite the plan. Free: it makes no engine calls.", {"days": {"type": "integer", "description": "how many days back to read, 1 to 3650", "default": 30}}, []),
    "get_proof": ("What the shipped work changed: each plan action marked shipped, with visibility on its questions in the 30 days before "
                  "it went live and since, a quote from an answer before (not naming the brand) and since (naming it); then the newest answer "
                  "to each question on each engine against the one before, the brands added and dropped. Reads stored answers; free.", {}, []),
    "get_changes": ("What moved between the last two scans: answers gained and lost, first-time citations (your pages, new sources, competitors' pages), your pages that fewer answers cite, and a plain-text digest.", {}, []),
    "read_untracked_brands": ("Names the engines keep listing that are not tracked yet.", {"days": {"type": "integer", "description": "how many days back to read, 1 to 3650", "default": 30}}, []),
    "read_search_queries": ("The web searches ChatGPT ran before answering your questions, most frequent first: the phrases to have a page for.",
                            {"days": {"type": "integer", "description": "how many days back to read, 1 to 3650", "default": 30}}, []),
    "explain_question": ("For one tracked question (or the id of a plan action): the pages the engines cite, what each has (length, table, FAQ, prices, date, headings) and what your page lacks. Reads public pages; spends nothing.",
                         {"question": {"type": "string", "description": "a tracked question, or an action id"}, "days": {"type": "integer", "description": "how many days back to read, 1 to 3650", "default": 30}}, ["question"]),
    "recommend_next_steps": ("The few things worth doing now, most useful first: each has a reason, the command for it and the plan action it refers to. A step marked paid spends the user's money: tell them the command and its cost and let them run it. Use it once a scan exists (before the first scan, use get_status).",
                             {"limit": {"type": "integer", "default": 4}}, []),
    "get_brief": ("A full page brief for one write or fix action on the plan: the question, who the engines name now and what they say, the pages they cite and what those have, an outline, the requirements the page must meet, and the facts you may use. Reads public pages; spends nothing. Also saves briefs/ID.md. Other kinds of action have no outline: they return only their handoff, and check_page then errors.",
                  {"id": {"type": "string"}}, ["id"]),
    "check_page": ("Hold a draft against its brief. Pass `path` (a .md, .html or .txt draft inside the project folder) or `text` (the draft itself). Returns each requirement as met or not, and any figures that are not in facts.md.",
                   {"id": {"type": "string"}, "path": {"type": "string"}, "text": {"type": "string"}}, ["id"]),
    "verify_actions": ("Check whether shipped actions moved the answers for their questions. It needs a new scan after the shipped date, and a scan is paid.", {}, []),
    "get_status": ("Use it first when setting up, or before the first scan. Where the project stands: what is set and what is missing (brand, questions, competitors, engines, the Treg key, facts.md, Slack), the price of a full scan and of a first look, the spend cap, notes on a thin setup, and the next step. Free.", {}, []),
    "price_scan": ("What a scan would cost before anyone runs it. Free: it calls no engine. A scan is paid: show the user the command it returns and its price, and run it only after they say yes.",
                   {"engines": {"type": "string", "description": "comma-separated engine keys: chatgpt, gemini, perplexity, aimode, overview, copilot, claude; default: the project's engines"},
                    "sample": {"type": "integer", "description": "ask only this many questions, spread across topics"},
                    "repeats": {"type": "integer", "description": "1 to 5"},
                    "judge": {"type": "boolean", "description": "grade answers with Jev (on unless the project says judge = false; about $0.0001 an answer)"}}, []),
    "add_question": ("Track one more question, worded as a buyer would ask an AI assistant. A question with a tracked brand in it is asked but left out of the scores. Free.",
                     {"text": {"type": "string"}, "topic": {"type": "string"}, "intent": {"type": "string", "description": "problem, shortlist, choosing, versus or checking_you"},
                      "audience": {"type": "string"}, "country": {"type": "string", "description": "two letters, such as DE, when this question is for another market than the project's country"},
                      "language": {"type": "string", "description": "two letters, such as de, when it is asked in another language than the project's"}}, ["text"]),
    "add_competitor": ("Track one more competitor and re-read every stored answer with it included. Free.",
                  {"name": {"type": "string"}, "domain": {"type": "string"}, "aliases": {"type": "array", "items": {"type": "string"}}}, ["name"]),
    "get_paste_pack": ("The questions to ask in an AI app by hand, for free, with no key: the user opens the app (logged out or in a temporary chat is best), asks each "
                       "question in a new chat and copies the whole answer back. The same questions every week, so the trend compares like with like. "
                       "Give the user the questions; once they paste the answers, store them with import_pasted_answers. Spends nothing.",
                       {"engine": {"type": "string", "enum": list(paste.ENGINES), "default": "chatgpt"},
                        "questions": {"type": "integer", "description": "how many questions, 1 to 50", "default": paste.QUESTIONS}}, []),
    "import_pasted_answers": ("Store answers the user copied from an AI app themselves, scored like a scan's (the brands named, the links cited) and marked as pasted. "
                              "Only answers the user pasted from the app, word for word: never write, finish, summarise or improve one, and never store your own answer "
                              "to a question. An answer already stored is kept once. Free.",
                              {"engine": {"type": "string", "enum": list(paste.ENGINES), "description": "the app the answers came from"},
                               "answers": {"type": "array", "items": {"type": "object", "properties": {"question": {"type": "string"}, "answer": {"type": "string"}},
                                                                     "required": ["question", "answer"]},
                                           "description": "each question exactly as get_paste_pack gave it, with the answer the user pasted"}}, ["engine", "answers"]),
    "draft_llms_txt": ("A draft llms.txt for the brand's site, or any public site: the plain index of key pages that AI agents read first, from the sitemap and each page's title and description. "
                       "Free, no key; it reads up to `pages` public pages. It is a draft: show it to the user to read and fix before it goes live at /llms.txt.",
                       {"site": {"type": "string", "description": "a site, such as example.com (default: the brand's domain)"},
                        "pages": {"type": "integer", "description": "how many pages to read, 5 to 200", "default": 40}}, []),
    "check_identity": ("Check that the brand's site, or any public site, tells AI which company it is: structured data that names it, sameAs links to its other profiles, "
                       "one name everywhere and a description. Lists sites that share its name (cited in stored answers, or the name at .com, .ai, .io and so on) "
                       "and returns a JSON-LD draft for the home page. Free, no key. Show the draft to the user to check before it goes live.",
                       {"site": {"type": "string", "description": "a site, such as example.com (default: the brand's domain)"}}, []),
    "run_site_check": ("Check whether AI bots can read the brand's site: robots.txt, the CDN or firewall, llms.txt, sitemap, text without JavaScript, structured data and, "
                       "for a site with docs, Markdown that coding agents can read. pricing says whether the prices in facts.md show on the pricing page without JavaScript. "
                       "In a project with answers, dead_pages, noindex_pages and canonical_pages list the pages of the brand's site that AI answers cite and that now "
                       "return 404 or 410, tell search engines not to index them, or name another page in their canonical tag. readiness holds the AI-readiness score out of 100 "
                       "(capped_by names the check that holds it down), fix gives the free command that drafts the fix for each failed check, and kit is the command that "
                       "writes every drafted fix into one folder with a checklist. benchmark, when there is one, says where the score sits among startup sites. With "
                       f"all_pages it also reads the pages the sitemap lists (or the ones linked from the home page), up to pages ({PAGES} unless told, {MOST_PAGES} at most), "
                       f"and asks for no more of them once {PAGE_SECONDS} seconds have passed: pages_read holds the counts and the pages AI bots cannot read or use, each with "
                       "the reason, and the score does not change. When the time runs out it returns what it read, with partial true and stopped saying how many of the pages "
                       "found were read. "
                       "A bigger site is a job for `marmalade audit --all` in a terminal. In a project it saves what it read: the result of each check and, with "
                       "all_pages, the word count of each page and the list the report shows. A read that stopped short leaves a fuller saved list as it is. "
                       "Reads public pages; spends nothing.",
                       {"all_pages": {"type": "boolean", "description": "also read every page and name the ones with a problem", "default": False},
                        "pages": {"type": "integer", "description": f"with all_pages: the most pages to read, 1 to {MOST_PAGES}", "default": PAGES}}, []),
    "read_picks": ("Which packages the stored answers of the last N days install or import: coding_agents first, then others, each with its packages (yours and your "
                   "competitors' marked when marmalade.toml lists them under packages) and missed, the questions where another package was picked and yours was "
                   "not. Free: it reads stored answers, asks no engine and changes nothing.",
                   {"days": {"type": "integer", "description": "how many days back to read, 1 to 3650", "default": 30}}, []),
    "compare_sites": ("Your site and up to four others, checked the same way and set side by side, as data: sites (yours first, each with its score, every "
                      "check and where the score sits among startup sites), they_pass_you_fail (each with the command that drafts your fix) and you_pass_they_fail. "
                      f"It waits {COMPARE_SECONDS} seconds at most: a site not finished by then has no results, and notes names it. "
                      "Free, no key: it reads each site's public pages with the requests run_site_check makes. It saves nothing and never changes a site.",
                      {"sites": {"type": "array", "items": {"type": "string"}, "description": "the sites to compare with, up to 4 (default: the sites of the competitors the project tracks)"},
                       "site": {"type": "string", "description": "your site, when it is not the brand's domain"}}, []),
    "check_site_changes": ("Whether AI bots can still read the brand's site: what `marmalade watch --no-post` reports, held against the last watch run in this project: "
                           "broke, fixed, worse, failing (with the date each started), the score then and now, and alert. A change is read twice before it counts, so "
                           "allow half a minute or so. Free: it reads public pages and asks no engine. It never posts to a channel, never writes a schedule and records nothing, "
                           "so the next `marmalade watch` still announces the change. A watch kept with --state, as in GitHub Actions, is not read.", {}, []),
    "plan_site_fixes": ("What `marmalade fix --dry-run` would write into a site's own code, as data. written lists each file that would be written (nothing is "
                        "written): a new file with its content, a file that exists with a diff of the lines that change and none of the lines around them. already "
                        "is what is in place, left is what stays with a person (what, why, how), blockers is what would stop a real run, notes is what else to "
                        "know, and score holds the score now and the one to expect. site, repo, framework, evidence, dry_run and indexnow_key say what was planned "
                        f"and how the code was recognised. Any text longer than {FILE_CHARS:,} characters is cut, and notes says where. apply is the command that "
                        "writes the plan, and then says what to do with it: show the plan to the person first. repo must be inside a git work tree, and not the "
                        "home folder, a folder above it or a folder whose name starts with a dot. Free: it reads the repository and the site's public pages. "
                        "It never writes a file, never makes a branch and never commits. To apply, the person, or you with their yes, runs `marmalade fix` in a "
                        "terminal: apply holds the command.",
                        {"repo": {"type": "string", "description": "the folder of the site's own code, in a git repository, absolute or relative to the project folder"},
                         "site": {"type": "string", "description": "the live site that code serves (default: the brand's domain)"},
                         "training": {"type": "string", "enum": ["keep", "block", "allow"], "description": "bots that only collect training data", "default": "keep"}}, ["repo"]),
    "get_brand_facts": ("How the engines describe the brand (not facts.md, which holds what is true): the newest sentence naming it from each engine, and the tone mix when answers were graded.", {"days": {"type": "integer", "description": "how many days back to read, 1 to 3650", "default": 30}}, []),
    "get_webmaster": ("What Bing and Google themselves report about the brand in their AI answers, from exports imported with `marmalade webmaster FILE`: "
                      "Bing's citations of its pages and the grounding queries the AI searched, Search Console's AI impressions and clicks, each page with how many "
                      "tracked answers cite it, and Bing's queries the questions do not cover yet. Free; empty until the user imports an export.",
                      {"days": {"type": "integer", "description": "the period of tracked answers to compare with, 1 to 3650", "default": 30}}, []),
    "get_ai_traffic": ("AI bots on the brand's site and visits that came from AI answers, from server logs imported with `marmalade traffic LOGFILE`. "
                       "Bots whose companies publish their addresses are checked against them: verified_hits came from those addresses, fake_hits "
                       "used a bot's name from other addresses and are left out of every count. never_read lists the sitemap's pages no AI bot read.", {"days": {"type": "integer", "description": "how many days back to read, 1 to 3650", "default": 30}}, []),
    "get_search_volume": ("Estimated searches a month in AI tools for each topic, brand name and question, from the last `marmalade volume` (a paid refresh: run it only after the user says yes to its price).", {}, []),
}


AGENCY_TOOLS = {
    "get_hq": ("The agency's HQ as data: totals (active clients, retainers, spend against the caps, how many need attention), the "
               "clients that need attention with severity (urgent or watch) and the rule behind each, every client's numbers, owners, "
               "renewals and pitches. Also rewrites hq.html. Reads stored answers; spends nothing.",
               {"days": {"type": "integer", "description": "the period, 7, 30 or 90 days", "default": 30}}, []),
    "list_clients": ("Every client in agency.toml: name, folder, owner, status, retainer and renewal date. Use a client's name or folder "
                     "as `client` in the other tools.", {}, []),
    "price_agency_run": ("What `marmalade agency run` would ask this week, client by client, inside monthly_cap and per_client_cap: "
                         "answers, estimated dollars, and why a client is skipped. Spends nothing; the run itself is a paid command "
                         "for the person to agree to.", {}, []),
}
CLIENT_ARG = {"client": {"type": "string", "description": "the client, by its name or folder from list_clients"}}


def agency_root(root):
    """`root` when it is an agency workspace (agency.toml and no marmalade.toml of its own), else None."""
    from pathlib import Path
    r = Path(root)
    return r if (r / "agency.toml").is_file() and not (r / config.CONFIG).is_file() else None


def tools(root="."):
    """The tools this server offers in `root`: a project's own, or in an agency workspace the agency's plus every
    project tool with a `client` argument."""
    if not agency_root(root):
        return TOOLS
    out = dict(AGENCY_TOOLS)
    for n, (d, props, req) in TOOLS.items():
        out[n] = (d + " In an agency workspace, name the client.", {**CLIENT_ARG, **props}, ["client", *req])
    return out


def _client_folder(root, name):
    from .agency import workspace
    agency = workspace.load(root)
    want = (name or "").strip().lower()
    for c in agency.clients:
        if want in (c.name.lower(), c.folder.lower(), c.path.name.lower()):
            return c.path
    raise ValueError(f"no client {name!r}: list_clients names them")


def _agency_call(name, args, root):
    from .agency import commands, hq, workspace
    agency = workspace.load(root)
    if name == "get_hq":
        data = hq.collect(agency, _int(args, "days", 30, 1, 3650))
        hq.write(agency, data)
        return data
    if name == "list_clients":
        return [{"name": c.name, "folder": c.folder, "owner": c.owner, "status": c.status, "retainer": c.retainer,
                 "renews": c.renews.isoformat() if c.renews else None} for c in agency.clients]
    if name == "price_agency_run":
        rows, total = commands._plan_run(agency.root, agency)
        return {"total": round(total, 4), "monthly_cap": agency.monthly_cap, "per_client_cap": agency.per_client_cap,
                "clients": [{"client": r["client"].name, "answers": r["n"], "estimate": round(r["est"], 4),
                             "spent_this_month": round(r["spent"], 4), "skipped": r["skip"] or None} for r in rows],
                "command": "marmalade agency run --yes"}
    raise ValueError(f"unknown tool: {name}")


# Prompts: the plugin's slash commands, served by the server itself so any MCP client has them without the plugin.
# marmalade/prompts/*.md are the source; plugin/commands/ holds the same files (a test keeps them identical).
PROJECT_PROMPTS = ("setup", "site-check", "report", "next-action", "build-page")
AGENCY_PROMPTS = ("setup", "monday", "pitch")


def _prompt_file(name):
    from importlib import resources
    return resources.files("marmalade").joinpath("prompts", f"{name}.md")


def _front(text):
    """A prompt file -> (description, argument hint, body)."""
    meta, body = {}, text
    if text.startswith("---\n"):
        head, _, body = text[4:].partition("\n---\n")
        for line in head.splitlines():
            k, _, v = line.partition(":")
            meta[k.strip()] = v.strip().strip('"')
    return meta.get("description", ""), meta.get("argument-hint", ""), body.lstrip("\n")


def prompts(root="."):
    """The prompts this server offers in `root` -> [{name, description, arguments}]."""
    names = AGENCY_PROMPTS if agency_root(root) else PROJECT_PROMPTS
    out = []
    for n in names:
        desc, hint, _ = _front(_prompt_file(n).read_text(encoding="utf-8"))
        args = [{"name": "arguments", "description": hint or "what the command is about", "required": False}] if hint else []
        out.append({"name": n, "description": desc, "arguments": args})
    return out


def get_prompt(name, args, root="."):
    if name not in {p["name"] for p in prompts(root)}:
        raise ValueError(f"no prompt {name!r} here: prompts/list names them")
    desc, _, body = _front(_prompt_file(name).read_text(encoding="utf-8"))
    given = str((args or {}).get("arguments") or "").strip()
    return {"description": desc, "messages": [{"role": "user", "content": {"type": "text", "text": body.replace("$ARGUMENTS", given)}}]}


# Resources: what an agent reads without calling a tool. All read-only, all from what the folder already holds.
PROJECT_RESOURCES = {
    "marmalade://project/overview": ("Overview", "application/json", "The headline numbers, leaderboard, engines and alerts for the last 30 days."),
    "marmalade://project/plan": ("Plan", "application/json", "Every open action on the plan, highest score first, with its kind, why and target."),
    "marmalade://project/report": ("Report", "text/html", "The report page itself: one self-contained HTML file, rewritten from stored answers."),
    "marmalade://project/facts": ("Facts", "text/markdown", "facts.md: what is true about the brand, which answers are checked against."),
    "marmalade://project/config": ("Settings", "text/plain", "marmalade.toml: the brand, competitors, engines and questions."),
}
AGENCY_RESOURCES = {
    "marmalade://agency/hq": ("HQ", "application/json", "The agency's HQ as data: totals, who needs attention and why, every client, renewals."),
    "marmalade://agency/hq.html": ("HQ page", "text/html", "The HQ page itself, rewritten from each client's stored answers."),
    "marmalade://agency/config": ("Agency settings", "text/plain", "agency.toml: the agency, its brand, its spend caps and its clients."),
}


def resources(root="."):
    table = AGENCY_RESOURCES if agency_root(root) else PROJECT_RESOURCES
    return [{"uri": u, "name": n, "mimeType": t, "description": d} for u, (n, t, d) in table.items()]


def read_resource(uri, root="."):
    """One resource -> its text. Nothing here is scanned or paid for."""
    from pathlib import Path
    if agency_root(root):
        if uri not in AGENCY_RESOURCES:
            raise ValueError(f"no resource {uri!r} here: resources/list names them")
        if uri == "marmalade://agency/config":
            return (Path(root) / "agency.toml").read_text(encoding="utf-8")
        from .agency import hq, workspace
        agency = workspace.load(root)
        data = hq.collect(agency)
        path = hq.write(agency, data)
        return json.dumps(data, indent=1, default=str) if uri.endswith("/hq") else path.read_text(encoding="utf-8")
    if uri not in PROJECT_RESOURCES:
        raise ValueError(f"no resource {uri!r} here: resources/list names them")
    if uri == "marmalade://project/facts":
        f = Path(root) / "facts.md"
        return f.read_text(encoding="utf-8") if f.exists() else ""
    if uri == "marmalade://project/config":
        return (Path(root) / config.CONFIG).read_text(encoding="utf-8")
    cfg, conn = config.load(root), config.db(root)
    try:
        if uri.endswith("/overview"):
            return json.dumps(_call("get_overview", {}, cfg, conn), indent=1, default=str)
        if uri.endswith("/plan"):
            return json.dumps(_call("read_actions", {"status": "open", "limit": 100}, cfg, conn), indent=1, default=str)
        path, _ = services.write_report(cfg, conn, 30)
        return path.read_text(encoding="utf-8")
    finally:
        conn.close()


def call_tool(name, args, root="."):
    """Run one tool against the project in `root` and return its result as plain data. In an agency workspace the agency's
    own tools run there, and every other tool runs in the client folder that `client` names."""
    if agency_root(root):
        if name in AGENCY_TOOLS:
            return _agency_call(name, args, root)
        if name not in TOOLS:
            raise ValueError(f"unknown tool: {name}")
        args = dict(args)
        root = _client_folder(root, _text(args, "client", required=True))
        args.pop("client", None)
    cfg, conn = config.load(root), config.db(root)
    try:
        return _call(name, args, cfg, conn)
    finally:
        conn.close()                    # the server lives for a whole session: do not leave a handle open per call


def _int(args, key, default, low, high):
    """A whole number from the caller, held inside sensible bounds."""
    v = args.get(key)
    if v is None:
        return default
    try:
        f = float(v) if not isinstance(v, bool) and isinstance(v, (int, float, str)) else math.nan
    except ValueError:
        f = math.nan
    if not math.isfinite(f):
        raise ValueError(f"{key} must be a whole number")
    return max(low, min(high, int(f)))


def _text(args, key, required=False):
    """Text from the caller, or None. Anything else is refused, so a stray number or null never lands in marmalade.toml."""
    v = args.get(key)
    if v is None or (isinstance(v, str) and not v.strip()):
        if required:
            raise ValueError(f"{key} is required")
        return None
    if not isinstance(v, str):
        raise ValueError(f"{key} must be text")
    return v.strip()


PAGE_ROWS = 100         # pages listed in pages_read: an agent reads every byte, and the counts above them cover the whole run


def _every_page(cfg, conn, res, limit):
    """`audit --all` for an agent: the same read, with only the pages that have something to say, and at most PAGE_ROWS of them."""
    if all(ok is None for ok, _ in res.values()):
        return None
    from . import sweep
    result = sweep.sweep(cfg.brand.domain, limit=limit, deadline=PAGE_SECONDS)
    research.save_pages(conn, sweep.page_rows(result))
    sweep.keep(conn, cfg.brand.domain, result)                 # what the report shows, as `audit --all` keeps it
    conn.commit()
    order = list(sweep.KINDS)
    worth = sorted((r for r in result["pages"] if r["findings"] or r["not_judged"]),
                   key=lambda r: min((order.index(k) for k in r["findings"]), default=len(order)))
    out = {**result, "pages": worth[:PAGE_ROWS], "pages_left_out": max(0, len(worth) - PAGE_ROWS)}
    if result["stopped"]:           # out of time, or the site stopped answering: said where an agent reads first
        out["partial"] = True
        out["stopped"] = next((n for n in result["notes"] if n.startswith(sweep.STOPPED)), "Stopped before every page was read.")
    return out


def _named(args, key, required=False):
    """A site or a folder from the caller: text as long as a name can be. A longer one is refused and not read back."""
    v = _text(args, key, required)
    if v is not None and len(v) > NAME_CHARS:
        raise ValueError(f"{key} is {len(v):,} characters long, and no site or folder has a name that long")
    return v


def _public_site(raw):
    """A typed site as the command line reads it, or a ValueError with the sentence it would show."""
    try:
        return services.site_arg(raw, "audit")
    except SystemExit as e:
        raise ValueError(str(e)) from None


def _compare(args, cfg):
    """`audit --vs` for an agent: the same sites, the same checks, the same table as data."""
    from . import compare
    given = args.get("sites")
    if given is not None and not (isinstance(given, list) and all(isinstance(s, str) for s in given)):
        raise ValueError('sites must be a list of sites, such as ["rival.com"]')
    mine = _named(args, "site")
    mine = _public_site(mine) if mine else cfg.brand.domain
    if not mine:
        raise ValueError("set [brand] domain in marmalade.toml first, or pass site")
    typed = [s.strip() for s in given or [] if s.strip()]
    if long := [s for s in typed if len(s) > NAME_CHARS]:
        raise ValueError(f"sites holds a name {len(long[0]):,} characters long, and no site has a name that long")
    named, notes = typed or [c.domain for c in cfg.competitors if c.domain], []
    if not typed and (bare := [c.name for c in cfg.competitors if not c.domain]):
        notes.append(f"Left out, because marmalade.toml gives no site: {', '.join(bare)}.")
    if not named:
        raise ValueError("no competitor in marmalade.toml has a site: pass sites, or add a domain under [[competitor]]")
    key = lambda s: s.lower().removeprefix("www.").rstrip("/")
    sites, unusable, seen, again = [mine], {}, {key(mine)}, []
    for raw in named:
        site, usable = raw, True
        dotted = "." in raw.split("//")[-1].split("/")[0]
        if typed:
            try:
                site = _public_site(raw)
            except ValueError:          # one rival that cannot be read gets an empty column, the others still count
                usable = False
        else:
            usable = dotted and research._public(f"https://{raw.split('/')[0]}/")
        if key(site) in seen:
            again.append(site)
            continue
        seen.add(key(site))
        sites.append(site)
        if not usable:
            unusable[site] = "not a public site, or it does not resolve from this machine" if dotted else "that is not a site name, such as rival.com"
    if again:
        notes.append(f"Your own site, or a site named twice, is counted once: {', '.join(again)}.")
    if len(sites) == 1:
        raise ValueError("name at least one site other than your own in sites")
    if len(sites) > compare.MOST + 1:
        if typed:
            raise ValueError(f"sites takes up to {compare.MOST} sites, and {len(sites) - 1} were named")
        notes.append(f"Left out, because {compare.MOST} sites is the most for one table: {', '.join(sites[compare.MOST + 1:])}.")
        sites = sites[:compare.MOST + 1]
    asked = [s for s in sites if s not in unusable]
    results = compare.audit(asked, failed=unusable, longest=COMPARE_SECONDS)
    if late := [s for s in asked if unusable.get(s, "").startswith(compare.SLOW)]:
        notes.append(f"Not finished after {COMPARE_SECONDS} seconds, so not compared: {', '.join(late)}. In a terminal, `marmalade audit --vs` waits "
                     f"up to {compare.LONGEST} seconds.")
    notes.append("The price check is left out here, so every site is judged alike.")
    return {**compare.build(sites, results, unusable), "notes": notes}


def _site_changes(cfg, conn):
    """One watch look at the project's site, read only: saving it would make the scheduled watch treat a change as already told."""
    from . import watch
    site = cfg.brand.domain
    if not site:
        raise ValueError("set [brand] domain in marmalade.toml first")
    saved = config.get_meta(conn, "watch")
    saved = saved if watch.valid(saved) and saved["site"] == site else None
    found = watch.run(site, saved)
    note = ("Nothing was recorded or posted. The next `marmalade watch` run still announces these changes." if saved else
            "No watch of this site has run in this project, so there is nothing to compare with: this is a first look, and it was not "
            "recorded. Run `marmalade watch` in a terminal to start one.")
    return {**watch.data(found, [], {}, "this project's database"), "recorded": False, "note": note}


def _fix_dry_run(site, repo, training, key):
    """The one call into fix.py that plans. It always asks for the dry run, so the tool cannot write, whatever the caller sends."""
    from . import fix
    try:
        return fix.run(site, repo, dry_run=True, training=training, key=key)
    except fix.FixError as e:
        raise ValueError(str(e)) from None


def _site_code(raw, root):
    """The folder `repo` names -> its real path, or a ValueError before anything in it is read. The plan hands back lines
    of the files it would change, so the folder has to be a site's code in a git work tree: never the home folder, a
    folder above it, or a folder whose name starts with a dot (.ssh, .config)."""
    import shutil
    from pathlib import Path

    from . import fix
    typed = Path(raw).expanduser()
    try:
        repo = (typed if typed.is_absolute() else Path(root) / typed).resolve()       # where it really is, behind any link or ".."
        there = repo.is_dir()
    except OSError as e:                        # a name too long for the disk, a loop of links
        raise ValueError(f"repo cannot be read as a folder: {e.strerror or type(e).__name__}") from None
    try:
        home = Path.home().resolve()
    except (RuntimeError, OSError):
        home = None
    if repo == Path(repo.anchor) or (home is not None and home.is_relative_to(repo)):
        raise ValueError("repo must be the folder of one site's code, not the home folder or a folder above it")
    if any(part.startswith(".") for part in repo.parts[1:]):
        raise ValueError("repo must not be, or sit inside, a folder whose name starts with a dot, such as .ssh or .config")
    if not there:
        raise ValueError(f"There is no folder {repo}.")
    if shutil.which("git") is None:
        raise ValueError("git is not installed here, so this tool cannot tell whether repo is a repository. `marmalade fix --dry-run` in a terminal shows the plan")
    try:
        # the check `fix` makes: it asks git where the work tree is, starts no program the repository names, and gives the folder in git's spelling
        top, _, repo = fix._repository(repo, pipes=False)
    except fix.FixError as e:
        raise ValueError(str(e)) from None
    if top is None:
        raise ValueError(f"{repo} is not a folder git tracks, so this tool does not read it. In a site's own repository it does; anywhere else, "
                         "`marmalade fix --dry-run` in a terminal shows the plan")
    return repo


def _changes_only(diff):
    """A diff without the lines around each change: the file and hunk headers, and the lines that go and come. The
    lines around a change are the repository's own text, and showing the plan does not need them."""
    return "".join(line for line in diff.splitlines(keepends=True) if line.startswith(("+", "-", "@@")))


def _held(value, where, cut):
    """`value` with every text in it held to FILE_CHARS, however deep it sits. `cut` gets the place of each one cut."""
    if isinstance(value, str) and len(value) > FILE_CHARS:
        cut.append(where)
        return f"{value[:FILE_CHARS]}\n... cut here, {len(value) - FILE_CHARS:,} more characters"
    if isinstance(value, list):
        return [_held(v, f"{where}[{i}]", cut) for i, v in enumerate(value)]
    if isinstance(value, dict):
        return {k: _held(v, f"{where}.{k}" if where else str(k), cut) for k, v in value.items()}
    return value


def _fix_plan(args, cfg, conn):
    """`fix --dry-run` for an agent: the plan, and the command that writes the same plan."""
    from pathlib import Path

    from . import ready
    repo = _site_code(_named(args, "repo", required=True), cfg.root)
    training = _text(args, "training") or "keep"
    if training not in ("keep", "block", "allow"):
        raise ValueError("training is keep, block or allow")
    site = _named(args, "site")
    try:
        site = services.site_arg(site, "fix") if site else cfg.brand.domain
    except SystemExit as e:
        raise ValueError(str(e)) from None
    if not site:
        raise ValueError("set [brand] domain in marmalade.toml first, or pass site")
    # The project's own site is applied from the project, which holds its IndexNow key. Any other site is applied by
    # name, and `marmalade fix SITE` reads no project: it makes a key of its own.
    own = site == cfg.brand.domain
    stored = config.get_meta(conn, "indexnow") or {}
    key = stored.get("key") if own and stored.get("site") == site else None
    made = _fix_dry_run(site, repo, training, key)
    for unwritten in ("next", "undo", "branch"):        # nothing was written: there is no branch, nothing to commit and nothing to take back
        made.pop(unwritten, None)
    for w in made.get("written", []):
        if "diff" in w:
            w["diff"] = _changes_only(w["diff"])
    cut = []
    made = _held(made, "", cut)
    notes = made.setdefault("notes", [])
    if cut:
        notes.append(f"Text longer than {FILE_CHARS:,} characters was cut, and says so where it stops: {', '.join(cut)}.")
    planned = made.get("indexnow_key")
    if planned != key and any(w["path"].rsplit("/", 1)[-1] == f"{planned}.txt" for w in made.get("written", [])):
        notes.append("The real run makes its own IndexNow key, so the key file it writes will have another name than the one shown here.")
    flags = f"--repo {shlex.quote(str(repo))}" + (f" --training {shlex.quote(training)}" if training != "keep" else "")
    apply = f"marmalade -C {shlex.quote(str(Path(cfg.root).resolve()))} fix {flags}" if own else f"marmalade fix {shlex.quote(ready.typed(site))} {flags}"
    return {**made, "apply": apply, "then": "Show this plan to the person. After their yes, run the command in apply."}


def _call(name, args, cfg, conn):
    """The body of every tool: pick the work by name. Raises on bad input, which `handle` turns into an error reply."""
    days = _int(args, "days", 30, 1, 3650)
    if name == "get_overview":
        m = metrics.compute(conn, cfg, days)
        return {k: m[k] for k in ("brand", "days", "from", "to", "answers", "me", "before", "board", "engines", "topics", "alert_items", "misses", "accuracy", "alerts", "stability", "cost")}
    if name == "get_report":
        path, m = services.write_report(cfg, conn, days)
        card = services.report_card(cfg, conn, days, path, m)
        if args.get("html") is not False:
            card["html"] = path.read_text(encoding="utf-8")
        return card
    if name == "read_questions":
        return metrics.compute(conn, cfg, days)["prompts"]
    if name == "read_answers":
        sql, a = "select id, day, prompt, engine, brands, urls, queries, text from answers where answered = 1", []
        for col in ("prompt", "engine"):
            if args.get(col):
                sql += f" and {col} = ?"
                a.append(args[col])
        return config.rows(conn, sql + " order by day desc, id desc limit ?", (*a, _int(args, "limit", 10, 1, 50)))
    if name == "read_sources":
        return metrics.compute(conn, cfg, days)["sources"]
    if name == "read_actions":
        if args.get("kind") and args["kind"] not in research.KINDS:
            raise ValueError(f"kind must be one of {', '.join(research.KINDS)}")
        return [{k: a[k] for k in ("id", "kind", "status", "score", "title", "why", "target", "prompts")}
                for a in research.plan(conn, args.get("status"), args.get("kind"))]
    if name == "read_action":
        r = config.rows(conn, "select * from actions where id = ?", (args["id"],))
        if not r:
            raise KeyError(f"no action {args['id']}: call read_actions for the ids")
        return r[0]
    if name == "set_action_status":
        return research.set_status(conn, cfg, args["id"], args["status"], url=args.get("url"))
    if name == "run_analysis":
        return research.write_plan(conn, cfg, days)
    if name == "get_proof":
        from . import proof
        return proof.compute(conn, cfg)
    if name == "get_changes":
        m = metrics.compute(conn, cfg, 30)
        return {"changes": m["changes"], "alerts": m["alerts"], "alert_items": m["alert_items"], "health": m["health"], "digest": metrics.digest(m)}
    if name == "read_untracked_brands":
        return metrics.untracked(metrics.window(conn, days), cfg)
    if name == "read_search_queries":
        return metrics.compute(conn, cfg, days)["searches"]
    if name == "explain_question":
        hit = config.rows(conn, "select prompts from actions where id = ?", (args["question"],))
        return research.why(conn, cfg, hit[0]["prompts"][0] if hit and hit[0]["prompts"] else args["question"], days)
    if name == "recommend_next_steps":
        return build.next_steps(conn, cfg, _int(args, "limit", 4, 1, 8))
    if name == "get_brief":
        b = build.brief(conn, cfg, args["id"])
        return {"saved_to": str(build.save_brief(cfg.root, b)), "brief": b, "markdown": build.brief_markdown(b)}
    if name == "check_page":
        b = build.load_brief(cfg.root, conn, cfg, args["id"])
        if "needs" not in b:
            raise ValueError(f"action {args['id']} is not a page, so there is nothing to check")
        if args.get("text"):
            draft = args["text"]
        elif args.get("path"):
            from pathlib import Path
            target = Path(args["path"])
            target = (target if target.is_absolute() else cfg.root / target).resolve()
            root = Path(cfg.root).resolve()
            if not target.is_relative_to(root):
                raise ValueError("path must be a file inside the project folder. Pass the draft as text instead")
            if target.suffix.lower() not in DRAFTS or any(part.startswith(".") for part in target.relative_to(root).parts):
                raise ValueError("path must be a .md, .html or .txt draft, not a settings or data file. Pass the draft as text instead")
            draft = target.read_text(encoding="utf-8")
        else:
            raise ValueError("pass path or text")
        c = build.check(draft, b, cfg)
        return dict(c, summary=build.check_text(c, b))
    if name == "verify_actions":
        return research.verify(conn, cfg)
    if name == "get_status":
        return dict(services.doctor_data(cfg, conn), status=services.status_data(cfg, conn))
    if name == "price_scan":
        only = args.get("engines")
        if only is not None and not isinstance(only, str) and not (isinstance(only, list) and all(isinstance(e, str) for e in only)):
            raise ValueError("engines must be engine keys, such as chatgpt,overview")
        only = [e.strip().lower() for e in (only.split(",") if isinstance(only, str) else only or []) if e.strip()] or None
        sample, repeats = _int(args, "sample", None, 1, 10000), _int(args, "repeats", None, 1, 5)
        judge = args["judge"] if isinstance(args.get("judge"), bool) else None
        n, est = scan.estimate(cfg, only, sample, repeats, judge=judge)
        n_now, est_now = scan.estimate(cfg, only, sample, repeats, judge=judge, conn=conn)
        command = "marmalade scan" + (f" --engines {shlex.quote(','.join(only))}" if only else "") + (f" --sample {sample}" if sample else "") + (f" --repeats {repeats}" if repeats else "") + ({True: " --judge" if not cfg.judge else "", False: " --no-judge"}.get(judge, ""))
        free = engines.on_plan(only or cfg.engines, cfg.judge if judge is None else judge, cfg.router)
        return {"answers": n, "estimate": round(est, 4), "cap": cfg.max_cost, "over_cap": est > cfg.max_cost, "command": command, "paid": not free,
                "today": {"answers": n_now, "estimate": round(est_now, 4), "why": "a scan run today asks only what has no answer yet today"},
                "note": ("Not billed through Treg: every engine is a coding agent on this machine, on the user's own plan. It still uses that plan, "
                         "so tell the user the command and how many answers it asks, and let them run it.") if free else
                        "A paid scan. Tell the user the command and the price and let them run it."}
    if name == "add_question":
        added = config.add_prompt(cfg.root, _text(args, "text", required=True), _text(args, "topic") or "General", "newcomer",
                                  config._intent(_text(args, "intent")), _text(args, "audience"), country=_text(args, "country"), language=_text(args, "language"))
        if added:
            config.drop_placeholder(cfg.root)
        return {"added": added, "questions": len(config.load(cfg.root).prompts)}
    if name == "add_competitor":
        aliases = args.get("aliases") or []
        if not isinstance(aliases, list) or not all(isinstance(a, str) for a in aliases):
            raise ValueError("aliases must be a list of names, as text")
        added = config.add_competitor(cfg.root, _text(args, "name", required=True), _text(args, "domain") or "", aliases)
        fresh = config.load(cfg.root)
        return {"added": added, "competitors": len(fresh.competitors), "rescored": scan.rescore(conn, fresh) if added else 0}
    if name == "get_paste_pack":
        engine = _text(args, "engine") or "chatgpt"
        if engine not in paste.ENGINES:
            raise ValueError(f"engine is one of {', '.join(paste.ENGINES)}")
        qs = paste.questions(cfg, _int(args, "questions", paste.QUESTIONS, 1, 50))
        return {"engine": engine, "where": paste.WHERE[engine], "questions": [q["text"] for q in qs],
                "how": "In the app, logged out or in a temporary chat if possible: a new chat for each question, then copy the whole answer, links included. Then import_pasted_answers.",
                "cost": 0}
    if name == "import_pasted_answers":
        engine = _text(args, "engine", required=True)
        if engine not in paste.ENGINES:
            raise ValueError(f"engine is one of {', '.join(paste.ENGINES)}")
        items = args.get("answers")
        if not isinstance(items, list) or not all(isinstance(a, dict) and isinstance(a.get("question"), str) and isinstance(a.get("answer"), str) for a in items):
            raise ValueError("answers must be a list of {question, answer}, both text")
        items = [(a["question"].strip(), a["answer"].strip()) for a in items if a["answer"].strip()]
        if not items:
            raise ValueError("no answers to store: each needs the text the user pasted")
        saved, skipped, already = paste.store(conn, cfg, engine, items)
        if saved:
            research.write_plan(conn, cfg)
        mine = next((s for s in metrics.compute(conn, cfg, 30)["engines"] if s["engine"] == engine), None)
        return {"saved": saved, "already_stored": already, "not_a_question": skipped, "cost": 0,
                "last_30_days": {"answers": mine["answers"], "named": mine["named"], "visibility": round(mine["visibility"], 3)} if mine else None}
    if name == "draft_llms_txt":
        site = (args.get("site") or "").strip()
        if not site and not cfg.brand.domain:
            raise ValueError("set [brand] domain in marmalade.toml first, or pass site")
        try:
            site = services.site_arg(site, "llms-txt") if site else cfg.brand.domain
        except SystemExit as e:
            raise ValueError(str(e)) from None
        text, info = research.llms_txt_draft(site, pages=_int(args, "pages", 40, 5, 200))
        return {"site": site, **info, "text": text}
    if name == "check_identity":
        from . import identity
        site = (args.get("site") or "").strip()
        if not site and not cfg.brand.domain:
            raise ValueError("set [brand] domain in marmalade.toml first, or pass site")
        try:
            site = services.site_arg(site, "identity") if site else cfg.brand.domain
        except SystemExit as e:
            raise ValueError(str(e)) from None
        return identity.read(site, conn=conn, cfg=cfg if site == cfg.brand.domain else None)
    if name == "run_site_check":
        if not cfg.brand.domain:
            raise ValueError("set [brand] domain in marmalade.toml first")
        all_pages = args.get("all_pages")
        if all_pages is not None and not isinstance(all_pages, bool):
            raise ValueError("all_pages must be true or false")
        if args.get("pages") is not None and not all_pages:
            raise ValueError("pages sets how many pages all_pages reads: set all_pages to true")
        limit = _int(args, "pages", PAGES, 1, MOST_PAGES)            # refused before anything is read
        res = research.audit_site(cfg.brand.domain)
        research.save_audit(conn, res)
        reached = getattr(res, "found", None)                       # the site answered
        price = research.check_pricing(conn, cfg) if reached else None     # do the prices in facts.md show without JavaScript?
        out = {k: {"ok": ok, "detail": detail} for k, (ok, detail) in res.items()}
        if price:
            out["pricing"] = {"ok": price[0], "detail": price[1]}
        if reached and conn.execute("select 1 from answers where answered = 1 limit 1").fetchone():
            out["dead_pages"] = research.check_cited(conn, cfg)     # are the pages of yours that AI cites still there, and indexable?
            found = config.get_meta(conn, "cited_check")
            out["noindex_pages"], out["canonical_pages"] = found["noindex"], found["canonical"]
        from . import ready
        scored = ready.score(res)
        if scored:                                                  # the number, and for each failure the command that drafts its fix
            site = cfg.brand.domain
            out["readiness"] = {**scored, "fix": {k: ready.fix(k, site) for k, (ok, _) in res.items() if ok is False and ready.fix(k, site)},
                                "kit": f"marmalade audit {shlex.quote(ready.typed(site))} --kit DIR"}
        from . import benchmark
        if said := benchmark.as_json(res):
            out["benchmark"] = said
        if all_pages:
            out["pages_read"] = _every_page(cfg, conn, res, limit)
        return out
    if name == "read_picks":
        from . import picks
        return picks.board(cfg, metrics.window(conn, days), days)
    if name == "compare_sites":
        return _compare(args, cfg)
    if name == "check_site_changes":
        return _site_changes(cfg, conn)
    if name == "plan_site_fixes":
        return _fix_plan(args, cfg, conn)
    if name == "get_brand_facts":
        return metrics.profile(metrics.scored(metrics.window(conn, days), cfg), cfg)
    if name == "get_webmaster":
        from . import webmaster
        return webmaster.summary(conn, cfg, _int(args, "days", 30, 1, 3650))
    if name == "get_ai_traffic":
        from . import traffic
        return traffic.summary(conn, days)
    if name == "get_search_volume":
        from . import demand
        return demand.stored(conn) or {"checked": None, "note": "Not fetched yet. `marmalade volume` fetches it in one paid call, about a cent: run it only after the user says yes."}
    raise KeyError(f"unknown tool {name}")


def _texts(value):
    """Every text in what the caller sent, however deep."""
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for k, v in value.items():
            yield from _texts(k)
            yield from _texts(v)
    elif isinstance(value, list):
        for v in value:
            yield from _texts(v)


def _error(error, sent):
    """What went wrong, as text. The caller's own words in it are held to ECHO characters, and the whole to ERROR_CHARS:
    an argument of a hundred thousand characters must not come back in the reply."""
    text = str(error)
    for words in sorted({t for t in _texts(sent) if len(t) > ECHO}, key=len, reverse=True)[:20]:
        # a folder comes back in the system's own spelling (other slashes, a drive in front), so each part of it is held too
        for form in dict.fromkeys((words, repr(words)[1:-1], words.strip(), words.lower(), *re.split(r"[\\/]+", words))):
            if len(form) > ECHO:
                text = text.replace(form, f"{form[:ECHO]}... ({len(form) - ECHO:,} more characters)")
    return text if len(text) <= ERROR_CHARS else f"{text[:ERROR_CHARS]}... ({len(text) - ERROR_CHARS:,} more characters)"


def handle(msg, root="."):
    """One JSON-RPC message in -> the reply, or None for a notification."""
    if not isinstance(msg, dict):
        return {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "a request is one JSON object"}}
    mid, method, params = msg.get("id"), msg.get("method"), msg.get("params") or {}
    if not isinstance(params, dict):
        return None if mid is None else {"jsonrpc": "2.0", "id": mid, "error": {"code": -32602, "message": "params must be an object"}}
    ok = lambda result: {"jsonrpc": "2.0", "id": mid, "result": result}
    if method == "initialize":
        return ok({"protocolVersion": params.get("protocolVersion", "2025-06-18"), "capabilities": {"tools": {}, "prompts": {}, "resources": {}},
                   "serverInfo": {"name": "marmalade", "version": __version__}})
    if mid is None:
        return None
    if method == "ping":
        return ok({})
    if method == "tools/list":
        return ok({"tools": [{"name": n, "description": d, "inputSchema": {"type": "object", "properties": props, "required": req}}
                             for n, (d, props, req) in tools(root).items()]})
    if method in ("prompts/list", "prompts/get", "resources/list", "resources/read"):
        try:
            if method == "prompts/list":
                return ok({"prompts": prompts(root)})
            if method == "prompts/get":
                return ok(get_prompt(params.get("name"), params.get("arguments"), root))
            if method == "resources/list":
                return ok({"resources": resources(root)})
            uri = params.get("uri")
            text = read_resource(uri, root)
            mime = {r["uri"]: r["mimeType"] for r in resources(root)}[uri]
            return ok({"contents": [{"uri": uri, "mimeType": mime, "text": text}]})
        except (Exception, SystemExit) as e:       # a bad name or uri is the caller's mistake: say so, and carry on
            return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32602, "message": _error(e, params)}}
    if method == "tools/call":
        try:
            args = params.get("arguments") or {}
            if not isinstance(args, dict):
                raise ValueError("arguments must be an object")
            out = call_tool(params.get("name"), args, root)
            return ok({"content": [{"type": "text", "text": json.dumps(out, indent=1, default=str)}], "isError": False})
        except (Exception, SystemExit) as e:    # the server outlives any one bad request
            return ok({"content": [{"type": "text", "text": f"error: {_error(e, params)}"}], "isError": True})
    return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": _error(f"method not found: {method}", method)}}


DRAFTS = (".md", ".markdown", ".html", ".htm", ".txt")      # what check_page reads from disk: drafts, never settings or data


def _frames(stdin):
    """One line of stdin at a time as text. A line that is not valid UTF-8 comes back as None, so the server can
    answer with a parse error and go on instead of stopping; a stream with no bytes behind it is read as text."""
    raw = getattr(stdin, "buffer", None)
    if raw is None:
        yield from stdin
        return
    for line in raw:
        try:
            yield line.decode("utf-8")
        except UnicodeDecodeError:
            yield None


def serve(root=".", stdin=sys.stdin, stdout=sys.stdout):
    """Read one JSON-RPC message per line from stdin and write each reply to stdout, until stdin closes. A line that is
    not JSON, not UTF-8, cut short or nested too deep gets a parse error and the server carries on."""
    for line in _frames(stdin):
        if line is not None:
            line = line.strip()
            if not line:
                continue
        try:
            if line is None:
                raise ValueError("not utf-8")
            reply = handle(json.loads(line), root)
        except (ValueError, RecursionError):      # not JSON, not UTF-8, or nested too deep to read: answer and carry on
            reply = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "parse error"}}
        if reply is not None:
            stdout.write(json.dumps(reply) + "\n")
            stdout.flush()
