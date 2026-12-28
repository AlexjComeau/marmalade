"""`marmalade fix`: put the fix kit's drafts into the site's own code, on a new git branch, for a person to review.

`audit --kit` writes drafts into a folder. This reads the repository, works out where each draft belongs for the framework,
and writes the ones it can place without guessing. The rest is listed for the person, with what to change. It never
commits, pushes, deletes or runs a build. Every path is built from fixed names inside the repository, never from the
site's content, and a symlink, a folder that leads out of the repository or a file git ignores is left alone.
"""
import difflib
import json
import os
import re
import shlex
import shutil
import subprocess
import tempfile
import urllib.robotparser
from pathlib import Path

from . import fixkit, identity, indexnow, kit, ready, research, robots

BRANCH = "marmalade/ai-readiness"
START, END = "<!-- marmalade:identity start -->", "<!-- marmalade:identity end -->"
GATE = ".github/workflows/marmalade-gate.yml"
LIMIT = 1_000_000           # bytes of a repository file read; a larger one is left for the person
MOST_FILES = 100_000
# folders that hold other people's code or what a build wrote
SKIP = {".git", "node_modules", "vendor", "dist", "build", "out", "_site", ".next", ".nuxt", ".output", ".astro", ".svelte-kit",
        ".docusaurus", ".cache", ".venv", "venv"}
_TEMPLATE = re.compile(r"\.(?:njk|liquid|md|html|11ty\.(?:js|cjs|mjs))$")
_CONFIG = re.compile(r"(?:next|astro|nuxt|svelte|gatsby|docusaurus|vite|eleventy)\.config\.\w+|\.eleventy\.\w+|gatsby-node\.\w+")


class FixError(Exception):
    """Why the command could not run, as a sentence to show."""


# --- the repository ------------------------------------------------------------------------------------------------

def _read(path):
    """The text of a plain file in UTF-8, its line endings kept, or None: a symlink, a huge or unreadable file."""
    try:
        if path.is_symlink() or not path.is_file() or path.stat().st_size > LIMIT:
            return None
        return path.read_bytes().decode("utf-8")
    except (OSError, UnicodeError):
        return None


def _walk(repo, framework):
    """Every file of the site's own code, as paths relative to the repository with "/" between folders."""
    skip = SKIP | ({"public"} if framework in ("hugo", "gatsby") else set())
    out = []
    for folder, dirs, files in os.walk(repo, followlinks=False):
        dirs[:] = sorted(d for d in dirs if d not in skip)
        rel = Path(folder).relative_to(repo)
        out += [(rel / f).as_posix() for f in sorted(files)]
        if len(out) > MOST_FILES:
            raise FixError(f"{repo} holds more than {MOST_FILES:,} files. Point --repo at the folder of the site itself.")
    return out


def recognise(repo):
    """How the site in `repo` is built -> kit.detect's answer, or stop when the folder does not say."""
    found = kit.detect(repo=repo)
    if found["framework"] != "static":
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
    if (repo / "index.html").is_file() and not built and not any((repo / name).exists() for name in others):
        return {"framework": "static", "evidence": "the folder has index.html and no build setup"}
    raise FixError(f"Could not tell how this site is built from {repo}. Point --repo at the folder of the site's own code, or run "
                   "`marmalade audit SITE --kit DIR`, which writes the same fixes into a folder.")


def _live(text):
    """A config file without its comment lines, so a setting that is commented out does not count."""
    return re.sub(r"(?s)/\*.*?\*/|(?m:^\s*(?://|#).*$)", "", text or "")


def _setting(repo, files, rule):
    """The first config file that matches `rule` (files, pattern), or None."""
    where, pattern = rule
    for rel in files:
        if re.fullmatch(where, rel) and re.search(pattern, _live(_read(repo / rel))):
            return rel
    return None


