# When something goes wrong

## "marmalade: command not found"

`pipx` puts commands in `~/.local/bin`. Run `pipx ensurepath`, then open a new terminal.
`python3 -m marmalade` does the same job anywhere the package is installed.

## `marmalade doctor` has a note about your agent

A note about another `marmalade`, an old skill or plugin, or an agent's settings file means an agent could follow the
wrong Marmalade: do what the note says, or set `MARMALADE_NO_AGENT_CHECKS=1` to turn these notes off.

## The install fails with a message about `requires-python`

Marmalade needs Python 3.12 or newer. Check with `python3 --version`, install a newer Python, then
`pipx install --python python3.12 marmalade-ai`.

## "marmalade.toml has a mistake in it"

The message names the line. Each question is a `[[prompt]]` entry and each competitor is a `[[competitor]]`
entry. The usual causes: a missing closing quote, either one written with single brackets, a number in quotes (`max_cost = "2"`), or `aliases`
written as text where a list is expected (`aliases = ["Acme CRM"]`). Fix the line and run the command again.

## "TREG_TOKEN is not set"

No key is needed to start if Claude Code, Codex or Gemini CLI is on this machine:
`marmalade start yoursite.com --engine claude_code`. For the apps buyers use, a Treg key is needed.

Marmalade looks for the key in the environment, then in a `.env` file in the project folder. Put
`TREG_TOKEN=your-key` in `.env` next to `marmalade.toml`. `marmalade doctor` says whether it was found.

## "Claude Code is on this machine but not signed in", or "gave no answer"

The coding agent is installed but cannot answer. Run it once on its own (`claude`, `codex` or `gemini`) and sign
in, then run `marmalade start yoursite.com --engine claude_code` (or `codex`, `gemini_cli`) again. Claude Code
signs in apart from the Claude desktop app, so being signed in there does not sign in the `claude` command.
Marmalade checks Claude Code's sign-in for free before it offers it; for Codex and Gemini CLI the first call
shows the agent's own reason when it fails, such as "Not logged in".

## "OPENROUTER_API_KEY is not set", or a router refused the key

An engine named `api:MODEL` is asked through a router of your own. Put its key in `.env` next to
`marmalade.toml`, under the name `marmalade doctor` shows. A 401 means the key is wrong or revoked, and a 402
means the router's account is out of credit. [Your own key](own-key.md) lists the other messages.

## "Treg refused the key"

