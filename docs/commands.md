# Command reference

Generated from the command table in `marmalade/cli.py` (a test keeps this file in step with it).
Every command takes `-C DIR` before its name to work on a project in another folder, and `--help`.

## Start

### `marmalade start [--no-open] [--no-input] [--no-agents] [--engine {claude_code,codex,gemini_cli}] [SITE]`

The guided setup: your Treg key, your project, then a first look at who AI names. It asks before it spends anything and picks up where it stopped. Run by an agent or a script, it spends nothing and prints the next command.

| Argument | Meaning |
| - | - |
| `site` | your site, such as yoursite.com; leave it out inside a project |
| `--no-open` | do not open the report in your browser at the end |
| `--no-input` | ask nothing and spend nothing. It does the free steps and prints the next command and its price. For agents and scripts. It is on by itself when there is no terminal |
| `--no-agents` | do not write the agent settings and AGENTS.md, here or in the commands it prints (`marmalade connect` writes them later) |
| `--engine` | no Treg key: a coding agent on this machine drafts the project and answers the questions, on the plan you have with it. Its answers are kept apart from the apps' answers |

### `marmalade demo [--open]`

Build a made-up project and its report, with no key and no network.

| Argument | Meaning |
| - | - |
| `--open` | open the report in your browser |

### `marmalade overview [--days {7,30,90}] [--out OUT] [--open] [--json] [FOLDER ...]`

One page across several project folders: each client's visibility, its move since the last scan, who leads it, alerts and the next step.

| Argument | Meaning |
| - | - |
| `folders` | project folders; by default every subfolder here that holds marmalade.toml |
| `--days` | the period to report on (default 30) |
| `--out` | where to write the page (default marmalade-overview.html here) |
| `--open` | open the page in your browser |
| `--json` | print the result as JSON, for scripts and agents |

### `marmalade init [--site DOMAIN] [--no-draft] [--example PACK] [--category CATEGORY] [--city CITY] [--no-agents]`

Start a project here: writes marmalade.toml and facts.md.

| Argument | Meaning |
| - | - |
| `--site` `DOMAIN` | read your home page for the name and description. With a Treg key it also drafts competitors and questions, in one paid call. In a project set up with --no-draft, it drafts only what is still missing |
| `--no-draft` | with --site: read the home page only and make no paid call |
| `--example` `PACK` | start from 20 ready questions for your kind of business; `list` shows the packs |
| `--category` | with --example: what a buyer would call what you sell, such as "help desk software" |
| `--city` | with --example local: the place you serve |
| `--no-agents` | do not write the agent settings and AGENTS.md (`marmalade connect` writes them later) |

### `marmalade connect [--client NAME] [--list] [--uvx] [--json]`

Set up Claude Code, Cursor and VS Code for this project (MCP settings) and write an AGENTS.md for any agent. --client sets up other agents: a settings file in the project is written, and for one kept in your home folder the lines are printed.

| Argument | Meaning |
| - | - |
| `--client` `NAME` | an agent to set up, such as codex, gemini or zed; repeat it for more, or say all. --list names them |
| `--list` | name every agent, and the file it gets or what is printed for it |
| `--uvx` | have the entry run `uvx marmalade-ai` instead of the installed marmalade, for a machine with uv |
| `--json` | print the result as JSON, for scripts and agents |

### `marmalade doctor [--json]`

The setup check: it reads the config and the key, prices a full scan and a first look, and points out what is thin or would give a coding agent the wrong Marmalade.

| Argument | Meaning |
| - | - |
| `--json` | print the result as JSON, for scripts and agents |

### `marmalade completion SHELL`

Print the tab completion script for your shell: every command, flag and choice, written from the same table the commands are built from. For bash, `eval "$(marmalade completion bash)"`; docs/completion.md has the line for each shell. Free.

| Argument | Meaning |
| - | - |
| `shell` | bash, zsh or fish |

### `marmalade docs [--search WORD] [--json] [TOPIC]`

The guides for the version of Marmalade you are running, so an agent does not follow instructions written for another one. With no topic it lists them, `runbook` is AGENTS.md. Free, no key, no project needed.

| Argument | Meaning |
| - | - |
| `topic` | the guide to print, such as audit or runbook (also: agents) |
| `--search` `WORD` | list the guides that hold this word, with the matching line |
| `--json` | print the result as JSON, for scripts and agents |

### `marmalade cost [--questions N] [--engines LIST] [--per-month SCANS] [--json]`

