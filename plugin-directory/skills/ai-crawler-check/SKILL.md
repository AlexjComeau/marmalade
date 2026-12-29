---
name: ai-crawler-check
description: "When the user asks whether AI crawlers such as GPTBot, OAI-SearchBot, ClaudeBot or PerplexityBot can read their site, why ChatGPT or Perplexity never cite their pages, whether robots.txt, a CDN or a firewall blocks AI bots, or whether they need an llms.txt, a sitemap or structured data. Also which pages AI cannot read, how the site compares with rivals, and being told when it breaks. Runs Marmalade's free site audit: no account, no key, no project. Not for reading server logs (use ai-bot-traffic) or for which brands AI names (use ai-visibility-tracking)."
license: MIT
metadata:
  version: 0.23.1
  homepage: https://github.com/AlexjComeau/marmalade
---

# Can AI crawlers read the site?

A free site audit of the things that stop AI assistants from reading a site before they answer: robots.txt
rules, a CDN or firewall that turns AI crawlers away, a missing llms.txt or sitemap, pages that show no
text without JavaScript, missing structured data, and thin pages: pages with almost no text of their own
once the menu and footer they share with the rest of the site are set aside. For a site with docs it checks
for Markdown that coding agents can read, and in a project it also checks the pages AI answers cite (gone,
noindex, or a canonical pointing elsewhere) and that the prices in facts.md show without JavaScript. It runs
up to 20 checks in five groups and gives one score out of 100.

## Run it

```bash
marmalade audit THEIR-SITE.com
```

