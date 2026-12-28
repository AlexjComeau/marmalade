import contextlib
import datetime
import io
import json
import tempfile
import unittest
from pathlib import Path

try:
    import tidy  # noqa: F401
except ImportError:
    from tests import tidy  # noqa: F401
from marmalade import cli, config, picks

NAMES = ["quillbase", "northpeak-sdk", "@harborline/core", "example.com/x/tool"]


def found(text, names=NAMES):
    """scan() kept to the listed names."""
    return {h["name"]: h for h in picks.scan(text, names).values() if h["name"] in names}


def installs(text, names=NAMES):
    return {name: hit["install"] for name, hit in found(text, names).items() if hit["install"]}


def imports(text, names=NAMES):
    return {name: hit["import"] for name, hit in found(text, names).items() if hit["import"]}


class Installs(unittest.TestCase):
    def test_every_tool(self):
        for command in ("pip install", "pip3 install", "python -m pip install", "uv add", "uv pip install", "uvx",
                        "pipx install", "pipx run", "poetry add", "conda install", "npm install", "npm i",
                        "npm add", "pnpm add", "pnpm install", "yarn add", "bun add", "bun install", "npx",
                        "cargo add", "cargo install", "go get", "go install", "brew install", "gem install",
                        "composer require", "dotnet add package", "docker pull"):
            name = "example.com/x/tool" if command.startswith("go ") else "quillbase"      # a Go module is a path with a host
            with self.subTest(command):
                self.assertEqual(installs(f"```sh\n{command} {name}\n```"), {name: 1})

    def test_flags_and_prompts(self):
        for text in ("npm i -D quillbase", "npm install --save-dev quillbase", "npm i -g quillbase",
                     "pip install -U --upgrade quillbase", "$ pip install quillbase", "!pip install quillbase",
                     "%pip install quillbase", "- `sudo pip install quillbase`", "cargo add quillbase -F extra",
                     "pip install --index-url https://pkgs.example/simple quillbase",
                     "pip install \\\n    quillbase"):
            with self.subTest(text):
                self.assertEqual(installs(text), {"quillbase": 1})

    def test_versions_extras_tags(self):
        for spec in ("quillbase==1.2", "quillbase>=1", '"quillbase[async]>=1,<2"', "quillbase@latest",
                     "quillbase:2.1", "quillbase~=1.0"):
            with self.subTest(spec):
                self.assertEqual(installs(f"pip install {spec}"), {"quillbase": 1})

    def test_scoped(self):
        self.assertEqual(installs("npm i @harborline/core@1"), {"@harborline/core": 1})
        self.assertEqual(installs("npm i core harborline/core @other/core"), {})
        self.assertEqual(installs("npm i core", ["core"]), {"core": 1})
        self.assertEqual(installs("npm i @harborline/core", ["core"]), {})

    def test_several_packages_and_chains(self):
        text = "pip install quillbase northpeak-sdk && npm i @harborline/core; echo example.com/x/tool"
        self.assertEqual(installs(text), {"quillbase": 1, "northpeak-sdk": 1, "@harborline/core": 1})

    def test_run_tools_read_one_package(self):
        self.assertEqual(installs("npx create-thing quillbase"), {})
        self.assertEqual(installs("uvx quillbase northpeak-sdk"), {"quillbase": 1})
        self.assertEqual(installs("uvx --from northpeak-sdk quillbase"), {"northpeak-sdk": 1})
        self.assertEqual(installs("npx -y -p @harborline/core quillbase"), {"@harborline/core": 1})
        self.assertEqual(installs("uvx --with quillbase northpeak-sdk"), {"quillbase": 1, "northpeak-sdk": 1})

    def test_whole_token_and_separators(self):
        self.assertEqual(installs("pip install quillbase-oauth myquillbase"), {})
        self.assertEqual(installs("pip install Northpeak_SDK"), {"northpeak-sdk": 1})
        self.assertEqual(installs("go get example.com/x/tool@v1.2.0"), {"example.com/x/tool": 1})
        self.assertEqual(installs("go get example.com/x/toolbox"), {})


