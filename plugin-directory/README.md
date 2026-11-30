# Marmalade for the Claude plugin directory

The same plugin as [`../plugin/`](../plugin/), without the bundled MCP server (`.mcp.json`): the directory
accepts a bundled local server only from verified organizations. The four commands still use Marmalade's MCP
tools; `marmalade connect` writes the server into each project's own MCP settings, and `marmalade start` does
it while setting a project up.

To install the full plugin, with the server, from this repository's marketplace in one step:

```
/plugin install marmalade --marketplace AlexjComeau/marmalade
```

This folder is generated. Edit `plugin/`, then run `python3 scripts/plugin_directory.py`.
