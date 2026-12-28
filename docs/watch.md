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

These are alerts, and the run exits with code 2:

- A check that passed and now fails, with what the audit found, what to do about it and, when there is one, the command
  that drafts the fix.
- A check that was never judged before and fails the first time it is.
- A check that already fails and got worse, by these rules only: robots.txt or your CDN or firewall now turns away a bot
  that answers questions and was not named before, or pages kept out of the index or limits on quoting now name the home
  page where they did not.
- A score at least 10 points lower than last time, with the old and new finding of each failing check that changed.
- A site that could not be read on two runs in a row.
- A check that had a result and could not be judged on two runs in a row, with the reason. It is said once, and again
  only if it is judged and then stops being judged again.

It also tells you, without an alert, when a failing check passes and when an unreadable site can be read again.

The first run reports nothing as news. It lists what already fails and remembers it.

## How it avoids false alarms

- Whatever reads differently from last time, and whatever fails on the first run, is read again 20 seconds later. A
  change that is not there both times is not counted. A site that does not answer at all is read again too.
- These checks judge a few sampled pages: pages with their own text, pages kept out of the index, limits on quoting,
  Markdown twins and docs for coding agents. The sample moves when your sitemap does, so a change from pass to fail or
  from fail to pass counts only when the next run sees it too. A change that names the home page does not wait.
- A check the audit could not judge keeps its last result.
- When the sitemap is gone, the checks that are about the sitemap, and pages with their own text when it cannot be
  judged, are set aside until it is back. Docs that are gone are set aside too.
- After you update Marmalade, the first run adds the new checks without an alert, and lists a check the new version
  judges differently without an alert, because that can be the new version and not your site.
- One change is announced once. Later runs list it quietly with the date it started failing.

A site that fails on and off, passing one day and failing the next, is announced each time it changes.

## Alerts

Alerts go to the webhooks you already use for scan reports: put `MARMALADE_SLACK_WEBHOOK`,
`MARMALADE_DISCORD_WEBHOOK` or `MARMALADE_TEAMS_WEBHOOK` in `.env` ([slack.md](slack.md) shows how to make one). What
broke, what could not be judged and what was fixed arrive as separate messages, each with the date. Text read from your
site is shown with its links and formatting switched off.

The run saves what it saw before it posts. A channel that does not take a message gets it on a later run, marked with
the day it was found and whether it has been fixed since. The last 5 such messages are kept. If a run stops after a
channel took a message and before it noted that, the message is sent once more. `--no-post` posts nothing, and the run
is still remembered.

The exit code is 2 on a run with an alert, 1 when the run could not do its job (for example the state could not be
saved, and then nothing is posted), and 0 otherwise. A mistyped command also exits 2. Trouble posting a message does not
change the exit code. `--json` prints the same findings for a script.

## Where it remembers

In a project, in the project's database (naming a different site there uses a file instead). Outside one, in
`.marmalade-watch.json` in the current folder, or the file you name with `--state`. A second site watched from the same
folder without `--state` gets `.marmalade-watch-<site>.json`. The file holds each check's result and finding, dates,
and messages not yet delivered. It holds no webhook address.

## On a schedule

Each of these prints or writes the schedule and switches nothing on. The time is 07:00 unless you pass `--at HH:MM`.

- `--cron` prints a crontab line. Output goes to `marmalade.log` in the folder.
- `--launchd` writes a macOS job file and prints the command that loads it.
- `--windows` prints the two Task Scheduler commands, one to create the task and one to remove it.
- `--github` writes `.github/workflows/marmalade-watch.yml`, or `marmalade-watch-<site>.yml` when that file already
  watches something else. It needs no checkout and no key. It keeps what the last run saw in the Actions cache, reads a
  webhook from the repository's secrets, and fails the run on an alert.

Writing a schedule over one with other content says that it replaced it. A site or a path with characters a shell, YAML
or Windows would read as something else is refused.

On GitHub, keep in mind:

- The request comes from GitHub's servers. Some CDNs and firewalls treat data centre addresses differently from
  visitors, so the run can see a refusal that you do not.
- GitHub drops a cache that nothing has read for a week. A daily run keeps it alive. If the cache is lost, or the saved
  state cannot be used, the watch starts over with a first look, and whatever is broken by then is taken as the
  starting point.
- GitHub reads the time as UTC, can start a scheduled run late, and switches off schedules in a public repo with no
  activity for 60 days.

## What it cannot notice

- Problems on pages it does not read. It reads the pages the audit reads (the home page and a sample from the sitemap).
- A break that is repaired before the next run.
- Anything that already failed on the first run, unless it gets worse by the rules above or the score falls 10 points.
  More pages kept out of the index, fewer words on a home page that already has too few, or a longer list of blocked
  training bots go unsaid.
- A check that has never been judged, until the day it is.
- What only real AI bots see. The requests carry a bot's name but come from your machine or from GitHub, not from the
  bot's own addresses.
- A sampled check can still report a fix or a break when your sample changed and your pages did not, if the new sample
  reads the same way twice.
- That it has stopped running. If the schedule is off, the machine is asleep or the command crashes, no message is sent.

It does not check prices, and it says nothing about whether AI answers name you: that is `marmalade run`.
