"""A router of your own as an engine: a model named `api:MODEL` is asked on your key with no Treg key, the reply's
sources and price are stored with where it came from, the report says how each engine is asked, and every command
follows the keys a project needs. The network is replaced by a stand-in here: no test calls a router or spends
anything, and every name is made up."""
try:
    import tidy  # noqa: F401  (the run's temporary folders are removed when it ends)
except ImportError:
    from tests import tidy  # noqa: F401
import contextlib
import email.message
import io
import json
import os
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

from marmalade import build, cli, config, demo, engines, mcp, metrics, research, schedule, services

MODEL = "api:acme/model-1"
KEY = "router-key-for-tests-0001"                # a stand-in: it must never show up in anything printed or stored
Q = "which note app suits a small team"
ANSWER = "For a small team, Harbor Notes is the simplest pick and Quill Dock is the other one people name."
CHAT = {"model": "acme/model-1", "provider": "Acme Cloud",
        "choices": [{"message": {"role": "assistant", "content": ANSWER, "annotations": [
            {"type": "url_citation", "url_citation": {"url": "https://harbor.example/pricing?utm_source=x", "title": "Pricing"}},
            {"type": "url_citation", "url_citation": {"url": "https://reviews.example/note-apps"}}]}}],
        "usage": {"cost": 0.0123, "server_tool_use_details": {"web_search_requests": 2}}}
GRADE = {"model": "typesafe/jev-1.14", "usage": {"cost": 0.00004},
         "answers": {"mention_0": {"type": "noul", "noul": 0.93}, "mention_1": {"type": "noul", "noul": 0.9},
                     "tone_0": {"type": "choice", "choice": "positive"}, "tone_1": {"type": "choice", "choice": "neutral"},
                     "pick": {"type": "choice", "choice": "b0"}}}
PROJECT = """[brand]
name = "Harbor Notes"
domain = "harbor.example"

[[competitor]]
name = "Quill Dock"
domain = "quilldock.example"

[scan]
engines = [{engines}]
judge = {judge}
{router}
[[prompt]]
text = "which note app suits a small team"

[[prompt]]
text = "best shared notebook for a remote team"
"""


def run(*argv):
    """-> (exit status or the message a command stopped with, what it printed, what it wrote to stderr)."""
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = cli.main(list(argv))
        except SystemExit as e:
            code = e.code
    return code, out.getvalue(), err.getvalue()


class _Reply:
    def __init__(self, body):
        self.body = body if isinstance(body, bytes) else json.dumps(body).encode()

    def read(self):
        return self.body

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class OwnKey(unittest.TestCase):
    """No key is set when a test starts, no name is looked up, and the network is a stand-in."""

    def setUp(self):
        for name in ("TREG_TOKEN", "TREG_ORG", engines.ROUTER_KEY, "LLM_GATEWAY_KEY", "OTHER_SECRET"):
            had = os.environ.pop(name, None)
            self.addCleanup(os.environ.pop, name, None)
            if had is not None:
                self.addCleanup(os.environ.__setitem__, name, had)
        self.addCleanup(setattr, research, "_resolve", research._resolve)
        research._resolve = lambda host, port, **kw: [(2, 1, 6, "", ("93.184.215.14", port))]
        patch = mock.patch.object(engines, "call", side_effect=AssertionError("a Treg call was made"))
        self.treg = patch.start()
        self.addCleanup(patch.stop)
        engines._NO_TOOLS.clear()
        self.addCleanup(engines._NO_TOOLS.clear)
        self.addCleanup(engines.declare_surface)                            # back to "api" for the next test
        self.dir = tempfile.mkdtemp()
        self.sent = []

    def key(self, name=engines.ROUTER_KEY):
        os.environ[name] = KEY

    def network(self, chat=CHAT, grade=GRADE):
        """Stand in for the router. A dict is a 200; (code, body, headers) is an HTTP error. Every request is kept."""
        def fake(req, timeout=None):
            self.sent.append(req)
            r = grade if req.full_url.endswith(engines.DECISIONS) else chat
            if isinstance(r, tuple):
                code, body, headers = r
                h = email.message.Message()
                for k, v in (headers or {}).items():
                    h[k] = v
                raise urllib.error.HTTPError(req.full_url, code, "refused", h, io.BytesIO(json.dumps(body).encode()))
            return _Reply(r)
        patch = mock.patch.object(engines, "_open", fake)
        patch.start()
        self.addCleanup(patch.stop)

    def project(self, names=(MODEL,), judge=False, router=""):
        Path(self.dir, config.CONFIG).write_text(PROJECT.format(engines=", ".join(f'"{e}"' for e in names), judge=str(judge).lower(), router=router), encoding="utf-8")
        return self.dir

    def rows(self):
        conn = config.db(self.dir)
        self.addCleanup(conn.close)
        return config.rows(conn, "select * from answers order by prompt")

    def body(self, i=0):
        return json.loads(self.sent[i].data)


