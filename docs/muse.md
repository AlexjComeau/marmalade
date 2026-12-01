# Run Marmalade from Muse

[Muse](https://muse.ai) is Meta's personal AI agent. It runs on a computer of its own in Meta's cloud (Meta calls
it the Muse Secure VM), so it can install Marmalade, run the scans, keep your Treg key in its credential store
and come back when the report is ready. You do all of it from the chat, on your phone if you like. This page
follows a real setup, for a mortgage broker's site, with the names left out.

## One message to start

> Set up and run marmalade https://github.com/AlexjComeau/marmalade for yoursite.com

Muse reads the repository, installs Marmalade in its workspace and reads your home page. From that it builds the
project: your brand, the competitors it finds, about 25 questions in a buyer's words across the topics your site
covers (for the broker: first-time buyers, pre-approval, rates, renewal, refinancing, buying while self-employed,
home equity, choosing a broker), and a facts file from the home page. It shows you the questions as a CSV before
anything is asked, and the prices:

- A first look, 10 questions on ChatGPT, Google AI Overviews and Perplexity: about 5 cents.
- The full scan, every question on six engines: about 60 cents.

Both go through Treg, the service that asks the engines, paid per answer with one key.

## The key stays out of the chat

Muse asks whether you have a Treg key, with three buttons: you have one, you need to create one, hold off for
now. A new verified account at [treg.to](https://treg.to) came with $1.00 of free credit on 26 November 2026,
enough for the first look many times over.

Tap "I have a Treg key" and Muse opens its secure credentials store: a sheet outside the chat, with the service
(treg.to) and a field for the key. What you type there never enters the conversation. Meta's documentation says
the agent only ever holds a stand-in token, and the real key is put into each request as it leaves Muse's machine.
Marmalade's own rule is the same: a key is never pasted into a chat.

Muse then asks once more, "Allow Muse to share information with treg.to?", with Allow once and Always allow this
site. Either one lets the scan run.

## The first look

Muse runs it in the background and comes back when it is done, a few minutes later. For the broker, the message
read like this:

> First look is done: 30 answers, 10 questions, 3 engines, $0.05 spent.
>
> - The brand was named in 0 of the 30 answers.
> - Two national comparison sites lead, named in 7% each.
> - On "Who is the best mortgage broker in [the city]?", an untracked name leads: a local team, named in all
>   3 answers to that question.
> - Small sample, so read the zero as a starting point, not a verdict. The full scan is 150 answers.
>
> The top next step from the scan is a page answering that question. The full report is attached.

The report comes as one HTML file, about 170 KB for 30 answers, and the chat shows its first screen: the
headline, the three numbers and how to read them. Open it from the message. Under it, Muse offers the next
moves as buttons:

- Run the full scan ($0.58)
- Get the page brief, for the question the untracked team wins
- Add that team as a competitor

Those are Marmalade's own next steps, the ones `marmalade next` prints, with the prices it gives. Nothing paid
runs until you tap.

## After that

- Ask for the report any time: "Send me the latest Marmalade report." Muse attaches the file from its machine.
- Ask what moved: "Run the Marmalade scan again and tell me what changed." The report compares with the last
  scan and says whether a move is inside the noise band.
- Ask for a page: "Get the brief for the [city] question and draft the page." Marmalade writes the brief, and
  Muse drafts from it and runs the draft check.
- The project lives in Muse's workspace, and the key in its credential store. To take the project with you, ask
  Muse for the folder: `marmalade.toml`, `facts.md` and `marmalade.db` are the whole project.

Muse's computer is in Meta's cloud, not on your network: it reads your public site, not a staging server.

## Muse Code

Muse Code, Meta's terminal coding agent, reads the `AGENTS.md` that `marmalade init` writes in a project, and it
can run Marmalade's MCP server. Add it to `~/.config/muse/settings.json`, which Meta's documentation says must
carry `"schema_version": 1`:

```json
{
  "schema_version": 1,
  "mcp_servers": {
    "marmalade": {
      "transport": "stdio",
      "command": "marmalade",
      "args": ["-C", "/path/to/your/project", "mcp"],
      "mode": "optional"
    }
  }
}
```

The tools are listed in [agent.md](agent.md). None of them spends money: a paid step reaches the agent marked
`paid`, with its price, and the agent runs it only after you say yes.
