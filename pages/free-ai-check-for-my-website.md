---
title: How can I check my website's AI visibility for free in a few minutes?
description: Run four free checks with no key and no account, then ask a few buyer questions through the coding agent you already have. No new bill.
question: how can i check my website's ai visibility for free
action:
updated: 2026-12-25
---

Run four free checks on the site, then ask a few of your buyers' questions through a coding agent you already have. Marmalade, a free and open source command line tool, does both, and the four checks need no key, no account and, with a site name, no project.

## Install

```bash
pipx install marmalade-ai
```

Python 3.12 or newer, no other dependencies.

## The four checks

```bash
marmalade audit yoursite.com
marmalade identity yoursite.com
marmalade llms-txt yoursite.com --out llms.txt
marmalade twins yoursite.com --out twins
```

| Command | The question it answers | What you get |
| - | - | - |
| `audit` | Can AI bots read the site? | A score out of 100 and a line per check |
| `identity` | Does the home page say which company this is? | Five checks and a structured data draft |
| `llms-txt` | What would an index of the key pages look like? | A draft file to read and correct |
| `twins` | What do the pages look like as plain text? | A folder of `.md` files to upload |

Nothing is changed on your site. Start with the `audit` lines marked `FIX`: a blocked bot or an empty page undoes the rest. Each has its own page: [bot access](can-ai-bots-read-my-site.md), [company identity](does-ai-know-which-company-i-am.md), [llms.txt](do-i-need-llms-txt.md) and [Markdown twins](serve-markdown-to-ai-bots.md).

The score says whether AI can read your site, not whether it recommends you. To get every draft the audit can make in one folder, with a `CHECKLIST.md` saying where each file goes:

```bash
marmalade audit yoursite.com --kit fixes
```

## The first look

The checks above tell you about your site. To see whether a model names you, someone has to ask it. With Claude Code signed in:

```bash
marmalade start yoursite.com --engine claude_code
```

It reads your home page, drafts competitors and about 25 buyer questions, then asks 10 of them and opens a report of who gets named. It asks for a yes before each step and runs on your own plan, with no extra bill, though it uses some of that plan. `--engine codex` and `--engine gemini_cli` work too.

## What this does not tell you

A coding agent answers from its own model, which can differ from what the ChatGPT or Gemini app tells a buyer. The report labels these answers "Coding agent". Ten answers from one model carry a wide margin of error, which the report gives. To check the apps themselves at no cost, `marmalade paste` writes your questions to a file for you to ask by hand, and `marmalade paste --import FILE` scores what you paste back. Asking the apps automatically takes a key and costs money; see [the cheapest route](cheapest-ai-visibility-tracking.md).

## Frequently asked questions

### Do I have to be a developer?

You need to be comfortable typing commands, or to have a coding agent type them. You can paste "Set up Marmalade for mysite.com from github.com/AlexjComeau/marmalade" into your agent, which follows the project's runbook.

### What if I have no coding agent?

The four checks still work. For the first look, make a project with `marmalade init --site yoursite.com --no-draft` in an empty folder, add your own questions with `marmalade add-prompt`, which removes the template's placeholder, then use paste mode and ask them yourself.

### What should I fix first?

Whatever stops bots from reading the site, then pages with no text before JavaScript runs. After that, say clearly who you are.

## Try it

After the checks, keep the project folder that `start` made. `marmalade next` in it says what to do. Code and docs: https://github.com/AlexjComeau/marmalade
