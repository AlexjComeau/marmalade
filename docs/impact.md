# Did it work?

Marmalade tells you what AI assistants say about you and what to change. This page is about the step after:
knowing whether a change did anything. Three sources answer that, and each one sees a different part of the picture.

| Source | What it sees | Where it comes from |
| - | - | - |
| The scans | What the engines say: whether you are named and cited, how favourably, and against whom | `marmalade run`, the report, `marmalade changes` |
| Your server logs | What the engines read on your site, and the visits that arrive from AI answers | `marmalade traffic` ([AI on your site](traffic.md)) |
| Your analytics, and your buyers | Visits from AI assistants over the weeks, and people who say they found you through one | GA4 or your analytics tool, and one question on your forms |

## 1. The scans: did the answers move?

Mark the work done when it is live, with its address:

```bash
marmalade action wr_0e7dbfd7 --status shipped --url https://yoursite.com/the-new-page
```

That records a baseline. After the next scan, `marmalade verify` compares the answers to the questions that
action was for against it and says whether they moved. The report shows the same thing in four places:

- **Since the last scan.** Questions gained and lost, your pages cited for the first time, your pages that
  fewer answers cite than last time ("Fading"), and competitor pages cited for the first time ("Rival page").
- **Share of answers over time** and **Favourable mentions over time.** One line per brand, per scan day.
- **Closest misses.** The questions you nearly have. A page that works moves its question off this list.
- **Your pages the engines cite.** A new page earns its place here before it earns a mention.

Read the plus or minus band on the Visibility tile before calling anything a result. A move inside it is the
normal swing between scans, not a change. Two or three scans after the work went live is a fair time to look,
and the questions you did not touch are the control: if they moved the same way, the engines moved, not you.

## 2. Your server logs: did the engines read it?

`marmalade traffic access.log` reads your own logs, for free. Two numbers matter here. **Live fetches** are
requests from the bots that fetch a page because someone just asked an assistant a question (ChatGPT-User,
Claude-User, Perplexity-User and the like): the page was read for a real question. **Visits from AI answers**
are people who clicked a link in an answer, found by the referrer and by the `utm_source=chatgpt.com` that
ChatGPT adds to the links it cites. The report lists where those people landed. A new page that appears in the
live fetches within a week or two is being read; one that never does is not being found. The guide to getting
your logs is [AI on your site](traffic.md).

## 3. Your analytics: an "AI assistants" channel in GA4

GA4 files visits from assistants under Referral, mixed with every other site that links to you. A custom
channel group separates them.

1. In GA4, open **Admin**, then under **Data display** choose **Channel groups**, and create a new channel group
   (a copy of the default one).
2. Add a channel called **AI assistants** with one condition: **Source** matches the regular expression below.
   Move the channel above **Referral**, because the first channel whose condition matches wins.
3. Open **Reports**, then **Acquisition**, then **Traffic acquisition**, and switch the primary dimension to
   your new channel group. The AI assistants row is your weekly number from then on.

```text
chatgpt\.com|claude\.ai|copilot\.microsoft\.com|gemini\.google\.com|perplexity\.ai|chat\.openai\.com|chat\.mistral\.ai|meta\.ai|you\.com
```

Two things the number cannot see. Google AI Overviews and AI Mode send visits as `google / organic`, the same
as a plain search click, so no rule separates them. And a click from the ChatGPT or Perplexity app on a phone
can arrive with no referrer at all, which GA4 files under Direct. So the channel is a floor, not a count,
and it is still the number to watch week on week. Plausible, Fathom, Matomo and the others can filter by the
same list of referrer sources.

## 4. Ask them

Put one question on your sign-up form, your order form or your first email: "How did you find us?", with
"An AI assistant (ChatGPT, Perplexity, Gemini, Copilot or Claude)" as one of the answers. It counts the people
who asked an assistant, got your name and typed it into a browser, which none of the three sources above can see.
On many sites it is the biggest number of the four.

## 5. Put them side by side

One line in a spreadsheet a week is enough: the visibility figure from the report (or the `trend` file that
`marmalade export` writes), AI visits from GA4, live fetches from `marmalade traffic`, and the count from your
form. After four to six weeks you are looking for three things together: named more often on the questions you
wrote for, the new page in "Your pages the engines cite", and more visits and more "an AI assistant" answers.
One of the three on its own is weather. Agents can read the same figures with the `get_changes`,
`verify_actions`, `get_ai_traffic` and `get_overview` tools ([agent.md](agent.md)).
