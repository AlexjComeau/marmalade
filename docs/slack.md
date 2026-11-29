# A report in Slack every day

Marmalade can post each report to a Slack channel: the headline number, anything that needs a look,
what you gained and lost since the last scan, and the next action on the plan.

## 1. Make a webhook (two minutes, once)

1. Open [api.slack.com/apps](https://api.slack.com/apps) and choose **Create New App**, then **From scratch**.
2. Name it Marmalade and pick your workspace.
3. Open **Incoming Webhooks**, switch it on, and press **Add New Webhook to Workspace**.
4. Pick the channel. Slack gives you a URL that starts with `https://hooks.slack.com/services/`.

That URL is a secret: anyone who has it can post to the channel.

## 2. Give it to Marmalade

Put it in a file called `.env` in your project folder, next to `marmalade.toml`:

```
TREG_TOKEN=your-treg-key
MARMALADE_SLACK_WEBHOOK=https://hooks.slack.com/services/...
```

`marmalade init` adds `.env` to the project's `.gitignore`. Marmalade reads the file every time
it starts, so cron and scheduled jobs need no other setup. Then check it:

```bash
marmalade slack --test      # posts one line to the channel
marmalade slack --print     # shows the full report message and sends nothing
marmalade slack             # posts the latest report now
```

## 3. Run it every day

`marmalade run` does the whole loop: it scans, refreshes the plan, writes the report and posts to Slack.
The answers and the report are saved before Slack is tried, so a Slack problem does not fail the run. The
run says that it could not post. Reading commands such as `marmalade changes` do not post on their own.
`marmalade schedule` sets up the timer and tells you what the cadence costs.

```bash
marmalade schedule                      # prints a cron line: every day at 08:00
marmalade schedule --at 07:30 --launchd # macOS: writes a launchd job and the one command that loads it
marmalade schedule --github             # writes .github/workflows/marmalade.yml for a private repo
marmalade schedule --weekly             # Mondays only
```

On GitHub the two secrets are `TREG_TOKEN` and `MARMALADE_SLACK_WEBHOOK`, and the time is read as UTC.
More on that route: [schedule.md](schedule.md).

## What a daily run costs

A scan every day costs about seven times a weekly one. `marmalade schedule` prints the monthly figure
for your own setup before anything runs. Two ways to keep a daily report cheap:

- Scan fewer engines each day: `marmalade run --engines chatgpt,overview,aimode`.
- Scan a sample: `marmalade run --sample 10` asks ten questions spread across your topics.

Put the flags you want on the `marmalade run` line in your cron entry, launchd file or workflow.

## What the message contains

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="slack-message-dark.png">
  <img src="slack-message-light.png" width="640" alt="A preview of the Slack message: headline number, the latest scan, answers gained and lost, the next action and a link to the report.">
</picture>

- Your visibility with its noise band, citation share and average position.
- The latest scan against the one before, marked when the move is within run-to-run noise.
- Alerts: a question lost on three or more engines, a fall in visibility of more than five points and
  beyond noise, an answer that contradicts your facts file, an engine that failed.
- Up to four answers gained and four lost, and pages of yours cited for the first time.
- The top action waiting on the plan.
- A link to the report, if you set `url` under `[report]` in `marmalade.toml`.

The message format has been checked against Slack's size limits but not yet posted to a real workspace.
`marmalade slack --test` is the quick way to check yours.

## Change the channel or remove the webhook

A webhook posts to one channel, chosen when you made it. To change the channel, make a new webhook for the
other channel (step 1 again, same app) and put the new URL in `.env`. To stop posting, delete the
`MARMALADE_SLACK_WEBHOOK` line from `.env` and, on GitHub, delete that secret in the repo settings. You can
also remove the webhook from the app's Incoming Webhooks page at [api.slack.com/apps](https://api.slack.com/apps), after which Slack refuses
the message and `marmalade slack --test` says so.
