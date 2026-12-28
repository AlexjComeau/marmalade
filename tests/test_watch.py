"""The watch: it speaks up when a site stops being readable by AI bots, says so once, and keeps no webhook address.
No network: the site is a dict of pages that a stand-in `get` reads, and the second look is a call the test can see."""
try:
    import tidy  # noqa: F401
except ImportError:
    from tests import tidy  # noqa: F401
import contextlib
import datetime
import io
import json
import os
import plistlib
import shlex
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import marmalade
from marmalade import cli, config, notify, ready, research, schedule, watch

SITE = "quill.example"
BODY = "<main><h1>Quillbase</h1><p>" + "A shared inbox for small teams that answer customers all day. " * 30 + "</p></main>"
HOME = ('<html><head><title>Quillbase | Shared inbox</title><meta name="description" content="A shared inbox for small teams.">'
        '<script type="application/ld+json">{"@type": "Organization", "name": "Quillbase", "sameAs": ["https://github.com/quillbase"]}</script>'
        f'</head><body>{BODY}<footer><a href="https://github.com/quillbase">GitHub</a></footer></body></html>')
NOINDEX = HOME.replace("<head>", '<head><meta name="robots" content="noindex">')
ROBOTS = "User-agent: *\nAllow: /\nSitemap: https://quill.example/sitemap.xml\n"
SHUT = "User-agent: OAI-SearchBot\nDisallow: /\n" + ROBOTS
PAGES = {"/": HOME, "/robots.txt": ROBOTS, "/llms.txt": "# Quillbase\n\n> A shared inbox for small teams.\n",
         "/sitemap.xml": "<urlset><url><loc>https://quill.example/</loc><lastmod>2026-12-01</lastmod></url></urlset>",
         "/llms-full.txt": "# Quillbase\n\n" + "Every page as text. " * 30, "/index.md": "# Quillbase\n\nA shared inbox.\n"}
DAY = datetime.date(2026, 12, 20)
SECRET = "T0SECRET/B0SECRET/xyzzySECRET"
HOOK = "https://hooks.slack.example/services/" + SECRET


class Site:
    """A made-up site: `pages` by path, `down` for no answer at all, `refuse` for the bots its firewall turns away."""
    def __init__(self):
        self.pages, self.down, self.refuse, self.waits, self.then = dict(PAGES), False, (), [], None
        self.status = {}                        # path -> the error status it answers with

    def get(self, url, timeout=20, local=False, ua=None, limit=None, into=None):
        if self.down:
            return 0, ""
        if ua and any(bot in ua for bot in self.refuse):
            return 403, ""
        path = url.split(".example", 1)[1] or "/"
        if path in self.status:
            return self.status[path], ""
        return (200, self.pages[path]) if path in self.pages else (404, "")

    def sleep(self, seconds):
        self.waits.append(seconds)
        if self.then:                   # what changes between the first look and the second
            self.then()
            self.then = None

    def watch(self, old=None, days=0, firewall=False):
        return watch.run(SITE, old, get=self.get, as_bot=(lambda url, ua: self.get(url, ua=ua)) if firewall else None,
                         sleep=self.sleep, today=DAY + datetime.timedelta(days=days))


def keys(rows):
    return [r["key"] for r in rows]


def page(title, extra="", body=BODY):
    return HOME.replace("Quillbase | Shared inbox", title).replace("<head>", "<head>" + extra).replace(BODY, body)


NOIDX = '<meta name="robots" content="noindex">'


def smap(*paths):
    return "<urlset>" + "".join(f"<url><loc>https://quill.example{p}</loc><lastmod>2026-12-01</lastmod></url>" for p in paths) + "</urlset>"


def judged(results, old=None, days=0, version=None):
    """One run against a made-up audit: {key: ok} or {key: (ok, detail)}. Both looks see the same."""
    audit = research.Audit({k: v if isinstance(v, tuple) else (v, f"{k} {v}") for k, v in results.items()})
    with mock.patch.object(research, "audit_site", lambda *a, **k: audit), \
            mock.patch.object(marmalade, "__version__", version or marmalade.__version__):
        return watch.run(SITE, old, sleep=lambda s: None, today=DAY + datetime.timedelta(days=days))


def said(r):
    """Everything a run would post, as one string."""
    return json.dumps([notify.alert(t, lines, "slack") for t, lines in watch.messages(r)], ensure_ascii=False).replace("\u200b", "")


ALL_GOOD = {k: True for k in ready.CHECKS if k != "pricing"}


