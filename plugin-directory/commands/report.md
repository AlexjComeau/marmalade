---
description: Summarise the latest Marmalade numbers and what changed since the last scan
---

Use the `marmalade` command in this project folder. Its `--json` output is for you to read; its plain output is
written for me.

1. Run `marmalade status --json`. If it shows no scan yet, tell me the next step in its `next` field and stop.
2. If you can show an interactive page (an artifact, a canvas, a preview pane), run `marmalade report --json`, read
   the file its `report` field names and show it there: it is one self-contained page.
3. Run `marmalade summary` and `marmalade changes`. Tell me, in a few short lines: my visibility and whether the
   latest move is within the normal swing between scans, where I stand against the competitors, what I gained
   and lost since the last scan, and any alert.
4. If the change in visibility is within that swing, say so plainly and do not read anything into it.
5. Run `marmalade plan --json` and finish with the first three open actions, one line each: title and why.

Do not run a scan: scans are paid and I run them.
