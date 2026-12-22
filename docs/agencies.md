# Agency Mode

Agency Mode turns one folder into an agency's AI search practice: every client's tracking, a one-page snapshot
for each prospect, reports under your own brand, and HQ, one page that tells you on Monday which clients need
you and why. It runs on your machine, and the client data stays there.

```bash
pipx install marmalade-ai
marmalade agency demo --open        # a made-up agency with 8 clients: HQ, branded reports and a pitch, free
```

## Set up the agency

The quickest way: paste this into Claude Code, Codex, Cursor or any coding agent.

```text
Set up Marmalade Agency Mode for my agency from github.com/AlexjComeau/marmalade
```

The agent installs Marmalade, shows you the demo agency, asks your agency's name, contact, colour, logo and first
clients, tells you the price of drafting them (nothing on the coding agent you are signed in to, or under a cent a
client through Treg), and after your yes drafts them and opens HQ. Once you have read each client's drafted
questions, it runs the first scan after another yes to its price. No account, no card.

Or do the same yourself, in a new folder:

```bash
mkdir bright-agency && cd bright-agency
marmalade agency setup "Bright Agency"
```

It asks the same questions and nothing is spent without your yes. `marmalade agency init "Bright Agency"` writes the
workspace alone. Either way you get:

```
agency.toml     your agency, its brand, its spend caps and its clients
AGENTS.md       the routine and the money rules for the agent that works here
.mcp.json       the agent settings: Claude Code, Cursor and VS Code start Marmalade's tools here
clients/        one ordinary Marmalade project per client
pitches/        one snapshot per prospect
```

Put your brand in `agency.toml`. It goes on every client report and snapshot:

```toml
[agency]
name = "Bright Agency"
logo = "logo.png"             # PNG, JPG, SVG or WebP in this folder, under 512 KB
colour = "#d9480f"
contact = "hello@bright.example"
whitelabel = false            # true drops the small "Made with Marmalade" line

[budget]
monthly_cap = 100.00          # dollars a month across every client
per_client_cap = 10.00        # dollars a month for any one client
```

## Add clients

```bash
marmalade agency add acme.com --owner maya --retainer 4000 --renews 2027-03-01
marmalade agency add clients.csv    # columns: domain, name, owner, retainer, renews
```

Each client gets its own folder under `clients/` with its competitors and about 25 questions drafted from its home
page. Drafting goes through your Treg key (under a cent a client), or through a coding agent you already have with
`--engine claude_code` (or `codex`, `gemini_cli`) at no Treg cost. With neither, each client is set up from its home
page with one placeholder question to replace. Read each client's `marmalade.toml` before the first scan: you know
their buyers better than a draft does.

Retainers and renewal dates are only for HQ's economics and renewal flags. They never leave the machine.

## Win a client: the snapshot

```bash
marmalade agency pitch prospect.com
marmalade agency pitch prospect.com --vs their-rival.com --open
```

One page for the sales call: how often AI names the prospect, which competitors it names instead, the questions
asked and who won each, whether AI bots can read their site, and the three pieces of work that would change it,
under your logo with your contact at the bottom. It asks 10 of the prospect's questions on ChatGPT, Google AI
Overviews and Perplexity: about the price of a first look through Treg, or on your own plan with `--engine`.
Running it again rebuilds the page from the stored answers, free.

## Run every client

```bash
marmalade agency run
```

It lists each active client with what its scan would ask and cost, the total, and the caps, then asks before it
spends. A client past `per_client_cap` for the month, or a scan that would pass `monthly_cap`, is skipped and the
list says why. Paused and churned clients are left alone. When it finishes, each client's report and HQ are
rewritten.

Each client's report carries your logo or name, your colour and your contact, and leaves out the API cost line,
since that is your cost, not theirs. With `whitelabel = true` the "Made with Marmalade" line goes too. The report
prints cleanly to PDF from the browser.

## HQ

```bash
marmalade agency hq --open
marmalade agency hq --json          # the same numbers for your agent
```

