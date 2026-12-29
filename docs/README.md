# Documentation

Which guide suits you: a marketer starts with [your first ten minutes](quickstart.md) and the [FAQ](faq.md). A developer adds [scheduling](schedule.md) and the [command reference](commands.md). An AI agent reads [agent.md](agent.md) and the project's `AGENTS.md`.

**Start here**

- [Your first ten minutes](quickstart.md): four short paths, for a software company, a local business, an agency and an open-source project.
- [The runbook for AI agents](../AGENTS.md): the steps a coding agent follows to set Marmalade up for you, and what is free.
- [From an answer to a page](next-steps.md): what to do next, briefs, and checking a draft.
- [Questions people ask](faq.md)
- [When something goes wrong](troubleshooting.md)
- [Words Marmalade uses](glossary.md): Treg, Jev, competitor, the plan, visibility and the rest.

**Run it for real**

- [A report in Slack, Discord or Teams every day](slack.md)
- [Run it on a schedule, with no server](schedule.md)
- [The gate](gate.md): fail a pull request that makes the site worse for AI bots, held against a baseline in the repo, with a GitHub Action.
- [Using it from your agent](agent.md): the MCP server, tool by tool: what each returns, how replies are sized, what a tool writes and how outside text is marked. Also the Claude Code plugin and JSON output.
- [Add Marmalade to your agent](install.md): `marmalade connect --client NAME` for Codex, Gemini CLI, Zed and other agents, and install links.
- [Marmalade in Claude's desktop app](desktop.md): one file that adds it to the app, with no terminal. Built to the app's bundle format, and not yet installed in the app itself.
- [The views a chat app can draw](apps.md): what the MCP server draws, which apps say they draw it, and how to try it. Tried in a stand-in host, and not yet seen in a real app.
- [From Muse](muse.md): Meta's agent sets Marmalade up on its own computer from one message, with your key in its credential store; Muse Code runs the MCP server.
- [Your own key](own-key.md): start with the coding agent you already have (Claude Code, Codex, Gemini CLI), or ask models through OpenRouter or another router of your own, with no Treg key, and what each kind of answer does and does not measure.
- [The site audit and the AI-readiness score](audit.md): up to 20 checks, how the score is computed, the fix kit, every page, your rivals, a page to hand on, robots.txt, many sites at once and IndexNow.
- [The fixes, in your site's code](fix.md): `marmalade fix` writes the audit's drafts on a new git branch, only where nothing in the site's config puts their place in doubt. It never commits or pushes.
- [The watch](watch.md): the site audit compared with the last run: what broke, got worse or was fixed.
- [AI on your site](traffic.md): AI bots and visits from AI answers, read from your server logs.
- [Which packages AI picks](picks.md): what your stored answers install or import, coding agents first.
- [What Bing and Google report](webmaster.md): Bing's AI citations and grounding queries, and Search Console's AI impressions, from your own exports.
- [Does your site tell AI who you are?](identity.md): structured data, profile links, one name, and sites that share your name.
- [Markdown twins](twins.md): a plain Markdown copy of each page, from your build or your live site, with the setup for your host.
- [The report you can click](ui.md): `marmalade ui`, the report as a page on your own computer with the free jobs as buttons.
- [Did it work?](impact.md): the scans, your server logs and your analytics side by side, with an "AI assistants" channel for GA4.
- [Agency Mode](agencies.md): every client, a snapshot for each prospect, reports under your brand and HQ, from one folder.

**Reference**

- [Command reference](commands.md): every command and argument.
- [Configuration reference](configuration.md): every key in `marmalade.toml`, every file, every variable.
- [How the numbers are computed](scoring.md)
- [The benchmark](benchmark.md): the startup sites a score is compared with, and what the number does not mean.
- [Tab completion](completion.md): bash, zsh and fish.
- [The docs that match your version](docs-command.md): `marmalade docs` prints the guides that came with the version you are running.
- [How answers are graded, and how well](judging.md), with [the grader's report card](../evals/README.md): the labelled cases and the script that scores them.
- [Engines and what each costs](engines.md)
- [What the paid trackers cost](compare.md)
- [Other open source tools](alternatives.md): the trackers you can host yourself, and free tools for the site side.
- [How it is built](architecture.md): modules, the database, and the rules the code keeps.
