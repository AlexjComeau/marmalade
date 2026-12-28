"""`marmalade fix`: put the fix kit's drafts into the site's own code, on a new git branch, for a person to review.

`audit --kit` writes drafts into a folder. This reads the repository, works out where each draft belongs for the framework,
and writes the ones it can place without guessing. The rest is listed for the person, with what to change. It never commits,
pushes or runs a build. Every path is built from fixed names inside the repository, never from the site's content, and a
symlink, a folder that leads out of the repository or a file git ignores is left alone. When it is not sure, it does not
write. One run writes everything it planned or nothing, and keeps a record that `--undo` works from.
"""
import difflib
import hashlib
import json
import os
import re
import shlex
import shutil
import subprocess
import tempfile
import tomllib
from pathlib import Path

from . import fixkit, identity, indexnow, kit, ready, research, robots, robotstxt

BRANCH = "marmalade/ai-readiness"
START, END = "<!-- marmalade:identity start -->", "<!-- marmalade:identity end -->"
GATE = ".github/workflows/marmalade-gate.yml"
RECORD = "marmalade-fix.json"       # in the git folder; outside git, beside the files with a dot before it
LIMIT = 1_000_000           # bytes of a repository file read for its settings or edited; a larger one is left for the person
MOST_FILES = 100_000
# folders that hold other people's code or what a build wrote
SKIP = {".git", "node_modules", "vendor", "dist", "build", "out", "_site", ".next", ".nuxt", ".output", ".astro", ".svelte-kit",
        ".docusaurus", ".cache", ".venv", "venv"}
_TEMPLATE = re.compile(r"\.(?:njk|liquid|md|html|11ty\.(?:js|cjs|mjs))$")
_NODE_SERVERS = ("express", "fastify", "koa", "@nestjs/core", "@hapi/hapi", "hono")
# files that can answer for an address before, or instead of, a static file
_HOSTING = ("netlify.toml", "vercel.json", "firebase.json", "_redirects", "public/_redirects", "static/_redirects")
_ANSWERS = re.compile(r"(?:.*/)?(?:middleware|proxy|server|hooks\.server|_worker|gatsby-node)\.(?:ts|js|mjs|cjs)"
                      r"|(?:netlify/(?:edge-)?functions|functions|api)/.*\.(?:ts|js|mjs|cjs|py)")


class FixError(Exception):
    """Why the command could not run, as a sentence to show."""


# --- files ---------------------------------------------------------------------------------------------------------

def _read(path):
    """The text of a plain file in UTF-8, its line endings kept, or None: a symlink, a huge or unreadable file."""
    try:
        if path.is_symlink() or not path.is_file() or path.stat().st_size > LIMIT:
            return None
        return path.read_bytes().decode("utf-8")
    except (OSError, UnicodeError):
        return None


def _bytes(path):
    """What a plain file holds, whatever its size, or None."""
    try:
        return None if path.is_symlink() or not path.is_file() else path.read_bytes()
    except OSError:
        return None


def _norm(data):
    """With one kind of line end, so a checkout that turns them into CRLF holds the same file."""
    return data.replace(b"\r\n", b"\n")


def _digest(data):
    return hashlib.sha256(_norm(data)).hexdigest()


def _walk(repo, framework, keep=()):
    """Every file of the site's own code, as paths relative to the repository with "/" between folders."""
    skip = (SKIP | ({"public"} if framework in ("hugo", "gatsby") else set())) - set(keep)
    out = []
    for folder, dirs, files in os.walk(repo, followlinks=False):
        dirs[:] = sorted(d for d in dirs if d not in skip)
        rel = Path(folder).relative_to(repo)
        out += [(rel / f).as_posix() for f in sorted(files)]
        if len(out) > MOST_FILES:
            raise FixError(f"{repo} holds more than {MOST_FILES:,} files. Point --repo at the folder of the site itself.")
    return out


def unsafe(base, path):
    """Why `path` must not be written, or None. It has to sit inside `base` with no symlink, nested repository or
    odd file on the way."""
    try:
        parts = path.relative_to(base).parts
    except ValueError:
        return "it is outside the repository"
    if not parts or ".." in parts or any(p.lower() == ".git" for p in parts):
        return "it is outside the repository's own files"
    here = base
    for i, part in enumerate(parts):
        here = here / part
        if here.is_symlink():
            return f"{here.relative_to(base).as_posix()} is a symlink"
        if i < len(parts) - 1:
            if here.exists() and not here.is_dir():
                return f"{here.relative_to(base).as_posix()} is a file where a folder is needed"
            if (here / ".git").exists():
                return f"{here.relative_to(base).as_posix()}/ is another git repository"
    if path.exists() and not path.is_file():
        return "there is something other than a file at that path"
    if not path.resolve().is_relative_to(base.resolve()):
        return "it leads outside the repository"
    return None


# --- git -----------------------------------------------------------------------------------------------------------

_REDIRECTS = ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR", "GIT_NAMESPACE", "GIT_OBJECT_DIRECTORY",
              "GIT_ALTERNATE_OBJECT_DIRECTORIES", "GIT_CONFIG", "GIT_EXTERNAL_DIFF")


def _git(folder, *args, data=None):
    """Run git with an argument list -> the finished process with bytes, or None when git cannot be run. Hooks, the
    fsmonitor program, submodules, fetching and the index refresh are off, so nothing the repository names is started."""
    env = {k: v for k, v in os.environ.items() if k not in _REDIRECTS}
    env |= {"LC_ALL": "C", "GIT_NO_LAZY_FETCH": "1", "GIT_TERMINAL_PROMPT": "0"}
    with tempfile.TemporaryDirectory(prefix="marmalade-no-hooks-") as empty:
        command = ["git", "--no-optional-locks", "-c", f"core.hooksPath={empty}", "-c", "core.fsmonitor=false",
                   "-c", "submodule.recurse=false", "-c", "protocol.allow=never", *args]
        try:
            return subprocess.run(command, cwd=folder, env=env, input=data, capture_output=True, timeout=120)
        except (OSError, subprocess.SubprocessError):
            return None


def _ok(done):
    return done is not None and done.returncode == 0


def _out(done):
    return done.stdout.decode("utf-8", "replace").rstrip("\r\n") if _ok(done) else ""


def _said(done):
    return done.stderr.decode("utf-8", "replace").strip() if done is not None else "git did not run"


def _say_git(folder, command):
    return f"`git -C {shlex.quote(str(folder))} {command}`"


def _repository(repo):
    """-> (the top of the work tree git tracks `repo` in, or None; the top of a repository it sits in untracked, or None)."""
    if shutil.which("git") is None:
        return None, None
    if _out(_git(repo, "rev-parse", "--is-bare-repository")) == "true":
        raise FixError(f"{repo} is a bare repository ({_say_git(repo, 'rev-parse --is-bare-repository')} says so), with no files "
                       "to change. Clone it and run this in the clone.")
    if _out(_git(repo, "rev-parse", "--is-inside-git-dir")) == "true":
        raise FixError(f"{repo} is inside a git folder. Point --repo at the folder of the site's code.")
    done = _git(repo, "rev-parse", "--show-toplevel")
    if not _ok(done):
        if done is not None and b"not a git repository" not in done.stderr:
            raise FixError(f"Nothing was written. git could not read the repository here: {_said(done)}")
        return None, None
    top = Path(_out(done)).resolve()
    if not repo.is_relative_to(top):
        return None, None
    if top != repo and not _out(_git(repo, "ls-files", "-z", "--", ".")):
        return None, top        # a folder git does not track, inside some other repository (a home folder kept in git, say)
    return top, None


def _busy(top):
    """What is half done in the repository, as sentences; a run or an undo waits for the person to finish it."""
    out = []
    for name, what in (("MERGE_HEAD", "A merge"), ("rebase-merge", "A rebase"), ("rebase-apply", "A rebase"),
                       ("CHERRY_PICK_HEAD", "A cherry-pick"), ("REVERT_HEAD", "A revert"), ("sequencer", "A cherry-pick or revert"),
                       ("BISECT_LOG", "A bisect")):
        where = _out(_git(top, "rev-parse", "--git-path", name))
        if where and (top / where).exists():
            out.append(f"{what} is in progress here ({_say_git(top, 'status')} shows it). Finish or abort it, then run this again.")
    head = _git(top, "symbolic-ref", "-q", "HEAD")
    if not out and head is not None and head.returncode == 1:
        out.append(f"HEAD is detached here ({_say_git(top, 'status')} shows it). Check out a branch, then run this again.")
    return out


