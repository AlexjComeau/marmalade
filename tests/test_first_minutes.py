"""The first five minutes: a misspelt command or engine gets a guess, the help leads with four commands, an action id
can be typed short, the demo says it is the demo, and each first step says plainly what it wrote and what to do next."""
try:
    import tidy  # noqa: F401  (the run's temporary folders are removed when it ends)
except ImportError:
    from tests import tidy  # noqa: F401
import contextlib
import datetime
import io
import os
import tempfile
import unittest
from pathlib import Path

from marmalade import cli, config, demo, draft, engines, overview, research


def run(*argv):
    """-> (exit status or the message a command stopped with, what it printed, what it wrote to stderr)."""
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = cli.main(list(argv))
        except SystemExit as e:
            code = e.code
    return code, out.getvalue(), err.getvalue()


class NoKey(unittest.TestCase):
    """Every test here runs with no Treg key and marked as a script, as a first-time user's agent would."""

    def setUp(self):
        for name in ("TREG_TOKEN", "TREG_ORG"):
            had = os.environ.pop(name, None)
            if had is not None:
                self.addCleanup(os.environ.__setitem__, name, had)
        self.addCleanup(setattr, research, "_resolve", research._resolve)
        research._resolve = lambda host, port, **kw: [(2, 1, 6, "", ("93.184.215.14", port))]      # no test here asks DNS: a made-up site reads as a public one
        self.dir = tempfile.mkdtemp()

    def demo(self):
        cfg, conn = demo.build(self.dir)
        self.addCleanup(conn.close)
        return cfg, conn


class Typos(NoKey):
    def test_a_misspelt_command_gets_a_guess_not_the_whole_list(self):
        code, out, err = run("scna")
        self.assertEqual(code, 2)
        self.assertIn("there is no command `scna`. Did you mean `marmalade scan`?", err)
        self.assertNotIn("choose from", err)
        self.assertNotIn("Did you mean", run("zzzzzz")[2])
        self.assertIn("`marmalade --help` lists every command", run("zzzzzz")[2])

    def test_any_other_mistake_still_gets_argparses_own_words(self):
        code, out, err = run("scan", "--sample", "many")
        self.assertEqual(code, 2)
        self.assertIn("usage: marmalade scan", err)

    def test_a_misspelt_engine_is_named_with_the_nearest_real_one_and_where_engines_are_set(self):
        said = engines.unknown_text(["chatgtp", "zzz"])
        self.assertIn("chatgtp (did you mean chatgpt?), zzz.", said)
        self.assertIn("marmalade.toml under [scan], or given with --engines", said)
        self.assertTrue(str(run("cost", "--engines", "chatgtp")[0]).startswith("Unknown engine: chatgtp (did you mean chatgpt?)"))
        self.demo()
        toml = Path(self.dir) / config.CONFIG
        toml.write_text(toml.read_text(encoding="utf-8").replace('engines = ["chatgpt"', 'engines = ["chatgtp"'), encoding="utf-8")
        code, out, err = run("-C", self.dir, "status")
        self.assertEqual(code, 0)                                           # reading still works
        self.assertIn("Needs a look: Unknown engine: chatgtp (did you mean chatgpt?)", out)
        self.assertTrue(str(run("-C", self.dir, "scan", "--dry-run")[0]).startswith("Unknown engine: chatgtp (did you mean chatgpt?)"))


class Help(NoKey):
    def test_it_leads_with_the_four_commands_most_people_need(self):
        text = cli.overview()
        lead = text[:text.index("Start:")]
        for cmd in ("marmalade demo", "marmalade start yoursite.com", "marmalade report --open", "marmalade next"):
            self.assertIn(cmd, lead)
        code, out, err = run("--help")
        self.assertEqual(code, 0)
        self.assertIn("New here? Four commands cover most days:", out)


