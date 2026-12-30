# Marmalade for the Claude plugin directory

The same seven skills as the `plugin/` folder of this repository, and seven commands that work through the
`marmalade` command line alone: they run it in the project folder and read its `--json` output. Install the
command with `pipx install marmalade-ai`.

This copy is named `marmalade-ai-visibility`, so its commands start `/marmalade-ai-visibility:`.

The commands in `commands/` are written by hand. Everything else here is derived from `plugin/` by
`scripts/plugin_directory.py`: edit `plugin/`, then run the script.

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
