"""The agent side of `marmalade doctor`: what would make a coding agent run the wrong Marmalade.

Three things, each seen when a real agent set a project up: another `marmalade` comes first on the PATH, a copy of a
Marmalade skill or plugin is older than the command, and an agent's settings file here names a command or a folder
that is not this one. It reads version numbers and Marmalade's own settings entry and writes nothing. It runs one other
program at most, `--version` of the `marmalade` found first. It says nothing when there is nothing to report, and a
file it cannot read is skipped: these checks never fail `doctor`.

A project can be a clone of someone else's repository, and an agent reads what `doctor` prints. So every value from a
file or a folder goes through `clean` before it reaches a message or the JSON: one line, no control characters, short.
Setting MARMALADE_NO_AGENT_CHECKS turns these checks off (cli.py).

Where agents load skills and plugins from, as their own docs give it (read 27 December 2026):
  https://code.claude.com/docs/en/skills.md            ~/.claude/skills, and .claude/skills up to the repository root
  https://code.claude.com/docs/en/plugins/loading.md   ~/.claude/plugins: installed_plugins.json and cache/
  https://learn.chatgpt.com/docs/build-skills          Codex: ~/.agents/skills, and .agents/skills up to the repository root
"""
import json
import os
import re
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

from . import __version__, connect

# The folder names of plugin/skills/, which is not installed with the package. A test holds this list to the folder.
SKILLS = ("ai-answer-to-page", "ai-bot-traffic", "ai-crawler-check", "ai-identity-check", "ai-markdown-twins", "ai-visibility-tracking",
          "ai-webmaster-reports")
NAMES = ("marmalade",)
TIMEOUT = 5                                             # seconds for the one `--version` call
CAP = 4096                                              # bytes of that call's answer that are read before it is stopped
LONGEST = 120                                           # characters of a value from a file that are shown
PATH_LONGEST = 1024                                     # and of a path: a person has to be able to use it, so it is shown whole
VERSION = re.compile(r"\d+(\.\d+)+[0-9A-Za-z.+-]*")
HOMEPAGE = "https://github.com/AlexjComeau/marmalade"  # in the front matter of each shipped skill; a test holds them to it
UNKNOWN = "?"                                           # running as a command whose own file cannot be found
# What the other program is given of this environment: enough to start and find itself. No key, whatever its name.
PASSED_ON = {"PATH", "HOME", "LANG", "LANGUAGE", "TMPDIR", "TMP", "TEMP", "SYSTEMROOT", "SYSTEMDRIVE", "WINDIR", "COMSPEC", "PATHEXT", "USERPROFILE",
             "APPDATA", "LOCALAPPDATA"}


def clean(value, most=LONGEST):
    """A value from a file or a folder name, safe to show: line breaks, control and formatting characters become spaces,
    and it is cut to 120 characters. A path gets `PATH_LONGEST`: cut short, nobody could go to it."""
    text = _flat(value)
    return text if len(text) <= most else text[:most - 3] + "..."


def place(value):
    """A path, cleaned and whole."""
    return clean(value, PATH_LONGEST)


def _flat(value):
    return "".join(c if c.isprintable() else " " for c in str(value))


def shown(value, most=LONGEST):
    """The same in quotes, so a sentence cannot run on from it."""
    return f'"{clean(value, most)}"'


def at(value):
    """A path in quotes."""
    return shown(value, PATH_LONGEST)


def quoted(value):
    """A value inside a command a person might paste."""
    return shlex.quote(clean(value))


def _number(version):
    """The release numbers of a version, without trailing zeros, or None when it does not start like one. A suffix
    such as rc1 or .dev2 is left out, so two versions that differ only there are neither older nor newer."""
    m = re.match(r"\d+(\.\d+)*", str(version or ""))
    if not m:
        return None
    parts = [int(part) for part in m.group().split(".")]
    while parts and not parts[-1]:
        parts.pop()
    return tuple(parts)


def _older(version, than):
    a, b = _number(version), _number(than)
    return a is not None and b is not None and a < b


def _same(a, b):
    return os.path.normcase(os.path.realpath(a)) == os.path.normcase(os.path.realpath(b))


def _stop(proc):
    """End the program and whatever it started."""
    killpg = getattr(os, "killpg", None)
    if killpg:
        try:
            killpg(proc.pid, signal.SIGKILL)
        except OSError:
            pass
    proc.kill()
    proc.wait()