def _filters(top):
    """The programs git would start to read this repository's files -> (names set in the repository's own config, names set
    in the person's config). Only a filter some tracked file uses counts; hook settings of the repository count too."""
    listed = _out(_git(top, "config", "--list", "--show-scope", "-z")).split("\0")
    configured, hooks = {}, []
    for scope, entry in zip(listed[::2], listed[1::2], strict=False):
        key, _, value = entry.partition("\n")
        match = re.fullmatch(r"filter\.(.+)\.(?:clean|smudge|process)", key)
        mine = scope in ("local", "worktree")
        if match and value:
            configured[match[1]] = configured.get(match[1], False) or mine
        if mine and value and re.fullmatch(r"hook\..+\.command", key):
            hooks.append(key)
    if not configured:
        return hooks, []
    tracked = _git(top, "ls-files", "-z")
    attrs = _out(_git(top, "check-attr", "-z", "--stdin", "filter", data=tracked.stdout if _ok(tracked) else b"")).split("\0")
    used = set(attrs[2::3]) & set(configured)
    return hooks + sorted(f"filter.{n}" for n in used if configured[n]), sorted(f"filter.{n}" for n in used if not configured[n])


def _check_name(folder, branch):
    """Stop when git would not take `branch` as it is written."""
    plain = bool(branch) and not branch.startswith(("-", "refs/"))
    done = _git(folder, "check-ref-format", "--branch", branch) if plain else None
    if not plain or (done is not None and (done.returncode or _out(done) != branch)):
        raise FixError(f"{branch!r} is not a branch name git accepts. Pass another with --branch.")


def _sha(top, ref):
    return _out(_git(top, "rev-parse", "--verify", "-q", "--end-of-options", f"{ref}^{{commit}}"))


def _blocker(top, outer, repo, branch, dry_run):
    """-> (why a new branch cannot be made here, or None; what a dry run could not look at, or None)."""
    if shutil.which("git") is None:
        return "git is not installed. Pass --no-branch to write into the folder as it is.", None
    if outer is not None:
        return (f"The repository at {outer} does not track {repo}, so a branch there would not hold these changes. Add the folder to "
                "it, or pass --no-branch to write into the folder as it is."), None
    if top is None:
        return f"{repo} is not a git work tree. Run `git init` and commit, or pass --no-branch to write into the folder as it is.", None
    if not _sha(top, "HEAD"):
        return "The repository has no commit yet. Commit once, or pass --no-branch.", None
    if _sha(top, f"refs/heads/{branch}") or _out(_git(top, "for-each-ref", "--format=%(refname)", "--", f"refs/tags/{branch}",
                                                      f"refs/remotes/*/{branch}")):
        return f"A branch or tag called {branch} already exists. Pick another with --branch, for example --branch {branch}-2.", None
    ours, theirs = _filters(top)
    if ours:
        return (f"This repository's own git config names a program ({', '.join(ours)}) that git would run here, so fix does not run "
                f"git status. {_say_git(top, 'config --local --list')} shows it. Remove it, or pass --no-branch."), None
    if theirs and dry_run:
        return None, (f"The real run will check whether anything is uncommitted: your git config has {', '.join(theirs)}, and a dry run "
                      "starts no program.")
    status = _git(top, "status", "--porcelain", "--untracked-files=all", "--ignore-submodules=all")
    if not _ok(status):
        return "git status failed here, so it cannot be told whether anything is uncommitted.", None
    if status.stdout.strip():
        return "There are uncommitted changes. Commit or stash them first, or pass --no-branch to write beside them.", None
    return None, None


# --- how the site is built -------------------------------------------------------------------------------------------

def _no_line_comments(text):
    """A settings file without the lines that are only a comment. Block comments stay: cutting them by pattern can cut a
    setting that sits between two globs, and keeping them only ever leaves more to the person."""
    return re.sub(r"(?m)^\s*(?://|#).*$", "", text or "")


def _no_comments(text):
    """Code without its comments, for the one setting that must be there for a file to be written."""
    return re.sub(r""""(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*'|`(?:\\.|[^`\\])*`|//[^\n]*|/\*[\s\S]*?(?:\*/|\Z)""",
                  lambda m: " " if m[0].startswith("/") else m[0], text)


def _configs(repo, files, framework):
    """The settings files, with the files they import by a relative path -> ([(path, text)], why one could not be read)."""
    pattern = kit.SITE_CODE.get(framework, {}).get("configs")
    queue = [f for f in files if pattern and re.fullmatch(pattern, f)]
    out, seen, problem = [], set(), None
    while queue:
        rel = queue.pop(0)
        if rel in seen or len(seen) >= 50:
            continue
        seen.add(rel)
        path = repo.joinpath(*rel.split("/"))
        text = _read(path)
        if text is None:
            problem = f"{rel} could not be read, so its settings are not known"
            continue
        out.append((rel, _no_line_comments(text)))
        for spec in re.findall(r"""(?:\bfrom\s*|\brequire\(\s*|\bimport\(\s*|\bimport\s+)["'](\.{1,2}/[^"'\n]*)["']""", out[-1][1]):
            target = os.path.normpath(os.path.join(os.path.dirname(path), spec))
            stems = [target, re.sub(r"\.[mc]?js$", "", target)]
            tries = [s + e for s in stems for e in ("", ".js", ".ts", ".mjs", ".cjs", ".json", ".tsx", ".jsx", "/index.js", "/index.ts")]
            found = next((Path(t) for t in tries if os.path.isfile(t) and Path(t).is_relative_to(repo)), None)
            if found is None:
                problem = f"{rel} imports {spec}, which could not be read, so its settings are not known"
            else:
                queue.append(found.relative_to(repo).as_posix())
    return out, problem


def _first(configs, pattern):
    return next((rel for rel, text in configs if re.search(pattern, text)), None) if pattern else None


def _scripts(repo, files):
    """The commands the repository builds and deploys with -> [(the file, the line or script)]."""
    out = []
    try:
        listed = json.loads(_read(repo / "package.json") or "{}").get("scripts", {})
        out += [("package.json", str(v)) for v in listed.values()]
    except (ValueError, AttributeError, RecursionError):
        pass
    for rel in files:
        if rel in ("Makefile", "netlify.toml", "vercel.json") or re.fullmatch(r"\.github/workflows/[^/]+\.ya?ml", rel):
            out += [(rel, line) for line in (_read(repo.joinpath(*rel.split("/"))) or "").splitlines()]
    return out


def _server_app(repo, framework):
    """What says this is an app a server runs, so its files are not what the site's addresses serve, or None."""
    for name in ("manage.py", "config.ru", "artisan", "composer.json", "config/routes.rb", "bin/rails", "wsgi.py", "asgi.py", "main.go"):
        if (repo / name).is_file():
            return name
    if re.search(r"\b(?:Flask|FastAPI|Django|Starlette)\b", _read(repo / "app.py") or ""):
        return "app.py"
    for name in ("requirements.txt", "pyproject.toml", "Pipfile"):
        if re.search(r"""(?im)^\s*["']?(?:django|flask|fastapi|starlette)\b""", _read(repo / name) or ""):
            return name
    if re.search(r"""(?im)^\s*gem\s+['"](?:rails|sinatra)['"]""", _read(repo / "Gemfile") or ""):
        return "Gemfile"
    if framework in (None, "static", "vite"):
        for package in _NODE_SERVERS:
            if package in kit._dependencies(repo):
                return f"package.json lists {package}"
    return None


