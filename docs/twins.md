# Markdown twins

An assistant that reads your page gets a few lines of text inside menus, scripts and markup. A Markdown twin is the
same page as plain text, at the same address with `.md` on the end: `/pricing` has `/pricing.md`, and the home page
has `/index.md`. Docs sites and the llms.txt convention already use this. `marmalade twins` writes them. Free, no key,
and with a site name it needs no project.

```bash
marmalade twins --from dist                    # from your build: each page's twin beside it, no network
marmalade twins yoursite.com                   # from the live site's sitemap, into twins/ to upload
marmalade twins yoursite.com --host netlify    # the same, with the setup for your host
marmalade twins yoursite.com --check           # ask a few twins as GPTBot
```

## From your build, or from the live site

**From your build** (`--from dist`, or `public`, `_site`, `out`, whatever your site builds into) is the better way for a
site you build yourself. Each `.html` file gets its `.md` beside it (`pricing.html` gets `pricing.md`, `blog/post/index.html`
gets `blog/post.md`), so the twins ship with every deploy. Run it after the build, in the same step. 404 pages, links, and
folders starting with `.` or `_` are left out. Add `yoursite.com` to make the Source lines full addresses.

**From the live site** reads up to 100 pages from your sitemap (`--pages` up to 1,000), or from the home page's links when
there is no sitemap, and writes the twins into `twins/` (`--out` to change it), laid out as your site is: upload the folder's
contents to your site's root. For a site in a folder, such as `example.com/docs/`, the twins are written relative to that
folder.

`--full` also writes `llms-full.txt`, every twin in one Markdown file, for an agent that wants the whole site at once. It
goes beside the twins, at the root of the site (or of its folder).

Either way, a Markdown file of your own is never overwritten. Each twin ends with a comment, `<!-- written by marmalade
twins: it rewrites this file -->`, and only a file carrying it is replaced. When two pages would share one twin's address,
the second is skipped and named.

## What a twin holds

The page's main content: its `<main>`, or its only `<article>`, or else the body without the menu, footer, side panels,
scripts, forms and cookie banners. Headings, paragraphs, lists (nested ones too), links as full addresses, tables, code
blocks, quotes and images with their alt text are kept; in a table, links and code stay and a list becomes one line. The
twin opens with the page's heading (or its title), the meta description as a quote, and ends with `Source:` and the page's
address.

A page with fewer than 50 words before JavaScript runs is skipped and named. A bot that reads the page sees little
there too: prerender it, or write its twin yourself.

## Serving them

Most hosts send `.md` files as text, which is all a bot needs. `--host` prints the setup for yours:

| `--host` | What it gives you |
|---|---|
| `static` | where to put the files, and a `curl` to check one |
| `github` | GitHub Pages: `.nojekyll` for a site built with something else, and the route for a Jekyll site |
| `netlify` | a `curl` to check what Netlify sends, and an optional edge function |
| `cloudflare` | a `_headers` rule for Cloudflare Pages, and an optional `functions/_middleware.js` |
| `vercel` | a `vercel.json` header for `.md` |
| `nextjs` | where to put them in `public/`, and an optional `middleware.ts` (`proxy.ts` in Next.js 16) |
| `nginx` | a `location` block that sends `.md` as `text/markdown` |

The optional parts send the twin to an agent that asks for Markdown (`Accept: text/markdown`) at the page's own address.
They fall back to the page when there is no twin, or when what comes back is not text (a single-page app that answers
every address with its own page). nginx has no such part, as it has no clean way to fall back.

Each setup also gives the tag to add to every page's `<head>`, so a reader that finds the page finds its twin:

```html
<link rel="alternate" type="text/markdown" href="/pricing.md">
```

## Checking them

`marmalade twins yoursite.com --check` asks up to three twins as GPTBot. A twin passes when it answers 200 with text that
is not a web page or a not-found page, sent as Markdown or plain text. In a project, after `marmalade twins` has written the brand's twins, the
site audit (`marmalade audit`, and `marmalade run` once the last audit is a week old) repeats the check, and a failure joins the plan as "Serve your
Markdown twins".
