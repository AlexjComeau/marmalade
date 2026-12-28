"""Put `marmalade run` on a schedule: a GitHub Actions workflow, a macOS launchd job, or a cron line.

Nothing here installs anything. Each function returns text; the command line writes it into the project
folder and tells you the one step that switches it on.
"""
import os
import shlex
import shutil
import sys
from pathlib import Path
from xml.sax.saxutils import escape

WORKFLOW = '''# Marmalade on a schedule.
# It runs on GitHub's machines and keeps the history in this repo.
# It posts to Slack if you add a webhook.
# It publishes the report with GitHub Pages if you switch that on.
#
# Put this file at .github/workflows/marmalade.yml in a PRIVATE repo that holds your
# marmalade.toml and facts.md. Setup steps are in
# https://github.com/AlexjComeau/marmalade/blob/main/docs/schedule.md
name: marmalade

on:
  schedule:
    - cron: "{cron}"        # {when}, UTC
  workflow_dispatch:            # the "Run workflow" button

permissions:
  contents: write               # to commit marmalade.db and the report back to the repo

concurrency:
  group: marmalade
  cancel-in-progress: false

jobs:
  scan:
    runs-on: ubuntu-latest
    steps:
      - name: Stop if this repo is public       # the steps below commit your answers and report to it
        env:
          GH_TOKEN: ${{ github.token }}
        run: |
          if [ "$(gh api "repos/$GITHUB_REPOSITORY" --jq .private)" != "true" ]; then
            echo "This repo is public, and this workflow commits your answers and report to it. Use a private repo." >&2
            exit 1
          fi
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1  # v7.0.1
      - uses: actions/setup-python@6d4fd22b20465ccc0f7354476588e8df7c9ca0e0  # v7.1.0
        with:
          python-version: "3.12"
      - name: Install Marmalade
        run: pip install marmalade-ai=={version}      # pinned: change the version here to upgrade
      - name: Scan, analyse, report, Slack
        env:
          TREG_TOKEN: ${{ secrets.TREG_TOKEN }}
          TREG_ORG: ${{ secrets.TREG_ORG }}                         # only for a personal sign-in token
          OPENROUTER_API_KEY: ${{ secrets.OPENROUTER_API_KEY }}     # only for engines named api:MODEL, asked through your own router
          MARMALADE_SLACK_WEBHOOK: ${{ secrets.MARMALADE_SLACK_WEBHOOK || secrets.SLACK_WEBHOOK }}   # optional: no secret, no Slack
          MARMALADE_DISCORD_WEBHOOK: ${{ secrets.MARMALADE_DISCORD_WEBHOOK }}                      # optional, the same for Discord
          MARMALADE_TEAMS_WEBHOOK: ${{ secrets.MARMALADE_TEAMS_WEBHOOK }}                          # and for Teams
        run: |
          marmalade doctor
          marmalade run             # stops at max_cost from marmalade.toml
          marmalade report --md
          marmalade badge
          cat marmalade-report.md >> "$GITHUB_STEP_SUMMARY"
      - name: Keep the history
        if: always()              # paid answers are saved even when a step above fails
        run: |
          git config user.name "marmalade"
          git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
          for f in marmalade.db marmalade-report.html marmalade-report.md marmalade-badge.json; do
            if [ -f "$f" ]; then git add -f "$f"; fi
          done
          git commit -m "marmalade scan $(date -u +%F)" || echo "nothing new to commit"
          git push
      - uses: actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9  # v7.0.2
        if: always()
        with:
          name: marmalade-report
          path: |
            marmalade-report.html
            marmalade-badge.json
          if-no-files-found: ignore

  # Off by default. A Pages site is public on most plans, even when the repo is private:
  # anyone with the link can read your numbers. To switch it on, set the repository
  # variable MARMALADE_PAGES to true and choose "GitHub Actions" as the Pages source.
  publish:
    if: vars.MARMALADE_PAGES == 'true'
    needs: scan
    runs-on: ubuntu-latest
    permissions:
      pages: write
      id-token: write
    environment:
      name: github-pages
      url: ${{ steps.deploy.outputs.page_url }}
    steps:
      - uses: actions/download-artifact@9000827ccba6bdab643e8b6fd33ac0654aef8333  # v8.0.2
        with:
          name: marmalade-report
          path: _site
      - run: mv _site/marmalade-report.html _site/index.html
      - uses: actions/upload-pages-artifact@fc324d3547104276b827a68afc52ff2a11cc49c9  # v5.0.0
        with:
          path: _site
      - id: deploy
        uses: actions/deploy-pages@368f82528645a54fb793d4d04e342629a3f51346  # v5.0.1
'''


