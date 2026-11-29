# Who AI names

Three leaderboards from real AI answers, made with Marmalade on 26 November 2026. Each one is a scan of
questions a buyer might ask, on ChatGPT, Gemini, Perplexity, Google AI Mode and Google AI Overviews, in
US English. They show what Marmalade measures, and they are free to use in a post. None of these companies
asked for them or checked them.

<img src="product-analytics.png" width="800" alt="Who AI names when product teams ask: PostHog 43%, Amplitude 29%, Sentry 24%, Mixpanel 20%, LaunchDarkly 19%, Statsig 19% of 118 answers.">

<img src="crm.png" width="800" alt="Who AI names when teams shop for a CRM: HubSpot 83%, Pipedrive 79%, Zoho CRM 73%, Salesforce 56%, Less Annoying CRM 31%, Freshsales 29% of 48 answers.">

<img src="email-marketing.png" width="800" alt="Who AI names when teams pick an email tool: MailerLite 72%, Brevo 64%, Mailchimp 58%, ActiveCampaign 56%, HubSpot 44%, Klaviyo 36% of 50 answers.">

## How they were made

| | Product analytics | CRM | Email marketing |
| - | - | - | - |
| Questions | 25, drafted by `marmalade init --site posthog.com` | 10 of the 20 that `marmalade init --example saas --category "CRM"` writes, picked at random by `scan --sample 10` | 10 of the 20 for "email marketing tool", picked the same way |
| Answers that came back | 118 of 125 | 48 of 50 | 50 of 50 |
| Brands tracked | PostHog and 16 competitors | HubSpot and 8 competitors | Mailchimp and 7 competitors |
| Cost through Treg | $0.20, with grading and AI search volume ([the full report](../live-report/)) | $0.08, with grading | $0.08, with grading |

- A brand counts as named when an answer says its name or one of its aliases (other spellings of the name).
  Each bar is the share of the answers that came back.
- The competitors are the products a buyer would compare, plus the ones `marmalade discover` found after the
  scan. `marmalade discover` lists every name that appears in three or more answers on two or more engines.
  Tools named only as integrations, such as Outlook and Shopify, were left out.
- Treg is the service that asks each AI engine, and grading is done by the Jev model. Both are defined in
  [glossary.md](../../docs/glossary.md).
- The numbers are the leaderboard in `marmalade report` for each project. The images are drawn from the
  same database by `marmalade card --no-highlight`.

## Read them with care

- **One scan, one day.** The same question can get a different answer tomorrow. Over about 50 answers a
  share is good to about 14 points either way, and over 118 to about 9. Bars closer than that are a tie.
- **The questions decide the result.** The product-analytics questions were drafted from PostHog's own
  site, so they lean towards what PostHog does: replay, feature flags, experiments and errors. The CRM and
  email questions come from a starter pack that names no brand.
- **Named is not the same as recommended.** An answer that names a brand to warn against it still counts.
  The full report grades the tone of every mention and says who each answer puts first.

To make your own, set up a project with `marmalade init` and run `marmalade scan`. Then `marmalade card`
writes the card, with your brand in orange; open `marmalade-card.html` and press Download PNG.
`--no-highlight` draws every bar in orange, as these do.