def _publish(repo, top, files):
    """The folder of a plain HTML repository that the host publishes -> (".", None), ("site", None) or (None, why)."""
    above = [p for p in repo.parents if top is not None and p.is_relative_to(top)]
    for folder in above:
        for name in ("netlify.toml", "firebase.json", "vercel.json", "wrangler.toml"):
            if (folder / name).exists():
                return None, f"{os.path.relpath(folder / name, repo)} may say which folder is published"
    for name in ("wrangler.toml", "wrangler.json", "wrangler.jsonc"):
        if (repo / name).exists():
            return None, f"{name} may say which folder is published"
    named = {}
    for name in ("netlify.toml", "firebase.json", "vercel.json"):
        if not (repo / name).exists():
            continue
        try:
            text = _read(repo / name)
            data = tomllib.loads(text) if name.endswith(".toml") else json.loads(text)
            if name == "netlify.toml":
                build = data.get("build", {})
                if build.get("base") or build.get("command") or any(isinstance(c, dict) and ("publish" in c or "base" in c)
                                                                     for c in data.get("context", {}).values()):
                    return None, f"{name} builds the site or changes the folder by context"
                value = build.get("publish")
            elif name == "firebase.json":
                hosting = data.get("hosting")
                if hosting is not None and not (isinstance(hosting, dict) and "public" in hosting):
                    return None, f"{name} has a hosting setting without one public folder"
                value = hosting["public"] if hosting else None
            else:
                if data.get("buildCommand") or data.get("routes"):
                    return None, f"{name} builds the site or routes its addresses"
                value = data.get("outputDirectory")
                if value is None and (repo / "public").is_dir():
                    return None, "vercel.json is there with a public/ folder, which Vercel publishes instead of the top folder"
        except (ValueError, TypeError, AttributeError, RecursionError):
            return None, f"{name} could not be read"
        if value is not None:
            if not isinstance(value, str) or value.startswith(("/", "\\")) or ".." in value.replace("\\", "/").split("/"):
                return None, f"{name} names a folder this cannot follow"
            named[name] = "/".join(p for p in value.replace("\\", "/").split("/") if p not in ("", ".")) or "."
    if len(set(named.values())) > 1:
        return None, f"{' and '.join(named)} name different folders"
    for rel, line in _scripts(repo, files):
        if re.search(r"\bgh-pages\s+(?:-d|--dist)\s+(?!\.(?:\s|$))", line):
            return None, f"{rel} publishes another folder with gh-pages"
        if rel.startswith(".github/"):
            text = _read(repo.joinpath(*rel.split("/"))) or ""
            if re.search(r"upload-pages-artifact|actions-gh-pages|github-pages-deploy-action", text) and re.match(
                    r"""\s*(?:path|publish_dir|folder)\s*:(?!\s*["']?\.?/?["']?\s*(?:#|$))""", line):
                return None, f"{rel} publishes a folder other than the top one"
    if not named:
        for other in ("public", "docs", "site", "www", "dist", "build", "out", "_site", "src"):
            if (repo / other / "index.html").is_file():
                return None, f"{other}/ also holds an index.html, so it is not clear which folder is published"
        return ".", None
    source, folder = next(iter(named.items()))
    if folder != "." and (unsafe(repo, repo.joinpath(*folder.split("/"), "index.html")) or
                          not repo.joinpath(*folder.split("/"), "index.html").is_file()):
        return None, f"{source} publishes {folder}/, which holds no index.html here"
    return folder, None


def recognise(repo, publish=".", named=False):
    """How the site in `repo` is built -> kit.detect's answer, or stop when the folder does not say. With `named` the
    person said where root files go, so a folder that says nothing is not a reason to stop: the framework is then None."""
    found = kit.detect(repo=repo)
    framework = found["framework"] if found["framework"] != "static" else None
    server = _server_app(repo, framework)
    if server and not named:
        raise FixError(f"{repo} looks like a server-side app ({server}), so which folder is served at the site root cannot be told "
                       "from its files. Nothing was written. Point --repo at the folder of the site itself, or pass --root DIR with "
                       "the folder your server serves at the root.")
    if framework:
        return found
    others = ("mkdocs.yml", "config.toml", "pelicanconf.py", "conf.py", "Gemfile", "_config.yml", "book.toml")
    package = _read(repo / "package.json")
    built = False
    if (repo / "package.json").exists():
        try:
            data = json.loads(package or "")
            built = bool(data.get("dependencies") or data.get("devDependencies") or (data.get("scripts") or {}).get("build"))
        except (ValueError, AttributeError, RecursionError):
            built = True
    page = any(repo.joinpath(*f.split("/"), "index.html").is_file() for f in (".", publish or "."))
    if page and not built and not server and not any((repo / name).exists() for name in others):
        return {"framework": "static", "evidence": "the folder has index.html and no build setup"}
    if named:
        return {"framework": None, "evidence": "you named the folder with --root; the framework could not be told"}
    raise FixError(f"Could not tell how this site is built from {repo}. Point --repo at the folder of the site's own code, or run "
                   "`marmalade audit SITE --kit DIR`, which writes the same fixes into a folder.")


def _nuxt_major(repo):
    """The installed major version of Nuxt, or the one package.json pins it to, or None."""
    try:
        return int(json.loads(_read(repo / "node_modules" / "nuxt" / "package.json"))["version"].split(".")[0])
    except (TypeError, ValueError, KeyError, AttributeError):
        pass
    try:
        data = json.loads(_read(repo / "package.json"))
        spec = {**data.get("devDependencies", {}), **data.get("dependencies", {})}["nuxt"]
    except (TypeError, ValueError, KeyError, AttributeError):
        return None
    match = re.fullmatch(r"\s*[\^~=]?\s*v?(\d+)(?:\.(?:\d+|x|\*))*(?:-[\w.]+)?\s*", str(spec))
    return int(match[1]) if match else None


def _root_folder(repo, files, framework, configs, problem, site):
    """-> (the folder root files are served from, None) or (None, why it cannot be named)."""
    facts, static = kit.SITE_CODE.get(framework, {}), kit.FRAMEWORKS[framework]["static_dir"]
    if framework == "nuxt":
        major = _nuxt_major(repo)
        if major not in (2, 3, 4):
            return None, "the Nuxt version cannot be told from the repository, and version 2 serves static/ while 3 and 4 serve public/"
        static = "static" if major == 2 else "public"
    if problem:
        return None, problem
    rel = _first(configs, facts.get("moved"))
    if rel:
        return None, f"{rel} changes which folder is served at the site root"
    rel = None if "/" in site.strip("/") else _first(configs, facts.get("base"))
    if rel:
        return None, f"{rel} serves the site under a path, so these files would not be at the root of the host"
    for name, line in _scripts(repo, files) if "flags" in facts else ():
        if re.search(facts["flags"], line):
            return None, f"{name} passes an option to the build that can change which folder is served"
    server = next((p for p in _NODE_SERVERS if p in kit._dependencies(repo)), None)
    if server:
        return None, f"package.json lists {server}, so a server of your own may answer these addresses"
    if "copies" in facts:
        own = [r for r, _ in configs if re.fullmatch(facts["configs"], r)]
        if len(own) > 1:
            return None, f"there is more than one Eleventy config ({', '.join(own)}), so which one the build reads cannot be told"
        if not any(re.search(facts["copies"], _no_comments(text)) for _, text in configs):
            return None, f"no Eleventy config was found that copies {static}/ to the site root"
    return repo.joinpath(*[p for p in static.split("/") if p != "."]), None


def _named_root(repo, root):
    """The folder --root names, which must be a plain folder inside the repository."""
    path = Path(os.path.normpath(repo / root))
    if not root or (path != repo and (unsafe(repo, path / "x") or not path.is_dir())):
        raise FixError(f"--root {root!r} is not a plain folder inside {repo}. Name the folder your site serves at its root.")
    return path


def _generator(repo, files, framework, name, configs):
    """Why the site's code writes `name`.txt itself ("robots", "llms"), as a phrase, or None."""
    facts = kit.SITE_CODE.get(framework, {})
    stem = "llms(?:-full)?" if name == "llms" else name
    for pattern in facts.get("routes", ()):
        for rel in files:
            if re.fullmatch(pattern.replace("{name}", stem), rel):
                return f"{rel} writes it"
    if name == "robots" and "robots_setting" in facts:
        rel = _first(configs, facts["robots_setting"])
        if rel:
            return f"{rel} sets enableRobotsTXT, so the build writes it from a template"
    listed = kit._dependencies(repo)
    for package in sorted(listed):
        if name in package.lower() or package == "@nuxtjs/seo":      # @nuxtjs/seo installs the robots module and nuxt-ai-ready
            return f"package.json lists {package}, which may write it"
    if name == "robots" and "next-sitemap" in listed:
        for rel in files:
            if rel.startswith("next-sitemap.config.") and re.search(r"generateRobotsTxt\b(?!\s*:\s*false)",
                                                                     _no_line_comments(_read(repo / rel))):
                return f"{rel} has next-sitemap write it"
    if re.search(rf"(?im)^\s*gem\s+['\"][^'\"]*{name}", _read(repo / "Gemfile") or ""):
        return "the Gemfile lists a plugin that may write it"
    try:
        scripts = json.loads(_read(repo / "package.json") or "{}").get("scripts", {})
        if any(name in str(v) for v in scripts.values()):
            return f"package.json has a script that mentions {name}, which may write it"
    except (ValueError, AttributeError, RecursionError):
        pass
    for rel, text in configs:
        if re.search(rf"\b{stem}\.txt\b", text):
            return f"{rel} mentions {name}.txt"
    for rel in files:
        if (rel in _HOSTING or _ANSWERS.fullmatch(rel)) and re.search(rf"\b{stem}\.txt\b",
                                                                       _no_line_comments(_read(repo.joinpath(*rel.split("/"))))):
            return f"{rel} mentions {name}.txt, so it may answer for that address"
        if framework in ("jekyll", "eleventy") and _TEMPLATE.search(rel):
            text = _read(repo / rel) or ""
            if text.startswith("---") and re.search(rf"(?m)^permalink\s*:\s*[\"']?/?{stem}\.txt", text[:3000]):
                return f"{rel} writes it"
    return None