WATCH_WORKFLOW = '''# Marmalade watch: once a day, can AI bots still read the site?
# The run fails when a check that passed now fails, and posts to Slack, Discord or Teams when the repo
# has that secret. Free: it reads public pages and asks no engine. It needs no checkout and no key.
#
# Put this file in .github/workflows/. To watch another site, run `marmalade watch SITE --github`, which
# writes a file of its own for it. Guide: https://github.com/AlexjComeau/marmalade/blob/main/docs/watch.md
name: marmalade watch

on:
  schedule:
    - cron: "{cron}"        # {when}, UTC
  workflow_dispatch:            # the "Run workflow" button

permissions: {}

concurrency:
  group: {group}
  cancel-in-progress: false

jobs:
  watch:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/setup-python@6d4fd22b20465ccc0f7354476588e8df7c9ca0e0  # v7.1.0
        with:
          python-version: "3.12"
      - name: Install Marmalade
        run: pip install marmalade-ai=={version}      # pinned: change the version here to upgrade
      - name: Restore what the last run saw
        uses: actions/cache/restore@55cc8345863c7cc4c66a329aec7e433d2d1c52a9  # v6.1.0
        with:
          path: .marmalade-watch.json
          key: {prefix}${{ github.run_id }}-${{ github.run_attempt }}
          restore-keys: {prefix}
      - name: Check the site
        env:
          MARMALADE_WATCH_START_OVER: "1"      # a saved state it cannot use is replaced, or every later run would fail on it
          MARMALADE_SLACK_WEBHOOK: ${{ secrets.MARMALADE_SLACK_WEBHOOK || secrets.SLACK_WEBHOOK }}   # optional: no secret, no Slack
          MARMALADE_DISCORD_WEBHOOK: ${{ secrets.MARMALADE_DISCORD_WEBHOOK }}                      # optional, the same for Discord
          MARMALADE_TEAMS_WEBHOOK: ${{ secrets.MARMALADE_TEAMS_WEBHOOK }}                          # and for Teams
        run: |
          {run}
      - name: Keep it for the next run
        if: always()              # a failed run is the one that must be remembered, or it alerts again tomorrow
        uses: actions/cache/save@55cc8345863c7cc4c66a329aec7e433d2d1c52a9  # v6.1.0
        with:
          path: .marmalade-watch.json
          key: {prefix}${{ github.run_id }}-${{ github.run_attempt }}
'''


def watch_workflow(site, hour=7, minute=0, no_post=False):
    """The daily GitHub Actions workflow for `marmalade watch SITE` as text. GitHub reads the time as UTC."""
    from . import __version__, watch
    run = shlex.join(["marmalade", "watch", site, "--state", ".marmalade-watch.json", *(["--no-post"] if no_post else [])])
    out = WATCH_WORKFLOW
    for name, value in (("cron", f"{minute} {hour} * * *"), ("when", _when(True, hour, minute)), ("version", __version__),
                        ("group", f"marmalade-watch-{watch.slug(site)}"), ("prefix", watch.cache_prefix(site)), ("run", run)):
        out = out.replace("{" + name + "}", value)
    return out


def _when(daily, hour, minute):
    """The schedule in words, for the comment beside the cron line."""
    return f"{'every day' if daily else 'Mondays'} at {hour:02d}:{minute:02d}"


def github_workflow(daily=False, hour=7, minute=17):
    """The GitHub Actions workflow as text. GitHub reads the time as UTC. The default (Mondays at 07:17) is also
    what examples/scheduled-scan/marmalade.yml holds, and a test keeps the two the same."""
    cron = f"{minute} {hour} * * {'*' if daily else '1'}"
    from . import __version__
    return WORKFLOW.replace("{cron}", cron).replace("{when}", _when(daily, hour, minute)).replace("{version}", __version__)


def program():
    """The command a scheduler or an agent's MCP file should call, as a list: the marmalade executable by its absolute
    path. The one running now comes first, so a virtual environment's install is not swapped for an older one on PATH."""
    names = ("marmalade", "marmalade.exe")
    for path in [sys.argv[0]] + [os.path.join(os.path.dirname(sys.executable), n) for n in names]:
        if os.path.basename(path) in names and os.path.isfile(path) and os.access(path, os.X_OK):
            return [os.path.abspath(path)]
    found = shutil.which("marmalade")
    return [os.path.abspath(found)] if found else [sys.executable, "-m", "marmalade"]


def cron_line(root, daily=True, hour=8, minute=0, cmd=("run",)):
    """One crontab line that runs `marmalade run` (or `cmd`) in this folder and appends its output to marmalade.log."""
    root = Path(root).resolve()
    command = f"cd {shlex.quote(str(root))} && {shlex.join(program() + list(cmd))} >> marmalade.log 2>&1"
    percent = command.replace("%", "\\%")                    # cron reads a bare % as the end of the line, even inside quotes
    return f"{minute} {hour} * * {'*' if daily else '1'}  {percent}"