HQ is the agency's dashboard for its AI search work. It reads what each client folder already holds, so it costs
nothing, and it works offline, in light and dark, on a phone, and on paper.

- **Key numbers.** Active clients, median visibility with its trend and how many clients moved for real since the
  last scan, retainers a month and the margin after API spend, spend against the monthly cap, and how many clients
  need attention.
- **Visibility over time.** Every active client's visibility on each scan day, with the median across clients on top
  and urgent clients in red.
- **Against the top rival.** Each client's visibility against its top rival's on the same scale. Clients above the
  diagonal are named less often than their rival; the size of each point is the retainer.
- **Needs attention.** Each client that needs you, urgent first, with the rule that put it there, the owner, the next
  action and the command for it. Urgent: a real drop, an alert from the client's report (lost questions, a wrong
  fact, a failing engine), a renewal within 45 days with no rise, or a folder that cannot be read. Watch: no scan in
  14 days, nothing shipped in 30 days with actions open, or the monthly cap spent.
- **Coverage by engine.** Every client against every engine, shaded by the share of answers that name them, with
  the median for each engine, so a client who is invisible on one engine stands out.
- **Renewals and budget.** Renewals in the next 90 days on one timeline, red when HQ flags them; spend per client
  against its cap.
- **Portfolio.** Every client with visibility and its noise band, a trend line, the move since the last scan (grey
  when it is within the normal swing), the top rival, work shipped and open, and the next action. Sort by any
  column, or show only the clients that need you, or one owner's.
- **Team, pipeline and economics.** Each owner's clients and work, every prospect snapshot, and retainer, API spend
  and margin per client.

## Work board

```bash
marmalade agency board
marmalade agency board --json
```

Every active client's plan on one board, also at the bottom of HQ: each client's three most valuable open actions,
what is being done, what waits on outreach or on the answers to move, and what worked or made no change in the last
30 days. Each card names the client, the owner from `agency.toml` and a rough effort in hours; each column says
what moves its cards on, with the exact command. Under it, each owner's load in rough hours. Free.

## Monthly reports

```bash
marmalade agency monthly                  # last month, for every client with answers
marmalade agency monthly --month 2026-11 --pdf
```

One report per client on two printable pages, under your logo and colour. Page one is for the person who pays: the
month's numbers against the month before, a short written summary, the work that shipped and what it changed, and
what comes next. Page two is for the person who acts: where each engine names the client, question by question, and
the leaderboard. The files go to `monthly/YYYY-MM/` in the workspace. `--pdf` prints each one with the Chrome, Edge,
Chromium or Brave on the machine. Free.

## A page per client

```bash
marmalade agency portal --url https://portal.youragency.com
marmalade agency portal --rotate kestrelpayroll-example
```

A folder, `portal/`, with a page for each active client: this month's numbers, what the work changed, where AI
names them, the latest report and every monthly report. Put the folder on any static host (GitHub Pages, Netlify,
Cloudflare Pages, your own server) and send each client their link. Each link carries a long random key, so it is
unlisted and unguessable, not secret: treat it like a shared document link. The keys stay in `portal-keys.json`,
outside the folder you publish, so links do not change from run to run; `--rotate` gives a client a new one.
`agency run` refreshes the portal once it exists. Marmalade uploads nothing.

## Find prospects

```bash
marmalade agency prospects "dentist" --city Austin
marmalade agency prospects "payroll software" --check targets.csv
marmalade agency prospects "personal injury lawyer" --city Austin --pack services
marmalade agency prospects "roofer" --city Austin --questions-file my-questions.txt
```

Who AI recommends in a category, and who it leaves out. It asks a starter pack's questions (the local pack with
`--city`), ranks every business the answers name, and lists everyone named less than the few at the top: businesses
in the running and losing, the easiest pitch there is. Directories and review sites are listed apart. With
`--check`, a CSV of the businesses you want to approach (name and domain), each is measured, and those AI never names
come first. It writes `leads.html` and `leads.csv` under `prospects/`, each lead with the command for its snapshot.
It prints its price first and spends nothing without `--yes`; run again, it rebuilds from what is stored, free.

