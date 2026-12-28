# `marmalade fix`: the drafts, put into your site's code

`marmalade audit SITE --kit DIR` writes drafts into a folder, and someone still has to put each file in its place.
`marmalade fix` does that part in the site's own code, on a new git branch, and leaves the review and the commit to you.
It is free, needs no key and, with a site name, no project.

```
marmalade fix yoursite.com --dry-run
marmalade fix yoursite.com --repo web
marmalade fix yoursite.com --root web/static
marmalade fix --undo
```

Run it in the folder of the site's code, or name that folder with `--repo`. Start with `--dry-run`: it shows every file
it would write, with the new content or the lines that would change, and changes nothing.

## What it writes

It audits the live site, drafts the fixes for what failed, and writes the ones whose place is certain. When it is not
sure, it writes nothing for that step and says what to do.

| Draft | Where it goes | Left for you when |
|---|---|---|
| `robots.txt` | your own static file, changed by the smallest amount that lets answer bots in; a new one when the repository has none | code, a setting, a script or a hosting rule may answer for it, there are two of them, the file closes the site to every crawler, or the site lives in a folder of a bigger host |
| `llms.txt`, `llms-full.txt` | the folder the framework serves at the root | code, a script or a plugin may write it, or a different one is already there |
| the IndexNow key file | the same folder; a key already there is kept | that folder cannot be named for certain |
| the pull request check | `.github/workflows/marmalade-gate.yml`, at the top of the repository | a different file has that name, or git does not track the folder inside its repository (a workflow that already runs `marmalade-gate` counts as done) |
| the identity JSON-LD | before `</head>` in one plain HTML or template file, between two marker comments | see below |
| Markdown twins | not written | always: you get the command that builds them after each build |

The robots.txt, llms.txt, llms-full.txt and JSON-LD are written only when their check failed. The key file and the
pull request check are written whenever they are absent. `--training block` or `--training allow` also shapes a
robots.txt that otherwise needed no change. A `Sitemap:` line is added only with the address where the audit found
your sitemap.

A file that is already there is never replaced. The one file `fix` changes in place is your robots.txt, and the one it
adds to is the page or template that holds your head. Once the JSON-LD block is there it is yours: a later run leaves
it exactly as it is. Delete the block and run again to have it written fresh.

## Frameworks

Each line was read in that framework's documentation in December 2026.

