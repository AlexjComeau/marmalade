"""`marmalade fix`: put the fix kit's drafts into the site's own code, on a new git branch, for a person to review.

`audit --kit` writes drafts into a folder. This reads the repository, works out where each draft belongs for the framework,
and writes the ones it can place without guessing. The rest is listed for the person, with what to change. It never commits,
pushes or runs a build. Every path is built from fixed names inside the repository, never from the site's content, and a
symlink, a folder that leads out of the repository or a file git ignores is left alone. It reads no value from a config: a
setting that could move things, named anywhere in one, leaves its step to the person. A write that fails is rolled back,
and each run keeps a record that `--undo` works from.
"""
import difflib
import hashlib
import json
import os
import re
import shlex
import shutil
import stat
import subprocess
import tempfile
import unicodedata
from pathlib import Path

from . import fixkit, identity, indexnow, kit, ready, research, robots, robotstxt

BRANCH = "marmalade/ai-readiness"
START, END = "<!-- marmalade:identity start -->", "<!-- marmalade:identity end -->"
GATE = ".github/workflows/marmalade-gate.yml"
RECORD = "marmalade-fix.json"       # in the git folder; outside git, beside the files with a dot before it
STILL_FAILS = "The live site still fails this check: either the change is not deployed yet or the file is not served from there"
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
        data = None if path.is_symlink() else kit.read_file(path, LIMIT)
        return None if data is None or len(data) > LIMIT else data.decode("utf-8")
    except (OSError, UnicodeError):
        return None


def _bytes(path):
    """What a plain file holds, whatever its size, or None."""
    try:
        return None if path.is_symlink() else kit.read_file(path)
    except OSError:
        return None


def _odd(repo, rel):
    """Whether something sits at this path that fix does not open: a pipe, a device, or a package.json linked from outside."""
    path = repo.joinpath(*rel.split("/"))
    try:
        mode = path.stat().st_mode                  # follows links and opens nothing
    except OSError:
        return False
    if not (stat.S_ISREG(mode) or stat.S_ISDIR(mode)):
        return True
    return rel == "package.json" and not path.resolve().is_relative_to(repo)


def _norm(data):
    """With one kind of line end, so a checkout that turns them into CRLF holds the same file."""
    return data.replace(b"\r\n", b"\n")


def _digest(data):
    return hashlib.sha256(_norm(data)).hexdigest()


def _walk(repo, framework, keep=()):
    """Every file of the site's own code, as paths relative to the repository with "/" between folders."""
    skip = (SKIP | ({"public"} if framework in ("hugo", "gatsby") else set())) - set(keep)
    out = []
    def unreadable(err):
        raise err

    for folder, dirs, files in os.walk(repo, followlinks=False, onerror=unreadable):   # a folder passed over could hide a generator
        dirs[:] = sorted(d for d in dirs if d not in skip)
        rel = Path(folder).relative_to(repo)
        out += [(rel / f).as_posix() for f in sorted(files)]
        if len(out) > MOST_FILES:
            raise FixError(f"{repo} holds more than {MOST_FILES:,} files. Point --repo at the folder of the site itself.")
    return out


def _tracked(top, repo, framework):
    """The files git tracks under `repo`, as _walk names them: one that is missing from the work tree still says how the site is built."""
    if top is None:
        return []
    skip = SKIP | ({"public"} if framework in ("hugo", "gatsby") else set())
    return [f for f in _out(_git(repo, "ls-files", "-z", "--", ".")).split("\0") if f and not skip & set(f.split("/")[:-1])]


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


def _blocks_git(top):
    """A file git reads by itself and would wait on for ever, a pipe for one, or None."""
    places = [top / _out(_git(top, "rev-parse", "--git-path", f"info/{n}")) for n in ("exclude", "attributes")]
    for folder, dirs, files in os.walk(top, followlinks=False):
        dirs[:] = [d for d in dirs if d not in (".git", "node_modules")]
        places += [Path(folder) / n for n in (".gitignore", ".gitattributes") if n in files]
    for path in places:
        try:
            mode = path.stat().st_mode
        except OSError:
            continue
        if not (stat.S_ISREG(mode) or stat.S_ISDIR(mode)):
            return path
    return None


def _repository(repo, pipes=True):
    """-> (the top of the work tree git tracks `repo` in, or None; the top of a repository it sits in untracked, or None;
    `repo` as git spells it, which can differ in letter case or accents from what was typed). `pipes=False` leaves out
    the walk for a file git would wait on: the agent tool asks only where the folder is, and `run` looks before it writes."""
    if shutil.which("git") is None:
        return None, None, repo
    if _out(_git(repo, "rev-parse", "--is-bare-repository")) == "true":
        raise FixError(f"{repo} is a bare repository ({_say_git(repo, 'rev-parse --is-bare-repository')} says so), with no files "
                       "to change. Clone it and run this in the clone.")
    if _out(_git(repo, "rev-parse", "--is-inside-git-dir")) == "true":
        raise FixError(f"{repo} is inside a git folder. Point --repo at the folder of the site's code.")
    done = _git(repo, "rev-parse", "--show-toplevel")
    if not _ok(done):
        if done is not None and b"not a git repository" not in done.stderr:
            raise FixError(f"Nothing was written. git could not read the repository here: {_said(done)}")
        return None, None, repo
    top = Path(_out(done)).resolve()
    spelled = top / _out(_git(repo, "rev-parse", "--show-prefix"))
    try:
        same = os.path.samefile(spelled, repo)
    except OSError:
        same = False
    if not same:
        raise FixError(f"Nothing was written. git says {repo} belongs to the work tree {top}, but the folder cannot be found "
                       "there. Pass --repo with the folder as git names it.")
    blocked = _blocks_git(top) if pipes else None
    if blocked:
        raise FixError(f"Nothing was written. {blocked} is not a regular file, and git would wait on it for ever. Remove it.")
    if top != spelled and not _out(_git(spelled, "ls-files", "-z", "--", ".")):
        return None, top, spelled   # a folder git does not track, inside some other repository (a home folder kept in git, say)
    return top, None, spelled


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


def _filters(top, any_file=False):
    """The programs git would start to read this repository's files -> (names set in the repository's own config, names set
    in the person's config). Only a filter some tracked file uses counts, unless `any_file` (a checkout brings other files);
    hook settings of the repository count too."""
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
    if not configured or any_file:
        return hooks + sorted(f"filter.{n}" for n, mine in configured.items() if mine), []
    tracked = _git(top, "ls-files", "-z")
    attrs = _out(_git(top, "check-attr", "-z", "--stdin", "filter", data=tracked.stdout if _ok(tracked) else b"")).split("\0")
    used = set(attrs[2::3]) & set(configured)
    return hooks + sorted(f"filter.{n}" for n in used if configured[n]), sorted(f"filter.{n}" for n in used if not configured[n])


