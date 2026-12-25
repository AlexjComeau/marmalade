---
title: Does my website tell AI which company I am?
description: Check your home page for structured data, sameAs links, one name and a description, and find sites that share your name. Free with marmalade identity.
question: does my website tell ai which company i am
action:
updated: 2026-12-25
---

It does if your home page names the company in structured data, links your other profiles with `sameAs`, uses one name everywhere and describes what you do. Marmalade, a free and open source command line tool, checks those in one command and drafts whatever structured data you are missing.

```bash
marmalade identity yoursite.com
```

No key is needed and, with a site name, no project. It matters because an engine that cannot tell which company a site belongs to may describe someone else, such as a product with your name or an old name of yours.

`marmalade audit` checks structured data, profiles, the name and the description too, and counts them in its score out of 100. It does not look for other sites with your name.

## What the output looks like

Five lines, each marked `ok`, `FIX` or `LOOK`:

- **Structured data.** JSON-LD on the home page that names the company or the product.
- **Other profiles.** `sameAs` links to GitHub, LinkedIn, X, PyPI, an App Store page and the like. Profiles that your header, footer or navigation link but `sameAs` leaves out are listed. Links in the body text are not counted.
- **One name.** The name in the structured data, `og:site_name` and the page title should agree. Endings such as Inc. or LLC do not count as a second name.
- **A description.** A meta description, or one in the structured data.
- **Sites with your name.** It tries your name at .com, .ai, .io, .app, .co, .net and .org. `LOOK` means one has a page of its own and you should say whose it is. `--no-lookups` skips this.

Under the lines comes a `<script type="application/ld+json">` block to paste into your home page's `<head>`. To save it to a file:

```bash
marmalade identity yoursite.com --out identity.html
```

The draft keeps what your structured data already says, sets the name and address, adds a logo from your structured data or site icon, and fills `sameAs` with the profiles it found.

## Read the draft before you paste it

- Check that `name` is your brand. A home page whose title is a slogan gives a slogan.
- Check that `@type` fits. It drafts `Organization`; one person's own site is a `Person`, and a product's own site can be a `SoftwareApplication`.
- Check that every link is yours.

## If another company has your name

Inside a Marmalade project, plain `marmalade identity` also looks through your stored AI answers for cited sites that carry your name. When one belongs to someone else, add it to `marmalade.toml` so answers about them are kept apart from yours. With made-up names:

```
[[namesake]]
name = "Northwind (the freight company)"
domain = "northwind-freight.example"
terms = ["a phrase only the other one would get"]
```

## What it does not do

It reads the home page as a bot does, without running JavaScript, so a name or link that only appears once scripts run is not seen. It edits nothing on your site. It also does not tell you what any assistant currently says about you; for that you have to ask them your questions, which [the free first check](free-ai-check-for-my-website.md) describes. To see whether bots can reach the page at all, use [the bot access check](can-ai-bots-read-my-site.md).

## Frequently asked questions

### What is sameAs for?

It is a list in your structured data of other addresses that are also you, such as your GitHub or LinkedIn page. It ties those profiles to your site so a reader does not have to guess.

### I am one person with a personal site. Should I still use it?

Yes, but change `@type` from `Organization` to `Person` before you paste the draft. Keep only the profiles that are yours.

### Will adding this change what ChatGPT says about me?

Nothing here can promise that. It states plainly who the site belongs to, and after you publish it you can run the check again to confirm the page says so.

## Try it

```bash
pipx install marmalade-ai
```

Python 3.12 or newer, no other dependencies. Code and docs: https://github.com/AlexjComeau/marmalade
