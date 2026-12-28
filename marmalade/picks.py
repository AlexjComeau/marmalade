"""Which packages the stored answers install or import. A coding agent that names a package has mentioned it; one
that writes the install command or the import line has picked it. A shape that could mean something else is left
out: a missed pick is a smaller fault than a false one. Read from stored answers: free."""
import re
import sys
import textwrap

from . import metrics
from .engines import ENGINES, surface

# The tool a command starts with, also when written as a path into an environment ("./venv/bin/pip").
_TOOL = re.compile(r"(?<![\w.\-/\\@])(?:(?:[\w.~\-]*[/\\])*(?:bin|Scripts)[/\\])?(pip(?:3(?:\.\d+)?)?|uvx|uv|pipx|poetry|conda|mamba|micromamba|npm|"
                   r"pnpm|yarn|bunx|bun|npx|cargo|go|brew|gem|composer|dotnet|docker)(?![\w\-./\\:])")
_VERBS = {"pip": ("install",), "uvx": (), "uv": ("pip install", "tool install", "tool run", "add"), "pipx": ("install", "run"), "poetry": ("add",),
          "conda": ("install",), "npm": ("install", "add", "i"), "pnpm": ("add", "install", "i", "dlx"), "yarn": ("global add", "add", "dlx"),
          "bun": ("add", "install", "i"), "bunx": (), "npx": (), "cargo": ("add", "install"), "go": ("get", "install"), "brew": ("install",),
          "gem": ("install",), "composer": ("require",), "dotnet": ("add package",), "docker": ("pull",)}
# The registry a tool installs from. Names are compared the way that registry compares them.
_REGISTRY = {"pip": "pypi", "uv": "pypi", "uvx": "pypi", "pipx": "pypi", "poetry": "pypi", "conda": "pypi", "npm": "npm", "pnpm": "npm", "yarn": "npm",
             "bun": "npm", "bunx": "npm", "npx": "npm"}
_FOLDED = ("pypi", "cargo")        # the registries where "-", "_" and "." are one mark
_RUNS = ("uvx", "npx", "bunx", "pipx run", "uv tool run", "pnpm dlx", "yarn dlx")   # one package; what follows is that program's own input
# A flag that names the package to fetch, apart from the program to run.
_SOURCES = {**dict.fromkeys(("npx", "bunx", "pnpm dlx", "yarn dlx"), ("-p", "--package")), **dict.fromkeys(("uvx", "uv tool run"), ("--from", "--with")),
            "uv tool install": ("--from", "--with"), "pipx run": ("--spec",)}

# The flags of each tool that take the next word as their value.
_PIP_VALUES = ("-r -c -e -t -i -f -C --requirement --constraint --editable --target --index-url --extra-index-url --find-links --trusted-host "
               "--only-binary --no-binary --platform --python-version --implementation --abi --prefix --root --src --proxy --cache-dir --log "
               "--timeout --retries --upgrade-strategy --progress-bar --config-settings --report --cert --client-cert --python --index "
               "--default-index --index-strategy --directory --project")
