try:
    import tidy  # noqa: F401  (the run's temporary folders are removed when it ends)
except ImportError:                     # run as tests.test_x from the top folder
    from tests import tidy  # noqa: F401
import contextlib
import io
import json
import os
import tempfile
import unittest
from collections import Counter
from pathlib import Path
from unittest import mock

from marmalade import cli, config, demo, letters, metrics, research


def unread(url):
    return 0, ""


def serve(body):
    return lambda url: (200, body)


LIST_PAGE = """<html><head><title>Best "small" CRMs | Round Up</title><meta name="author" content="Jane Porter"></head>
<body><h2>Harborline</h2><h2>Pipewell</h2><h2>Folio Desk</h2><a href="/contact">Contact us</a></body></html>"""


class Listing(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg, cls.conn = demo.build(Path(tempfile.mkdtemp()) / "demo")
        cls.action = next(a for a in research.plan(cls.conn, kind="listing"))

    @classmethod
    def tearDownClass(cls):
        cls.conn.close()

    def test_numbers_and_rivals_come_from_the_store(self):
        url = self.action["target"]
        citing = [a for a in metrics.window(self.conn, 30) if url in a["urls"] and a["brands"] and "Lumen" not in a["brands"] and a["persona"] not in config.UNSCORED]
        draft = letters.listing(self.cfg, self.action, self.conn, serve(LIST_PAGE))
        self.assertIn(f"{len(citing)} of the answers I track link to it.", draft["body"])
        ids = self.action["evidence"]["answers"]
        sample = [a for a in config.rows(self.conn, "select * from answers") if a["id"] in ids]
        counts = Counter(n for a in sample for n in a["brands"] if n != "Lumen")
        first, second, third = [n for n, _ in counts.most_common(3)]
        self.assertIn(f"It names {first}, {second} and {third} and not Lumen.", draft["body"])
        self.assertIn(Counter(a["prompt"] for a in sample).most_common(1)[0][0], draft["body"])
        self.assertIn("Hi Jane,\n\nI work on Lumen, a CRM for small agencies. ", draft["body"])
        self.assertEqual(draft["subject"], "Lumen for your Best 'small' CRMs")
        self.assertEqual(draft["to"], "Jane Porter, https://crmroundup.example/contact")
        self.assertTrue(draft["body"].endswith("\n\nThanks,\n"))

    def test_one_answer(self):
        action = {**self.action, "why": "1 answer cites this page and names Harborline, not Lumen.",
                  "evidence": {"answers": self.action["evidence"]["answers"][:1]}}
        body = letters.listing(self.cfg, action, self.conn, unread)["body"]
        self.assertIn("One answer I track links to it.", body)
        self.assertNotIn("1 of the answers", body)

    def test_unreadable_page_still_drafts(self):
        draft = letters.listing(self.cfg, self.action, self.conn, unread)
        self.assertEqual(draft["subject"], "Lumen for your list")
        self.assertIn(f"your page ({self.action['target']}).", draft["body"])
        self.assertTrue(letters.text(draft).startswith("To: find the author on the page\nSubject: "))

    def test_says_only_what_the_page_shows(self):
        body = letters.listing(self.cfg, self.action, self.conn, serve("<title>CRMs</title><p>Pipewell</p>"))["body"]
        self.assertIn("It names Pipewell and not Lumen.", body)
        self.assertNotIn("Harborline", body)

    def test_no_draft_for_a_page_that_names_you(self):
        self.assertIsNone(letters.listing(self.cfg, self.action, self.conn, serve("<p>Lumen and Harborline</p>")))

    def test_other_kinds_and_missing_evidence(self):
        for kind in ("write", "fix", "setup", "thread"):
            self.assertIsNone(letters.for_action(self.conn, self.cfg, {**self.action, "kind": kind}, unread))
        draft = letters.for_action(self.conn, self.cfg, {"kind": "listing", "target": "https://a.example/x"}, unread)
        self.assertNotIn("answers I track", draft["body"])
        self.assertNotIn("It names", draft["body"])
        self.assertIsNone(letters.for_action(self.conn, self.cfg, {"kind": "listing"}, unread))
        self.assertIsNone(letters.for_action(self.conn, self.cfg, {"kind": "fix", "title": "Correct what AI says about you"}, unread))


class Correction(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg, cls.conn = demo.build(Path(tempfile.mkdtemp()) / "demo")

    @classmethod
    def tearDownClass(cls):
        cls.conn.close()

    def action(self, **evidence):
        found = next(a for a in research.plan(self.conn, kind="fix") if a["title"].startswith("Correct what AI says"))
        return {**found, "evidence": {**found["evidence"], **evidence}}

    def graded(self):
        """A demo project where the first answer is graded as stating a wrong fact -> (cfg, conn, that answer's id)."""
        cfg, conn = demo.build(Path(tempfile.mkdtemp()) / "demo")
        self.addCleanup(conn.close)
        grade = '{"wrong_fact": true, "wrong_lines": [{"line": "Lumen does not include email marketing.", "p": 0.9}]}'
        conn.execute("update answers set text = ?, grade = ? where id = (select min(id) from answers)",
                     ("Lumen includes email marketing for free.", grade))
        return cfg, conn, conn.execute("select min(id) from answers").fetchone()[0]

    def test_skips_own_rival_and_social_pages_and_stops_at_three(self):
        cfg, conn, wrong = self.graded()
        rival = next(c for c in cfg.competitors if c.domain)
        pages = ["https://lumen.example/pricing", "https://a.example/1", "https://docs.lumen.example/x", f"https://{rival.domain}/compare",
                 "https://www.youtube.com/watch?v=abc", "https://www.reddit.com/r/crm/comments/1", "https://b.example/2",
                 "https://c.example/3", "https://d.example/4"]
        action = {**self.action(cited_pages=pages), "evidence": {"answers": [wrong], "cited_pages": pages}}
        drafts = letters.correction(cfg, action, conn, serve("<title>CRM notes</title><p>Lumen includes email marketing.</p>"))
        self.assertEqual([d["subject"] for d in drafts], ["A correction for CRM notes"] * 3)
        self.assertEqual([d["body"].count("https://") for d in drafts], [2, 2, 2])
        self.assertIn("(https://a.example/1)", drafts[0]["body"])
        self.assertIn("(https://c.example/3)", drafts[2]["body"])

    def test_no_email_without_the_wrong_sentence_or_a_page_that_names_you(self):
        cfg, conn, wrong = self.graded()
        pages = ["https://a.example/1"]
        names_us = serve("<p>Lumen includes email marketing.</p>")
        ungraded = self.action(cited_pages=pages)
        self.assertEqual(letters.correction(self.cfg, ungraded, self.conn, names_us), [], "no graded answer gives a sentence to quote")
        action = {**ungraded, "evidence": {"answers": [wrong], "cited_pages": pages}}
        self.assertEqual(letters.correction(cfg, action, conn, unread), [], "the page could not be read")
        self.assertEqual(letters.correction(cfg, action, conn, serve("<p>Harborline and Pipewell</p>")), [], "the page never names you")
        self.assertEqual(len(letters.correction(cfg, action, conn, names_us)), 1)

    def test_quotes_the_answer_and_never_the_fact_it_contradicts(self):
        cfg, conn, wrong = self.graded()
        action = {"kind": "fix", "title": 'Correct what AI says about you for "crm"', "why": "1 answer states something.",
                  "evidence": {"answers": [wrong], "cited_pages": ["https://a.example/1"]}}
        body = letters.for_action(conn, cfg, action, serve("<p>Lumen includes email marketing.</p>"))["body"]
        self.assertIn('One answer I track gets a fact about Lumen wrong: it says "Lumen includes email marketing for free".', body)
        self.assertNotIn("does not include", body)


class Contact(unittest.TestCase):
    def test_json_ld_author_and_mailto(self):
        page = """<script type="application/ld+json">{"@graph": [{"author": [{"name": "Sam Reed"}]}]}</script>
                  <a href="/contact">Contact</a><a href="mailto:sam@a.example?subject=Hi">Email me</a>"""
        self.assertEqual(letters.contact("https://a.example/post", serve(page)),
                         {"author": "Sam Reed", "contact": "sam@a.example", "email": "sam@a.example"})

    def test_contact_link_on_the_same_site(self):
        page = """<a href="https://other.example/contact">Contact</a><a href="/blog/all-about-crms">All about CRMs</a>
                  <a href="/about">About</a><a href="/write-for-us/">Guest posts</a><a rel="author" href="/u/kim">Kim Li</a>"""
        self.assertEqual(letters.contact("https://a.example/post", serve(page)),
                         {"author": "Kim Li", "contact": "https://a.example/write-for-us/", "email": None})

    def test_none(self):
        nothing = {"author": None, "contact": None, "email": None}
        self.assertEqual(letters.contact("https://a.example/", serve('<script type="application/ld+json">{oops</script>')), nothing)

        def broken(url):
            raise OSError("down")
        self.assertEqual(letters.contact("https://a.example/", broken), nothing)


class Command(unittest.TestCase):
    """`marmalade draft` on an action that is not a page."""

    def setUp(self):
        here = os.getcwd()
        self.root = Path(tempfile.mkdtemp()) / "demo"
        self.cfg, conn = demo.build(self.root)
        self.listing = next(a for a in research.plan(conn, kind="listing"))["id"]
        self.fix = next(a for a in research.plan(conn, kind="fix") if a["title"].startswith("Correct what AI says"))["id"]
        self.page = next(a for a in research.plan(conn, kind="write"))["id"]
        conn.close()
        os.chdir(self.root)
        self.addCleanup(os.chdir, here)
        patch = mock.patch.object(research, "_get", lambda url, **kw: (0, ""))
        patch.start()
        self.addCleanup(patch.stop)

        def run(*argv):
            out = io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
                code = cli.main(list(argv))
            return code, out.getvalue()
        self.run_cli = run

    def test_a_listing_gets_its_email_free_and_nothing_is_sent(self):
        code, out = self.run_cli("draft", self.listing)
        saved = (self.root / "drafts" / f"{self.listing}-email.md").read_text(encoding="utf-8")
        self.assertEqual(code, 0)
        self.assertIn("Nothing was sent", out)
        self.assertIn("with no model call", out)
        self.assertIn("as the page could not be read: check first that it does not already name Lumen", out)
        self.assertTrue(saved.startswith("To: find the author on the page\nSubject: Lumen for your list\n"))
        self.assertIn("Would you consider adding Lumen?", saved)
        self.assertNotIn("It names", saved, "the page could not be read, so the email says nothing about what is on it")

    def test_a_correction_gets_its_emails_only_when_asked_and_only_when_it_can_say_what_is_wrong(self):
        with self.assertRaises(SystemExit) as stop:           # the demo's answers are not graded, so there is no sentence to quote
            self.run_cli("draft", self.fix, "--email", "--print")
        self.assertIn("A correction email needs two things: a graded answer with the wrong sentence to quote", str(stop.exception))
        conn = config.db(self.root)
        first = json.loads(conn.execute("select evidence from actions where id = ?", (self.fix,)).fetchone()[0])["answers"][0]
        conn.execute("update answers set text = ?, grade = ? where id = ?", ("Lumen includes email marketing for free.",
                     '{"wrong_fact": true, "wrong_lines": [{"line": "Lumen does not include email marketing.", "p": 0.9}]}', first))
        conn.commit()
        conn.close()
        with mock.patch.object(research, "_get", lambda url, **kw: (200, "<title>CRM notes</title><p>Lumen includes email marketing.</p>")):
            code, out = self.run_cli("draft", self.fix, "--email", "--print")
        self.assertEqual(code, 0)
        self.assertIn("Subject: A correction for CRM notes", out)
        self.assertIn('say "Lumen includes email marketing for free"', out)
        self.assertFalse((self.root / "drafts").exists(), "--print writes no file")
        with self.assertRaises(SystemExit) as stop:
            self.run_cli("draft", self.page, "--email")
        self.assertIn("No email to draft", str(stop.exception))

    def test_next_sends_a_listing_to_its_email(self):
        code, out = self.run_cli("next")
        self.assertIn(f"Run: marmalade draft {self.listing}", out)

    def test_only_a_web_address_is_stored_as_the_shipped_page(self):
        with self.assertRaises(SystemExit) as stop:
            self.run_cli("action", self.page, "--status", "shipped", "--url", "javascript:alert(1)")
        self.assertIn("must be a web address that starts with http:// or https://", str(stop.exception))
        code, out = self.run_cli("action", self.page, "--status", "shipped", "--url", "https://lumen.example/gmail-crm")
        self.assertEqual(code, 0)
        self.assertIn("| shipped |", out)

    def test_an_address_with_no_site_in_it_is_refused_and_never_breaks_the_report(self):
        for bad in ("https://www.", "https:///pricing", "https://"):
            with self.assertRaises(SystemExit, msg=bad) as stop:
                self.run_cli("action", self.page, "--status", "shipped", "--url", bad)
            self.assertIn("must be a web address", str(stop.exception))
        self.assertEqual(research._short("https:///pricing"), "https:///pricing")
        self.assertEqual(research._short("https://" + "/x" * 30), "https://" + "/x" * 15 + "...")

    def test_a_planted_link_is_not_written_through_when_the_config_changes(self):
        outside = self.root.parent / "outside.txt"
        outside.write_text("mine\n", encoding="utf-8")
        try:
            os.symlink(outside, self.root / (config.CONFIG + ".tmp"))
        except (OSError, NotImplementedError):
            self.skipTest("this system makes no symlinks here")
        self.assertTrue(config.add_prompt(self.root, "which crm is easiest to leave", "General"))
        self.assertEqual(outside.read_text(encoding="utf-8"), "mine\n")
        self.assertFalse((self.root / (config.CONFIG + ".tmp")).exists())

    def test_a_video_or_a_thread_gets_no_listing_email(self):
        conn = config.db(self.root)
        self.addCleanup(conn.close)
        for url in ("https://www.youtube.com/watch?v=abc", "https://www.reddit.com/r/crm/comments/1", "https://www.g2.com/categories/crm"):
            self.assertIsNone(letters.listing(self.cfg, {"kind": "listing", "target": url}, conn, unread), url)


if __name__ == "__main__":
    unittest.main()
