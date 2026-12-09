---
description: Make a one-page prospect snapshot for a sales call with Agency Mode
argument-hint: prospect.com [--vs rival.com]
---

The prospect is: $ARGUMENTS

This needs the `marmalade` command line, in an agency workspace (the folder with agency.toml).

1. Run `marmalade agency pitch $ARGUMENTS --no-input`. It drafts nothing and asks nothing: it prints what the snapshot
   will ask, on which engines, and its price (a coding agent's plan, or about the price of a first look through Treg).
2. Tell me that price in one line and wait for my yes.
3. After my yes, run the command it printed, ending in `--yes`. It takes a few minutes.
4. When it finishes, tell me in two lines how often AI named the prospect and who it named instead, and give me the path
   to `snapshot.html` so I can open it or send it.

If the prospect was pitched before, the command rebuilds the page from the stored answers for free: say so.
