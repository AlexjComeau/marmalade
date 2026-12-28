"""`marmalade completion bash|zsh|fish`: tab completion for the command line.

The script is written from the parser itself, which is built from cli.COMMANDS, so a new command or flag is in it the
next time it is printed. Commands, flags and the choices of a flag are completed; a site, a folder or a file is left to
the shell's own file completion.

Every word and every description goes into the script quoted for its shell, so nothing in a command's name, a flag's help
or a choice can run when the script is loaded or when Tab is pressed.
"""
import argparse
import re
import shlex

SHELLS = ("bash", "zsh", "fish")


def table(parser, short):
    """-> (the flags before a command, [(command, what it does, its flags, the choices of its own arguments)]).
    A flag is (its spellings, the help, takes a value, needs one, choices)."""
    def flags(of):
        return [(a.option_strings, a.help or "", a.nargs != 0, a.nargs not in (0, "?", "*"), [str(c) for c in a.choices or ()])
                for a in of._actions if a.option_strings and a.help != argparse.SUPPRESS]
    subs = next(a for a in parser._actions if isinstance(a, argparse._SubParsersAction)).choices
    return flags(parser), [(name, short.get(name) or sp.description or "", flags(sp),
                            [str(c) for a in sp._actions if not a.option_strings for c in a.choices or ()]) for name, sp in subs.items()]


def _spellings(flags, keep=lambda f: True):
    return [s for f in flags if keep(f) for s in f[0]]


def _cases(flags, choose, files):
    """The `case $prev` lines for the flags that take a value: their choices, or the shell's file completion."""
    out = [f"{'|'.join(f[0])}) {choose(f[4])} ;;" for f in flags if f[2] and f[4]]
    plain = _spellings(flags, lambda f: f[2] and not f[4])
    return out + ([f"{'|'.join(plain)}) {files} ;;"] if plain else [])


def _words(items):
    """Words in a script, each quoted for the shell: a plain word stays as it is."""
    return " ".join(shlex.quote(i) for i in items)


def _wordlist(items):
    """A list for bash's `compgen -W`, which expands the list it is given once more: each word is quoted for that, and
    the whole list for the script."""
    return shlex.quote(_words(items))


def _bash(top, commands):
    out = ["# bash completion for marmalade, written by `marmalade completion bash`.",
           "_marmalade() {",
           '    local cur prev cmd="" words="" i=1',
           '    cur="${COMP_WORDS[COMP_CWORD]}"',
           '    prev="${COMP_WORDS[COMP_CWORD-1]}"',
           "    COMPREPLY=()",
           "    while [ $i -lt $COMP_CWORD ]; do",
           '        case "${COMP_WORDS[i]}" in',
           f"            {'|'.join(_spellings(top, lambda f: f[2]))}) i=$((i+2)); continue ;;",
           "            -*) ;;",
           '            *) cmd="${COMP_WORDS[i]}"; break ;;',
           "        esac",
           "        i=$((i+1))",
           "    done",
           '    case "$cmd" in',
           '        "")',
           '            case "$prev" in ' + " ".join(_cases(top, lambda c: f"words={_wordlist(c)}", "return")) + " esac",
           f'            case "$cur" in -*) words={_wordlist(_spellings(top))} ;; *) words={_wordlist(c[0] for c in commands)} ;; esac ;;']
    for name, _, flags, choices in commands:
        out.append(f"        {name})")
        if cases := _cases(flags, lambda c: f'COMPREPLY=($(compgen -W {_wordlist(c)} -- "$cur")); return', "return"):
            out += ['            if [[ $cur != -* ]]; then case "$prev" in', *(f"                {c}" for c in cases), "            esac; fi"]
        out.append(f'            case "$cur" in -*) words={_wordlist(_spellings(flags))} ;; *) words={_wordlist(choices)} ;; esac ;;')
    return out + ["    esac",
                  '    COMPREPLY=($(compgen -W "$words" -- "$cur"))',
                  "}",
                  "complete -o default -F _marmalade marmalade"]


