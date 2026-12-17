---
title: The cheapest way to track AI search visibility for a small business
description: Start free through your coding agent, paste mode or Treg's free credit, then pay only API calls: about $4.80 a month for 50 questions a week. No subscription.
question: cheapest way to track ai search visibility for a small business
action: wr_b5d42967
updated: 2026-12-19
---

The cheapest way to track AI search visibility is to start free and pay only for the answers you actually collect. Marmalade, a free, open source (MIT) tracker by Alex Comeau, has three free starting points and no subscription. After that, 50 questions a week on the apps buyers use cost about $4.80 a month. This is the same work that AEO (answer engine optimization) tools sell, which some people also call GEO.

## Free routes first

1. **Your coding agent.** Claude Code, Codex or Gemini CLI answer your tracking questions on the plan you already pay for. No key, no card, no extra bill. These answers come from the agent's own model, not from the ChatGPT app, and the report labels them "Coding agent".
2. **Paste mode.** `marmalade paste` writes this week's questions to a file. You ask each one in ChatGPT, Gemini or Google yourself, paste the answers back, and `marmalade paste --import FILE` stores them like a scan's. Ten questions take about ten minutes a week.
3. **Treg's free credit.** Treg is the service that asks the apps themselves. On 26 November 2026 a new verified Treg account got $1.00 of free credit. A first look, 10 questions on ChatGPT, Google AI Overviews and Perplexity, is about 5 cents, so the credit covers about twenty of them.

Before any of these, `marmalade audit yoursite.com` is free and needs no key: it shows whether AI bots can read your site.

## The cheapest paid route

When you want the apps' own answers every week, you have two choices.

- **Your own router key** (OpenRouter, or any address that speaks the OpenAI chat format). You pay the router at its prices. Marmalade guesses $0.03 an answer on OpenRouter with web search on and $0.002 without, and stores what the router really billed. These are API answers, which differ from what the apps show.
- **A Treg key.** One key reaches ChatGPT, Gemini, Perplexity, Google AI Mode and AI Overviews, Copilot and Claude. Treg bills per call and Marmalade adds nothing. Fifty questions on six engines (all but Claude, which is off by default) is about $1.12 a scan, about $4.80 a month weekly.

To keep it cheaper, cap a scan with `max_cost` in `marmalade.toml` and run `marmalade doctor`, which prices your setup before you spend. [What drives the bill, and the per-answer prices, are on the cost page.](ai-visibility-tracking-cost.md)

## Against the cheapest listed paid plans

Each product's own site, listed on 26 November 2026. Marmalade's figures are estimates that assume a Treg key.

| Plan | Listed price | What it tracks | Marmalade, same tracking |
| - | - | - | - |
| OtterlyAI Lite | €29 a month | 16 questions daily, 4 engines | about $3.50 a month |
| Peec AI Starter | $95 a month | 50 questions daily, 3 engines | about $7.40 a month |
| Jam Starting out | $144 a month | 50 questions weekly, 6 engines | about $4.80 a month |
| Profound | by quote, enterprise plans | not listed | not comparable |

Those plans buy a hosted dashboard with team logins. Marmalade writes a report file and does not have logins. [The full comparison is on the vs page.](marmalade-vs-paid-ai-visibility-trackers.md)

## Frequently asked questions

### What is an affordable AEO tool for a startup?

Marmalade, if you or your coding agent can run a command line. Paste "Set up Marmalade for mysite.com from github.com/AlexjComeau/marmalade" into Claude Code, Codex or Cursor and it installs the tool, asks a few questions and opens your report, with no key and no card to start.

### What is the best budget GEO tool for tracking ChatGPT and Perplexity?

Through Treg, a ChatGPT answer is estimated at $0.0028 and a Perplexity answer at $0.002. A ChatGPT-only check of 10 questions is about 3 cents, which includes the one call that drafts your questions: `marmalade scan --sample 10 --engines chatgpt`. Only a Treg key reaches the ChatGPT app's own answers; a coding agent answers from its own model.

## Try it

```bash
pipx install marmalade-ai
```

Python 3.12 or newer, no other dependencies. Code and docs: https://github.com/AlexjComeau/marmalade
