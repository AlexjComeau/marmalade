"""`marmalade audit --vs`: your site beside others, check by check (made-up sites, no network)."""
try:
    import tidy  # noqa: F401
except ImportError:
    from tests import tidy  # noqa: F401
import contextlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from marmalade import benchmark, cli, compare, research

BODY = "<main><h1>Quillbase</h1><p>" + "A shared inbox for small teams that answer customers all day. " * 30 + "</p></main>"
HOME = ('<html><head><title>Quillbase | Shared inbox</title><meta name="description" content="A shared inbox for small teams.">'
        f"</head><body>{BODY}</body></html>")


def get(url, timeout=20, ua=None, into=None, limit=None, local=False):
    """mine.example has a sitemap and no llms.txt; the rivals have llms.txt and no sitemap; shut.example turns everyone away."""
    host, _, path = url.removeprefix("https://").partition("/")
    if host == "shut.example":
        return 403, ""
    if path == "":
        return 200, HOME
    if path == "robots.txt":
        return 200, "User-agent: *\nAllow: /\n"
    if path == "llms.txt" and host != "mine.example":
        return 200, "# Rival\n\n> A shared inbox for teams.\n"
    if path == "sitemap.xml" and host == "mine.example":
        return 200, "<urlset><url><loc>https://mine.example/</loc></url></urlset>"
    return 404, ""


class Vs(unittest.TestCase):
    def setUp(self):
        here = os.getcwd()
        self.dir = Path(tempfile.mkdtemp())
        os.chdir(self.dir)
        self.addCleanup(os.chdir, here)
        self.asked = []
        real = research.audit_site

        def audit(domain):
            self.asked.append(domain)
            return real(domain, get=get)
        for target, name, value in ((research, "_public", lambda url: "private" not in url), (research, "audit_site", audit)):
            patch = mock.patch.object(target, name, value)
            patch.start()
            self.addCleanup(patch.stop)

    def run_cli(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cli.main(list(argv))
        return code, out.getvalue()

    def project(self, *competitors):
        text = '[brand]\nname = "Mine"\ndomain = "mine.example"\n\n[scan]\n'
        for name, domain in competitors:
            text += f'\n[[competitor]]\nname = "{name}"\ndomain = "{domain}"\n'
        (self.dir / "marmalade.toml").write_text(text + '\n[[prompt]]\ntext = "Which shared inbox should a small team use?"\n', encoding="utf-8")

    def test_a_table_and_the_two_lists(self):
        code, out = self.run_cli("audit", "mine.example", "--vs", "rival.example", "shut.example")
        self.assertEqual(code, 0)
        self.assertIn("  mine.example (you)\n  rival.example\n  shut.example\n", out)
        llms = next(line for line in out.splitlines() if line.startswith("  llms.txt "))
        self.assertEqual(llms.split(), ["llms.txt", "FIX", "pass", "-"])
        theirs, yours = out.split("They pass and you fail:")[1].split("You pass and they fail:")
        self.assertIn("llms.txt: rival.example", theirs)
        self.assertIn("fix: `marmalade llms-txt mine.example`", theirs)
        self.assertIn("sitemap: rival.example", yours)
        self.assertNotIn("shut.example", theirs + yours)
        self.assertIn("Could not check shut.example: https://shut.example/ answered 403.", out)
        self.assertEqual(sorted(self.asked), ["mine.example", "rival.example", "shut.example"])

    def test_no_line_is_over_99_characters_with_five_long_names(self):
        names = [f"a-very-long-product-name-{i}.example" for i in range(5)]
        code, out = self.run_cli("audit", names[0], "--vs", *names[1:])
        self.assertEqual([x for x in out.splitlines() if len(x) > 99], [])
        header = out.split("AI-readiness")[0].splitlines()[-1].split()
        self.assertEqual(header[0], "you")
        self.assertEqual(len(set(header)), 5, header)

    def test_the_json_carries_every_site(self):
        code, out = self.run_cli("audit", "mine.example", "--vs", "rival.example", "shut.example", "private.example", "--json")
        data = json.loads(out)
        self.assertEqual([c["site"] for c in data["sites"]], ["mine.example", "rival.example", "shut.example", "private.example"])
        self.assertEqual([c["score"] is None for c in data["sites"]], [False, False, True, True])
        self.assertIn("does not resolve", data["sites"][3]["why"])
        self.assertNotIn("private.example", self.asked, "an address that is not public is never asked")
        self.assertIn("llms_txt", [x["check"] for x in data["they_pass_you_fail"]])

    def test_your_own_site_unread_leaves_the_lists_out(self):
        code, out = self.run_cli("audit", "shut.example", "--vs", "rival.example")
        self.assertIn("Your site could not be checked", out)
        self.assertNotIn("They pass", out)

    def test_in_a_project_the_tracked_competitors_are_the_rivals(self):
        self.project(("Rival", "rival.example"), ("Nameless", ""), *[(f"R{i}", f"r{i}.example") for i in range(4)])
        code, out = self.run_cli("audit", "--vs")
        self.assertEqual(code, 0)
        self.assertIn("mine.example (you)", out)
        self.assertIn("Left out, because marmalade.toml gives no site: Nameless.", out)
        self.assertIn("Left out, because 4 sites is the most for one table: r3.example.", out)
        self.assertNotIn("r3.example", self.asked)
        self.asked.clear()
        self.run_cli("audit", "--vs", "other.example")
        self.assertEqual(sorted(self.asked), ["mine.example", "other.example"])

    def test_the_plain_audit_json_gains_one_key_only(self):
        with mock.patch.object(benchmark, "as_json", lambda results: None):
            without = json.loads(self.run_cli("audit", "mine.example", "--json")[1])
        with mock.patch.object(benchmark, "as_json", lambda results: {"sites": 3}):
            data = json.loads(self.run_cli("audit", "mine.example", "--json")[1])
        self.assertEqual(data.pop("benchmark"), {"sites": 3})
        self.assertEqual(data, without)

    def test_what_is_refused(self):
        for argv, said in ((("audit", "--vs", "rival.example"), "Name your own site"),
                           (("audit", "mine.example", "--vs"), "Name the sites to compare with"),
                           (("audit", "mine.example", "--vs", "www.mine.example"), "other than your own"),
                           (("audit", "mine.example", "--vs", "a.example", "b.example", "c.example", "d.example", "e.example"), "up to 4 sites"),
                           (("audit", "mine.example", "--vs", "a.example", "--kit", "k"), "without --kit"),
                           (("audit", "mine.example", "--vs", "a.example", "--batch", "s.txt"), "without --batch"),
                           (("audit", "mine.example", "--vs", "a.example", "--badge"), "without --badge")):
            with self.assertRaises(SystemExit) as stop:
                self.run_cli(*argv)
            self.assertIn(said, str(stop.exception), argv)
        self.project(("Nameless", ""))
        with self.assertRaises(SystemExit) as stop:
            self.run_cli("audit", "--vs")
        self.assertIn("No competitor in marmalade.toml has a site", str(stop.exception))
        self.assertEqual(self.asked, [])

    def test_two_folders_of_one_host_are_read_one_at_a_time(self):
        running, most = [], []

        def check(site):
            running.append(site)
            most.append(len(running))
            running.remove(site)
            return {}
        self.assertEqual(list(compare.audit(["h.example/a", "h.example/b"], check)), ["h.example/a", "h.example/b"])
        self.assertEqual(max(most), 1)


if __name__ == "__main__":
    unittest.main()
