# Contributing

Issues and pull requests are welcome, small ones most of all.

## Good first contributions

Each of these takes about ten minutes and needs little or no code. Most have a test that tells you when
it is right.

| What | Where | Check it with |
| - | - | - |
| A starter question pack for a kind of business not covered yet | a new file in `marmalade/packs/`, copied from `saas.toml` (20 questions, 5 topics, no brand names) | `python3 -m unittest tests.test_daily -k pack` |
| An AI crawler or assistant that `marmalade traffic` does not recognise | one line in `BOTS` or `ASSISTANTS` in `marmalade/traffic.py`; if it reads robots.txt under its own name, add it to `AI_BOTS` in `marmalade/research.py` too | `python3 -m unittest tests.test_traffic` |
| A server log format `marmalade traffic` cannot read | a few sample lines, with made-up addresses, in a new test in `tests/test_traffic.py`, then the reader change | `python3 -m unittest tests.test_traffic` |
| Anything in the docs that is wrong, unclear or out of date | the page itself | read it on GitHub after you push |

Not ready to write code? [Report a new AI bot](https://github.com/AlexjComeau/marmalade/issues/new?template=new-bot.yml)
and it will be added, or pick an issue labelled
[good first issue](https://github.com/AlexjComeau/marmalade/labels/good%20first%20issue).

## Adding a language to the report

The report's text lives in `marmalade/languages/`, one file per language, keyed by the English text. Copy
`es.py` to the new two-letter code, translate every value and keep every `{field}` and `<code>` tag, then add
the code to `LANGUAGES` in `marmalade/i18n.py` and its month names to `MONTHS` and `SHORT_MONTHS`.
`python3 -m marmalade.i18n` lists what is still missing, and `tests/test_languages.py` renders a page in
each language.

## Before you open a pull request

- Python 3.12 or newer, standard library only. A new dependency needs a strong reason.
- Run `python3 scripts/verify.py` before you open a pull request. Add a test for what you change. It runs the tests (`python3 -m unittest discover -s tests`), the generated-file checks, ruff, pyright and a build of the wheel. Ruff and pyright run through `uvx`, so there is nothing to install; `--no-lint` skips them, and `--only tests`, `--only drift`, `--only lint` or `--only wheel` runs one group.
- A new engine is one entry in `ENGINES`, a branch in `request` and `extract` in `marmalade/engines.py`,
  and a reply shape in `tests/test_marmalade.py`.
- Anything that spends money is tested with a stub, never a live call.
- Keep real brands and real answers out of tests and the demo. Use made-up names.
- `docs/commands.md` is generated: after changing a command, run
  `python3 -c "from marmalade import cli; open('docs/commands.md', 'w', encoding='utf-8', newline='\n').write(cli.reference_markdown() + '\n')"`.
- On Windows, type `py` (or `python`) wherever these commands say `python3`.
- Agents working on the code: read `AGENTS.md` first.
