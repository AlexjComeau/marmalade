---
name: ai-identity-check
description: "When the user asks whether AI knows which company they are, why ChatGPT or another assistant confuses them with a company or product of the same name, or wants Organization JSON-LD or sameAs links for their home page. Runs Marmalade's free identity check: no key, and with a site name no project. Not for whether AI bots can read the site (use ai-crawler-check) or which brands AI names (use ai-visibility-tracking)."
license: MIT
metadata:
  version: 0.21.1
  homepage: https://github.com/AlexjComeau/marmalade
---

# Does the site tell AI which company it is?

An engine that cannot tell which company a site belongs to may describe someone else with the same or an
old name. This check reads the home page as a bot does, without running JavaScript, and drafts the
structured data that says who the company is. Free.

## Run it

```bash
marmalade identity THEIR-SITE.com
```

With nothing installed (needs [uv](https://docs.astral.sh/uv/)):

```bash
uvx --from marmalade-ai marmalade identity THEIR-SITE.com
```

Besides the home page, it tries the company's name at other endings (.com, .ai, .io and so on);
`--no-lookups` skips that. Add `--json` to read the result as data. In a Marmalade project, plain
`marmalade identity` checks the project's site and also looks for namesakes in the stored answers.

## Explain each result

Each line is `ok`, `FIX` or `LOOK`.

- **Structured data.** JSON-LD on the home page that names the company or the product.
- **Other profiles.** `sameAs` links to GitHub, LinkedIn, X and the like. It names the profiles the page
  links that `sameAs` leaves out.
- **One name.** The name in the structured data, the page title and `og:site_name` should be the same one.
  Ask the user which to keep.
- **A description.** A meta description, or one in the structured data.
- **Sites with your name** (`LOOK`). Ask the user about each. A site may be their own second domain. Only
  when they say it is another company, give them the `[[namesake]]` block the output prints for
  `marmalade.toml`, with words only the other company's answers would use.

## The JSON-LD

The output ends with a `<script type="application/ld+json">` block. Show it, and say it goes in the
`<head>` of the home page. It keeps what the page's structured data already says. Ask the user to check
every link is theirs. Never add an address, a founder or a profile they did not give you. Write it to a
file (`--out identity.html`) or edit their site only when they ask. Once it is live, run the check again.

If the site's name and links appear only after scripts run, the check does not see them, and most AI
crawlers do not either.