def _check_name(folder, branch, state="Nothing was written."):
    """Stop when git would not take `branch` as it is written."""
    plain = bool(branch) and not branch.startswith(("-", "refs/"))
    done = _git(folder, "check-ref-format", "--branch", branch) if plain else None
    if not plain or (done is not None and (done.returncode or _out(done) != branch)):
        raise FixError(f"{state} {branch!r} is not a branch name git accepts. Pass another with --branch.")


def _sha(top, ref):
    return _out(_git(top, "rev-parse", "--verify", "-q", "--end-of-options", f"{ref}^{{commit}}"))


def _refused(top):
    """A state in which what fix can see is not what git holds, as a sentence, or None."""
    if _out(_git(top, "config", "--bool", "core.sparseCheckout")) == "true":
        return (f"This is a sparse checkout ({_say_git(top, 'config core.sparseCheckout')} says true), so files that are not here may "
                "serve these addresses. Run `git sparse-checkout disable`, or use a full clone, then run this again.")
    return None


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
        return f"git status failed here ({_say_git(top, 'status')}), so it cannot be told whether anything is uncommitted.", None
    if status.stdout.strip():
        return (f"There are uncommitted changes ({_say_git(top, 'status')} shows them). Commit or stash them first, or pass "
                "--no-branch to write beside them."), None
    return None, None


# --- how the site is built -------------------------------------------------------------------------------------------

def _read_configs(repo, files, framework):
    """The settings files, with the files they import by a relative path -> ([(path, text)], why they are not all known or None).
    Comments are kept: a name anywhere counts."""
    facts = kit.SITE_CODE.get(framework, {})
    known, family = facts.get("configs"), facts.get("family")
    queue = [f for f in files if known and re.fullmatch(known, f)]
    problem = next((f"{f} looks like a settings file of this framework under a name fix does not know" for f in files
                    if family and re.fullmatch(family, f) and not re.fullmatch(known, f)), None)
    if framework == "nuxt" and (repo / "layers").is_dir():
        problem = "layers/ holds Nuxt layers, which bring settings of their own"
    if framework == "hugo" and (repo / "config").is_symlink():
        problem = "config/ is a symlink, so its settings are not read"
    out, seen = [], set()
    while queue:
        rel = queue.pop(0)
        if rel in seen:
            continue
        if len(seen) >= 50:
            problem = "the settings import more than 50 files, which is more than fix follows"
            break
        seen.add(rel)
        path = repo.joinpath(*rel.split("/"))
        text = _read(path)
        if text is None:
            problem = f"{rel} could not be read, so its settings are not known"
            continue
        out.append((rel, text))
        if re.search(r"""\b(?:require|import)\(\s*(?!["'])[^\s)]""", text):
            problem = f"{rel} loads a file by a name worked out when it runs, so its settings are not all known"
        for spec in re.findall(r"""(?:\bfrom\s*|\brequire\(\s*|\bimport\(\s*|\bimport\s+)["'](\.{1,2}/[^"'\n]*)["']""", text):
            target = os.path.normpath(os.path.join(os.path.dirname(path), spec))
            stems = [target, re.sub(r"\.[mc]?js$", "", target)]
            ends = ("", ".js", ".ts", ".mjs", ".cjs", ".mts", ".cts", ".json", ".tsx", ".jsx", "/index.js", "/index.ts")
            found = next((Path(t) for t in (s + e for s in stems for e in ends) if os.path.isfile(t) and Path(t).is_relative_to(repo)), None)
            if found is None:
                problem = f"{rel} imports {spec}, which could not be read, so its settings are not known"
            else:
                queue.append(found.relative_to(repo).as_posix())
    # the framework's own key in package.json is a setting too
    try:
        data = json.loads(_read(repo / "package.json") or "{}")
        out += [("package.json", json.dumps(data[k])) for k in (framework, f"{framework}Config") if k in data]
    except (ValueError, TypeError, RecursionError):
        pass
    return out, problem


def _named(configs, names):
    """The first of `names` that is a word anywhere in the settings -> (the file, the word as written), or None."""
    if not names:
        return None
    pattern = re.compile(rf"(?i)\b(?:{'|'.join(names)})\b")
    return next(((rel, found[0]) for rel, text in configs if (found := pattern.search(text))), None)


def _moved(configs, problem, names, what):
    """Why a step these names govern is left to the person, or None."""
    if problem:
        return problem
    found = _named(configs, names)
    return f"{found[0]} names `{found[1]}`, which can change {what}" if found else None


def _stock(configs, stock):
    """Whether every mention of the site-path setting is a whole line in the stock form, which leaves the site at its root."""
    name, shapes, theirs = stock
    word = re.compile(rf"(?i)\b{name}\b")
    for rel, text in configs:
        lines = text.split("\n")
        for i, line in enumerate(lines):
            mentions = len(word.findall(line))
            if not mentions:
                continue
            shape, after = next(((s, a) for files, s, a in shapes if re.search(files, rel)), (None, None))
            if shape and line.strip() == theirs:        # the generator's own comment about the setting
                continue
            found = shape and re.fullmatch("(?i)" + shape, line.removesuffix("\r"))
            if not found or mentions != 1:
                return False
            comment = "//" if after == "js" else "#"
            follow = next((x for x in lines[i + 1:] if x.strip() and not x.strip().startswith(comment)), "")
            # a value can carry on below: an indented or listed line in YAML, and in code anything but "}" after no comma
            if after == "yaml" and follow.startswith((" ", "\t", "-")):
                return False
            if after == "js" and not found["comma"] and not follow.strip().startswith("}"):
                return False
            before = "\n".join(lines[:i])
            if rel.endswith(("js", "ts", "jsx", "tsx")) and before.rfind("/*") > before.rfind("*/"):
                return False                                   # the line sits inside a block comment
    return True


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


# tools built on Vite that serve another folder than public/
_ON_VITE = ("vitepress", "vuepress", "vuepress-vite", "laravel-vite-plugin", "@remix-run/dev", "@react-router/dev", "@analogjs/platform",
            "@solidjs/start", "@tanstack/react-start", "vike", "@builder.io/qwik-city")


def _many_sites(repo, framework):
    """What says the folder holds more than the one site, or another tool than the one recognised, or None."""
    try:
        if "workspaces" in json.loads(_read(repo / "package.json") or "{}"):
            return "package.json lists workspaces, so which folder is the site cannot be told"
    except (ValueError, TypeError, RecursionError):
        pass
    if re.search(r"(?m)^\s*packages\s*:", _read(repo / "pnpm-workspace.yaml") or ""):
        return "pnpm-workspace.yaml lists packages, so which folder is the site cannot be told"
    other = next((p for p in _ON_VITE if p in kit._dependencies(repo)), None)
    if other and framework in ("vite", "static"):
        return f"package.json lists {other}, which serves a folder of its own"
    return None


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