def ask_version(path, env=None, timeout=TIMEOUT):
    """What `PATH --version` prints, or None when it fails, takes too long, says too much or prints something else. The
    answer is read from a pipe and never written to disk, and the program gets none of this process's keys."""
    env = {k: v for k, v in (os.environ if env is None else env).items() if k.upper() in PASSED_ON or k.upper().startswith("LC_")}
    try:
        proc = subprocess.Popen([path, "--version"], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=env,
                                bufsize=0, cwd=tempfile.gettempdir(), start_new_session=os.name != "nt")
    except OSError:
        return None
    got = bytearray()

    def read():
        while len(got) <= CAP:
            chunk = proc.stdout.read(CAP)
            if not chunk:
                return
            got.extend(chunk)

    reader = threading.Thread(target=read, daemon=True)     # a thread: the one wait with a limit that also works on Windows
    done = False
    try:
        deadline = time.monotonic() + timeout
        reader.start()
        reader.join(timeout)
        if not reader.is_alive() and len(got) <= CAP:
            proc.wait(max(deadline - time.monotonic(), 0))
            done = True
    except subprocess.TimeoutExpired:
        pass
    finally:                                                # also on Ctrl-C: a new session does not get the signal
        if not done:
            _stop(proc)
            reader.join(1)
        if not reader.is_alive():
            proc.stdout.close()
    said = bytes(got).decode("utf-8", "replace").strip()
    return said if done and proc.returncode == 0 and VERSION.fullmatch(said) else None


def on_path(env, windows=os.name == "nt"):
    """Every `marmalade` on the PATH, in the order a shell looks. A relative entry is left out: it names a different
    file in each folder, and doctor will not run a program for no better reason than that the project folder holds it."""
    exts = [e.lower() for e in env.get("PATHEXT", ".COM;.EXE;.BAT;.CMD").split(";") if e] if windows else [""]
    found = []
    for folder in env.get("PATH", "").split(os.pathsep):
        folder = folder.strip('"')
        if not os.path.isabs(folder):
            continue
        for path in (os.path.join(folder, name + ext) for name in NAMES for ext in exts):
            if os.path.isfile(path) and (windows or os.access(path, os.X_OK)) and not any(_same(path, other) for other in found):
                found.append(path)
    return found


def running_command():
    """The `marmalade` executable running now, None when it runs as `python -m marmalade`, or UNKNOWN when it was
    started as a command whose file cannot be found (a Windows launcher can leave out the .exe)."""
    path = sys.argv[0] if sys.argv else ""
    name = os.path.basename(path).lower().removesuffix(".exe")
    if name not in ("marmalade", "marmalade-ai"):
        return None
    return next((os.path.abspath(p) for p in (path, path + ".exe") if os.path.isfile(p)), UNKNOWN)


def _path_check(env, version, running, ask):
    if running == UNKNOWN:
        return []
    found = on_path(env)
    if not found:
        return []
    first = found[0]
    if running and (_same(first, running) or os.path.dirname(first) == os.path.dirname(running)):     # marmalade-ai beside marmalade is the same install
        return []
    theirs = ask(first, env)
    if theirs == version:                               # two installs of one version behave the same: nothing to do
        return []
    this = running or f"{sys.executable} -m marmalade"
    said = f"version {clean(theirs)}" if theirs else "could not read its version"
    upgrade = "`pipx upgrade marmalade-ai` or `uv tool upgrade marmalade-ai`"
    if not theirs:
        do = "It may not be Marmalade at all: look at what that file is before you rely on it."
    elif _older(theirs, version):
        folder = os.path.dirname(running) if running else ""
        on_it = folder and any(os.path.isabs(p) and _same(p, folder) for p in env.get("PATH", "").split(os.pathsep))
        do = f"Upgrade it with {upgrade}, or remove it"
        do += f", or put {at(folder)} earlier on your PATH." if on_it else f". The one running this check was started as {at(this)}."
    elif _older(version, theirs):
        do = "The one running this check is the older one: upgrade it, or call `marmalade` by name."
    else:
        do = f"The two differ ({clean(theirs)} and {version}): check which one you mean to use."
    return [{"kind": "path", "first": place(first), "first_version": clean(theirs) if theirs else None, "running": place(this), "running_version": version,
             "message": f"typing `marmalade` here runs {at(first)} ({said}), not the one running this check, {at(this)} (version {version}). {do}"}]