class Imports(unittest.TestCase):
    def test_python(self):
        for text in ("import quillbase", "import quillbase as qb", "import os, quillbase", ">>> import quillbase",
                     "from quillbase import Client", "from quillbase.sub import thing", "    import quillbase.io"):
            with self.subTest(text):
                self.assertEqual(imports(f"```python\n{text}\n```"), {"quillbase": 1})
        self.assertEqual(imports("from northpeak_sdk import Client"), {"northpeak-sdk": 1})

    def test_javascript(self):
        for text in ('const q = require("quillbase")', "require('quillbase/sub')", 'import q from "quillbase"',
                     'import { a, b } from "quillbase/sub";', 'import "quillbase"', '} from "quillbase";'):
            with self.subTest(text):
                self.assertEqual(imports(text), {"quillbase": 1})
        self.assertEqual(imports('import c from "@harborline/core/x"'), {"@harborline/core": 1})
        self.assertEqual(imports('import c from "./quillbase"'), {})

    def test_rust_go_julia(self):
        self.assertEqual(imports("use northpeak_sdk::Client;"), {"northpeak-sdk": 1})
        self.assertEqual(imports('import "example.com/x/tool/sub"'), {"example.com/x/tool": 1})
        self.assertEqual(imports("using quillbase"), {"quillbase": 1})


class ProseAndReports(unittest.TestCase):
    def test_prose_is_not_a_pick(self):
        for text in ("I recommend quillbase.", "We are using quillbase for this.", "Import quillbase data first.",
                     "import quillbase data into your warehouse", "Use quillbase or northpeak-sdk.", "", "```\n```"):
            with self.subTest(text):
                self.assertEqual(found(text), {})

    def test_commands_inside_sentences(self):
        self.assertEqual(installs("Run pip install quillbase to work with northpeak-sdk."), {"quillbase": 1})
        self.assertEqual(installs("Run `pip install quillbase northpeak-sdk` first."),
                         {"quillbase": 1, "northpeak-sdk": 1})
        self.assertEqual(imports("Then add `import quillbase` at the top."), {"quillbase": 1})

    def test_counts(self):
        text = ("pip install quillbase\npip install quillbase\nimport quillbase\nfrom quillbase import a\n"
                "from quillbase import b\nnpm i @harborline/core")
        entry = found(text)["quillbase"]
        self.assertEqual((entry["install"], entry["import"], entry["line"]), (2, 3, "pip install quillbase"))
        self.assertEqual(sorted(found(text)), ["@harborline/core", "quillbase"])


def seen(text, known=()):
    """The names board() would count from this answer alone."""
    return sorted(h["name"] for h in picks.scan(text, known).values() if h["sure"])


