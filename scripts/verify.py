"""One command that checks the whole repository: the tests, the generated files, the linters and the built wheel.

    python3 scripts/verify.py                 # everything
    python3 scripts/verify.py --only tests    # one group: tests, drift, lint or wheel
    python3 scripts/verify.py --no-lint       # skip ruff and pyright (they need uvx)

The tests run `python3 -m unittest discover -s tests`. The drift group checks that the generated files
match their source, that server.json carries the package's version and that the desktop bundle's sources are in step.
The lint group runs ruff and pyright through `uvx`, at the versions pinned below, so
nothing is installed into your Python. The wheel group builds the package, installs it into a throwaway
environment outside the repository and runs the command line and the MCP server from there. CI calls the same
groups, so a green run here is a green run there. The exit code is 1 when any step failed. Standard library only.
"""
import argparse
import glob
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PY = sys.executable
RUFF_VERSION = "0.17.6"           # the versions below were run and are green; change them on purpose, not by accident
PYRIGHT_VERSION = "1.1.414"
GROUPS = ("tests", "drift", "lint", "wheel")
SKIP = "skip"


def run(cmd, cwd=ROOT, input=None, timeout=900):
    """Run a command and return (exit code, combined output)."""
    try:
        p = subprocess.run(cmd, cwd=cwd, input=input, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout,
                           env=dict(os.environ, PYTHONIOENCODING="utf-8"))      # read as UTF-8 above, so written as UTF-8 here
    except FileNotFoundError as e:
        return 127, str(e)
    except subprocess.TimeoutExpired:
        return 124, f"timed out after {timeout} seconds"
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def from_command(cmd, timeout=900):
    code, out = run(cmd, timeout=timeout)
    return code == 0, out


def unit_tests():
    # the tests of `fix` start git a few thousand times, and Windows is slow to start a program: about 15 minutes there
    return from_command([PY, "-m", "unittest", "discover", "-s", "tests"], timeout=2400)


def plugin_directory():
    return from_command([PY, "scripts/plugin_directory.py", "--check"])


def commands_doc():
    sys.path.insert(0, str(ROOT))
    from marmalade import cli
    want = cli.reference_markdown() + "\n"
    have = (ROOT / "docs" / "commands.md").read_text(encoding="utf-8")
    if have == want:
        return True, ""
    return False, "docs/commands.md is out of step with COMMANDS in marmalade/cli.py. Regenerate it with the command in CONTRIBUTING.md."


def desktop_bundle():
    return from_command([PY, "scripts/mcpb.py", "--check"])


def server_json():
    version = re.search(r'__version__ = "([^"]+)"', (ROOT / "marmalade" / "__init__.py").read_text(encoding="utf-8")).group(1)
    data = json.loads((ROOT / "server.json").read_text(encoding="utf-8"))
    found = [data["version"], *(p["version"] for p in data["packages"])]
    if set(found) == {version}:
        return True, ""
    return False, f"server.json says version {', '.join(found)} and marmalade/__init__.py says {version}. Make them the same."


def i18n_gaps():
    return from_command([PY, "-m", "marmalade.i18n"])


def uvx_step(args):
    if not shutil.which("uvx"):
        return SKIP, "skipped: uvx not found"
    return from_command(["uvx", *args])


def ruff():
    return uvx_step([f"ruff@{RUFF_VERSION}", "check", "."])


def pyright():
    return uvx_step([f"pyright@{PYRIGHT_VERSION}"])


def build_tool(name, module, script):
    """How to run build or twine: the installed module, else uvx, else nothing."""
    try:                                        # the tool itself, not a folder that happens to be called build
        found = importlib.util.find_spec(module + ".__main__")
    except (ImportError, ValueError):
        found = None
    if found:
        return [PY, "-m", module]
    if shutil.which("uvx"):
        return ["uvx", "--from", name, script]
    return None


def wheel_docs(wheel_file):
    """What is wrong with the docs a wheel carries for `marmalade docs`, or an empty list: every guide in docs/, nothing
    else from that folder, and a copy of AGENTS.md identical to it."""
    with zipfile.ZipFile(wheel_file) as z:
        inside = {n.removeprefix("marmalade/docs/") for n in z.namelist() if n.startswith("marmalade/docs/")}
        runbook = z.read("marmalade/runbook.md") if "marmalade/runbook.md" in z.namelist() else None
    want = {p.name for p in (ROOT / "docs").glob("*.md")}
    wrong = [f"missing from the wheel: docs/{n}" for n in sorted(want - inside)]
    wrong += [f"in the wheel and not a guide: docs/{n}" for n in sorted(inside - want)]
    if runbook != (ROOT / "AGENTS.md").read_bytes():
        wrong.append("marmalade/runbook.md is missing or differs from AGENTS.md: python3 -c 'from marmalade import manual; manual.write_runbook()'")
    return wrong


