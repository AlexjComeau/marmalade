# Marmalade

Find out which brands AI recommends to your buyers.

Marmalade is an open source AI visibility tracker, an alternative to Profound, Peec AI and Jam. It asks ChatGPT,
Gemini, Perplexity, Google AI Mode, Google AI Overviews, Copilot and Claude the questions your buyers ask, and
records which brands each answer names and cites. Then it turns the answers into a ranked plan of pages to write
or fix, with a brief for each page and a check of your draft.

It runs on your machine and keeps every answer in one SQLite file. Start with no key: Claude Code, Codex or
Gemini CLI on your machine drafts your project and answers a first look, on the plan you already have. For the
apps buyers use, a [Treg](https://treg.to) key reaches all of them with one bill, per answer: about $4.80 a
month for 50 questions on six engines once a week. An OpenRouter key works too. There is no Marmalade account
and no telemetry.

```bash
pipx install marmalade-ai
marmalade audit yoursite.com   # free: can AI bots read your site?
marmalade start yoursite.com   # your coding agent or a key, your competitors and questions, a first look
```

- [Read the full README](https://github.com/AlexjComeau/marmalade#readme)
- [Your first ten minutes](https://github.com/AlexjComeau/marmalade/blob/main/docs/quickstart.md)
- [No Treg key: your coding agent or OpenRouter](https://github.com/AlexjComeau/marmalade/blob/main/docs/own-key.md)
- [What leaves your machine](https://github.com/AlexjComeau/marmalade/blob/main/SECURITY.md)
- [What the paid trackers cost, compared](https://github.com/AlexjComeau/marmalade/blob/main/docs/compare.md)
- [Every command](https://github.com/AlexjComeau/marmalade/blob/main/docs/commands.md)

MIT licensed. Python 3.12 or newer, no other dependencies.

<!-- mcp-name: io.github.AlexjComeau/marmalade -->
