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

Measured on 3 December 2026 with the report card ([evals/README.md](../evals/README.md)): 208 labelled answers
holding 515 tracked names, graded live by Jev 1.14 for about 3 cents. It measures the whole chain a scan uses:
the name match, then Jev, then the cut-off.

The cases are hard on purpose. 42 are real stored answers. The rest were written to mislead: 109 of the names
are traps, such as a brand name used as an ordinary word at the start of a sentence, another company with the
same name, or a name inside a heading. Real answers hold far fewer traps than this, so read the table as a
stress test, not as the accuracy of an ordinary scan.

| Cut-off | Counted right | Counted wrong | Missed | Precision | Recall |
| - | - | - | - | - | - |
| no grader | 404 | 109 | 0 | 79% | 100% |
| 0.30 | 404 | 54 | 0 | 88% | 100% |
| 0.50 | 404 | 33 | 0 | 92% | 100% |
| 0.60 | 404 | 27 | 0 | 94% | 100% |
| 0.70 (now) | 403 | 24 | 1 | 94% | 100% |
| 0.80 | 400 | 21 | 4 | 95% | 99% |
| 0.90 | 397 | 9 | 7 | 98% | 98% |

Precision is the share of counted names that were really meant. Recall is the share of real mentions that were
counted.

- **Without the grader**, the name match alone would count every trap: 79% of counted names right.
- **At 0.70**, where the cut-off sits from 0.9.0, 94% are right and 1 of 404 meant names is missed. The
  earlier cut-off of 0.50 let 33 traps through where 0.70 lets 24.
- **Real mentions score high.** The 139 mentions in the real stored answers all scored 0.95 or more. In 120
  scores stored by real scans the lowest was 0.78, and in an earlier check of 255 real mentions it was 0.8. The
  one meant name under 0.70 is in a case written for the test, at 0.68.
- **Jev can be confidently wrong.** 21 traps scored 0.80 or more, and 9 scored 0.90 or more. They look like
  "Square one", "Bear with the learning curve" or "an Apollo-programme budget", in an answer about payroll, note
  apps or sales data. If your brand is also an ordinary word, some answers that only use the word will be
  counted, and no cut-off fixes that without losing real mentions. Open the answers and read them.
- **A low score can be trusted.** No name that scored under 0.60 was really meant.

| Score | Names | Really meant |
| - | - | - |
| 0.0 to 0.6 | 82 | 0 |
| 0.6 to 0.8 | 10 | 4 |
| 0.8 to 1.0 | 421 | 400 (95%) |

By kind of case, at 0.70:

| Kind of case | Precision | Recall |
| - | - | - |
| A plain answer | 100% | 100% |
| A brand named in order to warn against it | 96% | 100% |
| An answer that contradicts a fact | 97% | 99% |
| Another language (es, de, fr, pt, ja, zh) | 88% | 100% |
| A name that is also an ordinary word | 87% | 100% |
| A long answer | 85% | 100% |
| A tool used alongside, not instead | 84% | 100% |
| Another company or thing with the same name | 87% | 100% |

**Which fact is wrong.** The cases hold 149 lines of facts, 25 of them contradicted by the answer, some by a
little ("$15 a user" against "$12 per user"). The question about each line flagged all 25 and nothing else, at
every cut-off from 0.20 to 0.90: contradicted lines scored 0.96 or more and the rest 0.17 or less. These answers
were written for the test. Real ones are messier: of 240 scores stored by real scans from the older question
about the whole file, 13% fell in the unsure band.

**Recommended.** Jev's pick matched the label in 193 of 202 answers. In 8 of the rest it named a tracked
brand where the label says the answer recommends none of them. Asked again with the names in the opposite order,
the pick changed in 4 of 202, so the order the names are listed in matters little. Treat Recommended as an
estimate: these labels were the weakest part of the set (see below).

What this does not show:

- The cases and their labels were written by an AI model. Then a second model, which saw neither the labels nor
  Jev's scores, judged every case where a label and Jev disagreed, and 20 where they agreed. On names it agreed
  with the label in 44 of 47 cases: one label was wrong and was changed, and the two it found unclear were read
  again and kept or removed. On Recommended it sided with Jev in 21 of 31 disagreements: 18 labels it was sure of
  were changed, and 4 it was unsure of were taken out of the count. That correction moves Recommended from 175 of
  206 to 193 of 202, so read that number with care. No person has reviewed the labels.
- Six languages are covered by a few cases each.
- It is one version of Jev. The run is repeated when the version changes.

To score the public sample yourself, for free: `python3 scripts/eval.py score evals/sample.jsonl`.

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
| Where the answer uses the brand's name, does it mean that company or product? | Probability of yes | Under 70%, the name is not counted as a mention, unless the answer cites that brand's own site |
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

- **A name.** It counts from 0.70 up. At 0.30 or under it is a namesake: an ordinary word, or another company.
  Between the two Jev was unsure: the name is not counted, and the report says how many there were and for which
  brands, so you know when to open the answers and read them. Until 0.9.0 a name counted from 0.50 up; the
  report card below is why that moved.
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
