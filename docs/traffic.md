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
| Live fetches | ChatGPT-User, Claude-User, Perplexity-User, MistralAI-User, DuckAssistBot | An assistant read your page because a person asked it something, just now. The strongest signal there is |
| Search bots | OAI-SearchBot, Claude-SearchBot, PerplexityBot | Building the index an assistant searches before it answers |
| Training bots | GPTBot, ClaudeBot, CCBot, Bytespider, Amazonbot, Meta and others | Collecting pages to train models |

And one more: **visits from AI answers**, people who clicked a link in ChatGPT, Perplexity, Gemini,
Copilot, Claude and other assistants. They are found by the referrer, and by `utm_source=chatgpt.com`,
which ChatGPT adds to the links it cites.

The report gains a section with the bots, the pages they read most, the pages where they got errors
(a page an assistant keeps asking for and cannot get is worth fixing first), and the pages people
land on from AI answers. Agents can read the same data with the `get_ai_traffic` tool ([agent.md](agent.md)).

## Where to get your logs

| Where your site runs | What to pass |
| - | - |
| nginx | `/var/log/nginx/access.log`, and the rotated `access.log.1`, `access.log.*.gz` |
| Apache | `/var/log/apache2/access.log` (Debian, Ubuntu) or `/var/log/httpd/access_log`, in the combined format |
| Caddy | its access log, as JSON lines |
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

## Things to know

- **A user agent can be faked.** These figures count what the log says. They do not check that a request
  from "GPTBot" really came from OpenAI's addresses.
- **A CDN hides cached hits.** If a CDN serves a page from its cache, your server never sees the request.
  The CDN's own logs, where you have them, are the complete picture.
- **Blocked bots still show up.** A bot your site turns away is counted with its errors. If a robots
  or firewall rule is blocking AI bots by accident, the site audit (`marmalade audit`) names it. It asks for your home
  page under each bot's name, so it catches rules keyed on the name; a rule that checks the bots'
  real network addresses only shows up in your CDN's own logs.