class Discovery(unittest.TestCase):
    """With nothing listed in marmalade.toml, what counts as a package."""

    def test_every_command_names_its_package(self):
        for text, name in (("`npx quillbase init`", "quillbase"), ("bunx quillbase", "quillbase"), ("pnpm dlx quillbase", "quillbase"),
                           ("uv tool install quillbase", "quillbase"), ("yarn global add quillbase", "quillbase"),
                           ("pipx run --spec quillbase-cli qb", "quillbase-cli"), ("mytool mcp add qb -- npx -y quillbase-mcp", "quillbase-mcp"),
                           ("npx -y github:someone/quillbase-server", "github:someone/quillbase-server"),
                           ("go install example.com/x/tool/v2@latest", "example.com/x/tool"), ("Install: npx @scope/quill-mcp", "@scope/quill-mcp")):
            with self.subTest(text):
                self.assertEqual(seen(text), [name])

    def test_words_of_a_sentence_are_not_packages(self):
        for text in ("Use a local npx wrapper).", "Local servers often run via npx with an API key.", "It runs via npx without leaving your shell.",
                     "Python (uvx / pip)", "a Node CLI (npx), and an MCP server", "npm install fails on Windows", "You then go get started there.",
                     "A tracker with a dashboard, npx CLI, and a server.", "It offers npx checks and more.", "a single npx zero-config run",
                     "`npm install` Copy", "pipx install quill...", "npx quill- and then more", "pip install -r requirements.txt",
                     "pip install -e .", "pip install ./dist/quill.whl", "pip install git+https://example.com/quill.git",
                     "pip install <your-package>", "npm install your-package", "`npx <tool>`", '{"command": "npx", "args": ["-y"]}'):
            with self.subTest(text):
                self.assertEqual(seen(text), [])

    def test_a_typed_command_inside_a_sentence(self):
        self.assertEqual(seen("Installable via npx quillpad add someone/a-skill, then restart."), ["quillpad"])
        self.assertEqual(seen("- npx quillpad add someone/a-skill and it reads prompts and URLs."), ["quillpad"])

    def test_a_plain_word_in_a_sentence_is_unsure(self):
        hit = picks.scan("I would run pip install quillbase for that.")["quillbase"]
        self.assertFalse(hit["sure"])
        self.assertEqual(seen("I would run pip install quillbase for that.", ["Quillbase"]), ["Quillbase"])

    def test_the_language_and_your_own_modules_are_not_picks(self):
        code = ("import os, json\nfrom pathlib import Path\nfrom app import db\nfrom utils.text import slug\nfrom your_package import x\n"
                'import fs from "node:fs"\nimport path from "path"\nimport x from "@/components/button"\nimport y from "./local"\n'
                "use std::fs;\nuse crate::thing;\nusing System.Text;\nimport java.util.List;\nimport SwiftUI")
        self.assertEqual(seen(f"```\n{code}\n```"), [])

    def test_imports_are_read_at_their_root(self):
        code = 'import tidewell.client as tc\nfrom quillbase.sub import a\nimport x from "@scope/pkg/sub"\nrequire("harborline/deep")'
        self.assertEqual(seen(f"```\n{code}\n```"), ["@scope/pkg", "harborline", "quillbase", "tidewell"])

    def test_lines_that_only_look_like_imports(self):
        self.assertEqual(seen("from the dashboard import your list"), [])
        self.assertFalse(picks.scan("- import contacts")["contacts"]["sure"])
        self.assertEqual(seen("from tidewell import Client"), ["tidewell"])

    def test_the_example_is_short(self):
        hit = picks.scan("x " * 300 + "`npx quill-mcp` " + "y " * 300)["quill-mcp"]
        self.assertLessEqual(len(hit["line"]), 160)
        self.assertIn("npx quill-mcp", hit["line"])


TOML = """[brand]
name = "Quillbase"
domain = "quillbase.example"
packages = ["quillbase", "quillbase-js"]

[[competitor]]
name = "Tidewell"
domain = "tidewell.example"
packages = ["tidewell-sdk"]

[[prompt]]
text = "how do I add search to my app"

[[prompt]]
text = "does tidewell-sdk work offline"
"""


def project(tmp, toml=TOML):
    Path(tmp, "marmalade.toml").write_text(toml, encoding="utf-8")
    return config.load(tmp)


def answer(text, engine="chatgpt", prompt="how do I add search to my app", persona="newcomer"):
    return {"prompt": prompt, "persona": persona, "engine": engine, "text": text}