def _generator(repo, files, framework, name):
    """Why the site's code writes `name`.txt itself ("robots", "llms"), as a phrase, or None."""
    facts = kit.SITE_CODE.get(framework, {})
    stem = "llms(?:-full)?" if name == "llms" else name
    for pattern in facts.get("routes", ()):
        for rel in files:
            if re.fullmatch(pattern.replace("{name}", stem), rel):
                return f"{rel} writes it"
    if name == "robots" and "robots_setting" in facts:
        rel = _setting(repo, files, facts["robots_setting"])
        if rel:
            return f"{rel} sets enableRobotsTXT, so the build writes it from a template"
    listed = kit._dependencies(repo)
    for package in sorted(listed):
        if name in package.lower() or package == "@nuxtjs/seo":      # @nuxtjs/seo installs the robots module and nuxt-ai-ready
            return f"package.json lists {package}, which may write it"
    if name == "robots" and "next-sitemap" in listed:
        for rel in files:
            if rel.startswith("next-sitemap.config.") and re.search(r"generateRobotsTxt\b(?!\s*:\s*false)", _live(_read(repo / rel))):
                return f"{rel} has next-sitemap write it"
    if re.search(rf"(?im)^\s*gem\s+['\"][^'\"]*{name}", _read(repo / "Gemfile") or ""):
        return "the Gemfile lists a plugin that may write it"
    for rel in files:
        if _CONFIG.fullmatch(rel) and re.search(rf"\b{stem}\.txt\b", _live(_read(repo / rel))):
            return f"{rel} mentions {name}.txt"
        if framework in ("jekyll", "eleventy") and _TEMPLATE.search(rel):
            text = _read(repo / rel) or ""
            if text.startswith("---") and re.search(rf"(?m)^permalink\s*:\s*[\"']?/?{stem}\.txt", text[:3000]):
                return f"{rel} writes it"
    return None


def _root_folder(repo, files, framework):
    """-> (the folder root files are served from, None) or (None, why it cannot be named)."""
    facts, static = kit.SITE_CODE.get(framework, {}), kit.FRAMEWORKS[framework]["static_dir"]
    if "moved" in facts:
        rel = _setting(repo, files, facts["moved"])
        if rel:
            return None, f"{rel} changes which folder is served at the site root"
    if "copies" in facts and not _setting(repo, files, facts["copies"]):
        return None, f"no Eleventy config was found that copies {static}/ to the site root"
    return repo.joinpath(*[p for p in static.split("/") if p != "."]), None


def unsafe(base, path):
    """Why `path` must not be written, or None. It has to sit inside `base` with no symlink, nested repository or
    odd file on the way."""
    try:
        parts = path.relative_to(base).parts
    except ValueError:
        return "it is outside the repository"
    if not parts or ".." in parts or ".git" in parts:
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

