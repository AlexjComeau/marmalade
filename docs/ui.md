# The report you can click

`marmalade ui` opens your report in the browser with buttons on it, so you can do the free jobs without going back to
the terminal. The page is rebuilt from your project every time you load it, so a scan or an edit made in a terminal
shows on reload. It covers the last 30 days.

```bash
marmalade ui                 # picks a free port and opens your browser
marmalade ui --port 8765     # the same address every time
marmalade ui --no-open       # print the address and open nothing
```

Run it in your project folder, or with `-C folder` before `ui`. Ctrl-C stops it.

## What you can click

| On the page | What it does | The same in a terminal |
|---|---|---|
| Set an action's status | The buttons on each card of the plan: doing, pitched (for a listing or a thread), shipped, and "skipped, off the plan". Shipped saves the baseline that `marmalade verify` measures against; a new page also takes its address. | `marmalade action ID --status shipped --url URL` |
| Add a question | Writes it to `marmalade.toml`. | `marmalade add-prompt "..."` |
| Add a competitor | Writes it to `marmalade.toml` and re-reads the answers you already have. | `marmalade add-competitor NAME` |
| Update the plan | Works the plan out again from the stored answers. | `marmalade analyse` |
| Check the site | Asks your own site whether AI bots can read it. | `marmalade audit` |

The site check on the page leaves out three checks that `marmalade audit` also runs: prices on your pricing page, your
Markdown twins, and the pages of yours that answers cite. Run `marmalade audit` in a terminal for those.

Two things are left to the terminal on purpose. A shipped action has no buttons, because shipping it a second time
would save a new baseline over the one `verify` measures against. And a skipped action leaves the plan, so the message
that follows gives the command that brings it back: `marmalade action ID --status open`.

A page being fixed, a roundup and a thread are shipped without an address. Answers cite those pages already, and
`verify` reads citations of the shipped page as the work's doing.

## What it never does

It never spends money. A scan, a draft and search volume cannot be started from the page. The top of the page lists
their commands with what each costs, to run in a terminal when you choose to.

The line at the bottom that says what your last click did is in English, like the terminal, whatever language the
report is in. A plain confirmation fades after a few seconds. A refusal, or a message with a command to copy, stays
until your next click.

## Who can reach it

- Only this computer. The server listens on `127.0.0.1`, so other machines on your network cannot connect.
- Each start makes a new token, and every button sends it. A tab left open from an earlier start is refused when you
  click: reload it.
- A request must be addressed to `127.0.0.1` or `localhost` on the right port. A website that points its own name at
  your computer is turned away.
- It serves the report and nothing else. No file in your folder can be requested.
- There is no password. Another person signed in to the same computer could open the address, read the report and
  click its buttons, so stop it when you are done on a shared machine.

What has and has not been run for real: every form was clicked in a Chromium browser on the demo project. The site
check has not been run from the page against a live website (the demo's domain cannot exist, so it answered that it
could not check), and the page has not been tried in Safari or Firefox, or on Windows or Linux.