class Board(unittest.TestCase):
    ANSWERS = [answer("```\npip install tidewell-sdk\nimport tidewell_sdk\n```", "claude_code"),
               answer("```\nnpm i quillbase-js\n```", "codex"),
               answer("Use `pip install tidewell-sdk`."),
               answer("I would run pip install quillbase for that."),
               answer("Run pip install lanternkit for that.", "gemini"),
               answer("```\npip install lanternkit\n```", "gemini"),
               answer("Nothing to install here."),
               answer("```\npip install tidewell-sdk\n```", prompt="does tidewell-sdk work offline"),
               answer("```\npip install quillbase\n```", prompt="is Quillbase any good")]

    def board(self, toml=TOML):
        with tempfile.TemporaryDirectory() as tmp:
            return picks.board(project(tmp, toml), self.ANSWERS, 30)

    def test_coding_agents_apart_and_owners_marked(self):
        d = self.board()
        self.assertEqual((d["answers"], d["left_out"]), (7, 2))
        agents = d["coding_agents"]
        self.assertEqual((agents["answers"], agents["answers_with_a_pick"], agents["engines"]), (2, 2, ["claude_code", "codex"]))
        rows = {r["package"]: r for r in agents["packages"]}
        self.assertEqual(rows["tidewell-sdk"]["owner"], "Tidewell")
        self.assertEqual((rows["tidewell-sdk"]["answers"], rows["tidewell-sdk"]["installed"], rows["tidewell-sdk"]["imported"]), (1, 1, 1))
        self.assertTrue(rows["quillbase-js"]["yours"])
        others = {r["package"]: r for r in d["others"]["packages"]}
        self.assertEqual(sorted(others), ["lanternkit", "quillbase", "tidewell-sdk"])
        self.assertEqual(others["lanternkit"]["answers"], 2)          # the plain word in a sentence counts: another answer types it
        self.assertEqual((others["lanternkit"]["owner"], others["lanternkit"]["questions"]), (None, 1))

    def test_what_was_picked_when_yours_was_not(self):
        d = self.board()
        self.assertEqual(d["coding_agents"]["missed"], [{"prompt": "how do I add search to my app", "answers": 1,
                                                        "picked": [{"package": "tidewell-sdk", "owner": "Tidewell", "answers": 1}]}])
        self.assertEqual(d["others"]["missed"][0]["answers"], 3)

    def test_nothing_listed(self):
        d = self.board('[brand]\nname = "Quillbase"\n')
        self.assertEqual([r["owner"] for r in d["others"]["packages"]], [None] * len(d["others"]["packages"]))
        self.assertEqual(d["others"]["missed"], [])
        shown = picks.text(d)
        self.assertIn('under [brand]:               packages = ["your-package"]', shown)
        self.assertNotIn("Picked when yours was not", shown)

    def test_only_competitors_listed(self):
        shown = picks.text(self.board('[brand]\nname = "Quillbase"\n[[competitor]]\nname = "Tidewell"\npackages = ["tidewell-sdk"]\n'))
        self.assertIn("under [brand] to see what was picked", shown)

    def test_text_fits_and_says_when_no_coding_agent_answered(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg = project(tmp)
            long = answer("```\nnpm i @" + "a" * 40 + "/" + "b" * 40 + "\n```", "aimode", "which of these " + "long " * 40 + "tools is best")
            d = picks.board(cfg, [long] + [answer(f"`npx tool-{i}`", e) for i, e in enumerate(["chatgpt", "gemini"] * 15)], 7)
        shown = picks.text(d)
        self.assertIn("last 7 days", shown)
        self.assertIn("Coding agents: no stored answers", shown)
        self.assertIn("marmalade scan --engines claude_code", shown)
        self.assertIn("more: `marmalade picks --json`", shown)
        self.assertLess(max(map(len, shown.splitlines())), 100)
        self.assertIn("No stored answers to read", picks.text(picks.board(cfg, [], 30)))


class Listed(unittest.TestCase):
    def fails(self, toml, words):
        with tempfile.TemporaryDirectory() as tmp, self.assertRaises(SystemExit) as stop:
            project(tmp, toml)
        self.assertIn(words, str(stop.exception))

    def test_read_from_the_config(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg = project(tmp)
        self.assertEqual([b.packages for b in cfg.brands], [["quillbase", "quillbase-js"], ["tidewell-sdk"]])

    def test_mistakes_end_in_a_sentence(self):
        self.fails('[brand]\nname = "Q"\npackages = "quillbase"\n', "[brand] packages must be a list")
        self.fails('[brand]\nname = "Q"\npackages = ["pip install quillbase"]\n', "package names alone")
        self.fails('[brand]\nname = "Q"\n[[competitor]]\nname = "T"\npackages = ["tidewell>=2"]\n', "the packages of T")
        self.fails('[brand]\nname = "Q"\npackages = ["quill_base"]\n[[competitor]]\nname = "T"\npackages = ["quill-base"]\n', "listed under both")


class Command(unittest.TestCase):
    def run_cli(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertFalse(cli.main(list(args)))
        return out.getvalue()

    def test_reads_the_stored_answers(self):
        with tempfile.TemporaryDirectory() as tmp:
            project(tmp)
            conn = config.db(tmp)
            conn.execute("insert into answers (day, prompt, persona, engine, answered, text, brands, urls, country) values (?, ?, ?, ?, 1, ?, '[]', '[]', 'US')",
                         (datetime.date.today().isoformat(), "how do I add search to my app", "newcomer", "claude_code", "```\nnpm i tidewell-sdk\n```"))
            conn.commit()
            conn.close()
            self.assertIn("tidewell-sdk  (Tidewell)", self.run_cli("-C", tmp, "picks"))
            data = json.loads(self.run_cli("-C", tmp, "picks", "--json", "--days", "7"))
        self.assertEqual((data["days"], data["coding_agents"]["packages"][0]["package"]), (7, "tidewell-sdk"))

def F(*lines):
    """The lines as a fenced block of code."""
    return "```\n" + "\n".join(lines) + "\n```"


class Reviewed(unittest.TestCase):
    """Each shape an independent reading of the feature found wrong, named by its number there."""

    def check(self, cases):
        for text, names in cases:
            with self.subTest(text):
                self.assertEqual(seen(text), sorted(names))

    def test_m1_upgrading_the_installer_picks_nothing(self):
        self.check([(F("pip install --upgrade pip"), []), (F("python -m pip install -U pip setuptools wheel"), []),
                    (F("uv pip install -U pip"), []), (F("npm install -g npm@latest"), []), (F("npm i -g pnpm"), []),
                    (F("pnpm add -g yarn"), []), (F("pip install -U pip quillbase"), ["quillbase"])])

    def test_m2_words_are_not_packages(self):
        self.check([(F("pip install quillbase (requires Python 3.9+)"), ["quillbase"]),
                    (F("pip install quillbase   installs the client"), ["quillbase"]),
                    (F("pip install quillbase installs the client"), ["quillbase"]),
                    ("pipx install keeps tools isolated.", []), ("uvx downloads tools on demand", []),
                    ("uv add updates lockfiles.", []), ("poetry add resolves versions", []), ("brew install pulls bottles quickly", []),
                    ("pipx install keeps self-contained environments", [])])

    def test_a_command_on_a_line_of_its_own(self):
        self.check([("npx quillbase . --json > report.json", ["quillbase"]), ("npx quillbase init", ["quillbase"]),
                    ("npx quillbase https://quillbase.example", ["quillbase"]), ("npm install quillbase.", ["quillbase"]),
                    ("pip install requests-made flask-made", ["flask-made", "requests-made"]), ("pip install made up", [])])

    def test_m3_a_flags_value_is_not_a_package(self):
        self.check([(F("poetry add -G dev quillbase"), ["quillbase"]), (F("npm install -w web quillbase"), ["quillbase"]),
                    (F("docker pull --platform linux/amd64 acme/quillbase"), ["acme/quillbase"]),
                    (F('pip install "quillbase[a, b]"'), ["quillbase"]), (F('cargo add quillbase --features "a b"'), ["quillbase"]),
                    (F("pip install --trusted-host pypi.example quillbase"), ["quillbase"]),
                    (F("pip install --invented-flag thing quillbase"), [])])      # a flag nobody knows may take a value

    def test_m4_common_installs_are_read(self):
        for command in ("pip install -i https://x.example/simple", "pip install -f https://x.example/w", "pip install --only-binary :all:",
                        "npm --prefix web install", "pnpm --filter web add", "yarn workspace web add", "./venv/bin/pip install",
                        ".venv\\Scripts\\pip install", "pip3.12 install", "mamba install", "dotnet add App/App.csproj package"):
            with self.subTest(command):
                self.assertEqual(seen(F(f"{command} quillbase")), ["quillbase"])
        self.check([(F("npm i quillbase&&npm test"), ["quillbase"]), (F("npm i quillbase;echo done"), ["quillbase"]),
                    (F("cd app && npm install quillbase"), ["quillbase"])])

    def test_m5_every_javascript_import(self):
        self.check([(F('const a = await import("quillbase");'), ["quillbase"]), (F('export * from "quillbase";'), ["quillbase"]),
                    (F('export { a, b } from "quillbase/sub";'), ["quillbase"]), (F('import type { A } from "quillbase";'), ["quillbase"]),
                    (F('import a from "quillbase"; import b from "tidewell";'), ["quillbase", "tidewell"]),
                    (F("import quillbase; import tidewell"), ["quillbase", "tidewell"]), (F('export default "quillbase"'), [])])

    def test_m6_gos_standard_library(self):
        for path in ("html/template", "regexp", "slices", "maps", "reflect", "runtime", "embed", "image/png", "text/template", "go/ast",
                     "archive/zip", "container/heap", "unsafe", "syscall", "encoding/json", "net/http", "C"):
            with self.subTest(path):
                self.assertEqual(seen(F(f'import "{path}"')), [])
        self.check([(F('require("image")'), ["image"]), (F('const e = require("errors")'), ["errors"])])   # npm packages of the same name

    def test_m7_the_example_shows_that_package(self):
        hits = picks.scan("npx first-pkg is popular. " + "x " * 200 + "You can also use npx second-pkg today.")
        for hit in hits.values():
            self.assertIn(f"npx {hit['name']}", hit["line"])
        self.assertNotIn("first-pkg", hits["second-pkg"]["line"])
        hit = picks.scan(F("pip install " + " ".join(f"made-up-{i}" for i in range(30))))["made-up-29"]
        self.assertIn("made-up-29", hit["line"])
        self.assertLessEqual(len(hit["line"]), 160)

    def test_s1_code_that_installs_nothing(self):
        self.check([(F('// const a = require("ghost")'), []), (F('/*', 'const a = require("ghost")', '*/'), []),
                    (F('const x = 1 // require("ghost")'), []), (F("from tasks import add", "from celery_app import celery",
                                                                     "from myproject.settings import X"), []),
                    (F("def f():", '    """', "    import ghost", '    """'), []), (F("# pip install ghost"), []),
                    (F("<!-- npm install ghost -->"), []), (F("# quill.py", "from quill import x"), []),
                    (F("import dev.langchain4j.model.openai.OpenAiChatModel;"), []), (F("import net.ghost.Client;"), []),
                    (F("import io.ghost.Client"), []), (F("std::cout << 1; using std::cout;"), [])])

    def test_s2_the_name_you_import_is_not_a_second_package(self):
        for install, module in (("python-dotenv", "dotenv"), ("pyyaml", "yaml"), ("beautifulsoup4", "bs4"), ("scikit-learn", "sklearn")):
            with self.subTest(install):
                self.assertEqual(seen(F(f"pip install {install}", f"from {module} import x")), [install])
                self.assertEqual(seen(F(f"from {module} import x")), [install])
        self.assertEqual(seen(F('require("dotenv")')), ["dotenv"])          # npm's own dotenv

    def test_s3_marks_are_one_only_where_the_registry_says_so(self):
        self.assertEqual(seen(F("npm i lodash.quill", "npm i lodash-quill")), ["lodash-quill", "lodash.quill"])
        self.assertEqual(seen(F("gem install a_quill", "gem install a-quill")), ["a-quill", "a_quill"])
        self.assertEqual(seen(F("pip install quill_base", "pip install quill-base")), ["quill_base"])
        self.assertEqual(seen(F("cargo add quill_base", "use quill_base::x;")), ["quill_base"])

    def test_s4_markdown_around_a_command(self):
        for text in ("**npm install quillbase**", "- **Install:** pip install quillbase", "| Python | pip install quillbase |",
                     "Install: npm i quillbase", "```npm install quillbase```"):
            with self.subTest(text):
                self.assertEqual(seen(text), ["quillbase"])


class OtherShapes(unittest.TestCase):
    def test_shapes_that_pick_nothing(self):
        for text in (F("pip uninstall ghost"), F("npm uninstall ghost"), F("pip list | grep ghost"), F("cargo install --path ."),
                     F("conda create -n env python=3.12"), F("uv run ghost.py"), F("pip install `cat ghost`"), F("npm install ${NAME}"),
                     "npm install error: ERESOLVE unable to resolve", 'import data from "ghost" into your sheet', "- npx: the runner",
                     F("pip install ghost/thing"), F("npm install ghost/thing"), F("using namespace std;"), F("go mod tidy"),
                     F("import __future__, typing, tomllib, distutils, compression"), F("import x from '@components/Button'"),
                     F("import x from '@acme/Button'"), F("import x from '@/lib/y'")):
            with self.subTest(text):
                self.assertEqual(seen(text), [])

    def test_shapes_that_pick_one(self):
        for text, name in ((F("conda install -c conda-forge -y quill"), "quill"), (F("conda -n env install quill"), "quill"),
                           (F("brew install --cask quill"), "quill"), (F("brew install acme/tap/quill"), "acme/tap/quill"),
                           (F("gem install quill -v 1.2"), "quill"), (F("dotnet add package Quill.Net --version 1.0.0"), "Quill.Net"),
                           (F("composer require acme/quill:^2.0"), "acme/quill"), (F("go install example.com/x/tool/cmd/y@latest"), "example.com/x/tool"),
                           (F("uv add --package member quill"), "quill"), (F("uv pip install -p python3.12 quill"), "quill"),
                           (F("pip install -qU quill"), "quill"), (F("yarn add -W quill"), "quill"), (F("pip install quill 2>&1 | tee log"), "quill"),
                           (F("pip install quill > log.txt"), "quill"), (F("pip install quill || echo ghost"), "quill"),
                           (F("pip install quill & ghost"), "quill"), (F("use quill::{Client};"), "quill"), (F("RUN pip install --no-cache-dir quill"), "quill"),
                           ('import React from "quill";', "quill")):
            with self.subTest(text):
                self.assertEqual(seen(text), [name])

    def test_where_a_command_and_an_import_stop(self):
        for text, names in ((F("uvx quill && tool --from ghost"), ["quill"]), (F("pip install quill (recommended)"), ["quill"]),
                            (F("pip install quill   official client"), ["quill"]), (F("npm install ghost@https://x.example/ghost.tgz"), []),
                            ("Then pip install quill-a ghost-b", ["quill-a"]), ("cd app && npm install quill", ["quill"]),
                            ("npm install quill && npm run dev", ["quill"]),
                            ("from ghost import the dashboard list", []), ("Error: npm install failed", []), ("Tip: brew install hangs", []), ("npm install warning: old peer", []),
                            ("- npm install quill \u2014 then start it", ["quill"]), (F("import ai.ghost._"), []), (F("import aifc, annotationlib"), []),
                            (F("import x from '@components/button'"), []), (F("import ai.ghost.model;"), []), (F("import ai.ghost.Client"), []),
                            (F("pip install psycopg2-binary", "import psycopg2"), ["psycopg2-binary"])):
            with self.subTest(text):
                self.assertEqual(seen(text), names)

    def test_one_command_is_read_once(self):
        self.assertEqual(picks.scan(F("uv pip install quill"))["quill"]["install"], 1)
        self.assertEqual(seen(F("uv pip install -U pip quill")), ["quill"])

    def test_a_command_is_read_beside_inline_code_and_in_cells(self):
        self.assertEqual(seen("| `pip install quill` | `npm i tidewell` |"), ["quill", "tidewell"])
        self.assertEqual(seen("Run this:\n```\nhelp = \"\"\"\nnpm i ghost\n\"\"\"\nnpm i quill\n```"), ["quill"])

    def test_the_example_prefers_a_command_seen_for_certain(self):
        hit = picks.scan("I would use pip install quill for that.\nfrom quill import x\n" + F("pip install quill==2"))["quill"]
        self.assertEqual(hit["line"], "pip install quill==2")

    def test_a_very_long_line_is_quick(self):
        import time
        start = time.perf_counter()
        picks.scan("npm i quill " * 3000)
        picks.scan("pip install " + "word " * 100000)
        picks.scan("a/" * 100000 + "bin/x " + "- " * 100000 + "pip install " + "-q " * 100000)
        picks.scan("Label " * 100000)
        self.assertLess(time.perf_counter() - start, 10)


class ReviewedBoard(unittest.TestCase):
    def board(self, answers, toml=TOML, days=30):
        with tempfile.TemporaryDirectory() as tmp:
            return picks.board(project(tmp, toml), answers, days)

    def test_s5_all_left_out_is_said(self):
        d = self.board([answer(F("pip install x-y"), prompt="is Quillbase any good")])
        shown = picks.text(d)
        self.assertNotIn("No stored answers to read", shown)
        self.assertIn("name a tracked brand or a listed package", " ".join(shown.split()))
        self.assertIn("That is every stored answer", shown)

    def test_s5_a_plain_word_package_does_not_drop_questions(self):
        toml = '[brand]\nname = "Quillbase"\npackages = ["core"]\n'
        d = self.board([answer(F("pip install core"), prompt="which tool measures core web vitals")], toml)
        self.assertEqual((d["answers"], d["left_out"]), (1, 0))
        d = self.board([answer(F("pip install x-y"), prompt="does harbor-sdk work")], '[brand]\nname = "Quillbase"\npackages = ["harbor-sdk"]\n')
        self.assertEqual((d["answers"], d["left_out"]), (0, 1))

    def test_s6_other_engines_say_what_they_are(self):
        shown = " ".join(picks.text(self.board([answer(F("pip install x-y"))])).split())
        self.assertIn("text about packages, not a record of anything installed", shown)

    def test_an_unsure_name_is_never_counted(self):
        d = self.board([answer("I would run pip install ghostly for that.")])
        self.assertEqual((d["others"]["packages"], d["others"]["answers_with_a_pick"]), ([], 0))

    def test_coding_agents_are_printed_first_and_yours_is_marked(self):
        shown = picks.text(self.board([answer(F("pip install x-y")), answer(F("pip install quillbase"), "claude_code")]))
        self.assertLess(shown.index("Coding agents"), shown.index("Other engines"))
        self.assertIn("quillbase  (yours)", shown)

    def test_rows_are_sorted_and_twenty_are_shown(self):
        answers = [answer(F("pip install zz-most"), prompt=f"q{i}") for i in range(3)]
        answers += [answer(F(*[f"pip install made-up-{i:02}" for i in range(30)]))]
        d = self.board(answers, '[brand]\nname = "Quillbase"\n')
        names = [r["package"] for r in d["others"]["packages"]]
        self.assertEqual(names[:3], ["zz-most", "made-up-00", "made-up-01"])
        shown = picks.text(d)
        self.assertEqual(shown.count("made-up-"), 19)
        self.assertIn("and 11 more", shown)


class ReviewedShapes(unittest.TestCase):
    def test_s7_the_guards(self):
        for text in (F("repip install ghost"), F("my-npm install ghost"), F("pip install https://x.example/ghost"),
                     F("pip install ghost.whl"), F("pip install ghost.tar.gz"), F("npm install package-name"),
                     F("go get ghost/thing"), F('require("node:ghost")'), F('import a from "bun:ghost"'),
                     F("pip install ./ghost"), F("npm i -D && ghost")):
            with self.subTest(text):
                self.assertEqual(seen(text), [])
        self.assertEqual(seen(F("pip install quillbase && ghost-cmd --x")), ["quillbase"])

    def test_the_command_line_takes_days(self):
        with tempfile.TemporaryDirectory() as tmp:
            project(tmp)
            conn = config.db(tmp)
            old = (datetime.date.today() - datetime.timedelta(days=60)).isoformat()
            conn.execute("insert into answers (day, prompt, persona, engine, answered, text, brands, urls, country) values (?, ?, ?, ?, 1, ?, '[]', '[]', 'US')",
                         (old, "how do I add search to my app", "newcomer", "codex", F("npm i old-thing")))
            conn.commit()
            conn.close()
            for days, count in (("7", 0), ("90", 1)):
                out = io.StringIO()
                with contextlib.redirect_stdout(out):
                    cli.main(["-C", tmp, "picks", "--json", "--days", days])
                self.assertEqual(json.loads(out.getvalue())["answers"], count)


if __name__ == "__main__":
    unittest.main()