class TheEngine(OwnKey):
    def test_a_model_on_a_router_is_an_engine_named_for_the_model(self):
        e = engines.ENGINES[MODEL]
        self.assertEqual((e["label"], e["model"], e["surface"], e["router"]), ("acme/model-1 (API)", "acme/model-1", "api", True))
        self.assertIn(MODEL, engines.ENGINES)
        for bad in ("api:", "api:two words", 'api:a"b', "apy:acme/model-1"):
            self.assertNotIn(bad, engines.ENGINES)
        self.assertFalse(any(k.startswith(engines.ROUTER) for k in engines.ENGINES))       # the table still lists the built-in engines only
        self.assertEqual([engines.surface(x) for x in ("chatgpt", "perplexity", "claude", "claude_code", MODEL)], ["app", "api", "api", "agent", "api"])

    def test_web_search_is_offered_with_the_country_on_openrouter_and_nowhere_else(self):
        asked = engines.router_request("acme/model-1", Q, "de-DE", {})
        self.assertEqual(asked["tools"], [{"type": "openrouter:web_search", "parameters": {"max_uses": engines.ROUTER_SEARCHES, "user_location": {"type": "approximate", "country": "DE"}}}])
        self.assertEqual((asked["model"], asked["max_tokens"], asked["messages"]), ("acme/model-1", engines.ROUTER_TOKENS, [{"role": "user", "content": Q}]))
        self.assertNotIn("tools", engines.router_request("acme/model-1", Q, "US", {"search": False}))
        self.assertNotIn("tools", engines.router_request("acme/model-1", Q, "US", {"base_url": "https://llm.example/v1"}))
        self.assertNotIn("user_location", engines.router_request("acme/model-1", Q, "", {})["tools"][0]["parameters"])

    def test_the_key_goes_to_the_router_alone_as_a_header(self):
        self.key()
        self.network()
        raw, cost = engines.ask(MODEL, Q, "US", router={})
        req, = self.sent
        self.assertEqual(req.full_url, "https://openrouter.ai/api/v1/chat/completions")
        self.assertEqual(req.get_header("Authorization"), f"Bearer {KEY}")
        self.assertFalse([h for h in req.headers if "treg" in h.lower()])
        self.assertNotIn(KEY, req.data.decode())
        self.assertNotIn(KEY, raw)
        self.treg.assert_not_called()
        self.assertIsNone(engines._NoRedirect().redirect_request(req, None, 302, "Found", {}, "https://elsewhere.example/"))   # the key never follows a redirect

    def test_a_reply_becomes_text_sources_the_billed_price_and_where_it_came_from(self):
        self.key()
        self.network()
        raw, cost = engines.ask(MODEL, Q, "US", router={})
        answered, text, urls = engines.extract(MODEL, raw)
        self.assertEqual((answered, text, cost), (True, ANSWER, 0.0123))
        self.assertEqual(urls, ["https://harbor.example/pricing", "https://reviews.example/note-apps"])       # tracking parameters dropped, as for every engine
        self.assertEqual(engines.via(MODEL, raw), {"model": "acme/model-1", "provider": "Acme Cloud", "search": True, "searches": 2})
        self.assertIsNone(engines.via("chatgpt", raw))

    def test_an_answer_sent_in_parts_and_sources_listed_beside_it_are_read(self):
        self.key("LLM_GATEWAY_KEY")
        self.network({"choices": [{"message": {"content": [{"type": "text", "text": "Harbor Notes suits a small team:"}, {"type": "text", "text": "shared notebooks, comments and a free plan."}]}}],
                      "citations": ["https://harbor.example/"], "search_results": [{"url": "https://reviews.example/a"}]})
        gateway = {"base_url": "https://llm.example/v1", "key_env": "LLM_GATEWAY_KEY"}
        raw, cost = engines.ask(MODEL, Q, "US", router=gateway)
        self.assertEqual(engines.extract(MODEL, raw), (True, "Harbor Notes suits a small team: shared notebooks, comments and a free plan.", ["https://harbor.example/", "https://reviews.example/a"]))
        self.assertEqual(cost, 0.0)                                         # this gateway reports no price
        self.assertEqual(self.sent[0].full_url, "https://llm.example/v1/chat/completions")
        self.assertEqual(engines.via(MODEL, raw), {"search": False})        # search is OpenRouter's own feature: not asked for here

    def test_a_model_that_takes_no_tools_is_asked_again_without_the_search_tool(self):
        self.key()
        refused = (404, {"error": {"code": 404, "message": "No endpoints found that support tool use. To learn more about provider routing, visit: https://openrouter.ai/docs/guides/routing/provider-selection"}}, {})
        answer = dict(CHAT, usage={"cost": 0.0053})                         # as Perplexity's Sonar answered on 2 Dec 2026: sources, a price, no search count
        def fake(req, timeout=None):
            self.sent.append(req)
            if "tools" in json.loads(req.data):
                h = email.message.Message()
                raise urllib.error.HTTPError(req.full_url, refused[0], "Not Found", h, io.BytesIO(json.dumps(refused[1]).encode()))
            return _Reply(answer)
        patch = mock.patch.object(engines, "_open", fake)
        patch.start()
        self.addCleanup(patch.stop)
        raw, cost = engines.ask(MODEL, Q, "US", router={})
        self.assertEqual((len(self.sent), cost, engines.extract(MODEL, raw)[0]), (2, 0.0053, True))
        self.assertEqual(engines.via(MODEL, raw), {"model": "acme/model-1", "provider": "Acme Cloud", "search": False})
        engines.ask(MODEL, Q, "US", router={})                              # from then on it is asked plainly at once
        self.assertEqual(len(self.sent), 3)
        self.assertNotIn("tools", self.body(2))
        engines.ask("api:acme/model-2", Q, "US", router={})                 # another model is still offered search
        self.assertIn("tools", self.body(3))

    def test_an_answer_that_ran_into_the_length_limit_is_marked(self):
        self.key()
        cut = json.loads(json.dumps(CHAT))
        cut["choices"][0]["finish_reason"] = "length"
        self.network(cut)
        raw, cost = engines.ask(MODEL, Q, "US", router={})
        self.assertIs(engines.via(MODEL, raw)["cut"], True)
        whole = json.loads(json.dumps(CHAT))
        whole["choices"][0]["finish_reason"] = "stop"
        self.assertNotIn("cut", engines.via(MODEL, json.dumps(dict(whole, marmalade={"search": True}))))

    def test_a_refused_key_or_an_empty_account_stops_at_once_and_never_shows_the_key(self):
        self.key()
        self.network((401, {"error": {"code": 401, "message": f"No auth for key {KEY}"}}, {}))
        with self.assertRaises(engines.RouterError) as stop:
            engines.router_call({}, {"model": "acme/model-1"})
        self.assertIn("openrouter.ai refused the key (401). Check OPENROUTER_API_KEY.", str(stop.exception))
        self.assertNotIn(KEY, str(stop.exception))
        self.network((402, {"error": {"code": 402, "message": "Insufficient credits"}}, {}))
        with self.assertRaises(engines.RouterError) as stop:
            engines.router_call({}, {"model": "acme/model-1"})
        self.assertIn("no credit left (402)", str(stop.exception))
        self.assertIsInstance(stop.exception, engines.TregError)            # so a scan stops the way it does for a refused Treg key

    def test_a_rate_limit_an_outage_or_a_bad_model_is_a_failed_answer_that_costs_nothing(self):
        self.key()
        self.network((429, {"error": {"code": 429, "message": "slow down"}}, {"Retry-After": "7"}))
        raw, cost = engines.router_call({}, {"model": "acme/model-1"})
        self.assertEqual((json.loads(raw)["error"], json.loads(raw)["retry_after"], cost), (engines.RATE_LIMITED, 7.0, 0.0))
        self.assertEqual(engines.fault(raw), engines.RATE_LIMITED)
        self.network((503, {"error": {"message": "no provider"}}, {}))
        self.assertEqual(engines.fault(engines.router_call({}, {})[0]), engines.UNAVAILABLE)
        self.network((404, {"error": {"code": 404, "message": f"No such model, key {KEY}"}}, {}))
        raw, cost = engines.router_call({}, {"model": "acme/nothing"})
        self.assertIn("openrouter.ai turned the request down (404): No such model", json.loads(raw)["error"])
        self.assertNotIn(KEY, raw)
        self.assertEqual((engines.extract(MODEL, raw)[0], cost), (False, 0.0))
        self.network({"error": {"code": 502, "message": "upstream failed"}})                 # a failure can ride on a 200
        self.assertEqual(engines.fault(engines.router_call({}, {})[0]), engines.UNAVAILABLE)

    def test_no_key_means_no_call(self):
        self.network()
        with self.assertRaises(engines.RouterError) as stop:
            engines.ask(MODEL, Q, "US", router={})
        self.assertIn("OPENROUTER_API_KEY is not set, so nothing was asked through openrouter.ai", str(stop.exception))
        self.assertEqual(self.sent, [])

    def test_a_router_on_this_machine_needs_no_key_and_bills_nothing(self):
        mine = {"base_url": "http://localhost:11434/v1"}
        self.network({"choices": [{"message": {"content": ANSWER}}]})
        self.assertTrue(engines.router_ready(mine))
        self.assertEqual((engines.est(MODEL, mine), engines.paid_through([MODEL], False, mine)), (0.0, "the router on this machine, not Treg"))
        raw, cost = engines.ask(MODEL, Q, "US", router=mine)
        req, = self.sent
        self.assertEqual((req.full_url, req.get_header("Authorization"), cost), ("http://localhost:11434/v1/chat/completions", None, 0.0))
        self.assertNotIn("tools", self.body())

    def test_a_router_on_this_machine_is_never_billed_to_treg(self):
        mine = {"base_url": "http://localhost:11434/v1"}
        self.assertNotIn("through Treg", "through " + engines.paid_through([MODEL], False, mine))
        self.assertEqual(engines.paid_through(["chatgpt", MODEL], False, mine), "Treg")                        # a Treg engine beside it is still Treg's
        self.assertEqual(engines.paid_through(["claude_code", MODEL], False, mine), "your own plan, not Treg")

    def test_the_price_before_a_scan_is_a_guess_you_can_set(self):
        self.assertEqual(engines.est(MODEL, {}), engines.ROUTER_EST)
        self.assertEqual(engines.est(MODEL, {"search": False}), engines.ROUTER_EST_PLAIN)
        self.assertEqual(engines.est(MODEL, {"base_url": "https://llm.example/v1"}), engines.ROUTER_EST_PLAIN)
        self.assertEqual(engines.est(MODEL, {"est": 0.004}), 0.004)
        self.assertEqual(engines.est("chatgpt", {"est": 0.004}), engines.ENGINES["chatgpt"]["est"])

    def test_the_price_line_names_who_bills(self):
        self.assertEqual(engines.paid_through(["chatgpt", "claude_code"]), "Treg")
        self.assertEqual(engines.paid_through([MODEL]), "openrouter.ai")
        self.assertEqual(engines.paid_through(["chatgpt", MODEL]), "Treg and openrouter.ai")
        self.assertEqual(engines.paid_through([MODEL], True), "Treg and openrouter.ai")      # no key at all: grading is still priced as Treg's
        self.key()
        self.assertEqual(engines.paid_through([MODEL], True), "openrouter.ai")               # grading goes with the key in hand
        self.assertEqual(engines.paid_through(["claude_code"], True), "openrouter.ai")
        os.environ["TREG_TOKEN"] = "treg-key-for-tests"
        self.assertEqual(engines.paid_through([MODEL], True), "Treg and openrouter.ai")

    def test_the_treg_key_is_needed_only_for_what_goes_through_treg(self):
        self.assertTrue(engines.needs_treg(["chatgpt", MODEL]))
        self.assertFalse(engines.needs_treg([MODEL, "claude_code"]))
        self.assertFalse(engines.needs_treg([MODEL], True))                 # a router's models go on ungraded, and the scan says so
        self.assertFalse(engines.needs_treg(["claude_code"], True))         # coding agents alone go on ungraded too
        self.key()
        self.assertFalse(engines.needs_treg(["claude_code"], True))         # unless an OpenRouter key is here to grade with

    def test_the_routers_key_is_not_handed_to_a_coding_agent(self):
        self.key()
        self.assertNotIn(engines.ROUTER_KEY, engines.local_env())
        self.assertNotIn(KEY, engines.local_env().values())


