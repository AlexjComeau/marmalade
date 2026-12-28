# Questions people ask

## Is there a free or open source alternative to paid AI visibility trackers?

Yes. Marmalade is MIT licensed and runs on your own machine. It does the core job of hosted trackers
such as Jam, Profound, Peec AI and OtterlyAI: it asks the AI engines your buyers' questions, records who
gets named and cited, and tells you what to fix. There is no subscription. Start with no key through a
coding agent you already have (Claude Code, Codex or Gemini CLI). To track the apps buyers use, you pay only
for the API calls, through [Treg](https://treg.to), which sells access to them under one key. Words such as
Treg and plan are in the [glossary](glossary.md).

On 26 November 2026 Jam's pricing page listed 50 questions tracked weekly on six engines at $144 a
month. The same tracking costs about $4.80 a month here. Every plan, the method and the caveats are in
[compare.md](compare.md).

## How much does AI visibility tracking cost with Marmalade?

Through a coding agent you already have, nothing beyond your plan with it. Through Treg, for the apps buyers
use, about $4.80 a month for 50 questions on six engines once a week, and about $34 a month for the same
set every day. A first look at 10 questions on three engines is about 5 cents. `marmalade doctor`
prices your own setup, every scan prints its price before it asks anything, and `max_cost` caps what
one scan can spend: no call starts unless its estimate still fits, no single call may cost more than 25 cents, and
a call that costs more than its estimate can push a scan a few cents over the cap, never more ([the exact rule](configuration.md#scan)).

## How do I check if ChatGPT mentions my brand?

```bash
pipx install marmalade-ai
marmalade start yourdomain.com             # asks for your Treg key, from https://treg.to
marmalade scan --sample 10 --engines chatgpt
marmalade report --open
```

Only a Treg key reaches the ChatGPT app's own answers; a coding agent answers from its model, which is a
different measure. Say no when `start` offers its three-engine first look. The ChatGPT scan is about 3 cents: one call to draft your questions and ten ChatGPT answers. The report shows which
questions name you, who is named when you are not, and the pages ChatGPT cited.

With no key at all, ask ChatGPT yourself: `marmalade paste` writes your questions to a file, you paste each
answer back under its question, and `marmalade paste --import FILE` scores them the same way, for nothing.
Ten questions take about ten minutes a week.

## Which AI engines does it track?

ChatGPT, Gemini, Perplexity, Google AI Mode, Google AI Overviews, Copilot and Claude. Each one is asked
the way a buyer would ask it, with web search on. You can add the coding agents on your machine (Claude Code,
Codex, Gemini CLI) and any model on a router of your own, such as OpenRouter.

## Can I use my own OpenRouter key and skip Treg?

Yes, for models asked through their API. Put `OPENROUTER_API_KEY=...` in `.env`, name the models in `engines` as
`api:` and the model's name, and a scan needs no Treg key. Grading works through OpenRouter too. These are API
answers, which differ from what the ChatGPT or Gemini apps show a buyer, so the report lists them apart and the
app engines still go through Treg. [Your own key](own-key.md) has the details.

## Can I self-host it? Where does my data go?

It is self-hosted by design. The answers, your history and your plan live in one SQLite file next to
your config. There is no account with us and no telemetry. This is everything that leaves your machine:

- With a coding agent as the engine: each question, to that agent on your machine, which sends it to its maker
  (Anthropic, OpenAI or Google) on your own account. None of your keys go along.
- With a Treg engine: each question, with the country and language it is asked in, to Treg, which passes them to the engine.
- For grading (on by default with a Treg or OpenRouter key, `judge = false` turns it off): the question, the answer, the brand names and domains, and your facts file, to Treg's judge tool, which runs Jev, the grader that checks each answer against your facts file ([how it works](judging.md)).
- With `marmalade init --site`: your domain and product name, in one Perplexity call through Treg.
- With `marmalade volume`: your topics, brand names and questions, to DataForSEO through Treg.
- Plain web requests to your own site, or any site you name (the site audit, `init --site`), and to the public pages the engines
  cite (`why`, `brief`, and the draft check when you give it a URL).
- The report message, to Slack, Discord or Teams, when you have set a webhook.
- With `marmalade draft`: the page brief and your facts file, to Claude through Treg, or to a coding agent
  on your machine if you choose one.
- With an engine named `api:MODEL`: each question, to the router you set, on your own key. If grading runs
  through OpenRouter, the grading details above go there in place of Treg.

## Can it show which AI bots read my site, and how much traffic AI sends me?

Yes, from your own server logs, for free: `marmalade traffic access.log`. It counts requests from AI
crawlers (GPTBot, ClaudeBot, PerplexityBot and others), the live fetches assistants make when a person
asks them something, the pages they get errors on, and visits that arrive from ChatGPT, Perplexity,
Gemini, Copilot and Claude answers. The logs are read on your machine only. How to get the logs from nginx, Apache, IIS,
Vercel, Cloudflare or Netlify: [traffic.md](traffic.md).

## How are the questions made?

`marmalade start yoursite.com` (or `init --site`) makes one call, under a cent, that reads your site and
drafts five topics with five wordings each. The five wordings are:

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="questions-dark.svg">
    <img src="questions-light.svg" width="1100" alt="marmalade start reads your site in one call, under a cent, and drafts 5 topics with 5 wordings each. One topic, agency crm, opened: a wording that names your niche, a specific case, a 'best' wording, a chat-style wording and a how-to. No question names you or a rival.">
  </picture>
</p>

1. One that names your niche (the platform, ecosystem, place or kind of customer you serve) and asks which
   product to use. A smaller brand gets named here, because a bare category question such as "best crm" is
   won by the biggest brands.
2. A specific case of the same need.
3. A "best" or comparison wording.
4. A longer, chat-style wording.
5. One how-to question, which gets advice with no product in it.

No question names you or a competitor, so every answer is a fair test. The draft is a starting point. Edit
`marmalade.toml`, add your own with `marmalade add-prompt`, import a list with `--from`, or have your own
agent draft them with `marmalade suggest`. One wording can be a coin flip, so read the report per topic.

## How do I know which questions people actually ask AI?

`marmalade volume` makes one call (about a cent) for an estimate of how often people search each of your
topics and each brand name in AI tools. Whole questions rarely have a measurable volume, because people
word them in endless ways; topics do. The report shows the volume next to each topic, and busier topics
move their page actions up the plan.

## Can my AI agent set it up for me?

Yes. Ask it to read `AGENTS.md` in this repo. `marmalade init` writes the settings that let Claude Code,
Cursor and VS Code call Marmalade directly, and an `AGENTS.md` for the project. Every command an agent needs
has `--json` output, and its tools can check the setup, price a scan, add questions and competitors and run
the site audit ([agent.md](agent.md)).
Paid steps always come back to you with their price.

## What do the paid tools do that Marmalade does not?

A hosted dashboard with logins and seats for a team, pages written and published for you, tracking of
products in AI shopping, their own data on how often questions are asked, customer support, and
integrations you click to connect. Marmalade gives your own agent the plan, a brief for each page and a draft check. The
writing and the publishing stay with you. A managed service suits a team that wants that work done for
it; Marmalade suits a team that wants the numbers, the plan and the briefs for the price of the API calls.

## AI answers change every time. Can the numbers be trusted?

Not to the last point. The report shows a noise band next to visibility, and a change smaller than the
band is labelled "within noise". `marmalade scan --repeats 3` asks each question three times
and reports how often the engines agreed with themselves.

## Do I need to write code?

No. It is a handful of commands, and your AI agent can run them for you. With the GitHub Actions
template in `examples/scheduled-scan/` it runs every week with no machine of yours switched on.

## Do I need a Treg key?

No, not to start. A coding agent on your machine (Claude Code, Codex or Gemini CLI) and models on a
[router of your own](own-key.md) need no Treg key, and neither do answers you copy from the apps yourself with
`marmalade paste`. A Treg key is how Marmalade reaches the apps buyers use,
which a coding agent cannot stand in for.

Treg is a catalog of tools behind one key. You sign up and pay at [treg.to](https://treg.to), and there is
no Marmalade account. Marmalade uses nine of its tools: the seven engines, grading with Jev and AI search
volume. That is why there is no scraper to maintain and no seven vendor accounts to open.

## Why is it called Marmalade?

It is the preserve where you can see what is in it. Every answer is stored and readable, the code is
open, and you make it in your own kitchen.

## How do I upgrade or uninstall Marmalade?

```bash
pipx upgrade marmalade-ai
pipx uninstall marmalade-ai
```

Your project folders are not touched by either. Delete a folder to remove its history, or run
`marmalade export` first to keep a CSV copy.

## Does it work on Windows?

Marmalade is plain Python, so it installs on Windows, and every change is tested there on Python 3.12 to 3.15. The `.env` file and scheduling work differently. See [the Windows notes](troubleshooting.md#on-windows).
