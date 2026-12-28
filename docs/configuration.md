# Configuration reference

A project is a folder. Everything Marmalade knows about it is in these files. Product words such as Jev, the
plan and a brief are defined in [glossary.md](glossary.md).

| File | What it is | Who writes it |
| - | - | - |
| `marmalade.toml` | Your brand, competitors, engines and questions | You (`marmalade init` starts it) |
| `facts.md` | What is true about your product, for the accuracy check and for briefs | You |
| `.env` | Your keys. `init` adds it to the project's `.gitignore` | You |
| `marmalade.db` | Every answer, the plan, the site check, AI search volume and AI traffic from your logs (SQLite) | Marmalade |
| `marmalade-report.html` | The report | `marmalade report`, `marmalade run` |
| `marmalade-report.md` | A shorter cut: the headline numbers, the leaderboard and the plan | `marmalade report --md` |
| `briefs/ID.md`, `briefs/ID.json` | Page briefs | `marmalade brief` |
| `AGENTS.md` | What the project is and which commands cost money, for any AI agent | `marmalade init`, `marmalade connect` |
| `.mcp.json`, `.cursor/mcp.json`, `.vscode/mcp.json` | MCP settings for Claude Code, Cursor and VS Code. Kept out of git. `connect --client` writes [files for other agents](install.md) | `marmalade init`, `marmalade connect` |
| `export/*.csv` | The numbers, the plan and every stored answer as CSV | `marmalade export` |
| `marmalade.log` | Output of scheduled runs | cron or launchd |

## marmalade.toml

### `[brand]`