def _plain_doubt(repo, top, files):
    """Why the top folder of a plain HTML repository may not be what is published, beyond what its host settings name, or None."""
    above = [p for p in repo.parents if top is not None and p.is_relative_to(top)]
    for folder, names in [(f, ("netlify.toml", "firebase.json", "vercel.json", "wrangler.toml")) for f in above] + [
            (repo, ("wrangler.toml", "wrangler.json", "wrangler.jsonc"))]:
        for name in names:
            if (folder / name).exists():
                return f"{os.path.relpath(folder / name, repo)} may say which folder is published"
    if (repo / "vercel.json").exists() and (repo / "public").is_dir():
        return "vercel.json is there with a public/ folder, which Vercel publishes instead of the top folder"
    for rel, line in _scripts(repo, files):
        found = re.search(r"\bgh-pages\s|upload-pages-artifact|actions-gh-pages|github-pages-deploy-action", line)
        if found:
            return f"{rel} names `{found[0].strip()}`, which can publish another folder"
    for other in ("public", "docs", "site", "www", "dist", "build", "out", "_site", "src"):
        if (repo / other / "index.html").is_file():
            return f"{other}/ also holds an index.html, so it is not clear which folder is published"
    return None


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
            built = bool(data.get("dependencies") or data.get("devDependencies") or data.get("workspaces")
                         or (data.get("scripts") or {}).get("build"))
        except (ValueError, AttributeError, RecursionError):
            built = True
    page = any(repo.joinpath(*f.split("/"), "index.html").is_file() for f in (".", publish or "."))
    if page and not built and not server and not any((repo / name).exists() for name in others):
        return {"framework": "static", "evidence": "the folder has index.html and no build setup"}
    if named:
        return {"framework": None, "evidence": "you named the folder with --root; the framework could not be told"}
    unread = " package.json is not a regular file inside it, so it was not read." if _odd(repo, "package.json") else ""
    raise FixError(f"Nothing was written. Could not tell how this site is built from {repo}.{unread} Point --repo at the folder of the site's own code, pass "
                   "--root DIR with the folder your site serves at its root, or run `marmalade audit SITE --kit DIR`, which writes "
                   "the same fixes into a folder.")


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


def _root_folder(repo, files, framework, configs, problem, section=""):
    """-> (the folder root files are served from, why it is that one) or (None, why it cannot be named)."""
    facts, static = kit.SITE_CODE.get(framework, {}), kit.FRAMEWORKS[framework]["static_dir"]
    major = None
    if framework == "nuxt":
        major = _nuxt_major(repo)
        if major not in (2, 3, 4):
            return None, "the Nuxt version cannot be told from the repository, and version 2 serves static/ while 3 and 4 serve public/"
        static = "static" if major == 2 else "public"
    names = facts.get("root")
    if not section and "stock" in facts and _stock(configs, facts["stock"]):       # a site in a folder keeps the plain rule
        names = tuple(n for n in names if n != facts["stock"][0])
    why = _many_sites(repo, framework) or _moved(configs, problem, names, "which folder is served at the site root")
    if why:
        return None, why
    for name, line in _scripts(repo, files) if "flags" in facts else ():
        if re.search(facts["flags"], line):
            return None, f"{name} passes an option to the build that can change which folder is served"
    server = next((p for p in _NODE_SERVERS if p in kit._dependencies(repo)), None)
    if server:
        return None, f"package.json lists {server}, so a server of your own may answer these addresses"
    if facts["served"] is None:
        return None, "Eleventy copies a folder to the site only when its config says so, and fix does not read that"
    return repo.joinpath(*[p for p in static.split("/") if p != "."]), facts["served"].format(major=major, folder=f"{static}/")


_WORKSPACE_FILES = ("nx.json", "lerna.json", "rush.json", "angular.json", "pnpm-workspace.yaml", "turbo.json")
# flags of the build and dev commands that take no value: any other word after the command may name another folder
_BARE_FLAGS = frozenset("--turbo --turbopack --webpack --debug --profile --emptyOutDir --force --open --strictPort --cors --verbose --silent "
                        "--experimental-https --no-lint --no-open --minify --gc --cleanDestinationDir --buildDrafts -D --buildFuture "
                        "--panicOnWarning --livereload --incremental --drafts --future --trace".split())
_RUNNERS = frozenset("npx pnpm yarn bun bunx npm exec dlx cross-env env time run: command: buildCommand: = -".split())


def _without_port(words):
    """A command's words without its port (`-p 3001`, `--port 3001`, `--port=3001`): a number after one of those is never a folder."""
    out, skip = [], False
    for i, w in enumerate(words):
        if skip:
            skip = False
        elif w in ("-p", "--port") and words[i + 1:i + 2] and words[i + 1].isdigit():
            skip = True
        elif not re.fullmatch(r"--port=\d+", w):
            out.append(w)
    return out


def _extra_word(repo, files, framework):
    """Why a build or dev command in the repository may be building another folder, or None."""
    facts = kit.SITE_CODE.get(framework, {})
    if "commands" not in facts:
        return None
    programs, runs, others = facts["commands"]
    for name, line in _scripts(repo, files):
        found = moved = False
        for part in re.split(r"&&|\|\||[;|&\n]", line):
            words = [w for w in (w.strip("\"'`[]{}(),@") for w in part.split()) if w]
            moved |= "cd" in words
            if name != "package.json":                  # elsewhere only a word in the place of a command is one
                while words and (words[0].rstrip(":") + ":" in ("run:", "command:", "buildCommand:") or words[0] in _RUNNERS
                                 or re.match(r"[A-Za-z_]\w*=", words[0])):
                    words = words[1:]
            at = next((i for i, w in enumerate(words if name == "package.json" else words[:1]) if w.rsplit("/", 1)[-1] in programs), None)
            if at is None:
                continue
            rest = words[at + 1:]
            if rest and rest[0] in runs:
                rest = rest[1:]
            elif rest and not rest[0].startswith("-") and (others is None or rest[0] in others):
                continue                                # another subcommand: it does not build the site
            found = True
            extra = next((w for w in _without_port(rest) if w not in _BARE_FLAGS), None)
            if extra:
                return f"{name} passes `{extra}` to the build command, which may name another folder than this one"
        if found and moved:
            return f"{name} changes folder before it builds, so the site may be somewhere else"
    return None


# the settings file a framework is named for. With it in the folder given, that folder is the framework's own
_MAIN = {"nextjs": r"next\.config\.\w+", "astro": r"astro\.config\.\w+", "vite": r"vite\.config\.\w+", "nuxt": r"nuxt\.config\.\w+",
         "sveltekit": r"svelte\.config\.\w+", "gatsby": r"gatsby-config\.\w+", "docusaurus": r"docusaurus\.config\.\w+",
         "hugo": r"(?:hugo|config)\.(?:toml|yaml|yml|json)"}
# folders whose settings files are somebody's sample or a theme's, not another site of this repository
_NOT_A_SITE = frozenset(("themes", "theme", "tests", "test", "fixtures", "examples", "example", "exampleSite", "node_modules", "vendor"))


