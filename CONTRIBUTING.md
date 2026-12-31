# Contributing

Issues and pull requests are welcome, small ones most of all. Not ready to write code?
[Report a new AI bot](https://github.com/AlexjComeau/marmalade/issues/new?template=new-bot.yml) or pick a
[good first issue](https://github.com/AlexjComeau/marmalade/labels/good%20first%20issue). Wrong or
out-of-date docs are worth a pull request too.

## Add a question pack in ten minutes

A pack is a TOML file of 20 buyer questions for one kind of business, which `init` copies into a new project.

1. Copy `marmalade/packs/saas.toml` to a new file there. The file name is the pack's name.
2. Fill in the header and rewrite the questions. This made-up pack is `moonbase.toml`, cut to its first question:

```toml
label = "Lunar greenhouse supplies"
category_hint = "singular, for example: moon greenhouse supplier"
example_category = "moon greenhouse supplier"

[[prompt]]
text = "best {category} for a first dome"
topic = "Small domes"
intent = "shortlist"
```

Keep exactly 20 different questions across 5 topics, in lower case, with no brand names. `intent` is `problem`,
`shortlist`, `choosing`, `versus` or `checking_you`. For local businesses, put `{city}` in the questions and add
`example_city`.

3. Try it. Nothing here makes a paid call. Users pick a pack with `--example`:

```sh
python3 -m marmalade init --example list
mkdir ../pack-try
python3 -m marmalade -C ../pack-try init --example moonbase --category "moon greenhouse supplier" --no-agents
```

4. Run the pack test:

```sh
python3 -m unittest tests.test_daily.StarterPacks.test_every_pack_is_twenty_fair_questions
```

5. Regenerate `docs/commands.md`, which lists the pack names:

```sh
python3 -c "from marmalade import cli; open('docs/commands.md', 'w', encoding='utf-8', newline='\n').write(cli.reference_markdown() + '\n')"
```

## Other places to extend

Most of these are tables and branches inside a module. There is no plugin system for them.

**AI crawlers and log formats.** A crawler or assistant is one line in `BOTS` or `ASSISTANTS` in
`marmalade/traffic.py`; if it reads robots.txt under its own name, add it to `AI_BOTS` in `research.py`. For a
log format, put a few lines with made-up addresses in a test, then change the reader. Test:
`tests/test_traffic.py`.

**An engine** (`marmalade/engines.py`). Add a row to `ENGINES`, a branch in `request` and one in `_read`, which
`extract` calls. Without its own branch, `request` sends Claude's payload. A coding agent on your machine also
needs a row in `LOCAL`. Add a made-up reply to `test_extract_every_shape` in `tests/test_marmalade.py`, and a
row to `docs/engines.md`. A good pull request says where the reply shape came from.

**A site-audit check** (`marmalade/research.py` and `marmalade/ready.py`). Set `out["name"] = (ok, detail)` in
`audit_site`, or in `ready.more` for a check that reads sampled pages, with `None` for "could not check". Give
it a group, a label and a weight in `CHECKS` in `ready.py`: the weights make the score, so say in the pull
request why yours is what it is. For a plan action, add entries to `TECH` and `TECH_SCORE`. Add the label to
`SITE_CHECKS` in `report.py` with a translation in each language file. Test a passing and a failing site, as
`tests/test_ready.py` does.

**A host setup** for Markdown twins (`marmalade/twins.py`). Add the name to `HOSTS` and its instructions to
`SETUP`. The names are typed a second time under `--host` in `cli.py`, which is awkward; then regenerate
`docs/commands.md`. Test: `tests/test_twins.py`. A good pull request says what you tried on a real deploy.

**A report language** (`marmalade/languages/`). Copy `es.py`, translate every value and keep each `{field}` and
`<code>` tag. In `marmalade/i18n.py`, add the code to `LANGUAGES`, `MONTHS` and `SHORT_MONTHS`; date and number
formats are branches in `Lang`, so adding a language takes more than one file. Add the code to `ALL` in
`tests/test_languages.py`. `python3 -m marmalade.i18n` lists missing text.

**An agent prompt or plugin command.** `marmalade/prompts/` and `plugin/commands/` hold identical copies, and
the name goes in `PROJECT_PROMPTS` or `AGENCY_PROMPTS` in `mcp.py`. The copy for the Claude plugin directory has only
`site-check`, written by hand in `plugin-directory/commands/`: add a command to `COMMANDS` in
`scripts/plugin_directory.py` only if it is free and only reads the site. Run `python3 scripts/plugin_directory.py`
after any change under `plugin/`. Tests: `tests/test_agent_surface.py` and `tests/test_plugin_directory.py`.

## Ground rules

- Python 3.12 or newer, standard library only.
- Before a pull request, run the one check CI also uses:

```sh
python3 scripts/verify.py
```

  It runs the tests, checks the generated files, runs ruff and pyright, and builds and tries the wheel. Ruff
  and pyright need `uvx` and are skipped without it.
- Add a test for what you change. Tests touch no network and spend nothing: stub anything paid.
- Use made-up brands on `.example` domains in tests and the demo.
- A command is declared once, in `COMMANDS` in `marmalade/cli.py`. `docs/commands.md` is generated from it with
  the command in step 5 above.
- On Windows, type `py` or `python` for `python3`.

[docs/architecture.md](docs/architecture.md) shows how the code fits together. Coding agents changing the code
should read [AGENTS.md](AGENTS.md) first. Changing AGENTS.md itself? [evals/agent-onboarding](evals/agent-onboarding/README.md)
is how its runbook is tested with fresh agents.