class ShortIds(NoKey):
    def setUp(self):
        super().setUp()
        self.cfg, self.conn = self.demo()
        self.ids = [a["id"] for a in research.plan(self.conn, hidden=True)]

    def short(self, full):
        """The fewest letters of an id that no other id starts with."""
        return next(full[:n] for n in range(4, len(full) + 1) if sum(i.startswith(full[:n]) for i in self.ids) == 1)

    def test_the_first_letters_of_an_id_are_enough_when_only_one_fits(self):
        full = next(i for i in self.ids if i.startswith("se_"))
        self.assertLess(len(self.short(full)), len(full))
        self.assertEqual(cli._action_id(self.conn, self.short(full)), full)
        self.assertEqual(cli._action_id(self.conn, full), full)
        code, out, err = run("-C", self.dir, "action", self.short(full))
        self.assertEqual(code, 0)
        self.assertIn(f"| {full}\n", out)
        page = next(i for i in self.ids if i.startswith("wr_"))
        code, out, err = run("-C", self.dir, "brief", self.short(page), "--print", "--no-fetch")
        self.assertEqual(code, 0)
        self.assertIn(page, out)

    def test_two_ids_that_fit_are_listed_and_nothing_is_changed(self):
        several = sorted(i for i in self.ids if i.startswith("se_"))
        self.assertGreater(len(several), 1)
        code, out, err = run("-C", self.dir, "action", "se_", "--status", "skipped")
        self.assertEqual(code, f"se_ could be {', '.join(several[:6])}. Type a little more of the id.")
        left = {r["status"] for r in config.rows(config.db(self.dir), "select status from actions where id like 'se_%'")}
        self.assertEqual(left, {"open"})

    def test_an_id_nothing_matches_is_refused_in_the_commands_own_words(self):
        self.assertEqual(cli._action_id(self.conn, "zz_12"), "zz_12")
        self.assertEqual(run("-C", self.dir, "action", "zz_12")[0], "No action zz_12. See `marmalade plan`.")


class TheDemoSaysItIsTheDemo(NoKey):
    def test_doctor_does_not_ask_the_demo_for_a_key(self):
        cfg, _ = self.demo()
        self.assertTrue(demo.is_demo(cfg))
        code, out, err = run("-C", self.dir, "doctor")
        self.assertEqual(code, 0)
        self.assertIn("This is the demo project: every brand and answer in it is made up", out)
        self.assertIn("TREG_TOKEN: not needed for the demo.", out)
        self.assertNotIn("NOT SET", out)

    def test_a_real_project_is_still_told_its_key_is_missing(self):
        other = tempfile.mkdtemp()
        run("-C", other, "init", "--no-agents")
        self.assertFalse(demo.is_demo(config.load(other)))
        self.assertIn("TREG_TOKEN: NOT SET.", run("-C", other, "doctor")[1])

    def test_llms_txt_says_the_demo_site_is_made_up(self):
        self.demo()
        real = research.llms_txt_draft
        self.addCleanup(setattr, research, "llms_txt_draft", real)
        research.llms_txt_draft = lambda site, pages=40: ("# " + site + "\n", {"pages": 0, "source": "home page", "sections": []})
        code, out, err = run("-C", self.dir, "llms-txt")
        self.assertEqual(code, 0)
        self.assertIn("This is the demo project, so lumen.example is a made-up site with no pages to read.", err)
        self.assertNotIn("demo project", run("llms-txt", "yoursite.example")[2])


