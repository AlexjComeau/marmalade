"""The plan as cards: where an action stands, the command for its next step, the copy buttons, the filters and an
email draft handed in from outside. Made-up actions, no project, no network."""
import re
import unittest

from marmalade import build, i18n, workbench


def action(id_="wr_1", kind="write", status="open", prompts=("which crm fits a small agency",), target=None, baseline=None, title="Write the page", why="Named in 2 of 10 answers."):
    return {"id": id_, "kind": kind, "status": status, "prompts": list(prompts), "target": target, "baseline": baseline,
            "title": title, "why": why, "handoff": f"Do the work for {id_}."}


class Steps(unittest.TestCase):
    def states(self, a, drafted=False):
        return [(name, state) for name, state in workbench.steps(a, drafted)]

    def test_a_page_goes_brief_draft_shipped_verified(self):
        self.assertEqual(self.states(action()), [("Brief", "now"), ("Draft", ""), ("Shipped", ""), ("Verified", "")])
        self.assertEqual(self.states(action(status="doing")), [("Brief", "done"), ("Draft", "now"), ("Shipped", ""), ("Verified", "")])
        self.assertEqual(self.states(action(status="shipped")), [("Brief", "done"), ("Draft", "done"), ("Shipped", "done"), ("Verified", "now")])
        for status in ("worked", "no_change"):
            self.assertEqual({state for _, state in self.states(action(status=status))}, {"done"})

    def test_other_work_has_no_draft_step_unless_an_email_was_drafted(self):
        listing = action("li_1", "listing", prompts=(), target="https://roundup.example/best")
        self.assertEqual(self.states(listing), [("Brief", "now"), ("Shipped", ""), ("Verified", "")])
        self.assertEqual(self.states(dict(listing, status="pitched")), [("Brief", "done"), ("Shipped", "now"), ("Verified", "")])
        self.assertEqual([name for name, _ in self.states(listing, drafted=True)], ["Brief", "Draft", "Shipped", "Verified"])
        self.assertEqual(self.states(action("fi_1", "fix", prompts=())), [("Brief", "now"), ("Shipped", ""), ("Verified", "")])   # a fix with no question is not a page

    def test_skipped_and_stale_work_is_on_no_step(self):
        for status in ("skipped", "stale"):
            self.assertEqual(workbench.steps(action(status=status)), [])


class Commands(unittest.TestCase):
    def run_lines(self, a):
        return [command for _, command, _ in workbench.commands(a)]

    def test_each_status_gets_the_command_that_moves_it_on(self):
        self.assertEqual(self.run_lines(action()), ["marmalade brief wr_1"])
        self.assertEqual(self.run_lines(action(status="doing")), ["marmalade draft wr_1", "marmalade action wr_1 --status shipped --url URL"])
        self.assertEqual(self.run_lines(action(status="shipped")), ["marmalade verify"])
        self.assertEqual(self.run_lines(action(status="worked")), [])
        self.assertEqual(self.run_lines(action(status="skipped")), [])

    def test_work_that_is_not_a_page_goes_straight_to_marking_it_live_with_its_own_address(self):
        thread = action("th_1", "thread", prompts=(), target="https://forum.example/t?id=7&page=2")
        self.assertEqual(self.run_lines(thread), ["marmalade action th_1 --status shipped --url 'https://forum.example/t?id=7&page=2'"])
        self.assertEqual(self.run_lines(dict(thread, status="pitched")), self.run_lines(thread))

    def test_only_the_draft_says_what_it_costs(self):
        notes = {command.split()[1]: note for a in (action(), action(status="doing"), action(status="shipped")) for _, command, note in workbench.commands(a)}
        self.assertEqual({k for k, v in notes.items() if v}, {"draft"})
        self.assertIn(f"${build.DRAFT_EST:.2f}", notes["draft"])
        self.assertIn("claude_code", notes["draft"])
        self.assertLess(notes["draft"].index("coding agent"), notes["draft"].index("Treg"))      # the free way is said first

    def test_an_id_with_shell_characters_is_quoted(self):
        self.assertEqual(self.run_lines(action("a; rm -rf x")), ["marmalade brief 'a; rm -rf x'"])


