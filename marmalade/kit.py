"""What Marmalade knows about web frameworks, for the kit that `marmalade audit SITE --kit DIR` writes.

A coding agent turns that kit of fixes into one pull request, so it has to know, for the framework the site is built
with: where a file goes to be served at the site root, where a tag goes to reach every page's head, which folder the
build writes, and how to run a command after each build. `detect` names the framework from the repository or a page,
and `checklist` writes the steps. An entry is `verified` when its facts were read in the framework's own
documentation or starter project; where one was not, the sentence says what to check.
"""
import json
import re
import stat
from html.parser import HTMLParser
from pathlib import Path

LIMIT = 1_000_000          # bytes of a package.json, or characters of a page, read

_POSTBUILD = ('Add a "postbuild" script to package.json holding the command, which npm and pnpm run after "build"; '
              'Yarn 2 and later skips it, so there append `&& ` and the command to the "build" script.')


def _entry(label, static_dir, build_dir, head, after_build, verified=True):
    return {"label": label, "static_dir": static_dir, "build_dir": build_dir, "head": head, "after_build": after_build,
            "verified": verified}


FRAMEWORKS = {
    "nextjs": _entry(
        "Next.js", "public", "out",
        "With the App Router, put the tags inside the root layout (app/layout.tsx or src/app/layout.tsx, in each one if "
        "there are several), the JSON-LD as a <script> with dangerouslySetInnerHTML; with the Pages Router, put them in "
        "the <Head> from next/document in pages/_document.tsx.",
        _POSTBUILD + " Only a static export (output: 'export' in next.config) writes its HTML to out/."),
    "astro": _entry(
        "Astro", "public", "dist",
        "Put the tags in the <head> of the layout component in src/layouts/, and "
        "check that every page uses that layout, since Astro applies none by itself.",
        _POSTBUILD),
    "hugo": _entry(
        "Hugo", "static", "public",
        "Put the tags in the head partial that layouts/baseof.html includes (layouts/_partials/head.html, or "
        "layouts/partials/head.html in older projects); if it belongs to a theme, copy it to the same path under the "
        "project's layouts/ and edit the copy.",
        "Chain the command onto the build command in your host or CI settings: `hugo && ` and the command."),
    "jekyll": _entry(
        "Jekyll", ".", "_site",
        "Put the tags in the <head> of the layout in _layouts/ or the include it uses from _includes/; if a gem theme "
        "supplies that file, copy it into the project first.",
        "Chain the command after the build in your host or CI settings: `bundle exec jekyll build && ` and the command "
        "(the classic GitHub Pages build cannot run it, so there build with GitHub Actions)."),
    "docusaurus": _entry(
        "Docusaurus", "static", "build",
        "Add to the headTags array in docusaurus.config.js (or .ts) one entry with tagName 'script', attributes "
        "{type: 'application/ld+json'} and the JSON as innerHTML, and one with tagName 'link' for each <link>.",
        _POSTBUILD),
    "nuxt": _entry(
        "Nuxt", "public", ".output/public",
        "Add to app.head in nuxt.config.ts a script entry with type 'application/ld+json' and the JSON as innerHTML, "
        "and a link entry for each <link>.",
        _POSTBUILD.replace('after "build"', 'after "build" (name it "postgenerate" if the site builds with "generate")')
        + " `nuxt generate` writes the HTML to .output/public."),
    "sveltekit": _entry(
        "SvelteKit", "static", "build",
        "Put the tags in the <head> of src/app.html, the template of every page, before %sveltekit.head%.",
        _POSTBUILD + " HTML lands in build/ for prerendered pages with @sveltejs/adapter-static."),
    "gatsby": _entry(
        "Gatsby", "static", "public",
        "In gatsby-ssr.js, export onRenderBody and pass the <script> and <link> elements to setHeadComponents.",
        _POSTBUILD),
    "eleventy": _entry(
        "Eleventy", "public", "_site",
        "Put the tags in the <head> of the base layout in _includes/, and check that every template reaches it through "
        "its layout setting.",
        _POSTBUILD + " If the config does not already copy public/ to the root, add "
        'eleventyConfig.addPassthroughCopy({"./public/": "/"}).'),
    "vite": _entry(
        "Vite", "public", "dist",
        "Put the tags in the <head> of index.html at the project root, and of every other HTML entry in a multi-page app.",
        _POSTBUILD),
    "static": _entry(
        "Plain HTML", ".", ".",
        "Put the tags inside the <head> of every HTML file, or of the one template or include they share.",
        "With no build step, that is by hand or in the deploy job (this assumes the repository root is the published "
        "folder)."),
}

