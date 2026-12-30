# Marmalade for the Claude plugin directory

The same seven skills as the `plugin/` folder of this repository, and seven commands that work through the
`marmalade` command line alone: they run it in the project folder and read its `--json` output. Install the
command with `pipx install marmalade-ai`.

This copy is named `marmalade-ai`, as the Python package is, so its commands start `/marmalade-ai:`.

The commands in `commands/` are written by hand. Everything else here is derived from `plugin/` by
`scripts/plugin_directory.py`: edit `plugin/`, then run the script.
