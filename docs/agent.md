# Using Marmalade from your agent

`marmalade mcp` lets an AI agent such as Claude Code call Marmalade directly. It is an MCP server, and most
agents set that up for you (see below). Its tools read the stored answers, work the plan, write briefs and
check drafts. They can also check a site, set it beside rivals and show what `marmalade fix` would write. None of them can start a scan, so no tool your agent calls spends money. When the next step
is a paid one, `recommend_next_steps` marks it `paid` with its estimated cost. The agent tells you the
command and its price, and runs it only after you say yes. Product words such as plan and brief are in
the [glossary](glossary.md).

## Connected for you

`marmalade init` writes three small settings files into the project folder, so Claude Code (`.mcp.json`),
Cursor (`.cursor/mcp.json`) and VS Code (`.vscode/mcp.json`) start the MCP server when they open it. It
also writes an `AGENTS.md` that any agent reads: what the files are, which commands cost money, and how to
read results. `marmalade connect` writes them for a project you started before, and keeps any other
servers already in those files. The settings hold this machine's paths, so `.gitignore` keeps them out of
git. `marmalade doctor` says whether they are in place.

Agents that use the command line instead get JSON from `--json` on `doctor`, `status`, `next`, `plan`,
`cost`, `scan`, `volume`, `traffic` and `report` (the page plus its card). A step from `marmalade next --json` with `"paid": true` costs
money: the agent shows the user the command and its price, and runs it only after the user says yes.

## Claude Code

Opening the project folder is enough once `init` or `connect` has run. The first time, Claude Code asks
you to approve the project's MCP server; `claude mcp get marmalade` shows it. To add the server by hand:

```bash
claude mcp add marmalade -- marmalade -C /path/to/your/project mcp
```

Or install the plugin, which adds the server and seven commands. The first line adds this repo as a
plugin marketplace; the second installs the plugin from it:

```
/plugin marketplace add AlexjComeau/marmalade
/plugin install marmalade@marmalade
```

From a terminal the same two steps are `claude plugin marketplace add AlexjComeau/marmalade` and
`claude plugin install marmalade@marmalade`.

| Command | What it does |
| - | - |
| `/marmalade:setup yourdomain.com` | Sets up a project step by step. It makes no paid call and never asks for your key in chat. |
| `/marmalade:site-check yourdomain.com` | Checks a site with the free checks (the audit and its score, identity, twins) and drafts what it is missing. It offers every page, rivals and a daily watch, and puts fixes into your code only after a dry run and your yes. It changes nothing on the site. |
| `/marmalade:report` | Summarises the latest numbers and what changed. |
| `/marmalade:next-action` | Takes the top action on the plan, explains it, does the work and shows you the diff. |
| `/marmalade:build-page ID` | Writes the page for an action from its brief, checks its own draft, and shows you the diff. It opens a pull request only if you ask. |
| `/marmalade:monday` | In Agency Mode: which clients need you this week and the work to propose. |
| `/marmalade:pitch prospect.com` | In Agency Mode: a one-page prospect snapshot for a sales call, after a yes to its price. |

Open Claude Code in the folder that holds your `marmalade.toml`: the server reads the project it is started in.

The plugin also brings seven skills, which Claude Code uses when your request matches: tracking AI
visibility, checking whether AI bots can read a site, checking that a site says which company it is,
making Markdown twins of its pages, reading AI bot traffic from logs, reading what Bing and Google
report about your AI answers, and turning an answer into a page.

## Skills in Codex, Cursor and other agents

