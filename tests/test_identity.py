"""`marmalade identity`: how a site names itself, its other profiles, sites with its name, and the JSON-LD draft (no network)."""
try:
    import tidy  # noqa: F401
except ImportError:
    from tests import tidy  # noqa: F401
import contextlib
import io
import json
import os
import socket
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from marmalade import cli, config, identity, research

HOME = """<html><head><title>Shared inbox for small teams | Quillbase</title>
<meta property="og:site_name" content="Quillbase"><meta name="description" content="A shared inbox for teams of five to fifty.">
<link rel="icon" href="/favicon.png">
<script type="application/ld+json">{"@context": "https://schema.org", "@type": "Organization", "name": "Quillbase, Inc.",
 "address": {"@type": "PostalAddress", "addressLocality": "Fairview"}, "sameAs": ["https://github.com/quillbase"]}</script>
</head><body><header><a href="/pricing">Pricing</a></header>
<p>Compare us on <a href="https://www.g2.com/products/northpeak/reviews">Northpeak's G2 page</a>.</p>
<a href="https://twitter.com/intent/tweet?text=hi">share</a>
<footer><a href="https://github.com/quillbase/inbox">GitHub</a> <a href="https://www.linkedin.com/company/quillbase-hq/">LinkedIn</a></footer>
</body></html>"""

BARE = "<html><head><title>Northpeak - CRM for agencies</title></head><body><p>Hello</p></body></html>"

PAGES = {"https://quillbase.example/": HOME, "https://northpeak.example/": BARE,
         "https://quillbase.ai/": "<title>Quillbase - AI recipes for home cooks</title>",
         "https://quillbase.io/": "<title>Quillbase</title>",            # sends visitors to quillbase.example: it is ours
         "https://quillbase.cited.example/": "<title>Quill Base Studio</title>"}


def fake_get(url, timeout=20, into=None, **kw):
    if into is not None:
        into[":url"] = "https://quillbase.example/" if "quillbase.io" in url else url
    return (200, PAGES[url]) if url in PAGES else (0, "")


def fake_resolve(host, port, **kw):
    if host in ("quillbase.ai", "quillbase.io", "quillbase.co"):          # .co answers, but has no page: parked
        return [(2, 1, 6, "", ("93.184.215.14", port))]
    raise socket.gaierror("no such name")


class Identity(unittest.TestCase):
    def setUp(self):
        patch = mock.patch.object(research, "_resolve", fake_resolve)
        patch.start()
        self.addCleanup(patch.stop)

    def check(self, res, key):
        return next(c for c in res["checks"] if c["key"] == key)

    def test_it_reads_the_name_profiles_and_description(self):
        res = identity.read("quillbase.example", get=fake_get)
        self.assertTrue(self.check(res, "structured_data")["ok"])
        self.assertTrue(self.check(res, "one_name")["ok"])                         # "Quillbase, Inc." is Quillbase
        self.assertTrue(self.check(res, "description")["ok"])
        profiles = self.check(res, "profiles")
        self.assertFalse(profiles["ok"])
        self.assertIn("LinkedIn", profiles["detail"])                             # in the footer, left out of sameAs
        self.assertNotIn("G2", profiles["detail"])                                # a link in the text to someone else's page
        self.assertNotIn("X", profiles["detail"].split("also links")[-1])          # a share link is not a profile

    def test_the_draft_keeps_the_page_and_adds_every_profile(self):
        res = identity.read("quillbase.example", get=fake_get)
        node = json.loads(res["draft"].split("\n", 1)[1].rsplit("\n", 1)[0])
        self.assertEqual(node["@type"], "Organization")
        self.assertEqual(node["address"]["addressLocality"], "Fairview")
        self.assertEqual(node["sameAs"], ["https://github.com/quillbase", "https://linkedin.com/company/quillbase-hq"])
        self.assertEqual(node["logo"], "https://quillbase.example/favicon.png")
        self.assertNotIn("Northpeak", res["draft"])

    def test_sites_with_your_name_leave_out_yours_and_parked_ones(self):
        res = identity.read("quillbase.example", get=fake_get)
        self.assertEqual([s["domain"] for s in res["same_name"]], ["quillbase.ai"])
        self.assertIn("AI recipes", res["same_name"][0]["title"])
        out = identity.text(res)
        self.assertIn("LOOK", out)
        self.assertIn('domain = "quillbase.ai"', out)                             # ready for [[namesake]]
        quiet = identity.read("quillbase.example", get=fake_get, lookups=False)
        self.assertEqual(quiet["same_name"], [])

    def test_a_bare_page_gets_a_draft_and_a_page_it_cannot_read_says_so(self):
        res = identity.read("northpeak.example", get=fake_get, lookups=False)
        self.assertFalse(self.check(res, "structured_data")["ok"])
        self.assertFalse(self.check(res, "description")["ok"])
        self.assertEqual(res["name"], "Northpeak")
        self.assertIn('"@type": "Organization"', res["draft"])
        gone = identity.read("nowhere.example", get=fake_get)
        self.assertFalse(gone["reached"])
        self.assertIn("Could not read", identity.text(gone))

    def test_two_names_are_flagged(self):
        page = HOME.replace('content="Quillbase"', 'content="Inboxly"')
        res = identity.read("quillbase.example", get=lambda u, timeout=20, into=None: (200, page) if u.endswith("example/") else (0, ""), lookups=False)
        one = self.check(res, "one_name")
        self.assertFalse(one["ok"])
        self.assertIn('"Inboxly" (og:site_name)', one["detail"])

    def test_a_project_counts_the_cited_sites_with_its_name(self):
        root = Path(tempfile.mkdtemp())
        (root / config.CONFIG).write_text('[brand]\nname = "Quillbase"\ndomain = "quillbase.example"\n\n[[competitor]]\nname = "Northpeak"\n'
                                          'domain = "northpeak.example"\n\n[[prompt]]\ntext = "best shared inbox"\n', encoding="utf-8")
        cfg = config.load(root)
        conn = config.db(root)
        for i in range(3):
            conn.execute("insert into answers (day, prompt, country, topic, persona, engine, rep, answered, text, brands, urls, cost) values (date('now'),?,?,?,?,?,?,?,?,?,?,?)",
                         ("best shared inbox", "US", "t", "newcomer", "chatgpt", i, 1, "x", "[]", json.dumps(["https://quillbase.cited.example/about"]), 0.0))
        conn.commit()
        res = identity.read("quillbase.example", get=fake_get, conn=conn, cfg=cfg, lookups=False)
        conn.close()
        self.assertEqual(res["same_name"][0]["domain"], "quillbase.cited.example")
        self.assertEqual(res["same_name"][0]["answers"], 3)

    def test_the_command_prints_json_and_writes_the_draft(self):
        here = os.getcwd()
        os.chdir(tempfile.mkdtemp())
        self.addCleanup(os.chdir, here)
        buf = io.StringIO()
        with mock.patch.object(research, "_get", fake_get), contextlib.redirect_stdout(buf):
            code = cli.main(["identity", "quillbase.example", "--no-lookups", "--json", "--out", "ld.html"])
        self.assertEqual(code, 0)
        data = json.loads(buf.getvalue())
        self.assertEqual(data["name"], "Quillbase, Inc.")
        self.assertTrue(Path("ld.html").read_text(encoding="utf-8").startswith('<script type="application/ld+json">'))


if __name__ == "__main__":
    unittest.main()