# package.json name -> framework, for the ones that say how the whole site is built (vite is weaker: see detect)
_PACKAGES = {"next": "nextjs", "astro": "astro", "@docusaurus/core": "docusaurus", "nuxt": "nuxt",
             "@sveltejs/kit": "sveltekit", "gatsby": "gatsby", "@11ty/eleventy": "eleventy"}
_GENERATOR = re.compile(r"(?i)\s*(next\.js|astro|hugo|jekyll|docusaurus|nuxt|sveltekit|gatsby|eleventy)\b")
_ASSETS = {"/_next/": "nextjs", "/_astro/": "astro", "/_nuxt/": "nuxt"}
_BUNDLE = re.compile(r"/assets/[\w.-]+-[\w-]{8,}\.js$")       # /assets/index-B1x9QzAb.js: how Vite names a built entry


def _found(framework, evidence):
    return {"framework": framework, "evidence": evidence}


def read_file(path, limit=None):
    """What a regular file holds, one byte past `limit` at most, or None. A pipe, a socket, a device or a folder is not opened."""
    try:
        if not stat.S_ISREG(path.stat().st_mode):
            return None
        with open(path, "rb") as f:
            return f.read() if limit is None else f.read(limit + 1)
    except OSError:
        return None


def _dependencies(root):
    """The names in package.json's dependencies and devDependencies; empty when it is missing, broken or huge. A pipe or a
    link out of the folder is not opened."""
    path = root / "package.json"
    try:
        raw = read_file(path, LIMIT) if path.resolve().is_relative_to(root.resolve()) else None
        if raw is None:
            return set()
        data = json.loads(raw.decode("utf-8-sig")) if len(raw) <= LIMIT else {}
    except (OSError, ValueError, RecursionError):
        return set()
    if not isinstance(data, dict):
        return set()
    return {name for key in ("dependencies", "devDependencies") if isinstance(data.get(key), dict) for name in data[key]}


_HUGO_FORMATS = ("toml", "yaml", "yml", "json")       # gohugoio/hugo config/configLoader.go, ValidConfigFileExtensions


def _from_repo(root):
    names = _dependencies(root)
    listed = sorted(n for n in _PACKAGES if n in names)
    if len(listed) == 1:
        return _found(_PACKAGES[listed[0]], f"package.json lists {listed[0]}")
    if listed:
        return None          # two site frameworks in one package.json: neither is certain
    for name in (f"{folder}hugo.{ext}" for folder in ("", "config/_default/") for ext in _HUGO_FORMATS):
        if (root / name).is_file():
            return _found("hugo", f"the repository has {name}")
    # config.toml is also Zola's, which keeps its templates in templates/
    config = next((f"config.{ext}" for ext in _HUGO_FORMATS if (root / f"config.{ext}").is_file()), None)
    if (config and (root / "content").is_dir() and not (root / "templates").is_dir()
            and ((root / "layouts").is_dir() or (root / "themes").is_dir())):
        return _found("hugo", f"{config} sits beside Hugo's content and layout folders")
    if (root / "_config.yml").is_file() and "hexo" not in names:          # Hexo has a _config.yml too
        return _found("jekyll", "the repository has _config.yml")
    if "vite" in names and (root / "index.html").is_file():          # without index.html, Vite only builds a part
        return _found("vite", "package.json lists vite")
    return None


