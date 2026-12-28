"""Which packages the stored answers install or import. A coding agent that names a package has mentioned it; one
that writes the install command or the import line has picked it. Read from stored answers: free."""
import re
import sys
import textwrap

from . import metrics
from .engines import ENGINES, surface

_COMMAND = re.compile(
    r"(?<![\w.\-/])(?:uv\s+pip\s+install|uv\s+tool\s+(?:install|run)|pip3?\s+install|uv\s+add|uvx|pipx\s+(?:install|run)|poetry\s+add|"
    r"conda\s+install|npm\s+(?:install|add|i)|pnpm\s+(?:add|install|i|dlx)|yarn\s+(?:global\s+add|add|dlx)|bun\s+(?:add|install|i)|bunx|npx|"
    r"cargo\s+(?:add|install)|go\s+(?:get|install)|brew\s+install|gem\s+install|composer\s+require|"
    r"dotnet\s+add\s+package|docker\s+pull)(?![\w\-])")
_RUNS = ("uvx", "npx", "bunx", "pipx run", "uv tool run", "pnpm dlx", "yarn dlx")   # one package; what follows is that program's own input
_VALUE_FLAGS = {"-c", "-e", "-n", "-r", "-t", "-F", "-v", "--features", "--index-url", "--extra-index-url", "--registry", "--version", "--tag",
                "--filter", "--workspace", "--group", "--extras", "--python", "--requirement", "--channel", "--name", "--editable",
                "--constraint", "--target", "--prefix", "--path", "--git", "--rev", "--branch", "--manifest-path"}
_PROMPT = re.compile(r"^(?:\s*(?:[-*+>]|\d+\.|\$|!|%|>>>|sudo)(?=\s|pip|npm)\s*|\s*[!%])*\s*")
_MODULE = r"[A-Za-z_][\w.]*(?:\s+as\s+\w+)?"
_END = r"\s*(?:$|[;#]|//)"
_PY_IMPORT = re.compile(rf"import\s+({_MODULE}(?:\s*,\s*{_MODULE})*){_END}")
_FROM = re.compile(r"from\s+([A-Za-z_][\w.]*)\s+import\b")
_WHOLE_FROM = re.compile(rf"from\s+[\w.]+\s+import\s+(?:\(|\*|{_MODULE}(?:\s*,\s*{_MODULE})*,?){_END}")   # a `from` line in running text must be one
_RUST = re.compile(r"(?:pub\s+)?use\s+(\w+)::")
_USING = re.compile(r"using\s+([A-Za-z_][\w.]*(?:\s*,\s*[A-Za-z_][\w.]*)*)\s*(?:$|[;:#])")
_QUOTED = (re.compile(r"""(?<![\w.])require\(\s*["']([^"']+)["']\s*\)"""),
           re.compile(r"""^(?:import\s+(?:[\w$*{},\s]*?\bfrom\s+)?|\}\s*from\s+)["']([^"']+)["']"""))

_ARGUED = re.compile(r"(?:\s+-\S+)*\s+[\w.\-]+\s+(?:add|init|run|install)\s+\S*[\w][\-/@]\w")
# A package name as a registry would take it: no spaces, no path, no address.
_NAME = re.compile(r"(?:github:)?@?[A-Za-z0-9_][\w.+\-]*(?:/[\w.+\-]+)*", re.ASCII)
_FILES = (".txt", ".whl", ".gz", ".tgz", ".zip", ".json", ".toml", ".yaml", ".yml", ".lock", ".py", ".md", ".sh")
_PLACEHOLDERS = {"package", "package-name", "package_name", "packagename", "pkg", "name", "my-package", "my-app", "my-project", "xxx"}
# Words that follow "npx" or "pip install" in a sentence about the command and are no package.
_WORDS = set("a an and are as at be but by can command commands directly docs errors fails first for from globally guide here if in inside instead "
             "instructions into is it its locally may no not now of on one only or package packages script setup so steps support supports that the "
             "then these this those to use using via was when where which will with without works wrapper you your".split())
_ENGLISH = ("-based", "-liner", "-style", "-only", "-like", "-free", "-install", "-config", "-command")
# Imports that pick nothing: what ships with the language, and the names people give their own modules.
_OWN_CODE = set("app apps src lib utils util helpers config settings models model schemas main db database components services routes api core "
                "common types client server tools scripts tests myapp my_app yourapp mymodule my_module mypackage".split())
