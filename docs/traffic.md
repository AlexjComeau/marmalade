# AI on your site

The scans tell you what AI assistants say. Your server logs tell you what they read, and how many people
they send you. `marmalade traffic` reads those logs on your machine, for free ([where your data goes](faq.md#can-i-self-host-it-where-does-my-data-go)).

```bash
marmalade traffic /var/log/nginx/access.log*     # every file, rotated ones included
marmalade traffic                    # what is stored, for the last 30 days
marmalade traffic --days 7 --json    # for scripts and agents
```

It counts three things.

| What | Who | What it means |
| - | - | - |
| Live fetches | ChatGPT-User, Claude-User, Claude-Agent, Perplexity-User, MistralAI-User, DuckAssistBot, Amzn-User, Google-Agent, Google-GeminiNotebook, meta-externalfetcher | An assistant read your page because a person asked it something at that moment. The strongest signal there is |
| Search bots | OAI-SearchBot, Claude-SearchBot, PerplexityBot, Amzn-SearchBot, MistralAI-Index, meta-webindexer | Building the index an assistant searches before it answers |
| Training bots | GPTBot, ClaudeBot, CCBot, Bytespider, Amazonbot, MistralAI-Training, meta-externalagent and others | Collecting pages to train models |

Claude-Agent and Google-Agent use a whole browser, so only the pages they open are counted, not the stylesheets,
scripts and images that come with them.

And one more: **visits from AI answers**, people who clicked a link in ChatGPT, Perplexity, Gemini,
Copilot, Claude and other assistants. They are found by the referrer, and by `utm_source=chatgpt.com`,
which ChatGPT adds to the links it cites.

The report gains a section with the bots, the pages they read most, the pages where they got errors
(a page an assistant keeps asking for and cannot get is worth fixing first), and the pages people
land on from AI answers. Agents can read the same data with the `get_ai_traffic` tool ([agent.md](agent.md)).

## Real bots and fake ones

Anyone can send "GPTBot" as their user agent. So when your log holds each visitor's address, Marmalade checks
every bot whose company publishes its addresses against that company's own list:

| Company | Bots checked | List |
| - | - | - |
| OpenAI | GPTBot, OAI-SearchBot, ChatGPT-User | [gptbot.json](https://openai.com/gptbot.json), [searchbot.json](https://openai.com/searchbot.json), [chatgpt-user.json](https://openai.com/chatgpt-user.json) |
| Anthropic | ClaudeBot, Claude-SearchBot, Claude-User | [bots.json](https://claude.com/crawling/bots.json) |
| Perplexity | PerplexityBot, Perplexity-User | [perplexitybot.json](https://www.perplexity.ai/perplexitybot.json), [perplexity-user.json](https://www.perplexity.ai/perplexity-user.json) |
| Mistral | MistralAI-User, MistralAI-Index | [mistralai-user-ips.json](https://mistral.ai/mistralai-user-ips.json), [mistralai-index-ips.json](https://mistral.ai/mistralai-index-ips.json) |
| Amazon | Amazonbot, Amzn-SearchBot, Amzn-User | [amazonbot-ip-addresses.json](https://amzndevresources.com/amazonbot/amazonbot-ip-addresses.json), [searchbot-ip-addresses.json](https://amzndevresources.com/amazonbot/searchbot-ip-addresses.json), [amznuser-ip-addresses.json](https://amzndevresources.com/amazonbot/amznuser-ip-addresses.json) |
| Google | Google-Agent | [user-triggered-agents.json](https://developers.google.com/static/crawling/ipranges/user-triggered-agents.json) |
| DuckDuckGo | DuckAssistBot | [duckassistbot.json](https://duckduckgo.com/duckassistbot.json) |
| Common Crawl | CCBot | [ccbot.json](https://index.commoncrawl.org/ccbot.json) |

A request from a listed address is **verified**. One from any other public address is **fake**: it is left out of
every count and shown on its own, so a scraper wearing GPTBot's name does not inflate your numbers or your error
list. A bot Marmalade has no list for is counted from what the request says (`-` in the table): those of
Meta, ByteDance and Cohere, and Claude-Agent, Google-GeminiNotebook and MistralAI-Training. The lists are fetched when you import a log and kept for a week;
`--no-verify` skips them.

If no request at all matches its company's list, the usual cause is a log that records your proxy's or CDN's
address instead of the visitor's. Marmalade then calls nothing fake and says so. Log the real client address
(`X-Forwarded-For`, or `CF-Connecting-IP` behind Cloudflare) to get the check.

## Pages no AI bot has read

When the site audit (`marmalade audit`) has read your sitemap, `traffic` also lists the sitemap's pages that no AI
bot asked for in the period. A page no bot has read cannot be cited from what the bots know; check that it is
linked, in the sitemap the bots read, and not blocked.

## Where to get your logs

| Where your site runs | What to pass |
| - | - |
| nginx | `/var/log/nginx/access.log`, and the rotated `access.log.1`, `access.log.*.gz` |
| Apache | `/var/log/apache2/access.log` (Debian, Ubuntu) or `/var/log/httpd/access_log`, in the combined format |
| Caddy | its access log, as JSON lines |
| IIS | the `u_ex*.log` files in `C:\inetpub\logs\LogFiles\W3SVC1` (the number is the site's), in the default W3C format |
| cPanel and most shared hosting | download the raw access log from the control panel |
| Vercel | a log drain to a file or service you can export as JSON lines |
| Cloudflare | Logpush or Instant Logs as JSON lines, on the plans that have them |
| Netlify | a log drain, exported as JSON lines |
| Anything else | CSV or JSON lines with a user agent, a path or URL, a referrer, a status and a time |

`.gz` files are read as they are. Importing the same file twice counts nothing twice. For each day, bot and page, Marmalade keeps the larger
of what it stored before and what the new import found. So a daily
import of `access.log*` is safe, even after the oldest hours of a day have been rotated away. A day split
across two files is counted whole when both are in the same command, which `access.log*` does for you.

Server logs are often readable only by root. Run the command with `sudo`, or copy the files somewhere you
can read them first.

## No server logs? Use your analytics export

Many hosted sites give no access logs. Your analytics still knows which visits came from an AI assistant, so download
its sources or referrers report as CSV and pass that file:

```bash
marmalade traffic sources.csv
```

```
15 visitors from AI assistants (sources.csv).

By assistant:
        12  ChatGPT
         3  Perplexity
```

It reads the exports of Google Analytics 4 (Traffic acquisition, or any report with "Session source / medium"),
Plausible (`sources.csv` or `referrers.csv`), Fathom, Matomo and Simple Analytics, and any other CSV with a source or
referrer column beside a count of visits. A file is told by its columns, so the name does not matter. When the export
has landing pages, the top ones are listed. A CSV that is neither an export it knows nor a server log is named and skipped.

An export is read and added up on the spot. Nothing from it is stored, so it does not appear in the report, and it
says nothing about bots: analytics counts people. Plausible's two files describe the same visitors, so pass one of
them. Visits that arrive with no referrer are in no export, so the real number is higher than any tool shows.

## Visits that reach a goal

List the pages that mean a visit paid off, a finished signup or a booked call, in `marmalade.toml`:

```toml
[report]
goals = ["/signup/done", "/book/thanks*"]   # a trailing * matches every page under it
goal_value = 120                             # optional: your own figure for one goal
```

`marmalade traffic` then counts the visitors who arrived from an AI answer and reached a goal page within 7 days,
each visitor once, credited to the last assistant they came from. With `goal_value` it adds an estimate in money,
which is your figure times the count, not tracked sales.

- **Visitors are matched by address and browser.** People behind one office connection can merge into one, and one
  person on two devices counts twice. Read the count as an estimate.
- **Matching works within one import.** An arrival in Monday's log and a signup in Tuesday's only match when both
  files are imported together: pass every rotated file in one run.
- **Logs read before you set goals need reading again.** The goal pages are picked out on import.
- **The log needs the client's address.** A log that records only a proxy's address merges every visitor into one.

## Things to know

- **A user agent can be faked.** Bots from the six companies above are checked against their addresses when the
  log has them. The others, and every referrer, are counted from what the request says.
- **A CDN hides cached hits.** If a CDN serves a page from its cache, your server never sees the request.
  The CDN's own logs, where you have them, are the complete picture.
- **Blocked bots still show up.** A bot your site turns away is counted with its errors. If a robots
  or firewall rule is blocking AI bots by accident, the site audit (`marmalade audit`) names it. It asks for your home
  page under each bot's name, so it catches rules keyed on the name; a rule that checks the bots'
  real network addresses only shows up in your CDN's own logs.