class _Signals(HTMLParser):
    """The generator tags of a page, and the framework folders its own scripts and stylesheets load from."""

    def __init__(self):
        super().__init__()
        self.generators, self.assets, self.bundle = [], [], False

    def handle_starttag(self, tag, attrs):
        a = {k: v or "" for k, v in attrs}
        if tag == "meta" and a.get("name", "").lower() == "generator":
            match = _GENERATOR.match(a.get("content", ""))
            if match:
                self.generators.append("nextjs" if match[1].lower() == "next.js" else match[1].lower())
        url = a.get("src", "") if tag == "script" else a.get("href", "") if tag == "link" else ""
        self.assets += [prefix for prefix in _ASSETS if url.startswith(prefix)]
        if tag == "script" and a.get("type", "").lower() == "module" and _BUNDLE.match(url):
            self.bundle = True


def _from_page(html, headers):
    page = _Signals()
    page.feed(html[:LIMIT])
    named = set(page.generators)
    if len(named) == 1:
        key = named.pop()
        return _found(key, f"the page's generator tag names {FRAMEWORKS[key]['label']}")
    if named:
        return None
    signals = {_ASSETS[prefix]: f"the page loads files from {prefix}" for prefix in page.assets}
    for name, value in (headers or {}).items():
        match = _GENERATOR.match(str(value)) if name.lower() == "x-powered-by" else None
        if match and match[1].lower() in ("next.js", "nuxt"):
            key = "nextjs" if match[1].lower() == "next.js" else "nuxt"
            signals[key] = f"the x-powered-by header names {FRAMEWORKS[key]['label']}"
    if len(signals) == 1:
        return _found(*signals.popitem())
    if not signals and page.bundle:
        return _found("vite", "the page loads one bundled script from /assets/, as a Vite build does")
    return None


# every extension a JavaScript config is written with. Reading one more than a framework loads costs nothing: its names only hold.
_CODE = r"\.(?:js|cjs|mjs|ts|cts|mts|jsx|tsx)"
_HUGO_FILE = r"\.(?:toml|yaml|yml|json)"


# The stock site-path line a scaffold writes, which does not leave the root files to the person (see fix._stock). Each entry:
# the config files it can sit in, the whole line, and how the next line could still change the value. A third entry is the
# one comment line a generator writes that names the setting: matched whole, it does not count as a mention.
_REST = r"[^\r\n\u2028\u2029]*"                       # the rest of a comment: nothing that JavaScript or YAML reads as a new line
_ADDRESS = r"(?:/|https?://[A-Za-z0-9](?:[A-Za-z0-9.-]*[A-Za-z0-9])?/?)"      # "/", or a host with no path


def _js(stem, **more):
    """A framework whose config is `stem` with any JavaScript extension: any other file of that name is one fix does not know."""
    return {"configs": stem + _CODE, "family": stem + r"[^/]*", **more}


