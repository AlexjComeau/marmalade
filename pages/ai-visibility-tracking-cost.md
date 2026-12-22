---
title: What it costs to track brand visibility in AI search
description: $1.12 a scan, about $4.80 a month for 50 questions a week. What drives the cost of AI search tracking, with per-answer prices for seven engines.
question: how much does it cost to track brand visibility in ai search
action: wr_b7fc6f00
updated: 2026-12-19
---

Tracking brand visibility in AI search costs nothing beyond your plan through a coding agent you already have, and about $1.12 a scan through Treg for 50 questions on six engines (all but Claude, which is off by default). Marmalade, a free, open source (MIT) tool, has no subscription and adds no fee: the bill is the API calls, and each scan prints its price before it runs. This page explains what moves that bill.

## What drives the cost

One scan makes questions x engines x repeats answers. The monthly bill is that times how many scans you run.

- **Questions.** Fifty questions is the size used in the examples on this page.
- **Engines.** Google's two engines cost $0.00015 an answer; Claude costs $0.065 estimated.
- **How often.** Weekly is about 4.3 scans a month, every other day 15, daily 30.
- **Repeats.** `--repeats 3` asks each question three times to see how much the answers vary, from 1 to 5, and multiplies the answers by that number.

## Three ways to ask, and who bills

| How it asks | Who bills | Cost |
| - | - | - |
| Coding agent (Claude Code, Codex, Gemini CLI) | Your plan with that agent | Nothing beyond the plan. About $0.18 of API-equivalent per question for Claude Code on 29 November 2026, not charged to you |
| Your router key (OpenRouter or your own) | Your router | Your router's prices. Marmalade's guess: $0.03 an answer with OpenRouter search on, $0.002 with search off or on another router, $0 for a router on your machine |
| Treg key | Treg | Per answer, as below |

Measured router examples from 2 December 2026: `openai/gpt-5-mini` with two searches cost $0.027 to $0.029 an answer, and `perplexity/sonar` cost $0.005. Free paste mode (`marmalade paste`) costs nothing.

## If you use a Treg key

These are the estimates per answer that `marmalade doctor` and `--dry-run` use. Measured prices from real calls on 26 November 2026 came in at or below them.

| Engine | Per answer |
| - | - |
| Google AI Mode, Google AI Overviews | $0.00015 |
| Perplexity | $0.002 |
| Gemini | $0.0024 |
| ChatGPT | $0.0028 |
| Copilot (Bing) | $0.015 |
| Claude | $0.065 estimated, $0.055 measured |

Through Treg a Claude answer is estimated at about 6.5 cents; Marmalade adds nothing. One Claude answer costs more than the other six engines together, which is why it is off by default. Copilot is most of the six-engine bill. Grading each answer with Jev adds up to $0.0001 an answer.

## Scan math

Fifty questions on the six default engines make 300 answers, about $1.12 a scan. Weekly, about $4.80 a month; daily, about $34. A first look of 10 questions on ChatGPT, Google AI Overviews and Perplexity is about 5 cents.

Adding Claude, the seven-engine monthly bill for 50 questions comes to about $19 weekly and about $66 every other day. At 200 questions every other day it is about $262, and at 400 about $525.

## Scaling to 1,000 questions a day

The gap with hosted plans is widest for small setups. At 1,000 questions a day on six engines the API bill is about $675 a month; Jam's At scale plan listed $974 a month on 26 November 2026. With Claude added, 1,000 questions daily is about $2,625 a month. At that size the API bill is real money.

## Capping the bill

`max_cost` in `marmalade.toml` caps one scan: a call starts only if its estimate still fits. A new project caps a scan at $2.00, no single call may cost more than 25 cents, and a call that costs more than its estimate can push a scan a few cents over at most. Treg reports each call's real cost and Marmalade stores it with the answer, so `marmalade report` shows what you really spent. A router has no per-call price limit, only a cap of 6,000 tokens and 3 searches an answer, so start a new model with `--sample 5`.

## Frequently asked questions

### What does it cost to start with no key?

Nothing beyond your coding agent's plan if Claude Code, Codex or Gemini CLI answers the questions. `marmalade paste` is also free: you ask the apps yourself and import the answers. Or use Treg's free credit: on 26 November 2026 a new verified account got $1.00, about twenty first looks at about 5 cents each.

### What changes the bill most?

Adding Claude, which costs more than the other six engines together, adding Copilot at $0.015 an answer, and asking daily instead of weekly. For the free and cheapest routes, see the [cheapest-way page](cheapest-ai-visibility-tracking.md).

## Try it

```bash
pipx install marmalade-ai
```

Python 3.12 or newer, no other dependencies. Code and docs: https://github.com/AlexjComeau/marmalade