def _elsewhere(repo, top, files, framework, where):
    """Why the site may not be the one at this level, so that nothing would serve a file written into `where`, or None."""
    facts = kit.SITE_CODE.get(framework, {})
    main = any(re.fullmatch(_MAIN[framework], f) for f in files) if framework in _MAIN else False
    for folder in dict.fromkeys((repo, top or repo)):
        if folder != repo and main:              # --repo names one app of a workspace, with that app's own settings file in it
            continue
        for name in _WORKSPACE_FILES:
            # pnpm keeps settings of its own in that file: only one that lists packages is a workspace
            if os.path.lexists(folder / name) and (name != "pnpm-workspace.yaml" or re.search(r"(?m)^\s*packages\s*:", _read(folder / name) or "")):
                return f"{os.path.relpath(folder / name, repo)} is there, so the repository may hold several sites"
        try:
            if folder != repo and "workspaces" in json.loads(_read(folder / "package.json") or "{}"):
                return f"{os.path.relpath(folder / 'package.json', repo)} lists workspaces, so the repository may hold several sites"
        except (ValueError, TypeError, RecursionError):
            pass
    own = [f for f in files if "configs" in facts and framework != "static" and re.fullmatch(facts["configs"], f)]
    any_config = "|".join(rf"(?:{v['configs']})" for k, v in kit.SITE_CODE.items() if k not in ("static", "hugo"))
    any_config += r"|hugo\.(?:toml|yaml|yml|json)"
    below = next((f for f in files if "/" in f and not any(p.startswith(".") or p in _NOT_A_SITE for p in f.split("/")[:-1])
                  and re.fullmatch(any_config, f.rsplit("/", 1)[-1])), None)
    if below and not own and not any("/" not in f and re.fullmatch(any_config, f) for f in files):
        return f"{below} sits in a folder below and no settings file sits here, so the site may be there"
    if framework != "static" and not own and not any((repo / d).is_dir() for d in facts.get("sources", ())) and not (
            framework == "vite" and (repo / "index.html").is_file()):
        return "nothing here but package.json says the site is in this folder: no settings file and no source folder of the framework"
    why = _extra_word(repo, files, framework)
    if why:
        return why
    if where != repo:
        inside = f"{where.relative_to(repo).as_posix()}/"
        tracked = (_out(_git(repo, "--literal-pathspecs", "ls-files", "-z", "--", str(where))) if top is not None else
                   where.is_dir() and any(p.is_file() for p in where.rglob("*")))
        # with the framework's own settings file at this level, and no other site's in a folder below, the folder it serves
        # is known, so fix may start it
        start = main and not below and not (os.path.lexists(where) and not where.is_dir())
        if (not where.is_dir() or not tracked) and not start:
            return (f"there is no {inside} folder here with a file {'git tracks ' if top is not None else ''}in it, and fix does not "
                    "make the folder a site is served from" + (f" ({below} sits in a folder below, so the site may be there)" if below and main else ""))
    return None


def _head_doubt(repo, files, framework, configs, problem):
    """Why the file that holds the home page's head cannot be named from the settings, or None."""
    facts = kit.SITE_CODE.get(framework, {})
    why = _many_sites(repo, framework) or _moved(configs, problem, facts.get("head_names"), "which file holds the head")
    if why:
        return why
    for name, line in _scripts(repo, files) if "flags" in facts else ():
        if re.search(facts["flags"], line):
            return f"{name} passes an option to the build that can change which file holds the head"
    return _extra_word(repo, files, framework)


def _named_root(repo, root):
    """The folder --root names, which must be a plain folder inside the repository."""
    path = Path(os.path.normpath(repo / root))
    if not root or (path != repo and (unsafe(repo, path / "x") or not path.is_dir())):
        raise FixError(f"Nothing was written. --root {root!r} is not a plain folder inside {repo}. Name the folder your site serves at its root.")
    return path


def _old_key(repo, folder):
    """The IndexNow key already in the served folder, or None. Only a plain file of this repository is opened."""
    for path in sorted(folder.glob("*.txt")):
        stem = path.stem
        if indexnow.valid_key(stem) and len(stem) == 32:
            real = path.resolve()
            if real.is_relative_to(repo) and (_read(real) or "").strip() == stem:
                return stem
    return None


def _generator(repo, files, framework, name, configs, problem):
    """Why the site's code may write `name`.txt itself ("robots", "llms"), as a phrase, or None."""
    facts = kit.SITE_CODE.get(framework, {})
    stem = "llms(?:-full)?" if name == "llms" else name
    for pattern in facts.get("routes", ()):
        for rel in files:
            if re.fullmatch(pattern.replace("{name}", stem), rel):
                return f"{rel} writes it"
    # a robots or sitemap plugin, or a setting of either: any word with the name in it, in the settings or the packages
    words = "robots|sitemap" if name == "robots" else name
    if problem:
        return problem
    found = _named(configs, (rf"[\w-]*(?:{words})[\w-]*",))
    if found:
        return f"{found[0]} names `{found[1]}`, so the build may write {name}.txt"
    listed = kit._dependencies(repo)
    for package in sorted(listed):
        if re.search(words, package.lower()) or package == "@nuxtjs/seo":      # @nuxtjs/seo installs the robots module and nuxt-ai-ready
            return f"package.json lists {package}, which may write it"
    if re.search(rf"(?im)^\s*gem\s+['\"][^'\"]*(?:{words})", _read(repo / "Gemfile") or ""):
        return "the Gemfile lists a plugin that may write it"
    try:
        scripts = json.loads(_read(repo / "package.json") or "{}").get("scripts", {})
        if any(re.search(words, str(v)) for v in scripts.values()):
            return f"package.json has a script that mentions {words.replace('|', ' or ')}, which may write it"
    except (ValueError, AttributeError, RecursionError):
        pass
    for rel in files:
        if (rel in _HOSTING or _ANSWERS.fullmatch(rel)) and re.search(rf"\b{stem}\.txt\b", _read(repo.joinpath(*rel.split("/"))) or ""):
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

def _case(found):
    return f"the repository has {found}, spelled in another letter case, and a server that minds letter case serves only the exact name"


