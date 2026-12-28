"""The views a chat app draws (MCP Apps): nothing changes for a client that does not draw them, the page and the replies
keep the shapes of the spec (2026-01-26), and what strangers wrote stays text. No network. The page's script is not run
here: tests/apps_host.html is where a person watches it."""
try:
    import tidy  # noqa: F401
except ImportError:
    from tests import tidy  # noqa: F401
import hashlib
import io
import json
import re
import shutil
import subprocess
import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path
from unittest import mock

try:
    import test_agent_fit as fit
except ImportError:
    from tests import test_agent_fit as fit

try:
    import test_tool_list
except ImportError:
    from tests import test_tool_list

from marmalade import config, demo, mcp, metrics, research, views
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


def calls(fragment):
    """Each card of a plan fragment -> (the arguments that put it back, the arguments of each of its buttons)."""
    cards = []
    for _, attrs in Tags(fragment).found:
        if "data-undo" in attrs:
            cards.append((json.loads(attrs["data-undo"]), []))
        if "data-call" in attrs:
            cards[-1][1].append(json.loads(attrs["data-call"]))
    return cards


def files(folder):
    """Every file under `folder` with what is in it, but for SQLite's side files, which a reader makes too."""
    return {p.relative_to(folder).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(folder.rglob("*")) if p.is_file() and not p.name.endswith(("-wal", "-shm"))}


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
        self.assertNotIn("args={id:", script)                   # the page builds no call: it parses the one on the button
        self.assertIn('JSON.parse(button.getAttribute("data-call"))', script)
        self.assertIn("ev.source!==window.parent", script)


    @unittest.skipUnless(shutil.which("node"), "no node here to parse the page's script")
    def test_the_pages_script_parses(self):
        with tempfile.TemporaryDirectory() as folder:
            script = Path(folder) / "page.js"
            script.write_text(re.search(r"<script>(.*)</script>", views.TEMPLATE, re.S).group(1), encoding="utf-8")
            checked = subprocess.run(["node", "--check", str(script)], capture_output=True, text=True, timeout=60)
        self.assertEqual(checked.returncode, 0, checked.stderr)

    def test_a_refused_initialize_leaves_no_client_behind(self):
        root = self.project()
        for params in (["x"], "x", 7, []):
            self.client(root)
            mcp.handle({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": params}, str(root))
            self.assertNotIn("_meta", reply(root, "read_actions"), params)


class Order(unittest.TestCase):
    def test_a_views_test_leaves_nothing_on_for_the_snapshot_that_follows(self):
        self.addCleanup(views.hello, {})
        suite = unittest.TestSuite([Views("test_each_tool_sends_the_same_data_twice_and_a_fragment"),
                                    test_tool_list.ToolList("test_the_list_is_the_one_in_the_snapshot")])
        Views.setUpClass()
        self.addCleanup(Views.tearDownClass)
        said = io.StringIO()
        result = unittest.TextTestRunner(stream=said).run(suite)
        self.assertTrue(result.wasSuccessful(), said.getvalue())


class Views(Base):
    def test_each_tool_sends_the_same_data_twice_and_a_fragment(self):
        fit.stand_in_web(self)
        for tool, kind in THREE.items():
            root = self.project()
            self.client(root)
            result = reply(root, tool)
            self.assertFalse(result["isError"], tool)
            data = result["structuredContent"]                      # the reply's data, with the warning its text carries first
            self.assertEqual(next(iter(data)), "note", tool)
            self.assertEqual(data, {"note": mcp.RESOURCE_NOTE, **fit.body(result)}, tool)
            self.assertLess(size(result), mcp.REPLY_MOST, tool)
            self.assertTrue(self.fragment(result, kind).startswith('<section lang="en">'))

    def test_the_views_say_what_their_data_says(self):
        fit.stand_in_web(self)
        root = self.project()
        self.client(root)
        check = reply(root, "run_site_check")
        made = self.fragment(check, "site-check")
        self.assertIn(f'<p class="score">{check["structuredContent"]["readiness"]["score"]} <small>of 100', made)
        first, folded = made.split("<details>", 1)
        for said in ("startup sites scored in", "Fix these first"):
            self.assertIn(said, first)
        self.assertTrue(folded.startswith(f"<summary>All {sum(1 for v in check['structuredContent'].values() if isinstance(v, dict) and 'ok' in v)} checks</summary>"))
        for said in ("Can AI bots get in?", "robots.txt", "Can your pages be found?"):
            self.assertIn(said, folded)
        report = reply(root, "get_report")
        card, made = report["structuredContent"], self.fragment(report, "report")
        for said in (card["headline"].replace("'", "&#x27;"), "plus or minus", "Leaderboard", "Do these first",
                     "<details><summary>How to read this.</summary>", card["report"]):
            self.assertIn(said, made)
        self.assertRegex(made, r'<details><summary><b>Since the last scan</b> <span class="note">\d+ gained, \d+ lost</span></summary>')
        self.assertLess(made.index("Do these first"), made.index("Since the last scan"))
        plan = reply(root, "read_actions")
        rows, made = plan["structuredContent"], self.fragment(plan, "plan")
        self.assertEqual(made.count('class="card act"'), 5)
        self.assertIn(f"And {rows['total'] - 5} more: ask for the next page.", made)
        self.assertNotIn("marmalade plan", made)
        self.assertNotIn("<details><summary>Instructions", made)
        later = self.fragment(reply(root, "read_actions", offset=5), "plan")
        self.assertIn('<span class="act-n">6</span>', later)

    def statuses(self, root, client=None):
        conn = config.db(root / client if client else root)
        out = {r["id"]: r["status"] for r in conn.execute("select id, status from actions")}
        conn.close()
        return out

    def press_everything(self, root, folder, args):
        """Every call a plan's buttons hold, sent to the server as written, then the card's undo."""
        read = reply(root, "read_actions", **args)
        cards = calls(self.fragment(read, "plan"))
        self.assertEqual(len(cards), min(5, read["structuredContent"]["total"]))
        self.assertTrue(any(buttons for _, buttons in cards))
        for back, buttons in cards:
            before = self.statuses(folder)[back["id"]]
            self.assertEqual(back["status"], before)                # the status a card was drawn with is its undo
            self.assertNotIn(before, [c["status"] for c in buttons])
            self.assertEqual("skipped" in [c["status"] for c in buttons], before in ("open", "doing", "pitched"), before)
            for call in buttons:
                self.assertEqual(set(call), {"id", "status", *args}, call)
                extra = {"url": "https://lumen.example/made-up"} if call["status"] == "shipped" else {}
                self.assertFalse(reply(root, "set_action_status", **call, **extra)["isError"], call)
                self.assertEqual(self.statuses(folder)[call["id"]], call["status"])
                self.assertFalse(reply(root, "set_action_status", **back)["isError"], back)
                self.assertEqual(self.statuses(folder)[call["id"]], before)

    def test_every_call_a_plan_draws_is_accepted_and_its_undo_puts_it_back(self):
        root = self.project()
        self.client(root)
        first = [r["id"] for r in fit.body(reply(root, "read_actions"))["actions"][:2]]
        reply(root, "set_action_status", id=first[0], status="doing")
        self.press_everything(root, root, {})

    def test_in_an_agency_every_call_names_the_client(self):
        root = self.work / "agency"
        agency_demo.build(root)
        self.client(root)
        first = fit.body(reply(root, "list_clients"))["clients"][0]
        for given in (first["name"], first["folder"]):
            self.press_everything(root, root / first["folder"], {"client": given})

    def test_a_clients_name_cannot_change_a_call(self):
        root = self.work / "agency"
        agency_demo.build(root)
        folder = fit.body(reply(root, "list_clients"))["clients"][0]
        name = 'Made Up" data-call="{&quot; \u00e9 \u202e <b>'
        toml = root / "agency.toml"
        toml.write_text(toml.read_text(encoding="utf-8").replace(json.dumps(folder["name"]), json.dumps(name), 1), encoding="utf-8")
        self.client(root)
        cards = calls(self.fragment(reply(root, "read_actions", client=name), "plan"))
        self.assertEqual({c.get("client") for back, buttons in cards for c in [back, *buttons]}, {name})
        self.press_everything(root, root / folder["folder"], {"client": name})

    def test_a_card_holds_its_undo_and_each_button_the_line_to_show(self):
        root = self.project()
        self.client(root)
        rows = fit.body(reply(root, "read_actions"))["actions"]
        reply(root, "set_action_status", id=rows[0]["id"], status="doing")
        made = self.fragment(reply(root, "read_actions"), "plan")
        self.assertEqual(calls(made)[0][0], {"id": rows[0]["id"], "status": "doing"})
        said = [attrs for _, attrs in Tags(made).found if "data-call" in attrs]
        self.assertEqual(said[0]["data-said"], f"{rows[0]['title']}: set to open.")
        self.assertEqual({a["data-word"] for a in said}, {"Undo"})

    def test_a_new_page_asks_for_its_address_and_shipped_work_has_no_buttons(self):
        root = self.project()
        self.client(root)
        made = self.fragment(reply(root, "read_actions", kind="write"), "plan")
        self.assertEqual(made.count("<input type=\"url\" data-url "), 5)
        self.assertEqual(made.count(' data-go>'), 5)
        self.assertNotIn("<input", self.fragment(reply(root, "read_actions", kind="setup"), "plan"))
        first = reply(root, "read_actions")["structuredContent"]["actions"][0]["id"]
        self.assertFalse(reply(root, "set_action_status", id=first, status="shipped")["isError"])
        shipped = self.fragment(reply(root, "read_actions", status="shipped"), "plan")
        self.assertNotIn("data-call", shipped)
        self.assertIn("Shipped ", shipped)

    def test_an_empty_page_says_what_is_true(self):
        root = self.project()
        self.client(root)
        total = reply(root, "read_actions")["structuredContent"]["total"]
        for args in ({"status": "pitched"}, {"offset": 500}):
            made = self.fragment(reply(root, "read_actions", **args), "plan")
            self.assertIn("<p>No actions to show here.</p>", made, args)
            self.assertNotIn("Nothing on the plan yet.", made, args)
        conn = config.db(root)
        conn.execute("update actions set status = 'skipped'")
        conn.commit()
        conn.close()
        made = self.fragment(reply(root, "read_actions", status="skipped"), "plan")
        self.assertIn(f"And {total - 5} more: ask for the next page.", made)
        self.assertNotIn("marmalade plan", made)
        self.assertIn("No actions to show here.", self.fragment(reply(root, "read_actions", kind="write"), "plan"))
        self.assertIn("Nothing on the plan yet.", self.fragment(reply(root, "read_actions"), "plan"))

    def test_how_to_read_this_is_said_once_in_every_language(self):
        root = self.project()
        toml = root / config.CONFIG
        kept = toml.read_text(encoding="utf-8")
        for code in ("en", "de", "es", "fr", "ja", "pt", "zh"):
            toml.write_text(kept + f'\n[report]\nlanguage = "{code}"\n', encoding="utf-8")
            self.client(root)
            made = self.fragment(reply(root, "get_report"), "report")
            self.assertEqual(made.count(Lang(code)("How to read this.")), 1, code)
            self.assertTrue(made.startswith(f'<section lang="{code}">'), code)
            self.assertIn(f'<section lang="{code}">', self.fragment(reply(root, "read_actions"), "plan"))

    def test_the_report_view_is_drawn_from_the_numbers_of_the_reply(self):
        root = self.project()
        counted = {}
        for draws in (False, True):
            self.client(root, draws)
            with mock.patch.object(metrics, "compute", wraps=metrics.compute) as compute:
                result = reply(root, "get_report", days=7)
            counted[draws] = compute.call_count
        self.assertEqual(counted[True], counted[False])
        self.assertIn(f"{result['structuredContent']['answers']:,} answers", self.fragment(result, "report"))

    def test_drawing_a_view_changes_no_file_of_the_project(self):
        fit.stand_in_web(self)
        for tool in THREE:
            for database in (True, False):
                root = self.project()
                self.client(root)
                with mock.patch.object(views, "_apps", False):
                    plain = reply(root, tool)
                if not database:
                    for left in root.glob("marmalade.db*"):
                        left.unlink()
                before = files(root)
                numbers = mock.patch.object(views, "_seen", None)
                with numbers:
                    views.attach(plain, tool, {}, str(root), mcp.REPLY_MOST)
                self.assertEqual(files(root), before, (tool, database))

    def test_read_actions_changes_no_file_with_the_extension_on(self):
        for database in (True, False):
            root = self.project()
            self.client(root)
            if not database:
                for left in root.glob("marmalade.db*"):
                    left.unlink()
            before = files(root)
            self.assertIn("_meta", reply(root, "read_actions"), database)
            self.assertEqual(files(root), before, database)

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
        self.assertIn(f'data-word="{L("Undo")}"', made)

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
        with mock.patch.object(mcp, "OUTSIDE", {}):                 # a tool whose text is not marked keeps an exact copy
            self.assertEqual(views.attach(bare, "read_actions", {}, str(root), mcp.REPLY_MOST)["structuredContent"], fit.body(bare))
        both = size({**bare, "structuredContent": plain["structuredContent"]})          # the warning counts too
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
        for said in ("44 others", "6 others", "Made up 40", '<span class="you">you</span>'):
            self.assertIn(said, made)
        self.assertNotIn("Made up 5<", made)
        self.assertIn("made up alert 2", made)
        self.assertNotIn("made up alert 3", made)


if __name__ == "__main__":
    unittest.main()
