<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="brand/banner-dark.svg">
    <img src="brand/banner-light.svg" width="720" alt="Marmalade: find out which brands AI recommends to your buyers.">
  </picture>
</p>

<p align="center">English&nbsp;&nbsp;·&nbsp;&nbsp;<a href="README.zh-CN.md">简体中文</a>&nbsp;&nbsp;·&nbsp;&nbsp;<a href="README.ja.md">日本語</a>&nbsp;&nbsp;·&nbsp;&nbsp;<a href="README.es.md">Español</a>&nbsp;&nbsp;·&nbsp;&nbsp;<a href="README.pt-BR.md">Português</a>&nbsp;&nbsp;·&nbsp;&nbsp;<a href="README.de.md">Deutsch</a>&nbsp;&nbsp;·&nbsp;&nbsp;<a href="README.fr.md">Français</a></p>

<p align="center">Built by <a href="https://github.com/AlexjComeau">Alex Comeau</a></p>

<p align="center">
  <a href="https://github.com/AlexjComeau/marmalade/actions/workflows/ci.yml"><img src="https://github.com/AlexjComeau/marmalade/actions/workflows/ci.yml/badge.svg" alt="Tests"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-b85a00" alt="MIT license"></a>
  <img src="https://img.shields.io/badge/python-3.12%2B-b85a00" alt="Python 3.12 or newer">
  <img src="https://img.shields.io/badge/dependencies-none-b85a00" alt="No dependencies">
  <a href="docs/judging.md"><img src="https://img.shields.io/badge/graded%20by-Jev%201.14-b85a00" alt="Answers graded by Jev 1.14"></a>
  <a href="https://glama.ai/mcp/servers/AlexjComeau/marmalade"><img src="https://img.shields.io/badge/MCP-Glama-b85a00" alt="Marmalade on Glama"></a>
</p>

<p align="center">
  <a href="https://alexjcomeau.github.io/marmalade/demo/">Demo report</a>&nbsp;&nbsp;·&nbsp;&nbsp;
  <a href="https://alexjcomeau.github.io/marmalade/guides/">Guides</a>&nbsp;&nbsp;·&nbsp;&nbsp;
  <a href="docs/README.md">Docs</a>&nbsp;&nbsp;·&nbsp;&nbsp;
  <a href="docs/compare.md">Compare</a>&nbsp;&nbsp;·&nbsp;&nbsp;
  <a href="CHANGELOG.md">Changelog</a>&nbsp;&nbsp;·&nbsp;&nbsp;
  <a href="https://github.com/AlexjComeau/marmalade/discussions">Discussions</a>
</p>
<p align="center"><sub>0.22.0, 28 December 2026 · 31 releases since 29 November</sub></p>

https://github.com/user-attachments/assets/89be7be2-8307-465d-964a-f535dbd8c31f

## Stop paying hundreds for AEO / GEO.

**Marmalade is a free, open source AI visibility tracker: it asks ChatGPT, Gemini, Perplexity and four other AI
engines the questions your buyers ask, shows you which brands they recommend, and ranks what to write or fix so
they name you too.**

**Hand it to your agent.** Paste one line into Claude Code, Codex, Cursor or any coding agent:

```text
Set up Marmalade for mysite.com from github.com/AlexjComeau/marmalade
```

About 15 minutes later, for $0, your agent comes back with:

| | |
| - | - |
| **An AI-readiness score, with its fixes** | Up to 19 checks of whether AI bots can reach and read your site, one score out of 100 and where it sits among startup sites, and a draft of every fix it can write, with a checklist that ends in one pull request |
| **An identity check** | Whether your home page tells an engine which company you are, the sites that share your name, and the JSON-LD to paste |
| **A draft llms.txt** | The plain index of your key pages that agents read first, drafted from your sitemap |
| **Markdown twins** | A Markdown copy of each page, the text AI bots read most easily |
| **A first look** | Ten of your buyers' questions, asked through the coding agent you already have, and a report of who gets named |
| **The plan** | What to write or fix first, ranked by how many answers each action touches |

No account, no card and no key. The first look needs Claude Code, Codex or Gemini CLI signed in on your machine.
It runs on the plan you have with it, so your agent asks before it starts. Its answers come from the agent's own
model, which can differ from what the ChatGPT app shows, and the report labels them that way. A site that shows
no text before JavaScript runs gets that fix first, and its Markdown twins after. Add a key when you want the
apps' own answers. [AGENTS.md](AGENTS.md) is the runbook your agent follows, step by step.