class _Plan:
    """What will be written, what is already there and what is left for the person. Nothing is written while planning."""

    def __init__(self, repo, top, outer, failing):
        self.repo, self.top, self.outer, self.failing = repo, top, outer, failing
        self.base = top or repo
        self.writes, self.already, self.left, self.notes, self.flagged = [], [], [], [], []
        self.names = None       # what git tracks, read when first asked for

    def rel(self, path):
        return Path(os.path.relpath(path, self.repo)).as_posix()

    def leave(self, what, why, how):
        self.left.append({"what": what, "why": why, "how": how})

    def done(self, path, why, checks=()):
        """A file that is already there. It counts for nothing: `checks` are only asked whether the live site still fails them."""
        if self.failing & set(checks):
            why += f". {STILL_FAILS}"
        self.already.append({"path": self.rel(path), "why": why})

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

    def other_case(self, path, base):
        """The name git or the disk has where `path` differs from it only in letter case, or None."""
        if self.names is None:
            self.names = _out(_git(self.top, "ls-files", "-z")).split("\0") if self.top is not None else []
        fold = lambda name: unicodedata.normalize("NFC", name).casefold()
        exact = lambda name: unicodedata.normalize("NFC", name)
        here = base
        for part in path.relative_to(base).parts:
            prefix = "" if self.top is None or here == self.top else here.relative_to(self.top).as_posix() + "/"
            tracked = {n[len(prefix):].split("/")[0] for n in self.names if fold(n).startswith(fold(prefix))}
            for names in (os.listdir(here) if here.is_dir() else [], tracked):
                if exact(part) not in map(exact, names):
                    found = next((n for n in sorted(names) if fold(n) == fold(part)), None)
                    if found:
                        return Path(os.path.relpath(here / found, self.repo)).as_posix()
            here = here / part
        return None

    def hidden(self, path):
        """Whether git was told not to look at edits of this file."""
        if self.top is None:
            return False
        flags = _out(_git(self.top, "--literal-pathspecs", "ls-files", "-v", "-z", "--", str(path))).split("\0")
        return any(f[:1] == "S" or f[:1].islower() for f in flags)

    def tracked(self, path):
        return self.top is not None and bool(_out(_git(self.top, "--literal-pathspecs", "ls-files", "-z", "--", str(path))))

    def write(self, path, text, fixes, check, passes=(), how="", base=None, before=None):
        """Plan one file. `check` reads the text that will be on disk and says whether it does its job. `before` is the
        text an existing file is being changed from; without it an existing file is never changed."""
        base = base or self.repo
        name = self.rel(path)
        why = self.refuse(path, base)
        other = None if why else self.other_case(path, base)
        if other:
            why = _case(other)
        there = os.path.lexists(path)
        if why is None and there:
            now = _bytes(path)
            if now is None:
                why = "it could not be read"
            elif _norm(now) == _norm(text.encode("utf-8")):
                self.done(path, "already holds this change", passes)
                return
            elif before is None:
                why = "it is there and differs from the draft, so it was left as you have it"
                if self.failing & set(passes):
                    why += f". {STILL_FAILS}"
            elif now != before.encode("utf-8"):
                why = "it changed while this ran"
        if why is None and (before is not None or not there) and self.hidden(path):
            self.flagged.append(name)           # the whole run is refused: see run()
            why = "git is told not to look at it (assume-unchanged or skip-worktree)"
        if why is None and not there and self.tracked(path):
            why = "git tracks it, but it is not in the work tree, so it is not written"
        if why is None and not check(text):
            why = "the draft did not pass its own check"
        if why is not None:
            self.leave(name, why, how or fixes)
            return
        self.writes.append({"path": path, "base": base, "name": name, "old": before if there else None,
                            "text": text, "fixes": fixes, "passes": set(passes)})


def _plan_robots(plan, files, framework, root, unsure, configs, problem, res, training, site, get, named):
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
    generated = _generator(plan.repo, files, framework, "robots", configs, problem)
    if generated:
        return person(generated, current)
    if root is None:
        return person(unsure, current, "the robots.txt your site serves, or pass --root DIR with the folder it is served from")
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
    other_name = plan.other_case(path, plan.repo)
    if other_name:
        return person(_case(other_name), current, other_name)
    before = None
    if there:
        why = plan.refuse(path, plan.repo)
        before = None if why else _read(path)
        if before is None:
            return person(why or "it could not be read as UTF-8 text, or it is very large", current, plan.rel(path))
        if before.removeprefix("\ufeff").startswith("---"):
            return person(f"{plan.rel(path)} starts with front matter, so the build makes the file from it", current, plan.rel(path))
        if re.search(r"\r(?!\n)", before):
            return person(f"{plan.rel(path)} has line ends a change would mix (a carriage return alone)", current, plan.rel(path))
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
            plan.done(path, "needs no change", ("robots", "sitemap_named"))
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


def _plan_root_files(plan, files, framework, root, unsure, configs, problem, made, drafts, named):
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
        generated = kind and _generator(plan.repo, files, framework, kind, configs, problem)
        why = generated or (unsure if root is None else None)
        if not why and kind and not named:
            other = [f for f in files if f.rsplit("/", 1)[-1] == name and plan.repo.joinpath(*f.split("/")) != root / name
                     and not re.match(r"(?:themes|layouts|tests?|fixtures|examples?)/", f)]
            why = f"the repository already has {other[0]}" if other else None
        if why:
            how = f"Serve this file at the site root yourself. `marmalade audit SITE --kit DIR` writes {name} into DIR."
            if root is None and not generated:
                how = f"If you know the folder your site serves at its root, pass it with --root DIR. Or: {how[0].lower()}{how[1:]}"
            plan.leave(name, why, how)
            continue
        if name == "llms.txt" and "> One sentence on what this is" in text:
            what += ". Its summary line is a placeholder: write that sentence before you ship it"
        plan.write(root / name, text, what, check, passes,
                   how=f"Compare it with a fresh draft: `marmalade audit SITE --kit DIR` writes one into DIR/{name}.")


def _gate_command(code):
    """Whether a shell line runs `marmalade gate`: the words outside any quotes, in a command that is not an echo of them."""
    for found in re.finditer(r"\bmarmalade\s+gate\b", code):
        before = code[:found.start()]
        said = re.split(r"&&|\|\||[;|]", before)[-1]
        if before.count('"') % 2 == 0 and before.count("'") % 2 == 0 and not re.match(r"\s*(?:echo|printf)\b", said):
            return True
    return False


def _runs_gate(text):
    """Whether a workflow holds the check: an uncommented `uses:` naming the action, or `marmalade gate` as a command of a `run:`."""
    block = None                                    # the column of a "run: |" whose lines follow
    for line in text.splitlines():
        code = re.split(r"\s#", line.strip())[0]
        if not code or code.startswith("#"):
            continue
        indent = len(line) - len(line.lstrip(" "))
        if block is not None and indent > block:
            if _gate_command(code):
                return True
            continue
        block = None
        if re.search(r"""(?i)(?:^|[\s{,\[-])uses:\s*["']?AlexjComeau/marmalade-gate(?=[@/"'}\s,]|$)""", code):     # also `steps: [{uses: ...}]`
            return True
        found = re.match(r"(?:-\s+)?run:\s*(.*)", code)
        if found:
            if found[1].startswith(("|", ">")):
                block = line.index("run:")
            elif _gate_command(found[1]):
                return True
    return False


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
        others = [(other, _read(other) or "") for other in sorted(workflows.glob("*.y*ml")) if other != path]
        running = next((other for other, t in others if _runs_gate(t)), None)
        if running:
            return plan.done(running, "already has the pull request check")
        named = next((other for other, t in others if re.search(r"(?i)marmalade[- ]gate", t)), None)
        if named:
            return plan.leave(plan.rel(path), f"{plan.rel(named)} mentions the marmalade gate but does not run it",
                              "Add the check there, or take the mention out and run this again.")
    plan.write(path, text, what, lambda t: "marmalade-gate" in t, base=plan.base, how="Compare the two by hand.")