# --- the checks on what is written ---------------------------------------------------------------------------------

def robots_problem(before, after):
    """Why the new robots.txt is not safe to write, or None: every bot that answers questions may read "/", and a path
    that was closed to every crawler stays closed to them."""
    everyone = [r for g in robots.groups(before) if robots._for_everyone(g) for r in g["rules"]]
    if robots._closed(everyone):
        return "the file closes the site to every crawler, which is usually deliberate (a staging or private site)"
    shut = [b for b in robots.blocked(after) if b in robots.ANSWER_BOTS]
    if shut:
        return f"the draft still keeps {', '.join(shut)} out"
    old, new = robotstxt.parse(before), robotstxt.parse(after)
    for field, value in everyone:
        if field != "disallow" or not value or robots._covers_root(value):
            continue
        url = "https://site.example/" + value.replace("*", "x").removesuffix("$").lstrip("/")
        if not old.allowed("SomeOtherBot", url) and any(new.allowed(b, url) for b in robots.ANSWER_BOTS):
            return f"the draft would open {value}, which is closed to every crawler"
    return None


def safe_json_ld(snippet):
    """The drafted JSON-LD, its strings escaped so no template language or page parser can read anything in them. The
    values come from the live site, and a layout file is code: `{{`, `{%`, `</script>` and `%VAR%` must stay text."""
    data = json.loads(snippet[snippet.index(">") + 1:snippet.rindex("</script>")])
    body = json.dumps(data, indent=2, ensure_ascii=False)
    return re.sub(r'"(?:\\.|[^"\\])*"', lambda m: re.sub(r"[{}<>%&\u2028\u2029]", lambda c: f"\\u{ord(c[0]):04x}", m[0]), body)


_OPENS = re.compile(r"(?i)(?P<gocomment>\{\{-?\s*/\*)|(?P<block>\{%-?\s*(?:comment|raw)\s*-?%\})|(?P<jinja>\{#)|(?P<braces>\{\{)"
                    r"|(?P<tag>\{%)|(?P<comment><!--)|(?P<head></head\s*>)|<(?P<element>script|style|textarea|title|template)\b"
                    r"|(?P<open></?[a-z])")
_CLOSES = {"gocomment": re.compile(r"\*/\s*-?\}\}"), "block": re.compile(r"(?i)\{%-?\s*end(?:comment|raw)\s*-?%\}"),
           "jinja": re.compile(r"#\}"), "braces": re.compile(r"\}\}"), "tag": re.compile(r"%\}"), "comment": re.compile("-->")}
_TAG_REST = re.compile(r"""(?:[^>"']|"[^"]*"|'[^']*')*>""")


def _head_ends(text):
    """Where each </head> that a page parser would see begins: not one in a comment, a script, a template tag or an
    attribute's value. It reads the text once, and stops at anything left open."""
    out, at = [], 0
    while True:
        m = _OPENS.search(text, at)
        if not m:
            return out
        kind, at = m.lastgroup, m.end()
        if kind == "head":
            out.append(m.start())
            continue
        if kind in ("open", "element"):
            end = _TAG_REST.match(text, at)
            if end and kind == "element":
                end = re.compile(rf"(?i)</{m['element']}\s*>").search(text, end.end())
        else:
            end = _CLOSES[kind].search(text, at)
        if not end:
            return out
        at = end.end()


def with_identity(text, body):
    """The head file with the JSON-LD between the markers -> (new text, None) or (None, why). A block that is already
    there belongs to the person and is never replaced."""
    if START in text or END in text:
        return None, "it already has marmalade's markers"
    found = _head_ends(text)
    if len(found) != 1:
        return None, "it does not hold exactly one </head>"
    nl = "\r\n" if "\r\n" in text else "\n"
    line = text.rfind("\n", 0, found[0]) + 1
    before = text[line:found[0]]
    at = line if not before.strip() else found[0]
    indent = before + "  " if not before.strip() else ""
    added = nl.join(indent + x for x in [START, '<script type="application/ld+json">', *body.split("\n"), "</script>", END])
    if at and text[at - 1] != "\n":
        added = nl + added
    return text[:at] + added + nl + text[at:], None


def _json_ld_of(text):
    """The JSON between the markers parses."""
    try:
        block = text[text.index(START):text.index(END)]
        json.loads(block[block.index(">", block.index("<script")) + 1:block.rindex("</script>")])
    except ValueError:
        return False
    return True


def _is_text(text):
    return len(text.strip()) > 20 and not text.lstrip().startswith("<") and "\x00" not in text


def _identity_passes(site, home, snippet):
    """The checks the home page would pass with the block in its head, by the same reading the audit does."""
    before, mark, rest = home.partition(START)
    page = before + rest.partition(END)[2] if mark else home
    at = next(iter(_head_ends(page)), 0)
    page = page[:at] + snippet + page[at:]
    base = f"https://{site.strip('/')}/"
    who = identity.read(site, get=lambda url, **_: (200, page) if url == base else (404, ""), lookups=False)
    by = {c["key"]: c["ok"] for c in who["checks"]}
    pairs = (("schema", "structured_data"), ("identity", "structured_data"), ("profiles", "profiles"), ("description", "description"))
    return {check for check, key in pairs if by.get(key)} | {"schema"}


# --- planning ------------------------------------------------------------------------------------------------------

class _Plan:
    """What will be written, what is already there and what is left for the person. Nothing is written while planning."""

    def __init__(self, repo, top, outer, runs, base):
        self.repo, self.top, self.outer = repo, top, outer
        self.base = top or repo
        self.writes, self.already, self.left, self.notes, self.passes = [], [], [], [], set()
        # what earlier runs wrote, so a second run can count a file that still holds it
        self.earlier = {os.path.normpath(base / f["path"]): (f["after"], f.get("passes", [])) for run_ in runs for f in run_["files"]}

    def rel(self, path):
        return Path(os.path.relpath(path, self.repo)).as_posix()

    def leave(self, what, why, how):
        self.left.append({"what": what, "why": why, "how": how})

    def done(self, path, why, passes=()):
        self.already.append({"path": self.rel(path), "why": why})
        self.passes |= set(passes)

    def recorded(self, path):
        """The checks an earlier run counted for this file, when it still holds what that run wrote."""
        after, passes = self.earlier.get(os.path.normpath(path), (None, []))
        data = _bytes(path)
        return passes if data is not None and _digest(data) == after else []

    def refuse(self, path, base):
        """Why this path cannot take a file, or None."""
        why = unsafe(base, path)
        if why is None and self.top is not None:
            done = _git(self.top, "check-ignore", "-q", "--", str(path))
            if _ok(done):
                why = "git ignores it, so it is probably written by the build"
            elif done is None or done.returncode != 1:
                why = f"git could not say whether it is ignored: {_said(done)}"
        return why

    def hidden(self, path):
        """Whether git was told not to look at edits of this file."""
        if self.top is None:
            return False
        flags = _out(_git(self.top, "--literal-pathspecs", "ls-files", "-v", "-z", "--", str(path))).split("\0")
        return any(f[:1] == "S" or f[:1].islower() for f in flags)

    def write(self, path, text, fixes, check, passes=(), how="", base=None, before=None):
        """Plan one file. `check` reads the text that will be on disk and says whether it does its job. `before` is the
        text an existing file is being changed from; without it an existing file is never changed."""
        base = base or self.repo
        name = self.rel(path)
        why = self.refuse(path, base)
        if why is None and os.path.lexists(path):
            now = _bytes(path)
            if now is None:
                why = "it could not be read"
            elif _norm(now) == _norm(text.encode("utf-8")):
                self.done(path, "already holds this change", passes if check(text) else ())
                return
            elif before is None:
                why = "it is there and differs from the draft, so it was left as you have it"
            elif now != before.encode("utf-8"):
                why = "it changed while this ran"
            elif self.hidden(path):
                why = "git is told not to look at it (assume-unchanged or skip-worktree), so it may hold edits of yours"
        if why is None and not check(text):
            why = "the draft did not pass its own check"
        if why is not None:
            self.leave(name, why, how or fixes)
            return
        self.writes.append({"path": path, "base": base, "name": name, "old": before if os.path.lexists(path) else None,
                            "text": text, "fixes": fixes, "passes": set(passes)})