_UV_VALUES = "-r -c -p -i -f --requirements --constraints --python --index --default-index --index-url --extra-index-url --find-links --directory --project"
_JS_VALUES = "--registry --cache --userconfig --loglevel --otp --tag"
_VALUES = {
    "pip": _PIP_VALUES, "uv pip install": _PIP_VALUES + " -p",
    "uv add": _UV_VALUES + " -m --marker --group --optional --extra --tag --rev --branch --package --script --bounds",
    "uv tool install": _UV_VALUES + " --with-editable --with-requirements", "uv tool run": _UV_VALUES + " --with-editable --with-requirements --env-file",
    "uvx": _UV_VALUES + " --with-editable --with-requirements --env-file",
    "pipx install": "--python --pip-args --index-url -i --suffix --preinstall", "pipx run": "--python --pip-args --index-url -i",
    "poetry add": "-G --group -E --extras -P --project -C --directory --source --python --platform --markers --optional",
    "conda install": "-n --name -p --prefix -c --channel --file --solver",
    "npm": _JS_VALUES + " -w --workspace --prefix -C --omit --include --install-strategy --before",
    "pnpm": _JS_VALUES + " -F --filter --filter-prod -C --dir --reporter", "yarn": _JS_VALUES + " --cwd --cache-folder --modules-folder --mutex",
    "bun": _JS_VALUES + " --cwd --filter --config --cache-dir", "npx": _JS_VALUES + " -c --call --prefix -w --workspace --node-options",
    "bunx": _JS_VALUES, "cargo": "-p --package -F --features -j --jobs -Z --version --vers --git --branch --tag --rev --path --registry --index --root "
                                 "--target --target-dir --manifest-path --profile --rename --config --color --bin --example",
    "go": "-C -tags -mod -modfile -ldflags -gcflags -o", "brew": "--appdir --language",
    "gem": "-v --version -i --install-dir -n --bindir -s --source -P --trust-policy --platform",
    "composer": "-d --working-dir", "dotnet": "-v --version -f --framework -s --source --package-directory --project", "docker": "--platform",
}
# The flags that take no value. A flag in neither list may take one, so reading stops at it.
_SWITCHES = set("--upgrade --quiet --yes --global --save --save-dev --save-prod --save-exact --save-optional --save-peer --dev --peer --exact --user "
                "--no-cache-dir --no-cache --no-deps --pre --force-reinstall --force --ignore-installed --break-system-packages --no-build-isolation "
                "--no-input --verbose --silent --locked --frozen --frozen-lockfile --all-features --no-default-features --build --release --cask "
                "--formula --head --HEAD --no-save --legacy-peer-deps --no-audit --no-fund --prefer-offline --offline --system --optional --isolated "
                "--refresh --reinstall --include-deps --no-interaction --with-dependencies --no-scripts --ignore-scripts --prerelease "
                "--workspace-root --latest --production --no-optional --ignore-engines --".split())
_SHORT = set("UqygDSEOPdutvwWfT")

# A word of a command: separators on their own, and quoted text kept whole (a quote inside a word is an apostrophe).
_TOKEN = re.compile(r"""&&|\|\||[;|&]|(?:(?<![^\s=])"[^"]*"|(?<![^\s=])'[^']*'|[^\s;|&])+""")
_PROMPT = re.compile(r"^(?:\s*(?:[-*+>]|\d+\.|\$|!|%|>>>|sudo)(?=\s|pip|npm)\s*|\s*[!%])*\s*")
_LABEL = re.compile(r"[A-Za-z][\w /().+\-]{0,30}:\s+")                        # "Install: npm i x", "Python: pip install x"
_MODULE = r"[A-Za-z_][\w.]*(?:\s+as\s+\w+)?"
_END = r"\s*(?:$|[;#]|//)"
_PY_IMPORT = re.compile(rf"import\s+({_MODULE}(?:\s*,\s*{_MODULE})*){_END}")
_FROM = re.compile(r"from\s+([A-Za-z_][\w.]*)\s+import\b")
_WHOLE_FROM = re.compile(rf"from\s+[\w.]+\s+import\s+(?:\(|\*|{_MODULE}(?:\s*,\s*{_MODULE})*,?){_END}")   # a `from` line in running text must be one
_RUST = re.compile(r"(?:pub\s+)?use\s+(\w+)::")
_USING = re.compile(r"using\s+([A-Za-z_][\w.]*(?:\s*,\s*[A-Za-z_][\w.]*)*)\s*(?:$|[;:#])")
_REQUIRE = re.compile(r"""(?<![\w.])(?:require|import)\(\s*["']([^"']+)["']\s*\)""")                      # require("x") and import("x")
_STATIC = re.compile(r"""(?:^|;)\s*(?:(?:import|export)\s+(?:type\s+)?[\w$*{},\s]*?\bfrom\s*|\}\s*from\s*)["']([^"']+)["']""")
_BARE = re.compile(r"""(?:^|;)\s*import\s*(["'])([^"']+)\1""")                  # JavaScript's side effect import, and Go's

