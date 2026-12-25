"""The plan as cards: which steps are behind an action, the commands still to run, the copy buttons, the filters, an
email draft handed in from outside, and the app's status buttons. Made-up actions, no project, no network."""
import re
import tempfile
import unittest
from pathlib import Path

from marmalade import build, i18n, workbench


def action(id_="wr_1", kind="write", status="open", prompts=("which crm fits a small agency",), target=None, baseline=None, title="Write the page", why="Named in 2 of 10 answers."):
    return {"id": id_, "kind": kind, "status": status, "prompts": list(prompts), "target": target, "baseline": baseline,
            "title": title, "why": why, "handoff": f"Do the work for {id_}."}


LISTING = action("li_1", "listing", prompts=("best crm",), target="https://roundup.example/best")
SETUP = action("se_1", "setup", prompts=(), target="https://lumen.example")
NONE = {"brief": set(), "draft": set()}


class Steps(unittest.TestCase):
    def test_a_brief_or_a_draft_is_done_only_when_its_file_exists(self):
        self.assertEqual(workbench.steps(action(), made=NONE), [("Brief", "now"), ("Draft", ""), ("Shipped", ""), ("Verified", "")])
        self.assertEqual(workbench.steps(action(), made={"brief": {"wr_1"}, "draft": set()}), [("Brief", "done"), ("Draft", "now"), ("Shipped", ""), ("Verified", "")])
        self.assertEqual(workbench.steps(action(), made={"brief": {"wr_1"}, "draft": {"wr_1"}}), [("Brief", "done"), ("Draft", "done"), ("Shipped", "now"), ("Verified", "")])
        self.assertEqual(workbench.steps(action(status="doing"), made=NONE)[0], ("Brief", "now"))          # doing, and still no brief on disk

    def test_without_knowing_the_files_nothing_is_called_done_before_the_work_ships(self):
        self.assertEqual(workbench.steps(action()), [("Brief", "now"), ("Draft", ""), ("Shipped", ""), ("Verified", "")])
        self.assertEqual(workbench.steps(action(status="doing")), [("Brief", ""), ("Draft", "now"), ("Shipped", ""), ("Verified", "")])
        self.assertEqual(workbench.steps(action(status="shipped")), [("Brief", "done"), ("Draft", "done"), ("Shipped", "done"), ("Verified", "now")])
        for status in ("worked", "no_change"):
            self.assertEqual({state for _, state in workbench.steps(action(status=status))}, {"done"})

    def test_other_work_has_no_brief_and_a_draft_only_when_an_email_was_drafted(self):
        self.assertEqual(workbench.steps(LISTING), [("Shipped", "now"), ("Verified", "")])
        self.assertEqual(workbench.steps(dict(LISTING, status="pitched")), [("Shipped", "now"), ("Verified", "")])
        self.assertEqual(workbench.steps(LISTING, letter=True), [("Draft", "done"), ("Shipped", "now"), ("Verified", "")])   # the draft is on the card
        self.assertEqual(workbench.steps(dict(LISTING, status="shipped")), [("Shipped", "done"), ("Verified", "now")])

    def test_work_with_no_questions_cannot_be_verified_so_it_has_no_such_step(self):
        self.assertEqual(workbench.steps(SETUP), [])                                     # one step is no track
        self.assertEqual(workbench.steps(dict(SETUP, status="shipped")), [])
        self.assertEqual(workbench.steps(SETUP, letter=True), [("Draft", "done"), ("Shipped", "now")])
        self.assertEqual(workbench.commands(dict(SETUP, status="shipped")), [])           # `marmalade verify` would say there is nothing to verify

    def test_skipped_and_stale_work_is_on_no_step(self):
        for status in ("skipped", "stale"):
            self.assertEqual(workbench.steps(action(status=status)), [])

    def test_made_reads_the_briefs_and_drafts_in_a_project_folder(self):
        root = Path(tempfile.mkdtemp())
        self.assertEqual(workbench.made(root), NONE)
        (root / build.BRIEFS).mkdir()
        (root / build.BRIEFS / "wr_1.json").write_text("{}", encoding="utf-8")
        build.save_draft(root, "wr_2", "A draft.")
        self.assertEqual(workbench.made(root), {"brief": {"wr_1"}, "draft": {"wr_2"}})