def _plan_robots(plan, files, framework, root, unsure, configs, res, training, site, get, named):
    failed = fixkit._failed(res, "robots", "sitemap_named")
    if not (failed or training != "keep"):
        return
    host, _, section = site.partition("/")
    status, current = get(f"https://{host}/robots.txt")
    current = current if status == 200 and not current.lstrip().startswith("<") else ""
    # only the address the audit found: a guessed one could point to nothing
    found = (getattr(res, "found", None) or {}).get("sitemap") if res.get("sitemap", (None, ""))[0] else None
    sitemap = found if found and re.fullmatch(r"https?://[^\s\x00-\x1f]+", found) else None

    def person(why, text, where="the file that writes robots.txt"):
        new, changes = robots.draft(text, training=training, sitemap=sitemap)
        if changes:
            plan.leave("robots.txt", why, f"Change {where}. {' '.join(changes)} The file it should produce:\n{new.rstrip()}")

    if section:
        return person(f"it only counts at https://{host}/robots.txt, the root of the host, which the code for /{section} may not publish",
                      current, f"what serves https://{host}/robots.txt")
    generated = _generator(plan.repo, files, framework, "robots", configs)
    if generated:
        return person(generated, current)
    if root is None:
        return person(unsure, current, "the robots.txt your site serves")
    facts = kit.SITE_CODE.get(framework, {})
    places = [root / "robots.txt", *(plan.repo.joinpath(*d.split("/"), "robots.txt") for d in facts.get("also_static", ()))]
    there = list(dict.fromkeys(p for p in places if os.path.lexists(p)))
    others = [] if named else [f for f in files if f.rsplit("/", 1)[-1] == "robots.txt" and plan.repo.joinpath(*f.split("/")) not in places
                               and not re.match(r"(?:themes|layouts|tests?|fixtures|examples?)/", f)]
    if len(there) > 1 or others:
        both = [plan.rel(p) for p in there] + others
        return person(f"the repository has a robots.txt at {' and '.join(both)}, so it is not clear which one is served", current,
                      "the one your site serves")
    path = there[0] if there else places[0]
    before = None
    if there:
        why = plan.refuse(path, plan.repo)
        before = None if why else _read(path)
        if before is None:
            return person(why or "it could not be read as UTF-8 text, or it is very large", current, plan.rel(path))
        if before.removeprefix("\ufeff").startswith("---"):
            return person(f"{plan.rel(path)} starts with front matter, so the build makes the file from it", current, plan.rel(path))
        source = before
    else:
        if status not in (200, 404, 410):
            plan.leave("robots.txt", f"https://{host}/robots.txt answered {status or 'nothing'}, so there is nothing safe to draft from",
                       "Run this again when it answers.")
            return
        source = current
        if source.removeprefix("\ufeff").startswith("---"):    # Jekyll and others would run such a file as a template
            return person("the robots.txt the live site serves starts with what a build would read as front matter", current)
    new, changes = robots.draft(source, training=training, sitemap=sitemap)

    def passes(text):
        got = {"robots"} if not [b for b in robots.blocked(text) if b in robots.ANSWER_BOTS] else set()
        if re.search(r"(?im)^\s*sitemap\s*:\s*\S+", text):
            got.add("sitemap_named")
        return got

    if not changes:
        if there and failed:
            plan.done(path, "needs no change, though the live site still fails: deploy it, or look for something else that answers "
                            "for robots.txt, such as your CDN", plan.recorded(path))
        return
    problem = robots_problem(source, new)
    if problem:
        return person(problem, source, plan.rel(path))
    counted, notes, note = passes(new), list(changes), None
    if not there and current.strip():
        counted = set()
        notes.append("It starts from the robots.txt the live site serves, which is not in this repository: check what writes that one.")
        note = (f"The live site serves a robots.txt that is not in this repository, so something else writes it. The new "
                f"{plan.rel(path)} is not counted in the expected score.")
    elif there and current.strip() and _norm(current.encode("utf-8")) != _norm(source.encode("utf-8")):
        note = f"The expected score assumes {plan.rel(path)} is the file your site serves. The live robots.txt differs from it."
    count = len(plan.writes)
    plan.write(path, new, " ".join(notes), lambda text: robots_problem(source, text) is None, counted,
               how=" ".join(changes), before=before)
    if note and len(plan.writes) > count:
        plan.notes.append(note)


def _plan_root_files(plan, files, framework, root, unsure, configs, made, drafts, named):
    for item in made["files"]:
        name = item["name"]
        if item["goes"] != "root" or name == "robots.txt":
            continue
        text = (drafts / name).read_text(encoding="utf-8")
        kind = "llms" if name.startswith("llms") else None
        check, passes, what = _is_text, {"llms.txt": {"llms_txt"}, "llms-full.txt": {"llms_full"}}.get(name, set()), item["what"]
        if name == "llms-full.txt":
            check = lambda t: len(t.strip()) > 300 and _is_text(t)
        if not kind:                                    # the IndexNow key file holds its own name and nothing else
            stem = name.removesuffix(".txt")
            check = lambda t, stem=stem: t == stem
        generated = kind and _generator(plan.repo, files, framework, kind, configs)
        why = generated or (unsure if root is None else None)
        if not why and kind and not named:
            other = [f for f in files if f.rsplit("/", 1)[-1] == name and plan.repo.joinpath(*f.split("/")) != root / name
                     and not re.match(r"(?:themes|layouts|tests?|fixtures|examples?)/", f)]
            why = f"the repository already has {other[0]}" if other else None
        if why:
            plan.leave(name, why, f"Serve this file at the site root yourself. `marmalade audit SITE --kit DIR` writes {name} into DIR.")
            continue
        if name == "llms.txt" and "> One sentence on what this is" in text:
            what += ". Its summary line is a placeholder: write that sentence before you ship it"
        plan.write(root / name, text, what, check, passes,
                   how=f"Compare it with a fresh draft: `marmalade audit SITE --kit DIR` writes one into DIR/{name}.")


def _plan_gate(plan, made, drafts, site):
    text = (drafts / "marmalade-gate.yml").read_text(encoding="utf-8")
    path = plan.base.joinpath(*GATE.split("/"))
    typed = ready.typed(site)
    what = next(f["what"] for f in made["files"] if f["name"] == "marmalade-gate.yml")
    if plan.outer is not None:
        return plan.leave(GATE, f"GitHub only runs workflows at the top of a repository, and git does not track this folder in {plan.outer}",
                          "Add the check to the repository that holds this site's code. `marmalade audit SITE --kit DIR` writes it.")
    if not re.fullmatch(r"[\w.~%:/-]+", typed):
        return plan.leave(plan.rel(path), "the site's address holds characters that do not belong in a workflow file",
                          "Add the check by hand.")
    workflows = plan.base / ".github" / "workflows"
    if workflows.is_dir() and not workflows.is_symlink():
        for other in sorted(workflows.glob("*.y*ml")):
            if "marmalade-gate" in (_read(other) or "") and other != path:
                return plan.done(other, "already runs the pull request check")
    plan.write(path, text, what, lambda t: "marmalade-gate" in t, base=plan.base, how="Compare the two by hand.")


