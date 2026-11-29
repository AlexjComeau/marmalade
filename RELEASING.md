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

1. Set the version in `pyproject.toml`, `marmalade/__init__.py` and the three plugin manifests in `plugin/` (`.claude-plugin`, `.codex-plugin`, `.cursor-plugin`),
   and add a section to `CHANGELOG.md`.
2. Run the tests: `python3 -m unittest discover -s tests`.
3. Commit, then tag and push the tag:

   ```bash
   git tag v0.1.0
   git push origin v0.1.0
   ```

4. Watch the release run in the Actions tab. When it is green, `pipx install marmalade-ai` installs it.

## After the first release

Change every install line from `pipx install git+https://github.com/AlexjComeau/marmalade` to
`pipx install marmalade-ai`. `git grep -l "pipx install git+"` lists the files: the README and its
translations, AGENTS.md, llms.txt, the quick start and FAQ, the setup command and the main skill.

The scheduled-scan workflow that `marmalade schedule --github` writes installs from GitHub. After the
first PyPI release, change its install line to `pip install marmalade-ai==VERSION` so people's weekly runs
do not change under them.
