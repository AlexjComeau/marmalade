# Changelog

## Unreleased

- The copy of the plugin for the Claude plugin directory, `plugin-directory/`, is now named `marmalade-ai`, as the
  Python package is, and its commands start `/marmalade-ai:`. The directory wants a name that no other listing has.
  The plugin in `plugin/`, the one you install from this repository, keeps the name `marmalade` and its
  `/marmalade:` commands. [docs/agent.md](docs/agent.md)

## 0.23.1

- The desktop bundle no longer needs a setting before it can start. Its project folder is now optional: with none
  set, Marmalade keeps its files in a folder named `Marmalade` in your home folder, which it makes if it is not there.
  Claude's app leaves a bundle switched off while a required setting is empty and does not ask for it, which is what
  happened with 0.23.0: the install finished and nothing else did. If your 0.23.0 is switched off, switch it on once
  on the app's Extensions page, because the app keeps that through an update. A folder you already set is kept.
  Version 0.23.0 was installed in the app on a Mac on 29 December 2026 with its folder set by hand, where it started
  and ran a site check. The start with no folder set has been tried outside the app only, and nothing has been tried
  in the app on Windows. [docs/desktop.md](docs/desktop.md)

## 0.23.0

- The agent server's replies are sized for an agent. A long list comes a page at a time, with its total and the call
  that gets the next page: `read_actions` gives the plan as 20 short rows, `read_questions` 30 questions and
  `read_answers` 10 answers. `get_report` returns the report's numbers and the path of the page it wrote, and no
  longer sends the page. A long text that came from a website or an AI answer is cut and says by how much, and your
  own questions never are. On the demo project (`marmalade demo`), the report tool's reply went from about 248,000
  characters to under 10,000, and the plan's from about 10,500 to under 6,000.
  [docs/agent.md](docs/agent.md#what-comes-back)
- The free site checks work for an agent in any folder, with no project. `run_site_check`, `compare_sites`,
  `check_identity`, `draft_llms_txt` and `plan_site_fixes` take a `site`, and where the folder has no project for that
  site they save nothing and say `saved: false`. A new tool, `start_project`, makes a project for an agent with no
  terminal: it reads the home page and writes `marmalade.toml`, `facts.md` and `.gitignore`. It makes no paid call,
  writes over no file that is there, and refuses your home folder and a folder directly under the disk's root.
  [docs/agent.md](docs/agent.md#with-no-project)
- The server says what it is when an agent connects: what Marmalade does, that no tool spends money, and which tool to
  start with. In a folder with no project it says so and names what works there. Every tool has a title and says
  whether it writes anything. One that says it only reads now opens your project's database read-only, where a first
  call could create or upgrade it before. SQLite may leave its `-wal` and `-shm` side files beside the database after
  such a read, and the `.gitignore` of a new project names them.
- Text that AI engines and other websites wrote comes back between two marked lines, each with a random id, which say
  it is material to read and that instructions inside it are not to be followed. This lowers the risk that a sentence
  on a web page steers your agent. It does not remove it, so read what your agent proposes to run.
- `marmalade connect --client NAME` writes the MCP settings for more agents. Copilot CLI, Codex CLI, Gemini CLI,
  opencode, Zed, Kiro, Devin CLI, Antigravity CLI and Amp each get a settings file in your project, in the place and
  format the agent's documentation gives, and a file that is there keeps its other servers. A file with comments and
  an existing Codex `config.toml` are left as they are, with the lines to add printed. For Goose, LM Studio, Cline and
  the Claude desktop app, which keep their settings in your home folder, it prints what to add and writes nothing
  there. `--list` names every agent, `--client all` takes them all, and `--uvx` has the entry run the published
  package through uv, with no install. `--json` prints what was done as data, and `marmalade connect` now works in an
  agency workspace too. [docs/install.md](docs/install.md)
- Install links, in the formats VS Code, Kiro, Cursor, LM Studio and Goose document: two to follow and four to paste
  into a browser's address bar. Each adds a server that runs `uvx marmalade-ai mcp`, so it needs uv, and names no
  project folder. You add yours afterwards, or `start_project` makes a project in the folder the agent picked.
  [docs/install.md](docs/install.md#install-links)
- `marmalade docs` prints the guides that came with the version you are running, so you and your agent do not follow
  instructions written for another one. `marmalade docs` lists them, `marmalade docs audit` prints one, `marmalade
  docs runbook` is AGENTS.md, and `--search WORD` finds a word. It needs no project, no key and no network.
  [docs/docs-command.md](docs/docs-command.md)
- `marmalade doctor` says when your agent would get the wrong Marmalade: another version of `marmalade` first on your
  PATH, a Marmalade skill or Claude Code plugin older than the command, or an agent settings file in the project that
  names a command this machine does not have or opens another folder. It reads every settings file `marmalade connect`
  can write and names the command that writes each one again. `--json` carries the notes as `agent_checks`, and
  `MARMALADE_NO_AGENT_CHECKS=1` turns them off.
  [docs/troubleshooting.md](docs/troubleshooting.md#marmalade-doctor-has-a-note-about-your-agent)
- With a real question, no key and no coding agent on the machine, `marmalade status` and `get_status` offer the free
  way first: `marmalade paste` gives your questions to ask in an AI app by hand. A project with no question yet is
  told to add some, with `marmalade suggest` or `marmalade add-prompt`, and not to scan. `marmalade next` and
  `recommend_next_steps` still lead with the paid first look, and name the paste pack in its reason.
- `marmalade start` asks nothing when Cursor's agent, Copilot CLI or opencode runs it, or when `AI_AGENT` is set, as
  it already did for Claude Code, Codex and Gemini CLI.
- Views inside a chat app. For an app that says it draws MCP Apps pages, `run_site_check`, `get_report` and
  `read_actions` also send a small page: the score and what to fix first, your numbers with their noise band and the
  leaderboard, and the plan as cards with buttons that mark an action doing, skipped or shipped, with Undo. The page
  works in light and dark and loads nothing from the network, and an app that does not draw such pages gets the reply
  it got before. The views were built to the published spec and tried in a stand-in host. They have not yet been seen
  in a real app. [docs/apps.md](docs/apps.md)
- A bundle for Claude's desktop app: `marmalade-VERSION.mcpb`, one file attached to the GitHub release, for adding
  Marmalade to the app with no terminal. Its one setting is the project folder. Paid scans and anything else that
  needs a key stay in a terminal. The file is built to the app's published bundle format, and its server starts and
  lists its tools in a test. It has not yet been installed in the app itself. [docs/desktop.md](docs/desktop.md)
- `server.json` in the repository describes the server in the MCP Registry's format, and a check keeps its version
  level with the package's.
- Ten eval cases for the plugin are in `evals/plugin/`, in the form `claude plugin eval` reads. A test checks their
  shape. They have not been run yet. [evals/plugin/README.md](evals/plugin/README.md)
- For code that calls the tools: `read_actions`, `read_questions`, `read_answers`, `verify_actions`,
  `read_search_queries` and `list_clients` returned a bare list, and each now returns an object: the rows under
  `actions`, `questions`, `answers`, `results`, `queries` or `clients`, with `total`, `shown`, `offset`, `next_offset`
  and `more`. A reply that holds text from AI engines or other websites has three content blocks, an opening line, the
  JSON and a closing line: the JSON is the middle one. `get_report` takes no `html` and never sends the page: it has
  `how_to_show`, `report` is the path of the file it wrote, and a call that still passes `html` gets `page_not_sent`.
  `get_proof` sends 10 rows of `timeline` and 10 `diffs` a page with `total` and `next_offset`, where it sent every
  row and up to 25 `diffs`. `read_actions` with an unknown `status` is an error, and its rows are `id`, `kind`,
  `status`, `score`, `title`, `why` and the next `command`: `target` and `prompts` are in `read_action`.
  `read_answers` cuts each `text` at `max_chars`, 2,000 unless you say, and `text_cut` says how much was left out.
  `verify_actions` rows are `id`, `title`, `result`, `shipped`, `before`, `after`, `answers_since` and `note`:
  `cited_since`, `noise`, `why` and `needed` are gone. New: `limit` and `offset` on the paged tools, `brief_file` from
  `get_brief`, `site` on `run_site_check`, `saved` and `saved_note` from a site check that kept nothing, `left_out`
  from `price_agency_run`, and the `start_project` tool. For a client that declares the MCP Apps extension, the
  replies of `run_site_check`, `get_report` and `read_actions` also carry `structuredContent`, whose first key is
  `note`, and `_meta`. `get_overview`, `get_changes`, `get_report` and `get_status` cut their longer lists (10 to 40
  rows) and put the count beside each as `KEY_total`, and rows of `read_answers`, `read_questions` and `get_proof` cut
  their inner lists the same way. `read_sources`, `read_picks`, `get_webmaster`, `get_ai_traffic`, `get_search_volume`
  and `get_hq` send a page where they sent every row. `verify_actions` lists every shipped action on every call, with
  `counts`. The plan resource is an object with at most 60 short rows, and the plan, overview and HQ resources start
  with a `note`. An unknown tool name, or `arguments` that is not an object, is a JSON-RPC error where it was a result
  marked `isError`. A reply's text is JSON with no spaces and real characters, where it had spaces and ASCII escapes.
- Fixes: a control character in a name read from a home page no longer writes a `marmalade.toml` that will not load
  (`init --site`), `marmalade connect` no longer writes through a link that leads out of the project and says a
  sentence where a folder or a read-only file in the way gave a traceback, `init` and `start` leave a `.gitignore`
  that is such a link alone and say so, `init` says a sentence where a `.gitignore` that is not UTF-8 gave a
  traceback, and the server answers a protocol version it does not know with the newest one it speaks.

## 0.22.0

- `marmalade fix` puts the audit's drafted fixes into your site's own code, on a new git branch: robots.txt, llms.txt,
  llms-full.txt, the IndexNow key, the identity JSON-LD and the pull request check, each only where nothing in your
  config puts its place in doubt. Where something does, it writes nothing there and says why, and `--root DIR` names
  the folder your site serves. A new Next.js, Astro, Vite, Nuxt, SvelteKit, Docusaurus, Jekyll or plain HTML project
  gets them placed as it is. A monorepo, and a served folder that is not there yet (`static/` in a new Hugo site),
  need `--root` or the folder first. It never commits or pushes. `--dry-run` shows every change first, and `--undo`
  takes back the last run, leaving what you changed since. It gives the score now and an estimate of the score once
  the changes are live. [docs/fix.md](docs/fix.md)
- `marmalade audit SITE --all` reads the pages your sitemap lists (500 of them, or up to 5,000 with `--pages`), or
  follows your links when there is no sitemap, and names the pages AI bots cannot read or will not use, with the
  reason. When a site says "too many requests" it waits and slows down, and it lists what it could not read apart from
  what is wrong. `--csv FILE` writes one row for each page, and `--json` carries them under `pages_read`. The score
  does not change. [docs/audit.md](docs/audit.md#every-page)
- `marmalade audit SITE --vs RIVAL` sets your site beside up to four others, check by check, and lists what they pass
  that you fail, with the command that drafts your fix when there is one, and what you pass that they fail. In a
  project, `--vs` with no sites takes your competitors' sites and reads each with its `path`. It names each site as it
  finishes and gives up on a slow one after three minutes. [docs/audit.md](docs/audit.md#your-score-beside-others)
- Under the score, the audit says what share of startup sites scored lower. Of 4,375 sites named in Y Combinator's
  public company directory, 4,143 could be scored, and the middle score was 88. The counts ship inside the package
  with no site named in them, your score is compared on your machine and nothing is sent.
  [docs/benchmark.md](docs/benchmark.md)
- `marmalade audit SITE --html` writes the audit as one page to hand to a colleague or a client: the score, what holds
  it down, every check with the command that drafts its fix, and with `--all` or `--vs` the page list or the rival
  table. It runs no script, fetches nothing and is in English. `--open` shows it.
  [docs/audit.md](docs/audit.md#a-page-to-hand-on)
- `marmalade watch SITE` runs the free audit, compares it with the last run and says what broke, got worse or was
  fixed. It reads a change twice before it counts, and posts only to the Slack, Discord or Teams webhooks you set.
  Exit code 2 means an alert. `--cron`, `--launchd`, `--windows` and `--github` print or write a daily schedule and
  switch nothing on. [docs/watch.md](docs/watch.md)
- `marmalade picks` lists the packages your stored answers install or import, coding agents first. With your names in
  `packages` under `[brand]` and `[[competitor]]`, it also shows what was picked, question by question, when yours was
  not. It asks nothing and sends nothing. [docs/picks.md](docs/picks.md)
- In a project, the report now shows where your audit score sits among startup sites, the pages AI cannot read after
  an `audit --all`, what AI answers install, and when `marmalade watch` last looked and what changed last.
- Some sites' audit scores change with this version, because the audit reads them more accurately. The next four
  points say which rules changed.
- robots.txt is read the way crawlers read it, after RFC 9309 and Google's documentation: `*` and `$` work, the
  longest rule wins and `Allow` wins a tie, a group has to name the whole bot, and repeated groups are joined.
  `audit`, `robots` and `fix` share the one reading. A robots.txt that answers 401 or 403 is asked for once more the
  way an answer bot asks, and one that still answers so is read as no rules, as crawlers read it. A robots.txt that
  nobody could read leaves the checks on what it says as "could not check", not a pass or a fail.
- A home page that only forwards is judged on the page it forwards to. `none` in a robots meta tag counts as
  `noindex`, a tag inside an HTML comment no longer counts and a robots meta tag in the body does, an `X-Robots-Tag`
  line naming any crawler other than Googlebot, Bingbot or a bot that answers questions no longer counts against the
  page, and a canonical naming `index.html` of the same folder is not another page.
- Sitemaps are found as `sitemap-index.xml` and `sitemap_index.xml` too, and gzipped ones and addresses and dates in
  CDATA are read. When robots.txt names several, up to five are tried, the one under a usual name first. Dates in a
  sitemap index are judged on the pages' sitemap, not on the list of sitemaps.
- Chinese, Japanese, Thai, Lao, Khmer and Burmese pages are no longer counted as a handful of words. A refused
  llms-full.txt, Markdown twin or docs page is "could not check", not "not found". A page that sends its bytes slowly
  is stopped at the time limit.
- Your agent has the new checks as tools: `run_site_check` reads up to 500 pages with `all_pages`, for at most 45
  seconds, and returns the benchmark, `compare_sites` sets sites side by side, `read_picks` lists what answers
  install, `check_site_changes` says what changed since the last watch and posts nothing, and `plan_site_fixes` shows
  what `marmalade fix` would write in a git repository you name and writes nothing. All free. A command a tool hands
  back is quoted for bash, zsh and PowerShell, so a folder or a site name with a space or a `$` in it pastes as one
  word. `/marmalade:site-check` and the crawler check skill use the new commands. [docs/agent.md](docs/agent.md)
- `marmalade completion bash`, `zsh` or `fish` prints tab completion for every command, flag and choice.
  [docs/completion.md](docs/completion.md)
- `marmalade traffic` reads IIS logs in the W3C extended format. Thanks to @hasandenizuk (#9).
- The AI bot list `traffic` uses is up to date with each company's documentation, adding Claude-Agent, Google-Agent,
  Google-GeminiNotebook, meta-externalfetcher, meta-webindexer, MistralAI-Index and MistralAI-Training. Requests from
  Amazon's bots and Google-Agent are now held against the addresses the company publishes, so fakes are left out.
  Thanks to @hasandenizuk (#8).
- Fixes: when two faults hold the score at the same limit the audit names both, since fixing one alone frees nothing,
  a link nobody can parse on one page no longer stops the reading of a site's links, and a stored IndexNow key that is
  not a key is never used as a file name.

## 0.21.1

- `marmalade start`, run by an agent or a script, leads with the way that needs no key: the coding agent on the machine
  first, then the Treg key for the apps buyers use, with a pointer to the runbook for an agent setting it up for someone.
- Clearer messages where a fresh agent stumbled: the kit's checklist says to keep a Markdown file of your own when it
  copies twins, `suggest` ends with the first look your project would run, `init` says what it wrote into facts.md, an
  empty plan names the two free commands that fill it, and `add-competitor` says nothing about stored answers when
  there are none.
- Docs: the audit runs up to 20 checks, 19 for a site you name and the price check inside a project. The gate page says
  it covers every check the audit makes on a site you name, which leaves the price check out.

## 0.21.0

- `marmalade audit` gives an AI-readiness score out of 100. It runs 20 checks in five groups: whether AI bots can get
  in, whether the text is there without JavaScript, whether the site says who runs it, whether agents can read it as
  plain text, and whether your pages can be found. New checks: `Content-Signal` lines that ask AI to stay out of
  answers, `nosnippet` and `max-snippet:0`, `noindex` and stray canonicals on the home page and a sample of pages, who
  the site says runs it, links to your other profiles, one name everywhere, a description, llms-full.txt, Markdown
  twins, and a sitemap that robots.txt names and that carries dates. Each failure prints the command that drafts its
  fix. Six facts hold the score down whatever else passes, such as answer bots turned away (30) or a home page with
  almost no text before JavaScript runs (50). `--json` carries `score`, `--badge` prints a README badge, the report
  shows the score, and the agent tool `run_site_check` returns it with the fix commands. [docs/audit.md](docs/audit.md)
- `marmalade audit SITE --kit DIR` writes a draft of every fix it can make into one folder: a corrected robots.txt,
  llms.txt, the identity JSON-LD, Markdown twins with llms-full.txt, an IndexNow key, a pull request check, and
  CHECKLIST.md, which says where each file goes in Next.js, Astro, Hugo, Jekyll, Docusaurus, Nuxt, SvelteKit, Gatsby,
  Eleventy, Vite or plain HTML, as steps that end in one pull request. It names what it could not draft and what to
  change. Nothing is uploaded.
- `marmalade audit --batch FILE --csv OUT` scores a list of sites into a CSV, four at a time. A second run asks only
  the sites that have no score yet.
- `marmalade robots SITE` prints your robots.txt with the smallest change that lets the bots that answer questions read
  the site. Your own rules stay, a path closed to every crawler stays closed to the bots it lets in, and `--training
  block` or `allow` decides the bots that only collect training data.
- `marmalade indexnow` makes an IndexNow key and tells Bing's feed that a page is new or changed.
- `marmalade twins --full` also writes llms-full.txt, every twin in one file.
- `marmalade draft ID` on a "Get listed" action writes the email to the page's author, from your stored answers and
  the page itself. It is free, asks no model and sends nothing. `--email` does the same for a "Correct what AI says"
  action, for each cited page that could be read and names you, quoting the wrong sentence. No email is written where
  there is no author to ask: review sites, reference sites, videos and threads. `marmalade next` sends a listing to it,
  and the report's plan shows the email on the action's card.
- `marmalade traffic export.csv`: with no server logs, the sources or referrers CSV from Google Analytics 4,
  Plausible, Fathom, Matomo or Simple Analytics shows the visits AI assistants sent.
- The report is easier to move around. A bar stays at the top with a link to each group of sections (Summary, Changes,
  Rivals, Breakdowns, Questions, Sources, Accuracy and site, Plan), every section listed under Contents, and a way
  back to the top. Each group folds, and every heading has an address of its own, so you can send someone
  `marmalade-report.html#leaderboard`. Printing opens every group. It is still one file that fetches nothing.
- The plan is a set of cards, one per action: why it is on the plan, the steps it goes through with the ones behind it
  marked, the commands still to run and the instructions for your agent, each with a copy button. Buttons narrow the
  plan by kind and by status. On a phone a card is as wide as the screen. A report under an agency's name shows its
  client the instructions and no commands or prices.
- `marmalade ui`: your report as a page on this computer that you can act on. It is rebuilt from the project on every
  load. Set an action's status on its card, add a question or a competitor, update the plan and run the site check,
  all free. A scan, a draft and search volume are listed with their price and stay in the terminal. It listens on
  127.0.0.1 only, every form carries a token made at start, and it serves no files. [docs/ui.md](docs/ui.md)
- The HTML pages are easier to read and to use without a mouse: stronger contrast for red chips, small labels and
  switched-off filters, a visible focus ring on links, headers on every table, work board commands that show on
  keyboard focus and on tap, less motion when you ask your system for it, and tidier phone layouts in HQ, the monthly
  report, the portal and the lead list.
- For coding agents: AGENTS.md is a nine-step runbook, tested with fresh agents given only the repo and a site. The
  plugin gains `/marmalade:site-check` and three skills (identity check, Markdown twins, Bing's and Google's own
  reports), seven commands and seven skills in all. The README's first screen, the quickstart and the six translated
  READMEs are level with the commands that ship, and every `marmalade` example in the docs is parsed by a test.
- The Claude Code engine starts clean. Its answers no longer load your own CLAUDE.md, memory, plugins, hooks or
  connectors (`--safe-mode --strict-mcp-config`, added when your Claude Code has them), so they are what a buyer would
  get and no private context is stored with them.
- A scan on coding agents alone needs no key: with grading on and no key it goes on ungraded and says so. Its price
  lines say "on your own plan, with no Treg cost" in `scan --dry-run`, `doctor`, `next`, `start` and the `price_scan`
  tool. With no Treg key and a coding agent on the machine, `next`, `status` and `doctor` offer the first look on the
  agent. The first `add-prompt` removes the template's placeholder question, and `init` and `connect` write the running
  install into the agent settings, so a virtual environment's install is not swapped for an older one on PATH.
- The CDN check follows the robots.txt rule: a CDN that refuses only the bots that collect training data fails
  nothing. A project page (`name.github.io/project`) is read as a site in a folder with or without the slash at its
  end: the free checks keep its capitals, and `init --site` and `start` read it where it lives and write its `path`.
  Only a web address is stored as an action's shipped page.

## 0.20.0

- `marmalade twins`: a plain Markdown copy of each page, the text AI bots and agents read most easily, at the page's
  address with .md on the end (`/pricing.md` for `/pricing`, `/index.md` for the home page). `--from dist` writes each
  twin beside its page in your build folder, with no network and never over a Markdown file of your own; with a site
  name it reads the live sitemap into a folder to upload. It keeps the main content with headings, lists, links,
  tables and code, and names pages that have no text before JavaScript. `--host` prints the setup for static hosts,
  GitHub Pages, Netlify, Cloudflare, Vercel, Next.js and nginx; `--check` asks a few twins as GPTBot, and in a project
  the site audit repeats the check.

## 0.19.0

- `marmalade identity yoursite.com`: does your site tell AI which company you are? It checks the home page for
  structured data that names you, `sameAs` links to your other profiles, one name everywhere and a description. It
  lists sites that share your name (cited in your stored answers, or your name at .com, .ai, .io and the like with a
  page that is not yours) and prints the `[[namesake]]` block for one that is another company. It drafts the JSON-LD
  to paste. Free, no key, no project needed. Agents have `check_identity`.
- `marmalade webmaster FILE...`: what Bing and Google report about you in their AI answers, from the exports you
  download. Bing Webmaster Tools' AI Performance export gives citations of your pages and the grounding queries the AI
  searched; Search Console's generative AI report gives AI impressions and clicks. Each page is shown beside the
  tracked answers that cite it, and Bing's queries your questions do not cover come with `marmalade add-prompt`. The
  report shows it too, and agents have `get_webmaster`. Free; nothing leaves your machine.

## 0.18.0

- Answer pages: six short guides to common questions about tracking AI visibility (what it costs, the open-source
  options, how Marmalade compares with paid trackers), on the project site with a Markdown copy of each, a sitemap
  and an llms.txt.
- `[router] surface = "app"`: a gateway that returns the AI apps' own answers can say so, and its engines are labelled
  as apps, without "(API)". A scan through a local router no longer says it was paid through Treg. Thanks to
  @maxaeo-dev (#7).
- Business names joined by "&" or "and" stay whole in lists and bold text, so a firm such as "Hollin & Hollin" is one
  name, not two.
- `marmalade agency prospects` reads names more carefully: place names, words an answer uses as a label, directories,
  associations, courts and agencies are left out, and spellings of one firm are merged. Add any name to leave out to
  `ignore.txt` in the prospects folder and run again, free.
- A `services` question pack for firms clients hire: lawyers, accountants, dentists, advisers. `agency prospects
  --questions-file FILE` asks your own questions instead, one per line, with `{category}` and `{city}` filled in.
- The band shown next to visibility counts answers to the same question as fewer draws when the question decides
  the answer, so it is wider, and more honest, when a few questions carry the score. Changes over time and against a
  rival, measured on the same questions, are judged as before.
- `marmalade verify` is stricter: it waits for six answers since you shipped, a rise must clear the noise band as well
  as ten points, and a new page must be cited in two answers. A rise inside the band, or one citation, stays waiting.

## 0.17.0

- `marmalade proof`: what your work changed. Each page you marked shipped, with visibility on its questions before and
  since, and a quote from an answer before and after; then the answers that changed for you, question by question.
  The report shows the same proof near the top.
- The report shows where AI names you, question by engine, as a heatmap (click a cell for those answers), and a
  sparkline of your visibility that marks the days work shipped.
- `marmalade monthly`: the client report for one month on two printable pages, with a written summary, the work that
  shipped, what it changed and what comes next. `--pdf` prints it with a local Chrome, Edge, Chromium or Brave.
  `marmalade agency monthly` writes one for every client under the agency's name.
- `marmalade agency portal`: a page per client, at an unlisted link, with this month's numbers, what the work changed
  and every report. Put the folder on any static host. `agency run` refreshes it; `--rotate` gives a client a new link.
- `marmalade agency prospects "CATEGORY"`: who AI recommends in a category and who it leaves out, as a lead list
  (HTML and CSV). `--city` for local businesses, `--check FILE` to measure the businesses you want to approach.
- `marmalade agency deck prospect.com`: a pitched prospect as six slides for the call, with your price on the last
  one (`--price`). Free.
- Openings: the topics where a rival is named more than you, sized by AI searches (`marmalade volume`), and in money
  with `[report] search_value`.
- `marmalade outreach`: the third-party sites the answers cite, how often their answers name you and your top rival,
  and the move for each (ask to be listed, join the thread, offer a demo), with a map in the report and `--csv` for your tracker.
- `marmalade rivals`: each competitor's share against yours, the questions it owns, the pages that win them and what
  to take first.
- `[report] goals`: `marmalade traffic` counts the visitors who arrive from an AI answer and reach a goal page (a
  signup, a booking) within 7 days, with `goal_value` for an estimate in money.
- `marmalade agency board`, and a Work board in HQ: every client's next, doing, waiting and done work, the command
  that moves each card on, and each owner's rough load.
- `marmalade card --wins`: a card (SVG and PNG) for each question an engine named you on at the latest scan and not the one before.
  `marmalade card --animate`: your share and your rivals' moving scan by scan, as an animated page, and as an MP4
  and a GIF when Chrome and ffmpeg are installed.

## 0.16.0

- `marmalade traffic` checks each AI bot against the addresses its company publishes (OpenAI, Anthropic, Perplexity,
  Mistral, DuckDuckGo, Common Crawl). A request from a listed address is verified; one that uses a bot's name from
  any other address is fake and left out of every count. The client address is read from access logs and from the
  usual JSON and CSV fields. When no request matches at all (a log that records a proxy's address), nothing is
  called fake and the readout says why. `--no-verify` skips the check.
- `marmalade traffic`, the report and `get_ai_traffic` list the pages in your sitemap that no AI bot read.
- Amzn-SearchBot and Amzn-User are recognised.

## 0.15.0

- `marmalade gate`: a check for every pull request. It runs the free site audit, and in a project with stored answers
  reads the last 30 days, then holds both against a baseline file in the repo (`marmalade gate --save` writes it). It
  stops with exit 2 only on what got worse: a check that passed and now fails, visibility down by more than the noise
  band, or more answers that contradict facts.md. `--markdown` writes the result for a pull request comment, and
  `--json` gives each finding a stable code. [marmalade-gate](https://github.com/AlexjComeau/marmalade-gate) runs it as
  a GitHub Action that comments on the pull request. See [docs/gate.md](docs/gate.md).

## 0.14.0

- `marmalade paste`: the apps' own answers with no key. It writes this week's questions to a file, you ask each one
  in ChatGPT, Gemini, Perplexity, Copilot or Google (AI Mode or AI Overviews) and paste the answer under it, and
  `marmalade paste --import FILE` stores them like a scan's: the brands named, the links cited, in the report, the
  plan and the trend, for nothing. The pack holds the same questions every week. Pasted answers are marked as pasted,
  the report says how many there are, a scan's answer is never replaced and a file imported twice is kept once.
- MCP tools `get_paste_pack` and `import_pasted_answers` do the same for an agent, which stores only what the user
  pasted from the app.

## 0.13.0

- The MCP server offers prompts and resources as well as tools. Prompts: the plugin's six routines (setup, report,
  next-action, build-page, and in an agency monday and pitch), so any MCP client has them without the plugin.
  Resources: the overview, the plan, the report, facts.md and marmalade.toml in a project, and HQ and agency.toml in an
  agency workspace, read without calling a tool.
- `marmalade schema`: every command as one JSON document for an agent: its arguments, whether and how it can spend, the
  exit codes, the MCP tools, prompts and resources, and the alert codes.
- Alerts carry stable codes in every JSON output (`alert_items`: `question_lost`, `visibility_fell`, `tone_fell`,
  `wrong_fact`, `engine_failing`) next to their sentence.

## 0.12.0

- Hand it to your agent: the README opens with one line to paste into any coding agent, for a brand or for an agency,
  and AGENTS.md has an agency path. A fresh Claude Code, given only the repository and that line, set up an agency
  workspace in under a minute and stopped at the first paid step with its price.
- `marmalade agency setup`: the guided start for an agency, like `start` for a brand. It asks the agency's name,
  contact, colour, logo and first clients, drafts them on the coding agent you are signed in to (no Treg cost) or
  through Treg, offers a first scan of the new clients and opens HQ. Run by an agent or a workflow it asks nothing,
  drafts only with `--yes`, and leaves the first scan until the person has read the drafted questions.
- `marmalade agency schedule`: one Monday timer for every client (cron, launchd, Windows or a GitHub workflow) that
  runs `agency run --yes --notify` inside the caps. `agency run --notify` posts HQ's summary to Slack, Discord or Teams.
- In an agency workspace the MCP server offers `get_hq`, `list_clients` and `price_agency_run`, and every project
  tool takes a `client`. `agency init` writes the agent settings there. Two new plugin commands: `/marmalade:monday`
  reviews the week and `/marmalade:pitch` makes a prospect snapshot.
- [The agency template](https://github.com/AlexjComeau/marmalade-agency-template): Agency Mode on GitHub's machines,
  set up from a form in the browser.
- `agency add` takes several sites separated by commas.

## 0.11.2

- HQ has a cleaner, more analytical design: a chart of every client's visibility over time with the median across
  clients, a chart of each client against its top rival, the clients that need attention as one table (urgent
  first), coverage by engine with each engine's median, and renewals on a 90-day timeline. `hq --json` adds each
  client's scan days next to its trend.

## 0.11.1

- HQ is now a command center for an agency's AI search work: a one-line brief, status tiles, a situation board with
  urgent clients before the ones to watch, coverage by engine for every client, budget against the caps, renewals in
  the next 90 days, the pipeline, each owner's book, and a portfolio with trend lines that sorts by any column and
  filters to the clients that need you or one owner's. It reads well on a phone and prints. `hq --json` carries the
  new fields (severity, owners, renewals, each client's trend and share by engine).
- Prospect snapshots and HQ write drafted questions as a person would ("Which tool should I use"), not in lower case.

## 0.11.0

- Agency Mode: `marmalade agency` runs an agency's AI search practice from one folder. `init` writes the workspace
  (`agency.toml` with your brand, spend caps and clients, and an AGENTS.md for your agent); `add` sets up clients from
  a site or a CSV; `pitch` makes a one-page prospect snapshot from 10 questions; `run` scans every active client inside
  the monthly and per-client caps; `hq` writes HQ, the agency dashboard, with the clients that need attention and why,
  the portfolio and the economics (`--json` for an agent); `doctor` checks the workspace; `demo` builds a made-up
  agency with 8 clients, free.
- Client reports inside an agency workspace carry the agency's logo, colour and contact and leave out the call cost;
  `whitelabel = true` drops the "Made with Marmalade" line. Every report now prints cleanly to PDF.
- The report footer says questions went through Treg only when some did, so a coding-agent project no longer says so.
- Brand names with "&" or "and" in them (Harbor & Hearth) are now found in answers however they are written, including
  "Harbor and Hearth" and "Harbor &amp; Hearth". Before, they were never found.
- No terminal needed: [marmalade-template](https://github.com/AlexjComeau/marmalade-template) is a GitHub template that sets Marmalade up from the browser
  (Actions, "1. Set up" with your site) and runs the weekly report on GitHub's machines.

## 0.10.1

- The README, the docs, the help and the setup text now present three ways to ask on an equal footing: the
  coding agent you already have (no key), a Treg key for the apps buyers use, and a router key of your own.
  New graphic of a no-key start; how-it-works, where-your-data-goes and what-costs-money are redrawn for the
  three ways.
- `marmalade --help` gives each command one short line, and `start` offers a signed-in coding agent before it
  asks for a Treg key.
- The report reads better for everyone: the light theme's chart colours are all at least 3:1 against the page,
  the trend chart takes the keyboard (Tab to it, then the arrow keys, Home and End show each day's values), and
  the smallest labels are larger.

## 0.10.0

- No Treg key needed to start. `marmalade start yoursite.com --engine claude_code` (or `codex`, `gemini_cli`) has the
  coding agent on your machine draft your competitors and questions and answer them, on the plan you already have,
  with no key and no Treg cost. Run in a terminal with no key, `start` offers it when one of those agents is there; run
  by an agent or a script, it prints the command instead. Grading stays off until you add a key, and the report says
  these are a coding agent's answers, not the ChatGPT or Gemini app's. Claude Code is offered only when it is signed in
  (a free `claude auth status` check); when it is not, `start` says to sign in first.
- A scan of coding agents alone no longer says it is billed through Treg.

## 0.9.1

- `marmalade start` takes `--no-agents`, as `init` does: it writes no agent settings or AGENTS.md, and every command
  it prints carries the flag, so the next step writes none either.
- The plugin's skills set up a project with `--no-agents`. The plugin already brings Marmalade to the agent, so the
  agent settings were a second copy, and the Claude plugin directory turned 0.9.0 down because its skills had the
  agent run a command that writes them. The directory copy also no longer gives the install command for the fuller
  plugin, and its check now catches both.
- The noise band no longer reads zero at a share of 0% or 100%. It is now the farther edge of a 95% Wilson
  interval, so a fall to 0% over a few answers is no longer called a real move when it is within chance. Bands
  in the middle barely change (43% over 118 answers is still plus or minus 9).
- docs/architecture.md lists every command that can spend: `scan`, `run`, `start`, `init --site`, `volume` and
  `draft`.
- A brief no longer lists the frame of a code host's repository page, such as "History" or "Folders and files", as
  a section the cited pages have.

## 0.9.0

- Which fact is wrong. With a `facts.md`, Jev is now asked about each of its first 12 lines, in the same call.
  When an answer contradicts one, the report names the line and shows the closest sentence of the answer, and the
  task to correct it names the line too. Before, the flag said only that something contradicted your facts.
- A name now counts from a score of 0.70 up, where it was 0.50, and a score between 0.30 and 0.70 is reported as
  unsure. The report says how many names Jev was unsure about and for which brands, and how many answers may
  contradict `facts.md` without being flagged. The cut-off moved because it was measured: on 109 names written to
  mislead, 0.70 lets 24 through where 0.50 let 33, and of 404 names that were meant, 1 scored under 0.70. Stored
  answers keep the count they were given; `marmalade rescore` applies the new cut-off to them.
- Every probability is kept. Jev gives a probability for each option of each label it picks (tone, the
  recommended product, what an untracked name is). Marmalade used to store the winning label alone. It now stores
  them all with the answer, so a cut-off can move later without asking again.
- The grader's report card. `scripts/eval.py` scores labelled answers through the whole chain a scan uses (the
  name match, Jev and the cut-off) and prints precision and recall at every cut-off, whether a score means what
  it says, and every disagreement. `evals/` holds a public sample of hard cases with made-up brands, the replies
  Jev gave to them and the method ([evals/README.md](evals/README.md)), and the tests re-score it on every change.
  The first full run, on 208 cases, is in [docs/judging.md](docs/judging.md): with the grader 94% of counted names
  are right on cases built to mislead, against 79% without it, and it is confidently wrong on some of them.

## 0.8.0

- New: ask any model through a router of your own, with no Treg key. Put `OPENROUTER_API_KEY=...` in `.env`, name
  a model in `engines` as `api:` and its name at the router, such as `"api:perplexity/sonar"`, and its questions go
  to OpenRouter on your account. By default each model is offered web search, with your country, and the sources it
  cites are stored as citations. `[router]` in `marmalade.toml` points at any other address that speaks the OpenAI
  chat format, including Ollama or LM Studio on your machine. [docs/own-key.md](docs/own-key.md) has the setup, the
  cost and the limits. It was run against OpenRouter on 2 December 2026; other routers are tested offline.
- The report says how each engine is asked. "By engine" gains a "How it is asked" column: App, API or Coding
  agent. When a project mixes them, one line under the table gives your share of answers for each. An API answer
  often differs from what the app shows a buyer, so a model asked through a router is labelled "(API)" everywhere
  and is never passed off as the app. No existing number changes.
- Every answer from a router stores where it came from: the model that answered, the provider that served it,
  whether web search was offered and how many searches ran. The report says in how many answers each model
  searched, and in how many an answer ran into the length limit and stops early. The database gains one column for
  this on first open, and nothing in it is lost.
- Grading without a Treg key. With an OpenRouter key and no Treg key, Jev is asked through OpenRouter, which serves
  it directly, and the price line says so. With neither, a scan of router engines says its answers are not graded
  and carries on.
- `doctor`, `status`, `start` and the price before a scan follow the keys a project needs. A project whose engines
  are all a router's models or coding agents is no longer asked for a Treg key, and its first look asks its own
  engines. `doctor` shows the router, whether its key is set and whether web search is on. At the key step, `start`
  says when this machine already has an OpenRouter key or a coding agent, and where to read about using them.
- A router's key is read from the shell or `.env`, goes only to the router's address, over https unless the router
  is on this machine, is never printed and is taken out of error text. `TREG_TOKEN` and `MARMALADE_` variables
  cannot be named as a router's key.
- The tests on Windows are now required to pass, on Python 3.12 to 3.15.
- Fixed: on Windows with Python 3.12 to 3.14, the repository's own checks (`scripts/verify.py` and the language
  table check) stopped on a character the console could not show. They now print "?" in its place, and the
  checks they run speak UTF-8 to each other. A leftover folder named `build` no longer hides the build tool
  from `scripts/verify.py`.

## 0.7.1

- A misspelt command gets a guess, not the whole command list: `marmalade scna` answers "Did you mean
  `marmalade scan`?". A misspelt engine in `marmalade.toml` or `--engines` gets the same and is told where engines
  are set, and `status` now flags it instead of counting it as an engine.
- `marmalade --help` leads with the four commands that cover most days: `demo`, `start`, `report --open` and `next`.
- An action id can be typed short. `marmalade action se_9` works when no other id starts that way, in `action`,
  `brief`, `draft`, `check --for` and `why`. When two ids fit, both are listed and nothing is changed.
- `marmalade action` on a site task ends with the same instructions as a short note to send to whoever runs the
  site, for people with no agent.
- First steps say more plainly what happened. A bare `marmalade init` says it wrote a blank template and names the
  two quicker ways in. `init --site` on a site that could not be read no longer says the files start from your home
  page, and no longer points at a scan that would ask the placeholder question. `start`, run by an agent or a
  script, names all three steps and lays out the two ways to add the key.
- In the demo project, `doctor` says it is the demo and that no key is needed, and `llms-txt` says the site is
  made up.
- `status` shows how many questions are scored when that differs from how many are tracked, such as "12 questions
  (10 scored)", which is the count the report uses. `report` ends with the command that opens it, `export` says
  what the files are for, and `connect` says what to do next.
- Fixed: `marmalade overview` crashed on Windows, on the date in its first line.
- Docs: the grading page now reports both checks of lookalike names. The first scored six made-up lookalikes at
  0.2 or less. A second, on 2 December 2026, scored them from 0.05 to 0.81, and one would have counted as the
  brand. The README says what the check is for and no longer says a namesake is never counted.

## 0.7.0

- The price quoted before a scan now counts only what is left to ask today. A second run the same day used to be
  priced as a whole scan (the filter compared a key without the country, so nothing matched); `marmalade scan`,
  the first look, `doctor` and the `price_scan` tool now agree with what the scan will really ask. Spend was never
  affected. The answer key is one `AnswerKey` type built in one place.
- The cap reserves every cost it quotes: ChatGPT's search queries and grading are in the hold, so a scan with
  `search_queries` on cannot start more calls than the quote allowed. The configuration reference and the FAQ now
  say exactly what `max_cost` guarantees: no call starts unless its estimate fits, no single call over the smaller of
  25 cents and the cap, and a scan can end over the cap by at most the calls under way times the gap between a
  call's price and its estimate.
- Failed calls are retried with manners. A rate-limited reply (HTTP 429) is waited out for as long as the engine
  asked, an outage (502, 503, 504), a timeout, a dropped connection or an empty reply is tried again twice with a
  wait that doubles and a little jitter, a billed reply is never retried, and the dollars of every call are added up.
  Each kind of failure has a name (`engines.fault`), and a Google engine's empty answer is a result, not a blip.
- The database opens in write-ahead mode with a ten-second wait for a second writer, so a report or the agent
  server can read while a scan writes, and a file another Marmalade holds ends in one plain sentence instead of a
  traceback. `pragma user_version` holds the schema version, and an actions table from before handoffs is rebuilt
  with its rows, so the statuses you set are kept.
- One command checks everything: `python3 scripts/verify.py` runs the tests, the three drift checks, Ruff and
  Pyright (through `uvx`, dev-only, nothing added to the runtime) and a built-wheel smoke test that installs the
  wheel in a clean folder and runs `demo`, `plan`, `status --json` and an MCP initialize. CI runs the same steps as
  separate lint and wheel jobs, tests Python 3.15 too, checks the package with `twine`, and publishes with
  attestations. A test keeps `pyproject.toml` and `__version__` in step.
- The trust boundaries are tighter and written down. A local coding agent used as an engine now runs with a short,
  allow-listed environment (its own sign-in variables, never your Treg key, webhook addresses or `MARMALADE_*`
  settings) and a question that cannot be read as one of its flags. A page read connects to the address that was
  checked, so a name cannot answer one address to the check and another to the connection, and NAT64 doors onto
  private networks are refused like the networks behind them. The agent server answers bytes that are not UTF-8 or
  a line cut short with a parse error and carries on, and `check_page` reads only `.md`, `.html` and `.txt` drafts
  inside the project. The database, the reports, the briefs and the exports are written readable by your user
  alone. SECURITY.md gains a table of what is guaranteed and what is not, and a test runs every command and
  generated file with a sentinel key to prove it appears nowhere.
- A scan that was killed, crashed or shut with the laptop is reported once, before the next scan asks anything: how many
  answers it had stored, and that up to four calls under way may have been billed without an answer stored. The
  missing answers are asked again as before.
- Inside: the command line and the agent server now call one `services` module for the report, its card, the status and
  doctor data and the site audit, so the two cannot drift; the command dispatcher is one short function with a handler
  per command, and the plan's five finders are five functions. Nothing a user sees changed, which a snapshot of every
  free demo command before and after confirms. `python3 scripts/bench.py` times the report on 10,000 stored answers
  and the architecture doc records the numbers: every query uses the answers index.

## 0.6.0

- More from the answers you already have, with nothing asked again. The report gains a second line chart,
  "Favourable mentions over time": the share of each brand's graded mentions that Jev called favourable, per scan
  day, for you and your three most-named competitors; an alert fires when yours falls by more than ten points against
  the period before. "Closest misses" lists the questions you nearly have: your site cited but not named, or a
  competitor named only a little more often than you. "What the engines cite" shows where each engine gets its
  answers, by kind of site. "Pages the engines lean on, and who they name" is the grid of the most-cited third-party
  pages against the brands the answers citing each one name. "Since the last scan" adds "Fading", a page of yours
  that half as many answers cite as last time, or fewer, and "Rival page", a competitor's page cited for the first
  time; the digest, `marmalade changes` and `get_changes` carry both, and `get_overview` carries the misses and each
  engine's source mix.
- `marmalade why` and the page brief say how the engines lay out the answer (a table, a list or prose) and how fresh
  the cited pages are. When half or more of the answers are tables, the brief asks the page for one.
- `marmalade llms-txt SITE` writes a draft llms.txt from the sitemap and each page's title and description: the
  plain index of your key pages that AI agents read first. Free, no key, no project needed, and a draft to read
  before it goes live. `--out llms.txt` writes the file; agents have the `draft_llms_txt` tool.
- A new guide, [Did it work?](docs/impact.md): reading the scans, the server logs and your analytics together,
  with an "AI assistants" channel group for GA4 and the one question to put on your forms.
- `[brand]` takes a `path`, as competitors do: a GitHub Pages project, a repo on github.com or one product on a
  bigger site counts its citations and its own pages under that path alone. The site audit reads the home page,
  llms.txt and the sitemap there, and robots.txt at the host's root; `marmalade audit SITE/FOLDER/` does the same
  without a project. A home page that answers 404 now says to set the path instead of judging nothing.
- The assistants a buyer asks (ChatGPT, Claude, Gemini, Perplexity, Copilot and the rest), their makers and a
  category written in capitals ("AI Visibility Tracker"), or in the words of your own questions, no longer count
  as untracked brands, so the plan's "named most" lines and `marmalade discover` show real rivals. Track one of
  them as a competitor when it is one.
- "Get listed" offers list pages only: a brand's own repo or package page, an app-store page for one product and
  a story about one company's news are left out, and a page the answers cite beside several names ranks first.
- A name in parts matches however an answer joins them: a tracked NorthpeakAI is also Northpeak.AI, Northpeak AI
  and northpeak-ai, with no alias needed, and such a spelling no longer shows up beside the tracked name as an untracked brand.
  Short and all-capital names still match exactly.

## 0.5.1

- `marmalade report --json` and the MCP tool `get_report`: the report as one self-contained page plus its card (the
  headline, the numbers with their noise band, the leaderboard, alerts, the next steps with prices, where the file
  is), so an agent with an artifact, canvas or preview pane shows the report there instead of attaching a file. The
  agent notes, the tracking skill and the plugin's report command say when to do which.
- Page reads on a machine with restricted DNS, such as an agent's sandbox: a plain name is allowed when the
  resolver treats every name that way, and the page is read through the machine's proxy. Before, the site audit
  refused the site as "does not resolve".
- Docs: docs/muse.md, running Marmalade from Meta's Muse, from one message to the first look, with the key in
  Muse's credential store, and Muse Code's MCP settings.
- Docs: a new README section, in every language, points to three open source trackers you can host yourself;
  docs/alternatives.md lists the rest.

## 0.5.0

- Several countries in one project. A question can carry its own `country` and `language` in marmalade.toml
  (`marmalade add-prompt "..." --country DE --language de`, or a `country` column in an imported CSV), and it goes
  to the engines as a buyer there; the rest follow `[scan]`. The same words can be tracked once per country.
  With questions in more than one country the report gains a "By country" table, a country chip on each
  question, a country toggle in the filter bar and a first line that names every market; the Markdown cut and
  `marmalade export` carry the country too. `marmalade doctor` and the price lines name every market.
  `marmalade volume --country DE` asks about one country at a time. Every stored answer now carries its country:
  an existing database is rebuilt on first open and its rows get the project's country. The agent's
  `add_question` tool takes `country` and `language`. [docs/configuration.md](docs/configuration.md#several-countries).

## 0.4.0

- The report in your language. Every label and sentence of the HTML report comes in Spanish, French, German,
  Portuguese, Japanese and Chinese as well as English, with dates, plurals and ordinals done each language's
  way. The report follows `language` in marmalade.toml, or `[report] language` when the questions are in
  one language and the readers in another. Answers, questions, alerts and the plan's actions stay as they are.
  A language is one table in `marmalade/languages/`; `python3 -m marmalade.i18n` lists any gap.

## 0.3.0

- `marmalade overview`: one page across several project folders, for agencies. Each client's visibility
  with its noise band, the move since the last scan, citation share, the competitor named most often and
  the gap, alerts, last scan and next open action, with the clients that need attention first. `--json`
  gives one row per client. [docs/agencies.md](docs/agencies.md).
- `[report] title`: a line under the report's heading, such as "Acme Co, prepared by Bright Agency". The
  overview labels the client with it.
- The report's Questions table filters itself: toggles for each topic, persona and engine, and a search box
  that matches the questions and the answers under them, with a count of what is shown. Plain buttons and an
  input, inline script, nothing from the network; without scripts the table is simply whole.
- `PRIVACY.md`: what leaves your machine and when, what is stored and where, and your choices, with a Privacy
  link in every README. The Claude Code plugin manifests point at it, at the issues page for support and at
  the quick start for documentation, which the Claude plugin directory asks for.
- The directory copy's four commands now work through the `marmalade` command line (`status`, `summary`,
  `changes`, `plan --json`, `next --json`, `action`, `why`, `brief`, `check`) and its setup runs `init
  --no-agents`, so nothing in `plugin-directory/` adds or mentions an MCP server, which the directory's
  policy refuses. `scripts/plugin_directory.py --check` guards that.

## 0.2.0

- `marmalade draft ID`: a first draft of the page for an action, written from its brief and your facts file by
  Claude through Treg (about 3 cents, confirmed first) or by a coding agent on your machine (`--engine
  claude_code`, `codex` or `gemini_cli`), saved as `drafts/ID.md` and held against the brief at once. Where
  the facts fall short the draft carries an `[ADD: ...]` note instead of an invention.
- Discord and Microsoft Teams join Slack: set `MARMALADE_DISCORD_WEBHOOK` or `MARMALADE_TEAMS_WEBHOOK` and
  `marmalade run` posts the report to every channel you set. `marmalade notify` posts, tests (`--test`) or
  shows (`--print`) the messages for all of them; `marmalade slack` stays for Slack alone. The scheduled
  workflow passes the two new secrets through.
- `marmalade schedule --windows` prints the Task Scheduler command that runs `marmalade run` daily or weekly
  on Windows, and the one that removes it.
- `plugin-directory/`: the Claude Code plugin without the bundled MCP server, for the Claude plugin directory,
  generated from `plugin/` by `scripts/plugin_directory.py`. `marmalade connect` adds the server per project.
- The draft check reads titles in Japanese and Chinese, which have no spaces between words.
- A page that drips bytes slowly can no longer hold a site check open: reads of other people's pages stop
  at a deadline and keep what arrived.

## 0.1.2

- Codex and Gemini CLI join Claude Code as engines you run on your own machine: `codex` and `gemini_cli`
  in `engines`, at no Treg cost.
- `marmalade summary`: six plain lines for someone who does not read the report.
- `marmalade discover --add` tracks every brand the answers keep naming, in one step.
- `marmalade add-competitor` and `discover --add` re-read stored answers with each question's current topic
  and persona too, so an edited topic shows in the report.
- Prices written the European way (1.200,00) are read as 1200 by the price check.
- The price line before a scan says when coding agents on this machine are asked.

## 0.1.1

- Your own Claude Code as an engine: add `claude_code` to `engines` and every question also goes to the
  `claude` command on your machine, at no Treg cost, so a developer tool can see whether coding agents
  recommend it.
- `marmalade badge` writes a shields.io badge for your README that says in how many AI answers you are
  named, static or live. The scheduled scan rewrites it after every run and its publish job serves it
  next to the report.
- The plan judges review and reference pages on the scored answers only. A page cited more often
  without you than with you is a page to get onto, not a page to check.
- README: the launch film, the how-to video, and links to the MCP Registry entry and the Glama listing.

## 0.1.0

The first public release.

### Tracking

- Asks your buyers' questions on seven engines through Treg: ChatGPT, Gemini, Perplexity, Google AI Mode, Google AI
  Overviews, Copilot and Claude. Claude stays off until you add it, because it costs the most.
- Visibility, citation share, average position and share of voice, with a leaderboard, a trend line, and
  breakdowns by engine, topic, question, buyer stage, who is asking and audience.
- Every answer is graded by Jev, a decision model made by TypeSafe (`typesafe/jev-1.14`, through Treg), for about
  $0.0001 an answer. It decides which brands an answer really means, the tone for each, which one it recommends, which
  other names are competitors, and whether it gets your facts right. `--no-judge` skips it for one scan, and
  `judge = false` turns it off.
- A noise band on visibility, `scan --repeats N`, and "within noise" on small moves.
- Your niche, set under `[brand]`, drafted by `init --site` or found in your questions. The report splits your numbers
  between the questions that name it and the rest.
- A competitor map from the first report, with the names you do not track yet. `marmalade discover` lists them with
  the command to track each, and `marmalade add-competitor` re-reads the stored answers, so nothing is asked again.
- Experimental and off by default: the web searches ChatGPT reports (`search_queries = true`).

### Setup

- `marmalade start yoursite.com`, the guided setup. It asks for your Treg key with the typing hidden, drafts your
  competitors and questions from your home page, prices a first look and opens the report, and it asks before each
  paid step. Run again, it picks up where it stopped. Run by an agent or in CI, it spends nothing and prints the next
  command with its price.
- `marmalade init --site` for the same steps by hand, starter question packs for six kinds of business
  (`init --example`), `add-prompt --from FILE` to import a list of questions, `suggest --from FILE` to turn
  sales call notes or support tickets into questions with your agent, and `doctor`, the setup check.
- `marmalade audit yoursite.com`, a free site audit that needs no project and no key. It checks robots.txt, a CDN or
  firewall that turns AI bots away, llms.txt, the sitemap, text without JavaScript, structured data, thin pages and,
  for a site with docs, Markdown that coding agents can read. In a project it also checks that the pages AI cites are
  still there and indexable, and that your prices show without JavaScript.

### From answers to pages

- `marmalade analyse` builds the plan: five kinds of ranked action, each with instructions for your agent.
  It also finds open questions, where no competitor is named at all yet; pages of yours that AI cites but that
  return 404, say noindex or name another page as canonical, which `marmalade audit` checks; and review or GitHub
  pages that answers about you cite, to check against your facts.
- `marmalade next` says what to do now. `marmalade brief ID` writes a page brief from the answers and the pages they
  cite, `marmalade check FILE --for ID` holds a draft against it, and `marmalade verify` checks whether the work you
  shipped moved the answers.
- `marmalade why` compares the pages cited for a question with yours, and names the pages of yours that fit it.

### Reports and data

- A one-file HTML report, also as Markdown with `--md`. It opens with one sentence on how you did and the first three
  actions, and every answer is laid out to read.
- `marmalade card`, a "who AI names" image to share.
- `marmalade run` does the scan, analysis, report and Slack message in one command. `marmalade schedule` puts it on cron,
  launchd or GitHub Actions, and `marmalade slack` sends the report to Slack.
- `marmalade changes`, alerts in the report and the digest, and `marmalade export` to CSV.
- `marmalade traffic LOG` reads AI bots on your site and visits from AI answers from nginx, Apache, Caddy, Vercel,
  Cloudflare, Netlify or CSV logs. It is free and sends nothing anywhere.
- `marmalade volume`, AI search volume for every topic, brand and question, about a cent a refresh.

### Cost and safety

- Every scan prints its price before it asks, stays inside `max_cost`, and stores each answer as it arrives, so an
  error or Ctrl-C keeps everything already paid for.
- `marmalade cost` prices any setup, and docs/compare.md sets the paid trackers' list prices beside the same tracking
  here.
- Keys live in a `.env` file in the project, and a mistake in `marmalade.toml` ends in one plain sentence.

### For agents

- An MCP server with 24 tools, none of which spends money.
- Claude Code, Codex and Cursor plugins, four agent skills (`npx skills add AlexjComeau/marmalade`), `--json` output,
  and an AGENTS.md written into each project.

### The project

- A real example report in `examples/live-report/`, three "who AI names" cards in `examples/who-gets-named/`, a demo
  report on the web, diagrams, a glossary, issue templates and a pull request checklist.
- Tests on Linux and macOS, with Python 3.12 to 3.14, and on Windows as a report-only check.