class TheSettings(OwnKey):
    def stopped(self, router):
        self.project(router=router)
        with self.assertRaises(SystemExit) as stop:
            config.load(self.dir)
        return str(stop.exception)

    def test_the_router_table_is_read(self):
        self.project(router='[router]\nbase_url = "https://llm.example/v1/"\nkey_env = "LLM_GATEWAY_KEY"\nsearch = false\nest = 0.004\n')
        self.assertEqual(config.load(self.dir).router, {"base_url": "https://llm.example/v1", "key_env": "LLM_GATEWAY_KEY", "search": False, "est": 0.004})
        self.project()
        self.assertEqual(config.load(self.dir).router, {})
        self.assertEqual(engines.router_of({}), {"base_url": engines.ROUTER_URL, "key_env": engines.ROUTER_KEY, "search": True, "est": None, "surface": "api"})

    def test_the_surface_is_api_or_app_and_nothing_else(self):
        self.project(router='[router]\nsurface = "app"\n')
        self.assertEqual(config.load(self.dir).router, {"surface": "app"})
        self.assertIn('[router] surface is "api"', self.stopped('[router]\nsurface = "web"\n'))

    def test_the_key_is_never_sent_in_the_clear_or_written_in_the_file(self):
        self.assertIn("must start with https", self.stopped('[router]\nbase_url = "http://llm.example/v1"\n'))
        self.assertIn("must be an address", self.stopped('[router]\nbase_url = "https://user:pass@llm.example/v1"\n'))
        self.assertIn("must be an address", self.stopped('[router]\nbase_url = "ftp://llm.example/v1"\n'))
        said = self.stopped('[router]\nkey_env = "sk-or-v1-0000000000000000"\n')
        self.assertIn("is the name of the variable that holds the key", said)
        self.assertNotIn("sk-or-v1", said)
        self.assertIn("cannot be below zero", self.stopped("[router]\nest = -1\n"))
        self.project(router='[router]\nbase_url = "http://localhost:1234/v1"\n')
        self.assertTrue(engines.router_local(config.load(self.dir).router))

    def test_the_treg_key_and_the_webhooks_can_never_be_named_as_a_routers_key(self):
        for name in ("TREG_TOKEN", "treg_token", "MARMALADE_SLACK_WEBHOOK"):
            self.assertIn(f"key_env cannot be {name}", self.stopped(f'[router]\nbase_url = "https://llm.example/v1"\nkey_env = "{name}"\n'))

    def test_the_routers_key_may_live_in_the_projects_env_file(self):
        Path(self.dir, ".env").write_text(f"{engines.ROUTER_KEY}={KEY}\nLLM_GATEWAY_KEY='{KEY}'\nOTHER_SECRET=nope\n", encoding="utf-8")
        self.assertEqual(config.load_env(self.dir), [engines.ROUTER_KEY])
        self.assertEqual(os.environ[engines.ROUTER_KEY], KEY)
        self.assertNotIn("LLM_GATEWAY_KEY", os.environ)                     # read only once the project names it
        self.project(router='[router]\nbase_url = "https://llm.example/v1"\nkey_env = "LLM_GATEWAY_KEY"\n')
        cfg = config.load(self.dir)
        self.assertEqual(engines.router_key(cfg.router), KEY)
        self.assertNotIn("OTHER_SECRET", os.environ)

    def test_a_key_in_the_shell_wins_over_the_file(self):
        os.environ[engines.ROUTER_KEY] = "from-the-shell"
        Path(self.dir, ".env").write_text(f"{engines.ROUTER_KEY}={KEY}\n", encoding="utf-8")
        self.assertEqual(config.load_env(self.dir), [])
        self.assertEqual(os.environ[engines.ROUTER_KEY], "from-the-shell")


