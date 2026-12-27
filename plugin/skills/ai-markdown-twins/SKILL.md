---
name: ai-markdown-twins
description: "When the user asks for a Markdown copy of each page for AI bots and agents, how to serve .md versions of their pages (/pricing.md), or whether the ones they uploaded reach GPTBot. Uses Marmalade's free twins command: no key, and with a site name or a build folder no project. Not for an llms.txt or for whether AI bots can read the site at all (use ai-crawler-check)."
license: MIT
metadata:
  version: 0.21.1
  homepage: https://github.com/AlexjComeau/marmalade
---

# A Markdown copy of each page

A Markdown twin is the same page as plain text, at the same address with `.md` on the end: `/pricing` has
`/pricing.md`, and the home page has `/index.md`. An AI bot or a coding agent reads it without the menus,
scripts and markup.

## Check first

`--check` asks up to three twins as GPTBot and writes nothing:

```bash
marmalade twins THEIR-SITE.com --check
```

A twin passes when it answers 200 with text that is not a web page or a not-found page.

## Write them, when the user asks for the files

Ask which way they build their site. Both commands write files, so run one only when the user asks for it.

From their build folder (`dist`, `public`, `_site`, `out`), the better way for a site they build
themselves. It writes each page's `.md` beside its `.html`, with no network:

```bash
marmalade twins --from dist
```

From the live site, when they have no build folder. It reads up to 100 pages from the sitemap, or from the
home page's links, into `twins/` (`--out` changes it), ready to upload to the site's root:

```bash
marmalade twins THEIR-SITE.com
```

With nothing installed (needs [uv](https://docs.astral.sh/uv/)), put `uvx --from marmalade-ai` in front.

A Markdown file of theirs is never overwritten.

## Explain the result

Say how many twins were written and where, and name every page it skipped and why. A page with almost no
text before JavaScript runs is skipped: a bot sees little there too, so suggest prerendering it.

`--host` prints the setup for their host: `static` (the default), `github`, `netlify`, `cloudflare`,
`vercel`, `nextjs` or `nginx`. Each page can point to its twin from its `<head>`, and the output gives the
tag. Show the setup. Change their host's config only when they ask.

After they deploy, run `--check` again.
