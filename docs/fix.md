# `marmalade fix`: the drafts, put into your site's code

`marmalade audit SITE --kit DIR` writes drafts into a folder, and someone still has to put each file in its place.
`marmalade fix` does that part in the site's own code, on a new git branch, and leaves the review and the commit to you.
It is free, needs no key and, with a site name, no project.

```
marmalade fix yoursite.com --dry-run
marmalade fix yoursite.com --repo web
marmalade fix yoursite.com --no-branch
```

Run it in the folder of the site's code, or name that folder with `--repo`. Start with `--dry-run`: it shows every file
it would write, with the new content or the lines that would change, and changes nothing.

## What it writes

It audits the live site, drafts the fixes for what failed, and writes the ones whose place is certain.

| Draft | Where it goes | Left for you when |
|---|---|---|
| `robots.txt` | your own static file, changed by the smallest amount that lets answer bots in; a new one when the repository has none | code, a setting or a plugin writes it, there are two of them, the file closes the site to every crawler, or the site lives in a folder of a bigger host |
| `llms.txt`, `llms-full.txt` | the folder the framework serves at the root | code or a plugin writes it, or a different one is already there |
| the IndexNow key file | the same folder; a key already there is kept | that folder cannot be named for certain |
| the pull request check | `.github/workflows/marmalade-gate.yml`, at the top of the repository | a different file has that name (a workflow that already runs `marmalade-gate` counts as done) |
| the identity JSON-LD | before `</head>` in one plain HTML or template file, between two marker comments | see below |
| Markdown twins | not written | always: you get the command that builds them after each build |

The robots.txt, llms.txt, llms-full.txt and JSON-LD are written only when their check failed. The key file and the
pull request check are written whenever they are absent. `--training block` or `--training allow` also shapes a
robots.txt that otherwise needed no change.

## Frameworks

| Framework | Root files go in | The JSON-LD goes in |
|---|---|---|
| Plain HTML (an `index.html` and no build setup) | the folder itself | `index.html` |
| Vite | `public/` | `index.html` |
| Hugo | `static/` | `layouts/_default/baseof.html`, `layouts/baseof.html` or `layouts/partials/head.html` |
| Jekyll | the folder itself | `_includes/head.html` or `_layouts/default.html` |
| Eleventy | `public/`, when the config copies it to the root | the base layout in `_includes/` or `_layouts/` |
| Next.js, Astro, Nuxt | `public/` | left for you, with the snippet and the file to edit |
| SvelteKit, Docusaurus, Gatsby | `static/` | left for you, with the snippet and the file to edit |

The JSON-LD is written only when exactly one file holds the home page's `</head>`. It is left for you when two files
could, when the head comes from a theme, or when the page already has structured data that a second block could
contradict. Open every profile link in it and check that it is yours before you ship it.

A setting that moves the served folder (`publicDir`, `staticDir` and the like) leaves the root files for you. When the
framework cannot be told from the folder, `fix` stops and says so: use `audit --kit` there.

## What it will not do

- It does not commit, push, open a pull request, change a remote or run a build.
- It deletes nothing.
- It needs a git work tree with nothing uncommitted, and makes the branch `marmalade/ai-readiness` (`--branch NAME`
  picks another). `--no-branch` writes into the folder as it is, which is the only way outside git.
- It does not write through a symlink, outside the repository, into a nested repository or into a file git ignores.
- git hooks do not run while it makes the branch.

A second run changes nothing: what is already there is listed as in place.

## The two scores

The output gives the score now and the score to expect once the changes are live. The second one is an estimate.
The live site has not changed yet, so `fix` checks what it wrote instead: the new robots.txt lets the answer bots read
`/` and opens no path that was closed to every crawler, the JSON-LD parses, llms.txt is text. Only the checks whose fix
passed are counted as passing. After the deploy, `marmalade audit yoursite.com` gives the real number.

## Undoing it

The output ends with the commands. Before you run `git add`, they restore the changed files, remove the new ones,
switch back and delete the branch.

`--json` gives the same result for a script or an agent: `written`, `already`, `left`, `blockers`, `score`, `next` and
`undo`.
