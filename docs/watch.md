# The watch: hear about it when AI bots can no longer read your site

A firewall rule, a CDN setting or a plugin that adds `noindex` can shut AI bots out of a site without anyone touching
its code, and [the gate](gate.md) only looks when there is a pull request. `marmalade watch` is the daily check for
that. It runs the free site audit ([audit.md](audit.md)), compares it with the last run, and tells you what changed. It
is free: it reads public pages, needs no key and asks no engine.

```bash
marmalade watch yoursite.com           # the first run remembers what it sees
marmalade watch yoursite.com           # later runs report what changed
marmalade watch yoursite.com --cron    # or --launchd, --windows, --github: once a day
```

In a project folder the site defaults to the one in `marmalade.toml`.

## What it reports

- A check that passed and now fails, with what the audit found and, when there is one, the command that drafts the fix.
- A check that failed and now passes.
- A site that could not be read on two runs in a row, and when it can be read again.

The first run reports nothing as news. It lists what already fails and remembers it. A check that already fails cannot
break again, so a second `noindex` page on a site that has one is not announced (the score can still move).

## How it avoids false alarms

- When something looks broken, or the site does not answer, it waits 20 seconds and reads again. Only what fails both
  times counts.
- A check that could not be judged this time, because a request was refused or timed out, keeps its last result.
- One change is announced once. Later runs list it quietly with the date it started failing.

A site that fails on and off, passing one day and failing the next, is announced each time it changes.

## Alerts

Alerts go to the webhooks you already use for scan reports: put `MARMALADE_SLACK_WEBHOOK`,
`MARMALADE_DISCORD_WEBHOOK` or `MARMALADE_TEAMS_WEBHOOK` in `.env` ([slack.md](slack.md) shows how to make one). What
broke and what was fixed arrive as separate messages. If no channel takes a message, the next run sends it again.
`--no-post` posts nothing, and the run is still remembered.

The exit code is 2 on the run that finds something broken, or first finds the site unreadable twice, and 0 otherwise.
Trouble posting a message does not change it. `--json` prints the same findings for a script.

## Where it remembers

In a project, in the project's database (naming a different site there uses the file instead). Outside one, in
`.marmalade-watch.json` in the current folder, or the file you name with `--state`. Watch two sites from one folder
with one `--state` file each. The file holds check results and dates, and no webhook address.

## On a schedule

Each of these prints or writes the schedule and switches nothing on. The time is 07:00 unless you pass `--at HH:MM`.

- `--cron` prints a crontab line. Output goes to `marmalade.log` in the folder.
- `--launchd` writes a macOS job file and prints the command that loads it.
- `--windows` prints the two Task Scheduler commands, one to create the task and one to remove it.
- `--github` writes `.github/workflows/marmalade-watch.yml`. It needs no checkout and no key. It keeps what the last
  run saw in the Actions cache, reads a webhook from the repository's secrets, and fails the run when something broke.

On GitHub, keep in mind:

- The request comes from GitHub's servers. Some CDNs and firewalls treat data centre addresses differently from
  visitors, so the run can see a refusal that you do not.
- GitHub drops a cache that nothing has read for a week. A daily run keeps it alive; after a long pause the watch starts
  over with a first look.
- GitHub reads the time as UTC, can start a scheduled run late, and switches off schedules in a public repo with no
  activity for 60 days.

## What it does not do

It reads the pages the audit reads (the home page and a sample from the sitemap), not every page. It does not check
prices, and it says nothing about whether AI answers name you: that is `marmalade run`.
