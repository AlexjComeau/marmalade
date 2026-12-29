# Privacy

Marmalade is a command-line program that runs on your machine. There is no Marmalade server, no account
with the authors and no telemetry: it sends nothing about you or your use of it to anyone. What it does
send, and when, is listed here. Keys and security reports are covered in [SECURITY.md](SECURITY.md).
Last reviewed 29 December 2026, for version 0.23.0.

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
- **Plain web requests**: to your own site, or the one you name (`audit`, `watch`, `fix`, `robots`, `identity`,
  `llms-txt`, `twins`, `gate`, `init --site`), to the sites you name or track with `audit --vs` or `audit --batch`,
  to the public pages the engines cite (`why`, `brief`, and `check` when you give it a URL), and to a draft URL you
  give `check`. `identity` also asks for the home pages of other sites that carry your name, to tell them from yours:
  your name under other endings, such as `.ai` and `.io`, and such sites among those your stored answers cite. These
  requests carry the address and a User-Agent, nothing else of yours. The User-Agent names Marmalade, except where
  Marmalade checks how your site answers an AI bot (the audit, and `twins --check`): those few requests carry the
  bot's name, or Python's own.
- **Bot address lists** (`traffic`, when it reads a log): the lists of addresses that OpenAI, Anthropic,
  Perplexity, Mistral, DuckDuckGo, Common Crawl, Amazon and Google publish for their bots are downloaded from
  those companies' own sites (Amazon's from amzndevresources.com). Your logs are not sent: the comparison is made
  on your machine. Each list is kept for a week in `marmalade.db`, and `--no-verify` downloads none.
- **Telling search engines** (`indexnow`): your key and the page addresses you give it, to api.indexnow.org.
- **Alerts**: the report message, and `watch`'s alerts about your site, to the Slack, Discord or Teams webhook
  URLs you set in `.env` or the environment, and nowhere else. Nothing is posted unless you set one.
- **On GitHub** (`watch --github`): the workflow it writes runs the watch on GitHub's machines and keeps what it
  saw in your repository's Actions cache.
- **Running the published package** (`connect --uvx`, an install link): the agent's settings then start the server as
  `uvx marmalade-ai mcp`, so uv downloads Marmalade from PyPI when it has no copy. An install link holds that command
  and the server's name, and nothing of yours: no folder, no key. The two web links go through a page on vscode.dev
  or kiro.dev. The desktop bundle carries Marmalade's own files and asks PyPI for nothing.
- **Your Treg key**: to treg.to only. Each Treg call also carries a tag that names Marmalade, so your Treg
  usage page can tell its calls apart.
- **Your router's key**: to the router's address only.

Treg's own policy covers what Treg receives, and each engine's policy covers what Treg passes on to it.
A router's policy covers what you send through it.
Marmalade adds no identifier of its own to any of these calls.

## What is stored, and where

In a project, what Marmalade keeps is in the project folder on your machine, in files you can open:

- `marmalade.toml`: your brand, competitors and questions.
- `facts.md`: the facts you wrote.
- `.env`: your Treg key and any webhook URL. When `marmalade start` writes it, the file is readable by
  your user alone on Mac and Linux, and `init` adds it to the project's `.gitignore`.
- `marmalade.db`: every answer in full, scores, the plan and its history.
- `briefs/`, `drafts/`, `marmalade-report.html` and, under a timer, `marmalade.log`.
- Agent settings: `.mcp.json`, `.cursor/mcp.json` and `.vscode/mcp.json` from `init` and `connect`, and with
  `connect --client NAME` the file that agent reads, such as `.codex/config.toml` or `.zed/settings.json`. They hold
  this machine's paths: where `marmalade` is installed and where the project is. For Goose, LM Studio, Cline and
  the Claude desktop app, which keep their settings in your home folder, `connect` writes nothing and prints the
  lines to add. With `--client` it writes no agent settings when the project folder is your home folder.
- `marmalade-overview.html`, in the folder where you ran `marmalade overview`: it reads the project folders on your
  machine and sends nothing.

Some commands write elsewhere on your machine:

- `fix` changes files inside the repository you name, and records what it did in that repository's git folder
  (`.marmalade-fix.json` beside the files outside git). It reads your live site and sends your code nowhere. In a
  project it also records the IndexNow key in `marmalade.db`.
- `watch` outside a project keeps what it saw in `.marmalade-watch.json`, in the folder where you ran it. It
  holds no webhook address.
- `audit --html`, `--csv` and `--kit` write the files you ask for.
- The agent tool `start_project` writes `marmalade.toml`, `facts.md` and `.gitignore` into the folder the MCP server
  was started in. It writes over no file that is there, and refuses your home folder.
- With no project folder set, the desktop bundle runs in a folder named `Marmalade` in your home folder, and makes it
  if it is not there.

The figures a score is compared with ship inside the package. The comparison is made on your machine, and
nothing is sent for it.

`marmalade traffic` reads your own server logs on your machine and keeps only daily counts: the day, the
bot or source, the path, hits and errors. It stores no IP addresses and nothing about individual visitors.

`marmalade doctor` also looks for what would give a coding agent the wrong Marmalade. It reads your PATH and runs
`--version` on the first other `marmalade` it finds there. It reads the version of Marmalade's own skills and plugin
in your agents' folders (`~/.claude`, `~/.agents`, and `.claude` and `.agents` in the project and the folders above
it, up to the repository's root), and Marmalade's own entry in the project's agent settings files. It writes nothing
and sends nothing. `MARMALADE_NO_AGENT_CHECKS=1` turns these checks off.

If you run the GitHub Actions workflow with `MARMALADE_PAGES` on, the report and the badge file become
public web pages, and a live badge in your README means shields.io reads that badge file.

## Your choices

- Delete the project folder and what Marmalade stored for the project is gone. The files listed above that live
  elsewhere stay until you delete them. Treg keeps its own usage records under your Treg account, as its terms
  describe.
- Take an engine out of `engines` and nothing goes to it. `judge = false` stops grading. `run --no-slack`
  skips the alert for one run; remove the webhook line from `.env` to stop them.
- The MCP server and the plugins use the same commands, so this page covers them too: none of their tools
  sends anything beyond what is listed above.

## Questions

Open an issue at <https://github.com/AlexjComeau/marmalade/issues>. For a security problem, use a private
advisory as [SECURITY.md](SECURITY.md) describes.