class Commands(unittest.TestCase):
    def run_lines(self, a, made=None):
        return [command for _, command in workbench.commands(a, made=made)]

    def test_a_page_keeps_the_command_of_every_step_not_known_to_be_done(self):
        ship = "marmalade action wr_1 --status shipped --url URL"
        self.assertEqual(self.run_lines(action()), ["marmalade brief wr_1", "marmalade draft wr_1", ship])
        self.assertEqual(self.run_lines(action(status="doing")), ["marmalade brief wr_1", "marmalade draft wr_1", ship])
        self.assertEqual(self.run_lines(action(), {"brief": {"wr_1"}, "draft": set()}), ["marmalade draft wr_1", ship])
        self.assertEqual(self.run_lines(action(), {"brief": {"wr_1"}, "draft": {"wr_1"}}), [ship])

    def test_after_shipping_only_verify_is_left_and_then_nothing(self):
        self.assertEqual(self.run_lines(action(status="shipped")), ["marmalade verify"])
        for status in ("worked", "no_change", "skipped", "stale"):
            self.assertEqual(self.run_lines(action(status=status)), [])

    def test_only_a_new_page_is_shipped_with_an_address(self):
        fix = action("fi_1", "fix", target="https://lumen.example/pricing")
        self.assertEqual(self.run_lines(fix)[-1], "marmalade action fi_1 --status shipped")
        for other in (LISTING, dict(LISTING, status="pitched"), SETUP, action("th_1", "thread", target="https://forum.example/t?id=7")):
            self.assertEqual(self.run_lines(other), [f"marmalade action {other['id']} --status shipped"])      # a page answers cite already is never named
        correction = action("fi_2", "fix")                         # "Correct what AI says about you": a fix with no page of its own
        self.assertEqual(self.run_lines(correction)[-1], "marmalade action fi_2 --status shipped")
        self.assertTrue(workbench.takes_address(action()))
        self.assertFalse(workbench.takes_address(fix) or workbench.takes_address(correction))

    def test_an_id_with_shell_characters_is_quoted(self):
        self.assertEqual(self.run_lines(action("a; rm -rf x"))[0], "marmalade brief 'a; rm -rf x'")

    def test_the_draft_note_says_the_free_way_first_and_the_price(self):
        note = workbench.draft_note()
        self.assertIn(f"${build.DRAFT_EST:.2f}", note)
        self.assertIn("claude_code", note)
        self.assertLess(note.index("coding agent"), note.index("Treg"))


