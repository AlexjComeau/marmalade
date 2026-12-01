# Other open source tools

Marmalade is one of several free, open source ways to see what AI assistants say about a brand. These are the
ones worth trying. Each has an open source licence, had a commit in the two months before the check, and
explains how it gets its answers. Checked on 30 November 2026. Features change, so read each repo before you
choose.

## Start here: OpenAEO

[OpenAEO](https://github.com/wespreadjam/openaeo) by Jam, MIT.

- **What you get:** your agent drafts the buyer questions and gets Claude's answers, and you copy in the rest
  from ChatGPT, Copilot, Gemini, Google's AI Mode and Perplexity. It then scores who gets named and cited,
  checks your site for AI crawlers and lists what to fix, with drafts.
- **Also in the repo:** Jam's notes and worked examples from their client audits, readable without the skill.
- **What it costs:** your time and your Claude plan. No API key.
- **Choose it** for a first audit, or to learn the method.
- **Choose Marmalade** when you want the same questions asked every week on seven engines without copying and
  pasting, every answer kept, and a noise band on each score so you can tell a real move from chance.

The two work well together. Run OpenAEO once, then keep tracking the questions that mattered with
`marmalade add-prompt`, one at a time or `--from` a file with one question per line.

## Trackers you run yourself

In order of GitHub stars on 30 November 2026.

| Tool | Licence | What it is | How it gets the answers | What you pay |
| - | - | - | - | - |
| [Elmo](https://github.com/elmohq/elmo) | MIT | A web app you host. It asks each question several times a day and stores every answer in PostgreSQL, with an API and an MCP server | Cloro, a scraping service, reads the ChatGPT, Gemini and Google apps; OpenRouter runs the grading | Cloro and OpenRouter. A hosted version starts at $29 a month |
| [Limelit Open](https://github.com/limelit-co/open) | Apache-2.0 | One program with its own SQLite file, a dashboard and an MCP server. A 0.1 pre-release | Claude, ChatGPT, Gemini and Perplexity by API, with web search on; Copilot and Google's AI Overviews and AI Mode by scraper | Your own keys. Its makers also sell a hosted version, Limelit Cloud |
| [GEO/AEO Tracker](https://github.com/danishashko/geo-aeo-tracker) | MIT | A dashboard, a command line and an MCP server covering ChatGPT, Gemini, Google AI Mode and Perplexity. Results stay in your browser by default | Bright Data's scraper API | Bright Data and the model calls, per run |
| [OneGlanse](https://github.com/oneglanse/oneglanse) | MIT | A web app you host (Docker and Node) that reads answers in a real browser signed in to your own AI accounts | Browser automation on the sites people use | A model key to grade the answers |
| [Ansvisor](https://github.com/ansvisor/ansvisor) | MIT | A platform on Supabase that tracks visibility and runs agents that suggest fixes and carry them out | Cloro or Anakin, two scraping services; you pick one | The scraping service, plus Supabase. Also sold as Ansvisor Cloud |
| [Canonry](https://github.com/Canonry/canonry) | MIT | A command line tool (`cnry`) with a dashboard, a REST API, an MCP server and Claude Code and Codex plugins. It also brings in Search Console, GA4 and AI crawler visits from your server logs | Provider APIs | Your own keys |

Smaller or more specialised:

- [aicw-ai-mentions](https://github.com/aichatwatch/aicw-ai-mentions) (MIT): a small command line tool and MCP
  server that asks ChatGPT, Claude, Gemini, Grok and Perplexity through their APIs and writes a local report.
- [LLM search citation analysis on Amazon Bedrock](https://github.com/aws-samples/sample-llm-search-citation-analysis-with-amazon-bedrock)
  (MIT-0): a reference build for teams on AWS, with scheduled runs and history. Sample code, so no support.

## Free tools for the site side

- [GEO Optimizer](https://github.com/Auriti-Labs/geo-optimizer-skill) (MIT): scores how ready a site is to be
  used in AI answers.
- [geo-seo-claude](https://github.com/zubair-trabzada/geo-seo-claude) (MIT): a Claude Code skill that audits a
  site for AI search.
- [llms-txt](https://github.com/AnswerDotAI/llms-txt) (Apache-2.0): the llms.txt proposal, with tools to build
  the file.
- [agent-traffic](https://github.com/mintlify/agent-traffic) (MIT): tells AI agents and crawlers apart from
  people in your traffic.

## How this list is chosen

- An OSI-approved open source licence.
- A commit in the two months before the check date.
- A tracker has to read real AI answers, and its README has to say how.
- Nobody paid to be listed, and none of these tools is connected to Marmalade.

Know a tool that belongs here, or see something out of date? Open an issue.