Running an agency that sells AI search work? Paste this instead, and your agent sets up
[Agency Mode](#agency-mode) with your first clients:

```text
Set up Marmalade Agency Mode for my agency from github.com/AlexjComeau/marmalade
```

How to set it up in Claude Code, start to finish (1:37):

https://github.com/user-attachments/assets/80189378-9026-47c6-b2e4-c12914fc2c3f

For AEO (answer engine optimization), it is an open source alternative to Profound, Peec AI and Jam. It
runs on your machine and keeps every answer. To track the apps buyers use, you pay only for the API calls:
about **$4.80 a month** for 50 questions on six engines every week. Jam's entry plan lists the same tracking
at $144 a month ([every plan compared](docs/compare.md)).

<p align="center">
  <img src="docs/demo.gif" width="800" alt="One command builds a sample project, then the report opens: scores, a trend line and a leaderboard">
</p>

See it before you install: [the demo report](https://alexjcomeau.github.io/marmalade/demo/), or
[a real report on PostHog](https://alexjcomeau.github.io/marmalade/posthog/) ([its files](examples/live-report/)),
which took 118 answers from five engines and cost 20 cents. There are also cards showing
[who AI names](examples/who-gets-named/) for product analytics, CRMs and email marketing.

## Get started

To run it yourself, install it from a terminal:

```bash
pipx install marmalade-ai    # Python 3.12 or newer, no other dependencies
```

New to pipx? [Install it first](https://pipx.pypa.io). With uv instead: `uv tool install marmalade-ai`. Upgrade later with `pipx upgrade marmalade-ai`, and
remove it with `pipx uninstall marmalade-ai`. Windows notes are in the [FAQ](docs/faq.md). No terminal?
[The template](https://github.com/AlexjComeau/marmalade-template) runs Marmalade every week on GitHub's machines, set up
from your browser, and [the agency template](https://github.com/AlexjComeau/marmalade-agency-template) does the same for every client.

Tab completion for bash, zsh and fish: [docs/completion.md](docs/completion.md). `marmalade docs` prints the guides
that came with the version you installed, for you or your agent: [docs/docs-command.md](docs/docs-command.md).

1. **Score your site for free.** `marmalade audit yoursite.com` runs up to 19 checks of whether AI bots
   can read your site, gives one score out of 100 and says what share of a set of startup sites got a
   lower one ([which sites](docs/benchmark.md)). Add `--kit fixes` and it writes a draft of every fix it
   can make into one folder, with a checklist that ends in one pull request. Add `--all` to read up to 500
   pages from your sitemap (`--pages` raises that to 5,000) and name the ones AI bots cannot read or use,
   `--vs rival.com` to set your site beside up to four others, check by check, or `--html` to write the
   audit as one page to hand on ([the audit](docs/audit.md)). It needs no key and no project.
   `marmalade gate` runs the same check on every pull request and fails the ones that make it worse ([the
   gate](docs/gate.md)).
2. **Pick how Marmalade asks.** There is no Marmalade account, and you can mix all three in one project.

   | | What answers | What it costs |
   | - | - | - |
   | **Your coding agent**: Claude Code, Codex or Gemini CLI | the agent's own model, from what it knows | nothing beyond your plan, no key |
   | **Your router key**: OpenRouter or your own | any model by API | your router's prices |
   | **A [Treg](https://treg.to) key** | the apps buyers use: ChatGPT, Gemini, Perplexity, Google AI Mode and AI Overviews, Copilot, Claude | per answer, most under a cent |

   A coding agent's answers are not the ChatGPT app's, so the report keeps them apart. Only a Treg key reaches
   the apps themselves ([what each way measures](docs/own-key.md)). Or ask them yourself, free: `marmalade paste`
   writes this week's questions to a file, you ask each one in ChatGPT, Gemini or Google and paste the answers
   back, and `marmalade paste --import FILE` stores them like a scan's.
3. **Set up and take a first look.** `marmalade start yoursite.com` finds what you have. With Claude Code,
   Codex or Gemini CLI signed in and no key, it offers to use the agent (`--engine claude_code`, `codex` or
   `gemini_cli` picks it without asking); with a Treg key, it asks for it with the typing hidden and saves it
   in the project's `.env` file. After you say yes, it drafts your competitors
   and about 25 questions from your home page. Then it offers a first look: 10 questions on your agent, or on
   ChatGPT, Google AI Overviews and Perplexity for about 5 cents with a key. It asks before each step that
   spends, and it opens your report at the end.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/no-key-dark.svg">
    <img src="docs/no-key-light.svg" width="1100" alt="marmalade start with no Treg key and Claude Code on the machine: it offers Claude Code, drafts 5 competitors and 25 questions with it, asks 10 questions on your own plan with no Treg cost, and writes your report. Codex and Gemini CLI work the same way.">
  </picture>
</p>

4. **Check the draft, then scan everything.** `start` makes a project folder, `marmalade-yoursite-com`. Read
   its `marmalade.toml`, the file that lists your brand, competitors and questions. Fix any competitor it got
   wrong, and cut the questions no buyer would ask. Then:

   ```bash
   cd marmalade-yoursite-com
   marmalade run       # every question on every engine, then the plan and the report
   ```

   `marmalade run` prints its price first and stops at `max_cost` in marmalade.toml. `marmalade schedule` puts it on a timer: a
   cron line, a macOS launchd job, a Windows scheduled task, or a [GitHub Actions workflow](examples/scheduled-scan/marmalade.yml)
   that runs while your computer is off. Add a Slack, Discord or Teams webhook to `.env` and every run posts
   the headline numbers there ([two minutes of setup](docs/slack.md)).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/commands-dark.svg">
    <img src="docs/commands-light.svg" width="1100" alt="The five steps and their commands: set up (init, doctor), scan, read (report, changes), fix (plan, why, verify), repeat (run, schedule, slack).">
  </picture>
</p>

No key yet? `marmalade demo --open` builds a made-up project and opens its report. In a project, plain
`marmalade` tells you where things stand and what to run next. [Your first ten minutes](docs/quickstart.md)
has a short path for a software company, a local business, an agency and an open-source project. The product's
own words, such as first look, the plan and brief, are defined in the [glossary](docs/glossary.md).

## How it works

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/how-it-works-dark.svg">
    <img src="docs/how-it-works-light.svg" width="1100" alt="Your questions are asked one of three ways: a coding agent you already have, with no key; a Treg key, for the apps buyers use such as ChatGPT, Gemini and Google; or a router key of your own, for any model by API. Every answer is stored on your machine. From the answers you get the report, the plan and an MCP server for your agent.">
  </picture>
</p>

Marmalade asks each question the way you chose and stores the full answer on your machine. Everything
else, from the scores to the plan, is worked out from those stored answers, and the report says which way
each answer was asked: App, API or Coding agent.

With a Treg or OpenRouter key, each answer is graded once by [Jev](docs/judging.md), a decision model made by
TypeSafe, for about $0.0001 an answer. Jev decides which brands an answer really means, to keep a common word, or
another company with your name, from being counted as yours. It also grades how the answer describes each brand,
which one it recommends, and whether it gets your facts right. It returns labels and probabilities, never text
of its own, and the model's version is stored with the grade ([what Jev is asked, word for word](docs/judging.md)).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/questions-dark.svg">
    <img src="docs/questions-light.svg" width="1100" alt="marmalade start reads your site in one call, under a cent, and drafts 5 topics with 5 wordings each. One topic, agency crm, opened: a wording that names your niche, a specific case, a 'best' wording, a chat-style wording and a how-to. No question names you or a rival.">
  </picture>
</p>

## What you get

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/report-dark.png">
    <img src="docs/report-light.png" width="900" alt="The marmalade report on demo data: a one-sentence summary, the first three actions, visibility, citation share, average position, a trend line and a leaderboard">
  </picture>
</p>

### Three numbers

| Number | What it means |
| - | - |
| Visibility | The share of answers that name you |
| Citation share | The share of answers that link to your site |
| Average position | Where you come among the brands you track, when you are named |

A visibility of 40% means 40 of every 100 counted answers named you. Answers vary from one scan to the
next, so each figure carries a noise band, and a move smaller than the band is marked "within noise".
Questions that already name you or a competitor are asked but left out of the scores, so the numbers come
from questions any brand could win. Each number is worked out from answers like this one
([how, in detail](docs/scoring.md)):

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/anatomy-dark.svg">
    <img src="docs/anatomy-light.svg" width="900" alt="One made-up AI answer to 'best crm for a small agency' naming three brands with Lumen second, citing a link on Lumen's own site and graded for tone, and how it adds to Visibility, Citation share and Average position.">
  </picture>
</p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/noise-dark.svg">
    <img src="docs/noise-light.svg" width="1100" alt="Visibility of 43% over 118 answers has a band of plus or minus 9 points, 34% to 52%. Against the next scan, a move to 47% is within noise and a move to 58% is real. The band narrows with more answers: plus or minus 19 at 25, 9 at 118 and 6 at 300.">
  </picture>
</p>

### Who gets named, and how

- **A leaderboard** against the competitors you pick, with each brand's share of voice, a trend line and
  breakdowns by engine, topic, question, buyer stage, who is asking and audience.
- **A competitor map from the first report.** It shows who the answers name in each topic, including names
  you do not track yet. `marmalade discover` lists those names, and `marmalade add-competitor` tracks one by
  re-reading the answers you already have, so nothing is asked again.
- **How AI describes you.** The newest sentence each engine wrote about you, side by side, with the tone
  of every mention. Answers that name you are checked against your `facts.md`, and a wrong price, a wrong
  plan or a description of a different product is flagged.
- **Your niche and the rest.** Set `niche`, or let Marmalade spot it in your questions, and the report
  splits your numbers between the questions that name it and the rest.
- **What AI answers install.** If you ship a package, `marmalade picks` lists the packages your stored
  answers install or import, coding agents first. List yours as `packages` in marmalade.toml and it also
  shows what was picked when yours was not ([how](docs/picks.md)). Free.
- **The answers themselves.** Open any question in the report to read what each engine said, with every
  tracked brand marked, and the pages it cited, grouped by kind: your site, competitors' sites, review
  sites, community and docs.

### What to fix

`marmalade analyse` turns the answers into the plan: ranked actions of five kinds.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/plan-dark.svg">
    <img src="docs/plan-light.svg" width="1100" alt="Five things the answers can show each lead to a kind of action (write a page, fix a page, site setup, get listed, join a thread). The plan ranks them by the share of answers they touch, with AI bots that are turned away first.">
  </picture>
</p>

Each action says how many answers are behind it and comes with instructions you can hand to your own AI
agent. `marmalade next` says what is worth doing now. `marmalade brief ID` writes a page brief from the
answers and the pages the engines cite: who is named in your place, what those pages have that yours
lacks, an outline, and the facts you may use. Your agent or a writer drafts the page, or `marmalade draft ID`
writes a first draft from the brief and your facts, through Treg or through a coding agent on your machine.
For an action that asks a site to list you, or to correct what it says about you, `marmalade draft ID` writes
the email to send instead: free, and nothing is sent.
The draft check, `marmalade check draft.md --for ID`, holds any draft against the brief and lists every
figure that is not in your facts file.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/loop-dark.svg">
    <img src="docs/loop-light.svg" width="1100" alt="The loop: scan, decide with marmalade next, get a brief, your agent writes the page, check the draft, verify on the next scan.">
  </picture>
</p>

`marmalade why ID` reads the pages the engines cite for a question and lists how they differ from yours,
such as a comparison table, a FAQ, prices, a date or structured data. It shows what those pages have; it
cannot say why an engine chose them. When the page is live, mark it with
`marmalade action ID --status shipped --url https://...`, keep scanning, and `marmalade verify` tells you
whether the answers moved or the new page got cited. The whole loop, step by step:
[docs/next-steps.md](docs/next-steps.md).

### Alerts, data and extras

- **Alerts.** A question lost on three engines, a wrong fact or an engine that is down leads the report, the
  digest and the message in Slack, Discord or Teams. `marmalade changes` prints what moved since the last scan.
- **What the stored answers already tell you.** The report also shows how favourable the mentions of each brand are
  over time, the questions you nearly have (your site cited but not named, or a competitor named only a little more
  often than you), where each engine gets its answers by kind of site, the third-party pages the engines lean on and
  who those pages get named beside, and, since the last scan, your pages that fewer answers cite and competitor pages
  cited for the first time. All of it from the answers you already have, with nothing asked again.
- **A draft llms.txt.** `marmalade llms-txt yoursite.com` writes the plain index of your key pages that AI agents
  read first, from your sitemap and each page's title and description. It is free, needs no project, and it is a
  draft to read before you publish it.
- **Who you are, to an engine.** `marmalade identity yoursite.com` checks that your home page says which company you
  are: structured data, links to your other profiles, one name everywhere. It lists sites that share your name, which
  an engine can mix up with you, and drafts the JSON-LD to paste. Free, no project needed ([details](docs/identity.md)).
- **Markdown twins.** `marmalade twins --from dist` writes a plain Markdown copy of each page beside it (`/pricing.md`
  for `/pricing`), the text AI bots and agents read most easily. It works from a live site too, prints the setup for
  Netlify, Cloudflare, Vercel, Next.js, nginx or GitHub Pages, and checks that GPTBot gets them ([details](docs/twins.md)).
- **A robots.txt that lets the answer bots in.** `marmalade robots yoursite.com` drafts your robots.txt with the
  smallest change that lets the bots that answer questions read the site. Every rule you wrote for other crawlers
  stays, and blocking the bots that only collect training data is your call. Free, no project needed.
- **The fixes, in your site's code.** `marmalade fix yoursite.com --dry-run` shows what it would write
  into your site's repository: robots.txt, llms.txt, llms-full.txt, the IndexNow key, the identity JSON-LD
  and the pull request check, each only where nothing in your config puts its place in doubt. Without
  `--dry-run` it writes them on a new git branch. It never commits or pushes, and `marmalade fix --undo` takes the last run back
  ([how](docs/fix.md)). Free.
- **A watch on your site.** `marmalade watch yoursite.com` runs the free audit and says what changed since
  its last run: a check that now fails or got worse, or one that passes again. `--cron`, `--launchd`,
  `--windows` or `--github` print or write a daily schedule, and alerts go to the Slack, Discord or Teams
  webhook you set ([how](docs/watch.md)).
- **Many sites at once.** `marmalade audit --batch sites.txt --csv scores.csv` scores every site in a file and
  writes one row for each. `marmalade indexnow` tells Bing, and the engines that read IndexNow, that a page is new
  or changed ([both in the audit guide](docs/audit.md)).
- **What Bing and Google say.** `marmalade webmaster` reads the exports you download from Bing Webmaster Tools' AI
  Performance report and Search Console's generative AI report: citations, the searches the AI ran, AI impressions.
  Each page sits beside your tracked answers, and Bing's searches you do not track come with the command to add them
  ([how](docs/webmaster.md)).
- **Demand.** `marmalade volume` estimates how often people ask AI tools about each topic and brand you
  track, for about a cent. Busier topics move their actions up the plan.
- **AI bots on your site.** `marmalade traffic access.log` reads your own server logs: which AI bots read
  which pages, where they hit errors, and how many people arrived from AI answers. With no logs to hand, give it
  the sources or referrers CSV from Google Analytics 4, Plausible, Fathom, Matomo or Simple Analytics. It is free,
  and nothing from your logs is sent anywhere ([how to get the logs](docs/traffic.md)).
- **Proof that the work worked.** `marmalade proof` lists each page you shipped with visibility on its questions
  before and since, and a quote from the answers then and now. The report shows it near the top, and shows where AI names
  you, question by engine, as a heatmap.
- **Rivals and the sites they win on.** `marmalade rivals` shows the questions each competitor owns and the pages
  that win them. `marmalade outreach` lists the third-party sites the answers cite, how often they name you, and
  the move for each.
- **Cards to share.** `marmalade card` draws a "who AI names" image from your answers, with your brand in
  orange. `--wins` makes one for each question an engine named you on at the latest scan and not the one
  before, and `--animate` a chart of your share moving scan by scan (MP4 and GIF with Chrome and ffmpeg). Free.
- **A badge for your README.** `marmalade badge` writes a badge that says in how many AI answers you are named,
  and the scheduled scan keeps it current. `marmalade audit yoursite.com --badge` prints one with your
  AI-readiness score. Both are free.
- **Coding agents and router models as engines.** Add `claude_code`, `codex` or `gemini_cli` to `engines` and the same
  questions go to that agent on your machine, so a developer tool can see whether coding agents recommend it. Add `api:` and a
  model's name and they go to that model through your own router key. The report lists both apart from the apps' answers
  ([how](docs/own-key.md)).
- **A report you can click.** `marmalade ui` opens the report as a page on your own computer: set an action's status, add a
  question or a competitor, update the plan and run the site check, all free. Scans and drafts stay in the terminal
  with their price ([how](docs/ui.md)).
- **Your data as files.** `marmalade export` writes the numbers, the plan and every stored answer as CSV, and
  `marmalade report --md` writes a short Markdown version for a pull request or a wiki.
- **Several clients.** [Agency Mode](#agency-mode) runs a whole book of clients from one folder. Without it,
  `marmalade overview` reads every client's project folder and writes one page across them.
- **A report you can narrow.** The Questions table filters itself by topic, persona and engine, and a search
  box finds a word in the questions and in the answers under them.
- **The report in your language.** Its labels and sentences come in Spanish, French, German, Portuguese,
  Japanese and Chinese too, following `language` in marmalade.toml or `[report] language`.
- **Several countries in one project.** Give a question its own `country` (and `language`) and it is asked as a
  buyer there; the report splits the numbers by country and the Questions table filters by it. The same words
  in two countries are two questions.
- **Your existing questions.** `marmalade add-prompt --from export.csv` imports a list from another tracker
  or a spreadsheet. `marmalade suggest --from calls.txt` hands sales call notes or support tickets to your
  agent, which pulls out the questions your buyers ask in their own words.

## Agency Mode

Run an AI search practice for your clients from one folder. Paste the agency line from the top of this page into
your coding agent, or run `marmalade agency setup` yourself: it asks your
agency's name, contact, colour and logo and your first clients, drafts them, offers a first scan and opens HQ.
`marmalade agency init` sets up the workspace alone;
`agency add` sets up each client from its home page (one site, or a CSV of your book); `agency pitch prospect.com`
makes a one-page snapshot for a sales call: how often AI names them, who it names instead, and the three pieces of
work that would change it. `agency run` scans every active client inside the monthly and per-client spend caps you
set, and asks before it spends. Client reports carry your logo, colour and contact, and print to PDF; set
`whitelabel = true` and the "Made with Marmalade" line goes too. `agency schedule` runs every client each Monday
inside your caps and posts HQ's summary to your Slack, Discord or Teams. `agency monthly` writes each client's
two-page monthly report, `agency portal` a page per client at an unlisted link, `agency deck` turns a pitch into six
slides, and `agency prospects "dentist" --city Austin` lists the businesses AI leaves out in a category: your leads.
No terminal? [The agency
template](https://github.com/AlexjComeau/marmalade-agency-template) runs it all on GitHub's machines, set up from your browser.

`agency hq` writes HQ, the agency's dashboard for Monday morning: visibility over time across every client, each client
against its top rival, which clients need you, urgent first, and the rule that put each one there (a real drop, a wrong
fact, a stale scan, nothing shipped, a renewal coming with no rise), coverage on every engine, renewals, budget, and
the portfolio with its trends, and the work board: every client's work by stage, with each owner's load.
`marmalade agency demo --open` builds a made-up agency with 8 clients, free.
[The guide](docs/agencies.md).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/agency-hq-dark.png">
    <img src="docs/agency-hq-light.png" width="900" alt="HQ for a demo agency: key numbers, visibility over time for every client, each client against its top rival, and the clients that need attention">
  </picture>
</p>

## Use it from your agent

`marmalade init` connects your AI agents as it sets up a project. It writes the MCP settings that Claude
Code, Cursor and VS Code read when they open the folder (MCP is the standard way an agent calls a tool),
and an `AGENTS.md` that tells any agent which commands cost money. `marmalade connect` does the same for an
existing project, and `marmalade connect --client NAME` writes the settings for Codex, Gemini CLI, Zed and
other agents ([docs/install.md](docs/install.md)). Every command an agent needs prints JSON with `--json`. The
server also offers the plugin's routines as MCP prompts and the report, plan and facts as resources, and
`marmalade schema` describes every command for an agent in one JSON document. For another MCP client, add
the server yourself:

```bash
claude mcp add marmalade -- marmalade -C /path/to/project mcp
```

The server is listed in the official [MCP Registry](https://registry.modelcontextprotocol.io/v0/servers?search=io.github.AlexjComeau/marmalade) as `io.github.AlexjComeau/marmalade`, and on [Glama](https://glama.ai/mcp/servers/AlexjComeau/marmalade).

The plugin adds the same tools plus seven commands: `/marmalade:setup`, `/marmalade:site-check` (the free checks
of your site), `/marmalade:report`, `/marmalade:next-action`, `/marmalade:build-page`, and for agencies
`/marmalade:monday` and `/marmalade:pitch`. Each one needs Marmalade installed first.

| Agent | Install |
| - | - |
| Claude Code | `/plugin marketplace add AlexjComeau/marmalade`, then `/plugin install marmalade@marmalade` |
| Codex | `codex plugin marketplace add AlexjComeau/marmalade`, then install Marmalade from `/plugins` |
| Cursor | Copy the [plugin](plugin/) folder to `~/.cursor/plugins/local/marmalade`, then run Developer: Reload Window. The button below adds the MCP server alone. |
| Other agents | `npx skills add AlexjComeau/marmalade` installs the seven skills below (it needs Node.js 22.20 or newer) |
| Any other agent, the MCP server alone | `marmalade connect --list`, then `marmalade connect --client NAME` in your project |
| Install links | [VS Code, Kiro, Cursor, LM Studio and Goose](docs/install.md#install-links): a link adds the MCP server, then you add your project folder |

<a href="https://cursor.com/install-mcp?name=marmalade&amp;config=eyJjb21tYW5kIjoibWFybWFsYWRlIiwiYXJncyI6WyJtY3AiXX0="><img src="https://cursor.com/deeplink/mcp-install-dark.svg" alt="Add Marmalade's MCP server to Cursor" height="32"></a>

### Skills for your agent

| Skill | What your agent can do with it |
| - | - |
| [ai-visibility-tracking](plugin/skills/ai-visibility-tracking/SKILL.md) | Set up tracking, price a first scan, run it with your yes, read the report |
| [ai-crawler-check](plugin/skills/ai-crawler-check/SKILL.md) | Check whether AI bots can read your site, and fix what blocks them. Free |
| [ai-identity-check](plugin/skills/ai-identity-check/SKILL.md) | Check that your home page says which company you are, and draft the JSON-LD. Free |
| [ai-markdown-twins](plugin/skills/ai-markdown-twins/SKILL.md) | Check or write a Markdown copy of each page for AI bots. Free |
| [ai-webmaster-reports](plugin/skills/ai-webmaster-reports/SKILL.md) | Read Bing's and Google's own AI numbers from the exports you download. Free |
| [ai-bot-traffic](plugin/skills/ai-bot-traffic/SKILL.md) | Read which AI bots visit and who arrives from AI answers, from your logs. Free |
| [ai-answer-to-page](plugin/skills/ai-answer-to-page/SKILL.md) | Turn a question you lose into a brief, a page and a checked draft |

No Node.js 22? Copy the folders in [plugin/skills](plugin/skills/) into your agent's skills folder, for
example `.claude/skills/` in your project for Claude Code.

The tools set up a project, read the stored answers, work the plan, write briefs and check drafts. They
can also run the site audit, compare your site with your competitors', say what changed since the last
`marmalade watch` and show what `marmalade fix` would write, without writing it. The site checks work in any
folder, with no project, and `start_project` makes a project for an agent that has no terminal.
`/marmalade:build-page` writes the page, and puts it up as a pull request only when you say so. Replies are
sized for a model, with a long list a page at a time, and no MCP tool spends money. A paid command reaches
your agent marked as paid, and the agent runs it only after it tells you the price and you say yes.
`get_report` gives your agent the report's numbers and the path of the page it wrote, so it can tell you
where the report is or open it for you. Setup for other clients and the full list of tools:
[docs/agent.md](docs/agent.md).

## What it costs

A coding agent costs nothing beyond the plan you have with it. For the apps buyers use, you pay Treg for
the calls and nothing else. These are the estimates per answer that the setup check (`marmalade doctor`)
and `--dry-run` use:

| Engine | Per answer |
| - | - |
| Google AI Mode, Google AI Overviews | $0.00015 |
| Gemini | $0.0024 |
| ChatGPT | $0.0028 |
| Perplexity | $0.002 |
| Copilot (Bing) | $0.015 |
| Claude | $0.065 |

Fifty questions on the first six engines make 300 answers, about $1.12 a scan. Weekly, that is about $4.80
a month; daily, about $34. Claude is off by default, because one Claude answer costs more than the other
six engines together. Treg reports the real cost of each call, and Marmalade stores it with each answer.
`max_cost` in `marmalade.toml` caps one scan: a call starts only if its estimate still fits under the cap.
The measured prices, from real calls on 26 November 2026, and each engine's Treg tool are in
[docs/engines.md](docs/engines.md).

Five commands can spend money, and each one says what it costs, and who bills, before it calls anything:

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/costs-dark.svg">
    <img src="docs/costs-light.svg" width="900" alt="scan, run, volume, init --site and draft can cost money and say what they cost, and who bills, first. A coding agent costs no Treg money: it runs on your own plan. Every other command and every MCP tool is free, and max_cost caps every scan.">
  </picture>
</p>

Claude is the engine the paid trackers charge most for. Jam sells it as an add-on. At every size its
calculator showed on 26 November 2026, Marmalade's bill for all seven engines came to less than that
add-on alone:

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/claude-cost-dark.svg">
    <img src="docs/claude-cost-light.svg" width="1100" alt="Monthly cost of asking every question every other day on seven engines. 50 questions: Jam $282, Marmalade $66. 200 questions: Jam $591, Marmalade $262. 400 questions: Jam $1,003, Marmalade $525. In each case Marmalade's whole bill is less than Jam's Claude add-on alone.">
  </picture>
</p>

## Next to the hosted trackers

This is what Jam, Peec AI, OtterlyAI and Profound list on their own sites, read on 26 November 2026, set
against Marmalade. Every plan and feature, with each product named, is in [docs/compare.md](docs/compare.md).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/same-tracking-dark.svg">
    <img src="docs/same-tracking-light.svg" width="1100" alt="The same tracking, a month: Jam Starting out $144 against about $4.80 on Marmalade; Peec AI Starter $95 against about $7.40; OtterlyAI Standard 189 euros against about $26. Prices read 26 November 2026.">
  </picture>
</p>

| | Marmalade | The hosted trackers |
| - | - | - |
| Price | The API calls: about $4.80 a month for 50 questions a week on six engines | A subscription: €29 to $974 a month on the plans they list, or by quote |
| Your data | Every answer, in full, in one SQLite file on your machine | In their cloud |
| Claude | At cost, about 6.5 cents an answer | An add-on, triple credits, or Enterprise only |
| AI bots on your site | From your own server logs, free | Included at Peec AI, OtterlyAI and Profound |
| Demand for a topic | AI search volume, about a cent a refresh | Included at Peec AI and Profound |
| Page work | A brief, a first draft on request, a draft check, and your agent opens the pull request | Jam and Profound draft pages for you |
| Agents | MCP server, seven agent skills, Claude Code, Codex and Cursor plugins, `--json` output, AGENTS.md | MCP at all four |
| Team logins, AI shopping | Not built | Logins at all four; shopping at Peec AI and Profound |
| Source | Open source, MIT | Closed |

## Other open source tools

Marmalade isn't the only free way to see what AI says about you.

Three other trackers you can host yourself:

- **[Elmo](https://github.com/elmohq/elmo)** (MIT): a web app that asks every question several times a day and
  stores each answer in PostgreSQL. A scraping service reads the ChatGPT, Gemini and Google apps.
- **[Limelit Open](https://github.com/limelit-co/open)** (Apache-2.0): a single program with a dashboard, an MCP
  server and a SQLite file. It starts with one API key, and scrapers add Copilot and Google's AI answers.
- **[GEO/AEO Tracker](https://github.com/danishashko/geo-aeo-tracker)** (MIT): a dashboard, a command line and an
  MCP server for ChatGPT, Gemini, Google AI Mode and Perplexity, collected through Bright Data. Results stay in
  your browser by default.

More trackers, and free tools for the site side, are in [docs/alternatives.md](docs/alternatives.md).

## Why I built it

I'm a go-to-market engineer. Every week for months, I've asked all the major AI engines (ChatGPT, Claude,
Gemini, Perplexity, Copilot and Google's AI) the questions a buyer would ask, to see who they name, which
pages they cite and where AI search traffic comes from. Every round taught me something, and I kept
improving the method: better questions, a stricter test for what counts as a mention, and a clearer order
for what to fix first.

Over the same months, more companies started selling this as a service, and in my opinion most of them are
priced out of reach for a young company. Yet the work underneath is a set of API calls, and for a small
setup those cost a few dollars a month, as the table above shows. So I built Marmalade to cost exactly
that. It runs on your machine, keeps every answer in a file you can open, and turns the answers into a
short, ranked list of what to fix. I made it for teams that can't justify an expensive AEO service but
still want to do this work well. It is free and open source, and you pay only for the API calls.

If you build growth systems too, I'd like to hear what you track. You can find me on
[GitHub](https://github.com/AlexjComeau).

## What leaves your machine

Marmalade has no server of its own, no account and no telemetry. Where your questions go depends on how
you ask:

- A coding agent on your machine sends them to its maker (Anthropic, OpenAI or Google), on your own account
  with that agent. No key of Marmalade's goes along.
- With a Treg key, your questions, country and language go to Treg, which passes them to each engine.
- Grading sends the question, the answer, the brand names and your facts file to Jev, through Treg.
- `init --site` reads your home page, `volume` sends your topics and brand names, and Slack, Discord or
  Teams get a message only if you set a webhook.
- `draft` sends the page brief and your facts file to Claude through Treg, or to a coding agent on your
  machine, only when you run it.
- An engine you name as `api:MODEL` is asked through a router of your own, on your key: its questions go to
  that router and not to Treg ([how](docs/own-key.md)).

Everything else stays on your machine. The full list is in [SECURITY.md](SECURITY.md), and [PRIVACY.md](PRIVACY.md) is the privacy statement: what leaves your machine, what is stored, and where.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/data-flow-dark.svg">
    <img src="docs/data-flow-light.svg" width="900" alt="Your questions are asked one of three ways: through your coding agent to its maker on your account, through Treg to the apps buyers use, or through your own router. The answers come back into a local database. Grading, volume and init --site send a little more, Slack, public web pages and server logs are optional, and there is no Marmalade server, account or telemetry.">
  </picture>
</p>

More about Treg, for the apps' own answers:

- [treg.to/pricing](https://treg.to/pricing) - what each call costs
- [treg.to/docs](https://treg.to/docs) - how keys and calls work
- [treg.to/mcp/](https://treg.to/mcp/) - every Treg tool inside your agent, beyond these nine
- [treg.to/gtm-engineering.md](https://treg.to/gtm-engineering.md) - Treg's guide to go-to-market work with these tools

## FAQ

**Is there a free, open source alternative to the paid AI visibility trackers?** Yes. Marmalade is MIT
licensed and runs on your machine with no subscription. You pay only for the API calls. More open source
tools are in [docs/alternatives.md](docs/alternatives.md).

**How much does it cost to track brand visibility in AI search?** With Marmalade, nothing beyond your plan
through a coding agent you already have. For the apps buyers use, about $1.12 a scan for 50 questions on six
engines: about $4.80 a month weekly, about $34 daily. There is no subscription; the cost is the API calls, and
each scan's price shows before it runs.

**Which competitors does ChatGPT recommend instead of us?** Marmalade's report shows, for each question,
which brands each engine named. `marmalade discover` lists names the engines keep giving that you do not track
yet, and `marmalade why ID` shows what the pages the engines cite have that yours does not.

**How does the cost compare at a larger scale?** The gap narrows as volume grows. At 1,000 questions a day,
the API bill is real money. Every plan, the method, and what the paid trackers' prices buy that Marmalade
does not do are in [docs/compare.md](docs/compare.md).

**Can I trust the numbers when AI answers change every time?** Read them with their noise band. Every
visibility figure carries one, and a move inside it is chance.

More questions, including Windows: [docs/faq.md](docs/faq.md). When something goes wrong:
[docs/troubleshooting.md](docs/troubleshooting.md).

## Documentation

| Start here | Run it for real | Reference |
| - | - | - |
| [Your first ten minutes](docs/quickstart.md) | [A report in Slack, Discord or Teams every day](docs/slack.md), [Agency Mode](docs/agencies.md) | [Every command](docs/commands.md), [tab completion](docs/completion.md), [the guides for your version](docs/docs-command.md) |
| [From an answer to a page](docs/next-steps.md) | [Run it on a schedule](docs/schedule.md), [a pull request gate](docs/gate.md), [a daily watch](docs/watch.md) | [Every config key](docs/configuration.md) |
| [FAQ](docs/faq.md) and the [glossary](docs/glossary.md) | [Use it from your agent](docs/agent.md), [add it to your agent](docs/install.md), [from Muse](docs/muse.md) | [How the numbers are computed](docs/scoring.md), [the benchmark](docs/benchmark.md) |
| [Troubleshooting](docs/troubleshooting.md) | [What the paid trackers cost](docs/compare.md), [other open source tools](docs/alternatives.md) | [Engines and costs](docs/engines.md), [how it is built](docs/architecture.md), [which packages AI picks](docs/picks.md) |
| [A real example report](examples/live-report/), [who AI names](examples/who-gets-named/) | [AI on your site](docs/traffic.md), [did it work?](docs/impact.md), [the report you can click](docs/ui.md), [the fixes in your code](docs/fix.md) | [The runbook for AI agents](AGENTS.md) |
| [Add a question pack, or another extension](CONTRIBUTING.md) | [The site audit and the AI-readiness score](docs/audit.md), [who you are, to an engine](docs/identity.md), [Markdown twins](docs/twins.md) | [Bing's and Google's AI numbers](docs/webmaster.md) |

## Where Marmalade stops

Marmalade gives you the plan, the brief, the instructions for your agent, a first draft when you ask for
one, and the draft check. You, a writer or your agent finishes the page, and your agent opens a pull
request only when you say so. The report is a file you open, and the schedule is cron, launchd, Windows
Task Scheduler or a GitHub Action. `marmalade fix` writes files into your site's repository and stops
there: it does not commit, push or deploy.

## The files in a project

`marmalade.toml` lists your brand, competitors, engines and questions; each question is a `[[prompt]]`
entry. `facts.md` holds what is true about your product, so a wrong answer can be caught. `marmalade.db`
keeps everything asked and answered, and `marmalade export` writes it out as CSV. Any key you add, Treg's or
your router's, lives in `.env`.

[Quick start](docs/quickstart.md) - [Troubleshooting](docs/troubleshooting.md) - [Changelog](CHANGELOG.md) - [Contributing](CONTRIBUTING.md) - [Security](SECURITY.md) - [Privacy](PRIVACY.md) - MIT licensed.
