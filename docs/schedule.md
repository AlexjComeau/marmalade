# Run it on a schedule, with no server

There are two ways, and both come down to one command, `marmalade run`, which scans, refreshes the plan,
writes the report and posts to Slack if you have set that up. ([Scan, plan and the other product words](glossary.md).) `marmalade schedule` writes the files
below for you and prints what the cadence will cost. It installs nothing: each route ends with one
step that you do yourself.

## On GitHub, for free

No terminal at all? [marmalade-template](https://github.com/AlexjComeau/marmalade-template) is a ready repo: click "Use this template", add your key as a
secret, run "1. Set up" with your site from the Actions tab, and "2. Weekly report" runs every Monday. The rest
of this section is for adding the workflow to a repo you already have.

[`examples/scheduled-scan/marmalade.yml`](../examples/scheduled-scan/marmalade.yml) is a GitHub Actions
workflow that scans every Monday at 07:17 UTC, commits the database and the report back to your repo,
and writes the report to the run summary. `marmalade schedule --github` writes the same workflow into
your project, set to every day at 08:00 UTC. Add `--weekly` for Mondays only and `--at 07:30` for
another time.

The workflow commits your answers and `facts.md` back to the repo, so the repo must be private. With the
[GitHub CLI](https://cli.github.com), from your project folder:

```bash
marmalade schedule --github --weekly
git init -b main && git add -A && git commit -m "Marmalade project"
gh repo create my-brand-ai --private --source . --push
gh secret set -f .env
```

The last line turns every line of `.env` into a repo secret: `TREG_TOKEN`, and `MARMALADE_SLACK_WEBHOOK`
if you set up Slack. `.env` itself stays out of git. Then open the Actions tab and press **Run workflow**
once to check it.

Without the GitHub CLI:

1. Create a **private** repo and put your `marmalade.toml` and `facts.md` in it.
2. Copy the workflow to `.github/workflows/marmalade.yml`, or run `marmalade schedule --github --weekly`.
3. Commit and push the project to the repo.
4. In the repo settings, add the secret `TREG_TOKEN` (your key from [treg.to](https://treg.to)).
5. Open the Actions tab and press **Run workflow** once to check it.

Each run costs what `marmalade doctor` says a scan costs. `max_cost` in `marmalade.toml` caps it, and no call
starts unless its estimate still fits under the cap. A scan takes a few minutes. GitHub's own minutes are free
for public repos and within the free allowance for most private ones.

Optional extras:

- **A channel.** Add the secret `MARMALADE_SLACK_WEBHOOK` (a Slack incoming webhook URL; `SLACK_WEBHOOK`
  works too), `MARMALADE_DISCORD_WEBHOOK` or `MARMALADE_TEAMS_WEBHOOK`, and the report message is posted
  there after every scan, with alerts near the top. [How to make each webhook](slack.md).
- **A report page.** Set the repository variable `MARMALADE_PAGES` to `true` and choose "GitHub Actions"
  as the Pages source. The report is then served as a web page. On most plans that page is public even
  when the repo is private, so leave this off unless you are happy for anyone with the link to read it.
  The badge `marmalade badge` writes is served next to it, at `.../marmalade-badge.json`, so the live
  badge in your README follows every scan.
- **Fail the run on an alert.** Change the run line to `marmalade run --fail-on-alert` and GitHub
  emails you when something needs a look. The day's answers are still committed: the step that keeps
  the history runs even when an earlier step fails.

This workflow has not yet been run end to end on GitHub. If a step fails for you, open an issue.

## On your own machine

```bash
marmalade schedule                       # prints a cron line for every day at 08:00
marmalade schedule --launchd --at 07:30  # macOS: writes a launchd job and the command that loads it
```

Keep `TREG_TOKEN` (and a webhook for Slack, Discord or Teams) in a `.env` file in the project folder.
Marmalade reads it on every start, so the timer needs no shell setup. Output goes to `marmalade.log`.

## On Windows

```
marmalade schedule --windows             # prints the Task Scheduler command for every day at 08:00
marmalade schedule --windows --weekly --at 07:30
```

Windows has its own timer, Task Scheduler, and `schtasks` is its command line. `marmalade schedule --windows`
prints one `schtasks /Create` line that runs `marmalade run` in the project folder at the time you chose,
with the output in `marmalade.log`, and the `schtasks /Delete` line that removes it again. Paste the first
into a terminal in the project folder. The task runs when you are signed in; for a machine that is off at
that hour, the GitHub route above runs without it. The command is built from Windows' own documentation and
has been checked for shape, not yet run on a Windows machine by us: if it does not take, open an issue
with what `schtasks` said.

## How to stop a schedule

- **GitHub.** Open the Actions tab, choose the marmalade workflow, and pick **Disable workflow** from the
  three-dot menu. Deleting `.github/workflows/marmalade.yml` stops it for good.
- **launchd (macOS).** Run `launchctl unload ~/Library/LaunchAgents/LABEL.plist`, then delete that file.
  LABEL is `local.marmalade.` followed by your project folder's name, as printed when you wrote the job.
- **cron.** Run `crontab -e` and delete the line that calls `marmalade run`.
- **Windows.** Run the `schtasks /Delete` line that `marmalade schedule --windows` printed.

## What counts as an alert

- You lost a question on three or more engines since the last scan.
- Visibility fell between the last two scans by more than five points and by more than run-to-run
  noise. Both figures are counted over the questions that both scans asked.
- An answer in the latest scan contradicts `facts.md` (from grading, on by default).
- An engine failed on half or more of its questions. Google showing no AI answer is not counted.