_ARGUED = re.compile(r"(?:\s+-\S+)*\s+[\w.\-]+\s+(?:add|init|run|install)\s+\S*[\w][\-/@]\w")
_SUBCOMMANDS = {"add", "audit", "build", "check", "create", "dev", "init", "install", "login", "mcp", "run", "scan", "serve", "setup", "start"}
# A package name as a registry would take it: no spaces, no path, no address.
_NAME = re.compile(r"(?:github:)?@?[A-Za-z0-9_][\w.+\-]*(?:/[\w.+\-]+)*", re.ASCII)
_FILES = (".txt", ".whl", ".gz", ".tgz", ".zip", ".json", ".toml", ".yaml", ".yml", ".lock", ".py", ".md", ".sh")
_PLACEHOLDERS = {"package", "package-name", "package_name", "packagename", "pkg", "name", "my-package", "my-app", "my-project", "xxx"}
# Words that follow "npx" or "pip install" in a sentence about the command and are no package.
_WORDS = set("a adds again also an and are as at be breaks but by can command commands completes directly docs error errors fail failed failing fails "
             "finishes first for from gets gives globally guide hangs here if in includes inside installs instead instructions into is it its locally may "
             "needs no not now of on one only or package packages requires runs script setup so steps succeeded succeeds support supports that the then "
             "these this those to too use using via was when where which will with without working works wrapper you your".split())
_ENGLISH = ("-based", "-friendly", "-free", "-install", "-level", "-like", "-liner", "-config", "-command", "-only", "-ready", "-side", "-style",
            "-term", "-time", "-wide")
# Setting up the installer itself is how a set of steps begins, not a choice of package.
_PIP_ITSELF = {"pip", "setuptools", "wheel"}
_JS_ITSELF = {"npm", "pnpm", "yarn"}

# What ships with each language, and so picks nothing.
# Python: sys.stdlib_module_names of the running interpreter, plus the modules 3.12 and 3.13 removed (PEP 594 and the
# "What's New" pages) and the ones 3.14 added, so old and new code read the same on any interpreter. `google` is
# shared by many packages and names none of them.
_PYTHON = set(sys.stdlib_module_names) | set(
    "aifc annotationlib asynchat asyncore audioop cgi cgitb chunk compression crypt distutils google imghdr imp lib2to3 mailcap msilib nis nntplib "
    "ossaudiodev pipes smtpd sndhdr spwd sunau telnetlib uu xdrlib".split())
# Node: `require("module").builtinModules` of Node 20.10, without the "_" and subpath entries. Later additions
# (node:sqlite, node:test, node:sea) exist only under "node:", which is skipped anyway. `bun` and `vscode` are
# handed to a program by what runs it.
_NODE = set("assert async_hooks buffer child_process cluster console constants crypto dgram diagnostics_channel dns domain events fs http http2 https "
            "inspector module net os path perf_hooks process punycode querystring readline repl stream string_decoder sys timers tls trace_events "
            "tty url util v8 vm wasi worker_threads zlib bun vscode".split())
# Go: the first part of every standard library path on pkg.go.dev/std for go1.27.5, plus cgo's "C".
_GO = set("C archive bufio builtin bytes cmp compress container context crypto database debug embed encoding errors expvar flag fmt go hash html image "
          "index internal io iter log maps math mime net os path plugin reflect regexp runtime simd slices sort strconv strings structs sync syscall "
          "testing text time unicode unique unsafe uuid weak".split())
