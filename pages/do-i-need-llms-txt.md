---
title: What is llms.txt, and does my site need one?
description: llms.txt is a plain index of your key pages for AI agents. It is a small fix, not the first one. Draft yours for free with marmalade llms-txt.
question: what is llms.txt and do i need one
action:
updated: 2026-12-25
---

`llms.txt` is a plain text file at `yoursite.com/llms.txt` that indexes your key pages, with a line about each, for AI agents to read first. It is cheap to add, but Marmalade, a free and open source tool, ranks it well below a blocked bot or a home page with no readable text, and publishes no measurement showing that the file changes what an assistant says.

## What goes in it

A heading with your name, one or two sentences on what you do and who for, then sections of links to the pages that matter, such as pricing, docs and comparisons, each with a short description. With a made-up company:

```
# Northwind

> Booking software for small dental practices.

## Pages

- [Pricing](https://northwind.example/pricing): Plans for one chair or many.
```

## How to draft one

```bash
marmalade llms-txt yoursite.com --out llms.txt
```

It needs no key and, with a site name, no project. Without `--out` it prints the draft. It takes the name and description from your home page, finds pages in your sitemap, or in the home page's links when there is none, and reads each page's title and description. Pages are grouped by the first part of their path, top-level pages first. It reads up to 40, and picks a few from every section so a long blog does not fill the file; `--pages` changes the limit.

The command says how many pages the draft came from and whether they came from the sitemap or the home page, and asks you to read every line.

## Before you publish

Fix the description, cut pages that do not help a reader, and add any that are missing. Then upload the file so it answers at `/llms.txt` as plain text. If your site already has one, keep it unless you want to replace it by hand.

## Where it sits among the fixes

Check access first. A `robots.txt` or firewall rule that turns AI bots away matters more than any index, and so does a home page that is empty until JavaScript runs. [The bot access check](can-ai-bots-read-my-site.md) covers both, and also tells you whether an `llms.txt` is already there.

## What it does not do

The command publishes nothing. It can only describe what your pages say in their titles and descriptions, so a site with no sitemap whose home page shows no links without JavaScript gives a draft with the home page alone. An `llms.txt` is an index: it does not contain your pages' text. For that, see [Markdown twins](serve-markdown-to-ai-bots.md). A site can also publish `/llms-full.txt`, its pages in one Markdown file. The audit looks for it, and `marmalade twins yoursite.com --full` writes it; this command does not.

## Frequently asked questions

### Is llms.txt the same as robots.txt?

No. `robots.txt` says which bots may fetch which addresses. `llms.txt` lists pages worth reading and blocks nothing.

### Is it worth adding to a small site?

It takes a few minutes with a draft in hand, so it is a reasonable thing to do once access and readable text are sorted. Do not expect it to get you named by itself.

### How do I know the draft is right?

Open every link and read every line as a stranger would. Correct anything your site does not actually claim.

## Try it

```bash
pipx install marmalade-ai
```

Python 3.12 or newer, no other dependencies. Code and docs: https://github.com/AlexjComeau/marmalade