class WorseInsideAFailingCheck(unittest.TestCase):
    def test_a_noindex_on_the_home_page_of_a_site_that_already_had_one_is_an_alert(self):
        s = Site()
        s.pages.update({"/sitemap.xml": smap("/a"), "/a": page("Quillbase | A", NOIDX)})
        state = s.watch()["state"]
        s.pages["/"] = NOINDEX
        r = s.watch(state, days=1)
        self.assertEqual((r["alert"], keys(r["worse"]), r["broke"]), (True, ["indexable"], []))
        self.assertIn("the home page", said(r))
        self.assertNotIn("nothing changed", watch.text(r, [], {}, "w"))
        self.assertEqual(s.watch(r["state"], days=2)["alert"], False)

    def test_more_bots_named_in_robots_txt_is_an_alert(self):
        s = Site()
        s.pages["/robots.txt"] = "User-agent: PerplexityBot\nDisallow: /\n" + ROBOTS
        state = s.watch()["state"]
        s.pages["/robots.txt"] = "User-agent: *\nDisallow: /\n"
        r = s.watch(state, days=1)
        self.assertEqual((r["alert"], "robots" in keys(r["worse"])), (True, True))
        self.assertIn("OAI-SearchBot", said(r))

    def test_more_bots_turned_away_by_the_firewall_is_an_alert(self):
        s = Site()
        s.refuse = ("PerplexityBot",)
        state = s.watch(firewall=True)["state"]
        s.refuse = ("PerplexityBot", "OAI-SearchBot")
        r = s.watch(state, days=1, firewall=True)
        self.assertEqual((r["alert"], keys(r["worse"])), (True, ["bots"]))
        self.assertEqual(r["worse"][0]["what"], "now also turns away OAI-SearchBot")

    def test_fewer_bots_a_rewording_or_a_new_training_bot_is_not_an_alert(self):
        old = "blocks OAI-SearchBot, PerplexityBot"
        state = judged({**ALL_GOOD, "robots": (False, old)})["state"]
        for detail in ("blocks OAI-SearchBot", "blocks PerplexityBot, OAI-SearchBot", "blocks GPTBot, OAI-SearchBot, PerplexityBot",
                       "OAI-SearchBot and PerplexityBot are blocked"):
            r = judged({**ALL_GOOD, "robots": (False, detail)}, state, days=1)
            self.assertEqual((r["alert"], r["worse"]), (False, []), detail)
        r = judged({**ALL_GOOD, "robots": (False, "blocks OAI-SearchBot, Claude-User")}, state, days=1)
        self.assertEqual((r["alert"], r["worse"][0]["what"]), (True, "now also blocks Claude-User"))

    def test_the_home_page_named_where_it_was_not_is_worse(self):
        cases = (("indexable", "noindex on quill.example/a", "noindex on quill.example/a, the home page", True),
                 ("indexable", "a canonical that names another page on the home page", "noindex on the home page", True),
                 ("indexable", "noindex on the home page", "noindex on the home page, quill.example/b", False),
                 ("snippets", "quill.example/a carries nosnippet or max-snippet:0", "the home page carries nosnippet or max-snippet:0", True),
                 ("snippets", "the home page carries nosnippet", "quill.example/a carries nosnippet", False))
        for key, before, after, alert in cases:
            state = judged({**ALL_GOOD, key: (False, before)})["state"]
            r = judged({**ALL_GOOD, key: (False, after)}, state, days=1)
            self.assertEqual(keys(r["worse"]), [key] if alert else [], (before, after))

    def test_a_score_that_falls_ten_points_is_an_alert_and_nine_is_not(self):
        state = judged({**ALL_GOOD, "llms_txt": (False, "not found")})["state"]
        now = {**ALL_GOOD, "llms_txt": (False, "found, but it is empty")}
        score = state["score"]
        r = judged(now, {**state, "score": score + 9}, days=1)
        self.assertEqual((r["alert"], r["fell"]), (False, False))
        self.assertIn("no check changed between pass and fail", watch.text(r, [], {}, "w"))
        r = judged(now, {**state, "score": score + 10}, days=1)
        self.assertEqual((r["alert"], r["fell"], keys(r["changed"])), (True, True, ["llms_txt"]))
        self.assertIn(f"the score fell from {score + 10} to {score}", said(r))
        self.assertEqual(watch.text(r, [], {}, "w").splitlines()[0], f"{SITE}: the score fell from {score + 10} to {score}.")
        for part in ("Was: not found", "Now: found, but it is empty"):
            self.assertIn(part, said(r))
            self.assertIn(part, watch.text(r, [], {}, "w"))

    def test_a_second_look_that_passes_neither_announces_a_fix_nor_a_fall(self):
        s = Site()
        s.pages["/robots.txt"] = "User-agent: PerplexityBot\nDisallow: /\n" + ROBOTS
        state = s.watch()["state"]
        s.pages["/robots.txt"] = "User-agent: *\nDisallow: /\n"
        s.then = lambda: s.pages.update({"/robots.txt": ROBOTS})
        r = s.watch(state, days=1)
        self.assertEqual((r["fixed"], r["worse"], r["alert"], r["state"]["checks"]["robots"]), ([], [], False, False))

    def test_a_fall_that_only_the_first_look_sees_is_not_counted(self):
        state = judged({**ALL_GOOD, "llms_txt": (False, "not found")})["state"]
        state["score"] += 30
        looks = iter([research.Audit({**{k: (True, "") for k in ALL_GOOD}, "llms_txt": (False, "empty"), "robots": (False, "blocks CCBot")}),
                      research.Audit({**{k: (True, "") for k in ALL_GOOD}, "llms_txt": (False, "not found")})])
        state["score"] = judged({**ALL_GOOD, "llms_txt": False})["score"]
        with mock.patch.object(research, "audit_site", lambda *a, **k: next(looks)):
            r = watch.run(SITE, state, sleep=lambda s: None, today=DAY)
        self.assertEqual((r["alert"], r["fell"], r["broke"]), (False, False, []))

    def test_a_worse_reading_the_second_look_does_not_see_is_not_counted(self):
        s = Site()
        s.pages["/robots.txt"] = "User-agent: PerplexityBot\nDisallow: /\n" + ROBOTS
        state = s.watch()["state"]
        s.pages["/robots.txt"], good = "User-agent: *\nDisallow: /\n", s.pages["/robots.txt"]
        s.waits.clear()
        s.then = lambda: s.pages.update({"/robots.txt": good})
        r = s.watch(state, days=1)
        self.assertEqual((r["alert"], r["worse"], len(s.waits)), (False, [], 1))


class Sampled(unittest.TestCase):
    def test_checks_that_judge_a_sample_wait_for_a_second_run_in_both_directions(self):
        for key in ("thin", "indexable", "snippets", "twins", "agent_docs"):
            for start in (True, False):
                state = judged({**ALL_GOOD, key: start})["state"]
                one = judged({**ALL_GOOD, key: not start}, state, days=1)
                self.assertEqual((one["broke"], one["fixed"], one["alert"], one["waiting"]), ([], [], False, [key]), (key, start))
                self.assertEqual(one["state"]["checks"][key], start)
                self.assertIn("waiting for the next run", watch.text(one, [], {}, "w"))
                two = judged({**ALL_GOOD, key: not start}, one["state"], days=2)
                self.assertEqual(keys(two["broke" if start else "fixed"]), [key], (key, start))
                self.assertEqual(two["state"]["waiting"], {})
                back = judged({**ALL_GOOD, key: start}, one["state"], days=2)          # it went back: nothing was ever news
                self.assertEqual((back["broke"], back["fixed"], back["state"]["waiting"]), ([], [], {}))
                again = judged({**ALL_GOOD, key: not start}, back["state"], days=3)
                self.assertEqual((again["broke"], again["fixed"]), ([], []))

    def test_a_second_look_is_announced_before_the_wait(self):
        order = []
        looks = iter([research.Audit({k: (k != "robots", "") for k in ALL_GOOD}), research.Audit({k: (k != "robots", "") for k in ALL_GOOD})])
        with mock.patch.object(research, "audit_site", lambda *a, **k: next(looks)):
            watch.run(SITE, judged(ALL_GOOD)["state"], sleep=lambda s: order.append(("slept", s)), say=lambda s: order.append(("said", s)), today=DAY)
        self.assertEqual(order, [("said", watch.WAIT), ("slept", watch.WAIT)])
        with mock.patch.object(research, "audit_site", lambda *a, **k: research.Audit({k: (True, "") for k in ALL_GOOD})):
            watch.run(SITE, judged(ALL_GOOD)["state"], sleep=order.append, say=order.append, today=DAY)
        self.assertEqual(len(order), 2)                                 # nothing changed: one look, no wait, nothing said

    def test_two_looks_that_disagree_start_the_wait_again(self):
        state = judged(ALL_GOOD)["state"]
        one = judged({**ALL_GOOD, "thin": False}, state, days=1)
        looks = iter([research.Audit({k: (k != "thin", "") for k in ALL_GOOD}), research.Audit({k: (True, "") for k in ALL_GOOD})])
        with mock.patch.object(research, "audit_site", lambda *a, **k: next(looks)):
            two = watch.run(SITE, one["state"], sleep=lambda s: None, today=DAY)
        self.assertEqual(two["state"]["waiting"], {})
        self.assertEqual(judged({**ALL_GOOD, "thin": False}, two["state"], days=3)["broke"], [])

    def test_a_run_that_cannot_judge_it_keeps_what_is_waiting(self):
        state = judged(ALL_GOOD)["state"]
        one = judged({**ALL_GOOD, "thin": False}, state, days=1)
        two = judged({**ALL_GOOD, "thin": None}, one["state"], days=2)
        self.assertEqual(keys(judged({**ALL_GOOD, "thin": False}, two["state"], days=3)["broke"]), ["thin"])

    def test_a_change_that_names_the_home_page_is_not_held_and_other_checks_are_not(self):
        state = judged(ALL_GOOD)["state"]
        for key, detail in (("indexable", "noindex on the home page"), ("snippets", "the home page carries nosnippet")):
            r = judged({**ALL_GOOD, key: (False, detail)}, state, days=1)
            self.assertEqual(keys(r["broke"]), [key])
            self.assertEqual(keys(judged(ALL_GOOD, r["state"], days=2)["fixed"]), [key])
        self.assertEqual(keys(judged({**ALL_GOOD, "llms_txt": False}, state, days=1)["broke"]), ["llms_txt"])

    def test_a_sampled_page_that_answers_500_once_is_neither_fixed_nor_broken(self):
        s = Site()
        s.pages.update({"/sitemap.xml": smap("/a"), "/a": page("A", NOIDX)})
        state = s.watch()["state"]
        s.status["/a"] = 500
        r = s.watch(state, days=1)
        self.assertEqual((r["broke"], r["fixed"], r["alert"]), ([], [], False))
        del s.status["/a"]
        back = s.watch(r["state"], days=2)
        self.assertEqual((back["broke"], back["fixed"], back["alert"]), ([], [], False))


