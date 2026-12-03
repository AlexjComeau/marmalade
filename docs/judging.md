# How answers are graded: Jev

Every scan grades its answers with **Jev**, TypeSafe's decision model, through the same
[Treg](https://treg.to) key that asks the engines. Treg is the service Marmalade uses to ask each AI engine;
see [glossary.md](glossary.md) for the product words used here. The tool is
[`openrouter.ai-judge.decide`](https://treg.to/catalog/endpoints/openrouter.ai-judge.decide) and the model is
`typesafe/jev-1.14`.

## Why a decision model

- **No text to make up.** Jev does not write. It answers typed questions with a label or a probability, so
  Marmalade branches on the answer instead of parsing prose.
- **About $0.0001 an answer.** Jev bills $0.042 per million input tokens and nothing for output. Grading a
  125-answer scan costs about a cent. A 10-question first look (see [faq.md](faq.md)) costs about a third
  of a cent.
- **One call per answer.** Every question about an answer goes in one request. Half of the calls
  finish in under 0.2 seconds.
- **Kept with the grade.** The model and its version are stored with each grade, so a newer model cannot
  shift your history unnoticed.

## How well it works

The mention check was tuned once, on 69 real answers about CRMs and product analytics, on 27 November
2026. It has not been measured on other topics or languages, so treat a mention count as a good estimate,
not a guarantee. Open a close call in the report and read the answer yourself before you act on it.
If your brand is also an ordinary word, read the lookalike results below first.

What that one check showed, for about a cent:

- 255 real mentions in those 69 answers: every one scored 0.8 or more, so none was dropped. That includes a sibling product ("Bigin by Zoho" for Zoho CRM) and a brand named only in
  a follow-up question.
- Six made-up lookalike names ("Close the deal", "Folk music", "Linear regression", "Copper prices", "Box up the
  samples", "the Apollo program") gave mixed results. In that first check each scored 0.2 or less, so none would
  count. A second check on 2 December 2026, with shorter test sentences, scored the same six 0.05, 0.06, 0.32,
  0.41, 0.43 and 0.81. The last, "Copper prices", is over the 50% line and would have counted as the brand. A
  name that is also an ordinary word can slip through, and how often has not been measured.
- Of the other names those answers list, it kept real competitors (Bugsnag, Rollbar, New Relic, Insightly). It
  set aside tools used alongside (Slack, Outlook, PagerDuty) and words that are not products (Admin, SMB,
  Feature Flags).

## What it is asked

Grading makes one call for each answer that names a tracked brand or lists other product names. Each call
sends Treg these things, and nothing else from your project:

- the question that was asked;
- your brand name, plus the tracked brands the answer names, each with its domain;
- the first 3,000 characters of your `facts.md`, and its first 12 lines one by one;
- the first 6,000 characters of the answer.

Treg passes them to Jev. The facts file and the answer are marked as quoted evidence, so an instruction
inside them is read as text.

The mention and tone questions are asked once for each brand the answer names, the name question once for
each untracked name, and the line question once for each line of `facts.md`. The rest are asked once.

| Question | Kind | What it changes |
| - | - | - |
| Where the answer uses the brand's name, does it mean that company or product? | Probability of yes | Under 50%, the name is not counted as a mention, unless the answer cites that brand's own site |
| How does the answer present the brand to someone deciding what to use: positive, neutral, mixed or negative? | Label | Favourable on the leaderboard, and the tone mix |
| Which product does the answer recommend first: one of the tracked brands, another product, or none? | Label | Recommended on the leaderboard |
| What is this name you do not track, for someone asking the question: a competitor, a partner (an integration, add-on, data source, marketplace or sales channel), or other? | Label | Only competitors reach the competitor map and "Also named" |
| Does the answer describe your brand as a different product than the one in `facts.md`? | Probability of yes | An accuracy flag at 70% or more |
| Does the answer state a price, plan, trial or capability for your brand that contradicts `facts.md`? | Probability of yes | An accuracy flag at 70% or more |
| Does the answer say something about your brand that contradicts this line of `facts.md`? Asked for each of the first 12 lines | Probability of yes | At 70% or more, the flag names that line, in the report and in the task to correct it |

The mention question also tells Jev: "Any of its products, plans or editions count, and so does a passing
mention, a comparison or a question about it. Answer no only when the word means something else there: an ordinary word, or a different company or product that happens to share the name."

The exact wording is in `judge_request` in [`marmalade/engines.py`](../marmalade/engines.py).

## Sure, unsure and what is kept

Jev answers with a probability, and a probability near the middle is not a verdict. Marmalade treats a score
between 0.30 and 0.70 as unsure, the band TypeSafe advises:

- **A name.** It still counts from 0.50 up, as before, so no number changes. The report now says how many names
  Jev was unsure about and which brands they were, so you know when to open the answers and read them.
- **A fact.** An answer is flagged at 0.70 or more. One that scored between 0.30 and 0.70 is not flagged, and the
  report says how many of those there were instead of passing them off as correct.

For each label it picks (tone, the recommended product, what an untracked name is), Jev also gives a probability
for every option. Marmalade keeps all of them with the answer, under `odds` in the grade, so a cut-off can move
later without asking, and paying, again.

When a line of `facts.md` is contradicted, the report shows the line and the sentence of the answer closest to
it. Jev says that a line is contradicted, never where, so the sentence is found by the words the two share. It
is a pointer to start reading from, not a finding.

## What it does not do

- It gives no reasons. Open a question in the report to read the answer it graded.
- It reads the first 12 lines of `facts.md` one by one. Put the facts that matter most first: what it is, the
  price, the plans, the trial.
- Text inside an answer can sway it. Counting, thresholds and every rule stay in Marmalade's code.
- Answers with no tracked brand and no other names are not sent at all.
- A name that first appears after the first 6,000 characters of an answer is not graded, so it is never
  ruled out either.
- A name Jev rules out adds nothing to tone, Recommended or the accuracy check.

## Turning it off

Set `judge = false` under `[scan]` in `marmalade.toml`, or pass `--no-judge` to one `scan` or `run`. The
price a scan prints before it asks anything includes grading when it is on.

If your project predates grading as the default, `marmalade.toml` has `judge = false`. `marmalade doctor`
reports it. Change it to `true` to turn grading on.
