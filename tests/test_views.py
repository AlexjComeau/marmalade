"""The views a chat app draws (MCP Apps): nothing changes for a client that does not draw them, the page and the replies
keep the shapes of the spec (2026-01-26), and what strangers wrote stays text. No network. The page's script is not run
here: tests/apps_host.html is where a person watches it."""
try:
    import tidy  # noqa: F401
except ImportError:
    from tests import tidy  # noqa: F401
import json
import re
import shutil
import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path
from unittest import mock

try:
    import test_agent_fit as fit
except ImportError:
    from tests import test_agent_fit as fit

from marmalade import config, demo, mcp, research, views
from marmalade.agency import demo as agency_demo
from marmalade.i18n import Lang

MIME = "text/html;profile=mcp-app"
DRAWS = {"extensions": {"io.modelcontextprotocol/ui": {"mimeTypes": [MIME]}}}
THREE = {"run_site_check": "site-check", "get_report": "report", "read_actions": "plan"}
EVIL = ['<img src=x onerror=alert(1)>', '</script><script>alert(2)</script>', '"><svg onload=alert(3)>', "javascript:alert(4)"]
BAD = " ".join(EVIL)
# Every method of the lifecycle, as the spec writes it. Kept here by hand, so a slip in views.MESSAGES shows.
SPEC = {"ui/initialize", "ui/notifications/initialized", "ui/notifications/tool-input", "ui/notifications/tool-result",
        "ui/notifications/tool-cancelled", "ui/notifications/host-context-changed", "ui/resource-teardown", "ping",
        "ui/notifications/size-changed", "tools/call", "ui/open-link", "ui/update-model-context"}


def rpc(root, method, /, **params):
    return mcp.handle({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}, str(root))


def reply(root, tool, /, **args):
    return rpc(root, "tools/call", name=tool, arguments=args)["result"]


class Tags(HTMLParser):
    """Every tag with its attributes, as a browser would split them."""

    def __init__(self, text):
        super().__init__()
        self.found = []
        self.feed(text)
        self.close()

    def handle_starttag(self, tag, attrs):
        self.found.append((tag, dict(attrs)))


def size(value):
    return len(json.dumps(value, ensure_ascii=False, separators=(",", ":")))


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = Path(tempfile.mkdtemp()).resolve()
        demo.build(cls.base / "demo")[1].close()

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.base, ignore_errors=True)

    def setUp(self):
        self.addCleanup(views.hello, {})                # one process serves one client: the next test starts with none
        self.work = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, self.work, True)

    def project(self, source="demo"):
        """A fresh copy of a project, always at the same place, so two replies can be compared whole."""
        root = self.work / "p"
        shutil.rmtree(root, ignore_errors=True)
        shutil.copytree(self.base / source, root)
        return root

    def client(self, root, draws=True):
        return rpc(root, "initialize", protocolVersion="2025-11-25", capabilities=DRAWS if draws else {})["result"]

    def sound(self, fragment):
        """A fragment holds no script, no handler, no javascript: address and no tag a string could have brought."""
        self.assertLess(len(fragment), 60_000)
        self.assertNotIn("<script", fragment.lower())
        for tag, attrs in Tags(fragment).found:
            self.assertNotIn(tag, ("script", "img", "iframe", "object", "embed", "form", "style", "link", "meta", "base"))
            for name, value in attrs.items():
                self.assertFalse(name.startswith("on"), f"{tag} {name}")
                self.assertFalse((value or "").strip().lower().startswith(("javascript:", "data:", "vbscript:")), f"{tag} {name}={value}")

    def fragment(self, result, kind):
        made = result["_meta"]["marmalade/view"]
        self.assertEqual(made["kind"], kind)
        self.sound(made["html"])
        return made["html"]


