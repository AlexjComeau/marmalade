---
description: Summarise the latest Marmalade numbers and what changed since the last scan
---

Use the Marmalade MCP tools in this project. This copy of the plugin has no server of its own: `marmalade connect` (or `marmalade start`) writes the project's MCP settings, so if the tools are missing, run it and let Claude Code load the server.

1. Call `get_overview` and `get_changes`. If the project has no scan yet, call `get_status` instead and
   tell me the next step it gives.
2. Tell me, in a few short lines: my visibility with its noise band (`stability` in the result), my place on the
   leaderboard (`board`), what I gained and lost since the last scan, and any alert.
3. If the change in visibility is within the noise band, say so plainly and do not read anything into it.
4. Finish with the top three actions from `read_actions`, one line each.

Do not run a scan: scans are paid and I run them.
