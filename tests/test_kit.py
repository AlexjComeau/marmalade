"""The framework knowledge behind `audit --kit`: detection from made-up repositories and pages, and the checklist."""
import json
import tempfile
import unittest
from pathlib import Path

try:
    import tidy  # noqa: F401
except ImportError:
    from tests import tidy  # noqa: F401

from marmalade import kit

FILES = [{"name": "robots.txt", "what": "lets AI search bots in.", "goes": "root"},
         {"name": "identity.jsonld", "what": "says who the site belongs to", "goes": "head"},
         {"name": "marmalade.yml", "what": "checks the site weekly", "goes": "ci"},
         {"name": "twins/pricing.md", "what": "a text copy of /pricing", "goes": "build"}]


def repo(*files, packages=(), dev=()):
    root = Path(tempfile.mkdtemp())
    if packages or dev:
        (root / "package.json").write_text(json.dumps({"dependencies": dict.fromkeys(packages, "1"),
                                                       "devDependencies": dict.fromkeys(dev, "1")}))
    for name in files:
        path = root / name
        if name.endswith("/"):
            path.mkdir(parents=True, exist_ok=True)
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("")
    return root


class Detect(unittest.TestCase):
    def found(self, **kwargs):
        return kit.detect(**kwargs)["framework"]

    def test_each_package_names_its_framework(self):
        for package, key in (("next", "nextjs"), ("astro", "astro"), ("@docusaurus/core", "docusaurus"), ("nuxt", "nuxt"),
                             ("@sveltejs/kit", "sveltekit"), ("gatsby", "gatsby"), ("@11ty/eleventy", "eleventy")):
            self.assertEqual(kit.detect(repo(packages=[package])),
                             {"framework": key, "evidence": f"package.json lists {package}"})
            self.assertEqual(self.found(repo=repo(dev=[package, "vite"])), key)

    def test_vite_needs_its_entry_page(self):
        self.assertEqual(self.found(repo=repo("index.html", dev=["vite"])), "vite")
        self.assertEqual(self.found(repo=repo(dev=["vite"])), "static")

    def test_hugo_and_jekyll_folders(self):
        self.assertEqual(self.found(repo=repo("hugo.toml")), "hugo")
        self.assertEqual(self.found(repo=repo("config/_default/hugo.toml")), "hugo")
        self.assertEqual(self.found(repo=repo("config.toml", "content/", "themes/")), "hugo")
        self.assertEqual(self.found(repo=repo("_config.yml")), "jekyll")
        self.assertEqual(self.found(repo=repo("_config.yml", dev=["vite"])), "jekyll")

    def test_look_alikes_are_not_claimed(self):
        self.assertEqual(self.found(repo=repo("config.toml")), "static")
        self.assertEqual(self.found(repo=repo("config.toml", "content/", "themes/", "templates/")), "static")
        self.assertEqual(self.found(repo=repo("_config.yml", packages=["hexo"])), "static")
        self.assertEqual(self.found(repo=repo(packages=["next-themes", "astro-icon"])), "static")

    def test_two_frameworks_in_package_json_decide_nothing(self):
        self.assertEqual(kit.detect(repo(packages=["next", "astro"])),
                         {"framework": "static", "evidence": "no framework found"})

    def test_broken_or_huge_package_json_does_not_raise(self):
        for text in ('{"dependencies": {', "[1]", '{"dependencies": ["next"]}', "[" * 100_000,
                     '{"dependencies": {"next": "1"}, "x": "' + "a" * kit.LIMIT + '"}'):
            root = repo()
            (root / "package.json").write_text(text)
            self.assertEqual(self.found(repo=root), "static")

    def test_generator_tag(self):
        for content, key in (("Hugo 0.140.0", "hugo"), ("Astro v5.1", "astro"), ("Docusaurus v3.6", "docusaurus"),
                             ("Jekyll v4.3", "jekyll"), ("Gatsby 5.1", "gatsby"), ("Eleventy v3.0", "eleventy")):
            self.assertEqual(self.found(html=f'<meta name="generator" content="{content}">'), key)
        self.assertEqual(self.found(html='<meta name="generator" content="PageMaker 9">'), "static")

    def test_asset_paths_and_header(self):
        self.assertEqual(kit.detect(html='<script src="/_next/static/a.js"></script>'),
                         {"framework": "nextjs", "evidence": "the page loads files from /_next/"})
        self.assertEqual(self.found(html='<link rel="stylesheet" href="/_astro/a.css">'), "astro")
        self.assertEqual(self.found(headers={"X-Powered-By": "Nuxt"}), "nuxt")
        self.assertEqual(self.found(headers={"x-powered-by": "Express"}), "static")

    def test_mentions_and_other_sites_files_are_not_signals(self):
        page = '<p>Next.js serves /_next/ files</p><script src="https://cdn.example/_next/a.js"></script>'
        self.assertEqual(self.found(html=page), "static")

    def test_conflicting_page_signals(self):
        both = '<script src="/_next/a.js"></script><script src="/_nuxt/b.js"></script>'
        self.assertEqual(self.found(html=both), "static")
        self.assertEqual(self.found(html='<meta name="generator" content="Hugo 1">' + both), "hugo")

    def test_repository_wins_over_page_and_an_empty_one_falls_back(self):
        page = '<meta name="generator" content="Hugo 1">'
        self.assertEqual(self.found(repo=repo(packages=["gatsby"]), html=page), "gatsby")
        self.assertEqual(self.found(repo=repo(), html=page), "hugo")


class Checklist(unittest.TestCase):
    def test_next_names_its_folders_and_commands(self):
        text = kit.checklist("nextjs", FILES, "https://acme.example/")
        for part in ("Put `robots.txt` in `public/`", "app/layout.tsx", "`marmalade twins --from out acme.example`",
                     "`.github/workflows/marmalade.yml`", "Do not commit `twins/pricing.md`",
                     "`marmalade audit acme.example`", "lets AI search bots in.\n", "IndexNow key file is meant to be public"):
            self.assertIn(part, text)

    def test_jekyll_uses_the_root_and_a_given_build_folder(self):
        text = kit.checklist("jekyll", FILES, "acme.example", build_dir="docs/")
        self.assertIn("Put `robots.txt` in the folder the site is published from (the repository root, unless a build writes the site elsewhere)", text)
        self.assertIn("`marmalade twins --from docs acme.example`", text)
        self.assertNotIn("_site", text)

    def test_a_site_with_no_build_is_not_told_to_build(self):
        text = kit.checklist("static", FILES, "acme.example")
        self.assertIn("`marmalade twins --from . acme.example`", text)
        self.assertIn("Copy what is in `twins/pricing.md` into the published folder", text)
        self.assertNotIn("Build the site", text)

    def test_steps_are_numbered_in_order(self):
        text = kit.checklist("astro", FILES, "acme.example")
        numbers = [int(line.split(".")[0]) for line in text.splitlines() if line[:1].isdigit()]
        self.assertEqual(numbers, list(range(1, len(FILES) + 5)))

    def test_every_framework_writes_one_and_says_when_it_is_unconfirmed(self):
        for key, fw in kit.FRAMEWORKS.items():
            text = kit.checklist(key, FILES, "acme.example")
            self.assertIn(fw["head"], text)
            self.assertEqual("not confirmed" in text, not fw["verified"], key)


if __name__ == "__main__":
    unittest.main()
