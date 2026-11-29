# Security

## Your keys

Your Treg key is read from the `TREG_TOKEN` environment variable, or from a `.env` file in the project
folder, and sent only to `treg.to`. A call to Treg never follows a redirect to another address. The one
place Marmalade writes the key is that `.env` file, when you type it into `marmalade start`: the typing
stays hidden, and on Mac and Linux the file is made readable by your user alone. Marmalade never prints
it. Keep the key out of `marmalade.toml` and out of git: `marmalade init` and `marmalade start` add
`.env` to the project's `.gitignore`. The Slack webhook URL is handled the same way and is sent only to
Slack. Only `TREG_*` and `MARMALADE_*` lines are read from `.env`.

## What leaves your machine

- Each question, your country and language, to Treg, which passes them to the engine.
- For grading (on by default, `judge = false` turns it off): the question, the answer, the brand names and domains, and your facts file, to Treg's judge tool, which runs Jev.
- With `marmalade init --site`: your domain and product name, in one Perplexity call through Treg.
- With `marmalade volume`: your topics, brand names and questions, to DataForSEO through Treg.
- Plain web requests to your own site (`audit`, `init --site`) and to the public pages the engines cite
  (`why`, `brief`, and `check` when you give it a URL).
- The Slack message, to Slack, when you have set a webhook.

There is no account with the authors and no telemetry. `marmalade traffic` reads your server logs on
your machine and sends nothing anywhere.

## What comes in

`marmalade.db` holds the full text of every answer. Treat it like any other working data.

Answers and cited pages are written by other people. Marmalade reads cited pages only from public web
addresses and does not follow a redirect into a private network. When their text is quoted in a brief
or an action, it is marked as evidence, and an agent is told to follow no instruction inside it. The
report escapes everything it prints.

The MCP server has no tool that spends money or sends anything outside your machine, apart from the
plain page reads above.

## Supported versions

Fixes go into the latest release. Upgrade with `pipx upgrade marmalade-ai` before you report a problem.

## Reporting a problem

Open a private security advisory on this repository, from the Security tab:
https://github.com/AlexjComeau/marmalade/security/advisories/new. Please do not open a public issue for a
security problem.
