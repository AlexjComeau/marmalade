# The site audit and the AI-readiness score

`marmalade audit yoursite.com` reads a site the way AI bots do and answers one question: can they use it? It runs up
to 20 checks in five groups (19 for a site you name; the price check needs a project), gives one score out of 100, and
prints the command that drafts each fix beside the failure. It is
free, needs no key and, with a site name, no project. Inside a project, `marmalade audit` checks your own site and puts
what failed on your plan.

```
$ marmalade audit quillbase.example

Can AI bots read quillbase.example?
AI-readiness: 30 of 100

Can AI bots get in?
  FIX   robots.txt                     blocks OAI-SearchBot
                                       -> Let AI bots read the site: `marmalade robots quillbase.example`
  ok    signals against AI answers     nothing asks AI to stay out of answers
  ok    limits on quoting              no limit on quoting in the 2 pages read
  ok    pages kept out of the index    the 2 pages read can be indexed

Is the text there without JavaScript?
  ok    text without JavaScript        336 words readable without JavaScript

Can agents read it as plain text?
  FIX   llms.txt                       not found
                                       -> Add an llms.txt: `marmalade llms-txt quillbase.example`
  FIX   Markdown twins                 no Markdown twin answers for quillbase.example or quillbase.example/pricing
                                       -> Give AI a Markdown copy of each page: `marmalade twins quillbase.example`

3 to fix.
The score is held at 30 until "robots.txt" is fixed: nothing else helps before that.
`marmalade audit quillbase.example --kit DIR` writes every fix it can draft into one folder.
```

(The sample leaves out two groups, and the benchmark lines under the score, to stay short.)

## What it checks

| Group | Check | It fails when | The fix |
|---|---|---|---|
| Can AI bots get in? | robots.txt | a bot that answers questions (OAI-SearchBot, ChatGPT-User, Claude-SearchBot, Claude-User, PerplexityBot, Perplexity-User, Bingbot) may not fetch the home page | `marmalade robots` |
| | CDN or firewall | the page a browser gets is refused to a request that says it is OAI-SearchBot or PerplexityBot (refusing only GPTBot or ClaudeBot, which collect training data, passes) | a rule in your CDN |
| | signals against AI answers | robots.txt carries `Content-Signal: ai-input=no` or `search=no` | remove the line |
| | limits on quoting | the home page or a sampled page carries `nosnippet` or `max-snippet:0` | remove the tag or header |
| | pages kept out of the index | the home page or a sampled page is `noindex`, or its canonical names another page | remove the tag, or fix the canonical |
| Is the text there without JavaScript? | text without JavaScript | the home page has almost no text before scripts run | prerender or render on the server |
| | pages with their own text | pages hold little beyond the shared menu and footer | write them |
| | prices without JavaScript | in a project: a price from your facts.md does not show on the pricing page before scripts run | render the prices in the HTML |
| Does the site say who you are? | structured data | the home page has no JSON-LD | `marmalade identity` |
| | names who runs the site | no JSON-LD names the organization or person behind the site | `marmalade identity` |
| | links to your other profiles | nothing links your GitHub, LinkedIn and the like (`sameAs`) | `marmalade identity` |
| | one name everywhere | the title, the structured data and the page use different names | pick one |
| | a description | the home page has no meta description | add one |
| Can agents read it as plain text? | llms.txt | there is none | `marmalade llms-txt` |
| | llms-full.txt | there is none | `marmalade twins --full` |
| | Markdown twins | `/pricing.md` does not answer for `/pricing` | `marmalade twins` |
| | docs for coding agents | the docs are not served as Markdown | `marmalade twins` |
| Can your pages be found? | sitemap | there is no sitemap.xml | publish one |
| | sitemap named in robots.txt | robots.txt has no `Sitemap:` line | `marmalade robots` |
| | dates in the sitemap | fewer than half of the entries carry `<lastmod>`; for a sitemap index, the entries of the first sitemap in it that can be read | add the dates |

A check that could not run (the site timed out, the sitemap is too small to sample) prints as `SKIP` and counts for
neither side. The audit reads the home page, robots.txt, the sitemap, llms.txt and a few pages from the sitemap.

For llms.txt, llms-full.txt, a Markdown twin, `/docs` and the docs files, only a 200, 404 or 410 says whether the thing
is there. A refusal, a timeout or a server error prints as `SKIP`, "could not check".

Words are what lies between spaces. Chinese, Japanese, Thai, Lao, Khmer and Burmese are written without them, so there
two letters count as one word. A canonical that spells the same page another way (`/docs/index.html` for `/docs/`,
`www.`, `http`, a trailing slash) does not count as naming another page.

Blocking the bots that only collect training data (GPTBot, ClaudeBot, CCBot, Google-Extended) is your choice. It fails nothing and costs no points.