| Framework | Root files go in | The JSON-LD goes in | Root files are left when | Read in |
|---|---|---|---|---|
| Plain HTML (an `index.html` and no build setup) | the top folder, or the folder `netlify.toml`, `firebase.json` or `vercel.json` publishes | the `index.html` there | the host's settings have a build command or a base folder, name several folders, `wrangler.toml` is there, or another folder also holds an `index.html` | [Netlify](https://docs.netlify.com/build/configure-builds/file-based-configuration/), [Firebase](https://firebase.google.com/docs/hosting/full-config), [Vercel's presets](https://github.com/vercel/vercel/blob/main/packages/frameworks/src/frameworks.ts) |
| Next.js | `public/`, or an existing static `app/robots.txt` | left for you | `basePath` is set | [public folder](https://nextjs.org/docs/app/api-reference/file-conventions/public-folder), [robots](https://nextjs.org/docs/app/api-reference/file-conventions/metadata/robots), [proxy](https://nextjs.org/docs/app/api-reference/file-conventions/proxy) |
| Astro | `public/` | left for you | `publicDir`, `root` or `base` is set, or a script passes `--root` or `--config` | [configuration](https://docs.astro.build/en/reference/configuration-reference/) |
| Nuxt 3 and 4 | `public/` | left for you | `srcDir`, `rootDir`, `dir.public`, `dir.static` or a base path is set, or the version cannot be told | [public](https://nuxt.com/docs/3.x/directory-structure/public) |
| Nuxt 2 | `static/` | left for you | the same | [static](https://nuxt.com/docs/2.x/directory-structure/static) |
| SvelteKit | `static/` | left for you (`src/app.html`) | `assets` or `base` is set in `svelte.config.js` or `vite.config.js` | [project structure](https://svelte.dev/docs/kit/project-structure), [configuration](https://svelte.dev/docs/kit/configuration) |
| Gatsby | `static/` | left for you | `pathPrefix` is set | [static folder](https://www.gatsbyjs.com/docs/how-to/images-and-media/static-folder/) |
| Docusaurus | `static/` | left for you | `staticDirectories` is set, or `baseUrl` is not `/` | [static assets](https://docusaurus.io/docs/static-assets) |
| Hugo | `static/` | `layouts/_default/baseof.html`, `layouts/baseof.html` or `layouts/partials/head.html` | any config file (toml, yaml, yml, json, the `config/` folder) sets `staticDir`, `mounts` or a `baseURL` with a path; for robots.txt also `enableRobotsTXT` | [directories](https://gohugo.io/getting-started/directory-structure/), [configuration](https://gohugo.io/configuration/introduction/), [mounts](https://gohugo.io/configuration/module/), [robots.txt](https://gohugo.io/templates/robots/) |
| Jekyll | the top folder | `_includes/head.html` or `_layouts/default.html` | `source` or `baseurl` is set | [static files](https://jekyllrb.com/docs/static-files/), [configuration](https://jekyllrb.com/docs/configuration/) |
| Eleventy | `public/`, only when the config copies it to the root | the base layout in `_includes/` or `_layouts/` | no such copy, two config files, or `pathPrefix` is set | [passthrough copy](https://www.11ty.dev/docs/copy/), [config files](https://www.11ty.dev/docs/config/) |
| Vite | `public/` | `index.html` | `publicDir`, `root` or `base` is set, or a script passes a folder or a config | [shared options](https://vite.dev/config/shared-options.html) |

For every framework, a settings file that imports another file by a relative path is read with it, and an import that
cannot be read leaves the root files to you. So does a Node server (`express` and the like) in `package.json`.

A server-side app (`manage.py`, `config.ru`, `artisan`, `composer.json`, Flask, Django or Rails, or a plain folder with
Express) gets nothing written. When you know which folder is served at the root, pass `--root DIR` (a folder inside
`--repo`): the root files go there without any of the checks above on which folder it is. Code that writes robots.txt
or llms.txt is still looked for.

The JSON-LD is written only when exactly one file holds the home page's `</head>`. It is left for you when two files
could, when the head comes from a theme, or when the page already has structured data that a second block could
contradict. Open every profile link in it and check that it is yours before you ship it.

`fix` does not check that the folder holds the code of the site you named. It reads how the folder is built. The
review on the branch is yours.

## What it never does

- It does not commit, push, open a pull request, change a remote, change your git config or run a build.
- It does not replace a file that differs from its draft, apart from the two changes above.
- It does not write through a symlink, outside the repository, into a nested repository, into a file git ignores, or
  into a file git was told to stop watching (`assume-unchanged`, `skip-worktree`).
- It does not start in the middle of a merge, rebase, cherry-pick, revert or bisect, on a detached HEAD or in a bare
  repository.
- It starts no program your repository names: git hooks and the fsmonitor program are off, and when the repository's
  own config names a filter or a hook that git would run, it stops and says so (`--no-branch` needs no `git status`,
  so it still works). A filter from your own git config, such as Git LFS, runs on a real run, because `git status`
  needs it. A dry run starts none and leaves that check to the real run.

By default it needs a git work tree with nothing uncommitted, and makes the branch `marmalade/ai-readiness`
(`--branch NAME` picks another). `--no-branch` writes into the folder as it is, which is the only way outside git.

One run writes everything it planned or nothing: when a write fails, what was written is taken back and the branch is
removed. A second run writes nothing that is already there.

## Undoing it

```
marmalade fix --undo
```

It takes back the last run in this repository (add `--repo DIR` as you did for the run). A file `fix` made is removed
only when it still holds what `fix` wrote. A file it changed is put back only when it still holds what `fix` left.
Anything you changed since, or committed, is left and named. When you are on the branch `fix` made, it goes back to the
branch you started from, and deletes the new branch only when it has no commits of its own.

The record it works from is `marmalade-fix.json` in the git folder. Outside git it is `.marmalade-fix.json` beside your
files, which holds the earlier text of the files that were changed: do not publish it. `--undo` removes it.

## The two scores

The output gives the score now and the score to expect once the changes are live. The second one is an estimate. The
live site has not changed yet, so `fix` checks what it wrote instead: the new robots.txt lets the answer bots read `/`
and opens no path that was closed to every crawler, the JSON-LD parses, llms.txt is text. A check counts as passing
only when this run wrote its file, or found the same file there, and that file passed. A robots.txt that needed no
change counts for nothing. When your live robots.txt is not in the repository, the new one is not counted either. After
the deploy, `marmalade audit yoursite.com` gives the real number.

`--json` gives the same result for a script or an agent: `written`, `already`, `left`, `blockers`, `notes`, `score`,
`next` and `undo`.
