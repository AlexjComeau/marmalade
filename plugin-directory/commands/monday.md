---
description: Agency Mode's Monday review - which clients need you this week and the work to propose
---

This needs the `marmalade` command line, in an agency workspace (the folder with agency.toml).

1. Run `marmalade agency hq --json`. If it says there is no agency.toml here, tell me to run `marmalade agency setup`
   and stop.
2. Tell me in one line how many active clients need attention and how many are urgent.
3. For each client in `attention`, urgent first: one line with the client, its owner and the first reason. Then run
   `marmalade -C FOLDER next --json` with that client's `folder` and give the top open action in one line.
4. Propose the week's work as a short list: which action, for which client, and who does it (the owner).
5. Run `marmalade agency run --no-input`. It spends nothing and prints what this week's scans would cost and which
   clients it would skip and why. Tell me that in one line.

Do not run a scan or spend anything without my yes to its price, and never raise a cap in agency.toml to make a run fit.
