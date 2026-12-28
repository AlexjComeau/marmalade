# Which packages AI picks

If you ship a package, being named is half of it. The other half is which package the answer tells the reader, or a
coding agent, to install. `marmalade picks` reads the answers you have already stored and lists every package they
install or import.

```bash
marmalade picks
marmalade picks --days 90 --json
```

It is free. No key is needed, nothing is asked and nothing is sent.

## What counts as a pick

A pick is counted only when the answer clearly installs or imports the package. Where a line could mean something
else, it is left out, so some real picks are missed.

- An install or run command: `pip`, `uv`, `uvx`, `pipx`, `poetry`, `conda`, `mamba`, `npm`, `pnpm`, `yarn`, `bun`,
  `npx`, `cargo`, `go`, `brew`, `gem`, `composer`, `dotnet` and `docker pull`. A flag that takes a value is skipped
  with its value.
- An import: `import` and `from` in Python; `import`, `require(...)`, `import(...)` and `export ... from` in JavaScript
  and TypeScript; Go's one-line `import "path"`; `use` in Rust; and `using` lines in other languages.

A name in a sentence is not a pick. These are not picks either:

- What ships with the language: Python's, Node's and Go's standard libraries, Rust's own crates and the system
  namespaces of the other languages.
- The usual names for your own modules (`from app import db`, `from tasks import add`), a module whose file the answer
  writes (`tasks.py`), and TypeScript's own folders (`@components/Button`).
- Setting up the installer: `pip`, `setuptools` and `wheel` in a pip command, `npm`, `pnpm` and `yarn` in an npm,
  pnpm, yarn, bun or npx command.
- A command or import in a comment or a docstring.

A command in running text is read with more care, because the words after it may be a sentence. A plain word there,
as in "you can run pip install quillbase for that", or two plain words on a line of their own, count only when the
name is in your config or another answer shows it as code or as a command of its own. The same goes for a bare
`import x` outside a code block.

Names are compared the way their registry compares them: on PyPI and crates.io `-`, `_` and `.` are one mark, and
elsewhere they are not. A row is a name: an npm package and a PyPI package spelled the same share it. Where Python
imports a package under another name (`dotenv` for `python-dotenv`, `yaml` for `pyyaml`, `bs4` for `beautifulsoup4`,
`sklearn` for `scikit-learn` and a few more), it is counted as the name you install.

A question that already names a tracked brand is left out, as with the scores. So is one that names a package you
listed, when the package name holds `-`, `_`, `.`, `/`, `@` or a digit. A plain word such as `core` or `search` leaves
nothing out by itself: if a question names your product by such a word, add it to `aliases` under `[brand]`.

## What you see

Coding agents (Claude Code, Codex, Gemini CLI) come first and apart from the other engines, because what an agent
installs is what ends up in the code. For each package: how many answers picked it, on how many questions, and on
which engines. Then, question by question, what was picked in the answers that picked something and not yours.

A project with no answers from a coding agent says so. To ask yours, which runs on your own plan:

```bash
marmalade scan --engines claude_code
```

## Say which packages are yours

Add `packages` under `[brand]` and under each competitor in `marmalade.toml`:

```toml
[brand]
name = "Quillbase"
domain = "quillbase.example"
packages = ["quillbase", "quillbase-js"]

[[competitor]]
name = "Tidewell"
domain = "tidewell.example"
packages = ["tidewell-sdk"]
```

Write each name as it is installed, with no version. If the name you import differs from the name you install, list
both. Without `packages` every pick is still listed, and none is marked as anyone's: Marmalade does not guess.

## What it does not read

- Whether the answer advised for or against a command. "Do not run `pip install quillbase`" counts.
- Dependency files an answer writes out, such as `package.json` or `requirements.txt`, and the settings file of an MCP
  server, or a command written as a list of strings.
- Go's `import ( ... )` blocks and imports given another name, `npm create`, `apt` and other system package managers,
  and Claude Code plugins.
- A command with a flag it does not know: the flag may take the next word, so nothing after it is read.
- An import whose root is one of the names above, even when a real package is called that (`agents`, `config`).
- What was installed inside `npx skills add owner/repo`: the pick is `skills`, the program that ran.

It does not check that a package exists. An answer can name one that no registry has. Answers from the chat apps are
text about packages. Only the coding agent group shows what an agent wrote when asked, and each of those is one answer
to your question, not a record of an agent working in your code.