_BUILTIN = {
    "python": set(sys.stdlib_module_names) | {"google"},                    # `google` is shared by many packages: it names none
    "quoted": set("assert async_hooks buffer child_process cluster console constants crypto dgram diagnostics_channel dns domain events fs http "
                  "http2 https inspector module net os path perf_hooks process punycode querystring readline repl stream string_decoder sys "
                  "timers tls trace_events tty url util v8 vm wasi worker_threads zlib test bufio bytes context encoding errors flag fmt io log "
                  "math sort strconv strings sync testing time unicode".split()),                                  # Node's own, then Go's
    "rust": {"std", "core", "alloc", "crate", "self", "super"},
    "other": {"System", "Microsoft", "Base", "Core", "Main", "Foundation", "SwiftUI", "UIKit", "Cocoa", "Combine", "java", "javax", "kotlin",
              "android", "androidx", "scala", "com", "org"},
}


def _key(name):
    """A name as a registry compares it: case aside, and for unscoped names "-", "_" and "." are one mark."""
    name = name.lower()
    return name if name.startswith("@") else re.sub(r"[-_.]", "-", name)


def _bare(spec):
    """The package in one argument of a command, without its quotes, brackets, version, extras or image tag."""
    spec = spec.strip("\"'`()*").rstrip(".,;:!?\"'`()*]}")
    scope = "@" if spec.startswith("@") else ""
    spec = re.split(r"[@\[=<>~!^]", spec[len(scope):], maxsplit=1)[0]
    return scope + re.sub(r":[^/:]*$", "", spec)


def _package(word, command):
    """The package a command's argument names, or "" for a path, a file, an address, a placeholder, a name an app cut
    short or a plain word of a sentence."""
    if "://" in word or word.rstrip(")\"'`*,").endswith(("...", "\u2026", "-")) or word.startswith(("git+", ".", "/", "~", "$", "<", "{")):
        return ""
    name = _bare(word)
    if command.startswith("go "):
        name = re.sub(r"/(?:v\d+|\.\.\.)$", "", name)
        if "." not in name.split("/")[0]:                                    # a Go module is a path that starts with a host
            return ""
    low = name.lower()
    if (not _NAME.fullmatch(name) or len(name) > 100 or not re.search("[A-Za-z]", name) or low.endswith(_FILES)
            or low in _PLACEHOLDERS or low in _WORDS or low.startswith(("your-", "your_"))):
        return ""
    return name


def _installed(command, rest, whole):
    """The packages one command installs. whole is False for a command inside a sentence, where only the first
    package is read, so the words after it are not taken for more packages."""
    runs = command in _RUNS
    words = iter(rest.split())
    names, source = [], False
    for word in words:
        if word in ("&&", "||", "|", ";", "&") or word.startswith(("#", ">")):
            break
        if word.startswith("-"):
            flag, _, value = word.partition("=")
            if flag in ("--from", "--with", "--package", "--spec") or (flag == "-p" and command in ("npx", "bunx")):
                names.append(_package(value or next(words, ""), command))
                source = source or flag != "--with"
            elif (flag in _VALUE_FLAGS or (flag == "-p" and runs)) and not value:
                next(words, "")
            continue
        if not (runs and source):
            name = _package(word, command)
            if not name:
                break
            names.append(name)
        if runs or not whole or word.endswith((";", ".", ")")):
            break
    return [n for n in names if n]


def _quoted(path):
    """A quoted import -> the names it could be asked for by, the package first: "pkg/sub" is pkg, "@scope/pkg/sub" is
    @scope/pkg, a Go path keeps its host, owner and repository. [] for a path into your own code or an address."""
    if path.startswith((".", "/", "~", "#", "@/", "node:", "bun:")) or "://" in path or " " in path:
        return []
    parts = path.split("/")
    size = 2 if path.startswith("@") else 3 if "." in parts[0] and len(parts) > 1 else 1
    every = ["/".join(parts[:i]) for i in range(2 if path.startswith("@") else 1, len(parts) + 1)]
    root = "/".join(parts[:size])
    return [root] + [p for p in every if p != root] if _NAME.fullmatch(root) else []


def _imported(code, is_code):
    """(language, names, sure) for each import on this line. names holds the package first, then the longer or shorter
    spellings it could be listed under. sure is False for a bare `import x` in running text."""
    hits = []
    for pattern in _QUOTED:
        hits += [("quoted", _quoted(m.group(1)), True) for m in pattern.finditer(code)]
    for language, pattern in (("python", _PY_IMPORT), ("python", _FROM), ("rust", _RUST), ("other", _USING)):
        match = pattern.match(code)
        if not match or (pattern is _FROM and not is_code and not _WHOLE_FROM.match(code)):
            continue
        for module in match.group(1).split(","):
            parts = module.split()[0].split(".")
            lang = "other" if language == "python" and parts[0] in _BUILTIN["other"] else language
            hits.append((lang, [".".join(parts[:i]) for i in range(1, len(parts) + 1)], is_code or pattern is _FROM))
    return hits


