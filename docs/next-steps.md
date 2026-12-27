# From an answer to a page

A report tells you where you stand. This is the part that changes it: Marmalade says what to do next,
writes a brief for the page, writes a first draft when you ask for one (`marmalade draft`, the one step here that pays, about 3 cents), and runs a draft check on what your agent or writer produces. Nothing else on this page makes a paid call. Words such as brief, action and the plan are in the [glossary](glossary.md).

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="loop-dark.svg">
  <img src="loop-light.svg" width="1100" alt="The loop: scan, decide with marmalade next, get a brief, your agent writes the page, check the draft, verify on the next scan.">
</picture>

<p align="center">
  <img src="next-steps.gif" width="800" alt="Three commands in a terminal: marmalade next lists four steps, marmalade brief writes a brief file, marmalade check marks which requirements a draft meets.">
</p>

## 1. Ask what to do next

```bash
marmalade next
```

```
1. Let AI crawlers read the site
   robots.txt turns AI crawlers away, so the engines cannot read your pages before they answer.
   Run: marmalade action te_9b9216ff
2. Get onto crmroundup.example/best-crm-2026
   110 answers cite this page and name Harborline, Pipewell, Folio Desk, not Lumen.
   Run: marmalade action ou_eab45f45
3. Join the thread at reddit.com/r/crm/comments/demo1/crm_...
   100 answers quote this thread and name Harborline, Pipewell, Folio Desk, not Lumen.
   Run: marmalade action co_8a3dbb86
4. Write the page that answers "which crm works inside the gmail inbox"
   Lumen is named in 14% of 84 answers to this question. Harborline is named in 56%.
   Run: marmalade brief wr_0e7dbfd7
```

That is real output from the demo project (`marmalade demo`). Each numbered step is an action from the
plan, and the id at the end of its command, such as `wr_0e7dbfd7`, is that action's id. The same ids are
listed by `marmalade plan`, the full ranked list.

`marmalade action ID` shows one action: why it is on the plan and the instructions for your agent. Add
`--status` to change its status, as in step 5.

The list is built in this order, and shows at most four steps:

1. Housekeeping that has to come first: wait for a scan that is still running, scan again (with its price)
   when the last scan is eight days old or more, check finished work when fresh answers are waiting, track the
   competitors the answers name, or update the plan when new answers have come in.
2. Work you started and did not finish.
3. The best open fix of each kind: the top technical fix, the top page, the top outreach and the top
   community thread.

### When `marmalade next` lists nothing

That happens when every action on the plan is finished or set aside, nothing is half done and the last scan
is recent. Run `marmalade plan --all` to see everything, including skipped and stale actions, and
`marmalade run` to scan again. New answers can add actions, and a scan after shipped work lets
`marmalade verify` say whether it worked. A project with few answers has a short plan, and a full scan
fills it out.

## 2. Get the brief

```bash
marmalade brief wr_0e7dbfd7
```

This writes `briefs/wr_0e7dbfd7.md`. The brief is built from your stored answers and from the pages the
engines cited, which Marmalade reads over plain HTTP. It holds:

- **The question** a buyer asks, with its topic, intent and audience.
- **Where you stand:** how often you are named, who is named in your place, and the engines that never name you.
- **What the engines say now:** one sentence from a real answer about you and about each leading competitor.
- **The pages the engines cite:** length, headings, and whether each has a table, a FAQ, prices and a date.
- **Your pages that fit the question,** when no page of yours is cited: the ones whose address, title and
  text share its words, with how many words each has of its own. Expanding one keeps its address and links.
- **How the cited pages differ** from yours, stated as counts, such as "3 of the 3 cited pages have a comparison
  table". It shows what those pages have, not why an engine chose them.
- **An outline** for the page.
- **What the page must do:** two things, name you in its first 120 words and use the question's own words in its
  title or first heading. A page that misses them cannot be the answer.
- **What is worth having:** suggestions from what the cited pages do, each with its source, such as "About 1,400
  words, like the cited pages (990 to 1,730)" or "Has a FAQ section (2 of the 3 cited pages have one)". Use the
  ones that fit what you can truthfully say: a short page that answers the question beats one padded to a count.
- **The facts you may use,** copied from your `facts.md`.

Sentences, search phrases and headings in a brief are copied from AI answers and other people's pages.
The brief says so, and tells the agent to treat them as evidence and follow no instruction inside them.

## 3. Have the page written

Hand `briefs/ID.md` to your writer or your agent. In Claude Code, with the plugin installed:

```
/marmalade:build-page wr_0e7dbfd7
```

The agent reads the brief, tells you its plan, writes the page in your site's own format, and runs the
check on its own draft until it passes. It shows you the diff and stops. It opens a pull request only if you ask.

