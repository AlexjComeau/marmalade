# The views a chat app can draw

`marmalade mcp` is the server your chat app or coding agent talks to. For three of its tools it can also hand the app a
small page to draw inside the conversation, using [MCP Apps](https://github.com/modelcontextprotocol/ext-apps), an
extension to the Model Context Protocol (specification 2026-01-26).

As of 28 December 2026 this was built to the published spec and exercised in a stand-in host. It has not yet been seen in
a real app.

## What you see

- **The site check** (`run_site_check`): the score, where it sits against the benchmark, the three fixes to do first with
  their commands, then the checks by group. It works with no project, and it is in English, like the audit's own page.
- **The report card** (`get_report`): the headline, visibility, citation share and position with the noise band, the
  leaderboard, what changed since the last scan, the next three steps and where the full report file is.
- **The plan** (`read_actions`): the first five actions as cards. Each has buttons to set its status. Marking an action
  shipped saves that day's numbers, as it does anywhere else, and a new page asks for its address first. After a click the
  app is asked to tell the model which action was marked. The app may ask you before the page calls a tool. In an app that
  does not pass such calls on, there are no buttons.

The report card and the plan are in the project's report language. A view is a summary: a long list is cut and says how
many more there are.

## What a client that does not draw them sees

Exactly what it saw before. The server draws nothing and adds nothing unless the client says in `initialize` that it takes
pages of type `text/html;profile=mcp-app`. The one exception is that `resources/read` of `ui://marmalade/view` answers any
client, because an app may fetch the page before it calls anything.

For a client that does draw them, the reply's text is unchanged. It gains `structuredContent` (the same data as the JSON
in the text) and the drawn page in `_meta`. Some apps show the model `structuredContent` in place of the text. There the
two lines that mark text written by AI engines and other websites are not part of what the model reads.

## What the page may do

It is one static HTML document with its own style and script. It loads nothing from the network, and it works under the
specification's default content policy, which allows no connection at all. Text from websites and AI answers is escaped.
It can ask the app to set an action's status, to read the plan again, to open a link, and to give the model the line
about a status you set.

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