class FirstSteps(NoKey):
    def test_a_bare_init_says_it_wrote_a_blank_template_and_names_the_quicker_ways(self):
        code, out, err = run("-C", self.dir, "init", "--no-agents")
        self.assertEqual(code, 0)
        self.assertIn("Wrote marmalade.toml: a blank template, with placeholder names and one placeholder question to replace.", out)
        self.assertIn("Wrote facts.md.", out)
        self.assertIn("Quicker: move these two files away and run `marmalade init --site yoursite.com`. It reads your name and description", out)
        self.assertIn("`marmalade init --example list` shows ready-made question packs.", out)

    def test_a_site_that_could_not_be_read_is_not_followed_by_a_scan(self):
        real = draft.read_site
        self.addCleanup(setattr, draft, "read_site", real)
        draft.read_site = lambda site: {"domain": "nosuch.example", "name": "Nosuch", "description": "", "ok": False}
        code, out, err = run("-C", self.dir, "init", "--site", "nosuch.example", "--no-agents")
        self.assertEqual(code, 0)
        self.assertIn("nosuch.example could not be read, so the name is a guess and the question is a placeholder. Replace both.", out)
        self.assertIn("Next: replace the placeholder question in marmalade.toml", out)
        self.assertIn("A scan would ask the placeholder as it stands.", out)
        self.assertNotIn("for a first look", out)
        self.assertNotIn("They start from your home page", out)

    def test_a_site_that_was_read_keeps_its_own_words(self):
        real = draft.read_site
        self.addCleanup(setattr, draft, "read_site", real)
        draft.read_site = lambda site: {"domain": "harbor.example", "name": "Harbor", "description": "Bookkeeping for cafes.", "ok": True}
        out = run("-C", self.dir, "init", "--site", "harbor.example", "--no-agents")[1]
        self.assertIn("They start from your home page: its name, and its description as the first fact when it has one.", out)
        self.assertIn("Next: replace the placeholder question in marmalade.toml", out)

    def test_start_run_by_a_script_names_all_three_steps_and_both_ways_to_add_the_key(self):
        code, out, err = run("-C", self.dir, "start", "harbor.example", "--no-input")
        self.assertEqual(code, 0)
        self.assertIn("Step 2 of 3: set up tracking for harbor.example", out)
        self.assertIn("(Step 1 is the free site check, `marmalade audit harbor.example`. Step 3 is a first look at who AI names.)", out)
        self.assertIn("1. Run `marmalade -C", out)
        self.assertIn("It asks for the key with the typing hidden.", out)
        self.assertIn("2. Or put the line TREG_TOKEN=your-key in", out)
        self.assertIn("Never paste the key into a chat. Then run", out)
        self.assertIn("it carries on from here.", out)


class WhatToDoNext(NoKey):
    def setUp(self):
        super().setUp()
        self.cfg, self.conn = self.demo()

    def test_status_counts_the_scored_questions_the_way_the_report_does(self):
        out = run("-C", self.dir, "status")[1]
        self.assertIn("Lumen: 12 questions (10 scored), 4 competitors, 6 engines.", out)
        self.assertNotIn("Needs a look: Unknown engine", out)

    def test_report_export_and_connect_end_with_the_next_step(self):
        code, out, err = run("-C", self.dir, "report")
        self.assertEqual(code, 0)
        self.assertIn("Open it: `marmalade -C ", out)
        self.assertIn(" report --open`", out)
        self.assertIn("They open in any spreadsheet app, and answers.csv holds every answer in full.", run("-C", self.dir, "export")[1])
        self.assertIn("Next: open this folder in Claude Code, Cursor or VS Code", run("-C", self.dir, "connect")[1])

    def test_a_site_task_ends_with_a_note_a_person_can_send(self):
        plan = research.plan(self.conn)
        site = next(a for a in plan if a["kind"] == "setup")
        out = run("-C", self.dir, "action", site["id"])[1]
        self.assertIn("No agent? Send this to whoever runs lumen.example:", out)
        self.assertIn(f"Could you make one change to lumen.example? {site['title']}.", out)
        self.assertIn(f"What to do: {site['handoff']}", out)
        page = next(a for a in plan if a["kind"] == "write")
        self.assertNotIn("No agent?", run("-C", self.dir, "action", page["id"])[1])
        self.assertNotIn("No agent?", run("-C", self.dir, "action", site["id"], "--status", "doing")[1])


class TheOverviewDate(NoKey):
    def test_its_date_is_written_without_the_format_windows_refuses(self):
        self.assertNotIn("%-d", Path(overview.__file__).read_text(encoding="utf-8"))
        root = Path(self.dir)
        cfg, conn = demo.build(root / "acme")
        conn.close()
        code, out, err = run("-C", str(root), "overview")
        self.assertEqual(code, 0)
        today = datetime.date.today()
        page = (root / overview.FILE).read_text(encoding="utf-8")
        self.assertIn(f"as of {today.day} {today:%B %Y}", page)


if __name__ == "__main__":
    unittest.main()