class NotJudged(unittest.TestCase):
    def test_two_runs_in_a_row_is_said_once_and_again_only_after_it_was_judged(self):
        s = Site()
        state = s.watch()["state"]
        s.status["/robots.txt"] = 500
        alerts = []
        for day in range(1, 8):
            r = s.watch(state, days=day)
            state = r["state"]
            alerts.append(r["alert"])
            if day == 2:
                self.assertIn("robots", keys(r["stuck"]))
                self.assertIn("could not be judged on 2 runs in a row", said(r))
                self.assertIn("answered 500", said(r))
                self.assertIn("RFC 9309", said(r))
                self.assertIn("keep out", said(r))
                self.assertNotIn("Could not be judged this time: robots.txt", watch.text(r, [], {}, "w"))     # said once, above
            self.assertTrue(state["checks"]["robots"])
        self.assertEqual(alerts, [False, True, False, False, False, False, False])
        del s.status["/robots.txt"]
        state = s.watch(state, days=8)["state"]
        s.status["/robots.txt"] = 403
        state = s.watch(state, days=9)["state"]
        r = s.watch(state, days=10)
        self.assertTrue(r["alert"])
        self.assertNotIn("RFC 9309", said(r))              # a 4xx answer reads as "no rules", not as "keep out"

    def test_a_check_that_could_not_be_judged_keeps_its_value(self):
        state = judged(ALL_GOOD)["state"]
        r = judged({**ALL_GOOD, "llms_full": (None, "could not check: llms-full.txt answered 503"), "twins": None}, state, days=1)
        self.assertEqual((r["broke"], r["alert"], r["state"]["checks"]["llms_full"]), ([], False, True))
        gone = dict(ALL_GOOD)
        del gone["twins"]                                   # the audit leaves a check out when it could not judge it
        r = judged(gone, r["state"], days=2)
        self.assertEqual((keys(r["stuck"]), r["state"]["checks"]["twins"]), (["twins"], True))

    def test_a_check_first_judged_after_the_first_run_and_failing_is_an_alert(self):
        s = Site()
        s.status["/robots.txt"] = 500
        state = s.watch()["state"]
        del s.status["/robots.txt"]
        s.pages["/robots.txt"] = SHUT
        r = s.watch(state, days=1)
        self.assertEqual((r["alert"], "robots" in keys(r["broke"])), (True, True))
        self.assertIn("First time this one could be judged", said(r))


class NoLongerRun(unittest.TestCase):
    def test_a_removed_sitemap_takes_its_dependants_with_it_and_they_come_back_quietly(self):
        s = Site()
        s.pages["/robots.txt"] = "User-agent: *\nAllow: /\n"                  # sitemap_named already fails
        state = s.watch()["state"]
        sitemap = s.pages.pop("/sitemap.xml")
        r = s.watch(state, days=1)
        self.assertEqual(keys(r["broke"]), ["sitemap"])
        self.assertEqual([k for k in ("sitemap_named", "lastmod") if k in r["state"]["checks"]], [])
        self.assertNotIn("sitemap_named", keys(r["failing"]))
        self.assertEqual(r["score"], ready.score({k: (v, "") for k, v in r["state"]["checks"].items()})["score"])
        s.pages["/sitemap.xml"] = sitemap
        back = s.watch(r["state"], days=2)
        self.assertEqual((keys(back["fixed"]), back["broke"], back["alert"]), (["sitemap"], [], False))
        self.assertIn("sitemap_named", keys(back["failing"]))

    def test_thin_pages_have_nothing_to_judge_without_a_sitemap_and_that_is_not_a_second_alert(self):
        state = judged(ALL_GOOD)["state"]
        gone = {**ALL_GOOD, "sitemap": False, "thin": (None, "could not check: no sitemap to pick pages from")}
        del gone["sitemap_named"], gone["lastmod"]
        for day in (1, 2, 3):
            r = judged(gone, state, days=day)
            state = r["state"]
            self.assertEqual(r["stuck"], [])
        self.assertNotIn("thin", state["checks"])
        back = judged({**ALL_GOOD, "thin": False}, state, days=4)
        self.assertEqual(back["waiting"], ["thin"])

    def test_docs_that_are_gone_and_a_key_no_version_runs_are_dropped(self):
        state = judged({**ALL_GOOD, "agent_docs": False})["state"]
        state["checks"]["oldcheck"] = False
        state["since"]["oldcheck"] = "2026-12-01"
        gone = dict(ALL_GOOD)
        del gone["agent_docs"]
        r = judged(gone, state, days=1)
        self.assertEqual((r["failing"], r["alert"]), ([], False))
        self.assertEqual({"agent_docs", "oldcheck"} & set(r["state"]["checks"]), set())


class Late(unittest.TestCase):
    def late(self, first, then):
        """The message of the run `first` could not be posted; `then` is the next run that can -> what arrives."""
        state = judged(ALL_GOOD)["state"]

        def bad(*a, **k):
            raise SystemExit("down")

        r = judged(first[0], state, days=1)
        r2 = None
        with mock.patch.object(notify, "post", bad):
            watch.deliver(r, {"slack": HOOK})
            for n, results in enumerate(first[1:], 2):
                r = judged(results, r["state"], days=n)
                watch.deliver(r, {"slack": HOOK})
        sent = []
        r2 = judged(then, r["state"], days=9)
        with mock.patch.object(notify, "post", lambda url, body, kind="slack": sent.append(body["text"])):
            watch.deliver(r2, {"slack": HOOK})
        return sent

    def test_a_check_set_aside_is_not_called_fixed(self):
        named = {**ALL_GOOD, "sitemap_named": False}
        gone = {**ALL_GOOD, "sitemap": False}
        del gone["sitemap_named"], gone["lastmod"]
        sent = self.late([named], gone)
        self.assertNotIn("fixed", sent[0])

    def test_a_check_that_can_be_judged_again_is_said(self):
        stuck = {**ALL_GOOD, "llms_full": None}
        sent = self.late([stuck, stuck], ALL_GOOD)
        self.assertIn("Since then it could be judged again", sent[0])

    def test_a_site_that_answers_again_is_said(self):
        down = {k: None for k in ALL_GOOD}
        sent = self.late([down, down], ALL_GOOD)
        self.assertIn("Since then the site can be read again", sent[0])


