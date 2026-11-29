# A real report: PostHog

This is Marmalade run once on a real brand, so you can see what you get before you spend anything.
PostHog is a platform for product analytics, session replay, feature flags, experiments and error tracking.
PostHog is open source too. It has no link to this project, and nobody there asked for or checked this report.
Product words such as Treg and Jev are defined in [glossary.md](../../docs/glossary.md).

- **When:** 26 November 2026, one scan, graded by Jev 1.13. Marmalade now uses 1.14.
- **What was asked:** the 25 questions in [marmalade.toml](marmalade.toml), drafted by
  `marmalade init --site posthog.com` and left as they came, on ChatGPT, Gemini, Perplexity, Google AI Mode and Google AI Overviews.
- **What it cost:** $0.20 in API calls through Treg, the service that asks each AI engine. That covers 118
  of the 125 answers asked, the grading of every answer that named a tracked brand, and the AI search volume
  of every topic and brand name. The report's footer says $0.18 because it counts only the answers and their
  grading. The other $0.02 is AI search volume.
- **What it found:** PostHog was named in 43% of the answers.
  The most-named brands were PostHog (43%), Amplitude (29%), Sentry (24%).

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="report-dark.png">
  <img src="report-light.png" width="900" alt="The top of the report for PostHog: visibility, the trend, the leaderboard and how the engines describe it.">
</picture>