class Cards(unittest.TestCase):
    def test_one_card_per_action_with_its_text_escaped(self):
        page = workbench.html([action(), action("se_1", "setup", prompts=(), title='Fix <script>alert(1)</script> & "quotes"', why="5 < 6")])
        self.assertEqual(page.count('<li class="card act"'), 2)
        self.assertIn('id="a-wr_1" data-kind="write" data-status="open"', page)
        self.assertNotIn("<script>alert(1)", page)
        self.assertIn("Fix &lt;script&gt;alert(1)&lt;/script&gt; &amp; &quot;quotes&quot;", page)
        self.assertIn("5 &lt; 6", page)
        self.assertNotIn("<table", page)

    def test_every_copy_button_points_at_text_that_is_on_the_page(self):
        page = workbench.html([action(), action("wr_2", status="doing"), action("li_1", "listing", prompts=(), target="https://roundup.example/best")],
                              letter_for=lambda a: {"subject": "S", "body": "B", "to": ""} if a["kind"] == "listing" else None)
        ids = set(re.findall(r'\sid="([^"]+)"', page))
        sources = re.findall(r'class="copy" data-from="([^"]+)"', page)
        self.assertEqual(len(sources), 3 + 4 + 1)                  # a command each, two for the page under way, instructions each, one email
        self.assertLessEqual(set(sources), ids)
        self.assertEqual(len(ids), len(re.findall(r'\sid="', page)))              # no id twice
        self.assertIn('<pre id="plan-i1">Do the work for wr_1.</pre>', page)
        self.assertNotIn("<script src", page)

    def test_filters_appear_with_two_kinds_or_two_statuses_and_count_what_they_show(self):
        self.assertNotIn('class="pick"', workbench.html([action(), action("wr_2")]))
        page = workbench.html([action(), action("wr_2", status="doing"), action("se_1", "setup", prompts=())])
        picks = re.findall(r'data-k="(\w+)" data-v="(\w*)">([^<]+)(?:<span class="num">(\d+)</span>)?', page)
        self.assertEqual([(k, v, n) for k, v, _, n in picks], [("kind", "", ""), ("kind", "write", "2"), ("kind", "setup", "1"),
                                                             ("status", "", ""), ("status", "open", "2"), ("status", "doing", "1")])
        self.assertIn('data-count="Showing {shown} of {total} actions"', page)

    def test_a_drafted_email_gets_its_own_copy_button(self):
        letter = {"subject": "A CRM for your <roundup>", "body": "Hello,\n\nLumen & co.", "to": "editor@roundup.example"}
        page = workbench.html([action("li_1", "listing", prompts=(), target="https://roundup.example/best"), action()],
                              letter_for=lambda a: letter if a["id"] == "li_1" else None)
        first, second = page.split('<li class="card act"')[1:]
        self.assertIn("Draft email", first)
        self.assertIn('data-copy="To: editor@roundup.example\nSubject: A CRM for your &lt;roundup&gt;\n\n"', first)
        self.assertIn('<pre id="plan-l1">Hello,\n\nLumen &amp; co.</pre>', first)
        self.assertIn("<li>Draft</li>", first)                     # the email is this action's draft step
        self.assertNotIn("Draft email", second)
        self.assertNotIn("Copy email", second)
        no_to = workbench.html([action("li_1", "listing", prompts=())], letter_for=lambda a: dict(letter, to=None))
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

    def test_a_long_plan_says_how_many_more_there_are(self):
        many = [action(f"wr_{i}") for i in range(workbench.SHOWN + 3)]
        page = workbench.html(many)
        self.assertEqual(page.count('<li class="card act"'), workbench.SHOWN)
        self.assertIn("And 3 more. <code>marmalade plan</code> lists every action.", page)
        self.assertEqual(workbench.html([]), "")

    def test_in_another_language_the_labels_are_translated_and_the_commands_are_not(self):
        page = workbench.html([action(status="doing")], i18n.Lang("de"))
        self.assertIn("marmalade draft wr_1", page)
        self.assertNotIn(">Copy command<", page)
        self.assertNotIn("<li class=\"done\">Brief</li><li class=\"now\" aria-current=\"step\">Draft</li>", page)


if __name__ == "__main__":
    unittest.main()