def _plan_identity(plan, files, framework, made, drafts, site, home, published, doubt):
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
    if doubt:
        return person(doubt)
    prefix = "" if published == "." else published + "/"
    heads, unread = [], []
    for rel in files:
        short = rel.removeprefix(prefix)
        if not rel.startswith(prefix) or not re.fullmatch(facts["heads"], short) or rel.rsplit("/", 1)[-1] in ("404.html", "500.html"):
            continue
        path = plan.repo.joinpath(*rel.split("/"))
        text = _read(path)
        if (text is not None and _head_ends(text)) or (path.is_symlink() and re.fullmatch(facts["head"], short)):
            heads.append(rel)
        elif text is None and re.fullmatch(facts["head"], short):
            unread.append(rel)
    if unread:
        return person(f"{unread[0]} could not be read: it is not UTF-8 text, it is over 1 MB, or it is not there")
    if len(heads) != 1 or not re.fullmatch(facts["head"], heads[0].removeprefix(prefix)):
        return person("no one file holds the home page's head" if not heads else
                      f"the head could be in more than one place, or not where it usually is ({', '.join(heads[:4])})")
    rel = heads[0]
    if framework == "jekyll" and rel == "_includes/head.html" and not any(
            re.search(r"\{%-?\s*include(?:_cached|_relative)?\s+head\.html", _read(plan.repo.joinpath(*f.split("/"))) or "")
            for f in files if f.endswith((".html", ".md"))):
        return person("no layout here includes _includes/head.html, so a theme may supply the head")
    if framework == "hugo" and rel.endswith("partials/head.html") and not any(
            re.search(r"""(?:partial|partialCached|partials\.Include\w*)\s+["'`]head(?:\.html)?["'`]""",
                      _read(plan.repo.joinpath(*f.split("/"))) or "")
            for f in files if f.startswith("layouts/") and f.endswith(".html")):
        return person(f"no layout here includes {rel}, so a theme may supply the head")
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
                         "the block is already there, left as you have it; delete it and run again to have it written fresh", passes)
    org = identity._org(identity._ld_items(home))
    if "application/ld+json" in research._uncomment(old) or (org and identity._types(org) - {"website"}):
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
    path = top / _out(_git(top, "rev-parse", "--git-path", RECORD))
    return path.parent.resolve() / path.name        # the file itself is not resolved: a symlink there is not followed


def _load(path):
    """The runs a record holds, the newest last."""
    if not os.path.lexists(path):
        return []
    try:
        if path.is_symlink() or not path.is_file():
            raise ValueError
        try:
            raw = path.read_bytes()          # a plain file, as checked above
        except OSError as err:
            raise FixError(f"Nothing was changed. The record at {path} could not be read ({err.strerror or err}).") from None
        data = json.loads(raw.decode("utf-8"))
        runs = data["runs"]
        if data["tool"] != "marmalade fix" or not all(isinstance(r["files"], list) and all(isinstance(d, str) for d in r["dirs"]) and all(
                isinstance(f["path"], str) and isinstance(f["after"], str) and (f["before"] is None or isinstance(f["before"], str))
                for f in r["files"]) for r in runs):
            raise ValueError
    except (OSError, ValueError, KeyError, TypeError, RecursionError):
        raise FixError(f"Nothing was changed. {path} is not a record this version of `marmalade fix` can read. Move it away, then run this again.")
    return runs


def _swap(path, data):
    """Put `data` at `path` whole, so it is never half written."""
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
    _swap(path, json.dumps({"tool": "marmalade fix", "runs": runs}, indent=1).encode("utf-8"))


def _on_disk(path):
    return kit.read_file(path)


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
            item["touched"] = True
            f.write(data)
    else:
        item["touched"] = True
        _swap(path, data)
    if _on_disk(path) != data:
        raise FixError(f"what is on disk at {item['name']} is not what was written")


def _take_back(writes, dirs):
    """Undo a run that failed part way -> the names that are left as they are."""
    stuck = []
    for item in reversed(writes):
        path, new = item["path"], item["text"].encode("utf-8")
        if not item.get("touched"):
            continue
        try:
            data = _bytes(path)
            if item["old"] is None:
                if not os.path.lexists(path):
                    continue
                if data is None or not new.startswith(data):        # part of what was being written is still ours
                    stuck.append(item["name"])
                else:
                    path.unlink()
            elif data == new:
                _swap(path, item["old"].encode("utf-8"))
            elif data != item["old"].encode("utf-8"):
                stuck.append(item["name"])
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
                        "after": _digest(w["text"].encode("utf-8"))} for w in plan.writes]}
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
        kept = bool(stuck) and made         # files left as written stay on the new branch, not on the person's own
        if made and not stuck:
            if head:
                _git(top, "symbolic-ref", "HEAD", f"refs/heads/{head}")
            kept = not _ok(_git(top, "branch", "-D", "--", branch))
        note = ""
        if not stuck and not kept:
            try:
                _save(record, runs)
            except OSError as failed:
                note = (f" The record at {record} could not be updated ({failed.strerror or failed}), so it still lists this run: "
                        "`marmalade fix --undo` clears it.")
        if not isinstance(err, Exception) and not stuck and not kept:
            raise
        reason = (getattr(err, "strerror", None) or str(err) or type(err).__name__).rstrip(".")
        if not stuck and not kept:
            end = "What this run had written was taken back, so the repository is as it was." + note
        else:
            left = f" Left as written: {', '.join(stuck)}." if stuck else " Every file was taken back."
            on = _out(_git(top, "symbolic-ref", "-q", "HEAD")) == f"refs/heads/{branch}" if kept else False
            still = f" The branch {branch} still exists{' and you are on it' if on else ''}." if made and kept else ""
            look = " See what is there with `git status`, then run" if top is not None else " Look at those files, then run"
            end = f"The rollback could not finish.{left}{still}{look} `marmalade fix --undo` to take back the rest."
        raise FixError(f"Could not write{f' {name}' if name else ''}: {reason}. {end}") from None


def _diff(item):
    return "".join(line if line.endswith("\n") else line + "\n" for line in difflib.unified_diff(
        item["old"].splitlines(keepends=True), item["text"].splitlines(keepends=True), item["name"], item["name"])).replace("\r", "")


def _here(repo):
    return os.path.samefile(Path.cwd(), repo)


