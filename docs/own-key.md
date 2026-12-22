# Your own key: a router or a coding agent, with no Treg key

Marmalade asks AI engines one of three ways. A [Treg](https://treg.to) key reaches the apps buyers use. The other
two need no Treg key:

- **A coding agent on your machine.** Claude Code, Codex and Gemini CLI answer on the plan you already pay for.
  `marmalade start yoursite.com --engine claude_code` sets up a whole project this way, and `start` offers it
  when it finds a signed-in agent and no key. [Engines](engines.md) covers them.
- **A router of your own.** If you have a key for [OpenRouter](https://openrouter.ai), or any address that speaks
  the OpenAI chat format (LiteLLM, a gateway at work, Ollama or LM Studio on your machine), Marmalade can ask any
  model there. You pay the router, on the account you already have.

All three can sit in one project. The report keeps them apart, so the numbers never mix without saying so.

## Read this first: an API answer is not the app's answer

A model asked through a router is the maker's API. A buyer uses the app. The two are not the same product: the app
adds its own search, its own instructions and often a different model. Three comparisons in 2026 asked the same
questions both ways and found the brands or sources matched in a small share of cases, from under 3% to 27%
depending on the engine and on what was compared
([Surfer](https://surferseo.com/blog/llm-scraped-ai-answers-vs-api-results/),
[arXiv 2609.18729](https://arxiv.org/abs/2609.18729),
[H Company](https://hcompany.ai/geo-using-computer-use-agents-vs-api-limitations)).

So treat a router engine as its own measure: what software built on that model is told about you. That matters
more each month, as agents and assistants built on these APIs do more of the asking. It is not a cheaper copy of the
ChatGPT or Gemini rows. Marmalade labels it that way everywhere:

- The engine is named for the model, with "(API)" after it.
- The report's "By engine" table has a "How it is asked" column: App, API or Coding agent.
- Under the table, one line gives your share of answers for each way of asking.

Perplexity and Claude through Treg are also API answers, and the report says so in the same column.

## Set it up with OpenRouter

1. Put the key in `.env` in the project folder. Never in `marmalade.toml`, and never in a chat.

   ```
   OPENROUTER_API_KEY=your-key
   ```

2. Name the models in `marmalade.toml`, each as `api:` and then the model's name at the router:

   ```toml
   [scan]
   engines = ["api:openai/gpt-5.2", "api:perplexity/sonar"]
   ```

3. Run `marmalade doctor`. It shows the router, whether its key is set, whether web search is on, and the price of
   a scan. Then `marmalade scan --sample 10` for a first look.

With only `api:` engines and coding agents in the list, nothing in a scan needs a Treg key. To start a new project
that way, `marmalade start yoursite.com --engine claude_code` (or `codex`, `gemini_cli`): the agent drafts your
competitors and questions from your home page, then answers them, and grading stays off until you add a Treg key. Mix them with the Treg
engines whenever you like: `engines = ["chatgpt", "perplexity", "api:openai/gpt-5.2"]` asks two through Treg and one
through the router, and each bill goes to its own account.

`--engines` takes the same names for one run: `marmalade scan --engines api:openai/gpt-5.2 --sample 5`.

## Web search

Buyers' questions are about today's products, so by default Marmalade offers each model OpenRouter's web search
tool, with your country, and the model decides whether to search. That is how the apps behave. Each answer may run
up to 3 searches. The sources the model cites are stored as citations, the same as for any other engine.

Marmalade stores, for every router answer, the model that answered, the provider that served it, whether search was
offered and how many searches ran. Under the engine table, the report says in how many of its answers each model
searched the web.

`search = false` under `[router]` asks each model from what it knows, with no search. That is cheaper, and it
measures something different: what the model learned in training.

A model that takes no tools is asked without the search tool. Perplexity's Sonar models are the common case: they
search by themselves, and their sources are stored all the same. The router's refusal of the first try costs nothing.

Turning search on is OpenRouter's own feature. On another router Marmalade asks plainly, and a model that searches by
itself there still returns its sources.

## What it costs

There is no fixed price: each model has its own, and a search costs extra. Before a scan Marmalade prices a router
answer at a guess:

| Case | Guess per answer |
| - | - |
| OpenRouter with search on | $0.03 |
| Search off, or another router | $0.002 |
| A router on this machine | $0 |

On 2 December 2026 one answer from `openai/gpt-5-mini` with two searches cost $0.027 to $0.029, most of it the
searches at a cent each, and one from `perplexity/sonar` cost $0.005. Set `est` under `[router]` to change the guess
once you know your models. What is stored with each answer is what
the router says it billed, so `marmalade report` shows what you really spent.

`max_cost` caps a scan the same way as always: no call starts unless the estimate still fits. One thing is weaker
than through Treg. Treg refuses a single call that would cost more than its limit; a router has no such limit, so
one long answer from an expensive model costs what it costs. Each answer is limited to 6,000 tokens, the model's
thinking included, and 3 searches, to keep that small. When an answer runs into that limit it stops early, and the
report says in how many answers that happened. Start with `--sample 5` on a model you have not priced.

OpenRouter is prepaid credit, not a subscription. If you want answers on a subscription you already pay for, that is
the coding agents.

## Grading without a Treg key

Grading with [Jev](judging.md) normally goes through Treg. OpenRouter serves Jev itself, so when OpenRouter is your
router and its key is set, Marmalade grades through it and no Treg key is needed. With a Treg key set, grading
stays on Treg.

On another router with no Treg key, answers are not graded: the scan says so before it starts, and names are
matched by spelling alone. `judge = false` under `[scan]` makes that the setting.

## Another router, or one on your machine

```toml
[router]
base_url = "https://llm.example.com/v1"   # any address that speaks the OpenAI chat format
key_env = "LLM_GATEWAY_KEY"               # the NAME of the variable that holds the key
search = false
est = 0.004
```

- The address must be https, so the key is never sent in the clear. Plain http is allowed only for `localhost`.
- `key_env` is the variable's name. A value that looks like a key is refused, and so is `TREG_TOKEN` or any
  `MARMALADE_` variable: those go to their own services and never to a router.
- A router on this machine needs no key and bills nothing:

  ```toml
  [router]
  base_url = "http://localhost:11434/v1"   # Ollama

  [scan]
  engines = ["api:llama3.3"]
  judge = false
  ```

One project has one router. Every `api:` engine in it is asked there.

### A gateway that returns the apps' own answers

Some gateways speak the OpenAI chat format but ask the AI apps themselves, so what comes back is what the app showed.
Say so, and those engines are labelled as apps, without "(API)":

```toml
[router]
base_url = "https://gateway.example.com/v1"
key_env = "GATEWAY_KEY"
search = false
surface = "app"                           # the default is "api"
```

This changes the labels only, and it covers every `api:` engine in the project, answers already stored included.
Marmalade cannot check it: set it only when the gateway says it returns the app's answer. `marmalade doctor` shows
what you declared.

## On a schedule

cron, launchd and Task Scheduler read the key from `.env`, as they do the Treg key. The GitHub workflow that
`marmalade schedule --github` writes passes `OPENROUTER_API_KEY` from the repo's secrets. If `key_env` names
another variable, add a line for it under `env:` in that workflow.

## What still needs a Treg key

- The seven Treg engines, which are the only way to see what the apps and Google show.
- `marmalade init --site` and the drafting step of `marmalade start`. Without a key, write the questions yourself:
  `marmalade suggest` prints a brief for your agent.
- `marmalade volume`.
- `marmalade draft` with Claude. A coding agent can write the draft with no key: `--engine claude_code`.

## What is sent where

- To the router: each question, your country when search is on, and the name of the model. With grading through
  OpenRouter, also the answer, the brand names and domains, and your facts file.
- The key goes only to the router's address, as a header. A call never follows a redirect, the key is never
  printed, and an error message that quotes it has it removed.
- The router's key is not passed to a coding agent on your machine.
- `marmalade.toml` decides which variable is sent to which address. Read a `marmalade.toml` you did not write
  before you run a paid command in its folder, as you would a script. `marmalade doctor` shows the address and the
  variable.

[Security](../SECURITY.md) has the full list of what Marmalade guarantees.

## When something goes wrong

- **"OPENROUTER_API_KEY is not set"**: the key is not in the environment or in `.env` next to `marmalade.toml`.
- **"refused the key (401)"**: the key is wrong or was revoked. The scan stops at once and keeps what it has.
- **"no credit left (402)"**: add credit at the router and run the same command. It asks only what is missing.
  With very little credit left, OpenRouter can also refuse a call while others are still under way.
- **"turned the request down (404)"** or **(400)**: usually a model name the router does not have. Check the
  spelling against the router's model list.
- **Rate limits and outages** come back as failed answers that cost nothing. Run the scan again later that day.
- **No citations**: the model did not search, or the router does not return sources. The answer text is still
  read for brand names.

This path was run against OpenRouter on 2 December 2026: `openai/gpt-5-mini` with web search, `perplexity/sonar`,
grading with Jev, a wrong key, an unknown model and an account out of credit. Other routers are tested offline against
the same reply shapes. Tell us in an issue if yours answers differently.
