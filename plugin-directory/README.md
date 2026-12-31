# Marmalade AI Visibility

Marmalade shows which brands ChatGPT, Gemini, Perplexity, Google's AI answers, Copilot and Claude name for your
buyers' questions, whether AI bots can read your site, and which pages to write next. This plugin gives Claude seven
skills and seven commands that work through the `marmalade` command line: they run it in your project folder and
read its `--json` output.

Its commands start `/marmalade-ai-visibility:`.

## Try it

- "Can AI crawlers read my-site.com?" This one is free and needs no account and no key.
- "Which AI bots visited my site this month? My server logs are in ~/logs."
- "Which brands does AI name when buyers ask about my category?" Claude sets up a project and gives the price of a
  first scan before anything is spent.

## What it runs

Every skill and command here runs one program, `marmalade`: the command line of the open-source `marmalade-ai`
package on PyPI. Its source is in this repository, under the MIT licence. It needs Python 3.12 or newer and nothing
else: it has no dependencies.

Claude does not install it for you. It shows the install line and waits for you to run it:

```bash
pipx install marmalade-ai
```

For a single check with nothing installed, a skill may use `uvx --from marmalade-ai marmalade ...`, which needs
[uv](https://docs.astral.sh/uv/), downloads the same package into uv's cache and runs it.

This plugin has no hooks, no scripts and no background process, and it asks for no tools to be approved ahead of
time. Every instruction in it is in this folder's files. None is fetched from anywhere.

## What it changes on your machine

- **A project folder you choose.** `marmalade.toml`, `facts.md`, `.env`, `marmalade.db`, `briefs/`, `drafts/` and
  the report file. Delete the folder and what Marmalade stored for the project is gone.
- **Your keys.** A key goes in the project's `.env`, which you write yourself or fill in from your own terminal with
  the typing hidden. Claude is told never to ask for a key in the chat. Your Treg key goes to treg.to only, and your
  router's key to the router's address only.
- **Your site's repository, only when you ask.** `marmalade fix --repo DIR` writes files such as `robots.txt` and
  `llms.txt` into the repository you name, on a new git branch. It never commits or pushes. Claude runs it with
  `--dry-run` first and shows you what it would write.
- **A daily schedule, only when you ask.** `--cron` and `--windows` print lines for you to add. `--launchd` and
  `--github` write one file each, and Claude asks you first. Nothing is switched on for you.

## What leaves your machine

Marmalade runs on your machine. There is no Marmalade service, no account with the authors and no telemetry. The
skills and commands here run the `marmalade` command line, and what that sends depends on the command:

- **A site check** (`audit`, `identity`, `twins`, `llms-txt`, `robots`): plain web requests to the site you name.
  They carry the address and a User-Agent, nothing else of yours.
- **Bot traffic** (`traffic`): it reads the server logs you point it at, on your machine, and does not send them.
  It downloads the address lists that OpenAI, Anthropic, Perplexity, Mistral, DuckDuckGo, Common Crawl, Amazon and
  Google publish for their bots, and keeps counts for each bot and page, never a visitor's address.
- **A brief or a draft check** (`why`, `brief`, `check`): plain web requests to the public pages the answers cite.
- **A scan, search volume or a first draft** (`scan`, `run`, `volume`, `draft`): paid, and run only on your yes.
  Your questions, your brand and your competitors' names go to the coding agent on your machine, to the router you
  set, or to Treg (treg.to), which passes them to the AI engine you chose, or to DataForSEO for search volume. A
  draft also sends the page's brief and your facts file.

Everything Marmalade keeps is in the project folder on your machine. The full list of what is sent and stored is in
[PRIVACY.md](https://github.com/AlexjComeau/marmalade/blob/main/PRIVACY.md).

## How this folder is made

The skills are the same seven as the `plugin/` folder of this repository. The commands in `commands/` are written by
hand. Everything else here is derived from `plugin/` by `scripts/plugin_directory.py`: edit `plugin/`, then run the
script.
