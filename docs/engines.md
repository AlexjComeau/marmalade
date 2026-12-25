# Engines

The seven engines a buyer uses are each one tool in the catalog of [Treg](https://treg.to), the service Marmalade
uses to ask them. One Treg key calls them all, with no provider account to open. Two more kinds of engine need no
Treg key: the coding agents on your own machine, asked through their own commands, and any model on a router of
your own, such as OpenRouter ([your own key](own-key.md)).

| Engine | In `marmalade.toml` | Treg tool | Estimate used | Measured per answer |
| - | - | - | - | - |
| ChatGPT | `chatgpt` | [`cloro.ai-search.chatgpt.scrape`](https://treg.to/catalog/endpoints/cloro.ai-search.chatgpt.scrape) | $0.0028 | $0.0028 |
| Gemini | `gemini` | [`cloro.ai-search.gemini.scrape`](https://treg.to/catalog/endpoints/cloro.ai-search.gemini.scrape) | $0.0024 | $0.0024 |
| Perplexity | `perplexity` | [`perplexity.web.answer.low`](https://treg.to/catalog/endpoints/perplexity.web.answer.low) | $0.002 | $0.0016 to $0.002 |
| Google AI Mode | `aimode` | [`litescrape.google.serp.ai_mode`](https://treg.to/catalog/endpoints/litescrape.google.serp.ai_mode) | $0.00015 | $0.0001 |
| Google AI Overviews | `overview` | [`litescrape.google.serp.ai_overview`](https://treg.to/catalog/endpoints/litescrape.google.serp.ai_overview) | $0.00015 | $0.0001 |
| Copilot (Bing) | `copilot` | [`serpapi.x.bing-copilot`](https://treg.to/catalog/endpoints/serpapi.x.bing-copilot) | $0.015 | $0.015 |
| Claude | `claude` | [`dataforseo.x.ai-optimization-claude-llm-responses-live`](https://treg.to/catalog/endpoints/dataforseo.x.ai-optimization-claude-llm-responses-live) | $0.065 | $0.055 |
| Claude Code | `claude_code` | none: the `claude` command on your machine | $0 | your Claude plan, not Treg (about $0.18 of API-equivalent per question on 29 November 2026) |
| Codex | `codex` | none: the `codex` command on your machine | $0 | your OpenAI plan, not Treg |
| Gemini CLI | `gemini_cli` | none: the `gemini` command on your machine | $0 | your Google plan, not Treg |
| Any model on your own router | `api:MODEL` | none: [your router](own-key.md), on your own key | $0.03 with web search, $0.002 without | $0.027 to $0.029 for `openai/gpt-5-mini` with two searches, $0.005 for `perplexity/sonar`, on 2 December 2026 |
| AI search volume | `marmalade volume` | [`dataforseo.x.ai-optimization-ai-keyword-data-keywords-search-volume-live`](https://treg.to/catalog/endpoints/dataforseo.x.ai-optimization-ai-keyword-data-keywords-search-volume-live) | $0.012 a call | $0.0114 for 14 phrases |
| Grading with [Jev](judging.md) (on by default) | every scan | [`openrouter.ai-judge.decide`](https://treg.to/catalog/endpoints/openrouter.ai-judge.decide) | $0.0001 an answer | about $0.00004 to $0.0001 |

"Estimate used" is what `marmalade doctor`, `marmalade cost` and the price line before a scan multiply
by. "Measured" is one real question per engine on 26 November 2026; every one came in at or below its
estimate. Prices are Treg's and can change: see [treg.to/pricing](https://treg.to/pricing). Treg reports what each call cost, and Marmalade stores
that amount with the answer, so `marmalade report` shows what you really spent.

## Getting a key

1. Sign in at [treg.to](https://treg.to) and create an API key for your team.
2. Put `TREG_TOKEN=...` in a `.env` file in your project folder, or export it in your shell.
3. `marmalade doctor` confirms it is set and prices your scan.

If your token is a personal sign-in token and not a team key, also `export TREG_ORG=<your-team-slug>`.

You sign up and pay at Treg. Marmalade has no account of its own. On 26 November 2026 a new verified Treg
account got $1.00 of free credit, about twenty first looks. A first look is a small first scan: 10
questions on ChatGPT, Google AI Overviews and Perplexity, about 5 cents.

## Things worth knowing

- **Google sometimes shows no AI answer.** For AI Overviews and AI Mode that counts as a result, and
  Marmalade does not retry it. The report's engine table files it under "Failed in last scan" even though
  nothing went wrong. The reason, "no AI answer shown", is stored with the answer and returned by the
  `get_changes` tool.
- **A failed call gets one more try** after the main pass, when it was not billed. An engine that fails
  three calls in a row is left alone for the rest of the main pass. If its second tries also miss three
  times in a row, they stop too.
- **What is still unanswered is stored as failed.** Running the scan again later that day asks it again.
- **Every answer is stored as it arrives.** An error, a refused key or Ctrl-C keeps what was already
  answered, and the same command later that day asks only what is missing.
- **Claude costs more than the other six engines together:** about 6.5 cents an answer against about
  2.2 cents for all six. It is off by default. Add `"claude"` to `engines` if you want it.
- **Your own coding agents can be engines.** Add `"claude_code"`, `"codex"` or `"gemini_cli"` to `engines` and every
  question also goes to that agent's command on your machine (`claude -p`, `codex exec` or `gemini -p`), run in an empty
  folder so no project's instructions shape the answer. Claude Code also gets a clean start (`--safe-mode` and
  `--strict-mcp-config`, on versions that have them), so your own instructions, memory, plugins, hooks and MCP
  connectors stay out of the answer. A developer tool can then see whether coding agents recommend
  it. Nothing is billed through Treg: each answer uses your own plan with that agent and takes ten seconds or more.
  `MARMALADE_CLAUDE_CODE_ARGS`, `MARMALADE_CODEX_ARGS` and `MARMALADE_GEMINI_ARGS` in `.env` add flags, such as a model.
  A local agent runs in an empty folder with a short environment: its own sign-in variables, never your Treg key,
  webhook addresses or other `MARMALADE_*` settings, because it reads answers and pages other people wrote. Marmalade
  does not limit the agent's tools; when the questions could carry instructions, give it a read-only mode through those
  flags, such as `MARMALADE_CLAUDE_CODE_ARGS=--disallowedTools Bash,Edit,Write`.
  Grading goes through Treg. With no Treg key and an OpenRouter key (`OPENROUTER_API_KEY`), it goes through OpenRouter
  in its place, and the price line says so. With neither key, a scan of coding agents alone goes on without grading
  and says so. Claude Code was run for real on 29 November
  2026; Codex and Gemini CLI follow the flags their help pages document (Codex 0.172, Gemini CLI 0.71) and were not run
  with an account here, so tell us if your version answers differently.
- **A router of your own can be an engine.** Name a model as `api:` and its name at the router, such as
  `"api:perplexity/sonar"`, and the questions go to it on your own key. The answers are API answers, which differ from what
  the apps show, so the report lists them apart. [Your own key](own-key.md) has the setup, the cost and the limits.
- **`max_cost`** in `marmalade.toml` caps a scan. No call starts unless its estimate still fits under the cap.
- **ChatGPT's own searches are experimental and off.** Treg's ChatGPT tool has a field for the web searches
  ChatGPT ran before answering. On 26 November 2026 it came back empty on three questions out of three,
  and asking for it costs two more credits ($0.0036 an answer in place of $0.0028). `search_queries = true`
  under `[scan]` turns it on; when the field is filled, the report gains a "What ChatGPT searched for" section.
- **Setup from a site is one Perplexity call.** `marmalade init --site` makes a single call, capped at 10 cents.
  Two real runs on 26 November cost $0.0043 and $0.0020.
- **Country and language** are set in `[scan]` (`country = "US"`, `language = "en"`), and a question can
  carry its own for another market (`country = "DE"` on that `[[prompt]]`). The country goes to ChatGPT,
  Gemini, Claude and the two Google engines, and the language to the two Google engines. The Perplexity and
  Copilot tools take neither.

Treg has many other tools behind the same key. To give your agent all of them, add
`https://treg.to/mcp/` as a connector. Treg's own notes on go-to-market work are at
[treg.to/gtm-engineering.md](https://treg.to/gtm-engineering.md).
