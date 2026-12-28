"""What Marmalade knows about web frameworks, for the kit that `marmalade audit SITE --kit DIR` writes.

A coding agent turns that kit of fixes into one pull request, so it has to know, for the framework the site is built
with: where a file goes to be served at the site root, where a tag goes to reach every page's head, which folder the
build writes, and how to run a command after each build. `detect` names the framework from the repository or a page,
and `checklist` writes the steps. An entry is `verified` when its facts were read in the framework's own
documentation or starter project; where one was not, the sentence says what to check.
"""
import json
import re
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


def _dependencies(root):
    """The names in package.json's dependencies and devDependencies; empty when it is missing, broken or huge."""
    try:
        with open(root / "package.json", "rb") as f:
            raw = f.read(LIMIT + 1)
        data = json.loads(raw.decode("utf-8-sig")) if len(raw) <= LIMIT else {}
    except (OSError, ValueError, RecursionError):
        return set()
    if not isinstance(data, dict):
        return set()
    return {name for key in ("dependencies", "devDependencies") if isinstance(data.get(key), dict) for name in data[key]}


def _from_repo(root):
    names = _dependencies(root)
    listed = sorted(n for n in _PACKAGES if n in names)
    if len(listed) == 1:
        return _found(_PACKAGES[listed[0]], f"package.json lists {listed[0]}")
    if listed:
        return None          # two site frameworks in one package.json: neither is certain
    for name in ("hugo.toml", "hugo.yaml", "hugo.json", "config/_default/hugo.toml", "config/_default/hugo.yaml"):
        if (root / name).is_file():
            return _found("hugo", f"the repository has {name}")
    # config.toml is also Zola's, which keeps its templates in templates/
    if ((root / "config.toml").is_file() and (root / "content").is_dir() and not (root / "templates").is_dir()
            and ((root / "layouts").is_dir() or (root / "themes").is_dir())):
        return _found("hugo", "config.toml sits beside Hugo's content and layout folders")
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


_CODE = r"\.(?:ts|js|mjs|cjs|tsx|jsx)"

# What `marmalade fix` needs on top, to put a file into the site's own code. It says nothing in the checklist.
# "head": the files that may hold the home page's <head>, as patterns over paths in the repository. `fix` writes only when
#         exactly one file it finds under "heads" holds </head> and that file also matches "head".
# "moved": (config files, pattern): a setting that moves the folder root files are served from, so `fix` cannot name it.
# "routes": the paths whose code writes a root file at build or run time; {name} is the file's name, "robots" or "llms".
SITE_CODE = {
    "nextjs": {"also_static": ("app", "src/app"),
               "routes": (r"(?:src/)?app/(?:.*/)?{name}" + _CODE, r"(?:src/)?(?:app|pages)/(?:.*/)?{name}\.txt(?:" + _CODE + "|/.*)",
                          r"(?:src/)?pages/api/{name}(?:\.txt)?" + _CODE)},
    "astro": {"moved": (r"astro\.config" + _CODE, r"\bpublicDir\b"), "routes": (r"src/pages/{name}\.txt" + _CODE,)},
    "nuxt": {"moved": (r"nuxt\.config" + _CODE, r"""\bpublic\s*:\s*["'`]"""),
             "routes": (r"(?:.*/)?server/(?:routes|middleware)/{name}(?:\.txt)?(?:\.get)?" + _CODE,)},
    "sveltekit": {"moved": (r"svelte\.config" + _CODE, r"\bassets\s*:"),
                  "routes": (r"src/routes/(?:.*/)?{name}\.txt/\+server" + _CODE,)},
    "gatsby": {"routes": (r"src/pages/{name}\.txt" + _CODE,)},
    "docusaurus": {"moved": (r"docusaurus\.config" + _CODE, r"\bstaticDirectories\b"), "routes": (r"src/pages/{name}\.txt" + _CODE,)},
    "hugo": {"heads": r"layouts/.*\.html", "head": r"layouts/(?:_default/)?baseof\.html|layouts/_?partials/head\.html",
             "moved": (r"(?:hugo|config)\.(?:toml|yaml|json)|config/.*\.(?:toml|yaml|json)", r"(?i)\bstaticDir\b|\bmounts\b"),
             # https://gohugo.io/templates/robots/: with enableRobotsTXT, Hugo writes robots.txt from a template
             "robots_setting": (r"(?:hugo|config)\.(?:toml|yaml|json)|config/.*\.(?:toml|yaml|json)",
                                r"""(?i)\benableRobotsTXT\b["']?\s*[:=]\s*true""")},
    "jekyll": {"heads": r"(?:_layouts|_includes)/.*\.html|index\.html", "head": r"_includes/head\.html|_layouts/default\.html",
               "moved": (r"_config\.yml", r"(?m)^(?:source|destination_root)\s*:"), "routes": ()},
    "eleventy": {"heads": r"(?:src/)?(?:_includes|_layouts)/.*\.(?:html|njk|liquid)|(?:src/)?index\.(?:html|njk|liquid)",
                 "head": r"(?:src/)?(?:_includes|_layouts)/(?:.*/)?(?:base|default|layout|main|head)[^/]*\.(?:html|njk|liquid)",
                 "routes": (r"(?!public/)(?:.*/)?{name}(?:\.txt)?\.(?:njk|liquid|md|html|hbs|ejs|pug|webc|11ty\.(?:js|cjs|mjs))",),
                 # https://www.11ty.dev/docs/copy/: public/ reaches the site root only when the config maps it there
                 "copies": (r"\.?eleventy(?:\.config)?\.(?:js|cjs|mjs|ts)",
                            r"""addPassthroughCopy\(\s*\{[^}]*["']?(?:\./)?public/?["']?\s*:\s*(?:"(?:/|\./?)?"|'(?:/|\./?)?')""")},
    "vite": {"heads": r"index\.html", "head": r"index\.html", "moved": (r"vite\.config" + _CODE, r"\bpublicDir\b|\broot\s*:")},
    "static": {"heads": r"index\.html", "head": r"index\.html"},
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