Price any setup without a project.

| Argument | Meaning |
| - | - |
| `--questions` `N` | how many questions (default 50) |
| `--engines` `LIST` | a comma-separated list: chatgpt, gemini, perplexity, aimode (Google AI Mode), overview (Google AI Overviews), copilot, claude, your own coding agents at no Treg cost: claude_code, codex, gemini_cli, and any model on a router of your own, as api:MODEL (default: all except claude) |
| `--per-month` `SCANS` | scans a month: 4.3 is weekly (the default), 15 every other day, 30 daily |
| `--json` | print the result as JSON, for scripts and agents |

## Measure

### `marmalade scan [--engines LIST] [--sample N] [--repeats N] [--no-judge] [--judge] [--dry-run] [--json]`

Ask every question on every engine and store the answers. This costs money, through Treg or a router of your own, and the estimate prints first.

| Argument | Meaning |
| - | - |
| `--engines` `LIST` | only these engines, as a comma-separated list: chatgpt, gemini, perplexity, aimode (Google AI Mode), overview (Google AI Overviews), copilot, claude, your own coding agents at no Treg cost: claude_code, codex, gemini_cli, and any model on a router of your own, as api:MODEL |
| `--sample` `N` | ask only N questions, spread across your topics |
| `--repeats` `N` | ask each question N times, 1 to 5, to see how much the answers vary |
| `--no-judge` | skip grading this time. Jev, the model that grades each answer, costs about $0.0001 an answer |
| `--judge` | grade answers even when marmalade.toml says judge = false |
| `--dry-run` | show how many answers and what it would cost, and ask nothing |
| `--json` | print the result as JSON, for scripts and agents |

### `marmalade paste [--engine {chatgpt,gemini,perplexity,copilot,aimode,overview}] [--questions N] [--import FILE]`

The apps' own answers with no key: write this week's questions to a file for you to ask in ChatGPT, Gemini, Perplexity, Copilot or Google yourself, then read your pasted answers back and store them like a scan's. Free.

| Argument | Meaning |
| - | - |
| `--engine` | the app you will ask (default chatgpt); with --import, the app the answers came from when the file does not say |
| `--questions` `N` | how many questions to put in the pack (default 10, the same ones each week) |
| `--import` `FILE` | read a filled-in pack and store its answers |

### `marmalade run [--engines LIST] [--sample N] [--no-judge] [--judge] [--no-slack] [--fail-on-alert]`

Scan, then run the site audit and the analysis, write the report and print its summary, and post to Slack if you set it up.

| Argument | Meaning |
| - | - |
| `--engines` `LIST` | only these engines, as a comma-separated list: chatgpt, gemini, perplexity, aimode (Google AI Mode), overview (Google AI Overviews), copilot, claude, your own coding agents at no Treg cost: claude_code, codex, gemini_cli, and any model on a router of your own, as api:MODEL |
| `--sample` `N` | ask only N questions, spread across your topics |
| `--no-judge` | skip grading this time |
| `--judge` | grade answers even when marmalade.toml says judge = false |
| `--no-slack` | do not post to Slack, Discord or Teams this time |
| `--fail-on-alert` | exit with status 2 when there is an alert, for CI |

### `marmalade volume [--country CC] [--dry-run] [--json]`

How often people ask AI tools about your topics and the brands you track (one paid call, about a cent).

| Argument | Meaning |
| - | - |
| `--country` `CC` | the country to ask about, as two letters (default: country under [scan]). Volumes are per country: the questions asked in that country go with your topics and brands, and a run replaces the last one |
| `--dry-run` | show the price and ask nothing |
| `--json` | print the result as JSON, for scripts and agents |

### `marmalade traffic [--no-verify] [--days N] [--json] [LOG ...]`

Which AI bots read your site and how many people arrive from AI answers, from your server logs. Each bot whose company publishes its addresses is checked against them, so a fake GPTBot is caught, and the pages in your sitemap that no AI bot read are listed. With no logs to hand, pass the sources or referrers CSV from your analytics (Google Analytics 4, Plausible, Fathom, Matomo, Simple Analytics): it shows the visits AI assistants sent. It is free, and with no files it shows what is already stored.