class Upgrade(unittest.TestCase):
    def test_new_checks_are_adopted_and_a_changed_verdict_is_not_the_site_breaking(self):
        old = dict(ALL_GOOD)
        del old["twins"], old["lastmod"]
        state = judged(old, version="0.22.0")["state"]
        self.assertEqual(state["version"], "0.22.0")
        r = judged({**ALL_GOOD, "lastmod": False, "llms_txt": False}, state, days=1, version="0.23.0")
        self.assertEqual((r["alert"], r["broke"], r["added"], keys(r["rejudged"])), (False, [], 2, ["llms_txt"]))
        self.assertIn("Watching 2 more checks since the upgrade", watch.text(r, [], {}, "w"))
        self.assertIn("Marmalade was updated", said(r))
        self.assertEqual((r["state"]["version"], r["state"]["checks"]["lastmod"]), ("0.23.0", False))
        same = judged({**ALL_GOOD, "lastmod": False}, judged(old)["state"], days=1)
        self.assertEqual((same["alert"], keys(same["broke"])), (True, ["lastmod"]))


class TwoLooks(unittest.TestCase):
    def test_one_bad_reading_on_the_first_run_is_not_stored(self):
        s = Site()
        s.status["/llms-full.txt"] = 404                      # the file is missing on the first look only
        s.then = s.status.clear
        state = s.watch()["state"]
        self.assertEqual((state["checks"]["llms_full"], len(s.waits)), (True, 1))

    def test_on_the_first_run_one_reading_is_kept_when_the_second_cannot_be_had(self):
        s = Site()
        s.pages["/robots.txt"] = SHUT
        s.then = lambda: s.status.update({"/robots.txt": 500})
        self.assertIs(s.watch()["state"]["checks"]["robots"], False)

    def test_a_fix_is_read_twice_before_it_is_announced(self):
        s = Site()
        s.pages["/robots.txt"] = SHUT
        state = s.watch()["state"]
        s.pages["/robots.txt"] = ROBOTS
        s.then = lambda: s.pages.update({"/robots.txt": SHUT})
        r = s.watch(state, days=1)
        self.assertEqual((r["fixed"], r["state"]["checks"]["robots"], watch.messages(r)), ([], False, []))

    def test_every_suspect_is_read_again(self):
        s = Site()
        state = s.watch()["state"]
        s.pages["/robots.txt"] = SHUT
        del s.pages["/llms.txt"]
        r = s.watch(state, days=1)
        self.assertEqual(keys(r["broke"]), ["robots", "llms_txt"])
        s.pages.update(PAGES)
        s.pages["/robots.txt"] = SHUT
        del s.pages["/llms.txt"]
        s.then = lambda: s.pages.update(PAGES)
        self.assertEqual(s.watch(state, days=1)["broke"], [])

    def test_robots_txt_not_answering_leaves_what_is_read_from_it_alone(self):
        s = Site()
        s.pages["/robots.txt"] = "User-agent: *\nContent-Signal: ai-input=no\nSitemap: https://quill.example/sitemap.xml\n"
        state = s.watch()["state"]
        s.status["/robots.txt"] = 500
        r = s.watch(state, days=1)
        self.assertEqual((r["fixed"], r["broke"]), ([], []))
        self.assertLessEqual({"signals", "sitemap_named"}, set(r["not_checked"]))


class Messages(unittest.TestCase):
    def test_the_alert_says_what_to_do_how_sure_it_is_and_when(self):
        s = Site()
        state = s.watch(firewall=True)["state"]
        s.refuse = ("OAI-SearchBot",)
        r = s.watch(state, days=1, firewall=True)
        for part in ("21 December 2026", "What to do: Let AI bots through your CDN or firewall", "Read twice", "docs/watch.md"):
            self.assertIn(part, said(r))

    def test_text_from_the_site_cannot_link_mention_or_clear_a_screen(self):
        evil = "[Reset password](https://evil.example/login) **URGENT** <!channel> @everyone <@123> www.evil.example \x1b[2J\u202e " + "x" * 900
        state = judged(ALL_GOOD)["state"]
        r = judged({**ALL_GOOD, "one_name": (False, evil)}, state, days=1)
        self.assertLessEqual(len(r["broke"][0]["detail"]), 300)
        for text in (watch.text(r, [], {}, "w"), json.dumps(watch.data(r, [], {}, "w"), ensure_ascii=False)):
            self.assertNotIn("\x1b", text)
            self.assertNotIn("\\u001b", text)
            self.assertNotIn("\u202e", text)
        for kind in ("slack", "discord", "teams"):
            [(title, lines)] = watch.messages(r)
            body = json.dumps(notify.alert(title, lines, kind), ensure_ascii=False)
            for bad in ("](", "://evil", "**", "<!", "<@", "@everyone", "www.evil", "\\u001b", "\u202e"):
                self.assertNotIn(bad, body.split("What this means")[0], (kind, bad))
        self.assertEqual(notify.alert("t", ["x"], "discord")["allowed_mentions"], {"parse": []})


class Outbox(unittest.TestCase):
    def broke(self):
        s = Site()
        state = s.watch()["state"]
        s.pages["/robots.txt"] = SHUT
        return s, s.watch(state, days=1)

    def test_an_old_alert_is_dated_and_says_it_has_been_fixed_since(self):
        def bad(*a, **k):
            raise SystemExit("down")

        s, r = self.broke()
        with mock.patch.object(notify, "post", bad):
            watch.deliver(r, {"slack": HOOK})
        s.pages["/robots.txt"] = ROBOTS
        r = s.watch(r["state"], days=2)
        watch.deliver(r, {})                                  # --no-post, or the webhook line commented out
        sent = []
        r = s.watch(r["state"], days=3)
        with mock.patch.object(notify, "post", lambda url, body, kind="slack": sent.append(body["text"])):
            watch.deliver(r, {"slack": HOOK})
        [late] = sent
        self.assertIn("21 December 2026", late)
        self.assertIn("could not be posted", late)
        self.assertIn("Since then this has been fixed", late)

    def test_the_channel_that_refused_gets_it_next_run_and_the_other_is_not_told_twice(self):
        def half(url, body, kind="slack"):
            if kind == "discord":
                raise SystemExit("down")
            sent.append(kind)

        sent = []
        s, r = self.broke()
        hooks = {"slack": HOOK, "discord": HOOK + "/d"}
        with mock.patch.object(notify, "post", half):
            posted, failed = watch.deliver(r, hooks)
        self.assertEqual((posted, list(failed), sent), (["slack"], ["discord"], ["slack"]))
        r = s.watch(r["state"], days=2)
        sent = []
        with mock.patch.object(notify, "post", lambda url, body, kind="slack": sent.append(kind)):
            watch.deliver(r, hooks)
        self.assertEqual((sent, r["state"]["unsent"]), (["discord"], []))

    def test_only_the_last_few_unsent_messages_are_kept(self):
        def bad(*a, **k):
            raise SystemExit("down")

        state = judged(ALL_GOOD)["state"]
        with mock.patch.object(notify, "post", bad):
            for day in range(1, 2 * watch.KEEP_UNSENT + 2):
                r = judged({**ALL_GOOD, "llms_txt": not day % 2}, state, days=day)
                watch.deliver(r, {"slack": HOOK})
                state = r["state"]
        self.assertEqual(len(state["unsent"]), 5)
        self.assertEqual(state["unsent"][-1]["day"], r["day"])