def wheel():
    """Build the wheel, check it, install it away from the repository and run it."""
    builder, twine = build_tool("build", "build", "pyproject-build"), build_tool("twine", "twine", "twine")
    if not builder or not twine:
        return SKIP, "skipped: needs the build and twine packages (pip install build twine) or uvx"
    log = []

    def step(label, cmd, cwd=ROOT, input=None, expect=None):
        code, out = run(cmd, cwd=cwd, input=input)
        ok = code == 0 and (expect is None or expect in out)
        log.append(f"    {'ok  ' if ok else 'FAIL'} {label}")
        if not ok:
            log.append("\n".join("      " + line for line in out.strip().splitlines()[-15:]))
        return ok

    with tempfile.TemporaryDirectory(prefix="marmalade-wheel-") as tmp:
        dist, venv, work = Path(tmp, "dist"), Path(tmp, "venv"), Path(tmp, "work")
        work.mkdir()
        ok = step("python -m build", [*builder, "--outdir", str(dist), str(ROOT)])
        wheels = sorted(glob.glob(str(dist / "*.whl")))
        ok = ok and bool(wheels)
        if ok:
            ok = step("twine check", [*twine, "check", *glob.glob(str(dist / "*"))])
        if ok:
            names = zipfile.ZipFile(wheels[0]).namelist()
            has_packs = any("packs/" in n and n.endswith(".toml") for n in names)
            has_languages = any("languages/" in n for n in names)
            log.append(f"    {'ok  ' if has_packs and has_languages else 'FAIL'} the wheel holds the starter packs and the language files")
            ok = has_packs and has_languages
        if ok:
            wrong = wheel_docs(wheels[0])
            log.append(f"    {'FAIL' if wrong else 'ok  '} the wheel holds every guide and the runbook, and no image")
            log += [f"      {line}" for line in wrong]
            ok = not wrong
        if ok:
            ok = step("create a clean environment", [PY, "-m", "venv", str(venv)])
        if ok:
            bindir = venv / ("Scripts" if os.name == "nt" else "bin")
            exe = str(bindir / ("marmalade.exe" if os.name == "nt" else "marmalade"))
            vpy = str(bindir / ("python.exe" if os.name == "nt" else "python"))
            ok = step("install the wheel", [vpy, "-m", "pip", "install", "--no-index", "--disable-pip-version-check", wheels[0]])
        if ok:
            ok = step("marmalade --version", [exe, "--version"], cwd=work)
        if ok:
            ok = step("marmalade docs audit, from the installed copy", [exe, "docs", "audit"], cwd=work, expect="# The site audit")
        if ok:
            ok = step("marmalade docs runbook, from the installed copy", [exe, "docs", "runbook"], cwd=work, expect="# Notes for AI agents")
        if ok:
            ok = step("marmalade demo", [exe, "demo"], cwd=work)
        if ok:
            ok = step("marmalade plan", [exe, "-C", "marmalade-demo", "plan"], cwd=work)
        if ok:
            ok = step("marmalade status --json", [exe, "-C", "marmalade-demo", "status", "--json"], cwd=work)
        if ok:
            ask = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}}) + "\n"
            ok = step("MCP initialize round trip", [exe, "-C", "marmalade-demo", "mcp"], cwd=work, input=ask, expect='"result"')
    return ok, "\n".join(log)


STEPS = [
    ("tests", "unit tests (python3 -m unittest discover -s tests)", unit_tests),
    ("drift", "plugin-directory matches plugin/", plugin_directory),
    ("drift", "docs/commands.md matches cli.py", commands_doc),
    ("drift", "language tables are complete", i18n_gaps),
    ("drift", "server.json has the package's version", server_json),
    ("drift", "the desktop bundle's sources are in step", desktop_bundle),
    ("lint", f"ruff {RUFF_VERSION}", ruff),
    ("lint", f"pyright {PYRIGHT_VERSION}", pyright),
    ("wheel", "wheel builds, installs and runs", wheel),
]


def main(argv=None):
    ap = argparse.ArgumentParser(description="Run every check the repository has: tests, drift, lint and the wheel.")
    ap.add_argument("--only", choices=GROUPS, help="run one group only")
    ap.add_argument("--no-lint", action="store_true", help="skip ruff and pyright")
    args = ap.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):     # Windows' older console encoding cannot show every character: print "?" in its place
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")
    groups = [args.only] if args.only else [g for g in GROUPS if not (args.no_lint and g == "lint")]
    rows = []
    for group, label, fn in STEPS:
        if group not in groups:
            continue
        print(f"== {label}", flush=True)
        t = time.time()
        ok, out = fn()
        took = time.time() - t
        status = "skipped" if ok == SKIP else "pass" if ok else "FAIL"
        if ok is not True and out.strip():
            print(out.rstrip())
        elif ok is True and group == "wheel":
            print(out.rstrip())
        print(f"-- {status}: {label} ({took:.1f}s)\n", flush=True)
        rows.append((status, label, took))
    width = max((len(r[1]) for r in rows), default=0)
    print("Summary")
    for status, label, took in rows:
        print(f"  {status:<7} {label:<{width}}  {took:6.1f}s")
    failed = [r for r in rows if r[0] == "FAIL"]
    print(f"\n{len(rows) - len(failed)} of {len(rows)} steps passed" + (f", {len(failed)} failed" if failed else "."))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