The `services` pack asks what a client asks before hiring a firm: a lawyer, accountant, dentist or adviser. With
`--questions-file`, it asks your own questions instead, one per line; `{category}` and `{city}` are filled in, and
lines starting with `#` are skipped. Names are read from the answers by rule: places, labels, directories,
associations and agencies are left out, and spellings of one firm are merged. If a row is still not a business, add
its name to `ignore.txt` in that prospects folder, one per line, and run again; the list rebuilds free.

## The pitch deck

```bash
marmalade agency deck prospect.com --price "$1,500 a month" --pdf
```

A pitched prospect as six 16:9 slides for the call and the follow-up email: who AI recommends, the answers a buyer
reads, where the prospect is missing, three fixes, and the next step with your price (without `--price`, your
contact). Arrow keys move between slides; printing gives one slide a page. Free: it reads the snapshot's answers.

## Something to post

In a client's folder, `marmalade card --wins` makes a card for each question an engine named the client on
at the latest scan and not the one before, with the sentence that names them (answers vary, so a card is one answer,
not a trend), and `marmalade card --animate` a chart of their share and
their rivals' moving scan by scan, as MP4 and GIF when Chrome and ffmpeg are installed. Both free.

## Every Monday, on its own

No terminal? [The agency template](https://github.com/AlexjComeau/marmalade-agency-template) is a
private GitHub repo that sets up your agency from a form in your browser and runs every client each Monday.

On your own machine:

```bash
marmalade agency schedule              # a cron line; --launchd on a Mac, --windows, or --github for a private repo
marmalade agency schedule --at 06:30
```

It runs `marmalade agency run --yes --notify` every Monday: every active client's scan inside `monthly_cap` and
`per_client_cap`, the client reports and HQ rewritten, and HQ's summary posted to the Slack, Discord or Teams
webhook in `.env` (`MARMALADE_SLACK_WEBHOOK` and the like). It prints this week's price and the monthly estimate
before you switch it on. With `--github` the workflow commits each week's answers and HQ back to the private repo
and never publishes HQ, since it holds your retainers.

## Your agent

`AGENTS.md` in the workspace gives the agent its job: the agency's AEO analyst. Opened in the workspace, the MCP
server offers `get_hq`, `list_clients` and `price_agency_run`, and every project tool takes a `client`, so the agent
works any client from one place. With the plugin, `/marmalade:monday` reviews the week and `/marmalade:pitch`
makes a prospect snapshot. On Monday it reads
`marmalade agency hq --json`, opens the plan of each client that needs attention (`marmalade -C clients/NAME next
--json`), and proposes the week's work. Every paid command needs your yes and `--yes`; run by an agent or a script
without it, `add`, `pitch` and `run` print the price and the command and spend nothing. The agent never raises a
cap and never sends anything to a client without your yes.

## Check the workspace

```bash
marmalade agency doctor
```

Folders that are missing or cannot be read, clients still on the placeholder question, a logo that cannot be
used, spend this month against the cap, and whether a Treg key is set.

## Without Agency Mode

Every client folder is an ordinary Marmalade project, so everything below still works on its own.

- `marmalade overview` in a folder of client projects writes one page across them: visibility, the move since
  the last scan, the leader, alerts and the next step.
- `[report] title = "Acme Co, prepared by Bright Agency"` in a client's `marmalade.toml` puts a line under the
  report's heading.
- `[report] language` (`es`, `fr`, `de`, `pt`, `ja` or `zh`) gives a client their report in their language.
- Questions for a second market take their own `country` and `language`. See
  [Several countries](configuration.md#several-countries).
- `marmalade run` inside a client folder posts to the webhook in that folder's `.env`, so a client's channel gets
  only that client's numbers.
- `marmalade report --md` and `marmalade summary` give a short Markdown version and six plain lines for an email.
