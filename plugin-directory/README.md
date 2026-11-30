# Marmalade for the Claude plugin directory

The same four skills as [`../plugin/`](../plugin/), and four commands that work through the `marmalade`
command line alone: they run it in the project folder and read its `--json` output. Install the command with
`pipx install marmalade-ai`. `../plugin/` is the fuller plugin for this repository's own marketplace:

```
/plugin install marmalade --marketplace AlexjComeau/marmalade
```

The commands in `commands/` are written by hand. Everything else here is derived from `plugin/` by
`scripts/plugin_directory.py`: edit `plugin/`, then run the script.