# Rust's own crates and path words; the system namespaces and roots of C#, Java, Kotlin, Scala, Swift, Julia and C++.
_BUILTIN = {
    "pypi": _PYTHON,
    "npm": _NODE,
    "cargo": {"std", "core", "alloc", "crate", "self", "super"},
    "other": {"System", "Microsoft", "Base", "Core", "Main", "Foundation", "SwiftUI", "UIKit", "Cocoa", "Combine", "java", "javax", "jakarta", "kotlin",
              "android", "androidx", "scala", "com", "org", "net", "dev", "software", "lombok", "std"},
}
# The names people give their own modules in an example.
_OWN_CODE = set("actions admin agent agents app apps auth bot celery_app celeryconfig client common components config constants core crud data database db "
                "dependencies example examples exceptions extensions forms functions handlers helpers hooks lib logger main middleware models model module "
                "mymodule my_module myapp my_app myproject my_project mypackage mysite pages project prompts routers routes schemas serializers server "
                "services settings shared src store stores styles tasks test tests tools types urls utils util views worker yourapp".split())
_ALIASES = {"@app", "@assets", "@components", "@config", "@hooks", "@lib", "@pages", "@server", "@services", "@shared", "@src", "@store", "@styles",
            "@utils"}                                                         # the folders TypeScript projects give their own code
# Python modules whose package is installed under another name; the first is used when the answer installs none.
_INSTALLED_AS = {"Bio": ("biopython",), "Crypto": ("pycryptodome",), "OpenSSL": ("pyopenssl",), "PIL": ("pillow",), "attr": ("attrs",),
                 "bs4": ("beautifulsoup4",), "cv2": ("opencv-python", "opencv-python-headless"), "dateutil": ("python-dateutil",),
                 "discord": ("discord.py",), "docx": ("python-docx",), "dotenv": ("python-dotenv",), "fitz": ("pymupdf",), "github": ("pygithub",),
                 "jwt": ("pyjwt",), "magic": ("python-magic",), "multipart": ("python-multipart",), "pptx": ("python-pptx",),
                 "psycopg2": ("psycopg2", "psycopg2-binary"), "serial": ("pyserial",), "skimage": ("scikit-image",), "sklearn": ("scikit-learn",),
                 "slugify": ("python-slugify",), "telegram": ("python-telegram-bot",), "yaml": ("pyyaml",), "zmq": ("pyzmq",)}


def _fold(name):
    return re.sub(r"[-_.]", "-", name.lower())


def _key(name, registry):
    """A name as its registry compares it: case aside, and on PyPI and crates.io "-", "_" and "." are one mark."""
    return _fold(name) if registry in _FOLDED and not name.startswith("@") else name.lower()


def _listed(name, registry, known):
    """The spelling marmalade.toml lists this package under, or None."""
    return next((k for k in known if k.lower() == name.lower() or _key(k, registry) == _key(name, registry)), None)


def _bare(spec):
    """The package in one argument of a command, without its quotes, brackets, version, extras or image tag."""
    spec = spec.strip("\"'`()*").rstrip(".,;:!?\"'`()*]}")
    scope = "@" if spec.startswith("@") else ""
    spec = re.split(r"[@\[=<>~!^]", spec[len(scope):], maxsplit=1)[0]
    return scope + re.sub(r":[^/:]*$", "", spec)


def _package(word, command):
    """The package a command's argument names, or "" for a path, a file, an address, a placeholder, a name an app cut
    short or a plain word of a sentence."""
    word = word.strip("\"'")
    if word.endswith(":") or "://" in word or word.rstrip(")\"'`*,").endswith(("...", "\u2026", "-")) or word.startswith(("git+", ".", "/", "~", "$", "<", "{")):
        return ""
    name = _bare(word)
    if command.startswith("go "):
        name = re.sub(r"(?:/cmd/.+|/v\d+|/\.\.\.)$", "", name)               # a program or a major version of a module is that module
        if "." not in name.split("/")[0]:                                    # a Go module is a path that starts with a host
            return ""
    low = name.lower()
    # Only some registries have "/" in a name. Elsewhere it is a repository or a folder, unless "@scope/" or "github:".
    if "/" in name and command.split()[0] not in ("go", "composer", "docker", "brew") and not name.startswith(("@", "github:")):
        return ""
    if (not _NAME.fullmatch(name) or len(name) > 100 or not re.search("[A-Za-z]", name) or low.endswith(_FILES)
            or low in _PLACEHOLDERS or low in _WORDS or low.startswith(("your-", "your_"))):
        return ""
    return name


