# How the numbers are computed

Everything comes from the stored answers in `marmalade.db`. Every score is a count of those answers.
The noise band shows how far a count could move by chance. Product words such as Jev and the plan are
defined in [glossary.md](glossary.md).

## Which answers count

An answer counts toward the scores when the engine returned text and its question names no tracked
brand. A question that names you or a competitor ("is Acme any good", "Acme vs Globex") is still asked and
stored, but it is not a fair test of who gets named, so it is left out for every brand alike.

## The three scores

| Score | Formula |
| - | - |
| Visibility | answers that name the brand / answers that count |
| Citation share | answers that cite a page on the brand's domain / answers that count |
| Average position | mean place of the brand among the tracked brands an answer names, by first mention; only answers that name it |

The report also shows visibility among answers that named any tracked brand. Some answers name
nobody; that second figure leaves them out, and it is always the higher of the two.

The leaderboard adds **share of voice**: answers that name the brand / the same count added up over every
tracked brand. Visibility is a share of answers and share of voice is a share of mentions, so across the
brands you track it adds up to 100%.

## Recommended and Favourable

Every scan grades its answers with [Jev](judging.md), unless `judge = false` or `--no-judge`. Jev grades
each answer that names a tracked brand or lists other product names, once. It records a tone for each
brand the answer names and which one the answer recommends first.

The same pass checks that each name really means that brand. A name Jev gives under a 50% chance (a common
word, or another company with the same name) is not counted for that brand, unless the answer cites that
brand's site. It also adds nothing to tone, Recommended or the accuracy check.

| Score | Formula |
| - | - |
| Recommended | graded answers that put the brand first / graded answers |
| Favourable | graded mentions of the brand with a favourable tone / graded mentions of the brand |

When you have a facts file, the same pass also checks what the answer says about you against it.

## Noise, and asking more than once

The same question gets a different answer from one run to the next. Next to visibility the report
shows a band, such as plus or minus 9 points. It is the 95% interval for a share measured over that many
answers (a Wilson interval, read from the share to its farther edge). So 0% still carries a band: no answer
naming you in 12 is not proof that none would, and over 12 answers the band is plus or minus 24 points. When two periods or two scans are compared, a change smaller than their combined band is
labelled "within noise". Read it as no change.

Answers to the same question agree with each other more than answers to different questions do. So when
a share is spread unevenly across its questions (some always name you, some never do), 120 answers to 10
questions are worth fewer than 120 separate draws, and the band shown next to visibility uses that smaller
count. It is never narrower than the plain band, and never wider than one with an answer per question. More
questions narrow it more than asking the same ones again. A change between two periods, or between you and
a rival, is measured on the same questions on both sides, so it is judged against the plain band of each.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="noise-dark.svg">
    <img src="noise-light.svg" width="1100" alt="Visibility of 43% over 118 answers has a band of plus or minus 9 points, 34% to 52%. Against the next scan, a move to 47% is within noise and a move to 58% is real. The band narrows with more answers: plus or minus 19 at 25, 9 at 118 and 6 at 300.">
  </picture>
</p>

To read a number, take the live report: visibility of 43% (plus or minus 9) over 118 counted answers.
That means 43 of every 100 counted answers named PostHog, give or take the 9-point band. Ask the same
questions again and the figure would probably land between 34% and 52%. A move from 43% to 47% sits
inside that band, so it is not a real change. The band narrows as answers grow: over about 50 answers it
is about plus or minus 14 points.

`marmalade scan --repeats 3` (or `repeats = 3` under `[scan]`) asks each question three times. The
report then says how often an engine gave the same verdict on you each time. Repeats cost three times
as much; they are worth it for a small set of questions you are about to act on.

## Naming a brand

A brand is named when its name or one of its `aliases` appears as a whole word.

Matching goes by the name's length and capitals:

- Names of three letters or fewer match exactly.
- Names in capitals, such as IBM, match exactly.
- A one-word name such as Linear matches as Linear or LINEAR, but not in lower case, so the product is not
  confused with a "linear" process.
- Any other name ignores case.

If the answer is about a namesake listed under `namesake` (a different product with the same name as
yours), it is not counted for you.