def _plan_identity(plan, files, framework, made, drafts, res, site, home, published):
    if not any(f["name"] == "identity.html" for f in made["files"]):
        return
    facts = kit.SITE_CODE.get(framework, {})
    fw = kit.FRAMEWORKS[framework or "static"]
    try:
        body = safe_json_ld((drafts / "identity.html").read_text(encoding="utf-8"))
    except ValueError:
        return plan.leave("identity JSON-LD", "the draft could not be read back", "Write it with `marmalade identity SITE`.")
    snippet = f'<script type="application/ld+json">\n{body}\n</script>'
    where = fw["head"] if framework else "Put the tags inside the <head> of every page, or of the template they share."

    def person(why):
        plan.leave("identity JSON-LD", why, f"{where} Check that every profile link is yours. The snippet:\n{snippet}")

    if framework == "sveltekit":
        return person("the head is in src/app.html, which this version does not edit")
    if "heads" not in facts:
        return person("the framework could not be told" if not framework else
                      f"in {fw['label']} the head is written in code, which this version does not edit")
    if published is None:
        return person("it is not clear which page is served as the home page")
    prefix = "" if published == "." else published + "/"
    heads = []
    for rel in files:
        short = rel.removeprefix(prefix)
        if not rel.startswith(prefix) or not re.fullmatch(facts["heads"], short) or rel.rsplit("/", 1)[-1] in ("404.html", "500.html"):
            continue
        path = plan.repo.joinpath(*rel.split("/"))
        text = _read(path)
        if (text is not None and _head_ends(text)) or (path.is_symlink() and re.fullmatch(facts["head"], short)):
            heads.append(rel)
    if len(heads) != 1 or not re.fullmatch(facts["head"], heads[0].removeprefix(prefix)):
        return person("no one file holds the home page's head" if not heads else
                      f"the head could be in more than one place, or not where it usually is ({', '.join(heads[:4])})")
    rel = heads[0]
    if framework == "jekyll" and rel == "_includes/head.html" and not any(
            re.search(r"\{%-?\s*include(?:_cached|_relative)?\s+head\.html", _read(plan.repo.joinpath(*f.split("/"))) or "")
            for f in files if f.endswith((".html", ".md"))):
        return person("no layout here includes _includes/head.html, so a theme may supply the head")
    path = plan.repo.joinpath(*rel.split("/"))
    why = plan.refuse(path, plan.repo)
    old = None if why else _read(path)
    if old is None:
        return person(why or f"{rel} could not be read")
    passes = _identity_passes(site, home, snippet)
    if START in old or END in old:
        if not (old.count(START) == old.count(END) == 1 and old.index(START) < old.index(END)):
            return person(f"{rel} has marmalade's markers, but not one start before one end")
        lines = lambda t: [x.strip() for x in t.splitlines() if x.strip()]
        same = lines(old.partition(START)[2].partition(END)[0]) == lines(snippet)
        return plan.done(path, "already holds this block" if same else
                         "the block is already there, left as you have it; delete it and run again to have it written fresh",
                         passes if same else ())
    org = identity._org(identity._ld_items(home))
    if "application/ld+json" in old or (org and identity._types(org) - {"website"}):
        return person("the page already has structured data, and a second block could contradict it: merge the two by hand")
    new, why = with_identity(old, body)
    if new is None:
        return person(f"in {rel}, {why}")
    what = next(f["what"] for f in made["files"] if f["name"] == "identity.html")
    plan.write(path, new, f"{what}. Check that every profile link in it is yours", _json_ld_of, passes, how=snippet, before=old)


def _plan_twins(plan, framework, res, made, site):
    if not any(f["name"] == "twins/" for f in made["files"]):
        return
    fw = kit.FRAMEWORKS[framework or "static"]
    build, typed = fw["build_dir"], ready.typed(site)
    command = f"marmalade twins --from {shlex.quote(build)} {shlex.quote(typed)}"
    how = (f"When a page changes, run `{command}` and commit what it writes. {fw['after_build']}" if build == "." else
           f"Run `{command}` after every build. {fw['after_build']}")
    plan.leave("Markdown twins", "they are made from the built pages, and this version does not change the build", how)


# --- writing, and the record that undo works from ------------------------------------------------------------------

def _record_path(repo, top):
    if top is None:
        return repo / f".{RECORD}"
    return (top / _out(_git(top, "rev-parse", "--git-path", RECORD))).resolve()


def _load(path):
    """The runs a record holds, the newest last."""
    if not os.path.lexists(path):
        return []
    try:
        if path.is_symlink():
            raise ValueError
        data = json.loads(path.read_bytes().decode("utf-8"))
        runs = data["runs"]
        if data["tool"] != "marmalade fix" or not all(isinstance(r["files"], list) and all(isinstance(d, str) for d in r["dirs"]) and all(
                isinstance(f["path"], str) and isinstance(f["after"], str) and (f["before"] is None or isinstance(f["before"], str))
                for f in r["files"]) for r in runs):
            raise ValueError
    except (OSError, ValueError, KeyError, TypeError, RecursionError):
        raise FixError(f"{path} is not a record this version of `marmalade fix` can read. Move it away, then run this again.")
    return runs


def _swap(path, data):
    """Put `data` in place of an existing file, whole, so it is never half written."""
    handle, temp = tempfile.mkstemp(dir=path.parent, prefix=".marmalade-")
    try:
        with os.fdopen(handle, "wb") as f:
            f.write(data)
        if path.exists():
            shutil.copymode(path, temp)
        os.replace(temp, path)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)


def _save(path, runs):
    if not runs:
        path.unlink(missing_ok=True)
        return
    data = json.dumps({"tool": "marmalade fix", "runs": runs}, indent=1).encode("utf-8")
    if os.path.lexists(path):
        _swap(path, data)
    else:
        with open(path, "xb") as f:
            f.write(data)


def _on_disk(path):
    return path.read_bytes()


def _put(item):
    """Write one planned file, after looking at it once more, and read it back."""
    path = item["path"]
    why = unsafe(item["base"], path)
    if why or (item["old"] is None and os.path.lexists(path)) or (item["old"] is not None and _bytes(path) != item["old"].encode("utf-8")):
        raise FixError(f"{item['name']} changed while this ran ({why or 'it is not as it was'})")
    path.parent.mkdir(parents=True, exist_ok=True)
    data = item["text"].encode("utf-8")
    if item["old"] is None:
        with open(path, "xb") as f:
            item["opened"] = True
            f.write(data)
    else:
        _swap(path, data)
    if _on_disk(path) != data:
        raise FixError(f"what is on disk at {item['name']} is not what was written")


def _take_back(writes, dirs):
    """Undo a run that failed part way -> the names that could not be put back."""
    stuck = []
    for item in reversed(writes):
        path = item["path"]
        try:
            if item["old"] is None:
                if item.get("opened"):
                    path.unlink(missing_ok=True)
            elif _bytes(path) == item["text"].encode("utf-8"):
                _swap(path, item["old"].encode("utf-8"))
        except OSError:
            stuck.append(item["name"])
    for folder in reversed(dirs):
        try:
            folder.rmdir()
        except OSError:
            pass
    return stuck


def _apply(plan, branch, record, runs):
    """Write everything planned, on the new branch when there is one, or leave the repository as it was."""
    base, top = plan.base, plan.top
    missing = {p for w in plan.writes for p in w["path"].parents if p.is_relative_to(base) and not p.exists()}
    dirs = sorted(missing, key=lambda p: len(p.parts))
    head = _out(_git(top, "symbolic-ref", "-q", "HEAD")).removeprefix("refs/heads/") if top is not None else ""
    entry = {"branch": branch, "previous": head or None, "base": _sha(top, "HEAD") if top is not None else None,
             "dirs": [Path(os.path.relpath(d, base)).as_posix() for d in dirs],
             "files": [{"path": Path(os.path.relpath(w["path"], base)).as_posix(), "before": w["old"],
                        "after": _digest(w["text"].encode("utf-8")), "passes": sorted(w["passes"])} for w in plan.writes]}
    try:
        _save(record, [*runs, entry])       # first, so that a run cut off at any point can still be undone
    except OSError as err:
        raise FixError(f"Nothing was written: the record for --undo could not be saved at {record} ({err.strerror or err}).")
    made, started, name = False, [], None
    try:
        if branch:
            done = _git(top, "branch", "--no-track", "--", branch, "HEAD")
            if not _ok(done):
                raise FixError(f"git could not make the branch {branch}: {_said(done)}")
            made = True
            # HEAD moves to a branch at the same commit, so no file and nothing staged changes
            done = _git(top, "symbolic-ref", "-m", "marmalade fix", "HEAD", f"refs/heads/{branch}")
            if not _ok(done):
                raise FixError(f"git could not switch to {branch}: {_said(done)}")
        for item in plan.writes:
            name = item["name"]
            started.append(item)
            _put(item)
    except BaseException as err:
        stuck = _take_back(started, dirs)
        if made:
            if head:
                _git(top, "symbolic-ref", "HEAD", f"refs/heads/{head}")
            if not _ok(_git(top, "branch", "-D", "--", branch)):
                stuck.append(f"the branch {branch}")
        if not stuck:
            _save(record, runs)
        if not isinstance(err, Exception):
            raise
        reason = getattr(err, "strerror", None) or str(err)
        end = (f"These could not be put back: {', '.join(stuck)}. Run `marmalade fix --undo`." if stuck else
               "What this run had written was taken back, so the repository is as it was.")
        raise FixError(f"Could not write{f' {name}' if name else ''}: {reason.rstrip('.')}. {end}")