def _git(folder, *args):
    """Run git with an argument list, hooks and the fsmonitor program off, and no index refresh -> the finished process,
    or None when git cannot be run."""
    env = {k: v for k, v in os.environ.items() if k not in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR", "GIT_NAMESPACE")}
    try:
        return subprocess.run(["git", "--no-optional-locks", "-c", f"core.hooksPath={os.devnull}", "-c", "core.fsmonitor=false", *args],
                              cwd=folder, env=env, capture_output=True, encoding="utf-8", errors="replace", timeout=120)
    except (OSError, subprocess.SubprocessError):
        return None


def _ok(done):
    return done is not None and done.returncode == 0


def _top(repo):
    """The top folder of the git work tree `repo` is in, or None."""
    done = _git(repo, "rev-parse", "--show-toplevel")
    return Path(done.stdout.rstrip("\r\n")).resolve() if _ok(done) and done.stdout.strip() else None


def _check_name(folder, branch):
    """Stop when git would not take `branch` as it is written."""
    done = None if branch.startswith("-") else _git(folder, "check-ref-format", "--branch", branch)
    if branch.startswith("-") or (done is not None and (done.returncode or done.stdout.rstrip("\r\n") != branch)):
        raise FixError(f"{branch!r} is not a branch name git accepts. Pass another with --branch.")


def _blocker(top, repo, branch):
    """Why a new branch cannot be made here, or None."""
    if shutil.which("git") is None:
        return "git is not installed. Pass --no-branch to write into the folder as it is."
    if top is None:
        return f"{repo} is not a git work tree. Run `git init` and commit, or pass --no-branch to write into the folder as it is."
    if not _ok(_git(top, "rev-parse", "--verify", "-q", "HEAD")):
        return "The repository has no commit yet. Commit once, or pass --no-branch."
    status = _git(top, "status", "--porcelain", "--untracked-files=all")
    if not _ok(status):
        return "git status failed here, so it cannot be told whether anything is uncommitted."
    if status.stdout.strip():
        return "There are uncommitted changes. Commit or stash them first, or pass --no-branch to write beside them."
    if _ok(_git(top, "show-ref", "--verify", "--quiet", f"refs/heads/{branch}")):
        return f"The branch {branch} already exists. Pick another with --branch, for example --branch {branch}-2."
    return None


# --- the checks on what is written ---------------------------------------------------------------------------------

def robots_problem(before, after):
    """Why the new robots.txt is not safe to write, or None: every bot that answers questions may read "/", and a path
    that was closed to every crawler stays closed to them."""
    everyone = [r for g in robots.groups(before) if "*" in g["agents"] for r in g["rules"]]
    if robots._closed(everyone):
        return "the file closes the site to every crawler, which is usually deliberate (a staging or private site)"
    shut = [b for b in robots.blocked(after) if b in robots.ANSWER_BOTS]
    if shut:
        return f"the draft still keeps {', '.join(shut)} out"
    old, new = urllib.robotparser.RobotFileParser(), urllib.robotparser.RobotFileParser()
    old.parse(before.removeprefix("\ufeff").splitlines())
    new.parse(after.splitlines())
    for field, value in everyone:
        if field != "disallow" or not value or robots._covers_root(value):
            continue
        url = "https://site.example/" + value.replace("*", "x").removesuffix("$").lstrip("/")
        if not old.can_fetch("SomeOtherBot", url) and any(new.can_fetch(b, url) for b in robots.ANSWER_BOTS):
            return f"the draft would open {value}, which is closed to every crawler"
    return None


def safe_json_ld(snippet):
    """The drafted JSON-LD, its strings escaped so no template language or page parser can read anything in them. The
    values come from the live site, and a layout file is code: `{{`, `{%`, `</script>` and `%VAR%` must stay text."""
    data = json.loads(snippet[snippet.index(">") + 1:snippet.rindex("</script>")])
    body = json.dumps(data, indent=2, ensure_ascii=False)
    return re.sub(r'"(?:\\.|[^"\\])*"', lambda m: re.sub(r"[{}<>%&\u2028\u2029]", lambda c: f"\\u{ord(c[0]):04x}", m[0]), body)


def _masked(text):
    """The text with comments and scripts blanked, the same length, so a </head> inside one is not counted."""
    return re.sub(r"(?is)<!--.*?-->|<script\b.*?</script\s*>|\{#.*?#\}|\{%-?\s*comment\s*-?%\}.*?\{%-?\s*endcomment\s*-?%\}",
                  lambda m: " " * len(m[0]), text)


def with_identity(text, body):
    """The head file with the JSON-LD between the markers, replaced when it is there -> (new text, None) or (None, why)."""
    nl = "\r\n" if "\r\n" in text else "\n"
    starts, ends = text.count(START), text.count(END)
    if (starts, ends) == (1, 1) and text.index(START) < text.index(END):
        a, b = text.index(START), text.index(END) + len(END)
        indent = text[text.rfind("\n", 0, a) + 1:a]
        indent = indent if not indent.strip() else ""
    elif starts or ends:
        return None, "its marmalade markers are not one start and one end"
    else:
        found = [m.start() for m in re.finditer(r"(?i)</head\s*>", _masked(text))]
        if len(found) != 1:
            return None, "it does not hold exactly one </head>"
        line = text.rfind("\n", 0, found[0]) + 1
        before = text[line:found[0]]
        a = b = line if not before.strip() else found[0]
        indent = before + "  " if not before.strip() else ""
    block = [START, '<script type="application/ld+json">', *body.split("\n"), "</script>", END]
    added = nl.join(indent + x for x in block)
    if starts:
        return text[:a] + nl.join([block[0], *(indent + x for x in block[1:])]) + text[b:], None
    if a and text[a - 1] != "\n":
        added = nl + added
    return text[:a] + added + nl + text[b:], None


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


def _identity_passes(site, home, new_block):
    """The checks the home page would pass with the block in its head, by the same reading the audit does."""
    page = home
    if START not in page:
        m = re.search(r"(?i)</head\s*>", page)
        page = page[:m.start()] + new_block + page[m.start():] if m else new_block + page
    base = f"https://{site.strip('/')}/"
    who = identity.read(site, get=lambda url, **_: (200, page) if url == base else (404, ""), lookups=False)
    by = {c["key"]: c["ok"] for c in who["checks"]}
    pairs = (("schema", "structured_data"), ("identity", "structured_data"), ("profiles", "profiles"), ("description", "description"))
    return {check for check, key in pairs if by.get(key)} | ({"schema"} if "application/ld+json" in page else set())


# --- planning ------------------------------------------------------------------------------------------------------

class _Plan:
    """What will be written, what is already there and what is left for the person."""

    def __init__(self, repo, top):
        self.repo, self.top = repo, top
        self.base = top or repo
        self.writes, self.already, self.left, self.passes = [], [], [], set()

    def rel(self, path):
        return Path(os.path.relpath(path, self.repo)).as_posix()

    def leave(self, what, why, how):
        self.left.append({"what": what, "why": why, "how": how})

    def done(self, path, why, passes=()):
        self.already.append({"path": self.rel(path), "why": why})
        self.passes |= set(passes)

    def refuse(self, path, base):
        """Why this path cannot take a file, or None."""
        why = unsafe(base, path)
        if why is None and self.top is not None and _ok(_git(self.top, "check-ignore", "-q", "--", str(path))):
            why = "git ignores it, so it is probably written by the build"
        return why

    def write(self, path, text, fixes, check, passes=(), how="", base=None):
        """Plan one file. `check` reads the text that will be on disk and says whether it does its job."""
        base = base or self.repo
        name = self.rel(path)
        why = self.refuse(path, base)
        old = None
        if why is None and path.exists():
            old = _read(path)
            if old is None:
                why = "it could not be read as UTF-8 text, or it is very large"
        if why is None and old == text:
            self.done(path, "already holds this change", passes if check(text) else ())
            return
        if why is None and not check(text):
            why = "the draft did not pass its own check"
        if why is not None:
            self.leave(name, why, how or fixes)
            return
        self.writes.append({"path": path, "base": base, "name": name, "old": old, "text": text, "fixes": fixes, "check": check,
                            "passes": set(passes)})


def _plan_robots(plan, files, framework, root, unsure, made, res, training, site, get):
    failed = fixkit._failed(res, "robots", "sitemap_named")
    if not (failed or training != "keep"):
        return
    host, _, section = site.partition("/")
    base = f"https://{site}".rstrip("/")
    status, current = get(f"https://{host}/robots.txt")
    current = current if status == 200 and not current.lstrip().startswith("<") else ""
    sitemap = f"{base}/sitemap.xml" if res.get("sitemap", (None, ""))[0] else None

    def person(why, text, where="the file that writes robots.txt"):
        new, changes = robots.draft(text, training=training, sitemap=sitemap)
        if changes:
            plan.leave("robots.txt", why, f"Change {where}. {' '.join(changes)} The file it should produce:\n{new.rstrip()}")

    if section:
        return person(f"it only counts at https://{host}/robots.txt, the root of the host, which the code for /{section} may not publish",
                      current, f"what serves https://{host}/robots.txt")
    generated = _generator(plan.repo, files, framework, "robots")
    if generated:
        return person(generated, current)
    if root is None:
        return person(unsure, current, "the robots.txt your site serves")
    facts = kit.SITE_CODE.get(framework, {})
    places = [root / "robots.txt", *(plan.repo.joinpath(*d.split("/"), "robots.txt") for d in facts.get("also_static", ()))]
    there = [p for p in places if os.path.lexists(p)]
    others = [f for f in files if f.rsplit("/", 1)[-1] == "robots.txt" and plan.repo.joinpath(*f.split("/")) not in places
              and not re.match(r"(?:themes|layouts|tests?|fixtures|examples?)/", f)]
    if len(there) > 1 or others:
        named = [plan.rel(p) for p in there] + others
        return person(f"the repository has a robots.txt at {' and '.join(named)}, so it is not clear which one is served", current,
                      "the one your site serves")
    path = there[0] if there else places[0]
    notes = []
    if there:
        why = plan.refuse(path, plan.repo)
        before = None if why else _read(path)
        if before is None:
            return person(why or "it could not be read as UTF-8 text", current, plan.rel(path))
        if before.removeprefix("\ufeff").startswith("---"):
            return person(f"{plan.rel(path)} starts with front matter, so the build makes the file from it", current, plan.rel(path))
    else:
        if status not in (200, 404, 410):
            plan.leave("robots.txt", f"https://{host}/robots.txt answered {status or 'nothing'}, so there is nothing safe to draft from",
                       "Run this again when it answers.")
            return
        before = current
        if before.removeprefix("\ufeff").startswith("---"):    # Jekyll and others would run such a file as a template
            return person("the robots.txt the live site serves starts with what a build would read as front matter", current)
        if current.strip():
            notes = ["It starts from the robots.txt the live site serves, which is not in this repository: check what writes that one."]
    new, changes = robots.draft(before, training=training, sitemap=sitemap)

    def passes(text):
        got = {"robots"} if not [b for b in robots.blocked(text) if b in robots.ANSWER_BOTS] else set()
        if re.search(r"(?im)^\s*sitemap\s*:\s*\S+", text):
            got.add("sitemap_named")
        return got

    if not changes:
        if there and failed:
            plan.done(path, "needs no change, though the live site still fails: deploy it, or look for something else that answers "
                            "for robots.txt, such as your CDN", passes(before))
        return
    problem = robots_problem(before, new)
    if problem:
        return person(problem, before, plan.rel(path))
    plan.write(path, new, " ".join(changes + notes), lambda text: robots_problem(before, text) is None, passes(new),
               how=" ".join(changes))


def _plan_root_files(plan, files, framework, root, unsure, made, drafts):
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
        generated = kind and _generator(plan.repo, files, framework, kind)
        why = generated or (unsure if root is None else None)
        if not why and kind:
            other = [f for f in files if f.rsplit("/", 1)[-1] == name and plan.repo.joinpath(*f.split("/")) != root / name
                     and not re.match(r"(?:themes|layouts|tests?|fixtures|examples?)/", f)]
            why = f"the repository already has {other[0]}" if other else None
        if why:
            plan.leave(name, why, f"Serve this file at the site root yourself. `marmalade audit SITE --kit DIR` writes {name} into DIR.")
            continue
        if name == "llms.txt" and "> One sentence on what this is" in text:
            what += ". Its summary line is a placeholder: write that sentence before you ship it"
        path = root / name
        if os.path.lexists(path) and plan.refuse(path, plan.repo) is None and _read(path) not in (None, text):
            plan.leave(plan.rel(path), "it exists and differs from the draft, so it was left as it is",
                       f"Compare it with a fresh draft: `marmalade audit SITE --kit DIR` writes one into DIR/{name}.")
            continue
        plan.write(path, text, what, check, passes)


def _plan_gate(plan, made, drafts, site):
    text = (drafts / "marmalade-gate.yml").read_text(encoding="utf-8")
    path = plan.base.joinpath(*GATE.split("/"))
    typed = ready.typed(site)
    what = next(f["what"] for f in made["files"] if f["name"] == "marmalade-gate.yml")
    if not re.fullmatch(r"[\w.~%:/-]+", typed):
        return plan.leave(plan.rel(path), "the site's address holds characters that do not belong in a workflow file",
                          "Add the check by hand.")
    workflows = plan.base / ".github" / "workflows"
    if workflows.is_dir() and not workflows.is_symlink():
        for other in sorted(workflows.glob("*.y*ml")):
            if "marmalade-gate" in (_read(other) or "") and other != path:
                return plan.done(other, "already runs the pull request check")
    if os.path.lexists(path) and plan.refuse(path, plan.base) is None and _read(path) not in (None, text):
        return plan.leave(plan.rel(path), "it exists and differs from the draft, so it was left as it is", "Compare the two by hand.")
    plan.write(path, text, what, lambda t: "marmalade-gate" in t, base=plan.base)


def _plan_identity(plan, files, framework, made, drafts, res, site, home):
    if not any(f["name"] == "identity.html" for f in made["files"]):
        return
    facts, fw = kit.SITE_CODE.get(framework, {}), kit.FRAMEWORKS[framework]
    try:
        body = safe_json_ld((drafts / "identity.html").read_text(encoding="utf-8"))
    except ValueError:
        return plan.leave("identity JSON-LD", "the draft could not be read back", "Write it with `marmalade identity SITE`.")
    snippet = f'<script type="application/ld+json">\n{body}\n</script>'

    def person(why):
        plan.leave("identity JSON-LD", why, f"{fw['head']} Check that every profile link is yours. The snippet:\n{snippet}")

    if "heads" not in facts:
        return person(f"in {fw['label']} the head is written in code, which this does not edit")
    heads = []
    for rel in files:
        if not re.fullmatch(facts["heads"], rel) or rel.rsplit("/", 1)[-1] in ("404.html", "500.html"):
            continue
        path = plan.repo.joinpath(*rel.split("/"))
        text = _read(path)
        if (text is not None and re.search(r"(?i)</head\s*>", _masked(text))) or (path.is_symlink() and re.fullmatch(facts["head"], rel)):
            heads.append(rel)
    if len(heads) != 1 or not re.fullmatch(facts["head"], heads[0]):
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
    mine = START in old
    rest = re.sub(f"(?s){re.escape(START)}.*?{re.escape(END)}", "", old)
    org = identity._org(identity._ld_items(home))
    if "application/ld+json" in rest or (not mine and org and identity._types(org) - {"website"}):
        return person("the page already has structured data, and a second block could contradict it: merge the two by hand")
    new, why = with_identity(old, body)
    if new is None:
        return person(f"in {rel}, {why}")
    what = next(f["what"] for f in made["files"] if f["name"] == "identity.html")
    plan.write(path, new, f"{what}. Check that every profile link in it is yours", _json_ld_of,
               _identity_passes(site, home, snippet), how=snippet)


def _plan_twins(plan, framework, res, made, site):
    if not any(f["name"] == "twins/" for f in made["files"]):
        return
    fw = kit.FRAMEWORKS[framework]
    build, typed = fw["build_dir"], ready.typed(site)
    command = f"marmalade twins --from {shlex.quote(build)} {shlex.quote(typed)}"
    how = (f"When a page changes, run `{command}` and commit what it writes. {fw['after_build']}" if build == "." else
           f"Run `{command}` after every build. {fw['after_build']}")
    plan.leave("Markdown twins", "they are made from the built pages, and this version does not change the build", how)


# --- running it ----------------------------------------------------------------------------------------------------

def _put(item):
    """Write one planned file, after looking at it once more. An existing file is swapped in whole, so it is never half written."""
    path = item["path"]
    why = unsafe(item["base"], path)
    if why or (item["old"] is None and os.path.lexists(path)) or (item["old"] is not None and _read(path) != item["old"]):
        raise FixError(f"{item['name']} changed while this ran ({why or 'it is not as it was'}), so it was not written.")
    path.parent.mkdir(parents=True, exist_ok=True)
    data = item["text"].encode("utf-8")
    if item["old"] is None:
        with open(path, "xb") as f:
            f.write(data)
        return
    handle, temp = tempfile.mkstemp(dir=path.parent, prefix=".marmalade-")
    try:
        with os.fdopen(handle, "wb") as f:
            f.write(data)
        shutil.copymode(path, temp)
        os.replace(temp, path)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)