# What `marmalade fix` needs on top, to put a file into the site's own code. It says nothing in the checklist.
# `fix` reads no value from a config. When a name below is anywhere in one, the step it governs is left to the person.
# "configs": the settings files the framework loads; the files they import by a relative path are read with them.
# "family": any file that looks like one of its settings files. One that "configs" does not cover is in doubt.
# "root": names that can move where root files are served from. "head_names": names that can move which file holds the head.
# (robots.txt and llms.txt have one rule for every framework, in fix.py: any word with "robots", "sitemap" or "llms" in it.)
# "flags": a command-line option or variable in a build script that does either.
# "routes": the paths whose code writes a root file at build or run time; {name} is the file's name, "robots" or "llms".
# "heads": the files that may hold the home page's <head>, as patterns over paths in the repository. `fix` writes only
#          when exactly one file it finds under "heads" holds </head> and that file also matches "head".
# "served": why the root folder is what it is, for the sentence that says it; None where fix cannot tell without a config.
# Each list was read in December 2026 in the pages named above it.
SITE_CODE = {
    # config names: https://github.com/vercel/next.js/blob/canary/packages/next/src/shared/lib/constants.ts (CONFIG_FILES)
    # public/: https://nextjs.org/docs/app/api-reference/file-conventions/public-folder
    # basePath: https://nextjs.org/docs/app/api-reference/config/next-config-js/basePath
    # app/robots.ts: https://nextjs.org/docs/app/api-reference/file-conventions/metadata/robots
    # middleware and proxy answer before public/: https://nextjs.org/docs/app/api-reference/file-conventions/proxy
    "nextjs": _js(r"next\.config", root=("basePath",), also_static=("app", "src/app"), served="Next.js serves public/ at the site root",
                  sources=("app", "pages", "src"), commands=(("next",), ("build", "dev"), None),
                  routes=(r"(?:src/)?app/(?:.*/)?{name}" + _CODE, r"(?:src/)?(?:app|pages)/(?:.*/)?{name}\.txt(?:" + _CODE + "|/.*)",
                          r"(?:src/)?pages/api/{name}(?:\.txt)?" + _CODE)),
    # config names: https://github.com/withastro/astro/blob/main/packages/astro/src/core/config/config.ts
    # publicDir, root, base: https://docs.astro.build/en/reference/configuration-reference/
    # endpoints in src/pages: https://docs.astro.build/en/guides/endpoints/
    "astro": _js(r"astro\.config", root=("publicDir", "root", "base"), served="Astro serves public/ at the site root",
                 sources=("src",), commands=(("astro",), ("build", "dev"), None),
                 flags=r"\bastro\b[^&|;\n]*\s--(?:root|config|base)\b", routes=(r"(?:.*/)?pages/{name}\.txt" + _CODE,)),
    # config names, .config/ and .nuxtrc: https://github.com/unjs/c12/blob/main/src/loader.ts, which Nuxt loads its config with
    # srcDir, rootDir, dir, app.baseURL, extends: https://nuxt.com/docs/api/nuxt-config
    # public/ since 3: https://nuxt.com/docs/3.x/directory-structure/public ; static/ and router.base in 2:
    # https://nuxt.com/docs/2.x/directory-structure/static
    "nuxt": {"configs": r"nuxt\.config(?:" + _CODE + r"|\.(?:json|jsonc|json5|yaml|yml|toml))|\.config/nuxt(?:\.config)?\.[\w]+|\.nuxtrc",
             "family": r"(?:\.config/)?nuxt\.config[^/]*", "root": ("srcDir", "rootDir", "dir", "baseURL", "base", "extends"),
             "served": "Nuxt {major} serves {folder} at the site root",
             "sources": ("app", "pages", "src"), "commands": (("nuxt", "nuxi"), ("build", "dev", "generate"), None),
             "flags": r"\bnux[ti]\b[^&|;\n]*\s(?:--config-file|--cwd|--rootDir|-c)\b|NUXT_APP_BASE_URL",
             "routes": (r"(?:.*/)?server/(?:routes|middleware)/{name}(?:\.txt)?(?:\.get)?" + _CODE,)},
    # static/: https://svelte.dev/docs/kit/project-structure ; files.assets and paths.base, in svelte.config.js up to 2 and in
    # vite.config.js since: https://svelte.dev/docs/kit/configuration
    "sveltekit": _js(r"(?:svelte|vite)\.config", root=("assets", "base", "paths", "files"), served="SvelteKit serves static/ at the site root",
                     sources=("src",), commands=(("vite",), ("build", "dev", "serve"), ("preview", "optimize")),
                     routes=(r"src/routes/(?:.*/)?{name}\.txt/\+server" + _CODE,)),
    # config names: https://www.gatsbyjs.com/docs/reference/config-files/gatsby-config/
    # static/: https://www.gatsbyjs.com/docs/how-to/images-and-media/static-folder/
    # pathPrefix: https://www.gatsbyjs.com/docs/how-to/previews-deploys-hosting/path-prefix/
    "gatsby": _js(r"gatsby-config", root=("pathPrefix",), served="Gatsby serves static/ at the site root",
                  sources=("src",), commands=(("gatsby",), ("build", "develop"), None),
                  flags=r"\bgatsby\b[^&|;\n]*\s--prefix-paths\b|PREFIX_PATHS", routes=(r"src/pages/{name}\.txt" + _CODE,)),
    # config names: https://github.com/facebook/docusaurus/blob/main/packages/docusaurus/src/server/config.ts
    # staticDirectories, baseUrl: https://docusaurus.io/docs/api/docusaurus-config
    "docusaurus": _js(r"docusaurus\.config", root=("staticDirectories", "baseUrl"), served="Docusaurus serves static/ at the site root",
                      sources=("docs", "src", "blog"), commands=(("docusaurus",), ("build", "start"), None),
                      flags=r"\bdocusaurus\b[^&|;\n]*\s--config\b",
                      stock=("baseUrl", ((r"\.(?:js|cjs|mjs|ts|cts|mts|jsx|tsx)$",
                                          rf"""[ \t]*baseUrl:[ \t]*(?:'/'|"/")[ \t]*(?P<comma>,)?[ \t]*(?://{_REST})?""", "js"),),
                             "// Set the /<baseUrl>/ pathname under which your site is served"),
                      routes=(r"src/pages/{name}\.txt" + _CODE,)),
    # config names and formats: https://github.com/gohugoio/hugo/blob/master/config/configLoader.go ; the config/ folder:
    # https://gohugo.io/configuration/introduction/ ; staticDir, publishDir, mounts, module, baseURL, layoutDir, themesDir,
    # theme: https://gohugo.io/configuration/all/
    "hugo": {"heads": r"layouts/.*\.html", "head": r"layouts/(?:_default/)?baseof\.html|layouts/_?partials/head\.html",
             "configs": r"(?:hugo|config)" + _HUGO_FILE + r"|config/.*" + _HUGO_FILE, "family": r"(?!hugo_stats\.json$)(?:hugo|config)[._-][^/]*" + _HUGO_FILE,
             "root": (r"staticDir\d*", "mounts", "baseURL", "publishDir"), "head_names": ("layoutDir", "themesDir", "theme", "mounts", "module"),
             "served": "Hugo copies static/ to the site root",
             "sources": ("content", "layouts"),
             "commands": (("hugo",), ("build", "server", "serve"), ("version", "new", "mod", "env", "config", "list", "deploy", "convert")),
             "stock": ("baseURL", ((r"\.toml$", rf"""baseURL[ \t]*=[ \t]*(?:"{_ADDRESS}"|'{_ADDRESS}')[ \t]*(?:#{_REST})?""", None),
                                   (r"\.ya?ml$", rf"""baseURL:[ \t]+(?:"{_ADDRESS}"|'{_ADDRESS}'|{_ADDRESS})(?:[ \t]+#{_REST})?[ \t]*""", "yaml"),
                                   (r"\.json$", rf"""[ \t]*"baseURL"[ \t]*:[ \t]*"{_ADDRESS}"[ \t]*(?P<comma>,)?[ \t]*""", "js")), None),
             "flags": r"\bhugo\b[^&|;\n]*\s(?:--config|--configDir|--source|-s|--baseURL|-b|--layoutDir|--themesDir|--theme|-t)\b"
                      r"|HUGO_(?:STATICDIR|MODULE|BASEURL|ENABLEROBOTSTXT|LAYOUTDIR|THEME|PUBLISHDIR)"},
    # _config.yml, .yaml or .toml: https://github.com/jekyll/jekyll/blob/master/lib/jekyll/configuration.rb
    # source, baseurl, layouts_dir, includes_dir: https://jekyllrb.com/docs/configuration/default/
    # theme and remote_theme: https://jekyllrb.com/docs/themes/ ; files without front matter are copied as they are:
    # https://jekyllrb.com/docs/static-files/
    "jekyll": {"heads": r"(?:_layouts|_includes)/.*\.html|index\.html", "head": r"_includes/head\.html|_layouts/default\.html",
               "configs": r"_config\.(?:yml|yaml|toml)", "family": r"_config[^/]*\.(?:yml|yaml|toml|json)", "root": ("source", "baseurl"),
               "head_names": ("source", "layouts_dir", "includes_dir", "theme", "remote_theme"),
               "stock": ("baseurl", ((r"\.ya?ml$", rf"""baseurl:(?:[ \t]+(?:""|''))?(?:[ \t]+#{_REST})?[ \t]*""", "yaml"),),
                         'description: >- # this means to ignore newlines until "baseurl:"'),
               "sources": ("_posts", "_layouts"), "commands": (("jekyll",), ("build", "serve", "server", "b", "s"), None),
               "served": "Jekyll copies a file with no front matter from the top folder to the site root",
               "flags": r"\bjekyll\b[^&|;\n]*\s(?:--config|--source|-s|--baseurl|-b|--layouts)\b", "routes": ()},
    # config names: https://www.11ty.dev/docs/config/ ; dir.input, dir.includes, dir.layouts and their set methods: the same page.
    # Eleventy serves nothing but what it builds or is told to copy (https://www.11ty.dev/docs/copy/), so root files are left.
    "eleventy": {"heads": r"(?:src/)?(?:_includes|_layouts)/.*\.(?:html|njk|liquid)|(?:src/)?index\.(?:html|njk|liquid)",
                 "head": r"(?:src/)?(?:_includes|_layouts)/(?:.*/)?(?:base|default|layout|main|head)[^/]*\.(?:html|njk|liquid)",
                 "configs": r"\.eleventy\.js|eleventy\.config" + _CODE, "family": r"\.eleventy[^/]*|eleventy\.config[^/]*",
                 "head_names": ("dir", "input", "includes", "layouts", "setInputDirectory", "setIncludesDirectory", "setLayoutsDirectory"),
                 "served": None, "flags": r"\beleventy\b[^&|;\n]*\s(?:--config|--input)\b",
                 "routes": (r"(?!public/)(?:.*/)?{name}(?:\.txt)?\.(?:njk|liquid|md|html|hbs|ejs|pug|webc|11ty\.(?:js|cjs|mjs))",)},
    # config names: https://github.com/vitejs/vite/blob/main/packages/vite/src/node/constants.ts (DEFAULT_CONFIG_FILES)
    # publicDir, root, base: https://vite.dev/config/shared-options.html ; build.rollupOptions and rolldownOptions, which name
    # other HTML entries: https://vite.dev/config/build-options.html
    "vite": _js(r"vite\.config", heads=r"index\.html", head=r"index\.html", root=("publicDir", "root", "base"),
                head_names=("root", "input", "rollupOptions", "rolldownOptions"), served="Vite serves public/ at the site root",
                sources=("src",), commands=(("vite",), ("build", "dev", "serve"), ("preview", "optimize")),
                flags=r"\bvite\b[^&|;\n]*\s(?:--config|-c|--base|--publicDir)\b|\bvite(?:\s+(?:build|dev|serve))?\s+(?!(?:build|dev|serve|preview|optimize)\b)[\w./]"),
    # a repository with no build: the host's own settings are its config.
    # publish, base, command: https://docs.netlify.com/build/configure-builds/file-based-configuration/
    # public, hosting: https://firebase.google.com/docs/hosting/full-config
    # outputDirectory, buildCommand, routes, builds: https://vercel.com/docs/project-configuration
    "static": {"heads": r"index\.html", "head": r"index\.html", "configs": r"netlify\.toml|firebase\.json|vercel\.json",
               "root": ("publish", "base", "command", "public", "hosting", "outputDirectory", "buildCommand", "routes", "builds"),
               "served": "with no build setup and no host setting that names another folder, it is taken to be what your host publishes"},
}


