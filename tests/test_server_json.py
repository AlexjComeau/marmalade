"""server.json, the MCP Registry's entry, says the same as the package: name, version and how to start it."""
import json
import re
import sys
import unittest
from pathlib import Path
from unittest import mock

import marmalade
from marmalade import cli
from tests import tidy  # noqa: F401  (sends temporary folders to one place and removes them)

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import verify  # noqa: E402


def entry():
    return json.loads((ROOT / "server.json").read_text(encoding="utf-8"))


class ServerJson(unittest.TestCase):
    def test_versions_are_the_package_version_and_drift_checks_it(self):
        data = entry()
        self.assertEqual([data["version"]] + [p["version"] for p in data["packages"]], [marmalade.__version__] * 2)
        self.assertIn(verify.server_json, [step[2] for step in verify.STEPS if step[0] == "drift"])
        self.assertTrue(verify.server_json()[0])
        old = dict(data, version="0.0.1")
        with mock.patch.object(verify.json, "loads", lambda text: old):
            ok, why = verify.server_json()
        self.assertFalse(ok)
        self.assertIn("0.0.1", why)

    def test_the_name_is_the_one_the_pypi_page_claims(self):
        claimed = re.search(r"mcp-name: (\S+)", (ROOT / "docs" / "pypi.md").read_text(encoding="utf-8")).group(1)
        self.assertEqual(entry()["name"], claimed)

    def test_the_description_is_within_the_registry_limit(self):
        self.assertTrue(1 <= len(entry()["description"]) <= 100)

    def test_it_starts_the_published_package_with_uvx_as_an_mcp_server(self):
        package, = entry()["packages"]
        self.assertEqual((package["registryType"], package["identifier"], package["runtimeHint"], package["transport"]),
                         ("pypi", "marmalade-ai", "uvx", {"type": "stdio"}))
        words = [a["value"] for a in package["packageArguments"]]
        self.assertEqual({a["type"] for a in package["packageArguments"]}, {"positional"})
        self.assertEqual(cli.build_parser().parse_args(words).cmd, "mcp")


if __name__ == "__main__":
    unittest.main()
