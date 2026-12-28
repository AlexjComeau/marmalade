---
description: Set up Marmalade in this folder, step by step, without spending anything unasked
argument-hint: "[your domain]"
---

Set up Marmalade here for the site `$ARGUMENTS` (ask me for the domain if none was given).

Terms: Marmalade asks AI engines one of three ways: a coding agent on my machine (Claude Code, Codex or
Gemini CLI, on my own plan, no key), a router key of my own, or Treg (treg.to) for the apps buyers use, paid
per answer with its key in `.env`. A first look is a small first scan: 10 questions on my coding agent, or on
ChatGPT, Google AI Overviews and Perplexity for about 5 cents with a Treg key.

1. Run `marmalade --version`. If the command is missing, tell me the install line
   (`pipx install marmalade-ai`, which needs Python 3.12 or newer) and wait
   for me to run it.
2. Run `marmalade init --site <domain> --no-draft`. It makes no paid call: it reads my home page and creates
   the project here, with `marmalade.toml`, `facts.md` and the agent settings. Never ask me to paste a Treg key
   into this chat. For the apps' own answers, tell me to put `TREG_TOKEN=...` in a `.env` file in this folder
   myself, or to run `marmalade start <domain>` in my own terminal, where it asks for the key with the typing
   hidden and saves it to `.env`. With no key, the first look can run on my coding agent (step 7).
3. If I already track questions somewhere else, ask me for the export and run
   `marmalade add-prompt --from FILE`. Each question is a `[[prompt]]` entry in `marmalade.toml`.
4. Read `marmalade.toml` and `facts.md`. Propose five competitors and five topics, with five wordings per
   topic in this order: names my niche (the platform, ecosystem, place or kind of customer I serve) and
   asks which product to use; a specific case of the same need; a "best" or comparison wording; a
   chat-style wording of 12 to 20 words; a how-to question with no product in mind. A first look asks the
   first two wordings of each topic, so they must come first. Give each question a topic and an intent:
   `problem`, `shortlist`, `choosing`, `versus` or `checking_you`. No question may name my brand or a
   competitor. Show me the list and wait for my edits.
5. Add each approved competitor with `marmalade add-competitor "<name>" --domain <domain>` and each
   approved question with `marmalade add-prompt "<question>" --topic "<topic>" --intent <intent>`. The
   first one removes the placeholder question `init` wrote. Add them one command at a time, not by editing
   `marmalade.toml` with a script.
6. Run `marmalade doctor --json` and tell me what one scan and a first look will cost, and anything it
   lists under notes.
7. Stop and tell me the first-look command from `doctor` and its cost. Run it only if I say yes. With no
   key, offer the first look on my coding agent instead: 10 questions on my own plan, at no charge, with
   `marmalade run --sample 10 --engines claude_code` (or `codex`, `gemini_cli`). Run it once, and only if I
   say yes. If an answer names my own tools or files, tell me. When it is done, suggest /marmalade:report,
   and /marmalade:site-check for the free checks of my site.

Before there is a project, the site checks (`run_site_check`, `check_identity`, `draft_llms_txt`) already work on any
site you name. The other Marmalade MCP tools need the project from step 2. If you have no terminal to run it in,
call `start_project` with the domain instead: it makes no paid call, and you can go on from step 4 with
`add_competitor` and `add_question`.
