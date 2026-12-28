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

from marmalade import cli, config, notify, research, schedule, watch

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

    def get(self, url, timeout=20, local=False, ua=None, limit=None, into=None):
        if self.down:
            return 0, ""
        if ua and any(bot in ua for bot in self.refuse):
            return 403, ""
        path = url.split(".example", 1)[1] or "/"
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
        self.assertEqual(s.waits, [])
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
        self.assertEqual(title, "Marmalade watch, quill.example: 1 check that passed now fails.")
        self.assertIn("OAI-SearchBot", lines[0])
        self.assertIn("  Draft the fix: marmalade robots quill.example", lines)
        again = s.watch(r["state"], days=2)
        self.assertEqual((again["broke"], again["alert"], watch.messages(again)), ([], False, []))
        self.assertIn("- robots.txt, since 21 December 2026", watch.text(again, [], {}, "w"))
        s.pages["/robots.txt"] = ROBOTS
        back = s.watch(again["state"], days=3)
        self.assertEqual((keys(back["fixed"]), back["alert"], back["state"]["since"]), (["robots"], False, {}))
        self.assertEqual(watch.messages(back)[0][0], "Marmalade watch, quill.example: 1 check fixed.")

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
        self.assertEqual(notify.alert("t", ["<!channel> & co"], "slack"), {"text": "t\n&lt;!channel&gt; &amp; co"})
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
        code, _, err = run("-C", self.dir, "watch", "other.example")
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
        self.assertIn('/TN "Marmalade watch ', out_w)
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
        label = schedule.launchd_label(self.dir, "watch")
        self.assertNotEqual(label, schedule.launchd_label(self.dir))     # it does not replace the schedule of `run`
        plist = plistlib.loads((Path(self.dir) / f"{label}.plist").read_bytes())
        self.assertEqual((plist["Label"], plist["ProgramArguments"][-2:]), (label, ["watch", SITE]))
        self.assertNotIn("Weekday", plist["StartCalendarInterval"])
        with mock.patch.object(cli.sys, "platform", "linux"):
            self.assertIn("launchd is macOS only", run("-C", self.dir, "watch", SITE, "--launchd")[2])


if __name__ == "__main__":
    unittest.main()
