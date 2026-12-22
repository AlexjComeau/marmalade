---
title: Don't want to pay a monthly subscription for AEO tracking? An open source tool that does it
description: Marmalade is an MIT-licensed AI visibility tracker that runs on your machine. No subscription: you pay only API calls, or nothing through your coding agent.
question: i don't want to pay a monthly subscription for aeo tracking, is there an open source tool that does it
action: wr_a4b454f0
updated: 2026-12-21
---

Yes. Marmalade is an MIT-licensed AI visibility tracker for AEO, meaning tracking how AI answers treat your brand, a job some call GEO: it asks AI engines your buyers' questions and shows which brands they name. It runs on your own machine, keeps every answer in a local SQLite file, and has no account, server or telemetry. There is no subscription. Through your own coding agent it costs nothing beyond your plan, and for the apps buyers use you pay only API calls, about $4.80 a month for 50 questions a week ([cost page](ai-visibility-tracking-cost.md)).

## What it does

It reports visibility, citation share and average position, each with a noise band, and turns the answers into a ranked plan of pages to fix, with briefs. It asks through your coding agent, a router key of your own, or a Treg key for the apps themselves, and `marmalade paste` is the free manual route.

## The other open source tools

Marmalade is not the only free option, and some of these suit you better. Checked on 30 November 2026. Features change, so read each repo before you choose.

| Tool | Licence | What it is | How it gets answers | What you pay |
| - | - | - | - | - |
| Marmalade | MIT | A command line tool with a report, a ranked plan, page briefs and an MCP server. One SQLite file | Your coding agent, your router key or a Treg key | API calls only |
| [OpenAEO](https://github.com/wespreadjam/openaeo) by Jam | MIT | A Claude Code skill for a first audit | It gets Claude's answers itself; you copy in ChatGPT, Copilot, Gemini, Google's AI Mode and Perplexity | Your time and your Claude plan. No API key |
| [Elmo](https://github.com/elmohq/elmo) | MIT | A web app you host. Asks each question several times a day, stores every answer in PostgreSQL, with an API and an MCP server | Cloro, a scraping service, reads the ChatGPT, Gemini and Google apps; OpenRouter runs the grading | Cloro and OpenRouter. A hosted version starts at $29 a month, checked 30 November 2026 |
| [Limelit Open](https://github.com/limelit-co/open) | Apache-2.0 | One program with a SQLite file, a dashboard and an MCP server. A 0.1 pre-release | Claude, ChatGPT, Gemini and Perplexity by API; Copilot and Google's AI answers by scraper | Your own keys. Its makers also sell Limelit Cloud |
| [GEO/AEO Tracker](https://github.com/danishashko/geo-aeo-tracker) | MIT | A dashboard, a command line and an MCP server for ChatGPT, Gemini, Google AI Mode and Perplexity. Results stay in your browser by default | Bright Data's scraper API | Bright Data and the model calls, per run |

OpenAEO is the better first step if you want one audit with no API key. Elmo is a web app with a database to host. Limelit Open and GEO/AEO Tracker add a dashboard. Marmalade picks up from a first audit: the same questions every week on six engines by default, seven with Claude, every answer kept, and a noise band on each score so you can tell a real move from chance.

## Free is not the same as costless

Every tracker needs a way to collect answers. Some run on scraping services, some on your API keys, and OpenAEO on your time. A coding agent's answers are not the ChatGPT app's, so the report labels them "Coding agent"; only a Treg key reaches the apps themselves.

For comparison, the hosted trackers listed plans from €29 a month (OtterlyAI Lite) to $974 a month (Jam At scale) on 26 November 2026, or by quote. What those buy that Marmalade does not do: a hosted dashboard with team logins, AI shopping tracking, and pages written for you.

## Frequently asked questions

### Which open source tool tracks whether ChatGPT recommends my brand?

Marmalade does through a Treg key, which reaches the ChatGPT app's own answers at an estimated $0.0028 an answer. Through a coding agent you get what that agent's model says, which is a different measure.

### What is a free, self-hosted tool to track brand mentions in AI answers?

Marmalade runs on your machine with no server of its own, and keeps everything in a project folder: `marmalade.toml`, `facts.md` and `marmalade.db`. Elmo and Limelit Open are also self-hosted.

### What is the best open source AI visibility tracker?

It depends on the job. For a first audit with no key, OpenAEO. For a dashboard you host, Elmo or Limelit Open. For weekly tracking, a ranked plan and page briefs on a command line, Marmalade. They can be used together.

### How do I check if my product shows up in ChatGPT answers?

With no key, run `marmalade paste`, which writes your questions to a file. Ask ChatGPT each one yourself, paste the answers under them, and run `marmalade paste --import FILE` to score them. Ten questions take about ten minutes. Or let your own Claude Code, Codex or Gemini CLI answer on your plan, though that shows its model's answers, not the app's. For the ChatGPT app itself, add a Treg key, run `marmalade start yourdomain.com`, then `marmalade scan --sample 10 --engines chatgpt` for about 3 cents, and open `marmalade report --open`.

## Try it

```bash
pipx install marmalade-ai
```

Python 3.12 or newer, no other dependencies. Code and docs: https://github.com/AlexjComeau/marmalade