def _words(code, at):
    """(word, start, end) for each word of a command from `at` on."""
    for m in _TOKEN.finditer(code, at):
        yield m.group(), m.start(), m.end()


def _takes(command):
    """The value flags of a command ("npm install" uses npm's)."""
    return _VALUES.get(command, _VALUES.get(command.split()[0], "")).split()


def _command(code, tool, at):
    """The command that starts with this tool ("npm install", "npx") and where its arguments begin, or None. Flags
    and a yarn workspace may stand between the tool and its verb."""
    tool = "pip" if tool.startswith("pip") and tool != "pipx" else "conda" if tool.endswith("mamba") else tool
    if not code[at:at + 1].isspace():
        return None
    if not _VERBS[tool]:
        return tool, at
    words, seen = _words(code, at), []
    values = set(_takes(tool)) | ({"-n", "--name", "-p", "--prefix"} if tool == "conda" else set())
    for word, _, end in words:
        if word.startswith("-") or (tool == "cargo" and word.startswith("+")):
            if word in values:
                next(words, None)
            continue
        if tool == "yarn" and word == "workspace" and not seen:
            next(words, None)
            continue
        if tool == "dotnet" and seen == ["add"] and word != "package" and word.endswith("proj"):
            continue
        seen.append(word)
        verb = " ".join(seen)
        if verb in _VERBS[tool]:
            return f"{tool} {verb}", end
        if not any(v.startswith(verb + " ") for v in _VERBS[tool]):
            break
    return None


def _installed(command, code, at):
    """The arguments of one command: ([(package, where it ends)], the words that could be packages or follow them)."""
    runs = command in _RUNS
    words = _words(code, at)
    names, plain, source, last = [], [], False, None
    values, sources = set(_takes(command)), _SOURCES.get(command, ())
    reading = True
    for word, start, end in words:
        if word in ("&&", "||", "|", ";", "&", "-", "\u2013", "\u2014") or word.startswith(("#", ">", "<!", "(", "2>", "`")):
            break
        if last is not None and names and (start - last >= 2 or "\t" in code[last:start]):      # a gap starts a note beside the command
            break
        last = end
        if word.startswith("-"):
            flag, eq, value = word.partition("=")
            if flag in sources:
                if not eq:
                    value, _, end = next(words, ("", 0, end))
                    last = end
                names.append((_package(value, command), end))
                source = source or flag != "--with"
            elif flag in values:
                if not eq:
                    last = next(words, ("", 0, last))[2]
            elif not (eq or flag in _SWITCHES or (not flag.startswith("--") and set(flag[1:]) <= _SHORT)):
                break                                                                          # it may take the next word
            continue
        plain.append(word)
        if reading and not (runs and source):
            name = _package(word, command)
            if not name:
                reading = False
            elif not ((command.startswith(("pip ", "uv pip")) and name.lower() in _PIP_ITSELF)
                      or (_REGISTRY.get(command.split()[0]) == "npm" and name.lower() in _JS_ITSELF)):
                names.append((name, end))
        if runs:
            reading = False
        if len(plain) >= 100 or (not reading and len(plain) > 1):           # no command has more; a line of thousands stays quick
            break
        if word.endswith((";", ".", ":", ")")):
            break
    return [(n, end) for n, end in names if n], plain