The full report is [marmalade-report.html](marmalade-report.html). [Open it in your browser](https://alexjcomeau.github.io/marmalade/posthog/)
to read every answer, the sources and the plan. Below is the shorter Markdown version that
`marmalade report --md` writes.

---

118 answers to 25 questions on 5 engines, on 26 November 2026.

AI named PostHog in 43% of 118 answers, 1st of the 17 brands you track. No competitor you track was named more often.

Every question was asked as a buyer in the US, in English.

| Visibility | Citation share | Average position |
| - | - | - |
| 43% (plus or minus 9 points) | 14% | 2.6 |

## Leaderboard

| # | Brand | Visibility | Share of voice | Citation share | Avg position |
| - | - | - | - | - | - |
| 1 | PostHog (you) | 43% | 14% | 14% | 2.6 |
| 2 | Amplitude | 29% | 10% | 14% | 2.6 |
| 3 | Sentry | 24% | 8% | 11% | 2.0 |
| 4 | Mixpanel | 20% | 7% | 7% | 2.1 |
| 5 | LaunchDarkly | 19% | 6% | 8% | 1.7 |
| 6 | Statsig | 19% | 6% | 10% | 2.3 |
| 7 | Datadog | 19% | 6% | 11% | 3.2 |
| 8 | FullStory | 19% | 6% | 8% | 3.0 |
| 9 | Hotjar | 17% | 6% | 2% | 3.2 |
| 10 | Microsoft Clarity | 16% | 5% | 6% | 3.5 |
| 11 | GrowthBook | 15% | 5% | 7% | 3.7 |
| 12 | Unleash | 15% | 5% | 5% | 2.6 |
| 13 | Flagsmith | 14% | 5% | 7% | 3.6 |
| 14 | LogRocket | 12% | 4% | 3% | 3.1 |
| 15 | Optimizely | 10% | 3% | 3% | 2.8 |
| 16 | Pendo | 5% | 2% | 3% | 5.0 |
| 17 | Heap | 3% | 1% | 1% | 4.0 |

Share of voice is each brand's part of all the times a tracked brand is named, so the column adds up to 100%.

## How the engines describe PostHog

> PostHog: Bundles percentage-based feature flags alongside product analytics and session replay in a single platform.
>
> Gemini

> PostHog – Combines feature flags, analytics, and experimentation.
>
> ChatGPT

> PostHog Great open-source or freemium alternative that combines funnels with session replays.
>
> Google AI Mode

> PostHog: Bundles feature flags alongside product analytics, session replay, and A/B testing.
>
> Google AI Overviews

> PostHog is the best default for most startups: it combines product analytics with session replay, feature flags, and other tools, and its pricing is usage-based with 1 million analytics events free each month—so you can start without a large commitment.
>
> Perplexity


## By engine

| Engine | Visibility | Citation share | Answers |
| - | - | - | - |
| Gemini | 60% | 0% | 25 |
| ChatGPT | 56% | 32% | 25 |
| Google AI Mode | 43% | 5% | 21 |
| Google AI Overviews | 36% | 14% | 22 |
| Perplexity | 20% | 16% | 25 |

## Competitor map

| Brand | error tracking | feature flags | product analytics | product experiments | session replay | All topics |
| - | - | - | - | - | - | - |
| PostHog (you) | 9% | 43% | 64% | 39% | 56% | 43% |
| Amplitude | 0% | 4% | 80% | 26% | 28% | 29% |
| Sentry | 86% | 0% | 0% | 0% | 36% | 24% |
| Mixpanel | 0% | 0% | 76% | 4% | 16% | 20% |
| LaunchDarkly | 5% | 78% | 4% | 13% | 0% | 19% |
| Statsig | 0% | 35% | 4% | 57% | 4% | 19% |
| Datadog | 64% | 9% | 0% | 4% | 20% | 19% |
| FullStory | 0% | 0% | 12% | 0% | 76% | 19% |
| Hotjar | 0% | 0% | 40% | 0% | 40% | 17% |
| Bugsnag (not tracked) | 50% | 0% | 0% | 0% | 0% | 9% |
| Rollbar (not tracked) | 50% | 0% | 0% | 0% | 0% | 9% |
| OpenReplay (not tracked) | 0% | 0% | 0% | 0% | 32% | 7% |
| VWO (not tracked) | 0% | 0% | 0% | 26% | 0% | 5% |
| Azure App Configuration (not tracked) | 0% | 17% | 0% | 0% | 0% | 3% |

Also named, not tracked yet: Bugsnag (11 answers), Rollbar (11 answers), OpenReplay (8 answers), VWO (6 answers), Azure App Configuration (4 answers), Grafana Cloud (3 answers).

## Weakest questions

| Question | Visibility | Who AI named |
| - | - | - |
| how do i monitor exceptions across multiple applications | 0% | Sentry 100%, Datadog 80% (also named: Grafana Cloud, Bugsnag, Rollbar) |
| how do we run reliable experiments for a new feature | 0% | nobody |
| which error tracking platform works for frontend and backend | 0% | Sentry 100%, Datadog 80%, LogRocket 20% (also named: Rollbar, Bugsnag, Grafana Cloud) |
| which tool shows why users struggle with our website | 0% | Microsoft Clarity 100%, FullStory 80%, Hotjar 80% |
| how can we catch errors before users report them | 0% | Datadog 50%, Sentry 50%, LaunchDarkly 25% (also named: Bugsnag) |
| what experimentation platform helps improve conversion rates | 0% | Optimizely 75%, Statsig 50%, Amplitude 25% (also named: VWO) |
| what tool groups application errors by root cause | 0% | Datadog 75%, Sentry 75% |
| how can we release features to a small user group | 20% | Flagsmith 40%, LaunchDarkly 40%, Unleash 40% |
| how can we test two versions of a product feature | 20% | LaunchDarkly 40%, Optimizely 40%, Statsig 40% |
| how do we find frustrating moments in user sessions | 20% | FullStory 60%, Hotjar 60%, Amplitude 40% |

## The plan

1. **Write the page that answers "which tool shows why users struggle with our website"** (Write a page, open). PostHog is named in 0% of 5 answers to this question. Microsoft Clarity is named in 100%. People ask AI tools about "session replay" about 68 times a month.
2. **Write the page that answers "which error tracking platform works for frontend and backend"** (Write a page, open). PostHog is named in 0% of 5 answers to this question. Sentry is named in 100%. People ask AI tools about "error tracking" about 41 times a month.
3. **Write the page that answers "how do i monitor exceptions across multiple applications"** (Write a page, open). PostHog is named in 0% of 5 answers to this question. Sentry is named in 100%. People ask AI tools about "error tracking" about 41 times a month.
4. **Write the page that answers "what experimentation platform helps improve conversion rates"** (Write a page, open). PostHog is named in 0% of 4 answers to this question. Optimizely is named in 75%. People ask AI tools about "product experiments" about 380 times a month.
5. **Write the page that answers "what tool groups application errors by root cause"** (Write a page, open). PostHog is named in 0% of 4 answers to this question. Sentry is named in 75%. People ask AI tools about "error tracking" about 41 times a month.
6. **Write the page that answers "how can we release features to a small user group"** (Write a page, open). PostHog is named in 20% of 5 answers to this question. LaunchDarkly is named in 40%. People ask AI tools about "feature flags" about 664 times a month.
7. **Write the page that answers "how do we find frustrating moments in user sessions"** (Write a page, open). PostHog is named in 20% of 5 answers to this question. Hotjar is named in 60%. People ask AI tools about "session replay" about 68 times a month.
8. **Write the page that answers "how can we test two versions of a product feature"** (Write a page, open). PostHog is named in 20% of 5 answers to this question. Optimizely is named in 40%. People ask AI tools about "product experiments" about 380 times a month.
9. **Write the page that answers "how do we turn features off without deploying code"** (Write a page, open). PostHog is named in 25% of 4 answers to this question. LaunchDarkly is named in 75%. People ask AI tools about "feature flags" about 664 times a month.
10. **Write the page that answers "how can we catch errors before users report them"** (Write a page, open). PostHog is named in 0% of 4 answers to this question. Sentry is named in 50%. People ask AI tools about "error tracking" about 41 times a month.

Every question goes to the engines through [Treg](https://treg.to). Answers are graded by Jev 1.13. This period cost $0.18 in calls. Made with Marmalade.

