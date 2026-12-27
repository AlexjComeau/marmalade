"""`marmalade ui`: what the page lets you do, and what it refuses. Run on the demo (made-up brands) over 127.0.0.1;
nothing leaves the machine."""
import contextlib
import functools
import http.client
import io
import shutil
import socket
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.parse import urlencode

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from marmalade import config, demo, research, ui  # noqa: E402

FORM = "application/x-www-form-urlencoded"


def connect(port):
    """A socket to the server by its number address, so the suite's run with name lookups switched off reaches it too."""
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.settimeout(30)
    s.connect(("127.0.0.1", port))
    return s


class Served(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.template = tempfile.mkdtemp()
        _, conn = demo.build(cls.template)
        conn.close()

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.template, ignore_errors=True)

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.root = Path(self.tmp) / "project"
        shutil.copytree(self.template, self.root)
        self.httpd, self.url, self.token = ui.make_server(str(self.root))
        thread = threading.Thread(target=self.httpd.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True)
        thread.start()
        self.addCleanup(thread.join, 5)
        self.addCleanup(self.httpd.server_close)
        self.addCleanup(self.httpd.shutdown)
        self.port = self.httpd.server_port
        self.host = f"127.0.0.1:{self.port}"

    def ask(self, method, path, body=None, headers=None, host="own"):
        """-> (status, headers, text). `host` is the Host header to send; None sends no Host at all."""
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=30)
        c.sock = connect(self.port)
        try:
            c.putrequest(method, path, skip_host=True, skip_accept_encoding=True)
            if host is not None:
                c.putheader("Host", self.host if host == "own" else host)
            for k, v in (headers or {}).items():
                c.putheader(k, v)
            c.endheaders(body)
            r = c.getresponse()
            return r.status, r.headers, r.read().decode("utf-8")
        finally:
            c.close()

    def post(self, path, fields=None, token="own", kind=FORM, sent_from=None, **kw):
        """`sent_from` is what a browser would say about where the form was: {"Origin": ..., "Sec-Fetch-Site": ...}."""
        fields = dict(fields or {})
        if token is not None:
            fields["token"] = self.token if token == "own" else token
        body = urlencode(fields).encode()
        return self.ask("POST", path, body, {"Content-Type": kind, "Content-Length": str(len(body)), **(sent_from or {})}, **kw)

    def rows(self, sql, args=()):
        conn = config.db(str(self.root))
        try:
            return config.rows(conn, sql, args)
        finally:
            conn.close()

    def action(self):
        return self.rows("select * from actions where status = 'open' order by score desc, id limit 1")[0]

    def toml(self):
        return (self.root / config.CONFIG).read_text(encoding="utf-8")

    def notice(self, text):
        """The next page load says `text`, as the page writes it."""
        status, _, page = self.ask("GET", "/")
        self.assertEqual(status, 200)
        self.assertIn(text, page)


class Page(Served):
    def test_it_listens_on_this_machine_only(self):
        self.assertEqual(self.httpd.server_address[0], "127.0.0.1")
        self.assertEqual(self.url, f"http://{self.host}/")
        self.assertGreaterEqual(len(self.token), 32)

    def test_the_page_is_the_report_with_the_token_in_its_forms(self):
        for path in ("/", "/?from=bookmark"):
            status, headers, page = self.ask("GET", path)
            self.assertEqual(status, 200)
            self.assertTrue(headers["Content-Type"].startswith("text/html"))
            self.assertIn("Lumen", page)
            self.assertIn(self.token, page)
        self.assertEqual(self.ask("GET", "/", host=f"localhost:{self.port}")[0], 200)

    def test_security_headers_and_no_cors(self):
        for _, headers, _ in (self.ask("GET", "/"), self.ask("GET", "/nope"), self.post("/analyse"), self.ask("PUT", "/")):
            self.assertEqual(headers["Cache-Control"], "no-store")
            self.assertEqual(headers["X-Content-Type-Options"], "nosniff")
            self.assertEqual(headers["Referrer-Policy"], "same-origin")     # no-referrer would make the page's own forms say "Origin: null"
            self.assertEqual(headers["X-Frame-Options"], "DENY")
            self.assertIn("default-src 'none'", headers["Content-Security-Policy"])
            self.assertIn("form-action 'self'", headers["Content-Security-Policy"])
            self.assertEqual([k for k in headers if k.lower().startswith("access-control-")], [])
            self.assertEqual(headers["Server"], "marmalade")

    def test_an_edit_made_in_a_terminal_shows_on_reload(self):
        self.assertNotIn("Quillstone", self.ask("GET", "/")[2])
        config.add_competitor(str(self.root), "Quillstone", "quillstone.example")
        self.assertIn("Quillstone", self.ask("GET", "/")[2])

    def test_a_silent_connection_does_not_stall_the_page(self):
        spare = connect(self.port)                 # browsers open these ahead of time
        self.addCleanup(spare.close)
        self.assertEqual(self.ask("GET", "/")[0], 200)

    def test_a_broken_project_file_is_a_sentence_not_a_traceback(self):
        (self.root / config.CONFIG).write_text("[brand\n", encoding="utf-8")
        status, _, text = self.ask("GET", "/")
        self.assertEqual(status, 503)
        self.assertIn("has a mistake in it", text)
        self.assertNotIn("Traceback", text)
        self.assertEqual(self.post("/analyse")[0], 303)


