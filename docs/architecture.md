# How it is built

Marmalade is one Python package with no dependencies outside the standard library. It needs Python 3.12
or newer. This page is for people who want to read or change the code. Product words such as Jev and the
plan are defined in [glossary.md](glossary.md).

## The path of one question

1. `config.py` reads `marmalade.toml` and opens `marmalade.db`.
2. `scan.py` lists what has not been asked today, and asks it on a small thread pool.
3. `engines.py` makes each call, through Treg, a coding agent's command or a router of your own, and turns the reply into text and cited URLs.
4. `score.py` finds which tracked brands the text names, and in what order.
5. `scan.py` writes each answer as it arrives and commits it. Only the main thread writes to the database.
6. `metrics.py` computes every number from the stored rows, on demand. Nothing is cached.
7. `research.py` turns the rows and the site check into the plan.
8. `report.py`, `notify.py` and `mcp.py` present it. `build.py` turns one action into a brief.

## Modules

| Module | What lives there |
| - | - |
| `cli.py` | Every command is declared once in `COMMANDS`. The parser, `--help` and `docs/commands.md` are generated from it; `_main` is the short dispatcher and each command is one `_cmd_` handler |
| `services.py` | What the command line and the MCP server share: the report and its card, the status and doctor data, the site audit text and the site argument, so the two never drift |
| `config.py` | The config dataclass, the `.env` reader, the SQLite schema, its migrations and the schema version (`pragma user_version`); the file is opened in write-ahead mode with a ten-second wait for a second writer |
| `engines.py` | One entry per engine in `ENGINES`; `request` builds the call, `extract` reads the reply, `judge` grades an answer |
| `scan.py` | What to ask, the spend cap, one retry for failures, storing answers, `rescore` |
| `score.py` | Name matching, source kinds, which questions are scored, names in lists |
| `metrics.py` | Scores, leaderboard, trend, sources, the change feed, alerts, the noise band |
| `research.py` | The site check, the five finders that write the plan, `verify`, and `why` |
| `build.py` | `next`, `brief`, `draft` and `check` |
| `report.py` | The HTML report, the shorter Markdown cut, CSV export |
| `overview.py` | One page across several project folders |
| `i18n.py`, `languages/` | The report's text in six languages: one table per language, looked up by the English text |
| `notify.py` | The Slack, Discord and Teams messages |
| `schedule.py` | The GitHub workflow, the launchd job, the cron line and the Windows task |
| `draft.py` | Setup from a website |
| `demand.py` | AI search volume for topics, brand names and questions: one paid call for up to 1,000 phrases |
| `traffic.py` | AI bots and visits from AI answers, read from server logs; nothing leaves the machine |
| `connect.py` | The MCP settings for Claude Code, Cursor and VS Code, and the project's AGENTS.md. `connect --client` sets up [other agents](install.md) |
| `packs.py`, `packs/` | Starter question packs |
| `mcp.py` | The MCP server: JSON-RPC over stdio |
| `demo.py` | The made-up project |

## The database

Three tables. Lists and objects are stored as JSON text.

**`answers`**: one row per question, country, engine, day and repeat. A database from before answers carried a
country is rebuilt on first open, and its rows get the project's `[scan] country`.