In your questions, names are matched in any case, because people type questions in lower case. A
  question that mentions "linear" is treated as naming Linear and is left out of the scores.

## The niche split

The report splits visibility between the questions that name your `niche` and the rest. When `niche` is
empty, a capitalised word that appears in 40% or more of your questions stands in, and the report says so.

## Sources

Each cited URL is cleaned of tracking parameters and put in one group: your site, competitor sites, review
sites, community (Reddit, Hacker News, forums), video, reference and code, docs, or other sites.

## Since the last scan

"Gained" is a question and engine pair that named you in the newest scan and not in the one before.
"Lost" is the reverse. Pairs asked in only one of the two scans are ignored, and the two visibility
figures are counted over the pairs both scans asked, so a partial scan cannot look like a fall. With
repeats, a pair counts as naming you when at least half of its answers did.

"Fading" is a page of yours that half as many answers cite as in the previous scan, or fewer, over the pairs both
scans asked; it needs two citing answers in the previous scan to count. "Rival page" is a competitor's page cited for
the first time. "New source" is any other third-party page cited for the first time, by two or more answers.

## Favourable mentions over time

For each scan day, the share of a brand's graded mentions that Jev called favourable, for you and your three
most-named competitors. A day with no graded mention of a brand has no point, so its line breaks there instead of
dropping to zero.

## Closest misses

A question is a closest miss when the engines cite your site in some of its answers but none names you, or when a
competitor wins it by at most 25 points of visibility over you. Cited-but-not-named questions come first, then the
smallest gap. The report lists ten and `get_overview` carries twenty.

## Where each engine gets its answers, and the pages they lean on

An engine's citations are counted by kind of site the same way as the "What the engines cite" table: one count
per site per answer. For the most-cited third-party pages, the answers citing each one are counted by the tracked
brands they name, which is the grid under "Pages the engines lean on, and who they name".

## Alerts

- A question lost on three or more engines since the last scan.
- Visibility down between the last two scans by more than five points and by more than their combined noise.
- Favourable mentions down by more than ten points against the period before, and by more than the combined noise
  of the two shares, with at least five graded mentions on each side.
- An answer in the latest scan that contradicts `facts.md` (from grading, on by default).
- An engine that failed on half or more of its questions. Google showing no AI answer does not count.

## What earns a place on the plan

The plan is what `marmalade analyse` stores: every piece of work the answers point to, in order. Each item
is an action, such as `wr_0e7dbfd7`.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="plan-dark.svg">
    <img src="plan-light.svg" width="1100" alt="Five things the answers can show each lead to a kind of action (write a page, fix a page, site setup, get listed, join a thread). The plan ranks them by the share of answers they touch, with AI bots that are turned away first.">
  </picture>
</p>

| Kind | Rule |
| - | - |
| Write a page | A scored question with at least three answers, where you are named in 34% or fewer and a competitor is named. Also an open question: the same, but no competitor is named at all, tracked or not, so nobody wins it yet (weighted 1.25 times) |
| Fix a page | An answer cites a page on your site and does not name you; an answer contradicts `facts.md`; a page of yours that answers cite returns 404 or 410, says noindex, or names another page as its canonical, found by `marmalade audit`; or a review or reference page (G2, GitHub and the like) that at least three answers naming you cite, and no more answers that leave you out, to check against `facts.md` (otherwise it is a page to get listed on) |
| Site setup | Each site check that failed in the latest `marmalade audit` |
| Get listed | A third-party page cited by at least two answers that name competitors and leave you out |
| Join a thread | A forum or Reddit thread cited by an answer that names competitors and leaves you out |

Actions are ranked by the share of scored answers they touch, weighted by kind. Two site checks can stop
AI bots reading you at all: `robots.txt` blocking them, and a page that is empty until JavaScript runs.
Those two are scored to sit at the top.

## Verifying finished work

`marmalade action ID --status shipped --url ...` saves a baseline: your visibility on that action's
questions over the previous 30 days. Once six new answers exist, `marmalade verify` compares them with
it. An action worked when visibility rose by ten points or more and by more than the plain band of the
two shares, or when the new page was cited in two answers. A rise that is still inside the band, or a
page cited once, stays waiting until more answers arrive. Site setup actions have no questions, so this check skips them.