def detect(repo=None, html="", headers=None):
    """The framework a site is built with -> {"framework": a key of FRAMEWORKS, "evidence": one plain phrase}.
    The repository folder is read first, then the page and its response headers. Signals that point two ways decide
    nothing: the answer is then "static"."""
    return ((repo is not None and _from_repo(Path(repo))) or _from_page(html or "", headers)
            or _found("static", "no framework found"))


def _place(item, fw, build, site):
    """One file of the kit -> where the agent puts it."""
    name, goes = item["name"], item["goes"]
    if goes == "root":
        host, _, section = site.partition("/")
        if name == "robots.txt" and section:
            return (f"`{name}` only counts at https://{host}/robots.txt, the root of the host, which the repository for "
                    f"/{section}/ may not publish. Put it in whatever serves that address (for a GitHub project page, the "
                    f"`{host}` repository).")
        folder = ("the folder the site is published from (the repository root, unless a build writes the site elsewhere)"
                  if fw["static_dir"] == "." else f"`{fw['static_dir']}/`")
        return f"Put `{name}` in {folder}, so it is served at https://{site}/{name}."
    if goes == "head":
        return f"Add the contents of `{name}` to every page's <head> (see \"The head\" below)."
    if goes == "ci":
        base = name.rsplit("/", 1)[-1]
        return f"Save `{name}` as `.github/workflows/{base}` (on another CI system, run the same commands there)."
    if build == ".":
        return (f"Copy what is in `{name}` into the published folder, so each .md file sits beside the page it copies. Where a "
                "Markdown file of your own is already at that address, keep yours.")
    return f"Do not commit `{name}`: the command after the build makes it in `{build}/` on every build."


