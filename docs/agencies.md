# Marmalade for agencies

One project folder per client, one page across all of them, and the client's name on each report. Nothing
here makes a paid call: the overview reads what each project already holds.

## One folder per client

```
clients/
  acme/      marmalade.toml, facts.md, marmalade.db, marmalade-report.html
  bravo/
  cobalt/
```

Set each one up as usual (`marmalade start acme.com` inside `clients/acme`, or `marmalade init --site`),
with its own key or a shared one in each `.env`. The questions, competitors and facts are the client's own,
so nothing leaks between folders.

## The client's name on the report

In each `marmalade.toml`:

```toml
[report]
title = "Acme Co, prepared by Bright Agency"
```

The line appears under the report's heading, and the overview uses it as the client's label. Leave it empty
and the report shows the brand name alone.

## One page across every client

```bash
cd clients
marmalade overview                # every subfolder here that holds marmalade.toml
marmalade overview acme bravo     # or name the folders
marmalade overview --days 7 --open
marmalade overview --json         # one row per client, for a script or an agent
```

`marmalade-overview.html` lists each client's visibility with its noise band, the move since the last scan
(marked when it is within the normal swing), citation share, the competitor named most often and how far
ahead it is, alerts, the last scan date and the next open action. Clients that need attention come first:
alerts, then real drops, then the lowest visibility. Each name links to that client's own report, or to the
published report when `[report] url` is set. A folder whose `marmalade.toml` cannot be read gets a row that
says so, and the page still comes out for the others.

## Scanning every client

Each folder has its own schedule (`marmalade schedule` inside it), or one timer runs them in turn:

```bash
for d in clients/*/; do (cd "$d" && marmalade run); done && (cd clients && marmalade overview)
```

`marmalade run` posts each client's report message to the webhook in that folder's `.env`, so a client's
channel gets only that client's numbers. The overview itself posts nothing.

## A client who reads another language

Set `[report] language` in that client's `marmalade.toml` (`es`, `fr`, `de`, `pt`, `ja` or `zh`) and their report's
labels and sentences come in that language, whatever language the questions are asked in. The overview page itself
stays in English.

## A client who sells in several countries

One folder still. Give the questions for the second market their own `country` (and `language`) in that
client's `marmalade.toml`, or add them with `marmalade add-prompt "..." --country DE --language de`. Their report
gets a "By country" table and a country toggle above the Questions table; the overview shows the client's
numbers across all of them. See [Several countries](configuration.md#several-countries).

## Handing a client the report

`marmalade report --md` writes a short Markdown version, and `marmalade summary` prints six plain lines for
an email. Both carry the brand, not the agency, so they read as the client's own numbers.