class Unchanged(Base):
    def test_without_the_extension_nothing_changes_and_with_it_content_does_not(self):
        fit.stand_in_web(self)
        seen = {}
        for draws in (False, True):
            said = self.client(self.project(), draws)
            seen[draws] = {"initialize": said}
            for tool in mcp.TOOLS:
                root = self.project()
                with mock.patch("secrets.token_hex", lambda n: "0" * 16):
                    seen[draws][tool] = rpc(root, "tools/call", name=tool, arguments=fit.every_args().get(tool, {}))
            for method in ("tools/list", "resources/list", "prompts/list", "resources/templates/list"):
                seen[draws][method] = rpc(self.project(), method)["result"]
        self.assertEqual(seen[True]["initialize"], seen[False]["initialize"])
        for tool in mcp.TOOLS:
            plain, drawn = seen[False][tool], seen[True][tool]
            self.assertNotIn("structuredContent", plain.get("result", {}), tool)
            self.assertNotIn("_meta", plain.get("result", {}), tool)
            if tool in THREE:
                self.assertFalse(drawn["result"]["isError"], tool)
                self.assertEqual(set(drawn["result"]) - set(plain["result"]), {"structuredContent", "_meta"}, tool)
                drawn = {**drawn, "result": {k: drawn["result"][k] for k in plain["result"]}}
            self.assertEqual(json.dumps(drawn), json.dumps(plain), tool)
        for method in ("prompts/list", "resources/templates/list"):
            self.assertEqual(seen[True][method], seen[False][method])
        self.assertEqual(seen[False]["resources/list"], {"resources": mcp.resources(self.project())})
        self.assertNotIn("_meta", json.dumps(seen[False]["tools/list"]))

    def test_only_a_client_that_names_our_type_counts(self):
        root = self.project()
        for caps in (None, "x", {}, {"extensions": []}, {"extensions": {"io.modelcontextprotocol/ui": True}},
                     {"extensions": {"io.modelcontextprotocol/ui": {"mimeTypes": ["text/html"]}}},
                     {"extensions": {"io.modelcontextprotocol/ui": {"mimeTypes": MIME}}}, {"experimental": DRAWS["extensions"]}):
            self.client(root)
            rpc(root, "initialize", capabilities=caps)
            self.assertNotIn("_meta", reply(root, "read_actions"), caps)


class Shapes(Base):
    def test_the_three_tools_point_at_the_page_only_for_a_client_that_draws(self):
        for root in (self.project(), self.work / "agency"):
            if root.name == "agency":
                root.mkdir()
                (root / "agency.toml").write_text('[agency]\nname = "Made Up"\n', encoding="utf-8")
            self.client(root)
            pointing = {t["name"]: t["_meta"] for t in rpc(root, "tools/list")["result"]["tools"] if "_meta" in t}
            self.assertEqual(pointing, {name: {"ui": {"resourceUri": "ui://marmalade/view"}} for name in THREE})
            self.client(root, False)
            self.assertFalse([t for t in rpc(root, "tools/list")["result"]["tools"] if "_meta" in t])

    def test_the_page_is_listed_for_a_client_that_draws_and_read_by_any(self):
        root = self.project()
        for draws in (False, True):
            self.client(root, draws)
            listed = [r for r in rpc(root, "resources/list")["result"]["resources"] if r["uri"].startswith("ui://")]
            self.assertEqual([(r["uri"], r["mimeType"]) for r in listed], [("ui://marmalade/view", MIME)] if draws else [])
            self.assertEqual(rpc(root, "resources/read", uri="ui://marmalade/view")["result"],
                             {"contents": [{"uri": "ui://marmalade/view", "mimeType": MIME, "text": views.TEMPLATE, "_meta": {"ui": {"prefersBorder": True}}}]})
        self.assertIn("error", rpc(root, "resources/read", uri="ui://marmalade/other"))
        self.assertIn("result", rpc(self.work, "resources/read", uri="ui://marmalade/view"))          # a folder with no project

    def test_the_page_is_one_small_document_that_loads_nothing(self):
        page = views.TEMPLATE
        self.assertTrue(page.startswith("<!DOCTYPE html>\n<html "))
        self.assertLess(len(page), 40_000)
        self.assertEqual((page.count("<html"), page.count("<script"), page.count("<style")), (1, 1, 1))
        for tag, attrs in Tags(page).found:
            for name in ("src", "href", "action", "data"):
                self.assertNotRegex(attrs.get(name) or "", r"(?i)^\s*(https?:)?//", f"{tag} {name}")
            self.assertNotEqual(tag, "link")
        self.assertNotRegex(page, r"(?i)url\(\s*['\"]?\s*(https?:)?//|@import|\bfetch\(|XMLHttpRequest|WebSocket|window\.open|\beval\(")
        for token in ("--page:#fafafa", "--accent:#e26f00"):
            self.assertIn(token, page)
        self.assertIn(':root[data-theme="dark"]{color-scheme:dark;', page)
        self.assertIn("@media (prefers-color-scheme:dark){:root:not([data-theme]){color-scheme:dark;", page)
        self.assertIn("--page:#09090b", page.split(':root[data-theme="dark"]')[1][:700])

    def test_the_page_names_every_message_of_the_lifecycle_as_the_spec_does(self):
        self.assertEqual(set(views.MESSAGES.values()), SPEC)
        script = re.search(r"<script>(.*)</script>", views.TEMPLATE, re.S).group(1)
        table = json.loads(re.search(r"var M=(\{.*?\}),META=", script).group(1))
        self.assertEqual(table, views.MESSAGES)
        self.assertEqual(set(re.findall(r"\bM\.(\w+)", script)), set(views.MESSAGES))
        self.assertIn('protocolVersion:"2026-01-26"', script)
        self.assertIn("appCapabilities:", script)
        self.assertIn("ev.source!==window.parent", script)