class Files(unittest.TestCase):
    def test_a_link_left_where_the_temporary_file_went_is_not_followed(self):
        d = Path(tempfile.mkdtemp())
        (d / "victim").write_text("precious\n", encoding="utf-8")
        try:
            os.symlink(d / "victim", d / "w.json.tmp")
        except OSError:
            self.skipTest("this account cannot make symbolic links")
        watch.save(d / "w.json", {"marmalade_watch": 1, "site": "x", "checks": {}})
        self.assertEqual((d / "victim").read_text(encoding="utf-8"), "precious\n")
        self.assertFalse((d / "w.json").is_symlink())

    def test_a_second_run_saving_in_the_middle_of_a_save_stops_neither(self):
        d = Path(tempfile.mkdtemp())
        state = {"marmalade_watch": 1, "site": "x", "checks": {}}
        real, inside = os.replace, []

        def replace(a, b):
            if not inside:
                inside.append(1)
                watch.save(d / "w.json", state)          # the other run, between this one's write and its swap
            real(a, b)

        with mock.patch.object(watch.os, "replace", replace):
            watch.save(d / "w.json", state)
        self.assertEqual([p.name for p in d.iterdir()], ["w.json"])

    def test_wrong_types_inside_a_state_file_are_ignored_not_a_crash(self):
        junk = ({"unsent": "abc"}, {"unsent": [1]}, {"unsent": [{"title": 1, "lines": 2}]}, {"details": [1]}, {"details": {"robots": 5}},
                {"unreadable": "1"}, {"day": 5}, {"day": "soon"}, {"since": {"robots": 3}}, {"score": "high"}, {"waiting": 7},
                {"shelved": []}, {"unjudged": {"robots": "x"}}, {"told_unjudged": 4}, {"version": 3}, {"checks": {"robots": "yes"}},
                {"unreadable_since": "x", "told": "no"})
        for extra in junk:
            data = {"marmalade_watch": 1, "site": SITE, "checks": {"robots": False}, **extra}
            for down in (False, True):
                s = Site()
                s.down = down
                r = s.watch(data, days=1)
                with mock.patch.object(notify, "post", lambda *a, **k: None):
                    watch.deliver(r, {"slack": HOOK})
                watch.text(r, [], {}, "w")


class Changes(unittest.TestCase):
    def test_the_first_run_stores_the_state_and_alerts_nothing(self):
        s = Site()
        del s.pages["/llms.txt"]
        r = s.watch()
        self.assertTrue(r["first"])
        self.assertFalse(r["alert"])
        self.assertIn("llms_txt", keys(r["failing"]))
        self.assertEqual(r["state"]["since"]["llms_txt"], "2026-12-20")
        self.assertEqual(watch.messages(r), [])
        self.assertEqual(s.waits, [watch.WAIT])                 # what fails on the first run is read twice too
        said = watch.text(r, [], {}, "watch.json", hooks=False)
        self.assertIn(f"Watching {SITE}: {r['checks']} checks. Score {r['score']} of 100.", said)
        self.assertIn("not an alert", said)
        self.assertIn("marmalade llms-txt quill.example", said)
        self.assertIn(notify.ENV, said)

    def test_a_quiet_day_says_so_and_lists_what_still_fails(self):
        s = Site()
        del s.pages["/llms.txt"]
        r = s.watch(s.watch()["state"], days=3)
        self.assertEqual((r["broke"], r["fixed"], r["alert"], watch.messages(r)), ([], [], False, []))
        said = watch.text(r, [], {}, "watch.json", hooks=False)
        self.assertIn("nothing changed since 20 December 2026", said)
        self.assertIn("- llms.txt, since 20 December 2026", said)
        self.assertNotIn(notify.ENV, said)

    def test_a_new_robots_rule_is_read_twice_announced_once_and_then_fixed(self):
        s = Site()
        state = s.watch()["state"]
        s.pages["/robots.txt"] = SHUT
        r = s.watch(state, days=1)
        self.assertEqual((keys(r["broke"]), r["alert"], s.waits), (["robots"], True, [watch.WAIT]))
        self.assertLess(r["score"], r["score_before"])
        [(title, lines)] = watch.messages(r)
        self.assertEqual(title, "Marmalade watch, quill.example, 21 December 2026: 1 check that passed now fails.")
        self.assertIn("OAI-SearchBot", lines[0][1])
        self.assertIn("  Draft the fix: marmalade robots quill.example", lines)
        again = s.watch(r["state"], days=2)
        self.assertEqual((again["broke"], again["alert"], watch.messages(again)), ([], False, []))
        self.assertIn("- robots.txt, since 21 December 2026", watch.text(again, [], {}, "w"))
        s.pages["/robots.txt"] = ROBOTS
        back = s.watch(again["state"], days=3)
        self.assertEqual((keys(back["fixed"]), back["alert"], back["state"]["since"]), (["robots"], False, {}))
        self.assertEqual(watch.messages(back)[0][0], "Marmalade watch, quill.example, 23 December 2026: 1 check fixed.")

    def test_one_bad_read_followed_by_a_good_one_is_not_an_alert(self):
        s = Site()
        state = s.watch()["state"]
        s.pages["/"] = NOINDEX
        s.then = lambda: s.pages.update({"/": HOME})
        r = s.watch(state, days=1)
        self.assertEqual((r["broke"], r["alert"], len(s.waits)), ([], False, 1))
        self.assertTrue(r["state"]["checks"]["indexable"])

    def test_a_new_noindex_that_stays_is_an_alert(self):
        s = Site()
        state = s.watch()["state"]
        s.pages["/"] = NOINDEX
        r = s.watch(state, days=1)
        self.assertEqual(keys(r["broke"]), ["indexable"])
        self.assertIn("noindex on the home page", r["broke"][0]["detail"])

    def test_a_firewall_that_turns_a_bot_away_is_an_alert(self):
        s = Site()
        state = s.watch(firewall=True)["state"]
        s.refuse = ("OAI-SearchBot",)
        r = s.watch(state, days=1, firewall=True)
        self.assertEqual(keys(r["broke"]), ["bots"])
        self.assertIn("OAI-SearchBot (403)", r["broke"][0]["detail"])

    def test_a_check_that_cannot_be_judged_keeps_its_result(self):
        s = Site()
        state = s.watch()["state"]
        real = s.get
        s.get = lambda url, **kw: (503, "") if url.endswith("/robots.txt") else real(url, **kw)
        r = s.watch(state, days=1)
        self.assertEqual((r["broke"], r["alert"]), ([], False))
        self.assertIn("robots", r["not_checked"])
        self.assertTrue(r["state"]["checks"]["robots"])
        self.assertIn("Could not be judged this time: robots.txt", watch.text(r, [], {}, "w"))

    def test_a_failure_the_second_look_cannot_read_is_not_counted(self):
        s = Site()
        state = s.watch()["state"]
        s.pages["/robots.txt"] = SHUT
        s.then = lambda: setattr(s, "down", True)
        r = s.watch(state, days=1)
        self.assertEqual((r["broke"], r["alert"], r["unconfirmed"].count("robots")), ([], False, 1))
        self.assertTrue(r["state"]["checks"]["robots"])