class TheScan(OwnKey):
    def test_a_scan_on_a_router_key_alone_asks_stores_and_reports_with_no_treg_key(self):
        self.project()
        self.key()
        self.network()
        code, out, err = run("-C", self.dir, "scan")
        self.assertEqual(code, 0, out + err)
        self.assertIn("through openrouter.ai", out)
        self.assertIn("is a guess at", out)
        self.assertNotIn(KEY, out + err)
        rows = self.rows()
        self.assertEqual([(r["engine"], r["answered"], r["cost"]) for r in rows], [(MODEL, 1, 0.0123)] * 2)
        self.assertEqual(rows[0]["via"], {"model": "acme/model-1", "provider": "Acme Cloud", "search": True, "searches": 2})
        self.assertEqual(rows[0]["urls"], ["https://harbor.example/pricing", "https://reviews.example/note-apps"])
        self.assertEqual(rows[0]["brands"], ["Harbor Notes", "Quill Dock"])
        self.assertIsNone(rows[0]["grade"])
        self.assertEqual(len(self.sent), 2)
        self.assertEqual(self.body()["tools"][0]["type"], "openrouter:web_search")
        self.treg.assert_not_called()
        self.assertNotIn(KEY, Path(self.dir, config.DB).read_bytes().decode("utf-8", "replace"))
        code, out, err = run("-C", self.dir, "report")
        self.assertEqual(code, 0, out + err)
        page = Path(self.dir, "marmalade-report.html").read_text(encoding="utf-8")
        self.assertIn("acme/model-1 (API)", page)
        self.assertIn("How it is asked", page)
        self.assertIn("acme/model-1 (API) searched the web in 2 of 2 answers.", page)
        self.assertNotIn("ran into the length limit", page)
        self.assertNotIn(KEY, page)

    def test_the_report_says_when_answers_were_cut_short(self):
        self.project()
        self.key()
        cut = json.loads(json.dumps(CHAT))
        cut["choices"][0]["finish_reason"] = "length"
        self.network(cut)
        run("-C", self.dir, "scan", "--sample", "1")
        self.assertIs(self.rows()[0]["via"]["cut"], True)
        run("-C", self.dir, "report")
        self.assertIn("acme/model-1 (API) ran into the length limit in 1 of 1 answer, so those answers stop early.", Path(self.dir, "marmalade-report.html").read_text(encoding="utf-8"))

    def test_grading_goes_through_openrouter_when_there_is_no_treg_key(self):
        self.project(judge=True)
        self.key()
        self.network()
        code, out, err = run("-C", self.dir, "scan", "--sample", "1")
        self.assertEqual(code, 0, out + err)
        self.assertNotIn("not graded", out)
        graded = [r for r in self.sent if r.full_url == "https://openrouter.ai/api/alpha/decisions"]
        self.assertEqual(len(graded), 1)
        asked = json.loads(graded[0].data)
        self.assertEqual((asked["model"], sorted(asked)), (engines.JUDGE_MODEL, ["model", "questions", "state"]))
        self.assertEqual(graded[0].get_header("Authorization"), f"Bearer {KEY}")
        row, = self.rows()
        self.assertEqual((row["grade"]["model"], row["grade"]["recommended"], row["grade"]["mention"]["Harbor Notes"]), ("typesafe/jev-1.14", "Harbor Notes", 0.93))
        self.assertAlmostEqual(row["cost"], 0.0123 + 0.00004)
        self.treg.assert_not_called()

    def test_with_a_treg_key_grading_stays_on_treg(self):
        os.environ["TREG_TOKEN"] = "treg-key-for-tests"
        self.key()
        self.assertEqual(engines.judge_route({}), "treg")
        os.environ.pop("TREG_TOKEN")
        self.assertEqual(engines.judge_route({}), "router")
        self.assertIsNone(engines.judge_route({"base_url": "https://llm.example/v1", "key_env": engines.ROUTER_KEY}))     # only OpenRouter serves Jev
        os.environ.pop(engines.ROUTER_KEY)
        self.assertIsNone(engines.judge_route({}))

    def test_with_no_key_that_can_grade_the_scan_says_so_and_still_asks(self):
        self.project(judge=True, router='[router]\nbase_url = "https://llm.example/v1"\nkey_env = "LLM_GATEWAY_KEY"\n')
        self.key("LLM_GATEWAY_KEY")
        self.network()
        code, out, err = run("-C", self.dir, "scan", "--sample", "1")
        self.assertEqual(code, 0, out + err)
        self.assertIn(cli.NOT_GRADED, out)
        self.assertIn("through llm.example", out)
        row, = self.rows()
        self.assertEqual((row["answered"], row["grade"]), (1, None))
        self.assertEqual([r.full_url for r in self.sent], ["https://llm.example/v1/chat/completions"])

    def test_a_missing_router_key_stops_before_anything_is_asked(self):
        self.project()
        self.network()
        code, out, err = run("-C", self.dir, "scan")
        self.assertIn("OPENROUTER_API_KEY is not set, so nothing was asked. It is the key for openrouter.ai", str(code))
        self.assertEqual((self.sent, self.rows()), ([], []))

    def test_an_engine_asked_through_treg_still_needs_the_treg_key(self):
        self.project(names=("chatgpt", MODEL))
        self.key()
        self.network()
        code, out, err = run("-C", self.dir, "scan")
        self.assertIn("TREG_TOKEN is not set, so nothing was asked", str(code))
        self.assertEqual(self.sent, [])

    def test_a_refused_key_stops_the_scan_and_says_which_key(self):
        self.project()
        self.key()
        self.network((401, {"error": {"message": "User not found."}}, {}))
        code, out, err = run("-C", self.dir, "scan")
        self.assertNotEqual(code, 0)
        self.assertIn("openrouter.ai refused the key (401). Check OPENROUTER_API_KEY.", out + err + str(code))
        self.assertNotIn(KEY, out + err + str(code))
        self.assertEqual(len(self.sent), 1)                                 # the second question was never sent

    def test_the_price_line_counts_grading_through_treg(self):
        self.project(judge=True)
        self.key()
        os.environ["TREG_TOKEN"] = "treg-key-for-tests"
        code, out, err = run("-C", self.dir, "scan", "--dry-run")
        self.assertIn("through Treg and openrouter.ai", out)
        self.assertIn("through openrouter.ai", run("-C", self.dir, "scan", "--dry-run", "--no-judge")[1])

    def test_a_dry_run_prices_it_and_asks_nothing(self):
        self.project(names=("chatgpt", MODEL))
        self.network()
        code, out, err = run("-C", self.dir, "scan", "--dry-run")
        self.assertEqual(code, 0, out + err)
        self.assertIn("Treg and openrouter.ai", out)
        self.assertEqual(self.sent, [])

    def test_a_database_from_before_gains_the_column_and_keeps_its_rows(self):
        cfg, conn = demo.build(self.dir)
        before = conn.execute("select count(*) from answers").fetchone()[0]
        conn.execute("alter table answers drop column via")
        conn.execute("pragma user_version=3")
        conn.commit()
        conn.close()
        conn = config.db(self.dir)
        self.addCleanup(conn.close)
        self.assertIn("via", [c[1] for c in conn.execute("pragma table_info(answers)")])
        self.assertEqual(conn.execute("pragma user_version").fetchone()[0], config.SCHEMA_VERSION)
        self.assertEqual(conn.execute("select count(*) from answers").fetchone()[0], before)
        self.assertGreater(before, 0)


