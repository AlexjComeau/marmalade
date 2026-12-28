"""Start Marmalade's MCP server on the folder picked in the desktop app: `marmalade -C FOLDER mcp`."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))       # the bundled package, ahead of any installed one

from marmalade.cli import main  # noqa: E402


def folder(given):
    """The picked folder, made if it is not there. With none to use, the home folder, so the app still gets its tool list;
    a relative path (or an unfilled ${...}) would land inside the installed bundle, so it counts as none."""
    if given and Path(given).is_absolute():
        try:
            Path(given).mkdir(parents=True, exist_ok=True)
            return given
        except OSError as e:
            print(f"marmalade: cannot use the folder {given}: {e}. Using your home folder.", file=sys.stderr)
    else:
        print("marmalade: no project folder is set. Using your home folder.", file=sys.stderr)
    return str(Path.home())


sys.exit(main(["-C", folder(sys.argv[1] if len(sys.argv) > 1 else ""), "mcp"]))
