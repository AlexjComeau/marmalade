---
title: AEO tools cost hundreds a month: what a startup can use instead
description: Listed prices and features for Jam, Peec AI, OtterlyAI and Profound, read 26 November 2026, next to Marmalade, which is free and open source.
question: we're a five person startup and aeo tools cost hundreds a month, what can we use instead
action: wr_4ed6446e
updated: 2026-12-21
---

AEO tools, meaning products that track which brands AI engines name to your buyers, and the hosted ones listed plans from €29 a month (OtterlyAI Lite) to $974 a month (Jam At scale) on 26 November 2026, or by quote. Marmalade is a free, open source (MIT) alternative: it runs on your machine, has no subscription and costs the API calls, about $4.80 a month for 50 questions a week ([how the cost is worked out](ai-visibility-tracking-cost.md)). It does not do everything the paid tools do, and this page lists where they do more.

## Listed prices

What each product listed on its own pricing page on 26 November 2026, against the Marmalade column. That column is an estimate, it assumes a Treg key, and it leaves out grading (up to $0.0001 an answer). For Peec AI it assumes ChatGPT, Perplexity and Google AI Overviews. For OtterlyAI it assumes ChatGPT, Gemini, Perplexity and Google AI Overviews. For Jam, the six engines it lists.

| Plan | Listed price | What it tracks | Marmalade (estimate, assumes a Treg key) |
| - | - | - | - |
| Jam, Starting out | $144 a month | 50 questions, weekly, 6 engines | about $4.80 a month |
| Jam, At scale | $974 a month | 1,000 questions, daily, 6 engines | about $675 a month |
| Peec AI, Starter | $95 a month | 50 questions, daily, 3 engines | about $7.40 a month |
| Peec AI, Pro | $245 a month | 150 questions, daily, 3 engines | about $22 a month |
| OtterlyAI, Lite | €29 a month | 16 questions, daily, 4 engines | about $3.50 a month |
| OtterlyAI, Standard | €189 a month | 120 questions, daily, 4 engines | about $26 a month |
| Profound | No price listed: enterprise plans by quote | Custom | - |

Claude is in none of these plans. Jam sells it as an add-on, OtterlyAI counts 3 credits for each Claude answer, Peec AI has it only on Enterprise, and Profound quotes it. Through Treg a Claude answer is estimated at about 6.5 cents, and Marmalade adds nothing. The gap narrows with volume: at 1,000 questions a day the API bill is about $675 a month.

## Feature by feature

From each product's own site, read on 26 November 2026. "Not listed" means the site did not mention it that day, not that the product cannot do it.

| Feature | Marmalade | Jam | Peec AI | OtterlyAI | Profound |
| - | - | - | - | - | - |
| How it runs | Open source, on your machine | Hosted | Hosted | Hosted | Hosted |
| Where answers live | One SQLite file you own | Their cloud | Their cloud | Their cloud | Their cloud |
| Tone and how AI describes you | Yes, every scan | Not listed | Yes | Yes | Yes |
| Accuracy against your facts | Yes | Not listed | Not listed | Not listed | Yes (FactCheck) |
| Demand for a topic | AI search volume | Not listed | Yes | Prompt research | Yes |
| AI bots on your site | From your logs | Not listed | Yes | Yes | Yes |
| Ranked action plan | Yes | Yes | Yes | Not listed | Not listed |
| Page briefs | Yes | Not listed | Not listed | Yes | Not listed |
| Check a draft | Yes | Not listed | Not listed | Not listed | Not listed |
| Writes the page | Your agent, from the brief | Yes, as a pull request | Not listed | Not listed | Yes, staged in your CMS |
| MCP server | Yes | Yes | Yes | Yes | Yes |
| AI shopping | No | Not listed | Yes | Not listed | Yes |
| Team logins | No | Yes | Yes | Yes | Yes, with SCIM and SOC 2 |

## What Marmalade does not do

- **No hosted dashboard with logins.** All four paid tools are web apps a whole team signs in to. Marmalade writes a report file and posts to Slack, Discord or Teams.
- **No pages written for you.** Jam writes articles and research reports on monthly work credits and opens pull requests. Profound sells agents that do marketing work. Marmalade writes a brief and checks your draft. It drafts a first page only when you ask, and your agent or a writer finishes it.
- **No AI shopping.** Peec AI and Profound track products there.
- **Less data of its own.** Their question volumes come from their own data. Marmalade's AI search volume is DataForSEO's estimate through Treg, and its AI bot figures come from your own server logs.
- **No integrations or support contract.** Search Console, Looker Studio, single sign-on, onboarding sessions and a named contact are on their side.

## Frequently asked questions

### We're a five person startup and AEO tools cost hundreds a month. What can we use instead?

Marmalade, started through the coding agent you already have, then a Treg key if you want the apps' own answers. Jam's Starting out plan listed $144 a month on 26 November 2026 for 50 questions weekly on the six engines it lists; the same tracking is about $4.80 a month here.

### We have nobody technical. Can we still use it?

Yes. A coding agent can set it up from one pasted line, and [the template](https://github.com/AlexjComeau/marmalade-template) runs Marmalade every week on GitHub's machines, set up from your browser.

### When would a startup outgrow it?

When you need team logins, AI shopping tracking, or pages written and published for you. Those are what the paid prices buy, and Marmalade does not offer them.

## Try it

```bash
pipx install marmalade-ai
```

Python 3.12 or newer, no other dependencies. Code and docs: https://github.com/AlexjComeau/marmalade
