# What Bing and Google report

Bing and Google count how often their own AI answers use your pages. Neither offers this through an API yet, but both
let you download it. `marmalade webmaster` reads those downloads and shows them beside the answers Marmalade tracks.
It is free, needs no key, and nothing leaves your machine.

```bash
marmalade webmaster ~/Downloads/bing-ai-queries.csv ~/Downloads/bing-ai-pages.csv
marmalade webmaster ~/Downloads/search-console-generative-ai.zip
marmalade webmaster            # what is already stored
```

## What to download

**Bing Webmaster Tools, AI Performance.** It counts the citations of your pages in Copilot and Bing's AI answers, and
lists the grounding queries: the searches the AI ran before it answered. Download each list as CSV: the grounding
queries, the pages, and the daily chart. All three are useful; any one works on its own.

**Search Console, the generative AI report.** It counts impressions and clicks for your pages in Google's AI features.
Choose the period, then Export and Download CSV. The zip comes as it is: Marmalade reads its pages, queries and dates
and passes over the countries and devices.

Search Console's ordinary Performance report exports in the same layout, with every search in it. Marmalade calls the
numbers AI impressions only when the zip's Filters.csv says they came from the AI report; otherwise it says they may
count every search.

Menu names move. If you cannot find the report, look for the export button on any page of Bing's AI Performance or of
Search Console's generative AI view.

## What it shows

- Your citations (Bing) or AI impressions and clicks (Google), over the period the export covers.
- Each page, with how many of your tracked answers in the last 30 days cite it. A page Bing cites often that your
  tracked answers never cite points at questions you do not ask yet.
- Bing's grounding queries, with the intent and topic Bing gives each. Those your questions do not cover come with the
  command to add them: `marmalade add-prompt "the query"`. Add the ones a buyer would ask.

The report (`marmalade report`) shows the same as "What Bing and Google report". Agents read it with the
`get_webmaster` tool.

## How the files are read

Files are recognised by their column names, not their file names, so a renamed file still works. A file with
citations is Bing's; one with clicks or impressions is Google's. Commas, semicolons, decimal commas, percent signs and
UTF-16 (as Excel saves it) are all read. Excel files are not: download CSV instead.

A new list (queries or pages) replaces the last one from the same company, since each export covers the period you
chose. Daily rows are kept day by day, so a newer export adds its days.

Neither company documents the layout of these exports. If a file is skipped as "not a Bing AI Performance or Search
Console export", open an issue with its first line, the column names only, and no data.

## What it is not

Bing and Google count every answer that used your pages, for every question anyone asked. Your tracked answers come
from your own questions, on several engines. The two are different slices of the same picture: use the engines' own
counts to find the questions and pages worth tracking, and the tracked answers to see who gets named and why.