| Key | Default | Meaning |
| - | - | - |
| `name` | required | Your product's name, as answers write it |
| `domain` | none | Your site's host, such as `acme.com`. A scheme, path or port is dropped. Needed to count citations and to run `marmalade audit` |
| `path` | none | When only part of the site is yours, such as `"/tracker"` for a GitHub Pages project at `you.github.io/tracker`, or `"/acme/tracker"` for a repo on `github.com`. Citations and own pages then count under that path alone, and the site audit reads the home page, `llms.txt` and the sitemap there (robots.txt stays the host's). Without a project, `marmalade audit you.github.io/tracker/` checks the same |
| `aliases` | `[]` | Other spellings an answer might use, such as `["Acme CRM", "AcmeCRM"]` |
| `niche` | `[]` | The platform, place or kind of customer you serve, as buyers write it, such as `["Shopify"]` or `"Palantir Foundry"`. The report splits your numbers between the questions that name it and the rest. `marmalade init --site` drafts it. When it is empty, see [the niche split](scoring.md#the-niche-split) |
| `packages` | `[]` | The packages you ship, each name as it is installed, with no version, such as `["quillbase", "@quillbase/sdk"]`. List the import name too when it differs. [`marmalade picks`](picks.md) uses it to mark which picks are yours; a name can belong to one brand only |

### `[[competitor]]` (repeat for each competitor)

| Key | Default | Meaning |
| - | - | - |
| `name` | required | The competitor's name |
| `domain` | none | Its site. Pages on it are grouped as competitor sites in the sources |
| `path` | none | Only this part of its site counts as its own, such as `"/en/products/viewpoint"`, for a vendor with several products. Without it, every page on the vendor's site counts as a citation of this competitor. `marmalade add-competitor NAME --domain SITE --path PATH` writes it |
| `aliases` | `[]` | Other spellings |
| `packages` | `[]` | The packages this competitor ships, written as under `[brand]` |

After you add a competitor or an alias, `marmalade rescore` re-reads every stored answer. It asks nothing.

### `[scan]`

| Key | Default | Meaning |
| - | - | - |
| `engines` | `["chatgpt", "gemini", "perplexity"]` if the key is missing | Which engines to ask. `init` writes six: those three plus `aimode`, `overview` and `copilot`. Claude is the seventh and stays off unless you add `"claude"`. `"claude_code"`, `"codex"` and `"gemini_cli"` are the coding agents on your machine, and `"api:MODEL"` is a model on a router of your own, see `[router]` |
| `country` | `"US"` | Two-letter country, sent to ChatGPT, Gemini, Claude and the two Google engines. `marmalade init --site` sets it from the home page when the site says where it sells (its address, its locale or its domain ending). A question can set its own, see [Several countries](#several-countries) |
| `language` | `"en"` | Language for the two Google engines, and the language of the report unless `[report] language` says otherwise. A question can set its own |
| `max_cost` | `2.00` | Dollars. The cap on one scan: a call starts only while what the scan has spent, plus the estimates of the calls under way, plus its own estimate fits under it, and no single call may cost more than the smaller of $0.25 and the cap (Treg enforces that). A call that costs more than its estimate is still paid for, so a scan can end a little over the cap: by at most the number of workers (4) times the gap between a call's price and its estimate, a few cents at most. A refused key or Ctrl-C stops new calls and keeps what was paid for |
| `facts` | `"facts.md"` | The facts file |
| `repeats` | `1` | Ask each question this many times per scan, 1 to 5 |
| `judge` | `true` | Every scan grades its answers with [Jev](judging.md), about $0.0001 an answer; `false` turns it off (`--no-judge` skips one scan) |
| `search_queries` | `false` | Experimental. Ask ChatGPT's tool for the web searches it ran. Costs about $0.0008 more an answer and was empty in our checks |

### `[report]`

| Key | Default | Meaning |
| - | - | - |
| `url` | `""` | Where you publish the report, if anywhere. The Slack message links to it |
| `title` | `""` | A line under the report's heading, such as the client's name. `marmalade overview` labels the client with it |
| `language` | `""` | The language of the report's labels and sentences: `en`, `es`, `fr`, `de`, `pt`, `ja` or `zh`. Empty means `[scan] language`, so a project that asks in French gets a French report. Answers, your questions and the plan's actions stay as they are |
| `search_value` | `0` | Optional: what one AI search on your topics is worth to you, such as the value of a customer times the share of searchers who become one (a $2,000 customer at 1 in 1,000 gives `2`). With search volume from `marmalade volume`, the report's "Openings, by size" shows each topic's searches at stake times this number, to rank openings, not as revenue. A negative number counts as 0 |
| `currency` | `"$"` | The sign shown with `search_value` |
| `goals` | `[]` | Optional: the pages that mean a win, such as `["/thank-you", "/signup/done"]`, or a prefix ending in `*` (`"/app/*"`). `marmalade traffic` then counts the visitors who arrive from an AI answer and reach one within 7 days, each visitor once, credited to the last assistant they came from. Visitors are matched by address and browser within one import: people sharing a connection can merge, and an arrival in an earlier file only counts when both files are imported together, so read it as an estimate. Logs imported before goals were set need importing again |
| `goal_value` | `0` | Optional: your own figure for what reaching a goal page is worth, so the report and `marmalade traffic` show an estimate in money. It is not tracked sales |

### `[router]` (optional)

For engines named `api:MODEL`: models asked through a router of your own, with no Treg key. Leave the table out to
use OpenRouter with the key in `OPENROUTER_API_KEY`. [Your own key](own-key.md) is the guide.

| Key | Default | Meaning |
| - | - | - |
| `base_url` | `"https://openrouter.ai/api/v1"` | The router's address: OpenRouter, or any address that speaks the OpenAI chat format. It must be https, except for `localhost` |
| `key_env` | `"OPENROUTER_API_KEY"` | The name of the variable that holds the key. Never the key itself. `TREG_TOKEN` and `MARMALADE_` variables are refused |
| `search` | `true` | Offer each model web search, with your country. It is OpenRouter's own feature and is not asked for on another router. `false` asks each model from what it knows |
| `est` | `0.03` with search, `0.002` without, `0` on this machine | Dollars per answer, for the price shown before a scan. What is stored is what the router billed |
| `surface` | `"api"` | `"app"` labels the router's engines as apps, without "(API)". Only for a gateway that returns what the AI apps themselves show: Marmalade cannot check it |

### `[treg]`

| Key | Default | Meaning |
| - | - | - |
| `tag` | `"marmalade"` | A label sent with each call, so the spend is easy to find in your Treg usage |

### `[[namesake]]` (optional, repeat as needed)

For a different product with the same name as yours: answers about that one are left out of your numbers.

| Key | Meaning |
| - | - |
| `name` | What to call the other product in the report |
| `domain` | Its site. An answer that cites it and not you is taken to be about it |
| `terms` | Phrases only the other product would get, such as `["smart bulbs"]` |

### `[[prompt]]` (repeat for each question)

| Key | Default | Meaning |
| - | - | - |
| `text` | required | The question, the way a buyer types it |
| `topic` | `"General"` | A group for the report's topic table |
| `persona` | `"newcomer"` | Who is asking. One of the five in [Question types](#question-types) |
| `intent` | none | The buyer's stage. One of the five in [Buyer stages](#buyer-stages) |
| `audience` | none | The kind of buyer, in your own words |
| `country` | `[scan] country` | Two letters, such as `"DE"`: the country this question is asked in. The same words in two countries are two questions |
| `language` | `[scan] language` | Two letters, such as `"de"`: the language it is asked in |
| `paused` | `false` | `true` keeps the history and stops asking |

A mistake in this file ends in one sentence that names it. Each question is a `[[prompt]]` entry, and
`marmalade add-prompt` appends one without opening the file.

Questions that name you or a competitor, and questions with the persona `names_competitor` or `names_you`,
are asked and stored but not scored.

#### Several countries

A second market does not need a second folder. Give a question its own `country` (and `language` when it is
asked in another language) and it goes to the engines as a buyer there; every other question follows `[scan]`.
The same words can be tracked once per country, so a question written for the US and again with
`country = "DE"` is two questions with their own answers, and `marmalade add-prompt "..." --country DE`
appends one. With questions in more than one country the report gains a "By country" table, a country chip on
each question, a country toggle in the Questions table's filter bar, and its first line names every market.
Each stored answer carries the country it was asked in. The plan's actions are by question text, so an action
for a page covers that question in every country. `marmalade volume` asks about one country at a time
(`--country DE`); a run replaces the last one.

#### Question types

The `persona` key says who is asking. It is a label stored with each answer. Only the last two types change
the scores.

| Type | What it means |
| - | - |
| `newcomer` | Someone new to the category, asking in plain words. The default |
| `shopper` | Someone comparing options to buy. `init` and the starter packs use it |
| `expert` | Someone who knows the field and asks in its own terms |
| `names_competitor` | A question with a competitor's name in it. Asked and stored, not scored |
| `names_you` | A question with your name in it. Asked and stored, not scored |

#### Buyer stages

The `intent` key says where the buyer is in choosing a product. The report breaks your numbers down by it.

| Stage | What it means |
| - | - |
| `problem` | The buyer has a problem and has not thought of a product yet |
| `shortlist` | The buyer is collecting options |
| `choosing` | The buyer is about to pick one |
| `versus` | The buyer compares two products head to head |
| `checking_you` | The buyer looks up your brand before deciding |

## Keys and other environment variables

Marmalade reads these from the environment, and from `.env` in the project folder when they are not
already set. Only lines that start with `TREG_` or `MARMALADE_` are read from `.env`, and the line for your
router's key: `OPENROUTER_API_KEY`, or the variable `[router] key_env` names.

| Variable | Needed for | Meaning |
| - | - | - |
| `TREG_TOKEN` | Every paid call through Treg | Your Treg key |
| `OPENROUTER_API_KEY` | Engines named `api:MODEL` | The key for a router of your own. `[router] key_env` can name another variable |
| `TREG_ORG` | Personal sign-in tokens only | Your Treg team's name |
| `MARMALADE_SLACK_WEBHOOK` | Slack | A Slack incoming-webhook URL |
| `MARMALADE_DISCORD_WEBHOOK` | Discord | A Discord channel webhook URL |
| `MARMALADE_TEAMS_WEBHOOK` | Microsoft Teams | A Teams Workflows webhook URL |
| `MARMALADE_CLAUDE_MODEL` | Rarely | The model name sent to the Claude engine. Default `claude-sonnet-4-6` |

## facts.md

Plain statements, one per line: what the product is, plan names and prices, the trial, what it does not
do. Three uses: grading flags answers that contradict it, `marmalade brief` copies it into every
brief as the only facts a writer may use, and `marmalade check` lists figures in a draft that are not in it.