class Views(Base):
    def test_each_tool_sends_the_same_data_twice_and_a_fragment(self):
        fit.stand_in_web(self)
        for tool, kind in THREE.items():
            root = self.project()
            self.client(root)
            result = reply(root, tool)
            self.assertFalse(result["isError"], tool)
            self.assertEqual(result["structuredContent"], fit.body(result), tool)
            self.assertLess(size(result), mcp.REPLY_MOST, tool)
            self.assertTrue(self.fragment(result, kind).startswith("<section>"))

    def test_the_views_say_what_their_data_says(self):
        fit.stand_in_web(self)
        root = self.project()
        self.client(root)
        check = reply(root, "run_site_check")
        made = self.fragment(check, "site-check")
        self.assertIn(f'<p class="score">{check["structuredContent"]["readiness"]["score"]} <small>of 100', made)
        for said in ("startup sites scored in", "Fix these first", "Can AI bots get in?"):
            self.assertIn(said, made)
        report = reply(root, "get_report")
        card, made = report["structuredContent"], self.fragment(report, "report")
        for said in (card["headline"].replace("'", "&#x27;"), "plus or minus", "Leaderboard", "Since the last scan", "Do these first",
                     "<details><summary>How to read this.</summary>", card["report"]):
            self.assertIn(said, made)
        plan = reply(root, "read_actions")
        rows, made = plan["structuredContent"], self.fragment(plan, "plan")
        self.assertEqual(made.count('class="card act"'), 5)
        self.assertIn(f"And {rows['total'] - 5} more.", made)
        later = self.fragment(reply(root, "read_actions", offset=5), "plan")
        self.assertIn('<span class="act-n">6</span>', later)

    def test_the_plans_buttons_are_the_workbenchs_and_a_new_page_needs_its_address(self):
        root = self.project()
        self.client(root)
        made = self.fragment(reply(root, "read_actions", kind="write"), "plan")
        self.assertEqual(made.count('data-needs="tools"'), 5)
        self.assertEqual(made.count("<input type=\"url\" data-url "), 5)
        self.assertNotIn("<input", self.fragment(reply(root, "read_actions", kind="setup"), "plan"))
        first = reply(root, "read_actions")["structuredContent"]["actions"][0]["id"]
        self.assertFalse(reply(root, "set_action_status", id=first, status="doing")["isError"])
        card = self.fragment(reply(root, "read_actions"), "plan").split(f'data-action="{first}"')[1].split("</li><li class=\"card")[0]
        self.assertEqual(re.findall(r'data-status="(\w+)"', card), ["open", "skipped", "shipped"])
        self.assertFalse(reply(root, "set_action_status", id=first, status="shipped")["isError"])
        shipped = self.fragment(reply(root, "read_actions", status="shipped"), "plan")
        self.assertNotIn("data-status", shipped)
        self.assertIn("Shipped ", shipped)

    def test_the_report_and_plan_speak_the_projects_language(self):
        root = self.project()
        toml = root / config.CONFIG
        toml.write_text(toml.read_text(encoding="utf-8") + '\n[report]\nlanguage = "de"\n', encoding="utf-8")
        self.client(root)
        L = Lang("de")
        self.assertNotEqual(L("Leaderboard"), "Leaderboard")
        self.assertIn(L("Leaderboard"), self.fragment(reply(root, "get_report"), "report"))
        made = self.fragment(reply(root, "read_actions", kind="write"), "plan")
        self.assertIn(L("Set status"), made)
        self.assertIn(f'data-need="{L("Paste the address of the live page first.")}"', made)

    def test_an_agency_names_the_client(self):
        root = self.work / "agency"
        agency_demo.build(root)
        self.client(root)
        client = fit.body(reply(root, "list_clients"))["clients"][0]["name"]
        for tool in ("get_report", "read_actions"):
            self.fragment(reply(root, tool, client=client), THREE[tool])

    def test_a_view_that_fails_or_does_not_fit_leaves_the_tool_working(self):
        root = self.project()
        self.client(root)
        plain = reply(root, "read_actions")
        with mock.patch.object(views, "plan", side_effect=KeyError("made up")):
            broken = reply(root, "read_actions")
        self.assertEqual((broken["isError"], "_meta" in broken, broken["structuredContent"]), (False, False, plain["structuredContent"]))
        bare = {"content": plain["content"], "isError": False}
        both = size({**bare, "structuredContent": plain["structuredContent"]})
        self.assertEqual(set(views.attach(bare, "read_actions", {}, str(root), both)), {"content", "isError", "structuredContent"})
        self.assertEqual(views.attach(bare, "read_actions", {}, str(root), both - 1), bare)
        failed = reply(root, "read_actions", status="no such status")
        self.assertEqual((failed["isError"], sorted(failed)), (True, ["content", "isError"]))
        note = {"content": [{"type": "text", "text": '{"done":true,"how_to_get_less":"x"}'}], "isError": False}
        for tool in THREE:                                  # a site check of a note would draw "could not be checked"
            self.assertNotIn("_meta", views.attach(note, tool, {}, str(root), mcp.REPLY_MOST), tool)