| Column | Meaning |
| - | - |
| `day`, `prompt`, `engine`, `rep` (`prompt` holds the question) | Together they are unique. `rep` is 0 unless you scan with repeats |
| `topic`, `persona` | Copied from the config at scan time |
| `answered` | 1 when the engine returned an answer, 0 when it failed or showed none |
| `text` | The full answer |
| `brands` | JSON list of tracked brands named, in order of first mention |
| `urls` | JSON list of cited URLs, tracking parameters removed |
| `queries` | JSON list of web searches the engine reported, when asked for |
| `cost` | Dollars billed for this answer, as reported by Treg or by your router |
| `via` | JSON object for an answer from a router of your own: the `model` that answered, the `provider` that served it, whether web `search` was offered and how many `searches` ran. Empty for every other engine |
| `grade` | JSON object from Jev: `model`, `mention` (chance the answer means each brand), `tones`, `recommended`, `tone`, `others` (`rival`, `partner` or `other` for each untracked name), `wrong_fact`, `wrong_product`, `wrong_lines` (the lines of `facts.md` that scored over 0.30 as contradicted, each with its chance) and `facts_asked`, `odds` (every option's probability for tone, the pick and untracked names); `error` for a failed call; `confused_with` for a namesake you listed |

**`actions`**: the plan. `id` is a short hash of the kind and its subject, so the same finding keeps the
same id from one `analyse` to the next and its status survives.

| Column | Meaning |
| - | - |
| `kind` | `write`, `fix`, `technical`, `outreach` or `community` |
| `title`, `why`, `handoff` | The step to take, one sentence on why, and the instructions for your agent (`handoff` in the code) |
| `prompts`, `target`, `evidence` | The questions it should move, the page it concerns, and the answers behind it |
| `score` | Rank. Roughly the share of answers the action touches, weighted by kind |
| `status` | `open`, `doing`, `pitched`, `shipped`, `worked`, `no_change`, `skipped`, `stale` |
| `baseline` | Visibility on its questions over the 30 days up to the day it was marked shipped, for `verify` |

**`site`**: the latest site check, one row per check.

**`demand`**: one row per phrase and kind (topic, brand, question): the latest volume, twelve months of
history as JSON, the country and the day it was checked. Written by `marmalade volume`.

**`traffic`**: one row per day, kind (`bot` or `referral`), name and page: requests and errors. Importing
a log replaces the days it covers, so reading the same file twice never double counts.

## Rules the code keeps

- **An agent cannot spend money.** No MCP tool makes a paid call. Paid calls happen only on the command
  line, from `scan`, `run`, `start` (after a yes), `init --site`, `volume` and `draft`, and each prints its
  cost first.
- **A scan stays inside `max_cost`.** A call starts only when the spend so far, the estimates of the
  calls under way and its own estimate all fit under the cap. Treg is also told that no single call may
  cost more than the cap.
- **An answer is stored the moment it is paid for.** An error, a refused key or Ctrl-C keeps everything
  already answered, and the same command later that day asks only the rest.
- **One odd reply never stops a scan.** A reply in an unexpected shape is recorded as a failed call.
- **Text from outside is data.** Answers and cited pages are quoted in briefs as evidence, and the agent
  is told to follow no instruction inside them. Cited pages are read from public addresses only.
- **A failed call is kept, with its reason,** so a broken engine can be told from one that had nothing to say.
- **Costs are the amounts Treg reported.** Scores are counts of stored answers.
- **A question that names a tracked brand is never scored,** for you or for a competitor.
- **Tests never touch the network.** Anything that would cost money is given a stand-in.

## Tests

```bash
python3 scripts/verify.py
```

That is the one command to run. For the tests it runs `python3 -m unittest discover -s tests`, and it also
checks the generated files, runs ruff and pyright, and builds the wheel and runs it from a clean environment.
`--only tests` runs just the tests.

Every test builds its own project in a temporary folder, usually from the demo.
`tests/test_hardening.py` holds the cases that came out of code review: odd replies, dropped
connections, config mistakes, hostile pages. To add an engine, add
an entry to `ENGINES`, a branch in `request` and `extract`, and its reply shape in
`tests/test_marmalade.py`.

## Measured on 10,000 answers

Measured on 2 December 2026 on a Mac14,9 (Apple M2 Pro, arm64), Python 3.13.0. The project is the demo with
its answers replaced by 10,000 made-up ones over 120 days. Each step is the median of three runs.

| Step | Median |
|---|---|
| `metrics.compute(conn, cfg, 90)` | 899 ms |
| `report.render(m, research.plan(conn), None)` | 10 ms |
| `metrics.changes(conn, cfg)` | 30 ms |
| `research.find(conn, cfg, 90)` | 842 ms |
| `config.db(folder)`, opening the database | 0.2 ms |

Every query the report, `changes` and a resumed scan run on `answers` starts with `day`, so each one uses the
unique index on `(day, prompt, country, engine, rep)`. None reads the whole table. The time goes to scoring
and counting in Python, not to SQLite.

Run it again with `python3 scripts/bench.py`.
