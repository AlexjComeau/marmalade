# What the paid trackers cost, and what the same tracking costs here

The prices in the second column are what each product listed on its own public pricing page on
**26 November 2026**. They change, so follow the link for today's figure. The last column is what Marmalade
costs for the same amount of tracking: the engine calls, paid to [Treg](https://treg.to), the service that
asks each AI engine, with no fee on top. The Marmalade column was worked out on the same day and uses the
estimates in [engines.md](engines.md). Re-run `marmalade cost` before you quote it.

The Marmalade column leaves out grading. Grading with [Jev](judging.md) is on by default and adds up to
$0.0001 an answer: about $0.13 a month on the first row and $18 on the biggest row (Jam, At scale).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="same-tracking-dark.svg">
    <img src="same-tracking-light.svg" width="1100" alt="The same tracking, a month: Jam Starting out $144 against about $4.80 on Marmalade; Peec AI Starter $95 against about $7.40; OtterlyAI Standard 189 euros against about $26. Prices read 26 November 2026.">
  </picture>
</p>

| Product and plan | Listed price | What the plan tracks | Marmalade, same tracking |
| - | - | - | - |
| [Jam](https://www.spreadjam.com/pricing), Starting out | $144 a month | 50 questions, weekly, 6 engines (about 1,300 answers a month) | about $4.80 a month |
| Jam, Growing | $299 a month | 400 questions, every other day, 6 engines (about 36,000 answers) | about $135 a month |
| Jam, At scale | $974 a month | 1,000 questions, daily, 6 engines (about 180,000 answers) | about $675 a month |
| [Peec AI](https://peec.ai/pricing), Starter | $95 a month | 50 questions, daily, 3 engines (4,500 answers) | about $7.40 a month |
| Peec AI, Pro | $245 a month | 150 questions, daily, 3 engines (13,500 answers) | about $22 a month |
| Peec AI, Advanced | $495 a month | 350 questions, daily, 3 engines (31,500 answers) | about $52 a month |
| [OtterlyAI](https://otterly.ai/pricing), Lite | €29 a month | 16 questions, daily, 4 engines (1,920 answers, inside the plan's 2,000 credits) | about $3.50 a month |
| OtterlyAI, Standard | €189 a month | 120 questions, daily, 4 engines (14,400 answers, inside 15,000 credits) | about $26 a month |
| OtterlyAI, Premium | €489 a month | 403 questions, daily, 4 engines (48,360 answers, inside 50,000 credits) | about $89 a month |
| [Profound](https://www.tryprofound.com/pricing) | No price listed: enterprise plans by quote | Custom | - |

## Claude is not in the plans above

Claude is the dearest engine to track. None of the rows above include it, and each product charges
extra for it in its own way.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="claude-cost-dark.svg">
  <img src="claude-cost-light.svg" width="1100" alt="Monthly cost of asking every question every other day on seven engines. 50 questions: Jam $282, Marmalade $66. 200 questions: Jam $591, Marmalade $262. 400 questions: Jam $1,003, Marmalade $525. In each case Marmalade's whole bill is less than Jam's Claude add-on alone.">
</picture>

| Product | How Claude is charged, from its pricing page on 26 November 2026 |
| - | - |
| Jam | An add-on on top of the plan. The price grows with the number of questions and how often they are asked |
| OtterlyAI | Every Claude answer uses 3 credits where the other engines use 1, so a plan's credits go a third as far |
| Peec AI | Claude appears only under the Enterprise plan, which is priced by quote |
| Profound | By quote |

Jam's calculator shows the add-on for any setup. These are five readings, with what the same seven
engines cost through Marmalade:

| Questions and cadence | Jam, six engines | Jam's Claude add-on | Jam with Claude | Marmalade with Claude |
| - | - | - | - | - |
| 50, weekly | $144 | +$30 | $174 | about $19 |
| 50, every other day | $194 | +$88 | $282 | about $66 |
| 200, every other day | $239 | +$352 | $591 | about $262 |
| 400, every other day | $299 | +$704 | $1,003 | about $525 |
| 1,000, daily | $974 | +$3,957 | $4,931 | about $2,625 |

Every other day, the add-on works out to about 12 cents for each Claude answer. Weekly it is about 14
cents, and at 1,000 questions daily about 13 cents. Through Treg a Claude answer is estimated at 6.5 cents, so the Claude part alone is about $14, $49, $195, $390 and $1,950 a
month for those five rows.

In all five rows, Marmalade's whole seven-engine bill is less than Jam's Claude add-on alone.

Claude is the costly engine here too. One Claude answer costs more than the other six engines
together, as [engines.md](engines.md#things-worth-knowing) shows. That is why Marmalade leaves it off
until you add `"claude"` to `engines`.

## Read this before you quote the tables

- **The gap is widest for small and mid-sized setups.** Fifty questions a week costs a few dollars here.
  At 1,000 questions a day the API bill is real money: about $675 a month on six engines.
- **Copilot is most of the six-engine bill.** It costs about 1.5 cents an answer, more than the other
  five engines together. Without it, the Jam Growing row is about $45 a month and the At scale row about $225.
- **OtterlyAI's page showed euros** when it was read for this table. Its own FAQ says prices are in US
  dollars or euros.
- **Peec AI lets you pick three engines.** The figure here uses ChatGPT, Perplexity and Google AI
  Overviews. Another three changes it.
- **The OtterlyAI rows use four engines** (ChatGPT, Gemini, Perplexity, Google AI Overviews), because its
  plans count one credit for each answer and the listed credits cover four engines a day.
- **The Jam rows use the six engines Jam lists:** ChatGPT, Gemini, Perplexity, Google AI Mode, Google AI
  Overviews and Copilot. Its "six engines" prices for 50 and 200 questions every other day are the
  calculator's total less the Claude add-on it showed.
- **Marmalade's figures are estimates.** They multiply the per-answer estimates in
  [engines.md](engines.md) by the number of answers. Your real bill is what Treg charges on the day.

## Work out any row yourself

```bash
marmalade cost --questions 50  --per-month 4.3                                    # Jam, Starting out
marmalade cost --questions 400 --per-month 15                                     # Jam, Growing
marmalade cost --questions 50  --engines chatgpt,perplexity,overview --per-month 30          # Peec AI, Starter
marmalade cost --questions 120 --engines chatgpt,gemini,perplexity,overview --per-month 30   # OtterlyAI, Standard
marmalade cost --questions 50  --engines claude --per-month 15                    # the Claude part of 50 questions every other day
marmalade cost --questions 400 --engines chatgpt,gemini,perplexity,aimode,overview,copilot,claude --per-month 15   # 400 questions, seven engines
```

`--per-month` is the number of scans: 4.3 is weekly, 15 is every other day, 30 is daily. The per-answer
costs behind it are in [engines.md](engines.md). `marmalade doctor` prices your own project the same way.

## Feature by feature

From each product's own site, read on 26 November 2026. "Not listed" means the site did not mention it
that day, not that the product cannot do it.

| | Marmalade | Jam | Peec AI | OtterlyAI | Profound |
| - | - | - | - | - | - |
| How it runs | Open source, on your machine | Hosted | Hosted | Hosted | Hosted |
| Where answers live | One SQLite file you own | Their cloud | Their cloud | Their cloud | Their cloud |
| Claude | At cost | Add-on | Enterprise only | 3 credits an answer | Not listed |
| Sources and citations | Yes | Yes | Yes | Yes | Yes |
| Tone and how AI describes you | Yes, every scan | Not listed | Yes | Yes | Yes |
| Graded by a decision model, with probabilities | Yes, [Jev](judging.md), about $0.0001 an answer | Not listed | Not listed | Not listed | Not listed |
| Competitor map, including competitors you do not track | Yes, from the first scan | Not listed | Not listed | Not listed | Not listed |
| Accuracy against your facts | Yes | Not listed | Not listed | Not listed | Yes (FactCheck) |
| Demand for a question or topic | AI search volume | Not listed | Yes | Prompt research | Yes |
| AI bots on your site | From your logs | Not listed | Yes | Yes | Yes |
| Visits from AI answers | From your logs | Not listed | Not listed | Not listed | Yes |
| Ranked action plan | Yes | Yes | Yes | Not listed | Not listed |
| Page briefs | Yes | Not listed | Not listed | Yes | Not listed |
| Writes the page | Your agent, from the brief | Yes, as a pull request | Not listed | Not listed | Yes, staged in your CMS |
| Check a draft | Yes | Not listed | Not listed | Not listed | Not listed |
| MCP server | Yes, plus a Claude Code plugin | Yes | Yes | Yes | Yes |
| Slack | Yes | Not listed | Not listed | Alerts (channel not listed) | Shown in a demo |
| AI shopping | No | Not listed | Yes | Not listed | Yes |
| Team logins | No: a report file, Slack and GitHub | Yes | Yes | Yes | Yes, with SCIM and SOC 2 |

## What their price buys that Marmalade does not do

This is taken from the same pricing pages.

- **A hosted dashboard with logins.** All four are web apps your whole team signs in to. Marmalade writes
  a report file and posts to Slack.
- **Writing done for you.** Jam writes articles and research reports on monthly work credits and opens
  pull requests. Profound sells agents that do marketing work. Marmalade writes a brief (the outline and requirements for one page, see [glossary.md](glossary.md)) and checks your
  draft; your own agent or a person writes the page.
- **Data Marmalade does not have.** Peec AI and Profound track products in AI shopping. Their question
  volumes come from their own data; Marmalade's AI search volume is DataForSEO's estimate through Treg,
  and its AI bot figures come from your own server logs.
- **Integrations and support.** Search Console, Looker Studio, single sign-on, onboarding sessions,
  a named contact.

Their prices pay for a hosted team and dashboard. Marmalade costs the price of the API calls.