def _pieces(text):
    """(line, code, is_code) for each stretch to read: every line, and every span of inline code on its own."""
    fenced = False
    for line in re.sub(r"\\\r?\n\s*", " ", text).splitlines():
        if line.lstrip().startswith(("```", "~~~")):
            fenced = not fenced
            continue
        if fenced:
            yield line, line, True
            continue
        for span in re.findall(r"`+([^`]+)`+", line):
            yield line, span, True
        yield line, re.sub(r"`+[^`]+`+", " ; ", line), False


def _excerpt(line, needle):
    """The part of a line around what was picked: some apps put a whole answer on one line."""
    line = " ".join(line.split())
    at = max(0, line.find(needle) - 60)
    return line[at:at + 160].strip()


def scan(text, known=()):
    """{key: {"name", "install": n, "import": n, "sure": bool, "line"}} for every package the text installs or imports.
    `known` holds the names from marmalade.toml: they are always packages, and count under the spelling written there.
    sure is False when the only sight of a name is a plain word inside a sentence; board() counts such a name only when
    another answer shows it for certain."""
    mine = {_key(k): k for k in known}
    out = {}

    def add(kind, name, sure, line, needle):
        key = _key(name)
        entry = out.setdefault(key, {"name": mine.get(key, name), "install": 0, "import": 0, "sure": False, "line": _excerpt(line, needle)})
        entry[kind] += 1
        entry["sure"] = entry["sure"] or sure or key in mine

    for line, piece, is_code in _pieces(text):
        code = piece[_PROMPT.match(piece).end():]
        for match in _COMMAND.finditer(code):
            command, rest = " ".join(match.group().split()), code[match.end():]
            words = [w for w in rest.split() if not w.startswith("-")]
            opens = match.start() == 0 and not (len(words) > 1 and words[1].strip(".,:;()").lower() in _WORDS)
            typed = bool(_ARGUED.match(rest))                                 # "name add owner/repo": nobody writes that as a sentence
            for name in _installed(command, rest, is_code or opens):
                marked = bool(re.search(r"[-._/@0-9]", name)) and not name.lower().endswith(_ENGLISH)
                add("install", name, is_code or opens or marked or typed, line, match.group())
        for language, names, sure in _imported(code, is_code):
            if not names:
                continue
            listed = next((n for n in reversed(names) if _key(n) in mine), None)
            root = names[0]
            if not listed and (root in _BUILTIN[language] or root.lower() in _OWN_CODE or root.lower().startswith(("your", "my_"))):
                continue
            add("import", listed or root, sure, line, root)
    return out


def _owners(cfg):
    """{key: (brand name, is it yours)} for every package marmalade.toml names."""
    return {_key(p): (b.name, b.own) for b in cfg.brands for p in b.packages}


def _group(answers, seen, owners):
    """The picks in one set of answers: a row for each package, and for each question what was picked when yours was not."""
    packages, missed, with_picks = {}, {}, 0
    mine = {k for k, (_, own) in owners.items() if own}
    for a, hits in zip(answers, seen):
        with_picks += bool(hits)
        for key, hit in hits.items():
            row = packages.setdefault(key, {"names": {}, "answers": 0, "installed": 0, "imported": 0, "engines": set(), "questions": set(), "example": hit["line"]})
            row["names"][hit["name"]] = row["names"].get(hit["name"], 0) + 1
            row["answers"] += 1
            row["installed"] += bool(hit["install"])
            row["imported"] += bool(hit["import"])
            row["engines"].add(a["engine"])
            row["questions"].add(a["prompt"])
        if hits and mine and not mine & set(hits):
            q = missed.setdefault(a["prompt"], {"answers": 0, "picked": {}})
            q["answers"] += 1
            for key in hits:
                q["picked"][key] = q["picked"].get(key, 0) + 1
    rows = []
    for key, r in packages.items():
        owner, yours = owners.get(key, (None, False))
        rows.append({"package": max(r["names"], key=r["names"].get), "owner": owner, "yours": yours, "answers": r["answers"],
                     "installed": r["installed"], "imported": r["imported"], "engines": sorted(r["engines"]),
                     "questions": len(r["questions"]), "example": r["example"]})
    rows.sort(key=lambda r: (-r["answers"], -r["questions"], r["package"].lower()))
    named = {_key(r["package"]): r for r in rows}
    questions = [{"prompt": prompt, "answers": q["answers"],
                  "picked": [{"package": named[k]["package"], "owner": named[k]["owner"], "answers": n}
                             for k, n in sorted(q["picked"].items(), key=lambda x: (-x[1], x[0]))]}
                 for prompt, q in sorted(missed.items(), key=lambda x: (-x[1]["answers"], x[0]))]
    return {"answers": len(answers), "answers_with_a_pick": with_picks, "engines": sorted({a["engine"] for a in answers}),
            "packages": rows, "missed": questions}