def _quoted(path, bare_double):
    """A quoted import -> (registry, the names it could be asked for by, the package first): "pkg/sub" is pkg,
    "@scope/pkg/sub" is @scope/pkg, a Go path keeps its host, owner and repository. None for a path into your own code,
    what ships with the language, an address, or a "node:" or "bun:" built-in: none is a registry name. bare_double is True for `import "x"`, which is also how Go writes it."""
    parts = path.split("/")
    hosted = "." in parts[0] and len(parts) > 1
    size = 2 if path.startswith("@") else 3 if hosted else 1
    every = ["/".join(parts[:i]) for i in range(2 if path.startswith("@") else 1, len(parts) + 1)]
    root = "/".join(parts[:size])
    if not _NAME.fullmatch(root):
        return None
    scoped = path.startswith("@") and (parts[0] in _ALIASES or root != root.lower())      # npm's new names have no capitals
    ships = not hosted and (parts[0] in _NODE or (bare_double and parts[0] in _GO))
    return "go" if hosted else "npm", [root] + [p for p in every if p != root], scoped or ships


def _imported(code, is_code):
    """(registry, names, ships, sure, where it ends) for each import on this line. names holds the package first, then
    the longer or shorter spellings it could be listed under. sure is False for a bare `import x` in running text."""
    hits = []
    for pattern in (_REQUIRE, _STATIC, _BARE):
        for m in pattern.finditer(code):
            found = _quoted(m.group(m.lastindex), pattern is _BARE and m.group(1) == '"')
            # In running text an import statement ends its line: "import data from "x" into your sheet" is a sentence.
            if found and (is_code or pattern is _REQUIRE or not code[m.end():].strip() or code[m.end():].lstrip().startswith((";", "//"))):
                hits.append((found[0], found[1], found[2], True, m.end()))
    at = 0
    for part in code.split(";"):                                             # `import a; import b` is two imports
        start = at + len(part) - len(part.lstrip())
        at += len(part) + 1
        stretch = code[start:]
        for registry, pattern in (("pypi", _PY_IMPORT), ("pypi", _FROM), ("cargo", _RUST), ("other", _USING)):
            match = pattern.match(stretch)
            if not match or (pattern is _FROM and not is_code and not _WHOLE_FROM.match(stretch)):
                continue
            for module in match.group(1).split(","):
                pieces = module.split()[0].split(".")
                reg = "other" if registry == "pypi" and pieces[0] in _BUILTIN["other"] else registry
                # "import a.b.Class" and "import a.b;" are how Java and Kotlin write it, and their roots name no package.
                java = pattern is _PY_IMPORT and len(pieces) > 1 and (pieces[-1][:1].isupper() or pieces[-1] == "_" or code[at - 1:at] == ";")
                names = [".".join(pieces[:i]) for i in range(1, len(pieces) + 1)]
                hits.append((reg, names, java, is_code or pattern is _FROM, start + match.end()))
    return hits


def _code_line(line, state):
    """What of a line inside a fence is code: "" in a comment or a docstring, and without the comment after it."""
    bare = line.strip()
    if state["until"]:
        if state["until"] in bare and (state["until"] != '"""' and state["until"] != "\'\'\'" or bare.count(state["until"]) % 2):
            state["until"] = ""
        return ""
    for opens, closes in (("/*", "*/"), ("{/*", "*/"), ("<!--", "-->")):
        if bare.startswith(opens):
            state["until"] = "" if closes in bare else closes
            return ""
    for quotes in ('"""', "\'\'\'"):
        if quotes in bare:
            if bare.count(quotes) % 2:
                state["until"] = quotes
                return line[:line.index(quotes)]
            if bare.startswith(quotes):
                return ""
    if bare.startswith(("#", "//")):
        return ""
    return re.split(r"\s(?://|#|<!--)", line, maxsplit=1)[0]


def _pieces(text):
    """(line, code, where the code starts in the line, is_code) for each stretch to read: every line of code, every
    span of inline code on its own, and every line of running text (a table row cell by cell)."""
    fenced, state = False, {"until": ""}
    for line in re.sub(r"\\\r?\n\s*", " ", text).splitlines():
        if line.lstrip().startswith(("```", "~~~")) and line.count("```") + line.count("~~~") < 2:
            fenced, state = not fenced, {"until": ""}
            continue
        if fenced:
            yield line, _code_line(line, state), 0, True
            continue
        for cell in line.split("|") if line.lstrip().startswith("|") else [line]:
            cell = cell.replace("**", "").replace("__ ", " ").strip()
            if cell.startswith("//"):
                continue
            for span in re.finditer(r"`+([^`]+)`+", cell):
                yield cell, span.group(1), span.start(1), True
            yield cell, re.sub(r"`+[^`]+`+", lambda m: ";".ljust(len(m.group())), cell), 0, False


