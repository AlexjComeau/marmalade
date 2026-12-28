# Releasing

Releases go to PyPI as `marmalade-ai`, so people can install with `pipx install marmalade-ai`. The
workflow in `.github/workflows/release.yml` builds and publishes when a version tag is pushed. It uses
PyPI's trusted publishing, so no PyPI token is stored in GitHub or anywhere else.

## Once, before the first release

1. Sign in at https://pypi.org (make an account if needed) and open
   https://pypi.org/manage/account/publishing/.
2. Add a pending publisher: project name `marmalade-ai`, owner `AlexjComeau`, repository `marmalade`,
   workflow `release.yml`, environment `pypi`.
3. In this repository on GitHub, add an environment called `pypi` (Settings, Environments).

## Once, right after the repository goes public

- Settings, Pages, Source: GitHub Actions. The `demo site` workflow then publishes the demo report and the
  PostHog example at https://alexjcomeau.github.io/marmalade/, which the README links to. It skips itself
  while the repository is private. Then run `demo site` once from the Actions tab, so the links work
  before the next push.

## Each release

1. Set the version in `pyproject.toml`, `marmalade/__init__.py` and the three plugin manifests in `plugin/` (`.claude-plugin`, `.codex-plugin`, `.cursor-plugin`), and both versions in `server.json` (the MCP Registry entry), then run `python3 scripts/plugin_directory.py` so `plugin-directory/` follows (a test fails when it does not),
   and add a section to `CHANGELOG.md`.
2. Run every check: `python3 scripts/verify.py`. It runs the tests (`python3 -m unittest discover -s tests`), the generated-file checks, ruff, pyright, and builds the wheel and runs it from a clean environment. The release workflow runs the tests and the wheel checks again before it publishes.
3. Commit, then tag and push the tag:

   ```bash
   git tag v0.1.0
   git push origin v0.1.0
   ```

4. Watch the release run in the Actions tab. When it is green, `pipx install marmalade-ai` installs it.
5. Build the desktop bundle outside `dist/` and attach it to the version's GitHub release. If the tag has no release yet,
   make it first, with that version's section of `CHANGELOG.md` as its notes:

   ```bash
   python3 scripts/mcpb.py --out build/marmalade-0.1.0.mcpb
   gh release upload v0.1.0 build/marmalade-0.1.0.mcpb
   ```

   [docs/desktop.md](docs/desktop.md) sends people to that file.

## Install lines and the scheduled workflow

Since 0.1.0 (29 Nov 2026) every install line points at PyPI: `pipx install marmalade-ai`, or
`uv tool install marmalade-ai`. The scheduled-scan workflow that `marmalade schedule --github` writes pins
the version that wrote it (`pip install marmalade-ai==VERSION`), so people's weekly runs do not change under
them. For each new release, after changing the version, regenerate `examples/scheduled-scan/marmalade.yml`
with `python3 -c "from marmalade import schedule; open('examples/scheduled-scan/marmalade.yml', 'w').write(schedule.github_workflow())"`:
a test checks that the two match.
