# Tab completion

`marmalade completion SHELL` prints a script that completes every command, every flag and the choices of a
flag that has them. A folder or a file is completed by your shell as usual. The script is written from the
command table itself, so it matches the version you have. It is free and reads nothing.

Add the line for your shell, then open a new terminal. The script completes the `marmalade` command. The package
also installs the same program as `marmalade-ai`, which gets no completion.

| Shell | Line | Where it goes |
| - | - | - |
| bash | `eval "$(marmalade completion bash)"` | `~/.bashrc` (on macOS, `~/.bash_profile`) |
| zsh | `source <(marmalade completion zsh)` | `~/.zshrc`, after `compinit` |
| fish | `marmalade completion fish > ~/.config/fish/completions/marmalade.fish` | run it once, and again after an upgrade |

For bash use the `eval` line: the bash that macOS ships (3.2) loads nothing with `source <(...)`.

If your zsh has no `compinit` line yet, put `autoload -Uz compinit && compinit` above the line. To keep the
script as a file instead, save it as `_marmalade` in a folder on your `$fpath`.

PowerShell and cmd have no script yet.