class Cards(unittest.TestCase):
    def test_one_card_per_action_with_its_text_escaped(self):
        page = workbench.html([action(), dict(SETUP, title='Fix <script>alert(1)</script> & "quotes"', why="5 < 6")])
        self.assertEqual(page.count('<li class="card act"'), 2)
        self.assertIn('id="a-wr_1" data-kind="write" data-status="open"', page)
        self.assertNotIn("<script>alert(1)", page)
        self.assertIn("Fix &lt;script&gt;alert(1)&lt;/script&gt; &amp; &quot;quotes&quot;", page)
        self.assertIn("5 &lt; 6", page)
        self.assertNotIn("<table", page)

    def test_every_copy_button_points_at_text_that_is_on_the_page_and_is_described_by_it(self):
        page = workbench.html([action(), LISTING], letter_for=lambda a: {"subject": "S", "body": "B", "to": ""} if a["kind"] == "listing" else None)
        ids = set(re.findall(r'\sid="([^"]+)"', page))
        buttons = re.findall(r'class="copy" data-from="([^"]+)" aria-describedby="([^"]+)"', page)
        self.assertEqual(len(buttons), 3 + 1 + 2 + 1)              # three commands on the page, one on the listing, instructions each, one email
        self.assertTrue(all(source == described and source in ids for source, described in buttons))
        self.assertEqual(len(ids), len(re.findall(r'\sid="', page)))              # no id twice
        self.assertIn('<pre id="plan-i1">Do the work for wr_1.</pre>', page)
        self.assertNotIn("<script src", page)

    def test_the_cost_of_a_draft_is_said_once_above_the_cards_that_offer_one(self):
        page = workbench.html([action(), action("wr_2"), LISTING])
        self.assertEqual(page.count(workbench.draft_note()), 1)
        self.assertLess(page.index(workbench.draft_note()), page.index('<ol class="wb">'))
        self.assertNotIn("Treg", workbench.html([LISTING, SETUP]))                       # no draft on the plan: nothing to price
        self.assertNotIn("Treg", workbench.html([action()], token="t0ken"))              # the app says it once, in its box at the top

    def test_a_report_for_an_agencys_client_has_no_commands_and_no_prices(self):
        page = workbench.html([action(), LISTING] + [action(f"wr_{i}") for i in range(workbench.SHOWN)], terminal=False)
        for word in ("marmalade", "Treg", "$"):
            self.assertNotIn(word, page.split("<script>")[0])
        self.assertIn("Instructions for your agent", page)

    def test_filters_appear_with_two_kinds_or_two_statuses_and_count_what_they_show(self):
        self.assertNotIn('class="pick"', workbench.html([action(), action("wr_2")]))
        page = workbench.html([action(), action("wr_2", status="doing"), SETUP])
        picks = re.findall(r'data-k="(\w+)" data-v="(\w*)">([^<]+?) ?(?:<span class="num">(\d+)</span>)?</button>', page)
        self.assertEqual([(k, v, n) for k, v, _, n in picks], [("kind", "", ""), ("kind", "write", "2"), ("kind", "setup", "1"),
                                                             ("status", "", ""), ("status", "open", "2"), ("status", "doing", "1")])
        self.assertIn('>Write a page <span class="num">2</span>', page)           # a space, so it is read "Write a page 2"
        self.assertIn('data-count="Showing {shown} of {total} actions"', page)
        self.assertIn(".act.hide{display:none}", workbench.CSS)                    # the card's own display would otherwise win over .hide

    def test_a_drafted_email_gets_its_own_copy_button(self):
        letter = {"subject": "A CRM for your <roundup>", "body": "Hello,\n\nLumen & co.", "to": "editor@roundup.example"}
        page = workbench.html([LISTING, action()], letter_for=lambda a: letter if a["id"] == "li_1" else None)
        first, second = page.split('<li class="card act"')[1:]
        self.assertIn("Draft email", first)
        self.assertIn('data-copy="To: editor@roundup.example\nSubject: A CRM for your &lt;roundup&gt;\n\n"', first)
        self.assertIn('<pre id="plan-l1">Hello,\n\nLumen &amp; co.</pre>', first)
        self.assertIn('<li class="done">Draft</li>', first)        # the email is this action's draft, and it is written
        self.assertNotIn("Draft email", second)
        self.assertNotIn("Copy email", second)
        no_to = workbench.html([LISTING], letter_for=lambda a: dict(letter, to=None))
        self.assertNotIn("To:", no_to)
        self.assertIn("Subject: A CRM", no_to)

    def test_shipped_work_says_when_where_and_from_what_baseline(self):
        base = {"day": "2026-11-03", "url": "https://lumen.example/agencies", "visibility": 0.25, "answers": 40}
        page = workbench.html([action(status="shipped", baseline=base)])
        self.assertIn("Shipped 3 November 2026", page)
        self.assertIn('href="https://lumen.example/agencies"', page)
        self.assertIn("baseline: named in 25% of 40 answers", page)
        quiet = workbench.html([action(status="shipped", baseline={"day": "2026-11-03", "url": None, "visibility": None, "answers": 0})])
        self.assertIn("Shipped 3 November 2026", quiet)
        self.assertNotIn("baseline:", quiet)                        # no answers that day: no share to quote

    def test_a_stored_address_that_is_a_script_is_shown_and_never_linked(self):
        base = {"day": "2026-11-03", "url": "javascript:alert(1)", "visibility": 0.25, "answers": 40}
        page = workbench.html([action(status="shipped", baseline=base)])
        self.assertIn("javascript:alert(1)", page)
        self.assertNotIn("href=", page.split("<script>")[0])

    def test_in_the_app_a_card_has_buttons_for_the_statuses_it_can_move_to(self):
        cards = [action("wr_{1}", title="braces in an id"), LISTING, action("fi_1", "fix", status="doing", target="https://lumen.example/pricing"),
                 action("wr_3", status="shipped"), action("wr_4", status="worked")]
        page = workbench.html(cards, token="t0ken")
        sets = dict(zip(("page", "listing", "fix", "shipped", "worked"), ["".join(c.split('class="act-set"')[1:]) for c in page.split('<li class="card act"')[1:]]))
        offered = lambda name: re.findall(r'name="status" value="(\w+)"', sets[name])
        self.assertEqual(offered("page"), ["doing", "skipped", "shipped"])
        self.assertEqual(offered("listing"), ["doing", "pitched", "skipped", "shipped"])        # only outreach can be pitched
        self.assertEqual(offered("fix"), ["open", "skipped", "shipped"])
        self.assertEqual(offered("shipped"), [])               # shipping it again would save a new baseline over the measured one
        self.assertEqual(offered("worked"), [])
        self.assertEqual(page.count('name="token" value="t0ken"'), 6)                           # two forms on each card that can move
        self.assertIn('name="id" value="wr_{1}"', page)
        self.assertIn(">skipped, off the plan<", sets["page"])                                  # the button says what skipping does
        self.assertIn('name="url"', sets["page"])                                               # a new page has an address to give
        self.assertNotIn('name="url"', sets["listing"] + sets["fix"])                           # a page answers cite already has none
        self.assertNotIn("<form", workbench.html(cards))                                        # the file on disk has no forms

    def test_a_long_plan_says_how_many_more_there_are(self):
        many = [action(f"wr_{i}") for i in range(workbench.SHOWN + 3)]
        page = workbench.html(many)
        self.assertEqual(page.count('<li class="card act"'), workbench.SHOWN)
        self.assertIn("And 3 more. <code>marmalade plan</code> lists every action.", page)
        self.assertEqual(workbench.html([]), "")

    def test_in_another_language_the_labels_are_translated_and_the_commands_are_not(self):
        page = workbench.html([action()], i18n.Lang("de"))
        self.assertIn("marmalade draft wr_1", page)
        self.assertNotIn(">Copy<", page)
        self.assertNotIn(">Brief</li>", page)


if __name__ == "__main__":
    unittest.main()