class Hostile(Base):
    def escaped(self, fragment, *whole):
        self.sound(fragment)
        for text in whole or ("&lt;img src=x onerror=alert(1)&gt;",):
            self.assertIn(text, fragment)
        for raw in EVIL[:3]:
            self.assertNotIn(raw, fragment)

    def test_a_brand_and_an_action_title_stay_text(self):
        root = self.project()
        toml = root / config.CONFIG
        toml.write_text(toml.read_text(encoding="utf-8").replace('name = "Lumen"\n', f"name = {json.dumps(EVIL[0] + ' Lumen')}\n", 1), encoding="utf-8")
        conn = config.db(root)
        conn.execute("update actions set title = ? || title, why = ? || why", (BAD + " ", BAD + " "))
        conn.commit()
        conn.close()
        self.client(root)
        for tool in ("get_report", "read_actions"):
            self.escaped(self.fragment(reply(root, tool), THREE[tool]))

    def test_an_address_that_is_a_script_is_never_a_link(self):
        root = self.project()
        conn = config.db(root)
        conn.execute("update actions set status = 'shipped', baseline = ?", (json.dumps({"day": "2020-01-02", "url": "javascript:alert(4)"}),))
        conn.commit()
        conn.close()
        self.client(root)
        made = self.fragment(reply(root, "read_actions", status="shipped"), "plan")
        self.assertIn("javascript:alert(4)", made)
        self.assertNotIn("<a ", made)

    def test_a_page_title_a_check_detail_and_a_site_stay_text(self):
        data = {"robots": {"ok": False, "detail": BAD}, "renders": {"ok": None, "detail": "could not check: " + BAD}, "saved": False, "saved_note": BAD,
                "llms_txt": {"ok": False, "detail": BAD},
                "readiness": {"score": 30, "capped_by": "robots", "fix": {"llms_txt": "marmalade llms-txt " + BAD}, "kit": BAD},
                "dead_pages": [{"url": BAD}],
                "pages_read": {"read": 1, "listed": 1, "with_a_problem": 1, "stopped": BAD, "pages": [{"url": BAD, "findings": {"noindex": BAD}}]}}
        self.escaped(views.site_check(data, BAD))
        self.escaped(views.site_check({"robots": {"ok": None, "detail": BAD}}, "lumen.example"))

    def test_a_hostile_page_title_from_a_real_check(self):
        fit.stand_in_web(self)
        page = (f"<html><head><title>{EVIL[0]} Lumen</title><meta property='og:site_name' content='Lumen Other'></head>"
                f"<body><h1>Home</h1><p>{'home page words ' * 60}</p></body></html>")
        get = lambda url, *a, **k: (200, page) if url.rstrip("/") == "https://lumen.example" else (404, "")
        for name, new in (("_get", get), ("_get_page", lambda url, **k: (*get(url), {})), ("audit_site", lambda d, **k: fit.REAL_AUDIT(d, get=get))):
            patched = mock.patch.object(research, name, new)
            patched.start()
            self.addCleanup(patched.stop)
        self.client(self.work)
        result = reply(self.work, "run_site_check", site="lumen.example")
        self.assertIn(EVIL[0], result["structuredContent"]["one_name"]["detail"])         # it did reach the check
        self.escaped(self.fragment(result, "site-check"))