def _diff(item):
    return "".join(line if line.endswith("\n") else line + "\n" for line in difflib.unified_diff(
        item["old"].splitlines(keepends=True), item["text"].splitlines(keepends=True), item["name"], item["name"])).replace("\r", "")


def _undo(plan, branch, previous, restorable):
    """The commands, or steps, that take back what was written."""
    new = [w["name"] for w in plan.writes if w["old"] is None]
    changed = [w["name"] for w in plan.writes if w["old"] is not None]
    git = "git" if Path.cwd().resolve() == plan.repo else f"git -C {shlex.quote(str(plan.repo))}"
    listed = lambda names: " ".join(map(shlex.quote, names))
    out = []
    if branch:
        if changed:
            out.append(f"{git} restore -- {listed(changed)}")
        if new:
            out.append(f"{git} clean -f -- {listed(new)}")
        back = f"{git} switch -" if previous else f"{git} switch --detach HEAD"
        return out + [back, f"{git} branch -D {shlex.quote(branch)}"]
    if [n for n in changed if n in restorable]:
        out.append(f"{git} restore -- {listed([n for n in changed if n in restorable])}")
    out += [f"In {n}, take out by hand the lines marked + in its diff and put back the ones marked -" for n in changed if n not in restorable]
    if new:
        out.append(f"Delete these files: {listed(new)}")
    return out