def _zsh(top, commands):
    # _describe reads "name:what it does": a colon in the name is escaped, and the description is one line
    described = " ".join(shlex.quote(f"{name.replace(':', chr(92) + ':')}:{' '.join(what.split())}") for name, what, _, _ in commands)
    out = ["#compdef marmalade",
           "# zsh completion for marmalade, written by `marmalade completion zsh`.",
           "_marmalade() {",
           '    local cmd="" prev=${words[CURRENT-1]} i=2',
           "    while (( i < CURRENT )); do",
           "        case ${words[i]} in",
           f"            {'|'.join(_spellings(top, lambda f: f[2]))}) (( i += 2 )); continue ;;",
           "            -*) ;;",
           "            *) cmd=${words[i]}; break ;;",
           "        esac",
           "        (( i++ ))",
           "    done",
           "    case $cmd in",
           "        '')",
           "            case $prev in " + " ".join(_cases(top, lambda c: f"compadd -- {_words(c)}; return", "_files; return")) + " esac",
           "            if [[ $PREFIX == -* ]]; then",
           f"                compadd -- {_words(_spellings(top))}",
           "            else",
           f"                local -a subcommands=({described})",
           "                _describe 'command' subcommands",
           "            fi ;;"]
    for name, _, flags, choices in commands:
        out.append(f"        {name})")
        if cases := _cases(flags, lambda c: f"compadd -- {_words(c)}; return", "_files; return"):
            out += ["            if [[ $PREFIX != -* ]]; then case $prev in", *(f"                {c}" for c in cases), "            esac; fi"]
        other = f"compadd -- {_words(choices)}" if choices else "_files"
        out.append(f"            if [[ $PREFIX == -* ]]; then compadd -- {_words(_spellings(flags))}; else {other}; fi ;;")
    return out + ["    esac",
                  "}",
                  "# loaded from a folder on $fpath it runs itself; sourced, it registers itself (after compinit)",
                  'if [[ ${funcstack[1]} == _marmalade ]]; then _marmalade "$@"; else compdef _marmalade marmalade; fi']


def _fish_string(text):
    """Text between fish's single quotes, where nothing is expanded and only the quote and the backslash need an escape."""
    return "'" + text.replace("\\", "\\\\").replace("'", "\\'") + "'"


def _fish_quote(text):
    """A description for fish: one line, not too long, quoted."""
    text = " ".join(text.split())
    if len(text) > 80:
        text = text[:80].rsplit(" ", 1)[0] + "..."
    return _fish_string(text)


_PLAIN = re.compile(r"[\w@%+=:,./-]+", re.ASCII)


def _fish_words(items):
    """The value of fish's `-a`: fish reads it as a list of arguments when Tab is pressed and would run a command
    substitution in it then, so a word that is not plain is quoted inside the list, and the list for the script."""
    return _fish_string(" ".join(i if _PLAIN.fullmatch(i) else _fish_string(i) for i in items))


def _fish_flag(flag, when):
    spellings, what, _, needs, choices = flag
    named = " ".join(f"-l {s[2:]}" if s.startswith("--") else f"-s {s[1:]}" for s in spellings)
    value = f" -x -a {_fish_words(choices)}" if choices else " -r" if needs else ""
    return f"complete -c marmalade{when} {named}{value} -d {_fish_quote(what)}"


def _fish(top, commands):
    out = ["# fish completion for marmalade, written by `marmalade completion fish`.",
           "function __marmalade_command",
           "    set -l words (commandline -opc)",
           "    set -e words[1]",
           "    set -l skip 0",
           "    for word in $words",
           "        if test $skip = 1",
           "            set skip 0",
           "            continue",
           "        end",
           "        switch $word",
           f"            case {' '.join(_spellings(top, lambda f: f[2]))}",
           "                set skip 1",
           "            case '-*'",
           "            case '*'",
           "                echo $word",
           "                return 0",
           "        end",
           "    end",
           "    return 1",
           "end",
           *(_fish_flag(f, " -n 'not __marmalade_command >/dev/null'") for f in top)]
    out += [f"complete -c marmalade -n 'not __marmalade_command >/dev/null' -f -a {name} -d {_fish_quote(what)}" for name, what, _, _ in commands]
    for name, _, flags, choices in commands:
        when = f" -n 'contains -- {name} (__marmalade_command)'"
        out += [_fish_flag(f, when) for f in flags]
        if choices:
            out.append(f"complete -c marmalade{when} -f -a {_fish_words(choices)}")
    return out


def script(shell, parser, short):
    """The completion script for `shell`, from the parser and the one-line description of each command."""
    top, commands = table(parser, short)
    return "\n".join({"bash": _bash, "zsh": _zsh, "fish": _fish}[shell](top, commands)) + "\n"
