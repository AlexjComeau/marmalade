# Privacy

Marmalade is a command-line program that runs on your machine. There is no Marmalade server, no account
with the authors and no telemetry: it sends nothing about you or your use of it to anyone. What it does
send, and when, is listed here. Keys and security reports are covered in [SECURITY.md](SECURITY.md).
Last reviewed 11 December 2026, for version 0.13.0.

## What leaves your machine, and when

Nothing leaves until you run a command that needs it. Each line names the command.

- **Scans** (`scan`, `run`, a first look): each question, which may name your brand and competitors, with
  the country and language it is asked in, to Treg (treg.to), which passes it to the AI engine you chose. With grading on
  (the default; `judge = false` in `marmalade.toml` turns it off), the question, the answer, your brand and
  competitor names and domains, and your facts file go to Treg's judge tool.
- **Demand** (`volume`): your topics, brand names and questions, to DataForSEO through Treg.
- **Setup from a website** (`init --site`, `start`): your domain and product name, in one Perplexity call
  through Treg. With `start --engine` (no key), your domain, product name and home page description go to
  that coding agent on your machine instead, and so to its maker under your own plan.
- **A first draft** (`draft`): the page brief and your facts file, to Claude through Treg. With `--engine
  claude_code`, `codex` or `gemini_cli` they go instead to that program on your machine, which uses your own
  account with its maker.
- **Coding agents as engines** (`claude_code`, `codex`, `gemini_cli` in `engines`): your questions go to
  that program on your machine, so to its maker under your own plan, not through Treg.
- **A router of your own** (`api:MODEL` in `engines`): each question, the model's name, and your country when
  web search is on, go to the router you set (OpenRouter unless `[router]` names another), on your own key and
  not through Treg. With no Treg key and an OpenRouter key, the grading details above go to OpenRouter instead.
- **Plain web requests**: to your own site (`audit`, `init --site`), to the public pages the engines cite
  (`why`, `brief`, and `check` when you give it a URL), and to a draft URL you give `check`. These requests
  carry the address and a User-Agent that names Marmalade, nothing else of yours.
- **Alerts**: the report message, to the Slack, Discord or Teams webhook URLs you put in `.env`, and
  nowhere else. Nothing is posted unless you set one.
- **Your Treg key**: to treg.to only. Each Treg call also carries a tag that names Marmalade, so your Treg
  usage page can tell its calls apart.
- **Your router's key**: to the router's address only.

Treg's own policy covers what Treg receives, and each engine's policy covers what Treg passes on to it.
A router's policy covers what you send through it.
Marmalade adds no identifier of its own to any of these calls.

## What is stored, and where

Everything is in the project folder on your machine, in files you can open:

- `marmalade.toml`: your brand, competitors and questions.
- `facts.md`: the facts you wrote.
- `.env`: your Treg key and any webhook URL. When `marmalade start` writes it, the file is readable by
  your user alone on Mac and Linux, and `init` adds it to the project's `.gitignore`.
- `marmalade.db`: every answer in full, scores, the plan and its history.
- `briefs/`, `drafts/`, `marmalade-report.html` and, under a timer, `marmalade.log`.
- `marmalade-overview.html`, in the folder where you ran `marmalade overview`: it reads the project folders on your
  machine and sends nothing.

`marmalade traffic` reads your own server logs on your machine and keeps only daily counts: the day, the
bot or source, the path, hits and errors. It stores no IP addresses and nothing about individual visitors.

If you run the GitHub Actions workflow with `MARMALADE_PAGES` on, the report and the badge file become
public web pages, and a live badge in your README means shields.io reads that badge file.

## Your choices

- Delete the project folder and everything Marmalade stored is gone. Treg keeps its own usage records under
  your Treg account, as its terms describe.
- Take an engine out of `engines` and nothing goes to it. `judge = false` stops grading. `run --no-slack`
  skips the alert for one run; remove the webhook line from `.env` to stop them.
- The MCP server and the plugins use the same commands, so this page covers them too: none of their tools
  sends anything beyond what is listed above.

## Questions

Open an issue at <https://github.com/AlexjComeau/marmalade/issues>. For a security problem, use a private
advisory as [SECURITY.md](SECURITY.md) describes.
