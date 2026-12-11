---
description: Agency Mode's Monday review - which clients need you this week and the work to propose
---

Use the Marmalade MCP tools in this agency workspace (the folder with agency.toml).

1. Call `get_hq`. If it says there is no agency.toml here, tell me to run `marmalade agency setup` and stop.
2. Tell me in one line how many active clients need attention and how many are urgent.
3. For each client in `attention`, urgent first: one line with the client, its owner and the first reason. Then call
   `read_actions` with that `client` and give the top open action in one line.
4. Propose the week's work as a short list: which action, for which client, and who does it (the owner).
5. Call `price_agency_run` and tell me what this week's scans would cost in all, and which clients it would skip and why.

Do not run a scan or spend anything: `marmalade agency run` is a paid command that I run, or that you run with `--yes`
only after I say yes to its price. Never raise a cap in agency.toml to make a run fit.
