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

It audits the live site, drafts the fixes for what failed, and writes the ones it can place. For the rest it says what
to do.

| Draft | Where it goes | Left for you when |
|---|---|---|
| `robots.txt` | your own static file, changed by the smallest amount that lets answer bots in; a new one when the repository has none | code, a setting, a plugin, a script or a hosting rule may answer for it, there are two of them, the file closes the site to every crawler, or the site lives in a folder of a bigger host |
| `llms.txt`, `llms-full.txt` | the folder the framework serves at the root | code, a setting, a script or a plugin may write it, or a different one is already there |
| the IndexNow key file | the same folder; a key file already there is kept when its name is a 32 character key (letters, digits, dashes) with `.txt` and it holds exactly that key. A shorter or longer one gets a second key beside it | that folder is not known |
| the pull request check | `.github/workflows/marmalade-gate.yml`, at the top of the repository | a different file has that name, or git does not track the folder inside its repository (a workflow with a `uses:` line naming `AlexjComeau/marmalade-gate`, or a `run:` with `marmalade gate`, counts as done; one that only mentions the gate leaves the step to you) |
| the identity JSON-LD | before `</head>` in one plain HTML or template file, between two marker comments | see below |
| Markdown twins | not written | always: you get the command that builds them after each build |

The robots.txt, llms.txt, llms-full.txt and JSON-LD are written only when their check failed. The key file and the
pull request check are written whenever they are absent. `--training block` or `--training allow` also shapes a
robots.txt that otherwise needed no change. A `Sitemap:` line is added only with the address where the audit found
your sitemap.

A file of yours is changed in two cases only: your robots.txt, and the page or template that holds your head. Once the
JSON-LD block is there it is yours: a later run leaves it exactly as it is. Delete the block and run again to have it
written fresh.

## Where the root files go, and when `fix` holds back

Without `--root`, `fix` writes root files into the folder your framework serves at the site root, when nothing it
reads puts that in doubt. It says which folder and why, in one sentence, in the output and in the dry run. Read that
sentence: it is an assumption about your build and your host. A setting made only in a host's dashboard, or in a
package your config loads by name, is out of its sight.

`fix` writes root files into a served folder that is already there and holds a file git tracks (outside git, any
file). It starts that folder itself only when the framework's own settings file is here, such as `next.config.js` or
`hugo.toml`, and no other site's settings file sits in a folder below (a theme's sample site, `tests/`, `fixtures/` and
`examples/` do not count), because then the folder it serves is known. Your site also has to be the one at this level,
so the root files are left to you when:

- neither the framework's settings file nor one of its source folders is here (`app/`, `pages/`, `src/`, `content/`,
  `layouts/`, `docs/`, `blog/`, `_posts/`, `_layouts/`, as the framework uses them): a package in `package.json` alone is no sign;
- the folder, or the top of the repository, holds `nx.json`, `lerna.json`, `rush.json`, `angular.json`, `turbo.json`,
  a `pnpm-workspace.yaml` that lists `packages`, or a `workspaces` key. In such a repository, point `--repo` at the one
  app: when that folder holds the framework's own settings file, what sits at the top no longer holds it back
  (`marmalade fix yoursite.com --repo apps/web`);
- a framework's settings file sits in a folder below and none sits here;
- a build or dev command is given any word but a flag `fix` knows takes no value, or a port number (`next build web`
  and `vite build --emptyOutDir app` hold it back, `next dev -p 3001` does not), or a script changes folder before it
  builds. This holds the head too. The commands read are the scripts in `package.json`, and the lines of `Makefile`,
  `netlify.toml`, `vercel.json` and the GitHub workflows inside the folder you give. A workflow at the top of a larger
  repository is not read when `--repo` names a folder below it.

`fix` does not load or run a config file. It looks for names. When one of the names below is anywhere in a config,
as a key, a shorthand, a variable or a word in a comment, the step it governs is left to you, with the name and the
file.

There is one exception, for the root files of a site whose address has no folder. Docusaurus `baseUrl`, Hugo `baseURL`
and Jekyll `baseurl` do not hold them back when every mention of the name is a whole line in its stock form:

- Docusaurus: `baseUrl: '/'` or `baseUrl: "/"`, with an optional comma and `//` comment.
- Hugo: `baseURL` set to `/`, or to an `http` or `https` host with no path and no port. In TOML and YAML the key has no
  indentation.
- Jekyll: `baseurl:` with no indentation, empty or `""`.

The configs `hugo new site`, `create-docusaurus` and `jekyll new` write pass. The last two name the setting in a comment
of their own, and those two lines, word for word, do not count. Any other comment that names it does. `jekyll new` also
sets `theme`, which holds the head.

