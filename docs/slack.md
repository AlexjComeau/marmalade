# A report in Slack, Discord or Teams every day

Marmalade can post each report to a channel: the headline number, anything that needs a look, what you
gained and lost since the last scan, and the next action on the plan. Slack, Discord and Microsoft Teams
each take an incoming webhook, a URL that Marmalade posts the message to. Set one, two or all three.

## 1. Make a webhook (two minutes, once)

**Slack**

1. Open [api.slack.com/apps](https://api.slack.com/apps) and choose **Create New App**, then **From scratch**.
2. Name it Marmalade and pick your workspace.
3. Open **Incoming Webhooks**, switch it on, and press **Add New Webhook to Workspace**.
4. Pick the channel. Slack gives you a URL that starts with `https://hooks.slack.com/services/`.

**Discord**

1. Open the channel's settings (the cog next to its name), then **Integrations**, then **Webhooks**.
2. Press **New Webhook**, name it Marmalade, and press **Copy Webhook URL**. It starts with
   `https://discord.com/api/webhooks/`.

**Microsoft Teams**

1. In the channel, open the three-dot menu and choose **Workflows**.
2. Pick the template **Post to a channel when a webhook request is received**, keep the channel, and finish.
3. Copy the URL the workflow shows. Teams' older "Incoming Webhook" connectors are retired; the Workflows
   URL is the one that works, and Marmalade sends the Adaptive Card it expects.

Each URL is a secret: anyone who has it can post to the channel.

## 2. Give it to Marmalade

Put it in a file called `.env` in your project folder, next to `marmalade.toml`, one line per channel
you use:

```
TREG_TOKEN=your-treg-key
MARMALADE_SLACK_WEBHOOK=https://hooks.slack.com/services/...
MARMALADE_DISCORD_WEBHOOK=https://discord.com/api/webhooks/...
MARMALADE_TEAMS_WEBHOOK=https://....logic.azure.com/...
```

`marmalade init` adds `.env` to the project's `.gitignore`. Marmalade reads the file every time
it starts, so cron and scheduled jobs need no other setup. Then check it:

```bash
marmalade notify --test      # posts one line to every channel you set
marmalade notify --print     # shows each channel's report message and sends nothing
marmalade notify             # posts the latest report now
```

`marmalade slack` is the same command for Slack alone, kept for scripts that already call it.

## 3. Run it every day

`marmalade run` does the whole loop: it scans, refreshes the plan, writes the report and posts to every
channel you set. The answers and the report are saved before any channel is tried, so a webhook problem
does not fail the run: the run says which channel it could not post to and carries on with the next.
Reading commands such as `marmalade changes` do not post on their own. `marmalade schedule` sets up the
timer and tells you what the cadence costs.

```bash
marmalade schedule                      # prints a cron line: every day at 08:00
marmalade schedule --at 07:30 --launchd # macOS: writes a launchd job and the one command that loads it
marmalade schedule --windows            # Windows: prints the Task Scheduler command
marmalade schedule --github             # writes .github/workflows/marmalade.yml for a private repo
marmalade schedule --weekly             # Mondays only
```

On GitHub the secrets are `TREG_TOKEN` and the webhook variables above, and the time is read as UTC.
More on that route: [schedule.md](schedule.md).

The Slack message has been posted to a live channel. The Discord and Teams messages follow the shapes each
service documents (an embed, an Adaptive Card) and are tested against those shapes, not yet against a live
channel. If one of them refuses a message, the run prints the reply: please open an issue with it.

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