class Sizes(Base):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        for name, sizes in (("big", {}), ("long", {"questions": 30, "actions": 100, "stretch": 8})):
            (cls.base / name).mkdir()
            fit.big_project(cls.base / name, **sizes)

    def test_on_a_big_project_each_view_is_short_and_the_reply_is_under_the_limits(self):
        for source in ("big", "long"):
            for tool in ("get_report", "read_actions"):
                self.client(self.project(source))
                result = reply(self.project(source), tool)
                made = self.fragment(result, THREE[tool])
                self.assertLess(len(made), 20_000, (source, tool, len(made)))
                self.assertLess(size(result), mcp.REPLY_MOST, (source, tool))
                self.assertLess(fit.chars(result), fit.BUDGET, (source, tool))

    def test_a_site_check_with_long_strings_everywhere(self):
        fit.stand_in_web(self, hostile=400)
        self.client(self.work)
        result = reply(self.work, "run_site_check", site="lumen.example", all_pages=True)
        self.fragment(result, "site-check")
        self.assertLess(size(result), mcp.REPLY_MOST)
        data = {k: {"ok": False, "detail": '"<&' * 20_000} for k in research.TECH}
        data["readiness"] = {"score": 1, "capped_by": None, "fix": {k: "x" * 900 for k in data}}
        made = views.site_check(data, "lumen.example")
        self.sound(made)
        self.assertIn("Fix these first", made)

    def test_a_view_still_too_long_is_one_line(self):
        with mock.patch.object(views, "MOST", 100):
            made = views.site_check({"robots": {"ok": True, "detail": "x"}}, "lumen.example")
        self.assertEqual(made, "<section><p>The full result is in the conversation.</p></section>")

    def test_cut_rows_are_counted_in_words(self):
        root = self.project("big")
        conn = config.db(root)
        from marmalade import metrics
        cfg = config.load(root)
        m = metrics.compute(conn, cfg, 30)
        conn.close()
        m["board"] = [{**m["board"][0], "brand": f"Made up {i}", "own": i == 40, "visibility": (50 - i) / 100} for i in range(50)]
        m["alerts"] = [f"made up alert {i}" for i in range(9)]
        made = views.report_card({"next": [], "report": "/made/up.html"}, m, Lang("en"))
        self.sound(made)
        for said in ("43 others", "6 others", "Made up 40", '<span class="you">you</span>'):
            self.assertIn(said, made)
        self.assertNotIn("Made up 6<", made)
        self.assertIn("made up alert 2", made)
        self.assertNotIn("made up alert 3", made)


if __name__ == "__main__":
    unittest.main()