class Refusals(Served):
    def test_another_host_name_is_refused(self):
        a = self.action()
        for host in ("evil.example", f"evil.example:{self.port}", "127.0.0.1:1", "127.0.0.1", None):
            status, _, page = self.ask("GET", "/", host=host)
            self.assertEqual(status, 403, host)
            self.assertNotIn(self.token, page)
            self.assertEqual(self.post("/action", {"id": a["id"], "status": "skipped"}, host=host)[0], 403, host)
        self.assertEqual(self.action()["id"], a["id"])

    def test_a_post_needs_this_start_s_token(self):
        a, before = self.action(), self.toml()
        for token in (None, "", "wrong", self.token + "x", "é"):
            status, headers, text = self.post("/action", {"id": a["id"], "status": "shipped"}, token=token)
            self.assertEqual(status, 403, token)
            self.assertTrue(headers["Content-Type"].startswith("text/plain"))
            self.assertEqual(len(text.strip().splitlines()), 1)
            self.assertEqual(self.post("/question", {"text": "which crm is quietest"}, token=token)[0], 403)
        self.assertEqual(self.rows("select status from actions where id = ?", (a["id"],))[0]["status"], "open")
        self.assertEqual(self.toml(), before)

    def test_a_form_on_another_site_is_refused_even_with_the_token(self):
        a = self.action()
        for sent_from in ({"Origin": "https://evil.example"}, {"Origin": f"http://evil.example:{self.port}"}, {"Origin": "null"},
                          {"Sec-Fetch-Site": "cross-site"}, {"Sec-Fetch-Site": "same-site"}, {"Origin": f"http://localhost:{self.port + 1}"}):
            self.assertEqual(self.post("/action", {"id": a["id"], "status": "shipped"}, sent_from=sent_from)[0], 403, sent_from)
        self.assertEqual(self.rows("select status from actions where id = ?", (a["id"],))[0]["status"], "open")
        for sent_from in ({"Origin": f"http://{self.host}", "Sec-Fetch-Site": "same-origin"}, {"Origin": f"http://localhost:{self.port}"}, {}):
            self.assertEqual(self.post("/action", {"id": a["id"], "status": "doing"}, sent_from=sent_from)[0], 303, sent_from)

    def test_no_file_is_served(self):
        (self.root / ".env").write_text("TREG_TOKEN=made-up-value\n", encoding="utf-8")
        for path in ("/marmalade.toml", "/../marmalade.toml", "/static/x", "/.env", "/marmalade.db", "//marmalade.toml"):
            status, _, text = self.ask("GET", path)
            if path.startswith("//") and status == 200:          # some Pythons fold "//x" to "/x" before we see it
                self.fail("served something for " + path)
            self.assertEqual(status, 404, path)
            self.assertNotIn("lumen.example", text)
            self.assertNotIn("made-up-value", text)

    def test_nothing_can_start_a_paid_job(self):
        for path in ("/scan", "/draft", "/volume", "/run", "/", "/action/x"):
            self.assertEqual(self.post(path)[0], 404, path)

    def test_only_get_and_post(self):
        for method in ("PUT", "DELETE", "PATCH", "OPTIONS", "HEAD", "BREW"):
            self.assertEqual(self.ask(method, "/")[0], 405, method)
        self.assertEqual(self.ask("PUT", "/", host="evil.example")[0], 403)

    def test_only_a_form_is_read(self):
        for kind in ("text/plain", "application/json", "multipart/form-data; boundary=x"):
            self.assertEqual(self.post("/analyse", kind=kind)[0], 415, kind)
        self.assertEqual(self.post("/analyse", kind=FORM + "; charset=UTF-8")[0], 303)

    def test_an_absurd_length_is_refused_like_a_missing_one(self):
        self.assertEqual(self.ask("POST", "/question", None, {"Content-Type": FORM, "Content-Length": "9" * 5000})[0], 400)

    def test_the_body_is_capped_and_its_length_is_required(self):
        before = self.toml()
        self.assertEqual(self.post("/question", {"text": "x" * 70_000})[0], 413)
        for length in (None, "-1", "ten"):
            headers = {"Content-Type": FORM, **({"Content-Length": length} if length else {})}
            self.assertEqual(self.ask("POST", "/question", None, headers)[0], 400, length)
        self.assertEqual(self.toml(), before)