| Argument | Meaning |
| - | - |
| `logs` | access log files to read. Formats: nginx, Apache, Caddy or IIS, JSON lines (Vercel, Cloudflare, Netlify) or CSV, and .gz is fine. Pass every file that covers a day in one go, rotated ones too, such as access.log*. Importing a file again never counts it twice. An analytics export (a CSV of sources or referrers with their visits) is read on its own and stores nothing |
| `--no-verify` | do not check bots against the addresses their companies publish (no lists are fetched) |
| `--days` `N` | how many days of answers to read (default 30) |
| `--json` | print the result as JSON, for scripts and agents |

### `marmalade webmaster [--json] [FILE ...]`

What Bing and Google themselves say about you in their AI answers, from the exports you download: Bing Webmaster Tools' AI Performance report (citations of your pages, and the grounding queries the AI searched before it answered) and Search Console's generative AI report (impressions and clicks). Each page is shown with how many of your tracked answers cite it, and the grounding queries you do not track yet come with the command to add them. Free; nothing leaves your machine. With no files it shows what is already stored.

| Argument | Meaning |
| - | - |
| `files` | CSV exports, Search Console's zip, or a folder of them |
| `--json` | print the result as JSON, for scripts and agents |

### `marmalade audit [--kit DIR] [--repo DIR] [--training {keep,block,allow}] [--all] [--pages N] [--batch FILE] [--csv FILE] [--badge] [--vs [SITE ...]] [--html [FILE]] [--open] [--json] [SITE]`

The site audit: check whether AI bots can read your site, and score it out of 100. It runs up to 20 checks in five groups (19 for a site you name; the price check needs a project): whether the bots can get in (robots.txt, your CDN or firewall, noindex, limits on quoting), whether the text is there without JavaScript, whether the site says who runs it, whether agents can read it as plain text (llms.txt, Markdown twins), and whether your pages can be found. Each failure comes with the command that drafts its fix, and --kit writes them all into one folder. In a project, it also checks that the pages of yours that AI answers cite are still there and indexable, and that the prices in facts.md show without JavaScript. It is free, and with a site name it needs no project and no key.

| Argument | Meaning |
| - | - |
| `site` | a site to check without a project, such as yoursite.com |
| `--kit` `DIR` | write every fix the audit can draft into this folder, with CHECKLIST.md saying where each goes: a corrected robots.txt, llms.txt, identity JSON-LD, Markdown twins, llms-full.txt, an IndexNow key and a pull request check |
| `--repo` `DIR` | with --kit: the site's own code, so the checklist names the right folders for its framework |
| `--training` | with --kit: what the drafted robots.txt does with bots that only collect training data (default keep: leave them as they are) |
| `--all` | also read every page the sitemap lists and name the ones AI bots cannot read or use, with the reason |
| `--pages` `N` | with --all: the most pages to read, from 1 to 5000 (default 500) |
| `--batch` `FILE` | score every site in this file, one per line, and write the results as CSV (see --csv) |
| `--csv` `FILE` | with --batch: where the CSV goes (default audit-batch.csv); sites already in it are not asked again. With --all: write one row for each page to this file |
| `--badge` | also print a README badge with the score |
| `--vs` `SITE` | compare your site with up to four others, check by check; in a project, leave the sites out to use the competitors it tracks |
| `--html` `FILE` | also write the audit as one page to hand on (default marmalade-audit.html); with --all or --vs it holds those too |
| `--open` | with --html: open the page in your browser |
| `--json` | print the result as JSON, for scripts and agents |

### `marmalade robots [--training {keep,block,allow}] [--out FILE] [--json] [SITE]`

Draft a corrected robots.txt: the AI bots that answer questions get in, every rule you wrote for other crawlers stays, and blocking the bots that only collect training data is your call. It prints the file and what changed. Free, no key, no project needed.

| Argument | Meaning |
| - | - |
| `site` | the site, such as yoursite.com; leave it out inside a project |
| `--training` | bots that only collect training data: keep them as they are (default), block them, or allow them |
| `--out` `FILE` | write the file here instead of printing it |
| `--json` | print the result as JSON, for scripts and agents |

### `marmalade indexnow [--site SITE] [--key KEY] [--new-key] [--out DIR] [--json] [URL ...]`

Tell Bing, and the other engines that read IndexNow, that pages are new or changed, so they are read again within minutes. --new-key writes the key file to upload once; after that, give it the addresses. Free, and it only runs when you run it.

