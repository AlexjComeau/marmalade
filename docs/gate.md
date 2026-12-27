# The gate: fail a pull request that makes the site worse for AI bots

`marmalade gate` runs the free site audit and holds it against a baseline file kept in your repo. It stops (exit 2)
only on what got worse:

- a check of the site audit that passed in the baseline and fails now. That is any check the audit makes on a site
  you name, up to 19 ([audit.md](audit.md)): robots.txt, the CDN or firewall, noindex, limits on quoting, text without
  JavaScript, who the site says runs it, llms.txt, Markdown twins, the sitemap and the rest. The price check is not
  one of them. A baseline saved by an older version holds fewer checks, and a check it never saw stops nothing: save
  a new one to cover them all;
- in a project with stored answers, visibility over the last 30 days that fell by more than the noise band, or more
  answers that contradict `facts.md`.

A check that has never passed does not stop it, so a site with no llms.txt is not failed on every pull request. A
check that could not be run this time is listed and stops nothing. It is free: it reads public pages and the answers
already stored, and asks no engine.

```bash
marmalade gate yoursite.com --save     # write .marmalade-gate.json, then commit it
marmalade gate yoursite.com            # later: exit 0, or 2 when something got worse
marmalade gate preview.yoursite.com --markdown comment.md
```

In a project folder the site defaults to the one in `marmalade.toml`. `--json` prints the findings for a script, each
with a stable code (`robots_failed`, `llms_txt_fixed`, `visibility_fell`, `wrong_fact` and so on) and whether it stops
the gate. A site it cannot read at all, such as a preview behind a login, stops with exit 1 and the reason.

## On GitHub

[marmalade-gate](https://github.com/AlexjComeau/marmalade-gate) is the GitHub Action. It installs Marmalade, runs the
gate, posts one comment on the pull request and keeps it up to date, and writes the table to the run summary:

```yaml
name: AI visibility gate
on: pull_request
permissions:
  contents: read
  pull-requests: write
jobs:
  gate:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: AlexjComeau/marmalade-gate@v1
        with:
          site: yoursite.com    # or the pull request's preview address
```

Elsewhere, run `marmalade gate` as a step and let exit 2 fail it.

When a change is meant to stay, run `marmalade gate --save` in the same pull request and commit the new baseline: the
diff shows the reviewer what changed.