def run(site, repo=".", get=None, branch=BRANCH, no_branch=False, dry_run=False, training="keep", key=None):
    """Put the fixes for `site` into the code in `repo` -> what was done, as a dict for `text` or --json. Raises FixError
    when it cannot run. `key` is the IndexNow key a project already has; one found in the repository wins."""
    get = get or research._get
    repo = Path(repo)
    if not repo.is_dir():
        raise FixError(f"There is no folder {repo}.")
    repo = repo.resolve()
    found = recognise(repo)
    framework = found["framework"]
    top = _top(repo)
    if top is not None and (not repo.is_relative_to(top) or (top != repo and not (_git(repo, "ls-files", "-z", "--", ".") or
                                                                                 subprocess.CompletedProcess([], 1, "")).stdout)):
        top = None          # a folder git does not track, inside some other repository (a home folder kept in git, say)
    if not no_branch:
        _check_name(repo, branch)
    files = _walk(repo, framework)
    res = research.audit_site(site, get=get)
    now = ready.score(res)
    if now is None:
        why = next((d for _, d in res.values()), "the site could not be read")
        raise FixError(f"Nothing was written. {why.removeprefix('could not check: ')}.")
    root, unsure = _root_folder(repo, files, framework)
    plan = _Plan(repo, top)
    with tempfile.TemporaryDirectory() as tmp:
        drafts = Path(tmp).resolve()
        kept = fixkit._old_key(root) if root is not None and root.is_dir() and unsafe(repo, root / "key.txt") is None else None
        key = key if indexnow.valid_key(key) else None          # it becomes a file name
        made = fixkit.write(site, res, drafts, get=get, repo=repo, training=training, key=kept or key)
        status, home = get(f"https://{site}".rstrip("/") + "/")
        home = home if status == 200 else ""
        _plan_robots(plan, files, framework, root, unsure, made, res, training, site, get)
        _plan_root_files(plan, files, framework, root, unsure, made, drafts)
        _plan_identity(plan, files, framework, made, drafts, res, site, home)
        _plan_gate(plan, made, drafts, site)
        _plan_twins(plan, framework, res, made, site)
    planned = {f["name"] for f in made["files"]}
    for item in made["manual"]:
        # robots.txt was planned from the repository's own file, so the kit's word that it had no draft may not hold
        if fixkit.DRAFTED.get(item["key"]) == "robots.txt" and any(w["path"].name == "robots.txt" for w in plan.writes):
            continue
        if fixkit.DRAFTED.get(item["key"]) not in planned:
            plan.leave(item["label"], item["detail"], item["how"])

    blockers, previous, restorable = [], None, set()
    if plan.writes and not no_branch:
        blocker = _blocker(top, repo, branch)
        if blocker:
            blockers.append(blocker)
            if not dry_run:
                raise FixError(blocker)
        head = _git(repo, "symbolic-ref", "--short", "-q", "HEAD")
        previous = head.stdout.strip() if _ok(head) else None
    if top is not None:
        for w in plan.writes:
            state = _git(top, "status", "--porcelain", "--untracked-files=all", "--", str(w["path"]))
            if w["old"] is not None and _ok(state) and not state.stdout.strip():
                restorable.add(w["name"])

    if not dry_run and plan.writes:
        if not no_branch:
            made_branch = _git(top, "checkout", "-q", "-b", branch, "--")
            if not _ok(made_branch):
                raise FixError(f"git could not make the branch {branch}: {(made_branch.stderr.strip() if made_branch else 'git did not run')}")
        written = []
        try:
            for w in plan.writes:
                _put(w)
                written.append(w["name"])
                if not w["check"](_read(w["path"]) or ""):
                    raise FixError(f"{w['name']} was written but does not pass its check: read it before you commit it.")
        except OSError as err:
            raise FixError(f"Could not write {plan.writes[len(written)]['name']}: {err.strerror or err}. "
                           f"Already written: {', '.join(written) or 'nothing'}.")

    passes = plan.passes.union(*(w["passes"] for w in plan.writes))
    after = {k: (True, "after this change") if k in passes and ok is False else (ok, detail) for k, (ok, detail) in res.items()}
    result = {"site": site, "repo": str(repo), "framework": framework, "evidence": found["evidence"], "dry_run": dry_run,
              "branch": branch if plan.writes and not no_branch else None,
              "written": [{"path": w["name"], "new": w["old"] is None, "fixes": w["fixes"],
                           **({"content": w["text"]} if w["old"] is None else {"diff": _diff(w)})} for w in plan.writes],
              "already": plan.already, "left": plan.left, "blockers": blockers,
              "score": {"now": now["score"], "expected": ready.score(after)["score"], "expected_is_estimate": True},
              "next": [], "undo": [], "indexnow_key": made["indexnow_key"]}
    if plan.writes:
        names = " ".join(shlex.quote(w["name"]) for w in plan.writes)
        deploy = f"marmalade audit {shlex.quote(ready.typed(site))}"
        if top is not None:
            result["next"] = [f"git add -- {names}", "git diff --staged", 'git commit -m "Let AI bots read the site"',
                              "open a pull request", f"after the deploy: {deploy}"]
        else:
            result["next"] = ["read each file", "publish the site", f"then: {deploy}"]
        result["undo"] = _undo(plan, result["branch"], previous, restorable)
    return result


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
    label = kit.FRAMEWORKS[result["framework"]]["label"]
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
    if result["next"] and not dry:
        out += ["", "Next:"] + [f"  {x}" for x in result["next"]]
        out += ["", "To undo, before you run `git add`:" if result["branch"] else "To undo:"] + [f"  {x}" for x in result["undo"]]
    return _plain("\n".join(out))