def _excerpt(line, start, end):
    """The part of a line around what was picked, from the command or import at `start` to the package's end: some
    apps put a whole answer on one line."""
    picked = " ".join(line[start:end].split())
    if len(picked) > 150:                                                    # keep the command's start and the package at its end
        picked = f"{picked[:40]} ... {picked[-100:]}"
    before = " ".join(line[max(0, start - 60):start].split())
    out = f"{before} {picked}".strip()
    return f"{out} {' '.join(line[end:end + 100].split())}"[:max(160, len(out))][-160:].strip()


def scan(text, known=()):
    """{key: {"name", "listed", "install": n, "import": n, "sure": bool, "line"}} for every package the text installs or
    imports. `known` holds the names from marmalade.toml: they are always packages, and count under the spelling written
    there. sure is False when the only sight of a name is a plain word inside a sentence; board() counts such a name
    only when another answer shows it for certain."""
    out = {}

    def add(kind, name, registry, sure, line, start, end):
        listed = _listed(name, registry, known)
        entry = out.setdefault(_key(listed or name, registry), {"name": listed or name, "listed": listed, "install": 0, "import": 0,
                                                               "sure": False, "line": "", "rank": -1})
        entry[kind] += 1
        sure = sure or bool(listed)
        entry["sure"] = entry["sure"] or sure
        rank = 2 * sure + (kind == "install")                                # the example: a sure sight, and a command over an import
        if rank > entry["rank"]:
            entry["rank"], entry["line"] = rank, _excerpt(line, start, end)

    pending = []                                                             # imports wait, so they can join the answer's installs
    for line, piece, offset, is_code in _pieces(text):
        skip = _PROMPT.match(piece).end()
        label = _LABEL.match(piece, skip)
        if label and _TOOL.match(piece, label.end()):
            skip = label.end()
        code, offset = piece[skip:], offset + skip
        done = 0                                                             # "uv pip install" is one command, not uv's and pip's
        for match in _TOOL.finditer(code):
            if match.start() < done:
                continue
            found = _command(code, match.group(1), match.end())
            if not found:
                continue
            command, done = found
            at = done
            names, plain = _installed(command, code, at)
            opens = match.start() == 0 or code[max(0, match.start() - 8):match.start()].rstrip().endswith("&&")
            typed = bool(_ARGUED.match(code, at))                             # "name add owner/repo": nobody writes that as a sentence
            if not (is_code or opens):
                names = names[:1]                                             # the words after it may be a sentence's
            # A program that is run can be handed a subcommand, a path or an address and the line is still a command.
            alone = len(plain) == 1 or (command in _RUNS and len(plain) > 1 and (plain[1] in _SUBCOMMANDS or plain[1].startswith((".", "/", "~", "http"))))
            certain = True
            for name, end in names:
                marked = bool(re.search(r"[-._/@0-9]", name.rstrip("."))) and not name.lower().endswith(_ENGLISH)
                certain = certain and (marked or typed or (opens and alone))  # once one word may be prose, so may the next
                add("install", name, _REGISTRY.get(command.split()[0], command.split()[0]), is_code or certain, line, offset + match.start(), offset + end)
        for registry, names, ships, sure, end in _imported(code, is_code):
            pending.append((registry, names, ships, sure, line, offset, offset + end))
    for registry, names, ships, sure, line, start, end in pending:
        listed = next((n for n in reversed(names) if _listed(n, registry, known)), None)
        root = names[0]
        if not listed:
            if (ships or root in _BUILTIN.get(registry, ()) or root.lower() in _OWN_CODE or root.lower().startswith(("your", "my_"))
                    or (registry == "pypi" and re.search(rf"(?<![\w.]){re.escape(root)}\.py(?!\w)", text))):   # a file the answer writes is its own
                continue
            others = _INSTALLED_AS.get(root) if registry == "pypi" else None
            if others:
                root = next((o for o in others if _key(o, registry) in out), others[0])
        add("import", listed or root, registry, sure, line, start, end)
    return out