| Argument | Meaning |
| - | - |
| `urls` | the pages that are new or changed |
| `--site` `SITE` | the site, such as yoursite.com (default: the project's) |
| `--key` `KEY` | the IndexNow key (default: the one this project made with --new-key) |
| `--new-key` | make a key and write its file, to upload to the site's root |
| `--out` `DIR` | with --new-key: where the key file is written (default here) |
| `--json` | print the result as JSON, for scripts and agents |

### `marmalade llms-txt [--pages N] [--out FILE] [--json] [SITE]`

Write a draft llms.txt for your site: the plain index of your key pages that AI agents read first, built from your sitemap and each page's title and description. It is free, needs no key and, with a site name, no project. It is a draft: read every line before you publish it.

| Argument | Meaning |
| - | - |
| `site` | the site to draft for, such as yoursite.com; leave it out inside a project |
| `--pages` `N` | how many pages to read for their titles and descriptions (default 40) |
| `--out` `FILE` | write the draft to this file instead of printing it |
| `--json` | print the result as JSON, for scripts and agents |

### `marmalade twins [--from DIR] [--out DIR] [--pages N] [--host {static,github,netlify,cloudflare,vercel,nextjs,nginx}] [--full] [--check] [--json] [SITE]`

Write a plain Markdown copy of each page, for AI bots and agents to read: /pricing gets /pricing.md. From your live site's sitemap into a folder to upload, or from your own build folder with --from, beside each page. It prints the setup for your host, and --check asks a few twins as GPTBot to see they are served. Free, no key and, with a site name, no project.

| Argument | Meaning |
| - | - |
| `site` | the site, such as yoursite.com; leave it out inside a project or with --from |
| `--from` `DIR` | your built site on disk (dist, public, _site, out): write each page's twin beside it, with no network |
| `--out` `DIR` | where to write the twins of a live site (default twins/) |
| `--pages` `N` | how many pages to read from a live site (default 100) |
| `--host` | print the setup for this host (default static: any host that serves files) |
| `--full` | also write llms-full.txt: every page in one Markdown file, for an agent that wants the whole site at once |
| `--check` | ask a few twins of the live site as GPTBot, and write nothing |
| `--json` | print the result as JSON, for scripts and agents |

### `marmalade identity [--no-lookups] [--out FILE] [--json] [SITE]`

Check that your site tells AI which company you are: structured data that names you, links to your other profiles, one name everywhere and a description. It lists sites that share your name, which an engine can mix up with you, and drafts the JSON-LD to paste. Free, no key and, with a site name, no project.

| Argument | Meaning |
| - | - |
| `site` | the site to check, such as yoursite.com; leave it out inside a project |
| `--no-lookups` | do not look up your name at other endings (.com, .ai, .io and so on) |
| `--out` `FILE` | write the JSON-LD draft to this file |
| `--json` | print the result as JSON, for scripts and agents |

### `marmalade fix [--repo DIR] [--branch NAME] [--no-branch] [--root DIR] [--undo] [--dry-run] [--training {keep,block,allow}] [--json] [SITE]`

Put the audit's drafted fixes into your site's own code, on a new git branch: robots.txt, llms.txt, llms-full.txt, the IndexNow key, the identity JSON-LD and the pull request check, each only where nothing it reads puts its place in doubt. The rest is listed for you. It never commits or pushes. Free, no key and, with a site name, no project.

| Argument | Meaning |
| - | - |
| `site` | the site to fix, such as yoursite.com; leave it out inside a project |
| `--repo` `DIR` | the folder of the site's own code (default: this one) |
| `--branch` `NAME` | the new branch to write on (default marmalade/ai-readiness) |
| `--no-branch` | write into the folder as it is, with no new branch; the only way outside git |
| `--root` `DIR` | the folder your site serves at its root, inside --repo, when fix cannot tell or you know better |
| `--undo` | take back the last run here; a file you have changed since is left as it is |
| `--dry-run` | show what would be written and where, and change nothing |
| `--training` | what the new robots.txt does with bots that only collect training data (default keep: leave them as they are) |
| `--json` | print the result as JSON, for scripts and agents |

### `marmalade rescore`

Re-read every stored answer after you add a competitor or an alias; asks nothing.

## Read

### `marmalade status [--json]`

Where the project stands and the next command to run (plain `marmalade` does the same).

| Argument | Meaning |
| - | - |
| `--json` | print the result as JSON, for scripts and agents |

### `marmalade card [--wins] [--animate] [--title TEXT] [--about TEXT] [--rows N] [--days N] [--no-highlight] [--out NAME] [--open]`

Write a shareable image of who AI names, from your stored answers; --wins makes a card for each question an engine named you on at the latest scan and not the one before, --animate a moving chart of your share scan by scan (MP4 and GIF with Chrome and ffmpeg).

| Argument | Meaning |
| - | - |
| `--wins` | one card for each question an engine named you on at the latest scan and not the one before, as SVG and PNG |
| `--animate` | a moving chart of your share and your top rivals' over the scans: an animated page, plus MP4 and GIF when Chrome and ffmpeg are installed |
| `--title` `TEXT` | the card's headline (default: Who AI names when buyers ask) |
| `--about` `TEXT` | what the questions were about (default: your topics) |
| `--rows` `N` | how many brands to show, 3 to 10 (default 6) |
| `--days` `N` | how many days of answers to read (default 30) |
| `--no-highlight` | draw every bar in orange instead of marking your brand |
| `--out` `NAME` | file name without the extension (default marmalade-card; with --wins the folder, default marmalade-wins; with --animate, default marmalade-share-chart) |
| `--open` | open the page in your browser |

### `marmalade summary [--days N] [--json]`

Six plain lines for someone who does not read the report: where you stand, what moved, what to do.

| Argument | Meaning |
| - | - |
| `--days` `N` | how many days of answers to read (default 30) |
| `--json` | print the result as JSON, for scripts and agents |

### `marmalade badge [--days N] [--label TEXT] [--link URL] [--out FILE]`

Write a badge for your README that says how often AI names you.

| Argument | Meaning |
| - | - |
| `--days` `N` | how many days of answers to read (default 30) |
| `--label` `TEXT` | the badge's left side (default: named by AI) |
| `--link` `URL` | where a click on the badge goes (default: the Marmalade repo) |
| `--out` `FILE` | the JSON file to write (default: marmalade-badge.json) |

### `marmalade monthly [--month YYYY-MM] [--pdf] [--open]`

The monthly client report: one month on two printable pages, with a written summary, the work that shipped and what is next, under your agency's name when there is one. Free.

| Argument | Meaning |
| - | - |
| `--month` `YYYY-MM` | the month (default: the last full month) |
| `--pdf` | also print it to PDF with the Chrome, Edge, Chromium or Brave on this machine |
| `--open` | open it in your browser |

### `marmalade ui [--port PORT] [--no-open]`

Open the report as a page on this computer that you can click: set an action's status, add a question or a competitor, update the plan and run the site check, all free. It listens on 127.0.0.1 only and never starts a scan, a draft or any other paid call.

| Argument | Meaning |
| - | - |
| `--port` | the port to listen on (default 0: pick a free one) |
| `--no-open` | print the address without opening a browser |

### `marmalade report [--days {7,30,90}] [--open] [--md] [--json]`

Write marmalade-report.html.

| Argument | Meaning |
| - | - |
| `--days` | the period to report on (default 30) |
| `--open` | open the report in your browser |
| `--md` | also write marmalade-report.md |
| `--json` | also print the report's card as JSON, for agents: the headline, the numbers, the next steps and the file's path |

### `marmalade rivals [--json]`

The rival board: each competitor's share against yours, the questions where it is named most, and its pages the answers cite, new ones marked. Free.

| Argument | Meaning |
| - | - |
| `--json` | print the result as JSON, for scripts and agents |

### `marmalade picks [--days N] [--json]`

Which packages AI answers install or import, yours and your competitors', with coding agents shown first. It reads install commands and import lines, not requirements files or package.json. Free.

| Argument | Meaning |
| - | - |
| `--days` `N` | how many days of answers to read (default 30) |
| `--json` | print the result as JSON, for scripts and agents |

### `marmalade outreach [--csv FILE] [--json]`

The sites AI answers cite and where to be named first: each third-party site, how often its answers name you and the rival named most, and the move that fits it. Free.

| Argument | Meaning |
| - | - |
| `--csv` `FILE` | also write the list as a CSV file |
| `--json` | print the result as JSON, for scripts and agents |

### `marmalade proof [--json]`

What your work changed: each page you marked shipped, with visibility on its questions before and since and a quote from the answers then and now, then the answers that changed for you. Free.

| Argument | Meaning |
| - | - |
| `--json` | print the result as JSON, for scripts and agents |

### `marmalade changes [--slack-webhook URL] [--fail-on-alert]`

What moved since the last scan, as a few lines of text.

| Argument | Meaning |
| - | - |
| `--slack-webhook` `URL` | also post the message to this Slack webhook. Without this flag nothing is posted. `marmalade slack` posts to the webhook in .env |
| `--fail-on-alert` | exit with status 2 when there is an alert, for CI |

### `marmalade discover [--days N] [--add]`

Brands the answers keep naming that you do not track yet, each with the command to track it.

| Argument | Meaning |
| - | - |
| `--days` `N` | how many days of answers to read (default 30) |
| `--add` | track every brand listed, with its site, and re-read the stored answers. Free |

### `marmalade export [--days N] [--out DIR]`

Write the numbers, the plan and every stored answer as CSV files.

| Argument | Meaning |
| - | - |
| `--days` `N` | how many days of answers to read (default 30) |
| `--out` `DIR` | folder to write into (default: export) |

## Act

### `marmalade analyse [--days N]`

Read the stored answers and write the plan; asks nothing.

| Argument | Meaning |
| - | - |
| `--days` `N` | how many days of answers to read (default 30) |

### `marmalade next [--json]`

The few things worth doing now, each with its reason and its command.

| Argument | Meaning |
| - | - |
| `--json` | print the result as JSON, for scripts and agents |

### `marmalade plan [--kind {write,fix,setup,listing,thread}] [--status {open,doing,pitched,shipped,worked,no_change,skipped,stale}] [--all] [--json]`

What to fix, most important first.

| Argument | Meaning |
| - | - |
| `--kind` | only this kind of action |
| `--status` | only actions with this status |
| `--all` | include skipped and stale actions |
| `--json` | print the result as JSON, for scripts and agents |

### `marmalade action [--status {open,doing,pitched,shipped,worked,no_change,skipped,stale}] [--url URL] id`

Show one action with the instructions for your agent, or change its status.

| Argument | Meaning |
| - | - |
| `id` | an action id from `marmalade plan` or `marmalade next`. Its first letters are enough when no other id starts with them |
| `--status` | move the action. `shipped` with --url saves today's numbers, so `verify` can compare later |
| `--url` | with --status shipped: where the finished work lives |

### `marmalade brief [--no-fetch] [--print] id`

Write a page brief for one action: what the engines say, what they cite, an outline, requirements.

| Argument | Meaning |
| - | - |
| `id` | an action id from `marmalade plan` or `marmalade next`. Its first letters are enough when no other id starts with them |
| `--no-fetch` | do not read the cited pages |
| `--print` | print the brief and write no file |

### `marmalade draft [--engine {claude,claude_code,codex,gemini_cli}] [--email] [--print] [--yes] id`

A first draft of the page for one action, written from its brief and your facts, then held against the brief. For a "Get listed" or "Correct what AI says" action it writes the email to send instead: free, with no model call, and nothing is sent.

| Argument | Meaning |
| - | - |
| `id` | an action id from `marmalade plan` or `marmalade next`. Its first letters are enough when no other id starts with them |
| `--engine` | who writes it: Claude through Treg (the default), or a coding agent on this machine |
| `--email` | for a "Correct what AI says" action: write the emails to the pages AI cites, in place of the page |
| `--print` | print what the writer would be asked and ask nothing; for an email, print it and write no file |
| `--yes` | do not ask before the call |

### `marmalade check --for ID draft`

The draft check: compare a draft with its brief and list what is missing.

| Argument | Meaning |
| - | - |
| `draft` | a Markdown or HTML file, or the URL of the live page |
| `--for` `ID` | the action the page is for: its id, or the first letters of it |

### `marmalade why [--days N] target`

What the pages the engines cite for a question have that yours lacks.

| Argument | Meaning |
| - | - |
| `target` | an action id, or a tracked question in quotes |
| `--days` `N` | how many days of answers to read (default 30) |

### `marmalade verify`

Did the work you marked shipped change the answers?

### `marmalade suggest [--from FILE [FILE ...]]`

Print a brief for your own agent to draft questions, competitors and audiences.

| Argument | Meaning |
| - | - |
| `--from` `FILE` | sales call notes, transcripts or support tickets to draft questions from, in your buyers' own words |

### `marmalade add-prompt [--from FILE] [--topic TOPIC] [--persona {newcomer,shopper,expert,names_competitor,names_you}] [--intent {problem,shortlist,choosing,versus,checking_you}] [--audience AUDIENCE] [--country CC] [--language LL] [text]`

Track one more question, or a whole list of them from a file.

| Argument | Meaning |
| - | - |
| `text` | the question in quotes, worded as a buyer would ask it |
| `--from` `FILE` | add every question in a file: a CSV with a question (or prompt) column, as most trackers export, or one question per line |
| `--topic` | the topic it belongs to (default: General); with --from, for rows that have none |
| `--persona` | who is asking (default: newcomer). `names_competitor` and `names_you` questions are stored but kept out of the scores |
| `--intent` | what stage the buyer is at |
| `--audience` | the kind of buyer, in your own words |
| `--country` `CC` | the country this question is asked in, as two letters such as DE (default: country under [scan]). The same words in another country are another question |
| `--language` `LL` | the language it is asked in, as two letters such as de (default: language under [scan]) |

### `marmalade add-competitor [--domain DOMAIN] [--path PATH] [--alias NAME] name`

Track one more competitor, then re-read the stored answers for it; asks nothing.

| Argument | Meaning |
| - | - |
| `name` | the competitor's name, as answers write it |
| `--domain` | its site, such as competitor.com |
| `--path` | only this part of its site, for a vendor with several products, such as /products/viewpoint |
| `--alias` `NAME` | another spelling answers use; repeat for more |

## Automate

### `marmalade schedule [--weekly] [--at HH:MM] [--github | --launchd | --windows | --cron]`

Put `marmalade run` on a timer and show what that costs a month.

| Argument | Meaning |
| - | - |
| `--weekly` | Mondays only (default: every day) |
| `--at` `HH:MM` | 24-hour time (default 08:00; GitHub reads it as UTC) |
| `--github` | write .github/workflows/marmalade.yml |
| `--launchd` | write a macOS launchd job |
| `--windows` | print the Windows Task Scheduler commands |
| `--cron` | print a cron line (the default) |

### `marmalade notify [--test] [--print]`

Post the latest report to every channel with a webhook set: Slack, Discord, Teams.

| Argument | Meaning |
| - | - |
| `--test` | send a one-line test message |
| `--print` | show the messages and send nothing |

### `marmalade slack [--test] [--print]`

Post the latest report to Slack (`marmalade notify` does every channel).

| Argument | Meaning |
| - | - |
| `--test` | send a one-line test message |
| `--print` | show the message and send nothing |

### `marmalade gate [--baseline FILE] [--save] [--markdown FILE] [--json] [SITE]`

A check for every pull request: did this change make the site worse for AI bots? It runs the site audit, and in a project with stored answers reads the last 30 days, then holds both against a baseline file in the repo. It stops (exit 2) only on what got worse: a check that passed and now fails, visibility down by more than the noise band, or more answers that contradict facts.md. Free, no key.

| Argument | Meaning |
| - | - |
| `site` | the site to check, such as a pull request's preview address (default: the project's site) |
| `--baseline` `FILE` | the baseline file (default .marmalade-gate.json in the project folder) |
| `--save` | write what it finds now as the baseline, to commit |
| `--markdown` `FILE` | also write the result as Markdown, for a pull request comment or the run summary |
| `--json` | print the result as JSON, for scripts and agents |