The message carries a status of 401 or 403. The key is wrong, was revoked, or came from a personal
sign-in, meaning a key made by signing in at [treg.to](https://treg.to) rather than a team API key. A
personal sign-in token also needs your team's name: add `TREG_ORG=your-team-slug` to `.env`. A fresh team
API key avoids that. Treg is the service Marmalade uses to ask each engine ([glossary](glossary.md)).

## Treg is out of credit, or is limiting how fast you ask

Treg bills each answer from the credit on your account. When it has run out, or Treg is slowing you
down, calls come back as errors that cost nothing. Marmalade stores each one as a failed answer, and after
three failures in a row it leaves that engine alone for the rest of the scan. The report then shows
"Failed in last scan" for the engine.

Add credit in your Treg account, or wait a few minutes if Treg was limiting you, then run `marmalade scan`
again that day. It asks only the questions that have no answer yet. Scanning fewer engines at a time
(`--engines`) or a sample (`--sample 10`) eases a rate limit.

## My visibility is 0% and I know I am mentioned

Check how the answers spell your name. Open a question in the report and read the answers.

- Add other spellings under `aliases` in `[brand]`, then run `marmalade rescore`. It re-reads every
  stored answer and costs nothing.
- A one-word name such as Linear is matched as written, Capitalised or in CAPITALS, and not in lower
  case, so the product is not confused with the ordinary word.
- A name of three letters or fewer has to match exactly.

## I share a name with another product

A namesake is a different company or product with the same name as yours. Answers about it are counted
as yours until you tell Marmalade about it. List it under `[[namesake]]` in
`marmalade.toml` with its domain and a phrase only it would get, then `marmalade rescore`.

## An engine shows "Failed in last scan"

- **Google AI Overviews and AI Mode** often show no AI answer for a question. Marmalade counts that as
  a result and does not retry it.
- Other engines get one more try when a call fails without being billed. After three failures in a row,
  an engine is left alone for the rest of that scan. Scan without it (`--engines`) and try it again later.
- Each answer is stored with what Treg billed for it, so the cost in the report is what you really paid.

## The scan stopped early

It reached `max_cost` in `marmalade.toml` ($2.00 in a new project). Raise the cap and run `marmalade scan`
again. A scan resumes within the same calendar day and asks only what is still missing, and the next day
starts a new one. `marmalade doctor` shows the estimate against
the cap and the number to set.

## The scan was interrupted

Every answer is stored as it arrives, so an error, a closed laptop or Ctrl-C keeps what was already
answered. A failed scan is one that stopped before every question had an answer, and until you finish it
`marmalade status` says the numbers are partial. Run the same command again that day to resume it. The
next day starts a new scan.

## "The draft did not come back in a usable shape"

`marmalade init --site` could not read the model's reply. Your project was still created from the home
page. Use `marmalade init --example` on a new folder, or `marmalade suggest` for a brief your own agent
can work from.

## The numbers jump around between scans

They do: the same question gets different answers on different runs. The report shows a noise band
next to visibility and marks small moves as within noise. More questions narrow the band most.
`marmalade scan --repeats 3` asks each one three times, which helps less: answers to one question tend to agree.

## A question never moves the score

A question that names you or a competitor is still asked but left out of the scores, because it is not a fair
test of who gets named. `marmalade doctor` counts them.

## "marmalade verify" says waiting

It needs at least six answers to the action's questions from days after the one you marked it shipped.
It also waits when visibility rose ten points but the rise is still inside the noise, when the new page has been
cited once (twice counts), or when there were no answers before it shipped to compare with. Keep scanning and run
it again. Technical actions have no questions, so `verify` skips them:
the site audit (`marmalade audit`) shows whether that fix took.

## The site audit says SKIP or "Could not check"

The site did not answer the audit with a normal page: it may be down, refuse requests it does not
know, or show a challenge page. A robots.txt, llms.txt or sitemap that answers with an error is a SKIP
too. Nothing skipped is judged and no action is written for it. Run the site audit (`marmalade audit`)
again later; some sites refuse every automated request.

## The site audit says the home page answered 404

The site lives in a subfolder: a GitHub Pages project at `you.github.io/tracker`, or one product on a bigger site.
Set `path` under `[brand]` in marmalade.toml (`path = "/tracker"`) and the audit reads the home page, `llms.txt`
and the sitemap there; robots.txt is still read at the host's root, where crawlers look for it. Citations and
your own cited pages then count under that path alone. Without a project, `marmalade audit you.github.io/tracker/`
(with the slash at the end) does the same for the free check.

## "is a private or local address, or does not resolve from this machine"

Marmalade reads public sites only, and it checks where a name points before it reads anything. On a machine
whose DNS is restricted, such as an agent's sandbox, a plain name is still allowed when the resolver treats
every name that way, and the page is read through the machine's proxy. If the message stays, check the
spelling: the name does not exist, or it points at a private address.

## Nothing arrives in Slack, Discord or Teams

Run `marmalade notify --test`. If it says no webhook is set, add `MARMALADE_SLACK_WEBHOOK=...`,
`MARMALADE_DISCORD_WEBHOOK=...` or `MARMALADE_TEAMS_WEBHOOK=...` to `.env`. If the channel refuses the
message, the URL is wrong or the webhook was removed: make a new one. The answers and the report are saved
before any channel is tried, so a webhook problem does not stop `marmalade run`. Steps: [slack.md](slack.md).

## The scheduled run on GitHub fails before it starts

A message about payments or a spending limit comes from GitHub Actions billing on your account, which
applies to private repos. Check Billing and plans in your GitHub settings.

## Starting over

Your data is one file, `marmalade.db`. Move it away and the next scan starts a fresh history.
`marmalade export` writes what you have as CSV first.

## On Windows

Marmalade is plain Python and installs the same way as elsewhere.

- **Install.** `pipx install marmalade-ai`, then `pipx ensurepath` and a new
  terminal if `marmalade` is not found. `py -m marmalade` works anywhere the package is installed.
- **The `.env` file.** Create a plain text file named `.env` in the project folder, next to `marmalade.toml`,
  with the line `TREG_TOKEN=your-key`. In Notepad, choose Save as, set "All files" as the type and type
  the name `.env`, or Windows adds `.txt`. In PowerShell, `Set-Content .env "TREG_TOKEN=your-key"` does it
  in one line.
- **Scheduling.** Cron and launchd do not exist on Windows, so use the GitHub Actions route in
  [schedule.md](schedule.md).