Some sites answer `/` with a page that only sends the visitor on, to `/en/` for instance. When that page has under 50
words and an `http-equiv="refresh"` of 5 seconds or less to an address on the same site, the audit reads that address
once and judges it as the home page, and says so beside "text without JavaScript". It does not follow a second forward,
or one that leaves the site. `audit --all` lists the front address as a redirect.

## How robots.txt is read

The way the large crawlers read it, after [RFC 9309](https://www.rfc-editor.org/rfc/rfc9309.txt) and Google's page
[How Google interprets the robots.txt specification](https://developers.google.com/search/docs/crawling-indexing/robots/robots_txt):

- A bot follows the groups that name it, all of them joined, and the `*` groups only when none does. The name has to
  match as a whole, in any case: a group for `Claude` says nothing to `ClaudeBot`.
- Of the `Allow` and `Disallow` rules that match an address, the longest decides, and `Allow` wins a tie.
- `*` stands for any run of characters, `$` at the end of a rule for the end of the address.
- An empty `Disallow:` closes nothing. Lines such as `Sitemap:` and `Crawl-delay:` are skipped. The first 500 KiB
  are read.

The same reading serves `marmalade robots`, `marmalade fix` and `audit --all`. When robots.txt answers the check with
anything but the file, 404 or 410, it is asked for once more under the name of an answer bot (OAI-SearchBot), since a
refusal may be for the check's own name. If that gets the file, its rules are read. A 4xx other than 429 is no rules
to a crawler, so the check passes and says so. No answer, 429 or a server error is reported as not checked. A reply
that opens like a web page is still read for rules.

## How the other checks read a page and a sitemap

- A tag inside an HTML comment, conditional comments included, is not on the page. A comment that never closes takes
  the rest of the page, as in a browser.
- A robots meta tag counts in the `<head>` and in the `<body>`. A canonical link is read from the `<head>`.
- An `X-Robots-Tag` line that names a training bot alone is your choice and fails nothing.
- When robots.txt names several sitemaps, up to five are asked until one has entries: `sitemap.xml`,
  `sitemap-index.xml` or `sitemap_index.xml` first, then the rest in the file's order. The sitemap line says which was
  used. Addresses and dates written in CDATA are read.
- When robots.txt itself could not be read, "signals against AI answers" and "sitemap named in robots.txt" are
  "could not check": nobody read the file, so nothing is known about what it says.

## How the score is computed

Each check has a weight. The score is the weight of the checks that pass, over the weight of the checks that could be
judged, times 100.

| Group | Weight, of 712 | Checks and weights |
|---|---|---|
| Can AI bots get in? | 355 | robots.txt 95, CDN or firewall 90, signals 60, quoting 60, index 50 |
| Is the text there without JavaScript? | 185 | text 85, prices 60, pages with their own text 40 |
| Does the site say who you are? | 77 | names who runs it 20, structured data 18, one name 15, profiles 12, description 12 |
| Can agents read it as plain text? | 61 | llms.txt 22, docs 15, twins 14, llms-full.txt 10 |
| Can your pages be found? | 34 | sitemap 20, dates 8, named in robots.txt 6 |

Getting in is half of the score, and the text being there without JavaScript is a quarter.

Six facts hold the score down whatever else passes, because the rest cannot help until they are fixed:

| When | The score is at most |
|---|---|
| robots.txt turns the answer bots away | 30 |
| the CDN or firewall refuses them | 30 |
| the home page is `noindex` | 30 |
| robots.txt asks AI to stay out of answers | 40 |
| the home page may not be quoted | 40 |
| the home page has almost no text before JavaScript runs | 50 |

The weights are in `marmalade/ready.py`, in one table. They are a judgement about what keeps a site out of AI answers,
ordered by how much each one blocks, and they are the same for every site. The score says how ready a site is to be read.
It says nothing about whether AI recommends you: that is what a scan measures.

`--json` gives the same result for a script or an agent: `score` (the number, how many checks passed, failed and were
skipped, `capped_by` when a cap applies, and `held`, every fault that holds the score down with its limit, lowest
first) and `checks`, each with `ok` and `detail`. Two faults with the same limit are named together in the closing
line, because fixing one of them alone does not free the score.

## Your score beside others

Two things tell you whether a score is good.

**Where it sits among startup sites.** Directly under the score, the audit says what share of a few thousand real
startup sites scored lower. When your site fails a check that at least three in four of them pass, a second line names
up to four of those checks with the share that pass each. [The benchmark](benchmark.md) says which sites these are and
what the number does and does not mean. In a project, the price check is left out of the comparison, because none of
the benchmark sites had it; when that gives another score than the one above, the line says which score it compares.
With `--json`, the `benchmark` key holds `compared_score`, `higher_than` (a whole percent), `sites`, `made`, `source`,
and in `pass_share` the share that pass each check you fail.

**Your rivals, check by check.**

```
marmalade audit yoursite.com --vs rival.com another-rival.com
marmalade audit --vs
```

`--vs` audits your site and up to four others at once and prints one table: a row for each check, a column for each
site, with `pass`, `FIX`, or `-` for a check that could not be judged. Under it are two short lists: the checks they
pass and you fail, each with the command that drafts your fix when there is one, and the checks you pass and they fail.

In a project, `--vs` with no sites after it uses the sites of the competitors in `marmalade.toml`, and reads your site
and theirs with the `path` the file gives, as `marmalade audit` does. A competitor with no site is left out and named,
and so is every one past the fourth.

Each site is named as it finishes. A site that cannot be read, or is not finished after three minutes, gets an empty
column and a line saying why. The table and the lists stay under 100 characters wide; a command is never cut, so a very
long site name can make its line longer.

It reads each site's public pages with the same requests the audit makes for any site. No result is saved and the price
check is not run. `--vs` cannot be combined with `--all`, `--pages`, `--batch`, `--csv`, `--kit`, `--repo`,
`--training` or `--badge`. `--json` carries every site's results.

## A badge for your README

```
marmalade audit yoursite.com --badge
```

also prints the Markdown for a badge with the score, such as `AI-readiness | 86/100`. It is static: right on the day of
the audit, so paste it again after a fix. A click on it leads here, to how the score is computed.

## The fix kit

```
marmalade audit yoursite.com --kit fixes
```

writes a draft of every fix the audit can make into one folder:

| File | Written when | What it is |
|---|---|---|
| `robots.txt` | the answer bots are blocked, or the sitemap is not named | your own file with the smallest change that lets them in (see below) |
| `llms.txt` | there is none | an index of your key pages, from their titles and descriptions |
| `identity.html` | the site does not say who runs it | the JSON-LD to paste into your home page's `<head>` |
| `twins/`, `llms-full.txt` | there are no Markdown copies | a Markdown copy of up to 30 pages, and all of them as one file |
| a key file, such as `9dc6…7a.txt` | always | the IndexNow key, for `marmalade indexnow` |
| `marmalade-gate.yml` | always | a workflow that fails a pull request which undoes the fixes |
| `CHECKLIST.md` | always | where each file goes for your framework, as steps that end in one pull request |

`CHECKLIST.md` is written for a coding agent: open the site's repository, hand it the folder, and it has the steps. It
knows where files go in Next.js, Astro, Hugo, Jekyll, Docusaurus, Nuxt, SvelteKit, Gatsby, Eleventy, Vite and plain
HTML. It tells the framework from the page; `--repo DIR` points it at the site's code on disk, which is surer.

The kit also lists what it could not draft, with what to change: a CDN rule, a page that needs JavaScript, a missing
sitemap. Nothing is uploaded and nothing on your site is changed. Every file is a draft to read before it ships.

`--training block` adds a group to the drafted robots.txt that turns away the bots that only collect training data, and
`--training allow` lets them in. The default, `keep`, leaves them as your file has them.

## robots.txt on its own

```
marmalade robots yoursite.com
marmalade robots yoursite.com --training block --out robots.txt
```

prints your robots.txt with the smallest change that lets the answer bots read the site, and one sentence for each
change. Your own rules stay: a path closed to every crawler stays closed to the bots it lets in, the rules written for
other crawlers are not touched, comments and line endings are kept. A file that needs no change comes back as it was.
When the file closes the site to every crawler, the draft says so first, as that is usually deliberate.

## Many sites at once

```
marmalade audit --batch sites.txt --csv scores.csv
```

scores every site in a file (one per line, `#` starts a comment), four at a time, and appends each to the CSV as it
finishes: the score, the check that caps it if one does, how many checks passed and failed, and one column for each
check (`pass`, `fix` or `skip`). Run it again and it asks only the
sites that have no score yet, so a long list can be stopped and picked up. It ends with the middle score and the checks
that fail most often.

## Every page

```
marmalade audit yoursite.com --all
marmalade audit yoursite.com --all --pages 5000 --csv pages.csv
```

The audit judges a handful of pages. `--all` then reads every page your sitemap lists, up to `--pages` of them (500
unless you say otherwise, 5,000 at most), and names the ones AI bots cannot read or will not use. With no sitemap it
can read, it follows the links from your home page instead, and says so. It asks at most four pages at a time.

| A page is listed when | What it means |
|---|---|
| it does not answer 200 | an error status, no answer, a redirect that does not end, or a challenge page |
| robots.txt keeps out a bot that answers questions | the bots are named; keeping out training bots is your choice and is not listed |
| it is marked `noindex` | in a meta tag or the `X-Robots-Tag` header |
| its canonical names another page | AI is pointed to that page instead |
| it has fewer than 50 words before JavaScript runs | there is next to nothing to read |
| it carries `nosnippet` or `max-snippet:0` | AI answers may not quote it |
| it has fewer than 60 words of its own | once the text it shares with other pages is taken out |
| its address redirects to another page | worth updating the sitemap or the link |

The text shows up to ten pages for each problem. `--csv FILE` writes one row for every page looked at, with its status,
its word counts, its title and what is wrong. It replaces a file only when `--all` wrote it. `--json` carries the same
list under `pages_read`. The score does not change: it stays the site audit's, so you can compare it with other sites.

Some pages are listed apart, under "could not be read this time", and are not counted as problems:

- A page that answers "429, too many requests". The run waits and goes on one page at a time, and stops after 5 pages in
  a row that still answer 429 after a wait.
- Three or more pages in a row with no answer. A single page with no answer is asked once more and then listed as a
  problem. After 40 in a row the run pauses, tries that stretch once more, and stops if it is silent again.
- A page that did not arrive in full in time.

A run that stops says how many pages it did not try.

What to know before acting on the list:

- A sitemap that robots.txt names, or one that is there, and cannot be read or is cut short is named, and the run then
  does not say that no page has a problem.
- Words are what lies between spaces. In Chinese, Japanese, Thai, Lao, Khmer and Burmese, which are written without
  them, two letters count as one word. The list counts the words in a page's blocks of text, so its figure for the home
  page can be a few words under the one in the "text without JavaScript" check, which counts every word shown.
- `/docs/` and `/docs/index.html` are one page, and so are two addresses that differ only in tracking tags such as
  `utm_source` or `ref`.
- "Words of its own": on up to 12 pages, text that another page or the home page also shows does not count, as in the
  audit's own check. On more pages than that, a line has to show on 5 of them to count as menu or footer, so a page that
  lists your posts in full does not leave every post looking empty. The other side of that: a template shared by only 2
  to 4 pages counts as each page's own text, so nearly empty pages of that kind are not listed as thin.
- A page that robots.txt closes to unnamed crawlers is not opened.
- The robots.txt rules are read as the site audit reads them (see "How robots.txt is read" above).
- Compressed sitemaps (`.xml.gz`) are unpacked in memory, to no more than a plain one of the same kind would be read.
- It does not run JavaScript, and it asks as Marmalade, so a firewall that treats AI bots differently is what the
  "CDN or firewall" check is for.

## A page to hand on

```
marmalade audit yoursite.com --html
marmalade audit yoursite.com --all --html findings.html --open
marmalade audit yoursite.com --vs rival.com --html
```

`--html` writes the audit as one file that opens in any browser: `marmalade-audit.html` in the current folder, or the
name you give, which has to end in `.html`. Put the site before `--html`. `--open` opens it in your browser, and
says so when there is no screen to open it on. The terminal output gains a last line naming the file, and `--json` gains
`"html"` with the path.

The page has the date, the score, the sentence about what holds it down, the comparison with startup sites, every check
with its detail, and the command that drafts each fix. With `--all` it lists every page of every problem, the ones
past the tenth folded. With `--vs` it adds the table and the two lists under it. In a project it also names the pages
AI answers cite that are gone or hidden.

The checks, the line about what holds the score down, the page list and the rival table are worded as the terminal words
them. The page adds its own heading, the date and a closing note on what the score is. With `--vs` it also carries the
full list of checks for your own site, which the comparison in the terminal does not print.

The file holds its own styles, follows the reader's light or dark setting and prints. It runs no script and fetches
nothing, and only web addresses become links. It is written in English.

A file that `--html` did not write is never replaced. When the site cannot be read, no page is written and the command
says so.

## Telling search engines a page changed

```
marmalade indexnow --site yoursite.com --new-key
marmalade indexnow --site yoursite.com --key KEY https://yoursite.com/new-page
```

[IndexNow](https://www.indexnow.org/) is how a site tells Bing, and the engines that share its feed, that a page is new
or changed, so they fetch it now. Copilot answers from Bing's index, and ChatGPT's search draws on it. `--new-key` writes the key file to
upload; the second command sends up to 10,000 addresses once that file is live, and checks first that it is. In a project
the key is remembered, so `marmalade indexnow URL` is enough. A site in a folder keeps its key file in that folder and
sends only the pages under it.

## Related

- [The benchmark](benchmark.md): the startup sites a score is compared with
- [`marmalade twins`](twins.md): the Markdown copies, and how each host serves them
- [`marmalade identity`](identity.md): who the site says you are
- [`marmalade gate`](gate.md): the same checks on every pull request
- [How the numbers are computed](scoring.md): the scores a scan gives, which are a different thing