def _owners(cfg):
    """{listed package: (brand name, is it yours)} for every package marmalade.toml names."""
    return {p: (b.name, b.own) for b in cfg.brands for p in b.packages}


def _group(answers, seen, owners):
    """The picks in one set of answers: a row for each package, and for each question what was picked when yours was not."""
    packages, missed, with_picks = {}, {}, 0
    mine = any(own for _, own in owners.values())
    for a, hits in zip(answers, seen):
        with_picks += bool(hits)
        for key, hit in hits.items():
            row = packages.setdefault(key, {"names": {}, "listed": None, "answers": 0, "installed": 0, "imported": 0, "engines": set(), "questions": set(),
                                            "example": "", "rank": -1})
            row["listed"] = row["listed"] or hit["listed"]
            if hit["rank"] > row["rank"]:
                row["rank"], row["example"] = hit["rank"], hit["line"]
            row["names"][hit["name"]] = row["names"].get(hit["name"], 0) + 1
            row["answers"] += 1
            row["installed"] += bool(hit["install"])
            row["imported"] += bool(hit["import"])
            row["engines"].add(a["engine"])
            row["questions"].add(a["prompt"])
        if hits and mine and not any(owners.get(hit["listed"], (None, False))[1] for hit in hits.values()):
            q = missed.setdefault(a["prompt"], {"answers": 0, "picked": {}})
            q["answers"] += 1
            for key in hits:
                q["picked"][key] = q["picked"].get(key, 0) + 1
    rows, named = [], {}
    for key, r in packages.items():
        owner, yours = owners.get(r["listed"], (None, False))
        named[key] = {"package": max(r["names"], key=r["names"].get), "owner": owner, "yours": yours, "answers": r["answers"],
                      "installed": r["installed"], "imported": r["imported"], "engines": sorted(r["engines"]),
                      "questions": len(r["questions"]), "example": r["example"]}
        rows.append(named[key])
    rows.sort(key=lambda r: (-r["answers"], -r["questions"], r["package"].lower()))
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
    As with the scores, a question that already names a tracked brand is left out, and so is one that names a listed package.
    A listed package that is one plain word ("core", "search") leaves nothing out by itself: it is also an ordinary word, and a
    question naming your product by it is covered by the brand's name and aliases."""
    owners = _owners(cfg)
    known = [p for b in cfg.brands for p in b.packages]
    marked = [p for p in known if re.search(r"[-._/@0-9]", p)]
    named = re.compile(rf"(?<![\w@/\-])(?:{'|'.join(map(re.escape, marked))})(?![\w\-])", re.IGNORECASE) if marked else None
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
        out += _wrap(f"{_counted(d['left_out'], 'answer')} to questions that already name a tracked brand or a listed package "
                     f"{'is' if d['left_out'] == 1 else 'are'} left out.", "")
    if not d["answers"]:
        if d["left_out"]:
            return "\n".join(out + ["", f"That is every stored answer of the last {d['days']} days, so there is nothing to read."])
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
        if title == "Other engines":
            out.append("These answers are text about packages, not a record of anything installed.")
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
    out += ["", "Read: install commands and import lines. Not requirements files or package.json."]
    if not d["listed"]:
        out += ["", "To mark which packages are yours and your competitors', add them to marmalade.toml:",
                '  under [brand]:               packages = ["your-package"]',
                '  under each [[competitor]]:   packages = ["their-package"]']
    elif not d["yours_listed"]:
        out += ["", 'Add packages = ["your-package"] under [brand] to see what was picked when yours was not.']
    return "\n".join(out)
