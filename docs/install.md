# Add Marmalade to your agent

Marmalade's MCP server can be set up two ways. In a project folder, `marmalade connect` writes the settings and
names that folder for you. Or an install link adds the server with no project folder, and you add the folder
afterwards. On GitHub only the web links can be clicked. Paste the others into your browser's address bar.

## From a project folder

```bash
marmalade connect                                   # Claude Code, Cursor and VS Code
marmalade connect --list                            # every agent it knows, and what it writes or prints
marmalade connect --client codex --client gemini
marmalade connect --client all
```

An agent that reads a settings file inside the project gets that file written: Claude Code, Cursor, VS Code,
Copilot CLI, Codex CLI, Gemini CLI, opencode, Zed, Kiro, Devin CLI, Antigravity CLI and Amp. An existing file
keeps its other servers. A file with comments, an existing Codex `config.toml`, or a link that leads out of the
project is not changed. With `--client`, the lines to add are printed. Plain `marmalade connect` leaves a file
with comments alone and says so.

With `--client`, no agent settings file is written when the project folder is your home folder, because there those
files are your own settings for every project. `AGENTS.md` and `.gitignore` are still written, as plain `connect`
does. Plain `marmalade connect` still writes the files for Claude Code, Cursor and VS Code there.
Several of these agents load a project's servers only after you trust the folder.

Goose, LM Studio, Cline and the Claude desktop app keep their settings in your home folder. Marmalade writes
nothing there and prints the command or the lines to add.

The written files hold this computer's paths. Plain `marmalade connect` adds its three to `.gitignore`. With
`--client`, only a file it creates is added, and for a file that was already there it tells you to keep the
change out of a commit you share. If git already tracks a file, listing it in `.gitignore` does nothing.

With [uv](https://docs.astral.sh/uv/) and no installed Marmalade:

```bash
uvx marmalade-ai connect --uvx --client cursor
```

## Install links

Each link adds one server named `marmalade` that runs `uvx marmalade-ai mcp`, so it needs uv.

<!-- install-links:start -->
- [Add to VS Code](https://vscode.dev/redirect?url=vscode%3Amcp%2Finstall%3F%257B%2522name%2522%253A%2522marmalade%2522%252C%2522command%2522%253A%2522uvx%2522%252C%2522args%2522%253A%255B%2522marmalade-ai%2522%252C%2522mcp%2522%255D%257D)
- [Add to Kiro](https://kiro.dev/launch/mcp/add?name=marmalade&config=%7B%22command%22%3A%22uvx%22%2C%22args%22%3A%5B%22marmalade-ai%22%2C%22mcp%22%5D%7D)

Copy one of these into your browser's address bar:

Cursor:

```text
cursor://anysphere.cursor-deeplink/mcp/install?name=marmalade&config=eyJjb21tYW5kIjoidXZ4IiwiYXJncyI6WyJtYXJtYWxhZGUtYWkiLCJtY3AiXX0%3D
```

VS Code, without the web page:

```text
vscode:mcp/install?%7B%22name%22%3A%22marmalade%22%2C%22command%22%3A%22uvx%22%2C%22args%22%3A%5B%22marmalade-ai%22%2C%22mcp%22%5D%7D
```

LM Studio:

```text
lmstudio://add_mcp?name=marmalade&config=eyJjb21tYW5kIjoidXZ4IiwiYXJncyI6WyJtYXJtYWxhZGUtYWkiLCJtY3AiXX0%3D
```

Goose:

```text
goose://extension?cmd=uvx&arg=marmalade-ai&arg=mcp&id=marmalade&name=marmalade&description=Track%20whether%20AI%20answers%20name%20your%20brand&timeout=300
```
<!-- install-links:end -->

### Point it at your project

A link cannot know where your project is, so the server starts in whatever folder your agent picks, and the
project tools answer "There is no project in this folder." `start_project` makes one there. To use a project you
already have, after installing, edit the server's arguments to name the
project folder with `-C` in front of `mcp`:

```json
"args": ["marmalade-ai", "-C", "/full/path/to/your/project", "mcp"]
```

No project yet? In a new folder run `uvx marmalade-ai init --no-agents`, then `uvx marmalade-ai connect --uvx`.
The [quickstart](quickstart.md) has the rest.