With nothing installed (needs [uv](https://docs.astral.sh/uv/)):

```bash
uvx --from marmalade-ai marmalade audit THEIR-SITE.com
```

Add `--json` to read the result as data. It makes ordinary web requests only, so it is free. In a
Marmalade project, plain `marmalade audit` checks the project's own site and keeps the result for the plan.

When the user asks for the fixes as files, add `--kit fixes`. It writes a draft of every fix it can make
into the folder `fixes/`, with `CHECKLIST.md` saying where each one goes, and changes nothing on the site.

## Explain each result

The first line is the score: "AI-readiness: N of 100". It says how ready the site is to be read by AI,
not whether AI recommends it. When one failure holds the score down, such as answer bots that are blocked
or a home page with no text before JavaScript runs, the last lines name it: that fix comes first.

Each line is `ok`, `FIX` or `SKIP`, and a `FIX` shows the command that drafts its fix. For each `FIX`,
explain it in plain words and offer the change:

- **robots.txt blocks AI crawlers.** The check flags this only when crawlers that AI answers use are
  blocked; blocking training crawlers alone shows as `ok` with a note. Show the lines that block them.
  Explain the three kinds. Training crawlers (GPTBot, ClaudeBot, CCBot) collect pages for model
  training. Search crawlers (OAI-SearchBot, Claude-SearchBot, PerplexityBot) build the index an
  assistant searches. Live fetchers (ChatGPT-User, Claude-User, Perplexity-User) read a page because
  someone asked a question just now. Blocking training
  is a reasonable choice, and it costs no points. Blocking search crawlers or live fetchers keeps the site
  out of answers. Let the user decide. `marmalade robots THEIR-SITE.com` prints their robots.txt with the
  smallest change that lets the answer bots in, and keeps every rule they wrote for other crawlers.
- **A CDN or firewall turns AI crawlers away.** robots.txt allows them, but requests that name an AI
  crawler get an error or a challenge page. Point the user to their CDN's bot or firewall settings (many
  have a setting that blocks AI crawlers by name) and to any rule that matches those user agents. The
  check asks under each crawler's name from the user's own address. A firewall that also checks the
  crawler's real network address may turn the check away and still let the real crawler in. The CDN's
  own logs settle it. When the line is `ok` but adds that a request naming no client got 403, AI
  crawlers get in. Scripts that fetch pages with a plain library may not. Mention it, since it rarely
  needs a fix.
- **No llms.txt.** `marmalade llms-txt THEIR-SITE.com` writes a draft from the sitemap and each page's title and
  description, for free (`--out llms.txt` writes the file). Read it with the user and fix the lines before it goes
  live: the site's name, one plain paragraph, and links to its key pages with one line each.
- **No sitemap.** Offer to publish `/sitemap.xml` and add a `Sitemap:` line to robots.txt.
- **Little text without JavaScript.** Crawlers that do not run JavaScript see an empty page. Suggest
  server-side rendering or prerendering for the key pages.
- **Prices only with JavaScript.** The prices in facts.md do not appear on the pricing page until
  JavaScript runs, so engines quoting the page see no price. Suggest putting each plan's name and price in
  the HTML the server sends.
- **No Markdown docs.** Coding agents read `/llms-full.txt` or a docs page's `.md` version most easily. Offer
  to draft llms-full.txt from the docs the user points you to.
- **Cited pages that are gone or hidden.** A page AI answers cite that returns 404, says noindex, or names
  another page as its canonical goes on the plan. Name each page and offer to draft the fix.
- **No structured data.** Offer to draft JSON-LD for the home page: Organization, and Product with the
  real prices from the user's own pages. Never invent a price or a feature. `marmalade identity THEIR-SITE.com`
  drafts the Organization part from the home page, for free (the ai-identity-check skill).
- **Thin pages.** The check reads up to 12 pages the sitemap lists and counts the words each has of its
  own, leaving out the menu and footer every page shares. Under 60 is thin: a page like that gives an AI
  answer little to quote. Name the pages it lists and offer to draft fuller text for each from the facts
  the user gives you. Never pad a page with words that say nothing.
- **No Markdown twins.** No `.md` copy answered for the pages it tried (`/pricing.md` for `/pricing`). The
  ai-markdown-twins skill has the check and the host setup.
- **Who runs the site.** The home page does not name the company or person behind it in a form engines
  read, links none of its other profiles, uses more than one name, or has no description. The
  ai-identity-check skill drafts the JSON-LD.

`SKIP` means the check could not run, often because the site turned the request away. Suggest trying
again later or from another network. Never call a skipped check a pass.

## Every page, and rivals

The audit judges the home page and a sample of pages. When the user asks which pages AI cannot read, or
after a fix to a large site, run `marmalade audit THEIR-SITE.com --all`. It reads the pages the sitemap
lists, or follows links from the home page when there is none, up to 500 (`--pages N`, at most 5000), and
names each one with a problem and the reason: it does not answer, robots.txt keeps answer bots out, noindex,
a canonical that names another page, or too little text without JavaScript. `--csv FILE` writes one row for
each page. The score does not change with it.

When the user asks how they compare, run `marmalade audit THEIR-SITE.com --vs RIVAL.com` with up to four
rivals they name. It prints one table and the checks each side passes that the other fails.

## Put the fixes in the code

When the user wants the fixes applied and you have the site's repository:

1. `marmalade fix THEIR-SITE.com --repo DIR --dry-run`. Show what it would write, what is left for the
   user, and anything it says would stop a real run.
2. Wait for the user's yes. Never run it without the dry run shown first.
3. Run the same command without `--dry-run`. It writes on a new branch, never commits or pushes, and lists
   what it wrote. Show the diff and let the user decide about the commit and the pull request.

The score it expects afterwards is an estimate. Run the audit again after the deploy.

## Notice when it breaks

`marmalade watch THEIR-SITE.com` saves today's result. Later runs say which checks broke or got fixed, and
post to Slack, Discord or Teams when `.env` holds a webhook (`--no-post` posts nothing). Say so before the
first run. `--cron`, `--launchd`, `--windows` and `--github` print or write a schedule that runs it once a
day, and switch nothing on. `--launchd` and `--github` write a file, the second into the repository, so ask
before those.

## Then offer step 2

This check is step 1 of 3. It shows whether AI can read the site, not whether AI recommends it. Always
end by offering step 2: `marmalade start THEIR-SITE --no-agents` sets up tracking of which brands ChatGPT,
Perplexity and Google's AI answers name when buyers ask. Step 3, a first look for about 5 cents,
follows from the same command. Ask the user to run `start` in their own terminal. With no key and Claude
Code, Codex or Gemini CLI signed in there, it offers that agent, on their own plan; otherwise it asks for
their Treg key (Treg, at treg.to, asks the apps buyers use and bills per answer) with the typing hidden. It
asks before anything is spent. The ai-visibility-tracking skill has the rest.