def _diff(item):
    return "".join(line if line.endswith("\n") else line + "\n" for line in difflib.unified_diff(
        item["old"].splitlines(keepends=True), item["text"].splitlines(keepends=True), item["name"], item["name"])).replace("\r", "")


def _here(repo):
    return Path.cwd().resolve() == repo


def run(site, repo=".", get=None, branch=BRANCH, no_branch=False, dry_run=False, training="keep", key=None, root=None):
    """Put the fixes for `site` into the code in `repo` -> what was done, as a dict for `text` or --json. Raises FixError
    when it cannot run. `key` is the IndexNow key a project already has; one found in the repository wins. `root` is the
    folder root files are served from, when the person names it."""
    get = get or research._get
    repo = Path(repo)
    if not repo.is_dir():
        raise FixError(f"There is no folder {repo}.")
    repo = repo.resolve()
    top, outer = _repository(repo)
    blockers = []
    if top is not None:
        blockers = _busy(top)
        if blockers and not dry_run:
            raise FixError(blockers[0])
    if not no_branch:
        _check_name(repo, branch)
    named = None if root is None else _named_root(repo, root)
    detected = kit.detect(repo=repo)["framework"]
    published, unsure = ".", None
    if detected == "static" and named is None:
        published, unsure = _publish(repo, top, _walk(repo, detected))
    elif named is not None:
        published = Path(os.path.relpath(named, repo)).as_posix()     # a plain site's home page is in the folder it serves
    found = recognise(repo, published or ".", named is not None)
    framework = found["framework"]
    if framework != "static" and published is not None:
        published = "."
    files = _walk(repo, framework, keep=(published or ".").split("/")[:1])
    res = research.audit_site(site, get=get)
    now = ready.score(res)
    if now is None:
        why = next((d for _, d in res.values()), "the site could not be read")
        raise FixError(f"Nothing was written. {why.removeprefix('could not check: ')}.")
    configs, problem = _configs(repo, files, framework)
    if named is not None:
        where = named
    elif framework == "static":
        where = None if published is None else repo.joinpath(*[p for p in published.split("/") if p != "."])
    else:
        where, unsure = _root_folder(repo, files, framework, configs, problem, site)
    if framework == "vite" and where is None:
        published = None                                    # a moved root also moves the index.html that is served
    record = _record_path(repo, top)
    runs = _load(record)
    plan = _Plan(repo, top, outer, runs, top or repo)
    if top is not None and top != repo:
        plan.notes.append(f"git runs at the top of the repository, {top}. The site's files go under {repo}.")
    with tempfile.TemporaryDirectory() as tmp:
        drafts = Path(tmp).resolve()
        kept = fixkit._old_key(where) if where is not None and where.is_dir() and (where == repo or unsafe(repo, where / "x") is None) else None
        key = key if indexnow.valid_key(key) else None          # it becomes a file name
        made = fixkit.write(site, res, drafts, get=get, repo=repo, training=training, key=kept or key)
        status, home = get(f"https://{site}".rstrip("/") + "/")
        home = home if status == 200 else ""
        _plan_robots(plan, files, framework, where, unsure, configs, res, training, site, get, named is not None)
        _plan_root_files(plan, files, framework, where, unsure, configs, made, drafts, named is not None)
        _plan_identity(plan, files, framework, made, drafts, res, site, home, published)
        _plan_gate(plan, made, drafts, site)
        _plan_twins(plan, framework, res, made, site)
    planned = {f["name"] for f in made["files"]}
    for item in made["manual"]:
        # robots.txt was planned from the repository's own file, so the kit's word that it had no draft may not hold
        if fixkit.DRAFTED.get(item["key"]) == "robots.txt" and any(w["path"].name == "robots.txt" for w in plan.writes):
            continue
        if fixkit.DRAFTED.get(item["key"]) not in planned:
            plan.leave(item["label"], item["detail"], item["how"])

    if plan.writes and not no_branch:
        blocker, unchecked = _blocker(top, outer, repo, branch, dry_run)
        if unchecked:
            plan.notes.append(unchecked)
        if blocker:
            blockers.append(blocker)
            if not dry_run:
                raise FixError(blocker)
    branch = branch if plan.writes and not no_branch else None
    if plan.writes and top is None:
        plan.notes.append(f"The record for --undo is {record}. It holds the earlier text of changed files: do not publish it.")
    if plan.writes and not dry_run:
        _apply(plan, branch, record, runs)

    passes = plan.passes.union(*(w["passes"] for w in plan.writes))
    after = {k: (True, "after this change") if k in passes and ok is False else (ok, detail) for k, (ok, detail) in res.items()}
    result = {"site": site, "repo": str(repo), "framework": framework, "evidence": found["evidence"], "dry_run": dry_run,
              "branch": branch,
              "written": [{"path": w["name"], "new": w["old"] is None, "fixes": w["fixes"],
                           **({"content": w["text"]} if w["old"] is None else {"diff": _diff(w)})} for w in plan.writes],
              "already": plan.already, "left": plan.left, "blockers": blockers, "notes": plan.notes,
              "score": {"now": now["score"], "expected": ready.score(after)["score"], "expected_is_estimate": True},
              "next": [], "undo": [], "indexnow_key": made["indexnow_key"]}
    if plan.writes:
        names = " ".join(shlex.quote(w["name"]) for w in plan.writes)
        deploy = f"marmalade audit {shlex.quote(ready.typed(site))}"
        git = "git" if _here(repo) else f"git -C {shlex.quote(str(repo))}"
        if top is not None:
            result["next"] = [f"{git} add -- {names}", f"{git} diff --staged", f'{git} commit -m "Let AI bots read the site"',
                              "open a pull request", f"after the deploy: {deploy}"]
        else:
            result["next"] = ["read each file", "publish the site", f"then: {deploy}"]
        result["undo"] = ["marmalade fix --undo" + ("" if _here(repo) else f" --repo {shlex.quote(str(repo))}")]
    return result


# --- undo ----------------------------------------------------------------------------------------------------------

def _blob(top, spec):
    """-> (mode, object id, content) of a path in HEAD ("head") or the index ("index"), or None."""
    where, rel = spec
    listed = (_git(top, "--literal-pathspecs", "ls-tree", "-z", "HEAD", "--", rel) if where == "head" else
              _git(top, "--literal-pathspecs", "ls-files", "-s", "-z", "--", rel))
    entry = _out(listed).split("\0")[0]
    if not entry:
        return None
    words = entry.partition("\t")[0].split()
    mode, sha = words[0], words[2] if where == "head" else words[1]
    content = _git(top, "cat-file", "blob", sha)
    return (mode, sha, content.stdout) if _ok(content) else None