def task_name(root, job=""):
    """The Windows scheduled task's name, from the project folder's name. `job` ("watch") keeps a second schedule in the
    same folder from replacing the first."""
    name = "".join(ch if ch.isalnum() else "-" for ch in Path(root).resolve().name).strip("-") or "project"
    return f"Marmalade {job + ' ' if job else ''}{name}"


def schtasks_lines(root, daily=True, hour=8, minute=0, cmd=("run",), job=""):
    """The two Windows commands: one creates a scheduled task that runs `marmalade run` in this project, one removes it.
    `schtasks` is Windows' own scheduler, so the lines are for a Windows terminal in this folder."""
    root = Path(root).resolve()
    inner = lambda s: '\\"' + str(s) + '\\"'                  # a quoted path inside /TR is written \"...\", as schtasks documents
    run = f'cmd /c cd /d {inner(root)} && {" ".join(inner(a) if " " in a else a for a in program())} {" ".join(inner(a) if " " in a else a for a in cmd)} >> marmalade.log 2>&1'
    when = "/SC DAILY" if daily else "/SC WEEKLY /D MON"
    name = task_name(root, job)
    return (f'schtasks /Create /TN "{name}" {when} /ST {hour:02d}:{minute:02d} /TR "{run}" /F', f'schtasks /Delete /TN "{name}" /F')


def launchd_label(root, job=""):
    """The launchd job's name, from the project folder's name. `job` as in `task_name`."""
    name = "".join(ch if ch.isalnum() else "-" for ch in Path(root).resolve().name.lower()).strip("-") or "project"
    return f"local.marmalade{'-' + job if job else ''}.{name}"


def launchd_plist(root, daily=True, hour=8, minute=0, cmd=("run",), job=""):
    """A macOS launchd job (plist text) that runs `marmalade run` in this project at the given time."""
    root = Path(root).resolve()
    args = "".join(f"    <string>{escape(a)}</string>\n" for a in program() + ["-C", str(root), *cmd])
    day = "" if daily else "    <key>Weekday</key><integer>1</integer>\n"
    return f'''<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>{launchd_label(root, job)}</string>
  <key>ProgramArguments</key>
  <array>
{args}  </array>
  <key>WorkingDirectory</key><string>{escape(str(root))}</string>
  <key>StartCalendarInterval</key>
  <dict>
    <key>Hour</key><integer>{hour}</integer>
    <key>Minute</key><integer>{minute}</integer>
{day}  </dict>
  <key>StandardOutPath</key><string>{escape(str(root / "marmalade.log"))}</string>
  <key>StandardErrorPath</key><string>{escape(str(root / "marmalade.log"))}</string>
</dict>
</plist>
'''


AGENCY_RUN = (("          marmalade doctor\n"
               "          marmalade run             # stops at max_cost from marmalade.toml\n"
               "          marmalade report --md\n"
               "          marmalade badge\n"
               "          cat marmalade-report.md >> \"$GITHUB_STEP_SUMMARY\""),
              ("          marmalade agency doctor || true\n"
               "          marmalade agency run --yes --notify   # keeps monthly_cap and per_client_cap from agency.toml\n"
               "          marmalade agency hq > hq-summary.txt\n"
               "          cat hq-summary.txt >> \"$GITHUB_STEP_SUMMARY\""))
AGENCY_KEEP = (("          for f in marmalade.db marmalade-report.html marmalade-report.md marmalade-badge.json; do\n"
                "            if [ -f \"$f\" ]; then git add -f \"$f\"; fi\n"
                "          done"),
               ("          git add -f hq.html hq.json 2>/dev/null || true\n"
                "          git add -f clients/*/marmalade.db clients/*/marmalade-report.html 2>/dev/null || true\n"
                "          git add -f pitches/*/marmalade.db pitches/*/snapshot.html pitches/*/snapshot.json 2>/dev/null || true"))
AGENCY_UPLOAD = (("          name: marmalade-report\n          path: |\n            marmalade-report.html\n            marmalade-badge.json"),
                 ("          name: marmalade-hq\n          path: |\n            hq.html\n            clients/*/marmalade-report.html"))


def agency_workflow(hour=7, minute=17):
    """The weekly GitHub Actions workflow for an agency workspace: every active client's scan inside the caps in
    agency.toml, then HQ, the summary to the agency's channel, and the history committed back. Mondays, UTC. It has no
    Pages job: HQ holds retainers, so it is never published."""
    w = github_workflow(False, hour, minute)
    w = w.replace("# Marmalade on a schedule.", "# Marmalade Agency Mode on a schedule: every client, every Monday.", 1)
    w = w.replace("holds your\n# marmalade.toml and facts.md.", "holds your\n# agency workspace: agency.toml and clients/.", 1)
    for old, new in (AGENCY_RUN, AGENCY_KEEP, AGENCY_UPLOAD):
        if old not in w:
            raise ValueError("the workflow template changed: update agency_workflow")
        w = w.replace(old, new, 1)
    return w[:w.index("  # Off by default. A Pages site")].rstrip() + "\n"
