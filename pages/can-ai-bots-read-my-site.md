---
title: Can GPTBot, ClaudeBot and PerplexityBot read my website?
description: Run marmalade audit to check robots.txt and your firewall for AI bots, free with no key. Then use your server logs to see which bots really visit.
question: can gptbot claudebot and perplexitybot read my website
action:
updated: 2026-12-27
---

You can find out in seconds: Marmalade, a free and open source command line tool, reads your `robots.txt` and asks for your home page under AI bots' names. It needs no key and, with a site name, no project.

```bash
marmalade audit yoursite.com
```

## Two gates to check

**robots.txt.** There are three kinds of AI bot. Training crawlers such as GPTBot, ClaudeBot and CCBot collect pages for models. Search crawlers such as OAI-SearchBot, Claude-SearchBot and PerplexityBot build the index an assistant searches. Live fetchers such as ChatGPT-User, Claude-User and Perplexity-User read a page because someone asked a question just now. The audit marks `FIX` when a bot that answers depend on is blocked. Blocking only training crawlers costs no points, since that can be a fair choice. `marmalade robots yoursite.com` prints your `robots.txt` with the smallest change that lets the answer bots in.

**Your CDN or firewall.** A site can allow a bot in `robots.txt` and still turn it away. The audit requests the home page as GPTBot, OAI-SearchBot, ClaudeBot and PerplexityBot and reports any that get an error or a challenge page. It marks `FIX` when OAI-SearchBot or PerplexityBot is turned away. A site that refuses only GPTBot and ClaudeBot, the two that collect training data, passes with a note.

## What the output looks like

A score, such as `AI-readiness: 50 of 100`, then up to 19 checks on access, readable text, who runs the site, plain-text copies and sitemaps. A `FIX` line has an arrow under it with the change and, where there is one, the command that drafts it. A `SKIP` could not run, so treat it as unknown.

The score says whether AI can read your site, not whether AI recommends it. To get the drafts in one folder:

```bash
marmalade audit yoursite.com --kit fixes
```

Its `CHECKLIST.md` says where each file goes and what it could not draft.

## Which bots really visit

The audit shows who could get in. Your server logs show who did. This step reads them inside a project folder, which you can make for free by running this in a new, empty folder:

```bash
marmalade init --site yoursite.com --no-draft
```

Then, in that folder, point it at your logs:

```bash
marmalade traffic /var/log/nginx/access.log*
```

It reads nginx, Apache, Caddy or IIS logs, JSON lines or CSV, gzipped or not. You get the number of bot requests split into live fetches, search and training, a table of each bot with its requests, pages and errors, the pages bots read most, the pages where they got errors, and the people who arrived from AI answers.

Anyone can send "GPTBot" as a user agent. When the log holds visitors' addresses, bots from OpenAI, Anthropic, Perplexity, Mistral, Amazon, Google, DuckDuckGo and Common Crawl are checked against the addresses those companies publish (not every bot has a list), and fakes are counted apart. `--no-verify` skips the check.

## What it does not do

- It changes nothing on your site.
- It reads public sites only, so it cannot check localhost.
- The firewall test runs from your own address. A firewall that also checks a bot's real network address may refuse the test and still let the real bot in; your CDN's logs settle that.
- If a CDN serves a page from cache, your server never logs the request.

To run the site check on every pull request, `marmalade gate` fails the ones that make it worse. A bot that gets in may still find little to read; [Markdown twins](serve-markdown-to-ai-bots.md) give it plain text.

## Frequently asked questions

### Should I block GPTBot?

GPTBot collects pages for training, and OpenAI uses a different bot, OAI-SearchBot, for search. Blocking the first is your choice; blocking the second keeps your site out of answers.

### robots.txt allows everything, so why would a bot be refused?

A CDN or firewall rule can block by name before `robots.txt` matters. The audit's firewall line catches rules keyed on the bot's name.

### Where do I get the logs on shared hosting?

cPanel and most shared hosts let you download the raw access log from the control panel. Pass every file that covers the days you care about in one run.

## Try it

```bash
pipx install marmalade-ai
```

Python 3.12 or newer, no other dependencies. Code and docs: https://github.com/AlexjComeau/marmalade