| Framework | Root files go in | The JSON-LD goes in | Names that hold the root files | Names that hold the head | Config files read | Read in |
|---|---|---|---|---|---|---|
| Plain HTML (an `index.html` and no build setup) | the top folder | the `index.html` there | `publish`, `base`, `command`, `public`, `hosting`, `outputDirectory`, `buildCommand`, `routes`, `builds` | the same | `netlify.toml`, `firebase.json`, `vercel.json` | [Netlify](https://docs.netlify.com/build/configure-builds/file-based-configuration/), [Firebase](https://firebase.google.com/docs/hosting/full-config), [Vercel](https://vercel.com/docs/project-configuration) |
| Next.js | `public/`, or an existing static `app/robots.txt` | left for you | `basePath` | | `next.config.*` | [public folder](https://nextjs.org/docs/app/api-reference/file-conventions/public-folder), [basePath](https://nextjs.org/docs/app/api-reference/config/next-config-js/basePath) |
| Astro | `public/` | left for you | `publicDir`, `root`, `base` | | `astro.config.*` | [configuration](https://docs.astro.build/en/reference/configuration-reference/) |
| Nuxt 3 and 4 | `public/` | left for you | `srcDir`, `rootDir`, `dir`, `baseURL`, `base`, `extends`; also a `layers/` folder | | `nuxt.config.*`, `.config/nuxt.*`, `.nuxtrc` | [settings](https://nuxt.com/docs/api/nuxt-config), [public](https://nuxt.com/docs/3.x/directory-structure/public) |
| Nuxt 2 | `static/` | left for you | the same | | the same | [static](https://nuxt.com/docs/2.x/directory-structure/static) |
| SvelteKit | `static/` | left for you (`src/app.html`) | `assets`, `base`, `paths`, `files` | | `svelte.config.*`, `vite.config.*` | [configuration](https://svelte.dev/docs/kit/configuration) |
| Gatsby | `static/` | left for you | `pathPrefix` | | `gatsby-config.*` | [static folder](https://www.gatsbyjs.com/docs/how-to/images-and-media/static-folder/), [path prefix](https://www.gatsbyjs.com/docs/how-to/previews-deploys-hosting/path-prefix/) |
| Docusaurus | `static/` | left for you | `staticDirectories`, `baseUrl` | | `docusaurus.config.*` | [settings](https://docusaurus.io/docs/api/docusaurus-config) |
| Hugo | `static/` | `layouts/_default/baseof.html`, `layouts/baseof.html`, or a `head.html` partial that a layout includes | `staticDir`, `mounts`, `baseURL`, `publishDir` | `layoutDir`, `themesDir`, `theme`, `mounts`, `module` | `hugo.*` and `config.*` (toml, yaml, yml, json), the `config/` folder | [all settings](https://gohugo.io/configuration/all/) |
| Jekyll | the top folder | `_includes/head.html` that a page includes, or `_layouts/default.html` | `source`, `baseurl` | `source`, `layouts_dir`, `includes_dir`, `theme`, `remote_theme` | `_config.yml`, `.yaml`, `.toml` | [settings](https://jekyllrb.com/docs/configuration/default/), [themes](https://jekyllrb.com/docs/themes/) |
| Eleventy | nowhere without `--root`: a folder is copied to the site only when its config says so, and `fix` does not read that | the base layout in `_includes/` or `_layouts/` | | `dir`, `input`, `includes`, `layouts`, `setInputDirectory`, `setIncludesDirectory`, `setLayoutsDirectory` | `.eleventy.js`, `eleventy.config.*` | [settings](https://www.11ty.dev/docs/config/), [passthrough copy](https://www.11ty.dev/docs/copy/) |
| Vite | `public/` | `index.html` | `publicDir`, `root`, `base` | `root`, `input`, `rollupOptions`, `rolldownOptions` | `vite.config.*` | [shared options](https://vite.dev/config/shared-options.html), [build options](https://vite.dev/config/build-options.html) |

For robots.txt, any word holding `robots` or `sitemap` in a config, and any package whose name holds one, leaves it
to you. A plugin may write the file. llms.txt has the same rule with `llms`.

These also count as doubt:

- a config file that cannot be read, or one with a name `fix` does not know beside the known ones (`vite.config.prod.js`);
- an import by a relative path that cannot be followed, or a file loaded by a name worked out when the config runs
  (relative imports are read along with the config, and so is the framework's own key in `package.json`);
- a build script that passes an option such as `--config`, `--root` or `--base`;
- `workspaces` in `package.json` or a `pnpm-workspace.yaml`;
- a Node server (`express` and the like) in `package.json`, or another tool built on Vite, such as VitePress;
- for plain HTML, a `wrangler` file, a host file above `--repo`, a workflow or script that publishes with GitHub Pages
  tools, or another folder that holds an `index.html`;
- for Nuxt, a version that cannot be told from the repository.

Without `--root`, a server-side app (`manage.py`, `config.ru`, `artisan`, `composer.json`, `main.go`, Flask, FastAPI, Starlette,
Django, Rails or Sinatra, or a plain or Vite folder with a Node server) gets nothing written.

**`--root DIR`** names the folder your site serves at its root, inside `--repo`. The root files go there, whatever the
settings say about folders. It does not move the head: for a plain site the `index.html` in that folder is used, and
for the others the head names still hold. Code, plugins or settings that may write robots.txt or llms.txt are still
looked for.

Names must match in letter case. When git or the disk has `public/Robots.txt` or `Public/`, `fix` says so and leaves
that step to you, since a server that minds letter case serves only the exact name. The folder you pass to `--repo` can
be typed in any case the disk accepts: `fix` uses git's spelling of it.

The JSON-LD is written only when exactly one file holds the home page's `</head>`. It is left for you when two files
could, when a theme may supply the head, or when the page already has structured data that a second block could
contradict. Open every profile link in it and check that it is yours before you ship it.

`fix` does not check that the folder holds the code of the site you named. It reads how the folder is built. The
review on the branch is yours.

## What it never does

- It does not commit, push, open a pull request, change a remote, change your git config or run a build.
- It does not replace a file that differs from its draft, apart from the two changes above.
- It opens nothing in your repository that is not an ordinary file. A pipe or a device, or a `package.json` linked from
  outside the repository, counts as a file that could not be read: the root files and the head are left to you. With a
  pipe or a device where git keeps ignore or attribute rules, it stops before asking git anything that would wait on it.
- It does not write through a symlink, outside the repository, into a nested repository, into a file git ignores, or
  where git tracks a file that is not in the work tree.
- It starts no program your repository names: git hooks and the fsmonitor program are off, and when the repository's
  own config names a filter or a hook that git would run, it stops and says so (`--no-branch` needs no `git status`,
  so it still works). A filter from your own git config, such as Git LFS, runs on a real run, because `git status`
  needs it. A dry run starts none and leaves that check to the real run.

## When it refuses

It writes nothing, and says why, in these states:

- a merge, rebase, cherry-pick, revert or bisect in progress, a detached HEAD or a bare repository;
- a sparse checkout;
- a file it would write or change is marked `assume-unchanged` or `skip-worktree`.

By default it also needs a git work tree with a commit and nothing uncommitted, in a folder git tracks, and makes the
branch `marmalade/ai-readiness`. It refuses when a branch or tag of that name is there (`--branch NAME` picks
another). `--no-branch` writes into the folder as it is, and is the only way outside git.

When a write fails, what the run had written is taken back and the branch is removed. If that cannot finish, the
message names the files left as written and says whether the branch is still there. A second run writes nothing that
is already there.

## Undoing it

```
marmalade fix --undo
```

It takes back the last run in this repository (add `--repo DIR` as you did for the run). A file `fix` made is removed
only when it still holds what `fix` wrote. A file it changed is put back only when it still holds what `fix` left.
Anything you changed since, or committed, is left and named. When you are on the branch `fix` made, it goes back to the
branch you started from. It deletes the new branch only when that branch still points where `fix` made it. When it
cannot finish, the run stays on record and you can run `--undo` again.

`--undo` changes nothing when the branch to go back to is checked out in another work tree, or when the repository's
config names a git hook and there is a branch to take back. Its checkout does not replace an ignored file of yours: it
names the file and keeps the record. After a `--no-branch` run, a file you had staged a change to is put back as it
was, with that change still staged, unless you have since staged the run's version too: then the text is restored and
your earlier change is left unstaged. A file left because you staged another version of it keeps the run on record.

The record it works from is `marmalade-fix.json` in the git folder. Outside git it is `.marmalade-fix.json` beside your
files, which holds the earlier text of the files that were changed: keep it out of what you publish or commit. `--undo`
removes it. A record of that name that git tracks is not trusted.

## The two scores

The output gives the score now and the score to expect once the changes are live. The second one is an estimate. The
live site has not changed yet, so `fix` checks what it wrote instead: the new robots.txt lets the answer bots read `/`
and opens no path that was closed to every crawler, the JSON-LD parses, llms.txt is text. A check counts as passing
only when this run wrote its file and that file passed. A file that was already in the repository counts for nothing:
when the live site still fails its check, the output says that either the change is not deployed yet or the file is not
served from there. When your live robots.txt is not in the repository, the new one is not counted either. After the
deploy, `marmalade audit yoursite.com` gives the real number.

`--json` gives the same result for a script or an agent: `written`, `already`, `left`, `blockers`, `notes`, `score`,
`next` and `undo`.