def checklist(framework, files, site, build_dir=None, manual=None):
    """CHECKLIST.md: numbered steps that turn the kit into one pull request. `files` is a list of
    {"name", "what", "goes": "root" | "head" | "ci" | "build"}; `build_dir` replaces the framework's usual one; `manual`
    lists the failures no file fixes, as {"label", "detail", "how"}."""
    fw = FRAMEWORKS.get(framework) or FRAMEWORKS["static"]
    build = (build_dir or fw["build_dir"]).rstrip("/") or "."
    site = re.sub(r"^https?://", "", site).rstrip("/")
    typed = site + "/" if "/" in site else site             # a site in a folder is typed with the slash at its end
    command = f"marmalade twins --from {build} {typed}"
    names = {f["name"] for f in files}
    goes = {f["goes"] for f in files}
    steps = [f"{_place(f, fw, build, site)} Why: {f['what'].rstrip('.')}." for f in files]
    needs = "needs Python 3.12 or newer and `pip install marmalade-ai`."
    if "build" in goes and build == ".":
        steps += [f"When a page changes, run `{command}` and commit what it writes, so its twin stays current. "
                  f"{fw['after_build']} The machine that runs it {needs}"]
    elif "build" in goes:
        steps += [
            f"Run `{command}` after every build, so each page gets its Markdown twin. {fw['after_build']} The machine "
            f"that builds {needs}",
            f"Build the site and check that `{build}/` holds .html files and their .md twins. If it holds no .html files "
            f"(pages rendered by a server), leave the command out of the build, run `marmalade twins {typed} --out "
            f"{fw['static_dir']}` against the live site and commit the files it writes.",
        ]
    steps += [
        "Open one pull request with all of these changes.",
        f"After it is deployed, run `marmalade audit {typed}` and fix what it still reports.",
    ]
    unsure = "" if fw["verified"] else "\nCheck these paths against the project: they were not confirmed in documentation.\n"
    out = [f"# Fixes for {site} ({fw['label']})", unsure, "## Steps", "", *(f"{n}. {step}" for n, step in enumerate(steps, 1)), ""]
    if "head" in goes:
        out += ["## The head", "", fw["head"], ""]
    if manual:
        out += ["## What no file here fixes", "", "The audit also found these. Each needs a change in the site's settings or pages:", ""]
        out += [f"- {m['label']}: {m['detail'].rstrip('.')}. {m.get('how') or ''}".rstrip() for m in manual]
        out += [""]
    cautions = []
    if names & {"robots.txt", "llms.txt"}:
        cautions.append("- If the site already has a robots.txt or llms.txt, or code or a plugin that writes one, read the diff and "
                        "keep its rules. Change that source and do not add a second file.")
    cautions.append("- The IndexNow key file is meant to be public: search engines read it to confirm the site is yours. Commit it "
                    "under the exact name it has.")
    if "head" in goes:
        cautions.append("- Open every profile link in the JSON-LD and ask the owner to confirm each one is theirs before adding it. "
                        "Remove any that is not.")
    return "\n".join(out + ["## Before you open the pull request", "", *cautions, ""])