class TheReport(OwnKey):
    def test_the_report_says_how_each_engine_is_asked_and_keeps_the_kinds_apart(self):
        cfg, conn = demo.build(self.dir)
        self.addCleanup(conn.close)
        m = metrics.compute(conn, cfg, 30)
        lanes = {x["lane"]: x for x in m["lanes"]}
        self.assertEqual(set(lanes), {"app", "api"})                        # the demo asks five apps, and Perplexity and Claude through their APIs
        self.assertEqual(sum(x["answers"] for x in m["lanes"]), m["answers"])
        self.assertEqual({s["engine"]: s["surface"] for s in m["engines"]}["perplexity"], "api")
        code, out, err = run("-C", self.dir, "report")
        page = Path(self.dir, "marmalade-report.html").read_text(encoding="utf-8")
        for words in ("How it is asked", "An app answer is what a buyer sees in that product.", "App: named in", "API: named in"):
            self.assertIn(words, page)
        self.assertNotIn("searched the web in", page)                       # only a router's model reports its searches
        run("-C", self.dir, "report", "--md")
        self.assertIn("How it is asked", Path(self.dir, "marmalade-report.md").read_text(encoding="utf-8"))

    def test_a_router_declared_as_app_is_labelled_and_counted_as_an_app(self):
        self.key()
        self.network()
        self.project(names=(MODEL,), router='[router]\nsearch = false\nsurface = "app"\n')
        run("-C", self.dir, "scan")
        cfg, conn = config.load(self.dir), config.db(self.dir)
        self.addCleanup(conn.close)
        e = engines.ENGINES[MODEL]
        self.assertEqual((e["label"], e["surface"], e["router"]), ("acme/model-1", "app", True))
        m = metrics.compute(conn, cfg, 30)
        self.assertEqual(([x["lane"] for x in m["lanes"]], [s["surface"] for s in m["engines"]]), (["app"], ["app"]))
        run("-C", self.dir, "report")
        page = Path(self.dir, "marmalade-report.html").read_text(encoding="utf-8")
        self.assertIn("acme/model-1", page)
        self.assertNotIn("acme/model-1 (API)", page)

    def test_one_project_declared_as_app_does_not_relabel_the_next(self):
        self.project(router='[router]\nsurface = "app"\n')
        config.load(self.dir)
        self.assertEqual(engines.surface(MODEL), "app")
        self.assertEqual(engines.surface("perplexity"), "api")              # the built-in engines keep their own
        self.project()
        config.load(self.dir)
        self.assertEqual((engines.surface(MODEL), engines.ENGINES[MODEL]["label"]), ("api", "acme/model-1 (API)"))

    def test_one_kind_of_engine_needs_no_note(self):
        cfg, conn = demo.build(self.dir)
        self.addCleanup(conn.close)
        conn.execute("delete from answers where engine in ('perplexity', 'claude')")
        conn.commit()
        self.assertEqual([x["lane"] for x in metrics.compute(conn, cfg, 30)["lanes"]], ["app"])
        run("-C", self.dir, "report")
        self.assertNotIn("An app answer is what a buyer sees", Path(self.dir, "marmalade-report.html").read_text(encoding="utf-8"))