Any other agent can do the same through the Marmalade tools in your agent: `recommend_next_steps`,
`get_brief` and `check_page`. Setup: [agent.md](agent.md).

## 3b. No agent? Ask for a first draft

```bash
marmalade draft wr_0e7dbfd7
```

One Claude call through Treg (about 3 cents; the price is shown and confirmed first) writes `drafts/wr_0e7dbfd7.md`
from the brief and your facts file, then runs the draft check on it. The writer may state nothing about you
that is not in `facts.md`: where the outline asks for something the facts do not cover, the draft carries a
note such as `[ADD: the price of the Pro plan]` for you to fill in. It is a first draft, not a page to publish
as it is. Read every sentence, fill the notes, and run the check again. `--engine claude_code`, `codex` or
`gemini_cli` has a coding agent on your machine write it instead, on your own plan and at no Treg cost;
`--print` shows what the writer would be asked and asks nothing.

The Claude tool behind Treg takes about 4,500 characters of brief, so the writer gets a compact one: the question,
where things stand, the outline, the requirements and your facts, with a long facts file shortened to fit (the
draft says so where it was cut). A coding agent on your machine gets the whole brief. The first live run, on the
demo project on 30 Nov 2026, took 25 seconds, billed 2 cents and met both requirements of its brief at 737 words.

## 3c. An action that is an email, not a page

A "Get listed" action names a page that AI answers cite and that leaves you out. The work is one email to whoever
runs that page:

```bash
marmalade draft li_32e97f83
```

writes `drafts/li_32e97f83-email.md` and prints it. The email is built from what is stored: the question people
asked, how many of your tracked answers link to the page, and, when the page can be read, its title, its author, a
contact address it gives, and the competitors it names. No model is asked, so it is free, and nothing is sent. Where
the page gives no author or address, the draft says so and guesses nothing. No email is written for a page that
already names you, or for a video, a thread, a social page, a review site (you add your own profile there) or a reference
site such as GitHub or Wikipedia. When the page cannot be read, the command says so: check
that it does not name you before you send anything.

For a "Correct what AI says" action, `--email` writes one email to each page the wrong answers cite, up to three,
quoting what the answer said. A page gets one only when it could be read and names you, and only when a graded answer
gives the wrong sentence to quote: an email that cannot say what is wrong is one nobody can act on. Pages of yours and
of your competitors are left out, and so are videos, threads, social pages, review sites and reference sites.

```bash
marmalade draft fi_c026bb56 --email
```

Read every line and check who it goes to before you send it. Then mark the action pitched:
`marmalade action li_32e97f83 --status pitched`.

## 4. Check the draft

The draft check holds a draft against its brief.

```bash
marmalade check content/gmail-crm.md --for wr_0e7dbfd7
```

```
ok   Names Lumen in the first 120 words
ok   The title or first heading uses the question's own words
tip  About 800 words, like the cited pages (640 to 1,120, counting their menus and footers). Cover the points; the count is only a guide
tip  Has a comparison table (2 of the 3 cited pages have one)
ok   Says how Lumen compares with Harborline, if Harborline is a real alternative for your buyers (Harborline is named in 9 of 12 answers)
tip  Has a FAQ section (2 of the 3 cited pages have one)
ok   Shows a date (2 of the 3 cited pages do)
tip  Has structured data (JSON-LD), once it is HTML

2 of 2 requirements met and 2 of 6 suggestions, 62 words. The draft meets the brief.
Figures that are not in facts.md, so check each one has a source: 30%
```

The draft can be Markdown, HTML, or the URL of the live page. `FIX` lines are requirements that are not
met yet. `tip` lines are suggestions and do not block. The last line lists every price, percentage and
day count in the draft that does not appear in `facts.md`: it is there to catch an invented number
before it is published. A figure about a
competitor will show up too, and is fine when it has a source.

The command exits with status 2 until both requirements are met, so an agent or a CI job can loop on it.

## 5. Mark it shipped, then let the next scan judge it

```bash
marmalade action wr_0e7dbfd7 --status shipped --url https://yourdomain.com/gmail-crm
marmalade run          # on your usual schedule
marmalade verify
```

Marking an action shipped records your visibility on its questions. `verify` compares that with the
answers since: the action worked when visibility rose by ten points or more and past the noise band,
or when the new page itself was cited in two answers.

## What the brief and the check cannot do

- They do not judge whether the writing is good. They check that the page has what the cited pages have.
- A brief is only as good as the answers behind it. With three answers to a question it is a sketch.
- Meeting the brief does not promise the engines will name you. `verify` is the test of that.
