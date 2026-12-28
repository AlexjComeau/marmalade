---
description: Summarise the latest Marmalade numbers and what changed since the last scan
---

Use the Marmalade MCP tools in this project.

1. Call `get_overview` and `get_changes`. If the project has no scan yet, call `get_status` instead and
   tell me the next step it gives.
2. If your interface can show a page from HTML you hand it (an artifact, a canvas), call `get_report` with
   `html: true` and show its `html` there before the lines below: it is one self-contained page, and a long one.
   Otherwise call `get_report` and tell me where the file is, or open it for me if you can.
3. Tell me, in a few short lines: my visibility with its noise band (`stability` in the result), my place on the
   leaderboard (`board`), what I gained and lost since the last scan, and any alert.
4. If the change in visibility is within the noise band, say so plainly and do not read anything into it.
5. Finish with the top three actions from `read_actions`, one line each.

Do not run a scan: scans are paid and I run them.
