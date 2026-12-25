---
title: How do I serve a Markdown copy of my pages to AI bots?
description: Put a .md file beside each page, so /pricing has /pricing.md. The free marmalade twins command writes them from your build folder or your live site.
question: how do i serve markdown versions of my pages to ai bots
action:
updated: 2026-12-25
---

Put a plain Markdown file at each page's address with `.md` on the end: `/pricing` gets `/pricing.md`, and the home page gets `/index.md`. Marmalade, a free and open source command line tool, writes these files, called Markdown twins, and needs no key and, with a site name or a build folder, no project.

## From your build folder

If you build your site yourself, this is the better way. Run it after the build, in the same step, so the twins ship with every deploy:

```bash
marmalade twins --from dist
```

Use `public`, `_site`, `out` or whatever your site builds into. Each `.html` file gets its `.md` beside it, and no network request is made. The output says how many twins it wrote, names every page it skipped, and prints the tag to add to each page's `<head>`:

```
<link rel="alternate" type="text/markdown" href="/pricing.md">
```

## From your live site

With no build folder to hand, give it the site's name:

```bash
marmalade twins yoursite.com --out twins
```

It reads up to 100 pages from your sitemap, or from the home page's links when there is no sitemap, and `--pages` raises that to as many as 1,000. The `twins` folder is laid out as your site is, so you upload its contents to the site's root.

With either route, `--full` also writes `llms-full.txt`, every twin in one file, for an agent that wants the whole site at once.

## What a twin holds

The page's main content, without the menu, footer, side panels, scripts, forms and cookie banners. Headings, paragraphs, lists, tables, code blocks, quotes, links as full addresses and images with their alt text are kept. Each twin opens with the page's heading and meta description and ends with the page's address.

## Serving and checking them

Most hosts send `.md` files as text, which is all a bot needs. `--host` prints the setup for yours: `static`, `github`, `netlify`, `cloudflare`, `vercel`, `nextjs` or `nginx`.

```bash
marmalade twins yoursite.com --host netlify
```

After you deploy, ask a few twins the way GPTBot would:

```bash
marmalade twins yoursite.com --check
```

It asks for up to three and writes nothing. A twin passes when it answers 200 with Markdown or plain text that is neither a web page nor a not-found page. A failure prints `FIX`, how many reached GPTBot and which address answered wrong. The site audit, `marmalade audit yoursite.com`, also checks for twins and `llms-full.txt`.

## What it does not do

- It uploads nothing. You deploy the files.
- It does not run JavaScript. A page with fewer than 50 words before scripts run is skipped and named: prerender it, or write its twin by hand.
- It never overwrites a Markdown file of your own. Only files carrying its closing comment are replaced.
- A twin makes a page easier to read. It gives no promise that an assistant will fetch or cite it.

Whether the bots can get to your pages at all is a separate check, covered on [the bot access page](can-ai-bots-read-my-site.md). For an index of your pages, see [the llms.txt page](do-i-need-llms-txt.md).

## Frequently asked questions

### Should I run it on the live site or on the build folder?

Use the build folder when you have one, so the twins never fall behind the pages. The live route suits a site you cannot build yourself, as long as you can upload files to it.

### My site already has some .md pages. Will they be replaced?

Your own files on disk are left alone. For a live site, run `--check` first and upload only the twins it lacks.

### Can the page's own address return Markdown?

For some hosts, `--host` prints an optional file that sends the twin when an agent asks with `Accept: text/markdown`. It falls back to the normal page when there is no twin. The nginx setup has no such part.

## Try it

```bash
pipx install marmalade-ai
```

Python 3.12 or newer, no other dependencies. Code and docs: https://github.com/AlexjComeau/marmalade