def skill_front(path):
    """(version, homepage) from a SKILL.md's front matter, each None when it is not there. Nothing below it is read."""
    found = {}
    with open(path, encoding="utf-8-sig", errors="replace") as f:
        if f.readline(100).strip() != "---":
            return None, None
        section = None
        for _ in range(60):
            line = f.readline(4000)
            if line.strip() == "---":
                return found.get("version"), found.get("homepage")
            if not line:
                break
            if not line[0].isspace():
                section = line.split(":", 1)[0].strip()
            m = re.match(r"(\s*)(version|homepage):\s*[\"']?([^\"'\s]+)", line)
            if m and (not m.group(1) or section == "metadata"):
                found.setdefault(m.group(2), m.group(3))
    return None, None                                   # front matter that never ends is not front matter


def _project_folders(root):
    """The project and the folders above it up to the repository root, where agents also look for skills."""
    root = Path(root).resolve()
    chain = [root, *root.parents]
    top = next((i for i, folder in enumerate(chain) if (folder / ".git").exists()), 0)
    return chain[:top + 1]


def _claude_folder(home, env):
    return Path(env.get("CLAUDE_CONFIG_DIR") or home / ".claude")


def _skill_check(root, home, env, version):
    places = [(_claude_folder(home, env) / "skills", None), (home / ".agents" / "skills", None)]
    places += [(folder / sub / "skills", folder) for folder in _project_folders(root) for sub in (".claude", ".agents")]
    seen, out = set(), []
    for folder, project in places:                      # project is None for the person's own folders
        stale = []
        for name in SKILLS:
            path = folder / name / "SKILL.md"
            try:
                if not path.is_file() or os.path.realpath(path) in seen:
                    continue
                seen.add(os.path.realpath(path))        # `npx skills` links one copy into several of these folders
                found, homepage = skill_front(path)
            except OSError:
                continue
            if (homepage or "").rstrip("/") == HOMEPAGE and _older(found, version):     # another author's skill of the same name is theirs
                stale.append((name, clean(found)))
        if stale:
            update = f"npx skills update {' '.join(n for n, _ in stale)}" + ("" if project else " -g")
            run_in = place(project) if project and not _same(project, os.getcwd()) else None
            listed = ", ".join(f"{n} {shown(v)}" for n, v in stale)
            where = f" in the folder {at(run_in)}" if run_in else ""
            out.append({"kind": "stale_skill", "folder": place(folder), "skills": dict(stale), "update": update, "run_in": run_in,
                        "message": f"old Marmalade skills in {at(folder)}, older than {version}: {listed}. An agent may follow them. Update them "
                                   f"with `{update}`{where}, or copy them again from {HOMEPAGE}/tree/main/plugin/skills if you copied them by hand."})
    return out


def _json_file(path):
    with open(path, encoding="utf-8-sig") as f:
        return json.load(f)


def _manifest_version(folder):
    try:
        data = _json_file(Path(folder) / ".claude-plugin" / "plugin.json")
        return data.get("version") if data.get("name") == "marmalade" else None
    except (OSError, ValueError, AttributeError):
        return None


def _installs(plugins, root):
    """(marketplace, scope, version, folder) for each installed Marmalade plugin that loads in this project. Claude
    Code's record says which of the cached versions is in use. Without it, the newest cached version stands."""
    try:
        record = _json_file(plugins / "installed_plugins.json")["plugins"]
        found = []
        for key, entries in record.items():
            name, _, market = key.partition("@")
            if name != "marmalade":
                continue
            for entry in entries:
                scope, project = entry.get("scope", "user"), entry.get("projectPath")
                if scope in ("project", "local") and project and not any(_same(project, f) for f in _project_folders(root)):
                    continue
                folder = entry.get("installPath", "")
                found.append((market, scope, _manifest_version(folder) or entry.get("version"), folder))
        return found
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        pass
    newest = {}
    for folder in plugins.glob("cache/*/marmalade/*"):
        version = _manifest_version(folder)
        market = folder.parent.parent.name
        if _number(version) and (market not in newest or _number(version) > _number(newest[market][0])):
            newest[market] = (version, str(folder))
    return [(market, "user", version, folder) for market, (version, folder) in sorted(newest.items())]


