---
description: Set up Marmalade in this folder, step by step, without spending anything unasked
argument-hint: "[your domain]"
---

Set up Marmalade here for the site `$ARGUMENTS` (ask me for the domain if none was given).

Terms: Marmalade asks AI engines one of three ways: a coding agent on my machine (Claude Code, Codex or
Gemini CLI, on my own plan, no key), Treg (treg.to) for the apps buyers use, paid per answer with its key in
`.env`, or a router key of my own. A first look is a small first scan: 10 questions on my coding agent, or on
ChatGPT, Google AI Overviews and Perplexity for about 5 cents with a Treg key.

1. Run `marmalade --version`. If the command is missing, tell me the install line
   (`pipx install marmalade-ai`, which needs Python 3.12 or newer) and wait
   for me to run it.
2. Run `marmalade start <domain> --no-input`. It makes no paid call and asks no coding agent; it prints the
   next command and its price. With no key, it names a coding agent it found on this machine: tell me to run
   `marmalade start <domain> --engine claude_code` (or `codex`, `gemini_cli`) in my own terminal, where it asks
   before each step. Never ask me to paste a Treg key into this chat. If I want the apps' own answers, tell
   me to put `TREG_TOKEN=...` in a `.env` file in this folder, or to run `marmalade start <domain>` in my own
   terminal, where it asks for the key with the typing hidden and saves it to `.env`.
3. If I want to choose the competitors and questions myself, set up by hand: run
   `marmalade init --site <domain> --no-draft`, which is free. If I already track questions somewhere
   else, ask me for the export and run `marmalade add-prompt --from FILE`. Each question is a `[[prompt]]`
   entry in `marmalade.toml`.
4. Read `marmalade.toml` and `facts.md`. Propose five competitors and five topics, with five wordings per
   topic in this order: names my niche (the platform, ecosystem, place or kind of customer I serve) and
   asks which product to use; a specific case of the same need; a "best" or comparison wording; a
   chat-style wording of 12 to 20 words; a how-to question with no product in mind. A first look asks the
   first two wordings of each topic, so they must come first. Give each question a topic and an intent:
   `problem`, `shortlist`, `choosing`, `versus` or `checking_you`. No question may name my brand or a
   competitor. Show me the list and wait for my edits.
5. Add each approved competitor with `marmalade add-competitor "<name>" --domain <domain>` and each
   approved question with `marmalade add-prompt "<question>" --topic "<topic>" --intent <intent>`. Then
   delete the placeholder question `best tool for the job you do` from `marmalade.toml` (its whole
   `[[prompt]]` block). Deleting that block by hand is fine. Do not add questions with a script.
6. Run `marmalade doctor --json` and tell me what one scan and a first look will cost, and anything it
   lists under notes.
7. Stop and tell me the first-look command from `doctor` and its cost. Run it only if I say yes. When it
   is done, suggest /marmalade:report.

If the Marmalade MCP tools fail because this folder is not a project, step 2 or 3 has not run yet. Run it
first.
