# Does your site tell AI who you are?

An engine that cannot tell which company a site belongs to may describe someone else when it describes you: another
product with your name, or an old name. `marmalade identity` checks what your home page says about who you are, and
drafts the structured data that says it plainly. Free, no key, and with a site name it needs no project.

```bash
marmalade identity yoursite.com
marmalade identity yoursite.com --out identity.html     # the JSON-LD draft, ready to paste
marmalade identity                                     # inside a project: the brand's site, and the stored answers too
```

## What it checks

- **Structured data.** JSON-LD on the home page that names the company (Organization, LocalBusiness and the like) or
  the product.
- **Other profiles.** `sameAs` links from that structured data to your GitHub, LinkedIn, X, PyPI, App Store page and
  the like. It lists the profiles your page links in its header, footer or navigation that `sameAs` leaves out. A
  link in the body text is not counted, since it is more often to someone else's page.
- **One name.** The name in the structured data, in `og:site_name`, in the page title and, in a project, in
  `marmalade.toml`. Legal endings such as Inc. or LLC do not count as another name, and your aliases count as yours.
- **A description.** The meta description, or the one in the structured data.
- **Sites with your name.** In a project, the sites the stored answers cite that carry your name and are not yours or
  a tracked brand's. Then your name at .com, .ai, .io, .app, .co, .net and .org, when the address has a page of its own:
  one that sends visitors to your site is yours, and one with no page is left out. `--no-lookups` skips these.

When one of those sites is another company, the output prints a `[[namesake]]` block for `marmalade.toml`. With it,
answers about the other company are kept apart from yours.

## The draft

The draft keeps what your page's structured data already says (address, founder, offers and so on), sets the name and
the site's address, adds a logo from the structured data or the site's icon, and fills `sameAs` with every profile
found. Check each link is yours before you paste it into your home page's `<head>`. `marmalade audit` then sees the
structured data.

It reads the home page as a bot does, without running JavaScript. If your name and links only appear once scripts run,
most AI crawlers do not see them either.