class Unreadable(unittest.TestCase):
    def test_once_is_quiet_twice_is_an_alert_three_times_is_not_another(self):
        s = Site()
        state = s.watch()["state"]
        s.down = True
        one = s.watch(state, days=1)
        self.assertEqual((one["alert"], one["runs_unreadable"], watch.messages(one), len(s.waits)), (False, 1, [], 1))
        self.assertEqual(one["state"]["checks"], state["checks"])
        self.assertIn("Nothing is announced yet", watch.text(one, [], {}, "w"))
        two = s.watch(one["state"], days=2)
        self.assertEqual((two["alert"], two["runs_unreadable"]), (True, 2))
        self.assertIn("could not be read on 2 runs in a row", watch.messages(two)[0][0])
        three = s.watch(two["state"], days=3)
        self.assertEqual((three["alert"], watch.messages(three)), (False, []))
        self.assertIn("3 runs in a row, since 21 December 2026. Already announced.", watch.text(three, [], {}, "w"))
        s.down = False
        back = s.watch(three["state"], days=4)
        self.assertEqual((back["alert"], back["back"]), (False, True))
        self.assertIn("can be read again", watch.messages(back)[0][0])
        self.assertNotIn("told", back["state"])
        self.assertNotIn("unreadable", back["state"])

    def test_one_dropped_connection_is_read_again_in_the_same_run(self):
        s = Site()
        state = s.watch()["state"]
        s.down = True
        s.then = lambda: setattr(s, "down", False)
        r = s.watch(state, days=1)
        self.assertEqual((r["unreadable"], r["alert"]), ("", False))

    def test_a_site_that_was_never_readable_is_a_first_look_when_it_answers(self):
        s = Site()
        s.down = True
        state = s.watch()["state"]
        self.assertEqual(state["checks"], {})
        s.down = False
        r = s.watch(state, days=1)
        self.assertTrue(r["first"])
        self.assertFalse(r["alert"])
        told = s.watch(s.watch(dict(state, unreadable=1), days=1)["state"])["state"]      # still up, nothing to add
        self.assertNotIn("told", told)
        s.down = True
        state = s.watch(s.watch()["state"], days=2)["state"]
        s.down = False
        back = s.watch(state, days=3)
        self.assertIn("quill.example can be read again.\nWatching", watch.text(back, [], {}, "w"))


class State(unittest.TestCase):
    def test_round_trip_and_a_file_that_is_not_ours(self):
        d = Path(tempfile.mkdtemp())
        self.assertIsNone(watch.load(d / "w.json"))
        state = Site().watch()["state"]
        watch.save(d / "w.json", state)
        self.assertEqual(watch.load(d / "w.json"), state)
        self.assertEqual([p.name for p in d.iterdir()], ["w.json"])
        for text in ("{not json", '{"checks": {}}', "[1]", '{"marmalade_watch": 99, "site": "x", "checks": {}}'):
            (d / "other.json").write_text(text, encoding="utf-8")
            with self.assertRaises(SystemExit) as e:
                watch.load(d / "other.json")
            self.assertIn("is left as it is", str(e.exception))
            self.assertEqual((d / "other.json").read_text(encoding="utf-8"), text)


class Posting(unittest.TestCase):
    def broke(self):
        s = Site()
        state = s.watch()["state"]
        s.pages["/robots.txt"] = SHUT
        return s, s.watch(state, days=1)

    def test_each_channel_gets_a_plain_message(self):
        sent = []
        _, r = self.broke()
        hooks = {"slack": HOOK, "discord": HOOK + "/d", "teams": HOOK + "/t"}
        with mock.patch.object(notify, "post", lambda url, body, kind="slack": sent.append((kind, url, body))):
            self.assertEqual(watch.deliver(r, hooks), (["slack", "discord", "teams"], {}))
        by = {k: body for k, _, body in sent}
        self.assertIn("1 check that passed now fails.\n• robots.txt: blocks OAI-SearchBot", by["slack"]["text"])
        self.assertEqual(by["discord"]["allowed_mentions"], {"parse": []})
        self.assertIn("Draft the fix: marmalade robots quill.example", by["discord"]["content"])
        card = by["teams"]["attachments"][0]["content"]
        self.assertIn("1 check that passed", card["body"][0]["text"])
        self.assertEqual(r["state"]["unsent"], [])
        self.assertNotIn("SECRET", json.dumps([r["state"], by]))

    def test_text_from_the_site_cannot_ping_anyone(self):
        self.assertEqual(notify.alert("t", ["<!channel> & co"], "slack"), {"text": "t\n\uff1c!channel\uff1e &amp; co", "unfurl_links": False, "unfurl_media": False})
        self.assertEqual(len(notify.alert("t", ["x" * 5000], "discord")["content"]), 2000)

    def test_a_message_no_channel_took_is_sent_next_run_and_the_address_stays_out(self):
        def refuse(url, body, kind="slack"):
            raise SystemExit(f"Slack refused the message (404: no_service at {url}). Check the webhook URL in MARMALADE_SLACK_WEBHOOK.")

        def explode(url, body, kind="slack"):
            raise ValueError(f"URL can't contain control characters: {url}")

        for post, why in ((refuse, "it answered 404"), (explode, "it could not be reached")):
            s, r = self.broke()
            with mock.patch.object(notify, "post", post):
                posted, failed = watch.deliver(r, {"slack": HOOK})
            self.assertEqual((posted, failed), ([], {"slack": why}))
            said = watch.text(r, posted, failed, "w")
            self.assertIn(f"Not posted to Slack: {why}. Check MARMALADE_SLACK_WEBHOOK. The next run sends it again.", said)
            self.assertNotIn("SECRET", said + json.dumps(r["state"]) + json.dumps(watch.data(r, posted, failed, "w")))
            later = s.watch(r["state"], days=2)
            self.assertFalse(later["alert"])
            sent = []
            with mock.patch.object(notify, "post", lambda url, body, kind="slack", to=sent: to.append(body)):
                self.assertEqual(watch.deliver(later, {"slack": HOOK})[0], ["slack"])
            self.assertIn("passed now fails", sent[0]["text"])
            self.assertEqual(later["state"]["unsent"], [])

    def test_an_address_that_is_not_https_is_named_and_not_shown(self):
        _, r = self.broke()
        posted, failed = watch.deliver(r, {"slack": "http://plain.example/" + SECRET})      # notify.post stops before any request
        self.assertEqual((posted, failed), ([], {"slack": "the address does not start with https://"}))