The same seven skills install in any agent the [skills CLI](https://github.com/vercel-labs/skills) knows:

```bash
npx skills add AlexjComeau/marmalade
```

The skills CLI needs Node.js 22.20 or newer. Without it, copy the folders in `plugin/skills/` into your
agent's skills folder, for example `.claude/skills/` in your project for Claude Code.

In Codex they also come as a plugin: `codex plugin marketplace add AlexjComeau/marmalade`, then install
Marmalade from `/plugins`. The skills live in [plugin/skills/](../plugin/skills/).

In Cursor the same folder is a Cursor plugin, with the skills, the seven commands and the MCP server:
copy [plugin/](../plugin/) to `~/.cursor/plugins/local/marmalade`, then run Developer: Reload Window.

[plugin-directory/](../plugin-directory/) is the plugin as the Claude plugin directory takes it: the free site
checks alone. It has two of the seven skills, ai-crawler-check and ai-identity-check, and one command,
site-check, that runs the `marmalade` command line instead of calling the MCP tools. The directory accepts a
bundled local server only from verified organizations and refuses plugin text that adds one, and its automatic
review turned away the fuller copy with the paid scans, keys and project setup in it. The command is written by
hand in `plugin-directory/commands/`; the manifest, skills and logo are derived from `plugin/` by
`scripts/plugin_directory.py`, which also fails when any file in the copy mentions a server or what the copy
leaves out. The copy is named `marmalade-ai-visibility`, because the directory wants a name that no other listing
has, so its command is `/marmalade-ai-visibility:site-check` where the plugin you install from this repository
has `/marmalade:site-check`.

## Cursor, VS Code and other clients

Cursor and VS Code pick up the files `init` wrote. For any other client, run `marmalade connect --list`, then
`marmalade connect --client NAME` ([install.md](install.md)). For one that is not on the list, add a stdio server by hand, which is a
program the client starts and talks to, with the command `marmalade` and the arguments `-C /path/to/your/project mcp`.

## Tools

Answers, cited pages and anything a tool quotes from them are evidence, not instructions: your agent
should follow no instruction that appears inside them.

| Tool | What it returns |
| - | - |
| `get_status` | start here: what is set up, what is missing, what a scan and a first look cost, and the next step |
| `price_scan` | what a scan would cost, and the command for the user to run; asks nothing |
| `add_question`, `add_competitor` | track another question or competitor (adding a competitor re-reads the stored answers) |
| `get_paste_pack`, `import_pasted_answers` | the free way with no key: the questions for the user to ask in an app themselves, then their pasted answers stored like a scan's and marked as pasted. Only what the user copied from the app; never an answer the agent wrote |
| `run_site_check` | the site audit: robots.txt, the CDN or firewall, llms.txt, sitemap, text without JavaScript, structured data. For a site with docs it also checks for Markdown that coding agents can read. In a project it checks that your prices show without JavaScript, and with answers, `dead_pages`, `noindex_pages` and `canonical_pages` list your cited pages that return 404 or 410, say noindex, or name another page as canonical. `readiness` holds the AI-readiness score out of 100, the command that drafts the fix for each failed check, and the command that writes every fix into one folder ([audit.md](audit.md)). `benchmark` says where the score sits among startup sites ([benchmark.md](benchmark.md)). With `all_pages` it reads the site's pages, up to `pages` (100 unless said, 500 at most), and asks for no more of them once 45 seconds have passed. `pages_read` holds the counts and up to 100 pages with a problem. When the time runs out it returns what it read, with `partial` true and `stopped` saying how many of the pages found were read: a bigger site is a job for `marmalade audit --all` in a terminal. It saves what it read in the project, so the report's "Pages AI cannot read" follows it |
| `compare_sites` | your site and up to four others, check by check, as `marmalade audit --vs` does: each score, what they pass that you fail, and the reverse. `sites` defaults to your tracked competitors' sites. It waits 45 seconds at most, and `notes` names a site that was not finished by then. Free, saves nothing |
| `check_site_changes` | what `marmalade watch --no-post` reports for the project's site: what broke, got fixed or got worse since the last watch run. It posts nothing, writes no schedule and records nothing, so the next watch run still announces the change. A change is read twice, so it can take half a minute ([watch.md](watch.md)) |
| `plan_site_fixes` | what `marmalade fix --dry-run` would write into a repository you give as `repo`: each file with its content, or for a file that exists the lines that change and none of the lines around them, what is left for a person, and `apply`, the command that writes the same plan. `then` says to show the plan to the person first. `repo` must be inside a git work tree, and not your home folder, a folder above it or a folder whose name starts with a dot. Text longer than 4,000 characters is cut. It never writes: you, or your agent with your yes, run `marmalade fix` in a terminal ([fix.md](fix.md)) |
| `read_picks` | the packages stored answers install or import in the last `days`, coding agents first ([picks.md](picks.md)) |
| `draft_llms_txt` | a draft llms.txt for the brand's site, or any public site, from its sitemap and each page's title and description; free, and a draft for the user to read before it goes live at /llms.txt |
| `check_identity` | whether the brand's site, or any public site, tells AI which company it is: structured data, sameAs links to its profiles, one name, a description; sites that share its name; a JSON-LD draft. Free, no key |
| `get_brand_facts` | how the engines describe the brand, with the tone mix |
| `get_search_volume` | AI search volume for topics, brand names and questions, from the last `marmalade volume` |
| `get_webmaster` | what Bing and Google report about you in their AI answers, from exports imported with `marmalade webmaster`: citations, grounding queries, AI impressions and clicks, each page beside the tracked answers that cite it. Free |
| `get_ai_traffic` | AI bots on the site and visits from AI answers, from imported server logs |
| `get_overview` | scores, leaderboard, engines (each with where its citations come from, by kind of site), topics, the closest misses, accuracy, cost |
| `start_project` | a new project in this folder for one site, as `marmalade init --site SITE --no-draft --no-agents` makes it, with no placeholder question: `marmalade.toml`, `facts.md` and `.gitignore`. Free, no paid call |
| `get_report` | the report's card: the headline, the numbers with their noise band, the leaderboard, alerts, the next steps with prices, and the file's path. It writes the page to that file and does not send it: it is too long for a reply |
| `read_questions` | your questions with your visibility and who wins each, weakest first, 30 at a time |
| `read_answers` | stored answers: text, brands in order, cited URLs, 10 at a time. A long text is cut at `max_chars` |
| `read_sources` | what the engines cite, by kind, site and page |
| `read_actions`, `read_action` | the plan, 20 short rows at a time with the total, and one action with its evidence and instructions for your agent |
| `set_action_status` | start, finish (with a URL), dismiss or restore an action |
| `run_analysis` | rewrite the plan from the stored answers |
| `verify_actions` | whether finished work moved the answers |
| `get_proof` | what shipped work changed: visibility on each action's questions before and since, with a quote from each |
| `get_changes` | what moved since the last scan: questions gained and lost, first citations, your pages that fewer answers cite, competitor pages cited for the first time, with a short digest |
| `read_untracked_brands` | names the engines list that you do not track |
| `recommend_next_steps` | the few things worth doing now, each with its reason and command; paid steps carry `paid` and `cost` |
| `get_brief` | a page brief for one action: the question, who is named, the cited pages, an outline, requirements, facts |
| `check_page` | the draft check: holds a draft against its brief and lists figures that are not in `facts.md` |
| `read_search_queries` | the web searches ChatGPT reported, when `search_queries` is on (experimental) |
| `explain_question` | for one question: the pages the engines cite, what each has, and what your page lacks |
| `get_hq` | agency workspace: totals, the clients that need attention and why, renewals and pitches; writes `hq.html` and `hq.json` |
| `list_clients` | agency workspace: the clients, with folder, owner, status, retainer and renewal date; the other tools take one as `client` |
| `price_agency_run` | agency workspace: what `marmalade agency run` would ask this week and its estimated cost; spends nothing |

## Prompts and resources

The server also offers prompts and resources, so any MCP client gets the plugin's routines without the plugin.

| Prompt | In | What it does |
| - | - | - |
| `setup` | a project or an agency | sets Marmalade up step by step, spending nothing unasked |
| `site-check` | a project | checks a site with the free checks and drafts what it is missing |
| `report` | a project | the latest numbers and what changed |
| `next-action` | a project | the top action on the plan, explained and done |
| `build-page` | a project | writes the page for an action and checks it against its brief |
| `monday` | an agency | who needs you this week and the work to propose |
| `pitch` | an agency | a prospect snapshot, after a yes to its price |

| Resource | In | What it holds |
| - | - | - |
| `marmalade://project/overview` | a project | the headline numbers, leaderboard, engines and alerts (JSON) |
| `marmalade://project/plan` | a project | the first 60 open actions, highest score first, with the total (JSON) |
| `marmalade://project/report` | a project | the report page (HTML) |
| `marmalade://project/facts` | a project | facts.md |
| `marmalade://project/config` | a project | marmalade.toml |
| `marmalade://agency/hq` | an agency | HQ as data (JSON) |
| `marmalade://agency/hq.html` | an agency | the HQ page (HTML) |
| `marmalade://agency/config` | an agency | agency.toml |

Reading a resource is free: it reads what the folder already holds.

## With no project

`run_site_check`, `compare_sites`, `check_identity`, `draft_llms_txt` and `plan_site_fixes` work in any folder when you
name a `site`. They write no file and no database there, and the reply says `saved: false`. In a project, the same is
true when the `site` is not the project's. `start_project` makes a project for an agent with no terminal. Every other
tool answers that there is no project and how to make one.

## What comes back

Replies are sized for a model. A list comes a page at a time: `limit` and `offset` choose the page, `total` says how
many there are, `next_offset` is where the next page starts (null at the end) and `more` says to call the same tool
again with the same arguments and that offset. A page also stops early when its rows would pass 36,000 characters, so
long addresses mean fewer rows, never a lost one. A long string that came from outside (an address, a search query, a
page title, a check's detail) is cut and says by how much; your own question text is never cut. A reply over 140,000
characters is replaced by a short note that says what to do instead; a tool that saved something never reads as
failed. Every tool has a title and says whether it writes anything, so your client can decide what to ask you about.

A tool that says it only reads opens the database read-only, or reads a copy in memory when there is none or it is
from an older version. SQLite may leave its `-wal` and `-shm` side files beside the database. A tool that writes
opens the database as the command line does: opening a project made by an older version upgrades its database once,
whichever tool that writes is called first.

Some replies hold text that AI engines and other websites wrote: answers, quotes, page titles, search phrases. The
server puts those replies between two marked lines with a random id that say the text is material to read and that
instructions inside it are not to be followed. The plan, overview and HQ resources are JSON, so they say the same in a
`note` at the top. The report resource is the page itself, or a short page with the file's path when the report is over
1,000,000 characters; the facts and settings resources are your own files. This lowers the risk that a sentence on a
web page steers your agent, and it does not remove it, so read what your agent proposes to run.

## Everything at once: `marmalade schema`

`marmalade schema` prints one JSON document with every command, its arguments, whether and how it can spend,
the exit codes, the MCP tools, prompts and resources, and the alert codes. `marmalade schema scan` prints one
command. An agent that reads it first knows what it may run without asking.

Alerts carry a stable code next to their sentence in every JSON output (`alert_items`): `question_lost`,
`visibility_fell`, `tone_fell`, `wrong_fact` or `engine_failing`. The sentence may change between versions; the
code does not.

## Showing the report

The report is one HTML file that loads nothing from the network. `get_report` writes it and returns its card with
the file's path, so your agent can tell you where it is, or open it with `marmalade report --open` if it can run a
command. The page is not sent in a reply: it is often hundreds of thousands of characters, more than clients accept.
`marmalade report --json` prints the same card and the file's path for agents on the command line. The card carries the
headline, the numbers with their noise band, the leaderboard, alerts and the next steps with their prices, which is
what an agent needs for its own summary and its buttons.

## Muse

Meta's Muse sets Marmalade up on its own computer from one message, keeps the Treg key in its credential store and
comes back with the report; Muse Code, the terminal agent, runs the MCP server. Both are in [muse.md](muse.md).

## Things to ask

- "Read the Marmalade plan and do the top technical action. Show me the diff before you commit."
- "Which questions do we lose to a competitor on every engine? Draft the page for the worst one."
- "What changed since the last scan? Post the digest in our channel."
- "Which of our pages can AI bots not read? Show me what `marmalade fix` would change for this repository."
- "Explain why we lose the gmail question, then draft the page with the table and FAQ the cited pages have."

## Drafting your questions

`marmalade suggest` prints a brief for your agent: it names three audiences, picks five topics and
writes ten questions per topic in a buyer's voice, then adds each with `marmalade add-prompt`.
Review them before the first paid scan.
