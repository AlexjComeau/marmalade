try:
    import tidy  # noqa: F401  (the run's temporary folders are removed when it ends)
except ImportError:                     # run as tests.test_x from the top folder
    from tests import tidy  # noqa: F401
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from marmalade import build, cli, config, demo, mcp, research

BASE = "https://lumen.example"


def run(*argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = cli.main(list(argv))
    return code, out.getvalue()


class ReviewFixes(unittest.TestCase):
    """Bugs found in the review before launch, each pinned down on the demo project. No network, no spend."""

    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.cfg, self.conn = demo.build(self.dir)
        self.addCleanup(self.conn.close)

    def test_a_placeholder_link_does_not_stop_the_site_check(self):
        home = "<html><head><title>Lumen</title></head><body><a href='/docs'>Docs</a></body></html>"
        docs = ("<html><head><title>Docs - Lumen</title></head><body><a href='https://[your-subdomain].lumen.example/api'>API</a>"
                "<a href='/docs/start'>Start</a></body></html>")
        pages = {"/": (200, home), "/robots.txt": (200, "User-agent: *\nAllow: /\n"), "/docs": (200, docs),
                 "/sitemap.xml": (200, f"<urlset><url><loc>https://[lang].lumen.example/</loc></url><url><loc>{BASE}/pricing</loc></url></urlset>")}
        res = research.audit_site("lumen.example", get=lambda url: pages.get(url.replace(BASE, "") or "/", pages.get(url, (404, ""))))
        self.assertIn("llms_txt", res)

    def test_finished_work_with_no_questions_waits_for_nothing(self):
        setup = next(a for a in research.plan(self.conn) if a["kind"] == "setup")
        run("-C", self.dir, "action", setup["id"], "--status", "shipped", "--url", BASE + "/llms.txt")
        steps = build.next_steps(self.conn, config.load(self.dir), 10)
        self.assertEqual([s for s in steps if s["step"] == "Check finished work" or "finished actions" in s["why"]], [])

    def test_cents_in_their_own_tag_still_count(self):
        (Path(self.dir) / "facts.md").write_text("# Facts\n\n- Plans: Solo $9.99 a month, Team $29.99 a user a month.\n", encoding="utf-8")
        shown = "<html><head><title>Pricing - Lumen</title></head><body><main><p>Solo $9<sup>.99</sup></p><p>Team $29<sup>.99</sup> a user</p></main></body></html>"
        got = research.check_pricing(self.conn, config.load(self.dir), get=lambda url, timeout=20, **kw: (200, shown) if url == BASE + "/pricing" else (404, ""))
        self.assertTrue(got and got[0], got)

    def test_open_means_no_product_is_named_at_all(self):
        question = demo.OPEN[0]
        rows = config.rows(self.conn, "select id from answers where prompt = ? and answered = 1 order by day desc, id limit 3", (question,))
        for r, name in zip(rows, ("Pipedrive", "Zoho CRM", "Copper")):         # each named once: too few to track, but not nobody
            self.conn.execute("update answers set brands = '[]', text = ? where id = ?",
                              (f"For follow-ups, try **{name}**. It keeps every client thread in one place and reminds you when to reply.", r["id"]))
        self.conn.commit()
        page, = [a for a in research.find(self.conn, self.cfg) if a["kind"] == "write" and a["prompts"] == [question]]
        self.assertNotIn("No competitor is named", page["why"])
        self.assertIn("(not tracked)", page["why"])
        self.assertEqual(page["id"], research._aid("write", question))        # the same id it had while open

    def test_non_ascii_addresses_are_sent_as_ascii(self):
        self.assertEqual(research._ascii(BASE + "/plain?x=1"), BASE + "/plain?x=1")
        sent = research._ascii("https://例子.中国/ガイド/über?q=é")
        self.assertTrue(sent.isascii() and sent.startswith("https://xn--"), sent)

    def test_config_values_of_the_wrong_kind_stop_with_one_sentence(self):
        path = Path(self.dir) / config.CONFIG
        toml = path.read_text(encoding="utf-8")
        for bad, says in ((toml.replace("[scan]\n", '[scan]\njudge = "false"\n', 1), "true or false"),
                          (toml + '\n[[prompt]]\ntext = "a question only this test asks"\nintent = ["shortlist"]\n', "intent"),
                          (toml + f'\n[[prompt]]\ntext = "{self.cfg.prompts[0]["text"]}"\n', "written twice")):
            path.write_text(bad, encoding="utf-8")
            with self.assertRaises(SystemExit) as e:
                config.load(self.dir)
            self.assertIn(says, str(e.exception))
        path.write_text(toml, encoding="utf-8")
        config.load(self.dir)

    def test_a_comment_on_the_brand_line_is_still_the_brand_table(self):
        path = Path(self.dir) / config.CONFIG
        path.write_text(path.read_text(encoding="utf-8").replace("[brand]\n", "[brand]   # the product we track\n", 1), encoding="utf-8")
        config.set_brand(self.dir, "niche", '["agencies"]')
        self.assertEqual(config.load(self.dir).niche, ["agencies"])

    def test_read_actions_knows_the_kinds_the_plan_uses(self):
        call = lambda args: mcp.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                                        "params": {"name": "read_actions", "arguments": args}}, self.dir)["result"]
        self.assertTrue(json.loads(call({"kind": "listing"})["content"][-2:][0]["text"])["actions"])
        self.assertTrue(call({"kind": "outreach"})["isError"])


if __name__ == "__main__":
    unittest.main()
