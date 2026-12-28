"""Build the MCPB bundle that installs Marmalade's MCP server into Claude's desktop app, with no terminal.

    python3 scripts/mcpb.py                  # writes dist/marmalade-VERSION.mcpb
    python3 scripts/mcpb.py --out PATH       # writes it there instead
    python3 scripts/mcpb.py --check          # exit 1 when the files it is made from are out of step

The format is github.com/modelcontextprotocol/mcpb (MANIFEST.md, manifest version 0.4, server type "uv": the app brings
Python). The bundle carries the package's own files, so it needs nothing from PyPI. Its version, author, license, links,
Python floor and tool list are read from the package and pyproject.toml; the rest is in bundle/.
Entries are sorted, undated and stored without compression, so one commit gives one file on any machine.
Standard library only.
"""
import argparse
import json
import re
import sys
import tomllib
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import marmalade  # noqa: E402
from marmalade import mcp  # noqa: E402

PACKAGE = "marmalade"


def project():
    return tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))


def folder(name, setup):
    """Where a package's files sit in the repository: pyproject.toml may map a package to another folder, as it does for the guides."""
    return ROOT / setup.get("package-dir", {}).get(name, name.replace(".", "/"))


def package_files():
    """The files the wheel holds, from pyproject.toml's packages, their folders and their package data -> {path in the wheel: file}."""
    setup = project()["tool"]["setuptools"]
    found = {}
    for name in setup["packages"]:
        where, inside = folder(name, setup), name.replace(".", "/")
        for pattern in ("*.py", *setup["package-data"].get(name, ())):
            found.update({f"{inside}/{p.relative_to(where).as_posix()}": p for p in where.glob(pattern)})
    return dict(sorted(found.items()))


def summary(text):
    """A tool's first sentence: what the app lists before anything is installed."""
    return re.split(r"\.(?=\s+[A-Z]|$)", text)[0] + "."


def manifest():
    """bundle/manifest.json with everything that is already written down elsewhere filled in."""
    meta = project()["project"]
    repo = meta["urls"]["Homepage"]
    out = json.loads((ROOT / "bundle" / "manifest.json").read_text(encoding="utf-8"))
    out["version"] = marmalade.__version__
    out["author"] = {"name": meta["authors"][0]["name"]}
    out["repository"] = {"type": "git", "url": repo + ".git"}
    out["homepage"] = repo
    out["documentation"] = repo + "/blob/main/docs/desktop.md"
    out["support"] = meta["urls"]["Issues"]
    out["license"] = meta["license"]["text"]
    out["keywords"] = meta["keywords"]
    out["compatibility"]["runtimes"] = {"python": meta["requires-python"]}
    out["tools"] = [{"name": name, "description": summary(spec[0])} for name, spec in mcp.TOOLS.items()]
    out["tools_generated"] = True           # an agency folder adds tools of its own
    out["prompts_generated"] = True         # the server's prompts/list names them
    return out


def contents():
    """-> {name in the bundle: bytes}."""
    pyproject = (ROOT / "bundle" / "project.toml").read_text(encoding="utf-8")
    pyproject = pyproject.replace("@VERSION@", marmalade.__version__).replace("@PYTHON@", project()["project"]["requires-python"])
    out = {"manifest.json": (json.dumps(manifest(), indent=2, ensure_ascii=False) + "\n").encode(),
           "pyproject.toml": pyproject.encode(),
           "src/server.py": (ROOT / "bundle" / "server.py").read_bytes(),
           "LICENSE": (ROOT / "LICENSE").read_bytes()}
    out.update({f"src/{rel}": path.read_bytes() for rel, path in package_files().items()})
    return out


def build(path):
    path = Path(path)
    files = contents()
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w") as z:
        for name in sorted(files):
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.create_system, info.external_attr = 3, 0o100644 << 16      # the same bytes whatever system builds it
            z.writestr(info, files[name])
    return path


def problems():
    """What is out of step -> [message, ...]; empty when a bundle built now would be right."""
    meta = project()
    out = []
    if meta["project"]["version"] != marmalade.__version__:
        out.append(f"pyproject.toml says version {meta['project']['version']}, marmalade/__init__.py says {marmalade.__version__}")
    have = set(package_files())
    for path in sorted((ROOT / PACKAGE).rglob("*")):
        rel = path.relative_to(ROOT).as_posix()
        if path.is_file() and "__pycache__" not in path.parts and not path.name.startswith(".") and rel not in have:
            out.append(f"{rel} is not in pyproject.toml's packages or package-data, so the wheel and the bundle leave it out")
    setup = meta["tool"]["setuptools"]
    for name, patterns in setup["package-data"].items():
        out += [f"package-data {p!r} of {name} matches no file" for p in patterns if not any(folder(name, setup).glob(p))]
    for name in ("manifest.json", "server.py", "project.toml"):
        if not (ROOT / "bundle" / name).is_file():
            out.append(f"bundle/{name} is missing")
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description="Build the desktop bundle (.mcpb).")
    ap.add_argument("--check", action="store_true", help="only check that the files it is made from are in step")
    ap.add_argument("--out", help="where to write it (default: dist/marmalade-VERSION.mcpb)")
    args = ap.parse_args(argv)
    found = problems()
    for line in found:
        print(line)
    if found:
        return 1
    if args.check:
        print("The desktop bundle's sources are in step.")
        return 0
    path = build(args.out or ROOT / "dist" / f"marmalade-{marmalade.__version__}.mcpb")
    print(f"Wrote {path} ({path.stat().st_size:,} bytes, {len(contents())} files)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
