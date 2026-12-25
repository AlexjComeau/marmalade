---
title: Can I see how often Bing and Google use my site in their AI answers?
description: Yes. Download Bing's AI Performance report and Search Console's generative AI report, then read both for free with marmalade webmaster.
question: can i see how often bing and google use my site in ai answers
action:
updated: 2026-12-24
---

Yes. Bing Webmaster Tools has an AI Performance report that counts citations of your pages in Copilot and Bing's AI answers, and Search Console has a generative AI report with impressions and clicks for Google's AI features. Neither offers these through an API yet, so you download them, and Marmalade, a free and open source command line tool, reads the files on your machine.

## What to download

**From Bing Webmaster Tools, AI Performance:** the grounding queries, the pages and the daily chart, each as CSV. Grounding queries are the searches the AI ran before it answered. Any one of the three works on its own.

**From Search Console, the generative AI report:** choose the period, then Export and Download CSV. Leave it as the zip. Marmalade reads its pages, queries and dates, and passes over countries and devices.

Menu names move. If you cannot find a report, look for the export button on Bing's AI Performance pages or in Search Console's generative AI view.

## How to read the exports

`webmaster` needs a project folder. If you have none, run this in a new, empty folder; it costs nothing:

```bash
marmalade init --site yoursite.com --no-draft
```

Then, in that folder:

```bash
marmalade webmaster ~/Downloads/bing-ai-queries.csv ~/Downloads/bing-ai-pages.csv
marmalade webmaster ~/Downloads/search-console-generative-ai.zip
```

Run `marmalade webmaster` with no files to see what is stored.

## What the output shows

- Your citations from Bing, or AI impressions and clicks from Google, for the period the export covers.
- Each page, with how many of your tracked answers from the last 30 days cite it. In a new project that is zero until you have run a scan.
- Bing's grounding queries, with the intent and topic Bing gives each. Those your questions do not cover come with the command to add them, `marmalade add-prompt` followed by the query. Add the ones a buyer would ask.

`marmalade report` shows the same under "What Bing and Google report".

## Two traps with the files

- Search Console's ordinary Performance report exports in the same layout, with every search in it. Marmalade calls the numbers AI impressions only when the zip's `Filters.csv` says they came from the AI report. Otherwise it says they may count every search.
- Excel files are not read. Download CSV instead. Commas, semicolons, decimal commas and UTF-16 are all fine.

Files are recognised by their column names, so renaming one does no harm. A new list of queries or pages replaces the last one from that company, and daily rows are added day by day.

## What it does not do

It fetches nothing from your Bing or Google account, and nothing leaves your machine. Neither company documents the layout of these exports, so a file can be skipped as unrecognised. The two companies count answers to every question anyone asked, while your tracked answers come from your own questions on several engines. Use the first to find pages and questions worth tracking, and the second to see who gets named.

For what bots read on your own server, which these reports do not list, see [the bot access page](can-ai-bots-read-my-site.md).

## Frequently asked questions

### What are grounding queries?

They are the searches Bing's AI ran before it wrote an answer that cited you. They can differ from the words the person typed, which is why they are useful to read.

### Do these reports cover ChatGPT or Perplexity?

No. Bing's report covers Copilot and Bing's AI answers, and Google's covers Google's AI features. Other assistants need their own check.

### Does any of this cost money?

The `webmaster` command is free and needs no key. A later scan of your own questions may cost money, depending on how you ask them; see [the cost page](ai-visibility-tracking-cost.md).

## Try it

```bash
pipx install marmalade-ai
```

Python 3.12 or newer, no other dependencies. Code and docs: https://github.com/AlexjComeau/marmalade
