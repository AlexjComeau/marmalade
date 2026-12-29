"""Start Marmalade's MCP server on the folder set in the desktop app: `marmalade -C FOLDER mcp`."""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))       # the bundled package, ahead of any installed one

from marmalade.cli import main  # noqa: E402

OWN = "Marmalade"       # with no folder set: a folder of this name in the home folder


def say(text):
    print(f"marmalade: {text}", file=sys.stderr)        # the app keeps these lines in the extension's log


def usable(path):
    """Make the folder if it is not there -> whether the server can run in it."""
    try:
        path.mkdir(parents=True, exist_ok=True)
        return True
    except OSError as e:
        say(f"cannot use the folder {path}: {e}")
        return False


def home():
    """-> (the home folder, True), or (the temporary folder, False) on a system that names none."""
    try:
        found = Path.home()
        if found.is_absolute():
            return found, True
    except RuntimeError:
        pass
    return Path(tempfile.gettempdir()), False


def folder(given):
    """The folder set in the app. With none set, a folder named Marmalade in the home folder, so a project can be made
    straight after the install; a relative path (or an unfilled ${...}) would land inside the installed bundle, so it
    counts as none. A set folder that cannot be used is not swapped for that one, where a second project could be started
    by mistake. The last resort is the home folder, where no project can be made: the app still gets its tool list. On a
    system that names no home folder it is the temporary folder, and nothing is made there."""
    last, known = home()
    if given and Path(given).is_absolute():
        if usable(Path(given)):
            return given
    elif known and usable(last / OWN):
        why = "no project folder is set" if not given or given.startswith("${") else f"{given} is not a full path"
        say(f"{why}, so this one is used: {last / OWN}")
        return str(last / OWN)
    say(f"running in {last}, where no project can be made. Set a project folder in the app." if known
        else f"no home folder was found, so running in {last}. Set a project folder in the app.")
    return str(last)


if __name__ == "__main__":
    sys.exit(main(["-C", folder(sys.argv[1] if len(sys.argv) > 1 else ""), "mcp"]))