### `marmalade watch [--state FILE] [--no-post] [--github | --launchd | --windows | --cron] [--at HH:MM] [--json] [SITE]`

A daily check that says when a site stops being readable by AI bots, such as a new firewall rule, CDN setting or noindex, and when it is fixed. It runs the site audit and compares it with the last run. A change is read twice before it counts and is announced once, to your Slack, Discord or Teams webhook when one is set. Exit 2 on an alert: something broke, got worse or could not be read. Free, no key, no engine is asked.

| Argument | Meaning |
| - | - |
| `site` | the site to watch (default: the project's site) |
| `--state` `FILE` | where to keep what the last run saw (default: the project's database, or .marmalade-watch.json outside a project, and a file of its own for a second site) |
| `--no-post` | post nothing to any webhook |
| `--github` | write .github/workflows/marmalade-watch.yml, a daily run on GitHub |
| `--launchd` | write a macOS launchd job for a daily run |
| `--windows` | print the Windows Task Scheduler commands for a daily run |
| `--cron` | print a crontab line for a daily run |
| `--at` `HH:MM` | the time of the daily run, 24-hour (default 07:00) |
| `--json` | print the result as JSON, for scripts and agents |

### `marmalade mcp`

Let Claude, Cursor and other agents run Marmalade commands directly (an MCP server). The agent starts it, not you.

### `marmalade schema [COMMAND]`

Every command, its arguments, whether it can spend, its exit codes and the MCP tools, prompts and resources, as one JSON document for an agent. Free, no project needed.

| Argument | Meaning |
| - | - |
| `command` | one command only, such as scan |

## Agency

### `marmalade agency [--price TEXT] [--city CITY] [--pack {agency,app,devtool,ecommerce,local,marketplace,saas,services}] [--check CSV] [--questions N] [--questions-file FILE] [--url ADDRESS] [--rotate CLIENT] [--month YYYY-MM] [--pdf] [--clients SITES] [--contact CONTACT] [--colour #RRGGBB] [--logo FILE] [--no-open] [--notify] [--at HH:MM] [--github | --launchd | --windows | --cron] [--name NAME] [--owner OWNER] [--retainer RETAINER] [--renews YYYY-MM-DD] [--engine {claude_code,codex,gemini_cli}] [--vs RIVAL] [--yes] [--no-input] [--open] [--json] TASK [TARGET]`

One folder for an agency's whole AI search practice (Agency Mode). `setup` is the guided start: your brand, your first clients and HQ. `init` writes the workspace alone, `add` sets up clients, `pitch` makes a prospect snapshot for a sales call, `deck` turns a pitch into six slides, `prospects` finds who AI leaves out in a category, `run` scans every client inside the spend caps, `hq` writes the agency dashboard, `board` lists every client's work by stage and who carries it, `monthly` writes every client's monthly report, `portal` writes a page per client to share, `schedule` puts `run` on a weekly timer, `doctor` checks the workspace and `demo` builds a made-up agency, free.

| Argument | Meaning |
| - | - |
| `task` | setup, init, add, pitch, deck, prospects, run, hq, board, monthly, portal, schedule, doctor or demo |
| `--price` `TEXT` | deck: the retainer to show on the last slide, such as "$1,500 a month" |
| `--city` | prospects: the town or city, for local businesses (uses the local question pack) |
| `--pack` | prospects: the question pack (default: local with --city, else saas) |
| `--check` `CSV` | prospects: businesses you want to approach, as a CSV with name and domain columns; each is measured, and those AI never names come first |
| `--questions` `N` | prospects: how many of the pack's questions to ask (default 8; pack questions stop at 20) |
| `--questions-file` `FILE` | prospects: ask your own questions instead of a pack's, one per line; {category} and {city} are filled in |
| `--url` `ADDRESS` | portal: where the portal folder is served, such as https://portal.youragency.com, to print each client's full link (saved) |
| `--rotate` `CLIENT` | portal: give this client (its folder or name) a new link; the old one stops working |
| `--month` `YYYY-MM` | monthly: the month (default: the last full month) |
| `--pdf` | monthly: also print each report to PDF with a local Chrome, Edge, Chromium or Brave |
| `target` | setup, init: the agency's name. add: a site, or a CSV of sites. pitch: the prospect's site |
| `--clients` `SITES` | setup: the first clients, as sites separated by commas, or a CSV of sites |
| `--contact` | setup: an email address or site shown on client reports |
| `--colour` `#RRGGBB` | setup: the agency's colour for client reports |
| `--logo` `FILE` | setup: the agency's logo (PNG, JPG, SVG or WebP, under 512 KB); it is copied into the workspace |
| `--no-open` | setup: do not open HQ at the end |
| `--notify` | run: post HQ's summary to the agency's Slack, Discord or Teams webhook afterwards |
| `--at` `HH:MM` | schedule: the time on Monday, 24-hour (default 07:00) |
| `--github` | schedule: write a GitHub Actions workflow |
| `--launchd` | schedule: write a macOS launchd job |
| `--windows` | schedule: print the Windows Task Scheduler commands |
| `--cron` | schedule: print a cron line (the default) |
| `--name` | init: the agency's name. add: the client's name, when it is not the site's |
| `--owner` | add: who at the agency looks after the client |
| `--retainer` | add: what the client pays a month, for HQ's economics (it stays on this machine) |
| `--renews` `YYYY-MM-DD` | add: the client's renewal date; HQ flags it 45 days out |
| `--engine` | add, pitch: no Treg key, a coding agent on this machine drafts and asks, on your plan with it |
| `--vs` `RIVAL` | pitch: a rival's site to put next to the prospect |
| `--yes` | add, pitch, run: the person paying has agreed to the price it prints |
| `--no-input` | ask nothing and spend nothing; print the command to run instead. For agents and scripts |
| `--open` | hq, pitch, demo: open the page in your browser |
| `--json` | hq, board, doctor: print JSON for an agent |

