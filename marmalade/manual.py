"""`marmalade docs`: the guides that ship with the installed version, so an agent reads instructions that match the
commands it can run and not a newer or older copy from the web.

The repository's docs/ folder is installed as the package marmalade.docs (pyproject.toml maps the name to the
folder, so there is no second copy in git). AGENTS.md sits at the repository root, outside that folder: the package
holds marmalade/runbook.md, a copy that tests/test_docs_command.py and the wheel check keep identical to it. A source
checkout reads docs/ and AGENTS.md themselves.
"""
import difflib
from pathlib import Path

from . import __version__

PACKAGE = Path(__file__).resolve().parent
RUNBOOK = "runbook"
ALIASES = {"agents": RUNBOOK}
NOT_GUIDES = ("pypi", "README")   # the PyPI page and the index of links. They stay in the wheel: the package is the folder as it is


def checkout(package=PACKAGE):
    """The repository root when this package is run from a source checkout (or an editable install), else None."""
    root = package.parent
    return root if (root / "pyproject.toml").is_file() and (root / "AGENTS.md").is_file() and (root / "docs").is_dir() else None


def files(package=PACKAGE):
    """Every topic -> the file that holds it: the runbook first, then the guides by name."""
    root = checkout(package)
    folder, runbook = (root / "docs", root / "AGENTS.md") if root else (package / "docs", package / "runbook.md")
    found = {RUNBOOK: runbook} if runbook.is_file() else {}
    found.update({p.stem: p for p in sorted(folder.glob("*.md"), key=lambda p: p.name.lower()) if p.stem not in NOT_GUIDES})
    if not found:
        raise SystemExit("This install holds no docs. Read them at https://github.com/AlexjComeau/marmalade/tree/main/docs")
    return found


def version_line(version=__version__):
    return f"These docs are for Marmalade {version}, the version you are running."


def _read(path):
    return path.read_text(encoding="utf-8-sig", errors="replace")


def _title(text, name):
    """The first heading of a guide, else its name."""
    return next((line.lstrip("#").strip() for line in text.splitlines() if line.startswith("#")), name)


def topics():
    return [{"topic": name, "title": _title(_read(path), name)} for name, path in files().items()]


def resolve(wanted):
    """The topic a person or an agent meant: any capitals, with or without .md, or an alias. SystemExit names the closest."""
    known = files()
    by_lower = {name.lower(): name for name in known}
    key = wanted.strip().lower().removesuffix(".md")
    key = ALIASES.get(key, key)
    if key in by_lower:
        return by_lower[key]
    close = difflib.get_close_matches(key, [*by_lower, *ALIASES], n=3, cutoff=0.5) or [n for n in by_lower if key and key in n][:3]
    hint = f" Closest: {', '.join(by_lower.get(c, c) for c in close)}." if close else ""
    raise SystemExit(f"There is no docs topic `{wanted}`.{hint} `marmalade docs` lists them all.")


def topic(wanted):
    name = resolve(wanted)
    text = _read(files()[name])
    return {"version": __version__, "topic": name, "title": _title(text, name), "text": text}


def search(word):
    """The topics whose text holds `word`, any capitals, each with its first matching line and how many lines match."""
    needle = word.strip().lower()
    if not needle:
        raise SystemExit("--search needs a word to look for.")
    matches = []
    for name, path in files().items():
        text = _read(path)
        hits = [(n, line.strip()) for n, line in enumerate(text.splitlines(), 1) if needle in line.lower()]
        if hits:
            matches.append({"topic": name, "title": _title(text, name), "line": hits[0][0], "text": hits[0][1], "count": len(hits)})
    return {"version": __version__, "search": word, "matches": matches}


def command(name=None, word=None):
    """-> (data for --json, the plain read-out)."""
    if word is not None:
        if name:
            raise SystemExit("Give a topic or --search WORD, not both.")
        data = search(word)
        lines = [version_line(), ""]
        if not data["matches"]:
            lines.append(f"No topic holds `{word}`. `marmalade docs` lists the topics.")
        else:
            width = max(len(m["topic"]) for m in data["matches"])
            for m in data["matches"]:
                shown = m["text"] if len(m["text"]) <= 110 else m["text"][:107] + "..."
                more = f" (and {m['count'] - 1} more)" if m["count"] > 1 else ""
                lines.append(f"  {m['topic']:<{width}}  line {m['line']}: {shown}{more}")
            lines += ["", "Read one: marmalade docs TOPIC"]
        return data, "\n".join(lines)
    if name:
        data = topic(name)
        return data, f"{version_line()}\n\n{data['text'].rstrip()}"
    data = {"version": __version__, "topics": topics()}
    width = max(len(t["topic"]) for t in data["topics"])
    lines = [version_line(), ""] + [f"  {t['topic']:<{width}}  {t['title']}" for t in data["topics"]]
    return data, "\n".join(lines + ["", "Read one: marmalade docs TOPIC. Find a word: marmalade docs --search WORD"])


def write_runbook(root=PACKAGE.parent):
    """Copy AGENTS.md into the package, for the person who changes it."""
    (root / "marmalade" / "runbook.md").write_bytes((root / "AGENTS.md").read_bytes())