class Forms(Served):
    def test_marking_work_shipped_saves_the_baseline_and_says_so_once(self):
        a = self.action()
        status, headers, _ = self.post("/action", {"id": a["id"], "status": "shipped", "url": "https://lumen.example/new-page"})
        self.assertEqual((status, headers["Location"]), (303, f"/#a-{a['id']}"))
        row = self.rows("select * from actions where id = ?", (a["id"],))[0]
        self.assertEqual(row["status"], "shipped")
        self.assertEqual(row["baseline"]["url"], "https://lumen.example/new-page")
        said = "Marked shipped: "
        self.assertIn(said, self.ask("GET", "/")[2])
        self.assertNotIn(said, self.ask("GET", "/")[2])

    def test_skipped_work_leaves_the_plan_and_the_notice_says_how_to_bring_it_back(self):
        a = self.action()
        status, headers, _ = self.post("/action", {"id": a["id"], "status": "skipped"})
        self.assertEqual((status, headers["Location"]), (303, "/#plan"))
        self.notice(f"marmalade action {a['id']} --status open")
        self.assertNotIn(f'id="a-{a["id"]}"', self.ask("GET", "/")[2])

    def test_only_a_web_address_is_kept_for_shipped_work(self):
        a = self.action()
        for url in ("javascript:alert(1)", "data:text/html,x", "lumen.example/page", "https://lumen.example/" + "x" * 400,
                    "https://www.", "https:///pricing"):         # the last two have no site in them, and once broke every later page load
            status, headers, _ = self.post("/action", {"id": a["id"], "status": "shipped", "url": url})
            self.assertEqual((status, headers["Location"]), (303, f"/#a-{a['id']}"), url)
            self.notice("starts with https:// or http://")
        self.assertEqual(self.rows("select status from actions where id = ?", (a["id"],))[0]["status"], "open")
        self.assertEqual(self.ask("GET", "/")[0], 200)

    def test_a_competitor_needs_a_name_of_a_sane_length(self):
        before = self.toml()
        for name in ("", "a", "x" * 81):
            self.assertEqual(self.post("/competitor", {"name": name})[0], 303)
            self.notice("2 to 80 characters")
        self.assertEqual(self.post("/competitor", {"name": "Quillstone", "domain": "q" * 300})[0], 303)
        self.notice("too long")
        self.assertEqual(self.toml(), before)

    def test_a_url_is_kept_only_for_shipped_work(self):
        a = self.action()
        self.post("/action", {"id": a["id"], "status": "doing", "url": "https://lumen.example/draft"})
        row = self.rows("select * from actions where id = ?", (a["id"],))[0]
        self.assertEqual(row["status"], "doing")
        self.assertNotIn("lumen.example/draft", str(row["baseline"]))

    def test_bad_action_input_is_a_notice(self):
        a = self.action()
        status, headers, _ = self.post("/action", {"id": "nope\r\nSet-Cookie: x=1", "status": "shipped"})
        self.assertEqual((status, headers["Set-Cookie"]), (303, None))
        self.notice("Reload the page to see the current plan.")
        self.assertEqual(self.post("/action", {"id": a["id"], "status": "finished"})[0], 303)
        self.notice("is not a status this page sets. Choose one of: open, doing")
        self.assertEqual(self.rows("select status from actions where id = ?", (a["id"],))[0]["status"], "open")

    def test_a_question_is_added_once(self):
        ask = {"text": "  which crm suits   a two person studio ", "topic": "Small teams"}
        status, headers, _ = self.post("/question", ask)
        self.assertEqual((status, headers["Location"]), (303, "/#questions"))
        self.notice("Now tracking: which crm suits a two person studio")
        self.post("/question", ask)
        self.notice("Already tracked, nothing added.")
        self.assertEqual(self.toml().count('"which crm suits a two person studio"'), 1)
        self.assertIn('topic = "Small teams"', self.toml())

    def test_an_empty_or_overlong_question_changes_nothing(self):
        before = self.toml()
        self.post("/question", {"text": "   "})
        self.notice("The question was empty.")
        self.post("/question", {"text": "why " * 150})
        self.notice("longer than 400 characters")
        self.assertEqual(self.toml(), before)

    def test_a_competitor_is_added_and_stored_answers_are_read_again(self):
        status, headers, _ = self.post("/competitor", {"name": "Quillstone", "domain": "quillstone.example"})
        self.assertEqual((status, headers["Location"]), (303, "/#leaderboard"))
        self.assertIn('name = "Quillstone"', self.toml())
        self.notice("Now tracking Quillstone. Re-read every stored answer")
        self.post("/competitor", {"name": "quillstone"})
        self.notice("quillstone is already tracked, nothing added.")

    def test_analyse_rewrites_the_plan(self):
        conn = config.db(str(self.root))
        conn.execute("delete from actions")
        conn.commit()
        conn.close()
        status, headers, _ = self.post("/analyse")
        self.assertEqual((status, headers["Location"]), (303, "/#plan"))
        self.assertTrue(self.rows("select id from actions"))
        self.notice("Plan written: ")

    def stub_site(self, fetch):
        """The real site check, with `fetch` in place of the network and no name ever looked up."""
        real, resolve = research.audit_site, research._resolve
        self.addCleanup(setattr, research, "audit_site", real)
        self.addCleanup(setattr, research, "_resolve", resolve)

        def no_lookup(*a, **k):
            raise socket.gaierror("off")
        research._resolve = no_lookup
        research.audit_site = functools.partial(real, get=fetch)

    def test_the_site_check_saves_what_it_found(self):
        def fetch(url):
            if url.endswith("/robots.txt"):
                return 200, "User-agent: OAI-SearchBot\nDisallow: /\n"
            if url.endswith(".example/"):
                return 200, "<html><head><title>Lumen</title></head><body><h1>Lumen</h1><p>A CRM for small agencies.</p></body></html>"
            return 404, ""
        self.stub_site(fetch)
        conn = config.db(str(self.root))
        conn.execute("delete from site")
        conn.commit()
        conn.close()
        status, headers, _ = self.post("/audit")
        self.assertEqual((status, headers["Location"]), (303, "/#site"))
        saved = {r["key"]: r["ok"] for r in self.rows("select * from site")}
        self.assertEqual(saved["robots"], 0)
        self.notice("Checked lumen.example: ")

    def test_a_site_that_is_down_keeps_the_last_results(self):
        self.stub_site(lambda url: (0, ""))
        before = self.rows("select * from site")
        self.post("/audit")
        self.notice("Could not check lumen.example, so the last results are kept.")
        self.assertEqual(self.rows("select * from site"), before)

    def test_the_site_check_needs_a_domain(self):
        path = self.root / config.CONFIG
        path.write_text(self.toml().replace('domain = "lumen.example"', 'domain = ""'), encoding="utf-8")
        self.stub_site(lambda url: self.fail("fetched " + url))
        self.post("/audit")
        self.notice("Set [brand] domain in marmalade.toml first")


class Serve(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def test_a_folder_with_no_project_says_what_to_run(self):
        with self.assertRaises(SystemExit) as stop:
            ui.serve(self.tmp, open_browser=False)
        self.assertIn("No marmalade.toml here. Run `marmalade start yoursite.com`", str(stop.exception))

    def test_a_taken_port_suggests_another(self):
        _, conn = demo.build(self.tmp)
        conn.close()
        taken = socket.socket()
        self.addCleanup(taken.close)
        taken.bind(("127.0.0.1", 0))
        taken.listen()
        port = taken.getsockname()[1]
        with self.assertRaises(SystemExit) as stop, contextlib.redirect_stdout(io.StringIO()):
            ui.serve(self.tmp, port=port, open_browser=False)
        self.assertIn(f"Port {port} is already in use. Run `marmalade ui --port 0`", str(stop.exception))


if __name__ == "__main__":
    unittest.main()