def _undo_file(item, base, top, on_branch):
    """Take one file back when it still holds what fix left -> ("undone" | "left" | None, why)."""
    path = Path(os.path.normpath(base / item["path"]))
    why = unsafe(base, path)
    if why:
        return "left", why
    before = None if item["before"] is None else item["before"].encode("utf-8")
    data = _bytes(path)
    if data is None:
        return (None, "") if before is None else ("left", "it is gone, so you removed or moved it")
    if before is not None and _norm(data) == _norm(before):
        return None, ""
    if _digest(data) != item["after"]:
        return "left", "you have edited it since"
    rel = path.relative_to(top).as_posix() if top is not None else ""
    head = _blob(top, ("head", rel)) if top is not None else None
    index = _blob(top, ("index", rel)) if top is not None else None
    if head and _digest(head[2]) == item["after"]:
        return "left", "it is committed"
    if on_branch and before is not None and head and _norm(head[2]) != _norm(before):
        return "left", "the commit you are on holds another version of it"
    if index and _digest(index[2]) != item["after"] and not (head and index[1] == head[1]):
        return "left", "you have staged another version of it"
    if before is None:
        path.unlink()
    else:
        _swap(path, before)
    if index and _digest(index[2]) == item["after"]:        # it was staged: put the index back as HEAD has it
        if head:
            _git(top, "update-index", "--cacheinfo", f"{head[0]},{head[1]},{rel}")
        else:
            _git(top, "update-index", "--force-remove", "--", rel)
    return "undone", "removed" if before is None else "put back"


def undo(repo="."):
    """Take back the last run of fix here, leaving whatever the person changed since -> what was done."""
    repo = Path(repo)
    if not repo.is_dir():
        raise FixError(f"There is no folder {repo}.")
    repo = repo.resolve()
    top, _ = _repository(repo)
    record = _record_path(repo, top)
    runs, base = _load(record), top or repo
    if not runs and top is not None:        # a run made before the folder was in git kept its record beside the files
        record, base = repo / f".{RECORD}", repo
        runs = [] if _ok(_git(top, "ls-files", "--error-unmatch", "--", str(record))) else _load(record)
    if not runs:
        raise FixError(f"There is no record of a `marmalade fix` in {repo}, so there is nothing to undo.")
    if top is not None:
        for sentence in _busy(top):
            raise FixError(sentence)
    entry = runs[-1]
    branch, previous = (entry.get("branch"), entry.get("previous")) if top is not None else (None, None)
    for name in (branch, previous):
        if name is not None:
            _check_name(top, str(name))
    current = _out(_git(top, "symbolic-ref", "-q", "HEAD")).removeprefix("refs/heads/") if top is not None else ""
    exists = bool(branch) and bool(_sha(top, f"refs/heads/{branch}"))
    own = exists and re.fullmatch(r"[0-9a-f]{40,64}", str(entry.get("base"))) is not None and _out(
        _git(top, "rev-list", "--count", f"{entry['base']}..refs/heads/{branch}")) == "0"
    own = exists and not own            # commits of its own, or it cannot be told: either way the branch is kept
    undone, left, notes = [], [], []
    for item in entry["files"]:
        try:
            did, why = _undo_file(item, base, top, bool(branch))
        except (OSError, ValueError) as err:
            did, why = "left", getattr(err, "strerror", None) or str(err)
        if did:
            shown = Path(os.path.relpath(base / item["path"], repo)).as_posix()
            (undone if did == "undone" else left).append({"path": shown, "why": why})
    for folder in reversed(entry["dirs"]):
        path = Path(os.path.normpath(base / folder))
        if unsafe(base, path / "x") is None:
            try:
                path.rmdir()
            except OSError:
                pass
    switched, deleted, stuck = None, False, False
    if branch and current == branch:
        if not previous or not _sha(top, f"refs/heads/{previous}"):
            stuck = True
            notes.append(f"You are still on {branch}: the branch you started from is gone. Switch to another and run this again.")
        else:
            if _sha(top, f"refs/heads/{previous}") == _sha(top, "HEAD"):
                done = _git(top, "symbolic-ref", "-m", "marmalade fix --undo", "HEAD", f"refs/heads/{previous}")
            else:       # a checkout rewrites files, so it waits for the person when the repository names a filter
                done = None if _filters(top)[0] else _git(top, "checkout", "-q", "--no-guess", previous, "--")
            if _ok(done):
                switched, current = previous, previous
            else:
                stuck = True
                why = _said(done) if done is not None else "the repository's git config names a program a checkout would run"
                notes.append(f"You are still on {branch}: {why.rstrip('.')}. Switch to {previous} yourself, then run this again.")
    elif branch and current != branch:
        notes.append(f"You are on {current or 'no branch'}, not on the branch fix made, so you were left there.")
    if switched and any(x["why"] != "it is committed" for x in left):
        notes.append(f"What was left and is not committed is still in the folder, now on {switched}.")
    if exists and current != branch:
        if own:
            notes.append(f"The branch {branch} is kept: it has commits of its own.")
        else:
            done = _git(top, "branch", "-D", "--", branch)
            deleted = _ok(done)
            if not deleted:
                notes.append(f"The branch {branch} is kept: {_said(done)}")
    if not stuck:
        _save(record, runs[:-1])
    return {"repo": str(repo), "undone": undone, "left": left, "notes": notes, "switched_to": switched,
            "deleted_branch": branch if deleted else None, "runs_left": len(runs) - (0 if stuck else 1)}


# --- what is shown -------------------------------------------------------------------------------------------------

def _plain(text):
    """Text from a site or a file name, with the control characters a terminal would act on made visible."""
    return re.sub(r"[\x00-\x08\x0b-\x1f\x7f-\x9f]", lambda m: f"\\x{ord(m[0]):02x}", str(text).replace("\r\n", "\n"))


def _indented(text, most=None):
    lines = text.rstrip("\n").split("\n")
    more = [f"... {len(lines) - most} more lines (--json has them all)"] if most and len(lines) > most else []
    return ["        " + x for x in lines[:most] + more]


def text(result):
    """What happened, as plain lines."""
    dry, wrote = result["dry_run"], result["written"]
    label = kit.FRAMEWORKS[result["framework"]]["label"] if result["framework"] else "framework unknown"
    out = [f"{result['site']}: {label} ({result['evidence']})."]
    if dry:
        out.append("Dry run: nothing was changed.")
    out += [f"A real run would stop here: {b}" for b in result["blockers"]]
    if result["branch"]:
        out.append(f"{'Would make' if dry else 'Made'} the branch {result['branch']}. Nothing is committed.")
    elif wrote:
        out.append("No branch: " + ("the files would be" if dry else "the files are") + " written into the folder as it is.")
    if dry and any(w["path"].endswith(f"{result['indexnow_key']}.txt") and w["new"] for w in wrote):
        out.append("A real run makes its own IndexNow key, unless the code or the project has one, so that file's name will differ.")
    if wrote:
        out += ["", "Would write:" if dry else "Wrote:"]
        for w in wrote:
            out += [f"  {w['path']} ({'new' if w['new'] else 'changed'})", f"      {w['fixes'].rstrip('.')}."]
            if "diff" in w and (dry or not result["branch"]):
                out += _indented(w["diff"])
            elif dry:
                out += _indented(w["content"], most=40)
    else:
        out += ["", "Nothing to write."]
    if result["already"]:
        out += ["", "Already in place:"] + [f"  {a['path']}: {a['why']}." for a in result["already"]]
    if result["left"]:
        out += ["", "Left for you:"]
        for item in result["left"]:
            out += [f"  {item['what']}: {item['why'].rstrip('.')}."]
            out += _indented(item["how"])
    s = result["score"]
    out += ["", f"AI-readiness now: {s['now']} of 100. Expected once these changes are live: {s['expected']} of 100.",
            "The second number is an estimate: the live site has not changed yet."]
    out += result["notes"]
    if result["next"] and not dry:
        out += ["", "Next:"] + [f"  {x}" for x in result["next"]]
        out += ["", "To undo:"] + [f"  {x}" for x in result["undo"]]
    return _plain("\n".join(out))


def undo_text(result):
    """What --undo did, as plain lines."""
    out = [f"{'Removed' if x['why'] == 'removed' else 'Put back'} {x['path']}." for x in result["undone"]]
    out = out or ["No file needed taking back."]
    if result["left"]:
        out += ["", "Left as they are:"] + [f"  {x['path']}: {x['why'].rstrip('.')}." for x in result["left"]]
    if result["switched_to"]:
        out.append(f"Back on {result['switched_to']}.")
    if result["deleted_branch"]:
        out.append(f"Deleted the branch {result['deleted_branch']}, which had no commits of its own.")
    out += result["notes"]
    if result["runs_left"]:
        out.append(f"An earlier run is still on record: `marmalade fix --undo` takes it back too ({result['runs_left']} left).")
    return _plain("\n".join(out))
