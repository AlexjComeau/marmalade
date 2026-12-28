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

- An install or run command: `pip`, `uv`, `uvx`, `pipx`, `poetry`, `conda`, `npm`, `pnpm`, `yarn`, `bun`, `npx`,
  `cargo`, `go`, `brew`, `gem`, `composer`, `dotnet` and `docker pull`.
- An import line in Python, JavaScript or TypeScript, Rust, Julia and other languages with a `using` line.

A name in a sentence is not a pick. What ships with the language (`import os`, `use std::fs`) and the usual names for
your own modules (`from app import db`) are left out.

Some apps hand back code with its formatting stripped, so a command can sit in the middle of a sentence. A plain
word there, as in "you can run pip install quillbase for that", counts only when the name is in your config or another
answer shows it as code or as a command of its own.

As with the scores, a question that already names a tracked brand, or a package you listed, is left out.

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

## What it does not do

- It does not know whether the answer advised for or against a command. "Do not run `pip install quillbase`" counts.
- It does not read dependency files an answer writes out, such as `package.json` or `requirements.txt`, or the
  settings file of an MCP server.
- It does not check that a package exists. An answer can name one that no registry has.
- Answers from the chat apps are text about packages. Only the coding agent group shows what an agent wrote when asked,
  and each of those is one answer to your question, not a record of an agent working in your code.