def _say_where(plan, where, why, key):
    """The one sentence that says where the root files went and why, so the person can check the assumption."""
    ours = ("robots.txt", "llms.txt", "llms-full.txt", f"{key}.txt")
    written = [w["path"] for w in plan.writes if w["path"].name in ours]
    if not written:
        return
    there = [p for p in written if p.parent == where]
    if there:
        folder = "the top folder" if plan.rel(where) == "." else f"{plan.rel(where)}/"
        plan.notes.append(f"Root files go in {folder}: {why}. `--root DIR` names another folder.")
    else:
        plan.notes.append(f"Root files go in {plan.rel(written[0].parent)}/: {plan.rel(written[0])} is already served from there. "
                          "`--root DIR` names another folder.")


def _why_os(err):
    where = f": {err.filename}" if getattr(err, "filename", None) else ""
    return f"{getattr(err, 'strerror', None) or err}{where}"


def run(site, repo=".", get=None, branch=BRANCH, no_branch=False, dry_run=False, training="keep", key=None, root=None):
    """Put the fixes for `site` into the code in `repo` -> what was done, as a dict for `text` or --json. Raises FixError
    when it cannot run. `key` is the IndexNow key a project already has; one found in the repository wins. `root` is the
    folder root files are served from, when the person names it."""
    try:
        return _run(site, Path(repo), get or research._get, branch, no_branch, dry_run, training, key, root)
    except (OSError, UnicodeError) as err:          # writing has its own handling in _apply, so nothing was written here
        raise FixError(f"Nothing was written. A file or folder could not be used ({_why_os(err)}). Put that right, then run this "
                       "again.") from None


def _run(site, repo, get, branch, no_branch, dry_run, training, key, root):
    if not repo.is_dir():
        raise FixError(f"Nothing was written. There is no folder {repo}.")
    repo = repo.resolve()
    top, outer, repo = _repository(repo)
    blockers = []
    if top is not None:
        refused = _refused(top)
        blockers = _busy(top) + ([refused] if refused else [])
        if blockers and not dry_run:
            raise FixError(f"Nothing was written. {blockers[0]}")
    if not no_branch:
        _check_name(repo, branch)
    named = None if root is None else _named_root(repo, root)
    # a plain site's home page is in the folder it serves, which only --root can say is another than the top one
    published = "." if named is None else Path(os.path.relpath(named, repo)).as_posix()
    found = recognise(repo, published, named is not None)
    framework = found["framework"]
    if framework != "static":
        published = "."
    files = _walk(repo, framework, keep=published.split("/")[:1])
    files = sorted({*files, *_tracked(top, repo, framework)})
    res = research.audit_site(site, get=get)
    now = ready.score(res)
    if now is None:
        why = next((d for _, d in res.values()), "the site could not be read")
        raise FixError(f"Nothing was written. {why.removeprefix('could not check: ')}.")
    configs, problem = _read_configs(repo, files, framework)
    odd = next((f for f in files if _odd(repo, f)), None)
    if odd:                                          # what it holds is not known, so no step that reads the settings is sure
        problem = f"{odd} is not a regular file inside the repository, so it could not be read"
    where, reason, unsure, doubt = named, None, None, None
    if named is None:
        where, reason = _root_folder(repo, files, framework, configs, problem, site.partition("/")[2])
        if where is not None and framework == "static":
            other = _plain_doubt(repo, top, files)
            if other:
                where, reason = None, other
        if where is not None:
            other = None if where == repo else _Plan(repo, top, outer, set()).other_case(where, repo)
            other = _case(f"{other}/") if other else _elsewhere(repo, top, files, framework, where)
            if other:
                where, reason = None, other
        if where is None:
            unsure = reason
    if framework == "static":
        doubt = unsure                      # the same settings say which index.html is the home page
    elif framework:
        doubt = _head_doubt(repo, files, framework, configs, problem)
    record = _record_path(repo, top)
    runs = _load(record)
    plan = _Plan(repo, top, outer, {k for k, (ok, _) in res.items() if ok is False})
    if top is not None and top != repo:
        plan.notes.append(f"git runs at the top of the repository, {top}. The site's files go under {repo}.")
    with tempfile.TemporaryDirectory() as tmp:
        drafts = Path(tmp).resolve()
        kept = _old_key(repo, where) if where is not None and where.is_dir() and (where == repo or unsafe(repo, where / "x") is None) else None
        key = key if indexnow.valid_key(key) else None          # it becomes a file name
        made = fixkit.write(site, res, drafts, get=get, repo=repo, training=training, key=kept or key)
        status, home = get(f"https://{site}".rstrip("/") + "/")
        home = home if status == 200 else ""
        _plan_robots(plan, files, framework, where, unsure, configs, problem, res, training, site, get, named is not None)
        _plan_root_files(plan, files, framework, where, unsure, configs, problem, made, drafts, named is not None)
        _plan_identity(plan, files, framework, made, drafts, site, home, published, doubt)
        _plan_gate(plan, made, drafts, site)
        _plan_twins(plan, framework, res, made, site)
    planned = {f["name"] for f in made["files"]}
    for item in made["manual"]:
        # robots.txt was planned from the repository's own file, so the kit's word that it had no draft may not hold
        if fixkit.DRAFTED.get(item["key"]) == "robots.txt" and any(w["path"].name == "robots.txt" for w in plan.writes):
            continue
        if fixkit.DRAFTED.get(item["key"]) not in planned:
            plan.leave(item["label"], item["detail"], item["how"])

    if plan.flagged:
        names = " ".join(shlex.quote(n) for n in plan.flagged)
        flagged = (f"git is told not to look at {', '.join(plan.flagged)} (assume-unchanged or skip-worktree, which "
                   f"{_say_git(repo, 'ls-files -v')} shows), so edits of yours may be hidden there. Run "
                   f"{_say_git(repo, f'update-index --no-assume-unchanged {names}')} and "
                   f"{_say_git(repo, f'update-index --no-skip-worktree {names}')}, commit or stash what differs, then run this again.")
        blockers.append(flagged)
        if not dry_run:
            raise FixError(f"Nothing was written. {flagged}")
    if plan.writes and not no_branch:
        blocker, unchecked = _blocker(top, outer, repo, branch, dry_run)
        if unchecked:
            plan.notes.append(unchecked)
        if blocker:
            if runs:
                blocker += " If an earlier run of fix is what is in the way, `marmalade fix --undo` takes it back."
            blockers.append(blocker)
            if not dry_run:
                raise FixError(f"Nothing was written. {blocker}")
    if named is None:
        _say_where(plan, where, reason, made["indexnow_key"])
    branch = branch if plan.writes and not no_branch else None
    if plan.writes and top is None:
        plan.notes.append(f"The record for --undo is {record}. It holds the earlier text of changed files: do not publish it.")
    if plan.writes and not dry_run:
        _apply(plan, branch, record, runs)

    passes = set().union(*(w["passes"] for w in plan.writes))       # only what this run wrote and checked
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
            result["next"] = ["read each file", f"keep {record.name} out of what you publish and what you commit", "publish the site",
                              f"then: {deploy}"]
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