class TheFirstRun(OwnKey):
    def test_doctor_shows_the_router_and_asks_for_no_treg_key(self):
        self.project()
        code, out, err = run("-C", self.dir, "doctor")
        self.assertIn("Router: openrouter.ai, for api:acme/model-1: OPENROUTER_API_KEY is NOT SET. Put OPENROUTER_API_KEY=... in .env here.", out)
        self.assertIn("TREG_TOKEN: not set, and not needed to ask: none of your engines is asked through Treg.", out)
        self.assertIn("These are API answers, which differ from what the apps show", out)
        self.assertIn("through openrouter.ai", out)
        self.assertIn("`marmalade scan --sample 10`)", out)                 # the first look asks the project's own engine
        self.key()
        code, out, err = run("-C", self.dir, "doctor")
        self.assertIn("OPENROUTER_API_KEY is set. Each answer may search the web, up to 3 times.", out)
        self.assertNotIn(KEY, out + err)
        code, out, err = run("-C", self.dir, "doctor", "--json")
        d = json.loads(out)
        self.assertEqual((d["router"]["host"], d["router"]["key"], d["router"]["engines"], d["treg_needed"], d["keys_missing"]),
                         ("openrouter.ai", True, [MODEL], False, []))
        self.assertNotIn(KEY, out)

    def test_doctor_prints_a_declared_surface_instead_of_the_api_lines(self):
        self.project(router='[router]\nbase_url = "http://localhost:8787/v1"\nsearch = false\nsurface = "app"\n')
        out = run("-C", self.dir, "doctor")[1]
        self.assertIn('it runs on this machine, so it needs no key. surface = "app" is set under [router], so its answers are labelled as what the apps show', out)
        for words in ("These are API answers", "Web search is off", "(API)", "through Treg."):
            self.assertNotIn(words, out.replace("none of your engines is asked through Treg.", ""))
        self.assertEqual(json.loads(run("-C", self.dir, "doctor", "--json")[1])["router"]["surface"], "app")

    def test_doctor_says_when_nothing_can_grade_and_when_openrouter_does(self):
        self.project(judge=True, router='[router]\nbase_url = "https://llm.example/v1"\nkey_env = "LLM_GATEWAY_KEY"\n')
        self.key("LLM_GATEWAY_KEY")
        out = run("-C", self.dir, "doctor")[1]
        self.assertIn("Grading: NOT RUNNING", out)
        self.assertIn("Web search is not asked for here: turning it on is OpenRouter's own feature", out)
        self.project(judge=True)
        self.key()
        self.assertIn("Grading: Jev through openrouter.ai, on the key in OPENROUTER_API_KEY.", run("-C", self.dir, "doctor")[1])

    def test_doctor_is_unchanged_for_a_project_asked_through_treg(self):
        self.project(names=("chatgpt", "perplexity"))
        out = run("-C", self.dir, "doctor")[1]
        self.assertIn("TREG_TOKEN: NOT SET. Create a key at https://treg.to", out)
        self.assertIn("through Treg.", out)
        self.assertNotIn("Router:", out)
        self.assertIn("--engines chatgpt,overview,perplexity", out)

    def test_coding_agents_alone_need_no_key_and_go_on_ungraded(self):
        self.project(names=("claude_code",), judge=True)
        out = run("-C", self.dir, "doctor")[1]
        self.assertIn("TREG_TOKEN: not set, and not needed to ask", out)
        self.assertNotIn("Your Treg key.", run("-C", self.dir, "start", "--no-input")[1])
        priced = mcp.call_tool("price_scan", {}, self.dir)            # the agent tool says the same: not billed
        self.assertFalse(priced["paid"])
        self.assertIn("Not billed through Treg", priced["note"])
        ready = mock.patch.object(engines, "local_ready", lambda e="claude_code": True)
        ready.start()
        self.addCleanup(ready.stop)
        self.key()                                                          # an OpenRouter key can grade in its place
        out = run("-C", self.dir, "doctor")[1]
        self.assertIn("TREG_TOKEN: not set, and not needed to ask", out)
        self.assertIn("Grading: Jev through openrouter.ai, on the key in OPENROUTER_API_KEY. `judge = false` under [scan] turns it off.", out)
        self.assertNotIn("Your Treg key.", run("-C", self.dir, "start", "--no-input")[1])

    def test_a_scheduled_run_on_github_is_handed_the_routers_key(self):
        self.assertIn("OPENROUTER_API_KEY: ${{ secrets.OPENROUTER_API_KEY }}", schedule.github_workflow())

    def test_status_points_at_the_key_that_is_missing(self):
        self.project()
        code, out, err = run("-C", self.dir, "status")
        self.assertIn("Next: put OPENROUTER_API_KEY=... in .env here.", out)
        self.assertNotIn("Treg key", out)
        cfg, conn = config.load(self.dir), config.db(self.dir)
        self.addCleanup(conn.close)
        self.assertEqual(services.status_data(cfg, conn)["keys_missing"], [engines.ROUTER_KEY])
        self.key()
        self.assertIn("Next: `marmalade start` prices a first look", run("-C", self.dir, "status")[1])
        step = services.status_data(cfg, conn)["next"]
        self.assertEqual((step["command"], step["through"]), ("marmalade scan --sample 10", "openrouter.ai"))
        self.project(names=("chatgpt", MODEL))
        self.assertIn("Next: `marmalade paste` gives your questions", run("-C", self.dir, "status")[1])      # no key: the free way first

    def test_the_first_look_follows_the_projects_own_engines(self):
        self.project(names=(MODEL, "claude_code"))
        cfg = config.load(self.dir)
        self.assertEqual((build.first_look(cfg), build.first_look_command(cfg)), ([MODEL, "claude_code"], "marmalade scan --sample 10"))
        self.project(names=("gemini", MODEL))
        cfg = config.load(self.dir)
        self.assertEqual(build.first_look(cfg), list(build.FIRST_LOOK))
        self.assertEqual(build.first_look_command(cfg), "marmalade scan --sample 10 --engines chatgpt,overview,perplexity")

    def test_start_asks_for_no_treg_key_when_no_engine_needs_one(self):
        self.project()
        self.key()
        self.network()
        code, out, err = run("-C", self.dir, "start", "--no-input")
        self.assertEqual(code, 0, out + err)
        self.assertNotIn("Your Treg key", out)
        self.assertIn("Step 3 of 3", out)
        self.assertIn("A first look asks 2 questions on acme/model-1 (API): 2 answers", out)
        self.assertIn("through openrouter.ai", out)
        self.assertIn("scan --sample 10\n", out)
        self.assertEqual(self.sent, [])                                     # a script is told the command; nothing is asked or spent

    def test_start_says_what_this_machine_already_has_and_sets_nothing_up(self):
        here = mock.patch.object(engines, "local_ready", lambda e="claude_code": e == "codex")
        here.start()
        self.addCleanup(here.stop)
        fresh = str(Path(self.dir, "new"))
        self.key()
        code, out, err = run("-C", fresh, "start", "harbor.example", "--no-input")
        self.assertIn("This machine also has an OpenRouter key (OPENROUTER_API_KEY). Marmalade can ask through that with no Treg key:", out)
        self.assertIn("docs/own-key.md", out)
        self.assertIn("a Treg key asks ChatGPT", out)                       # the Treg route is still there, after the one that needs no key
        self.assertLess(out.index("Start with Codex, which is on this machine"), out.index("a Treg key asks ChatGPT"))
        self.assertFalse(Path(fresh, config.CONFIG).exists())
        self.assertNotIn(KEY, out + err)
        os.environ.pop(engines.ROUTER_KEY)
        nothing = mock.patch.object(engines, "local_ready", lambda e="claude_code": False)
        nothing.start()
        self.addCleanup(nothing.stop)
        self.assertNotIn("This machine also has", run("-C", fresh, "start", "harbor.example", "--no-input")[1])

    def test_cost_prices_a_routers_model_and_says_who_is_paid(self):
        code, out, err = run("cost", "--engines", f"chatgpt,{MODEL}", "--questions", "10")
        self.assertEqual(code, 0, out + err)
        self.assertIn(f"about ${10 * (engines.ENGINES['chatgpt']['est'] + engines.ROUTER_EST):,.2f} a scan", out)
        self.assertIn("paid to Treg and openrouter.ai for the calls", out)

    def test_the_guides_cover_it(self):
        root = Path(__file__).resolve().parent.parent
        guide = (root / "docs" / "own-key.md").read_text(encoding="utf-8")
        for words in ("an API answer is not the app's answer", "OPENROUTER_API_KEY", "[router]", "What still needs a Treg key", "has no such limit"):
            self.assertIn(words, guide)
        for name in ("README.md", "docs/README.md", "docs/engines.md", "docs/configuration.md", "docs/faq.md", "SECURITY.md", "PRIVACY.md", "llms.txt"):
            self.assertIn("own-key.md" if name not in ("SECURITY.md", "PRIVACY.md") else "router", (root / name).read_text(encoding="utf-8"), name)
        self.assertIn("api:MODEL", cli.ENGINE_LIST)


if __name__ == "__main__":
    unittest.main()