def _enabled(root, home, env):
    """`enabledPlugins` as Claude Code's settings give it, the nearer file winning: the person's, the project's, the
    project's local one."""
    out = {}
    for path in (_claude_folder(home, env) / "settings.json", Path(root) / ".claude" / "settings.json", Path(root) / ".claude" / "settings.local.json"):
        try:
            out.update(_json_file(path)["enabledPlugins"])
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return out


def _plugin_check(root, home, env, version):
    plugins = Path(env.get("CLAUDE_CODE_PLUGIN_CACHE_DIR") or _claude_folder(home, env) / "plugins")
    out, enabled = [], _enabled(root, home, env)
    for market, scope, found, folder in _installs(plugins, root):
        if not _older(found, version) or enabled.get(f"marmalade@{market}") is False:     # a plugin that is off guides no agent
            continue
        update = f"claude plugin marketplace update {quoted(market)} && claude plugin update {quoted('marmalade@' + market)}"
        update += "" if scope == "user" else f" --scope {quoted(scope)}"
        out.append({"kind": "stale_plugin", "folder": place(folder), "version": clean(found), "update": update,
                    "message": f"the Marmalade plugin in Claude Code ({at(folder)}) is version {shown(found)}, older than {version}. "
                               f"Update it with `{update}`, then restart Claude Code."})
    return out


def _entry(path, key):
    """The `marmalade` server entry of one agent settings file -> (command, args), or None."""
    entry = connect.entry(path, key)
    if not entry:
        return None
    command, args = entry.get("command"), entry.get("args") or []
    if isinstance(command, list):
        command, args = command[0], command[1:] + args
    return (command, [a for a in args if isinstance(a, str)]) if isinstance(command, str) else None


def _there(command, root, env):
    if os.path.dirname(command):
        path = os.path.join(root, os.path.expanduser(command))
        return os.path.isfile(path) or (os.name == "nt" and os.path.isfile(path + ".exe"))
    return shutil.which(command, path=env.get("PATH", "")) is not None


def _folder_named(args):
    """The project folder an entry's arguments name, in each form the command line accepts."""
    for i, a in enumerate(args):
        if a in ("-C", "--dir"):
            return args[i + 1] if i + 1 < len(args) else None
        if a.startswith("--dir="):
            return a.removeprefix("--dir=")
        if a.startswith("-C") and len(a) > 2:
            return a[2:]
    return None


def _settings_check(root, env):
    out = []
    for name, (key, client) in connect.files().items():       # by file, so one that two agents read is noted once
        try:
            found = _entry(Path(root) / name, key)
        except (OSError, ValueError, KeyError, TypeError, IndexError, AttributeError, RecursionError):
            continue                                    # no file, no entry, or one that is not plain JSON
        if not found:
            continue
        command, args = found
        wrong = []
        if "${" not in command and not _there(command, root, env):   # ${workspaceFolder} and the like are the editor's to fill in
            wrong.append(f"its command {shown(command)} is not on this machine")
        folder = _folder_named(args)
        if folder and "${" not in folder and not _same(os.path.join(root, folder), root):
            wrong.append(f"it opens the project in {at(folder)}, not this one")
        if wrong:
            run = "marmalade" if str(root) == "." else f"marmalade -C {shlex.quote(_flat(root))}"         # not cut: it has to run
            fix = f"{run} connect" + ("" if client in connect.DEFAULT else f" --client {client}")
            does = "prints the lines to put there" if name.endswith(".toml") else "writes the entry again"    # `connect` does not rewrite TOML
            out.append({"kind": "settings", "file": name, "command": clean(command), "folder": place(folder) if folder else None, "update": fix,
                        "message": f"{name}: {' and '.join(wrong)}. `{fix}` {does}."})
    return out


def check(root, home=None, env=None, version=__version__, running=None, ask=ask_version):
    """Everything to report, as data: each item has a `kind` and a `message`. `running` is the `marmalade` running now
    (False: it runs as a module)."""
    env = os.environ if env is None else env
    running = running_command() if running is None else running or None
    out = []
    for one in (lambda: _path_check(env, version, running, ask),
                lambda: _skill_check(root, Path(home or Path.home()), env, version),
                lambda: _plugin_check(root, Path(home or Path.home()), env, version),
                lambda: _settings_check(root, env)):
        try:
            out += one()
        except Exception:                               # an odd machine must not turn a setup check into a traceback
            pass
    return out


def lines(found):
    """The text `doctor` adds, worded like its other notes."""
    return ["Note: " + item["message"] for item in found]
