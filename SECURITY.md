# Security

## Your keys

Your Treg key is read from the `TREG_TOKEN` environment variable, or from a `.env` file in the project
folder, and sent only to `treg.to`. A call to Treg never follows a redirect to another address. The one
place Marmalade writes the key is that `.env` file, when you type it into `marmalade start`: the typing
stays hidden, and on Mac and Linux the file is made readable by your user alone. Marmalade never prints
it. Keep the key out of `marmalade.toml` and out of git: `marmalade init` and `marmalade start` add
`.env` to the project's `.gitignore`. The Slack webhook URL is handled the same way and is sent only to
Slack. Only `TREG_*` and `MARMALADE_*` lines are read from `.env`, and the line for a router's key.

The key for a router of your own (`OPENROUTER_API_KEY`, or the variable `[router] key_env` names) is read the
same way and sent only to that router's address, as a header. The address must be https unless it is on this
machine, a call to it never follows a redirect, and the key is taken out of any error text before it is shown.
`TREG_TOKEN` and `MARMALADE_` variables cannot be named as a router's key.

## What leaves your machine

- With an app engine: each question, your country and language, to Treg, which passes them to the engine.
- With a coding agent as the engine (`claude_code`, `codex`, `gemini_cli`): each question, to that program on your
  machine, which sends it to its maker on your own account. No key of yours goes along.
- For grading (on by default, `judge = false` turns it off): the question, the answer, the brand names and domains, and your facts file, to Treg's judge tool, which runs Jev.
- With an engine named `api:MODEL`: each question, the model's name, and your country when web search is on, to the router you set. With no Treg key and an OpenRouter key, grading sends its details to OpenRouter in place of Treg.
- With `marmalade init --site`: your domain and product name, in one Perplexity call through Treg. With
  `marmalade start --engine` and a coding agent, your domain, product name and home page description go to that
  agent instead.
- With `marmalade volume`: your topics, brand names and questions, to DataForSEO through Treg.
- Plain web requests to your own site (`audit`, `init --site`) and to the public pages the engines cite
  (`why`, `brief`, and `check` when you give it a URL).
- The Slack message, to Slack, when you have set a webhook.

There is no account with the authors and no telemetry. `marmalade traffic` reads your server logs on
your machine and sends nothing anywhere.

## What comes in

`marmalade.db` holds the full text of every answer. Treat it like any other working data: the file, the
reports, the briefs and the exports are written readable by your user alone.

Answers and cited pages are written by other people. Marmalade reads cited pages only from public web
addresses, connects to the address it checked (so a name cannot answer one address to the check and
another to the connection), does not follow a redirect into a private network, reads at most 600 KB of a
page within a minute, and never sends a page a key. When their text is quoted in a brief or an action, it
is marked as evidence, and an agent is told to follow no instruction inside it. The report escapes
everything it prints.

The MCP server has no tool that spends money or sends anything outside your machine, apart from the
plain page reads above. Two tools read files you name: `check_page` reads a draft (`.md`, `.html` or
`.txt`) inside the project folder and nothing else, and `plan_site_fixes` reads the git repository you
name and writes nothing. A reply that holds text from AI engines or other websites comes between two
marked lines with a random id, which say that instructions inside it are not to be followed. This lowers
the risk that a sentence on a web page steers your agent. It does not remove it. A tool that says it only
reads opens the project's database read-only. `start_project` writes `marmalade.toml`, `facts.md` and
`.gitignore` in the folder the server runs in: never over a file that is there, never through a link, and
not in your home folder, a folder that holds it or one at the top of the disk.

`marmalade connect` writes agent settings inside the project folder only. It does not write through a
link that leads out of the project. With `--client` it writes no agent settings when the project folder is
your home folder, and for an agent that keeps its settings in your home folder it prints the lines and
writes nothing. An entry written with `--uvx`, or added by an install link, runs `uvx marmalade-ai`: uv
fetches the package from PyPI at the version it picks, where every other entry runs the copy you installed.
The desktop bundle carries Marmalade's own files and has no dependency to download.

`marmalade doctor` runs one other program at most: `--version` of the first `marmalade` on your PATH,
when that is not the one running. It looks only in PATH entries that are full paths, gives that program a
short allow-listed environment with none of your keys, and stops it after five seconds. What it shows
from a settings file or a folder name is put on one line with control characters taken out, because a
project can be someone else's repository. `MARMALADE_NO_AGENT_CHECKS=1` turns these checks off.

## What Marmalade guarantees, and what it does not

These hold for the current release and are covered by tests that run offline.

| Area | Guaranteed | Not guaranteed |
| - | - | - |
| Spending | No call starts unless its estimate fits under `max_cost`, counting the calls under way; no single call may cost more than the smaller of 25 cents and the cap (Treg enforces it); a billed reply is never asked again; a refused key stops a scan at once | A hard ceiling: a call that costs more than its estimate is still paid for, so a scan can end over the cap by at most the calls under way times that gap, a few cents. A call cut off by a crash may be billed without being stored. A router of your own has no ceiling per call: an answer costs what the model bills, kept small by a limit of 6,000 tokens and 3 searches |
| Page reads | Only http and https, only public addresses, checked by every address the name resolves to and by the connection itself; redirects re-checked; size and time limits; NAT64 and link-local ranges refused | A page that is public but hostile: its text reaches briefs and agents as evidence, with the note that it is evidence. That note is a convention, not a security boundary |
| Keys | `TREG_TOKEN` and the webhook addresses are read from the shell or `.env`, sent only to their own hosts as headers, never printed, and never passed to a local coding agent. A router's key goes only to the router's address, over https or to this machine, is never printed, and cannot be `TREG_TOKEN` or a `MARMALADE_` variable | Anything a program running as your user can read: `.env` and `marmalade.db` are yours alone by file mode, not encrypted. A `marmalade.toml` you did not write: it names which variable is sent to which router, so read it before a paid command, as you would a script |
| Local coding agents | Run in an empty folder with a short, allow-listed environment (their own sign-in variables, not yours), with no standard input, a timeout, and a question that cannot be read as a flag | What the agent itself may do: Marmalade does not restrict its tools. Give it a read-only mode through `MARMALADE_*_ARGS` (for Claude Code, `--disallowedTools Bash,Edit,Write`) when the questions could carry instructions |
| The MCP server | No tool spends money; no tool reaches outside your machine apart from the page reads above; `check_page` reads only drafts; a tool that says it only reads opens the database read-only; a reply that holds outside text is marked as such; a line that is not JSON, not UTF-8 or cut short gets a parse error and the server goes on | Protection from a hostile client with access to the project folder: it can add questions and competitors and change action statuses, which is what the tools are for. That an agent heeds the marks around outside text: they lower the risk and do not remove it |
| The report | Every value it prints is escaped; links are made only for http and https; it loads nothing from the network | Anything about where you publish it: it holds the full text of answers |

Out of scope: a compromised Treg, a compromised router, a compromised coding agent, or another program running as your user.

## Supported versions

Fixes go into the latest release. Upgrade with `pipx upgrade marmalade-ai` before you report a problem.

## Reporting a problem

Open a private security advisory on this repository, from the Security tab:
https://github.com/AlexjComeau/marmalade/security/advisories/new. Please do not open a public issue for a
security problem.