_STAGED = "you have staged another version of it"


def _undo_file(item, base, top, on_branch, hooks=False):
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
    # a run with no branch never touched the index, so a change staged before it is no reason to keep fix's text in the file
    if index and _digest(index[2]) != item["after"] and not (head and index[1] == head[1]) and (on_branch or before is None):
        return "left", _STAGED
    if hooks and index and _digest(index[2]) == item["after"]:
        return "left", "it is staged, and the repository's git config names a hook that unstaging it would run"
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
    try:
        return _undo(Path(repo))
    except (OSError, UnicodeError) as err:
        raise FixError(f"--undo stopped: {_why_os(err)}. Nothing was taken off the record, so put that right and run "
                       "`marmalade fix --undo` again.") from None


def _undo(repo):
    if not repo.is_dir():
        raise FixError(f"Nothing was changed. There is no folder {repo}.")
    repo = repo.resolve()
    top, _, repo = _repository(repo)
    record = _record_path(repo, top)
    runs, base, beside = _load(record), top or repo, top is None
    if not runs and top is not None:        # a run made before the folder was in git kept its record beside the files
        record, base, beside = repo / f".{RECORD}", repo, True
        if os.path.lexists(record) and _ok(_git(top, "ls-files", "--error-unmatch", "--", str(record))):
            raise FixError(f"Nothing was changed. {record} is committed to git, so it is not trusted as a record of what fix did "
                           "here. Take the changes back with git, and remove that file from the repository.")
        runs = _load(record)
    if not runs:
        raise FixError(f"There is no record of a `marmalade fix` in {repo}, so there is nothing to undo.")
    if top is not None:
        for sentence in _busy(top):
            raise FixError(f"Nothing was changed. {sentence}")
    entry = runs[-1]
    # a record beside the files was made outside git, so it names no branch; one that does was not written by that run
    branch, previous = (None, None) if beside else (entry.get("branch"), entry.get("previous"))
    for name in (branch, previous):
        if name is not None:
            _check_name(top, str(name), "Nothing was changed.")
    if not previous or branch in ("main", "master", previous):
        branch = None               # fix only ever makes a new branch from another one
    current = _out(_git(top, "symbolic-ref", "-q", "HEAD")).removeprefix("refs/heads/") if top is not None else ""
    tip = _sha(top, f"refs/heads/{branch}") if branch else ""
    exists = bool(tip)
    own = exists and tip != entry.get("base")           # commits of its own, or moved since: either way the branch is kept
    # git runs a hook named in the config on an index or ref change, whatever core.hooksPath says
    hooks = [k for k in _filters(top, any_file=True)[0] if k.startswith("hook.")] if top is not None else []
    if hooks and branch:
        raise FixError(f"Nothing was changed. The repository's git config names {', '.join(hooks)}, which --undo would make git run "
                       f"({_say_git(top, 'config --local --list')} shows it). Remove it, then run this again.")
    if branch and current == branch and f"branch refs/heads/{previous}" in _out(_git(top, "worktree", "list", "--porcelain")).split("\n"):
        raise FixError(f"Nothing was changed. {previous} is checked out in another work tree ({_say_git(top, 'worktree list')} shows "
                       "where): switch that one to another branch or remove it, then run this again.")
    undone, left, notes, failed, held = [], [], [], False, False
    for item in entry["files"]:
        try:
            did, why = _undo_file(item, base, top, bool(branch), bool(hooks))
            held |= did == "left" and (why == _STAGED or "git config names a hook" in why)
        except (OSError, ValueError) as err:
            did, why, failed = "left", getattr(err, "strerror", None) or str(err), True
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
    switched, deleted, stuck = None, False, failed
    if branch and current == branch and not failed:
        if not _sha(top, f"refs/heads/{previous}"):
            stuck = True
            notes.append(f"You are still on {branch}: the branch you started from is gone. Switch to another and run this again.")
        else:
            if _sha(top, f"refs/heads/{previous}") == _sha(top, "HEAD"):
                done = _git(top, "symbolic-ref", "-m", "marmalade fix --undo", "HEAD", f"refs/heads/{previous}")
            else:       # a checkout rewrites files, so it waits for the person when the repository names a filter
                done = None if _filters(top, any_file=True)[0] else _git(
                    top, "checkout", "-q", "--no-guess", "--no-overwrite-ignore", previous, "--")
            if _ok(done):
                switched, current = previous, previous
            else:
                stuck = True
                why = _said(done) if done is not None else "the repository's git config names a program a checkout would run"
                in_way = [x.strip() for x in why.splitlines() if x.startswith("\t")]      # git lists the files it will not replace
                if in_way:
                    why = f"{', '.join(in_way)} is in the way of the checkout of {previous} and is not replaced: move it aside"
                notes.append(f"You are still on {branch}: {why.rstrip('.')}. Switch to {previous} yourself, then run this again.")
    elif exists and current != branch:
        notes.append(f"You are on {current or 'no branch'}, not on the branch fix made, so you were left there.")
    if switched and any(x["why"] != "it is committed" for x in left):
        notes.append(f"What was left and is not committed is still in the folder, now on {switched}.")
    if exists and current != branch and not failed:
        if own:
            notes.append(f"The branch {branch} is kept: it has commits of its own, or was moved since fix made it.")
        else:
            done = _git(top, "branch", "-D", "--", branch)
            deleted = _ok(done)
            if not deleted:
                notes.append(f"The branch {branch} is kept: {_said(done)}")
    stuck = stuck or held
    if stuck:
        notes.append("This run is still on record: deal with what is above, then run `marmalade fix --undo` again.")
    else:
        try:
            _save(record, runs[:-1])
        except OSError as err:
            stuck = True
            notes.append(f"The record at {record} could not be updated ({err.strerror or err}), so it still lists this run.")
    return {"repo": str(repo), "undone": undone, "left": left, "notes": notes, "switched_to": switched,
            "deleted_branch": branch if deleted else None, "runs_left": len(runs) - (0 if stuck else 1), "kept": stuck}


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
    if result["branch"] and not result["blockers"]:
        out.append(f"{'Would make' if dry else 'Made'} the branch {result['branch']}. Nothing is committed.")
    elif wrote and not result["branch"]:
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
    if wrote:
        out += ["", f"AI-readiness now: {s['now']} of 100. Expected once these changes are live: {s['expected']} of 100.",
                "The second number is an estimate: the live site has not changed yet."]
    else:
        out += ["", f"AI-readiness now: {s['now']} of 100. This run wrote nothing, so no change is expected from it."]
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
    if result["runs_left"] and not result["kept"]:
        out.append(f"An earlier run is still on record: `marmalade fix --undo` takes it back too ({result['runs_left']} left).")
    return _plain("\n".join(out))