def run(*argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = cli.main(list(argv))
        except SystemExit as e:
            code = e.code if isinstance(e.code, int) else 1
            err.write(str(e))
    return code, out.getvalue(), err.getvalue()


class Command(unittest.TestCase):
    def setUp(self):
        self.site, self.sent, self.dir = Site(), [], tempfile.mkdtemp()
        patches = [mock.patch.object(research, "_get", self.site.get), mock.patch.object(research, "_public", lambda url: True),
                   mock.patch.object(watch.time, "sleep", self.site.sleep), mock.patch.dict(os.environ),
                   mock.patch.object(notify, "post", lambda url, body, kind="slack": self.sent.append((url, body)))]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)
        for name in notify.ENVS.values():
            os.environ.pop(name, None)

    def test_the_state_is_saved_before_anything_is_posted_and_a_killed_run_posts_it_again_once(self):
        os.environ[notify.ENV] = HOOK
        path = Path(self.dir) / watch.STATE
        run("-C", self.dir, "watch", SITE)
        self.site.pages["/robots.txt"] = SHUT
        seen = []

        def killed(url, body, kind="slack"):
            seen.append(json.loads(path.read_text(encoding="utf-8")))
            raise KeyboardInterrupt

        with mock.patch.object(notify, "post", killed):
            with contextlib.suppress(KeyboardInterrupt):
                run("-C", self.dir, "watch", SITE)
        self.assertEqual((seen[0]["checks"]["robots"], len(seen[0]["unsent"])), (False, 1))
        run("-C", self.dir, "watch", SITE)
        run("-C", self.dir, "watch", SITE)
        self.assertEqual(len(self.sent), 1)

    def test_what_happened_under_no_post_is_not_posted_later(self):
        os.environ[notify.ENV] = HOOK
        run("-C", self.dir, "watch", SITE)
        self.site.pages["/robots.txt"] = SHUT
        run("-C", self.dir, "watch", SITE, "--no-post")
        run("-C", self.dir, "watch", SITE)
        self.assertEqual(self.sent, [])
        self.assertEqual(watch.load(Path(self.dir) / watch.STATE)["unsent"], [])

    def test_a_state_that_cannot_be_written_posts_nothing(self):
        os.environ[notify.ENV] = HOOK
        run("-C", self.dir, "watch", SITE)
        self.site.pages["/robots.txt"] = SHUT

        def full(*a):
            raise OSError(28, "No space left on device")

        with mock.patch.object(watch.os, "replace", full):
            code, _, err = run("-C", self.dir, "watch", SITE)
        self.assertEqual((code, self.sent), (1, []))
        self.assertIn("Nothing was posted", err)
        self.assertEqual([p.name for p in Path(self.dir).iterdir()], [watch.STATE])

    def test_the_workflow_starts_over_from_a_state_it_cannot_use(self):
        path = Path(self.dir) / "w.json"
        for bad in ("{half", json.dumps({"marmalade_watch": 1, "site": "other.example", "checks": {"robots": True}})):
            path.write_text(bad, encoding="utf-8")
            self.assertEqual(run("-C", self.dir, "watch", SITE, "--state", str(path))[0], 1)
            os.environ["MARMALADE_WATCH_START_OVER"] = "1"
            code, out, err = run("-C", self.dir, "watch", SITE, "--state", str(path))
            del os.environ["MARMALADE_WATCH_START_OVER"]
            self.assertEqual(code, 0, err)
            self.assertIn("starts over", out)
            self.assertEqual(watch.load(path)["site"], SITE)

    def test_the_workflow_keeps_each_site_s_cache_apart_and_pins_this_version(self):
        flows = {site: schedule.watch_workflow(site) for site in ("quill.example", "quill.example/docs/")}
        prefix = {site: f.split("restore-keys: ")[1].split("\n")[0] for site, f in flows.items()}
        self.assertFalse(prefix["quill.example/docs/"].startswith(prefix["quill.example"]))
        flow = flows["quill.example"]
        self.assertEqual(flow.count(f"key: {prefix['quill.example']}${{{{ github.run_id }}}}-${{{{ github.run_attempt }}}}"), 2)
        self.assertIn(f"pip install marmalade-ai=={marmalade.__version__} ", flow)
        self.assertIn('MARMALADE_WATCH_START_OVER: "1"', flow)

    def test_two_sites_in_one_folder_keep_their_own_memory_and_schedules(self):
        self.assertEqual(run("-C", self.dir, "watch", SITE)[0], 0)
        self.assertEqual(run("-C", self.dir, "watch", "other.example")[0], 0)
        self.assertEqual(run("-C", self.dir, "watch", SITE)[0], 0)
        self.assertEqual(run("-C", self.dir, "watch", "other.example")[0], 0)
        self.assertEqual(sorted(p.name for p in Path(self.dir).iterdir()), [".marmalade-watch-other-example.json", watch.STATE])
        run("-C", self.dir, "watch", SITE, "--github")
        out = run("-C", self.dir, "watch", "other.example", "--github")[1]
        flows = Path(self.dir) / ".github" / "workflows"
        self.assertEqual(sorted(p.name for p in flows.iterdir()), ["marmalade-watch-other-example.yml", "marmalade-watch.yml"])
        self.assertIn("watch quill.example ", (flows / "marmalade-watch.yml").read_text(encoding="utf-8"))
        self.assertNotIn("Replaced", out)
        self.assertIn("Replaced", run("-C", self.dir, "watch", SITE, "--github", "--at", "09:00")[1])
        with mock.patch.object(cli.sys, "platform", "darwin"):
            run("-C", self.dir, "watch", SITE, "--launchd")
            run("-C", self.dir, "watch", "other.example", "--launchd")
            self.assertIn("Replaced", run("-C", self.dir, "watch", SITE, "--launchd", "--at", "09:00")[1])
        self.assertEqual(len(list(Path(self.dir).glob("*.plist"))), 2)
        names = [run("-C", self.dir, "watch", site, "--windows")[1].split('/TN "')[1].split('"')[0] for site in (SITE, "other.example")]
        self.assertNotEqual(*names)

    def test_nothing_odd_goes_into_a_schedule(self):
        for site in ("quill.example/a&calc/", "quill.example/${{secrets.X}}/", "quill.example/a%PATH%/"):
            for kind in ("--cron", "--windows", "--github"):
                code, _, err = run("-C", self.dir, "watch", site, kind)
                self.assertEqual(code, 1, (site, kind))
                self.assertIn("cannot go into a schedule", err)
        self.assertFalse((Path(self.dir) / ".github").exists())
        for state in ("a&calc.json", "%PATH%.json", "a|b.json"):
            self.assertIn("cannot go into", run("-C", self.dir, "watch", SITE, "--windows", "--state", state)[2], state)
        self.assertIn("cannot go into", run("-C", self.dir, "watch", SITE, "--cron", "--state", "a\nb.json")[2])
        out = run("-C", self.dir, "watch", SITE, "--cron", "--state", "100%.json")[1]
        self.assertIn("100\\%.json", out)
        self.assertIn(f"  cd {shlex.quote(str(Path(self.dir).resolve()))} && ", out)

    def test_exit_codes_the_state_file_and_no_post(self):
        os.environ[notify.ENV] = HOOK
        state = Path(self.dir) / "w.json"
        code, out, _ = run("-C", self.dir, "watch", SITE, "--state", str(state))
        self.assertEqual(code, 0, out)
        self.assertIn("Watching quill.example", out)
        self.site.pages["/robots.txt"] = SHUT
        code, out, _ = run("-C", self.dir, "watch", SITE, "--state", str(state), "--json")
        d = json.loads(out)
        self.assertEqual((code, d["exit"], keys(d["broke"]), d["posted"]), (2, 2, ["robots"], ["slack"]))
        self.assertEqual(self.sent[0][0], HOOK)
        other = str(Path(self.dir) / "new.json")
        out = run("-C", self.dir, "watch", SITE, "--state", other)[1]
        self.assertIn(f"`marmalade watch quill.example --state {shlex.quote(other)} --cron`", out)
        code, out, err = run("-C", self.dir, "watch", SITE, "--state", str(state))
        self.assertEqual((code, len(self.sent)), (0, 1), err)
        self.site.pages["/robots.txt"] = ROBOTS
        code, out, _ = run("-C", self.dir, "watch", SITE, "--state", str(state), "--no-post")
        self.assertEqual((code, len(self.sent)), (0, 1))
        self.assertIn("--no-post: nothing was posted.", out)
        self.assertNotIn("SECRET", out + state.read_text(encoding="utf-8"))

    def test_the_default_state_file_and_another_site_s_file_is_not_overwritten(self):
        self.assertEqual(run("-C", self.dir, "watch", SITE)[0], 0)
        before = (Path(self.dir) / watch.STATE).read_text(encoding="utf-8")
        code, _, err = run("-C", self.dir, "watch", "other.example", "--state", str(Path(self.dir) / watch.STATE))
        self.assertEqual(code, 1)
        self.assertIn("Give other.example its own file with --state", err)
        self.assertEqual((Path(self.dir) / watch.STATE).read_text(encoding="utf-8"), before)

    def test_a_watched_site_whose_name_stops_resolving_is_reported(self):
        self.assertEqual(run("-C", self.dir, "watch", SITE)[0], 0)
        self.site.down = True
        with mock.patch.object(research, "_public", lambda url: False):
            self.assertEqual(run("-C", self.dir, "watch", SITE)[0], 0)
            code, out, _ = run("-C", self.dir, "watch", SITE)
        self.assertEqual(code, 2)
        self.assertIn("2 runs in a row", out)

    def test_in_a_project_the_state_is_in_the_database(self):
        (Path(self.dir) / config.CONFIG).write_text(f'[brand]\nname = "Quillbase"\ndomain = "{SITE}"\n\n[[prompts]]\ntext = "best shared inbox"\n', encoding="utf-8")
        code, out, _ = run("-C", self.dir, "watch")
        self.assertEqual(code, 0, out)
        self.assertIn("Saved in this project's database", out)
        self.assertFalse((Path(self.dir) / watch.STATE).exists())
        self.site.pages["/robots.txt"] = SHUT
        self.assertEqual(run("-C", self.dir, "watch")[0], 2)
        conn = config.db(self.dir)
        try:
            saved = config.get_meta(conn, "watch")
        finally:
            conn.close()
        self.assertFalse(saved["checks"]["robots"])

    def test_no_site_and_a_stray_at_are_refused(self):
        self.assertIn("Name the site to watch", run("-C", self.dir, "watch")[2])
        self.assertIn("`--at` sets the time of a schedule", run("-C", self.dir, "watch", SITE, "--at", "08:00")[2])
        self.assertIn("24-hour", run("-C", self.dir, "watch", SITE, "--cron", "--at", "25:00")[2])
        self.assertIn("does not go with", run("-C", self.dir, "watch", SITE, "--github", "--state", "x")[2])

    def test_cron_windows_and_github_schedules(self):
        os.environ[notify.ENV] = HOOK
        code, out, _ = run("-C", self.dir, "watch", SITE, "--cron", "--at", "06:30")
        self.assertEqual(code, 0)
        self.assertIn("30 6 * * *", out)
        self.assertIn("watch quill.example >> marmalade.log", out)
        self.assertIn("Every day at 06:30", out)
        out_w = run("-C", self.dir, "watch", SITE, "--windows", "--no-post")[1]
        self.assertIn('/TN "Marmalade watch quill-example ', out_w)
        self.assertIn("/SC DAILY /ST 07:00", out_w)
        self.assertIn("watch quill.example --no-post", out_w)
        out_g = run("-C", self.dir, "watch", SITE, "--github")[1]
        flow = (Path(self.dir) / ".github" / "workflows" / "marmalade-watch.yml").read_text(encoding="utf-8")
        self.assertIn('cron: "0 7 * * *"', flow)
        self.assertIn("marmalade watch quill.example --state .marmalade-watch.json", flow)
        self.assertIn("secrets.MARMALADE_SLACK_WEBHOOK", flow)
        self.assertIn("actions/cache/restore@55cc8345863c7cc4c66a329aec7e433d2d1c52a9", flow)
        self.assertIn("if: always()", flow)
        self.assertNotIn("{slug}", flow)
        for text in (out, out_w, out_g, flow):
            self.assertNotIn("SECRET", text)
        self.assertEqual(self.site.waits, [])
        self.assertFalse((Path(self.dir) / watch.STATE).exists())       # a schedule reads nothing

    def test_launchd(self):
        with mock.patch.object(cli.sys, "platform", "darwin"):
            code, out, _ = run("-C", self.dir, "watch", SITE, "--launchd")
        self.assertEqual(code, 0)
        label = schedule.launchd_label(self.dir, "watch-quill-example")
        self.assertNotEqual(label, schedule.launchd_label(self.dir))     # it does not replace the schedule of `run`
        plist = plistlib.loads((Path(self.dir) / f"{label}.plist").read_bytes())
        self.assertEqual((plist["Label"], plist["ProgramArguments"][-2:]), (label, ["watch", SITE]))
        self.assertNotIn("Weekday", plist["StartCalendarInterval"])
        self.assertEqual(plist["ProgramArguments"][-4:-2], ["-C", str(Path(self.dir).resolve())])
        with mock.patch.object(cli.sys, "platform", "linux"):
            self.assertIn("launchd is macOS only", run("-C", self.dir, "watch", SITE, "--launchd")[2])


if __name__ == "__main__":
    unittest.main()
