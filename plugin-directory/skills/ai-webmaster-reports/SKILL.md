---
name: ai-webmaster-reports
description: "When the user asks what Bing or Google themselves report about their AI answers: Bing Webmaster Tools' AI Performance, grounding queries, citations in Copilot, or Search Console's generative AI impressions and clicks. Reads the exports they download, with Marmalade's free webmaster command: nothing leaves their machine. Not for server logs (use ai-bot-traffic) or for asking the engines which brands they name (use ai-visibility-tracking)."
license: MIT
metadata:
  version: 0.20.0
  homepage: https://github.com/AlexjComeau/marmalade
---

# Bing's and Google's own AI numbers

Bing and Google count how often their AI answers use a site's pages, and let the owner download it.
`marmalade webmaster` reads those files. It is free.

## Get the export

- **Bing Webmaster Tools, AI Performance:** download the grounding queries, the pages and the daily chart
  as CSV. Any one works on its own.
- **Search Console, the generative AI report:** choose the period, then Export and Download CSV. Pass the
  zip as it is.

The user downloads the files. Do not sign in to either service for them.

## Read it

The counts are stored in a Marmalade project. Use the user's existing one, or ask before making a folder
for it: `marmalade -C ~/ai-reports init --no-agents` (free).

```bash
marmalade -C ~/ai-reports webmaster ~/Downloads/bing-ai-queries.csv ~/Downloads/bing-ai-pages.csv
marmalade -C ~/ai-reports webmaster --json      # what is stored, as data
```

A newer list of queries or pages replaces the last one from the same company. Daily rows are kept day by day.

## Explain the result

- **Bing** gives citations of their pages, and grounding queries: the searches the AI ran before it
  answered.
- **Google** gives AI impressions and clicks. Search Console's ordinary Performance export looks the same
  and counts every search, so repeat the warning when the output gives one.
- **Queries they do not track** come with the `marmalade add-prompt` command. Suggest the ones a buyer
  would ask, and add them only when the user says so.
- **Pages** show how many tracked answers cite each one. A page Bing cites often that no tracked answer
  cites points at a question they do not ask yet.

These counts cover every question anyone asked. Tracked answers cover only the user's own questions, so do
not set the two against each other as one number. If a file is skipped, tell the user which and why.
