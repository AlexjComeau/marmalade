# Your first ten minutes

Four short paths: a [software company](#software-company), a [local business](#local-business), an
[agency](#agency-with-clients) or an [open-source project](#open-source-project). Read the start, then yours.

## Before you pick

```bash
pipx install marmalade-ai     # or: uv tool install marmalade-ai
```

Marmalade needs Python 3.12 or newer and installs nothing else
([how to get pipx](https://pipx.pypa.io/stable/installation/), [Windows notes](troubleshooting.md#on-windows)).
There is no Marmalade account. No terminal? [The template](https://github.com/AlexjComeau/marmalade-template)
runs it from your browser, on GitHub.

Marmalade asks AI engines one of three ways, and one project can mix them:

1. **The coding agent you already have** (Claude Code, Codex or Gemini CLI, signed in). No key and no extra
   bill: it uses your own plan. It answers from what its model knows, which can differ from the ChatGPT or
   Gemini app, so the report keeps these answers apart.
2. **A router key of your own**, such as OpenRouter, billed to you.
3. **A [Treg](https://treg.to) key**, for the apps buyers use, such as ChatGPT, Perplexity and Google's AI
   answers. You pay per answer. The key goes in `.env` or the hidden prompt, never into a chat with an AI.

The demo, the site audit with its score and fix kit, `identity`, `llms-txt`, `twins` and reading or planning from
stored answers are free.
To see a finished report first:

```bash
marmalade demo --open
```

It makes a folder, `marmalade-demo`, with invented answers about a made-up CRM, and opens its report.

## Software company

For a team that sells software and wants to know who AI recommends instead.

```bash
marmalade audit yoursite.com
```

In seconds: a score out of 100 and up to 19 checks of what AI bots can and cannot read on your site, with the command
that drafts the fix under each one that fails.

```bash
marmalade start yoursite.com --engine claude_code
```

It reads your home page, drafts competitors and about 25 buyer questions, then asks 10 of them, with your yes
before each step (`codex` and `gemini_cli` work too). Say no to stop and correct `marmalade.toml`, then run it
again to carry on. With a Treg key instead, a first look on three apps is about 5 cents.

```bash
cd marmalade-yoursite-com     # skip this if you started in an empty folder
marmalade next
```

The few things worth doing now, with the command for each.

**Your first result:** `marmalade-report.html` in your browser: how often AI named you, which competitor it named
most, what to do first and every answer.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="report-guide-dark.png">
  <img src="report-guide-light.png" width="900" alt="The top of a report with numbered markers on the one-sentence summary, visibility, the first three actions, the change list, the trend and the leaderboard.">
</picture>

## Local business

For a business that serves a town: a plumber, a dentist, a salon.

```bash
marmalade identity yoursite.com
```

Whether your site tells AI who you are, other sites found with your name, and markup to paste if yours is
missing. Then, in a new folder:

```bash
marmalade init --example local --category plumber --city Austin
```

It writes `marmalade.toml` with 20 questions a neighbour might ask, plus `facts.md`. Put your name, domain and
competitors in `marmalade.toml`, then ask ChatGPT yourself, free:

```bash
marmalade paste --engine chatgpt
```

It writes 10 questions to a file named after today's date. Ask each in a new chat, paste each answer under its
question, then import the file:

```bash
marmalade paste --import paste-chatgpt-2026-12-24.md     # the file it named
marmalade report --open
```

**Your first result:** how many of the 10 answers name you, and a report holding each one, as a customer saw it.

## Agency with clients

For an agency that tracks several brands and pitches new ones.

```bash
marmalade agency demo --open
```

A made-up agency with 8 clients, their reports, one pitch and HQ, the page that says which clients need you.
Then make your own, in a new folder:

```bash
marmalade agency setup "Your Agency"
```

It asks for your brand and first clients, and nothing is spent without your yes.

```bash
marmalade agency pitch theirsite.com --engine claude_code
```

It says what it will ask on your plan and waits for your yes.

**Your first result:** `pitches/theirsite-com/snapshot.html`, one page for the sales call: how often AI names the
prospect, who it names instead and what to fix. [Agency Mode](agencies.md) has the rest.

## Open-source project

For a project with a website or docs site.

```bash
marmalade audit yoursite.com --kit fixes
```

The score, then a folder of drafts for what failed: `llms.txt` (a plain index of your key pages), the JSON-LD that
says who runs the site, Markdown copies of your pages, and `CHECKLIST.md`, which says where each file goes as
steps that end in one pull request. To write the Markdown copies on every build instead, in your site's repo,
after a build into `dist`:

```bash
marmalade twins --from dist
```

A Markdown copy beside each page, for AI bots to read. Pages with almost no text before JavaScript runs are
skipped and named.

**Your first result:** a score for your site and `fixes/`, ready to become one pull request.

To see whether AI names a developer tool, start in a new folder with the closest question pack. There is none for
open-source projects in general, so cut what does not fit.

```bash
marmalade init --example devtool --category "log parser"
```

Put your name and domain in `marmalade.toml`, then:

```bash
marmalade scan --sample 10 --engines claude_code
marmalade report --open
```

Ten questions go to Claude Code on your own plan, and the report says who it named. With no key the answers are
not graded, and the scan says so. `scan` starts at once: with a paid key, add `--dry-run` first to see the price
and ask nothing. `marmalade badge` then writes a README
badge, and [the gate](gate.md) fails a pull request that makes your site worse for AI bots.

## Where to go next

In a project folder, plain `marmalade` says what to run next.

- Do an action and check that it worked: [next steps](next-steps.md)
- Coding agents and router keys: [your own key](own-key.md)
- Run it weekly: [schedule](schedule.md), and post the report to [Slack, Discord or Teams](slack.md)
- Your site: [identity](identity.md), [twins](twins.md), [server log traffic](traffic.md),
  [Bing and Google exports](webmaster.md)
- [Every command](commands.md), [glossary](glossary.md), [troubleshooting](troubleshooting.md)
