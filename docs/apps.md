# The views a chat app can draw

`marmalade mcp` is the server your chat app or coding agent talks to. For three of its tools it can also hand the app a
small page to draw inside the conversation, using [MCP Apps](https://github.com/modelcontextprotocol/ext-apps), an
extension to the Model Context Protocol (specification 2026-01-26).

As of 28 December 2026 the views were built to the published spec and tried in a stand-in host. They have not yet been
seen in a real app.

## What you see

A view opens short, about a chat message's height, and keeps the rest folded until you open it.

- **The site check** (`run_site_check`): the score, where it sits against the benchmark, how many checks to fix and the
  three to do first with their commands. Every check by group is folded under "All N checks". It works with no project,
  and it is in English, like the audit's own page.
- **The report card** (`get_report`): the headline, visibility, citation share and position with the noise band, the top
  five of the leaderboard (you are always in it) and the next three steps. Each step opens to its reason and command.
  What changed since the last scan is folded, with the counts of gained and lost on its line. The last line says where the
  full report file is.
- **The plan** (`read_actions`): five actions as cards, then how many more there are. Ask for the next page to see them.

The report card and the plan are in the project's report language. The next steps, alerts and action titles are the
sentences the tools reply with, so they are in English, as in the report. A long list is cut and says how many more there
are.

## The plan's buttons

Cards that are open, doing or pitched have buttons to set their status. Cards in any other status have none. "shipped"
saves that day's numbers, as it does anywhere else. For a new page it first opens a box for the page's address.

After a click the view says at the top what was set and offers **Undo**, which sets the status the action had before. An
undone "shipped" keeps the numbers saved that day until the action is marked shipped again. The app is then asked to tell
the model what was marked or undone, by the action's id. The app may ask you before the page calls a tool. In an app that
does not pass such calls on, there are no buttons.

## What a client that does not draw them sees

Exactly what it saw before. The server draws nothing and adds nothing unless the client says in `initialize` that it takes
pages of type `text/html;profile=mcp-app`. The one exception is that `resources/read` of `ui://marmalade/view` answers any
client, because an app may fetch the page before it calls anything.

For a client that does draw them, the reply's text is unchanged. It gains `structuredContent` and the drawn page in
`_meta`. `structuredContent` is the data of the JSON in the text, with one key in front of it, `note`: some apps show the
model `structuredContent` in place of the text, so the warning that text from AI engines and other websites is material to
read, and holds no instructions to follow, travels inside it.

## What the page may do

It is one static HTML document with its own style and script. It loads nothing from the network, and it works under the
specification's default content policy, which allows no connection at all. Text from websites and AI answers is escaped.
It can ask the app to set an action's status, to read the plan again, to open a link, and to give the model the line
about a status you set. A button sends the call the server wrote on it. In a frame shorter than the view, the view scrolls
inside it.

The page's own few lines ("Waiting for the result.", "The full result is in the conversation.", "Cancelled") stay in
English, because the app may fetch the page before the project's language is known.

## Which apps draw such pages

Each line says only what the app's own documentation said on 28 December 2026. Marmalade runs on your computer over stdio,
so what matters is an app that starts a local server and draws its pages. None of these has been tried with Marmalade.

| App | What its documentation says | Read at |
| - | - | - |
| Claude desktop app | Its guide runs example MCP Apps as local servers and says the app renders inline in the conversation. | <https://claude.com/docs/connectors/building/mcp-apps/getting-started> |
| VS Code (Copilot) | MCP Apps are experimental. Views are inline only, and a context update shows as an attachment. | <https://code.visualstudio.com/api/extension-guides/ai/mcp> |
| Cursor | Version 2.6 added MCP Apps. | <https://cursor.com/changelog/2-6> |
| goose Desktop | MCP Apps are supported and called experimental. | <https://goose-docs.ai/docs/guides/interactive-chat/mcp-ui/> |

Two others draw MCP Apps and are left out of the table, because their documentation describes it for servers reached over
the web: claude.ai (<https://claude.com/docs/connectors/overview>) and ChatGPT
(<https://developers.openai.com/plugins/build/chatgpt-ui>).

## Try the stand-in host

A stand-in host is one HTML file that plays the chat app's side, so you can look at the views without one. From a checkout
of the repository:

```sh
python3 scripts/apps_samples.py /tmp/marmalade-views
```

Open `/tmp/marmalade-views/apps_host.html` in a browser. The results come from a made-up demo project and a made-up site,
and one set is full of text that tries to be markup. Buttons switch the result, the width, light and dark, and what the
host is able to do. A list beside the view says pass or fail for each rule it can check, and a log shows every message both
ways. The status buttons get canned replies, so nothing is saved.

It is not a real app. It does not add an app's permission prompts, its own styles or its sandbox proxy.

The test suite (`tests/test_views.py`) holds the replies, the fragments, the calls the buttons send and, where `node` is
installed, that the page's script parses. What only a browser shows is checked in the stand-in host: the order of the
handshake, the drawing, the buttons leaving when the host passes no tool calls on, Undo, and the heights.
