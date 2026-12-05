# Your first ten minutes

This walks from nothing to a first real report. The paid steps come to about 6 cents. Product words such as Treg, first look and the plan are explained where they first appear and in the [glossary](glossary.md).

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="commands-dark.svg">
  <img src="commands-light.svg" width="1100" alt="The five steps and their commands: set up, scan, read, fix, repeat.">
</picture>

## 1. Install and look at a made-up project (free)

```bash
pipx install marmalade-ai
marmalade demo --open
```

Marmalade needs Python 3.12 or newer and installs nothing else. `pipx` puts a Python command-line tool
in its own space ([how to get pipx](https://pipx.pypa.io/stable/installation/)); `pip install` with the
same address inside a virtual environment works too.
On Windows, see [the Windows notes](troubleshooting.md#on-windows).

To try the demo without installing Marmalade, use [uv](https://docs.astral.sh/uv/):
`uvx --from marmalade-ai marmalade demo --open`. Or [open the demo report in your browser](https://alexjcomeau.github.io/marmalade/).

The demo builds a fictional CRM brand with about two months of invented answers and opens its report.
Nothing is fetched and no key is needed. It is the fastest way to see what you will get. The project
lands in a new folder, `marmalade-demo`: `cd marmalade-demo`, then try `marmalade next` or `marmalade plan`.

Then run the site audit on your own site, also free: `marmalade audit yoursite.com` shows whether AI bots can read it.

## 2. Get a key

Marmalade asks ChatGPT, Gemini and the other engines through [Treg](https://treg.to), a service that sells
access to them under one key. Sign in at treg.to and create an API key. Treg charges per call, and there
is no Marmalade account. You paste the key into `marmalade start` in the next step, never into a chat with
an AI. On 26 November 2026 Treg gave a new verified account $1.00 of free credit, which covers this
walk-through. To add more later, use the billing page in your Treg account.

No Treg key, but Claude Code, Codex or Gemini CLI on this machine? `marmalade start yoursite.com --engine claude_code`
(or `codex`, `gemini_cli`) sets up the whole project with that agent instead, on the plan you already have with it:
it drafts your competitors and questions and answers them, with no key and no Treg cost. Run in a terminal with no
key, `start` offers this itself. A coding agent answers from what it knows, not as the ChatGPT or Gemini app does, so
the report keeps its answers apart. An OpenRouter key works too. [Your own key](own-key.md) covers both, and what an
answer asked that way does and does not measure.

## 3. Start your project and take a first look (about 5 cents)

A first look is a small first scan: 10 questions on ChatGPT, Google AI Overviews and Perplexity.

```bash
marmalade start yourdomain.com
```

It goes through these steps and asks before each one that costs money:

1. **Makes a project folder,** `marmalade-yourdomain-com`, inside the folder you are in. If that folder is
   empty, it uses it instead.
2. **Asks for your Treg key** with the typing hidden, and saves it to `.env` in the project folder, which
   git leaves out.
3. **Reads your home page** for the name and description, and asks before it drafts five competitors and about
   25 questions a buyer might ask, in one call (under a cent). It writes two files:
   - `marmalade.toml`: your brand, competitors, engines and questions. Each question is a `[[prompt]]` entry.
   - `facts.md`: what is true about your product, so [Jev](glossary.md), the model that grades each answer, can check answers against it.

   It also writes the settings that let Claude Code, Cursor and VS Code use Marmalade when you open the
   folder, and an `AGENTS.md` for any agent.
4. **Prices a first look** and asks before it runs it. Ten questions on three engines is 30 answers.
5. **Writes the report and opens it,** after two free steps: a site audit that shows whether AI bots can read your
   site, and a first plan.

Say no at any question and nothing is spent. That is also the moment to edit `marmalade.toml`: answer no to
the first look, change the questions, and run `marmalade start yourdomain.com` again. It picks up where it
stopped. The report shows who was named, where you stand and what to do first.

Every other command runs in the project folder, so `cd marmalade-yourdomain-com` first (or put
`-C marmalade-yourdomain-com` before the command).

**Read both files before the first look if you can.** The draft is a starting point. Delete questions
nobody would ask, add the ones you hear from customers, and fix any competitor that is wrong.
`marmalade add-competitor NAME --domain competitor.com` adds a competitor, and
`marmalade add-prompt --from questions.csv` adds every question in a list you already keep, and
`marmalade suggest --from calls.txt` hands sales call notes or support tickets to your agent to pull out more. `marmalade doctor` is the setup check: it looks over the project at any time and prices a full scan.

With 30 answers the plan is short. A question needs at least three answers before it can earn a page
action, so the list fills out after a full scan.

### The same steps by hand

```bash
mkdir my-brand && cd my-brand
echo "TREG_TOKEN=your-treg-key" > .env
marmalade init --site yourdomain.com      # one call, under a cent: competitors and questions
marmalade doctor                          # checks the setup and prices a first look
marmalade scan --sample 10 --engines chatgpt,overview,perplexity   # the first look, about 5 cents
marmalade audit                           # the site audit, free: can AI bots read your site?
marmalade analyse                         # free: reads the answers and writes the plan
marmalade report --open
```

No site yet, or you would rather not spend the cent? `marmalade init --example saas --category "help desk software"`
starts you from a ready list of 20 questions. `marmalade init --example list` shows the kinds of business covered.

Two optional extras. `marmalade volume` (one call, about a cent) shows how often people ask AI tools
about each of your topics and each brand you track, and busier topics move their page actions up the
plan. If you can get your server's access log, `marmalade traffic access.log` adds the AI bots that read
your site and the visits that came from AI answers, for free: [traffic.md](traffic.md).

## 4. Read the report in this order

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="report-guide-dark.png">
  <img src="report-guide-light.png" width="900" alt="The top of a report with numbered markers on the one-sentence summary, visibility, the first three actions, the change list, the trend and the leaderboard.">
</picture>

1. **The sentence at the top.** How often AI named you, and the competitor it named most.
2. **Visibility.** The share of answers that name you. The band next to it is the noise band: treat a move
   smaller than that as no change.
3. **Do these first.** The top three actions from the plan.
4. **Since the last scan.** Each answer you gained or lost, by question and engine.
5. **The trend.** You against your three most-named competitors, one point per scan.
6. **Leaderboard.** You against your competitors on the same questions.

Further down: the **questions**, weakest first (open one to read what each engine said, with the brand
names marked), and **the plan**, ranked actions that each come with instructions you can hand to your own AI agent.

The report is saved as `marmalade-report.html` in the project folder, and `marmalade report --open` opens it again.

## 5. Do the first action

```bash
marmalade next                 # the few things worth doing now, with the command for each
marmalade brief ID             # a page brief: what the engines say, what they cite, an outline
marmalade draft ID             # a first draft of that page from the brief and your facts, about 3 cents
marmalade check draft.md --for ID   # the draft check: does the draft meet the brief?
```

ID is the short code next to each action in `marmalade next` or `marmalade plan`, such as `wr_0e7dbfd7`.
Its first letters are enough when no other action starts with them, so `wr_0e` works too.

The whole loop, with examples: [next-steps.md](next-steps.md).

When the work is live, mark it: `marmalade action ID --status shipped --url https://yourdomain.com/new-page`.
After the next scans, `marmalade verify` tells you whether the answers moved.

## 6. Keep it running

```bash
marmalade run                  # scan, analysis, report, and Slack, Discord or Teams if set up
marmalade schedule             # put that on a timer and see the monthly cost
```

A scan of 50 questions on six engines is about $1.12. Weekly is about $4.80 a month. A new project
caps one scan at $2.00 (`max_cost` in `marmalade.toml`); `marmalade doctor` says when a scan will not fit.
Daily reports in Slack, Discord or Teams: [slack.md](slack.md). Running it on GitHub with no machine of your own: [schedule.md](schedule.md).

At any point, plain `marmalade` in the project folder tells you where things stand and what to run next.