def board(cfg, answers, days=30):
    """The stored answers (metrics.window) -> {"days", "answers", "left_out", "listed", "coding_agents": group, "others":
    group}. A group is {"answers", "answers_with_a_pick", "engines", "packages": [{"package", "owner", "yours", "answers",
    "installed", "imported", "engines", "questions", "example"}], "missed": [{"prompt", "answers", "picked"}]}.
    As with the scores, a question that already names a tracked brand is left out, and so is one that names a listed package."""
    owners = _owners(cfg)
    known = [p for b in cfg.brands for p in b.packages]
    named = re.compile(rf"(?<![\w@/\-])(?:{'|'.join(map(re.escape, known))})(?![\w\-])", re.IGNORECASE) if known else None
    kept = [a for a in metrics.scored(answers, cfg) if not (named and named.search(a["prompt"]))]
    seen = [scan(a["text"] or "", known) for a in kept]
    sure = {key for hits in seen for key, hit in hits.items() if hit["sure"]}
    seen = [{key: hit for key, hit in hits.items() if key in sure} for hits in seen]
    groups = {}
    for label, wanted in (("coding_agents", True), ("others", False)):
        chosen = [(a, hits) for a, hits in zip(kept, seen) if (surface(a["engine"]) == "agent") is wanted]
        groups[label] = _group([a for a, _ in chosen], [h for _, h in chosen], owners)
    return {"days": days, "answers": len(kept), "left_out": len(answers) - len(kept),
            "listed": {b.name: b.packages for b in cfg.brands if b.packages}, "yours_listed": bool(cfg.brand.packages), **groups}


def _label(engine):
    row = ENGINES.get(engine)
    return row["label"] if row else engine


def _counted(n, word):
    return f"{n} {word}{'' if n == 1 else 's'}"


def _wrap(text, indent):
    return textwrap.wrap(text, 98, initial_indent=indent, subsequent_indent=indent + "  ", break_on_hyphens=False)


def text(d, rows=20, questions=10):
    """board() as the terminal shows it: coding agents first, every line under 100 characters."""
    out = [f"Packages the stored answers install or import, last {d['days']} days. Free: nothing is asked."]
    if d["left_out"]:
        out += _wrap(f"{_counted(d['left_out'], 'answer')} to questions that already name a tracked brand or package "
                     f"{'is' if d['left_out'] == 1 else 'are'} left out.", "")
    if not d["answers"]:
        return "\n".join(out + ["", f"No stored answers to read in the last {d['days']} days. `marmalade scan` collects them."])
    for title, group in (("Coding agents", d["coding_agents"]), ("Other engines", d["others"])):
        if not group["answers"]:
            if title == "Coding agents":
                out += ["", "Coding agents: no stored answers, so this does not show what one installs.",
                        "Ask yours with `marmalade scan --engines claude_code`, which runs on your own plan."]
            continue
        verbs = "installs or imports" if group["answers_with_a_pick"] == 1 else "install or import"
        out += [""] + _wrap(f"{title} ({', '.join(map(_label, group['engines']))}): {group['answers_with_a_pick']} of "
                            f"{_counted(group['answers'], 'answer')} {verbs} a package.", "")
        for r in group["packages"][:rows]:
            whose = "  (yours)" if r["yours"] else f"  ({r['owner']})" if r["owner"] else ""
            out += _wrap(f"{r['package']}{whose}", "  ")
            out += _wrap(f"{_counted(r['answers'], 'answer')} on {_counted(r['questions'], 'question')}: {', '.join(map(_label, r['engines']))}", "      ")
        if len(group["packages"]) > rows:
            out.append(f"  and {len(group['packages']) - rows} more: `marmalade picks --json` lists them all.")
        if group["missed"]:
            out += ["", "  Picked when yours was not:"]
            for q in group["missed"][:questions]:
                out += _wrap(f"\"{q['prompt']}\" ({_counted(q['answers'], 'answer')})", "    ")
                out += _wrap(", ".join(f"{p['package']} {p['answers']}" for p in q["picked"][:6]), "      ")
            if len(group["missed"]) > questions:
                out.append(f"    and {_counted(len(group['missed']) - questions, 'more question')} in --json.")
    if not d["listed"]:
        out += ["", "To mark which packages are yours and your competitors', add them to marmalade.toml:",
                '  under [brand]:               packages = ["your-package"]',
                '  under each [[competitor]]:   packages = ["their-package"]']
    elif not d["yours_listed"]:
        out += ["", 'Add packages = ["your-package"] under [brand] to see what was picked when yours was not.']
    return "\n".join(out)
