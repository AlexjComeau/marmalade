# The docs that match your version: `marmalade docs`

The guides ship inside the Marmalade package. `marmalade docs` prints the copy that belongs to the version you are
running, so you, or your coding agent, do not follow instructions written for an older or a newer one. It needs no
project, no key and no network.

List the topics, each with its first heading:

```bash
marmalade docs
```

Print one guide as Markdown. `runbook` (or `agents`) is AGENTS.md, the steps an agent follows:

```bash
marmalade docs runbook
```

Find the guides that hold a word, with the first matching line of each:

```bash
marmalade docs --search robots
```

Each print starts with a line that names the version. `--json` works on all three, for a program that reads the
answer. The text is the same as the guides in the repository and on the site at the release of that version; the
site may have moved on since. Links between guides are written for the repository, so a link to `commands.md` means
the topic `commands`. Images are not installed.
