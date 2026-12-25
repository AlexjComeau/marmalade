---
title: A Claude Code plugin for tracking brand mentions in AI answers
description: Install the Marmalade plugin in Claude Code: two commands, seven slash commands, seven skills, one approval prompt. Also available for Codex and Cursor.
question: claude code plugin for tracking brand mentions in ai answers
action: wr_9c72aea2
updated: 2026-12-24
---

Yes, there is one: the Marmalade plugin for Claude Code. Marmalade is a free, open source (MIT) AI visibility tracker, and the plugin gives Claude its MCP server, seven skills and seven slash commands, so you can set up tracking, read which brands AI engines name and build the page that fixes a gap from inside Claude Code. Marmalade itself must be installed first.

## Install

```bash
pipx install marmalade-ai
```

Then, inside Claude Code:

```
/plugin marketplace add AlexjComeau/marmalade
/plugin install marmalade@marmalade
```

From a terminal the two plugin steps are `claude plugin marketplace add AlexjComeau/marmalade` and `claude plugin install marmalade@marmalade`.

## Open the right folder

Open Claude Code in the folder that holds your `marmalade.toml`. The server reads the project it is started in. No project yet? `/marmalade:setup yourdomain.com` makes one.

The first time, Claude Code asks you to approve the project's MCP server. Say yes if you set it up. `claude mcp get marmalade` shows what it is.

## The commands

| Command | What it does |
| - | - |
| `/marmalade:setup yourdomain.com` | Sets up a project step by step. It makes no paid call and never asks for your key in chat. |
| `/marmalade:site-check yourdomain.com` | Runs the free checks of your site: the audit and its score, who the site says you are, a draft llms.txt. It changes nothing on the site. |
| `/marmalade:report` | Summarises the latest numbers and what changed. |
| `/marmalade:next-action` | Takes the top action on the plan, explains it, does the work and shows you the diff. |
| `/marmalade:build-page ID` | Writes the page for an action from its brief, checks its own draft and shows you the diff. It opens a pull request only if you ask. |

Two more, `/marmalade:monday` and `/marmalade:pitch`, are for agencies.

## The skills

Claude Code uses these when your request matches:

- **ai-visibility-tracking:** set up tracking, price a first scan, run it with your yes, read the report.
- **ai-crawler-check:** check whether AI bots can read your site and fix what blocks them. Free.
- **ai-identity-check:** check that your home page says which company you are, and draft the JSON-LD. Free.
- **ai-markdown-twins:** check or write a Markdown copy of each page for AI bots. Free.
- **ai-bot-traffic:** read which AI bots visit and who arrives from AI answers, from your logs. Free.
- **ai-webmaster-reports:** read Bing's and Google's own AI numbers from the exports you download. Free.
- **ai-answer-to-page:** turn a question you lose into a brief, a page and a checked draft.

## Codex and Cursor

- **Codex:** `codex plugin marketplace add AlexjComeau/marmalade`, then install Marmalade from `/plugins`.
- **Cursor:** copy the `plugin` folder from the repo to `~/.cursor/plugins/local/marmalade`, then run Developer: Reload Window. Cursor's plugin has the skills, the seven commands and the MCP server. The "Add to Cursor" button in the README adds the server alone.
- **Other agents:** `npx skills add AlexjComeau/marmalade` runs the skills CLI, which copies the seven skills into any agent it supports, and needs Node.js 22.20 or newer. Without Node, copy the folders in `plugin/skills` into `.claude/skills/` in your project.

A second copy, in `plugin-directory/` in the repo, is built for the Claude plugin directory. It runs the `marmalade` command line and reads its `--json` output instead of calling MCP tools, because the directory refuses plugin text that adds a server.

How the tools work, and how the tracker compares with paid ones, are covered on [the coding agents page](ai-visibility-tracker-for-coding-agents.md) and [the comparison page](marmalade-vs-paid-ai-visibility-trackers.md).

## Frequently asked questions

### Do I need Marmalade installed before the plugin?

Yes. Each plugin command needs the `marmalade` program on your machine, and `pipx install marmalade-ai` installs it. It needs Python 3.12 or newer.

### Does the plugin spend money?

Not on its own. No MCP tool spends money, and a paid command reaches Claude marked as paid. Claude tells you the price and runs it only after you say yes. Every paid command also prints its cost before it asks anything.

### Does it need an API key?

Not to start. `/marmalade:setup` makes no paid call and never asks for a key in chat. A key goes in the project's `.env` file, never in a conversation.

### Will build-page publish something without asking?

No. It writes the page and shows you the diff. It opens a pull request only when you say so.

## Try it

```bash
pipx install marmalade-ai
```

Python 3.12 or newer, no other dependencies. Code and docs: https://github.com/AlexjComeau/marmalade
