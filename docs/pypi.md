# Marmalade

Find out which brands AI recommends to your buyers.

Marmalade is an open source AI visibility tracker, an alternative to Profound, Peec AI and Jam. It asks ChatGPT,
Gemini, Perplexity, Google AI Mode, Google AI Overviews, Copilot and Claude the questions your buyers ask, and
records which brands each answer names and cites. Then it turns the answers into a ranked plan of pages to write
or fix, with a brief for each page and a check of your draft.

It runs on your machine and keeps every answer in one SQLite file. The engines are reached through
[Treg](https://treg.to), a service that gives you one key and one bill for all of them. You sign up and pay
there, per answer: about $4.80 a month for 50 questions on six engines once a week. There is no Marmalade
account and no telemetry. With an OpenRouter key, or a coding agent such as Claude Code, it can also ask with no
Treg key.

```bash
pipx install marmalade-ai
marmalade audit yoursite.com   # free: can AI bots read your site?
marmalade start yoursite.com   # your key, your competitors and questions, then a first look; asks before it spends
```

- [Read the full README](https://github.com/AlexjComeau/marmalade#readme)
- [Your first ten minutes](https://github.com/AlexjComeau/marmalade/blob/main/docs/quickstart.md)
- [Your own key: OpenRouter or a coding agent, with no Treg key](https://github.com/AlexjComeau/marmalade/blob/main/docs/own-key.md)
- [What leaves your machine](https://github.com/AlexjComeau/marmalade/blob/main/SECURITY.md)
- [What the paid trackers cost, compared](https://github.com/AlexjComeau/marmalade/blob/main/docs/compare.md)
- [Every command](https://github.com/AlexjComeau/marmalade/blob/main/docs/commands.md)

MIT licensed. Python 3.12 or newer, no other dependencies.

<!-- mcp-name: io.github.AlexjComeau/marmalade -->
