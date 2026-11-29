"""Agent analytics from server logs: every log format, every kind of AI request, the store, and hostile lines.
Nothing here touches the network: every log is a file written to a temporary folder."""
try:
    import tidy  # noqa: F401  (the run's temporary folders are removed when it ends)
except ImportError:                     # run as tests.test_x from the top folder
    from tests import tidy  # noqa: F401
import datetime
import gzip
import json
import tempfile
import time
import unittest
from pathlib import Path

from marmalade import config, traffic

BROWSER = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
GPTBOT = "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko); compatible; GPTBot/1.1; +https://openai.com/gptbot"
CHATGPT_USER = "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko); compatible; ChatGPT-User/1.0; +https://openai.com/bot"
SEARCHBOT = "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko); compatible; OAI-SearchBot/1.0; +https://openai.com/searchbot"
CLAUDEBOT = "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko; compatible; ClaudeBot/1.0; +claudebot@anthropic.com)"
CLAUDE_USER = "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko; compatible; Claude-User/1.0; +Claude-User@anthropic.com)"
PERPLEXITYBOT = "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko; compatible; PerplexityBot/1.0; +https://perplexity.ai/perplexitybot)"
CCBOT = "CCBot/2.0 (https://commoncrawl.org/faq/)"
GOOGLEBOT = "Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)"
BINGBOT = "Mozilla/5.0 (compatible; bingbot/2.0; +http://www.bing.com/bingbot.htm)"
APPLEBOT = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_5) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/13.1.1 Safari/605.1.15 (Applebot/0.1; +http://www.apple.com/go/applebot)"

NOON = datetime.datetime(2026, 11, 26, 12, tzinfo=datetime.UTC)
TODAY = datetime.date(2026, 11, 26)


def line(path, ua="-", ref="-", status=200, when="26/Nov/2026:10:00:00 +0000"):
    """One request in the combined log format, as nginx and Apache write it."""
    return f'203.0.113.7 - - [{when}] "GET {path} HTTP/1.1" {status} 512 "{ref}" "{ua}"\n'


def rec(path="/", agent="", referrer="", query="", status=200, day="2026-11-26"):
    return {"day": day, "path": path, "status": status, "referrer": referrer, "agent": agent, "query": query}


class Folder(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)

    def write(self, name, text, packed=False):
        data = text.encode("utf-8") if isinstance(text, str) else text
        path = self.dir / name
        path.write_bytes(gzip.compress(data) if packed else data)
        return path

    def records(self, name, text, packed=False):
        return list(traffic.read(self.write(name, text, packed)))


class Formats(Folder):
    def test_combined(self):
        got = self.records("access.log", line("/pricing?plan=pro", BROWSER, "https://chatgpt.com/")
                           + line("/docs/setup", GPTBOT, status=404))
        self.assertEqual(got, [rec("/pricing", BROWSER, "https://chatgpt.com/", "plan=pro"),
                               rec("/docs/setup", GPTBOT, status=404)])

    def test_common(self):
        got = self.records("access.log", '198.51.100.4 - frank [26/Nov/2026:10:00:00 +0000] "GET /about HTTP/1.0" 200 2326\n')
        self.assertEqual(got, [rec("/about")])

    def test_days_are_utc(self):
        got = self.records("access.log", line("/a", when="26/Nov/2026:23:30:00 -0500") + line("/b", when="27/Nov/2026:01:00:00 +0200"))
        self.assertEqual([r["day"] for r in got], ["2026-11-27", "2026-11-26"])

    def test_paths(self):
        long = "/" + "x" * 400
        got = self.records("access.log", line("https://example.com/a/b?x=1#top") + line("https://example.com?y=2") + line(long + "?q=1"))
        self.assertEqual([(r["path"], r["query"]) for r in got[:2]], [("/a/b", "x=1"), ("/", "y=2")])
        self.assertEqual((len(got[2]["path"]), got[2]["query"]), (300, "q=1"))

    def test_odd_but_valid_lines(self):
        apache = '203.0.113.7 - - [26/Nov/2026:10:00:00 +0000] "GET /a\\"b HTTP/1.1" 200 5 "-" "Mozilla/5.0 \\"x\\" ClaudeBot/1.0"\n'
        syslog = "Nov 26 10:00:00 web1 nginx[812]: " + line("/from-syslog", CCBOT)
        vhost = "example.com:443 " + line("/vhost")
        got = self.records("access.log", apache + syslog + vhost)
        self.assertEqual([r["path"] for r in got], ['/a\\"b', "/from-syslog", "/vhost"])
        self.assertEqual(traffic.classify(got[0])[1], "ClaudeBot")
        self.assertEqual(traffic.classify(got[1])[1], "CCBot")

    def test_json_vercel(self):
        ms = int(datetime.datetime(2026, 11, 26, 23, 59, 59, 999000, tzinfo=datetime.UTC).timestamp() * 1000)
        drain = {"id": "1", "source": "edge", "host": "example.com", "timestamp": ms, "path": "/api/handler", "statusCode": 200,
                 "proxy": {"timestamp": ms, "method": "GET", "host": "example.com", "path": "/guides/setup?ref=x",
                           "userAgent": [CLAUDE_USER], "referer": "", "statusCode": 304, "clientIp": "203.0.113.9"}}
        got = self.records("drain.json", json.dumps(drain) + "\n")
        self.assertEqual(got, [rec("/guides/setup", CLAUDE_USER, query="ref=x", status=304)])
        self.assertEqual(traffic.classify(got[0]), ("bot", "Claude-User", "Anthropic", "answer"))

    def test_json_cloudflare(self):
        ns = int(NOON.timestamp()) * 10**9
        rows = [{"ClientRequestHost": "example.com", "ClientRequestMethod": "GET", "ClientRequestURI": "/compare?utm_source=chatgpt.com",
                 "ClientRequestUserAgent": BROWSER, "ClientRequestReferer": "", "EdgeResponseStatus": 200, "EdgeStartTimestamp": ns},
                {"ClientRequestPath": "/blog", "ClientRequestUserAgent": PERPLEXITYBOT, "EdgeResponseStatus": 503,
                 "EdgeStartTimestamp": "2026-11-26T10:00:00Z"},
                {"ClientRequestURI": "/feed", "ClientRequestUserAgent": GPTBOT, "EdgeResponseStatus": 200, "EdgeStartTimestamp": int(NOON.timestamp())}]
        got = self.records("logpush.json", "\n".join(json.dumps(r) for r in rows))
        self.assertEqual(got, [rec("/compare", BROWSER, query="utm_source=chatgpt.com"), rec("/blog", PERPLEXITYBOT, status=503), rec("/feed", GPTBOT)])
        self.assertEqual([traffic.classify(r) for r in got],
                         [("referral", "ChatGPT"), ("bot", "PerplexityBot", "Perplexity", "search"), ("bot", "GPTBot", "OpenAI", "training")])

    def test_json_other_shapes(self):
        netlify = {"timestamp": "2026-11-26T10:00:00.000Z", "url": "/blog", "user_agent": BROWSER,
                   "referrer": "https://www.perplexity.ai/search/x", "status_code": 200, "log_type": "traffic"}
        caddy = {"level": "info", "ts": NOON.timestamp() + 0.52, "logger": "http.log.access", "status": 200,
                 "request": {"method": "GET", "host": "example.com", "uri": "/feed?x=1", "headers": {"User-Agent": [SEARCHBOT], "Accept": ["*/*"]}}}
        nginx = {"time_local": "26/Nov/2026:10:00:00 +0000", "request": "GET /team HTTP/1.1", "status": "503", "http_referer": "-", "http_user_agent": CCBOT}
        google = {"timestamp": "2026-11-26T10:00:00.123456789Z", "httpRequest": {"requestMethod": "GET", "requestUrl": "https://example.com/jobs?x=1",
                                                                                  "status": 200, "userAgent": BROWSER, "referer": "https://gemini.google.com/"}}
        got = self.records("mixed.jsonl", "\n".join(json.dumps(o) for o in (netlify, caddy, nginx, google)))
        self.assertEqual(got, [rec("/blog", BROWSER, "https://www.perplexity.ai/search/x"), rec("/feed", SEARCHBOT, query="x=1"),
                               rec("/team", CCBOT, status=503), rec("/jobs", BROWSER, "https://gemini.google.com/", "x=1")])

    def test_csv(self):
        got = self.records("export.csv", "timestamp,path,user_agent,referer,status\n"
                                         '2026-11-26T10:00:00Z,/pricing?utm_source=perplexity.ai,"Mozilla/5.0 (X11; Linux x86_64) (KHTML, like Gecko)",,200\n'
                                         f"{int(NOON.timestamp())},/robots.txt,Mozilla/5.0 (compatible; Bytespider),-,200\n"
                                         'not,a,"broken\n')
        self.assertEqual(got, [rec("/pricing", "Mozilla/5.0 (X11; Linux x86_64) (KHTML, like Gecko)", query="utm_source=perplexity.ai"),
                               rec("/robots.txt", "Mozilla/5.0 (compatible; Bytespider)")])
        spaced = self.records("dashboard.csv", "Time,Request URI,User Agent,Referer,Status Code\n"
                                              f'2026-11-26 10:00:00,/a?b=1,"{GPTBOT}",https://example.com/,404\n')
        self.assertEqual(spaced, [rec("/a", GPTBOT, "https://example.com/", "b=1", 404)])

    def test_gzip(self):
        text = line("/pricing", GPTBOT) + line("/blog", BROWSER, "https://claude.ai/")
        plain = self.records("access.log", text)
        self.assertEqual(len(plain), 2)
        self.assertEqual(self.records("access.log.2.gz", text, packed=True), plain)
        self.assertEqual(self.records("access.log.1", text, packed=True), plain)          # rotated without a .gz name

    def test_gzip_cut_short(self):
        text = "".join(line(f"/p/{i}", GPTBOT) for i in range(3000))
        whole = self.write("full.gz", text, packed=True).read_bytes()
        got = list(traffic.read(self.write("cut.gz", whole[: len(whole) // 2])))
        self.assertTrue(0 < len(got) < 3000, len(got))
        self.assertEqual([r["path"] for r in got], [f"/p/{i}" for i in range(len(got))])

    def test_unparseable_lines_skipped(self):
        junk = ["garbage", '{"broken": ', '{"path": "/no-time"}', '{"timestamp": "2026-11-26T10:00:00Z"}', "[1, 2, 3]",
                '203.0.113.7 - - [26/Nov/2026:10:00:00 +0000] "-" 400 0 "-" "-"',
                '203.0.113.7 - - [26/Nov/2026:10:00:00 +0000] "\\x16\\x03\\x01" 400 0 "-" "-"',
                '203.0.113.7 - - [26/Nov/2026:10:00:00 +0000] "OPTIONS * HTTP/1.1" 200 0 "-" "-"',
                '203.0.113.7 - - [not a time] "GET / HTTP/1.1" 200 1 "-" "-"', "", "   "]
        data = "\n".join(junk).encode() + b"\n" + line("/ok", GPTBOT).encode() + b'203.0.113.7 - - [26/Nov/2026:10:00:00 +0000] "GET /bytes HTTP/1.1" 200 1 "-" "x\xff\xfe"\n'
        got = list(traffic.read(self.write("junk.log", data)))
        self.assertEqual([r["path"] for r in got], ["/ok", "/bytes"])
        self.assertEqual(got[1]["agent"], "x" + "\N{REPLACEMENT CHARACTER}" * 2)       # bytes that are not UTF-8 are replaced, not fatal

    def test_csv_line_later_in_a_log_is_not_a_header(self):
        got = self.records("access.log", line("/a") + "timestamp,path,user_agent\n" + line("/b"))
        self.assertEqual([r["path"] for r in got], ["/a", "/b"])

    def test_paths_argument(self):
        path = self.write("access.log", line("/a"))
        self.assertEqual(len(list(traffic.read(str(path)))), 1)                   # one path, not a list of characters
        self.assertEqual(len(list(traffic.read([path, path, str(path)]))), 1)      # the same file twice is read once
        with self.assertRaises(FileNotFoundError):
            list(traffic.read([self.dir / "missing.log"]))

    def test_overlong_line_skipped(self):
        got = self.records("access.log", line("/before") + "x" * 1_100_000 + "\n" + line("/after"))
        self.assertEqual([r["path"] for r in got], ["/before", "/after"])


class Classify(unittest.TestCase):
    def test_every_bot_is_found_by_its_own_name(self):
        for sub, name, owner, purpose in traffic.BOTS:
            self.assertEqual(traffic.classify(rec(agent=f"Mozilla/5.0 (compatible; {sub}/1.0)")), ("bot", name, owner, purpose), sub)
        self.assertEqual({b[3] for b in traffic.BOTS}, set(traffic.PURPOSES))

    def test_purposes(self):
        purpose = lambda ua: traffic.classify(rec(agent=ua))[3]
        for ua in (CHATGPT_USER, CLAUDE_USER, "Perplexity-User/1.0", "MistralAI-User/1.0", "DuckAssistBot/1.2"):
            self.assertEqual(purpose(ua), "answer", ua)
        for ua in (SEARCHBOT, "Claude-SearchBot/1.0", PERPLEXITYBOT):
            self.assertEqual(purpose(ua), "search", ua)
        for ua in (GPTBOT, CLAUDEBOT, "anthropic-ai", CCBOT, "Bytespider", "Amazonbot/0.1", "meta-externalagent/1.1", "cohere-ai"):
            self.assertEqual(purpose(ua), "training", ua)

    def test_names_inside_names_and_case(self):
        self.assertEqual(traffic.classify(rec(agent="Claude-SearchBot/1.0 (ClaudeBot compatible)"))[1], "Claude-SearchBot")
        self.assertEqual(traffic.classify(rec(agent="Claude-User/1.0; ClaudeBot"))[1], "Claude-User")
        self.assertEqual(traffic.classify(rec(agent="mozilla/5.0 (compatible; gptbot/1.1)"))[1], "GPTBot")

    def test_ordinary_crawlers_are_not_ai_agents(self):
        for ua in (GOOGLEBOT, BINGBOT, APPLEBOT, BROWSER, ""):
            self.assertIsNone(traffic.classify(rec(agent=ua)), ua)

    def test_referrers(self):
        cases = {"https://chatgpt.com/": "ChatGPT", "https://chat.openai.com/c/abc": "ChatGPT", "https://www.perplexity.ai/search/abc": "Perplexity",
                 "https://gemini.google.com/app": "Gemini", "https://bard.google.com/": "Gemini", "https://copilot.microsoft.com/": "Copilot",
                 "https://claude.ai/chat/1": "Claude", "https://chat.mistral.ai/chat": "Mistral", "https://chat.deepseek.com/": "DeepSeek",
                 "https://grok.com/": "Grok", "https://www.meta.ai/": "Meta AI", "https://you.com/search?q=x": "You.com",
                 "https://www.phind.com/search": "Phind", "HTTPS://WWW.CHATGPT.COM/": "ChatGPT", "https://user@claude.ai:443/x": "Claude",
                 "https://www.google.com/": None, "https://notchatgpt.com/": None, "https://chatgpt.com.example.net/": None,
                 "https://example.com/?ref=chatgpt.com": None, "https://openai.com/": None, "-": None}
        for ref, want in cases.items():
            got = traffic.classify(rec(agent=BROWSER, referrer=ref))
            self.assertEqual(got, ("referral", want) if want else None, ref)

    def test_utm_source(self):
        cases = {"utm_source=chatgpt.com": "ChatGPT", "a=1&utm_source=perplexity.ai": "Perplexity", "UTM_SOURCE=ChatGPT.com": "ChatGPT",
                 "utm_source=www.perplexity.ai&utm_medium=x": "Perplexity", "utm_source=https%3A%2F%2Fclaude.ai%2F": "Claude",
                 "utm_source=newsletter": None, "utm_medium=chatgpt.com": None, "": None}
        for query, want in cases.items():
            got = traffic.classify(rec(agent=BROWSER, query=query))
            self.assertEqual(got, ("referral", want) if want else None, query)
        self.assertEqual(traffic.classify(rec(referrer="https://example.com/", query="utm_source=chatgpt.com")), ("referral", "ChatGPT"))
        self.assertEqual(traffic.classify(rec(referrer="https://www.perplexity.ai/", query="utm_source=chatgpt.com")), ("referral", "Perplexity"))

    def test_a_redirect_is_not_a_second_visit(self):
        hops = [rec("/pricing", BROWSER, "https://chatgpt.com/", status=301), rec("/pricing/", BROWSER, "https://chatgpt.com/"),
                rec("/old", BROWSER, "https://chatgpt.com/", status=304)]
        self.assertEqual(traffic.tally(hops), [("2026-11-26", "referral", "ChatGPT", "/old", 1, 0),
                                               ("2026-11-26", "referral", "ChatGPT", "/pricing/", 1, 0)])

    def test_parts_of_a_page_are_not_visits(self):
        self.assertIsNone(traffic.classify(rec("/static/app.css", BROWSER, "https://chatgpt.com/")))
        self.assertIsNone(traffic.classify(rec("/img/logo.PNG", BROWSER, "https://chatgpt.com/")))
        self.assertEqual(traffic.classify(rec("/whitepaper.pdf", BROWSER, "https://chatgpt.com/")), ("referral", "ChatGPT"))
        self.assertEqual(traffic.classify(rec("/img/logo.png", GPTBOT))[1], "GPTBot")          # an agent fetching an image still counts


class Tally(unittest.TestCase):
    def test_counts_and_errors(self):
        records = [rec("/a", GPTBOT, status=s) for s in (200, 404, 500, 301, None)]
        records += [rec("/a", BROWSER, "https://chatgpt.com/", status=404), rec("/a", GPTBOT, day="2026-11-25"),
                    rec("/a", BROWSER, "https://www.google.com/"), rec("/a", GOOGLEBOT)]
        self.assertEqual(traffic.tally(records), [("2026-11-25", "bot", "GPTBot", "/a", 1, 0), ("2026-11-26", "bot", "GPTBot", "/a", 5, 2),
                                                  ("2026-11-26", "referral", "ChatGPT", "/a", 1, 1)])

    def test_tally_streams(self):
        self.assertEqual(traffic.tally(iter([rec("/a", GPTBOT)] * 3)), [("2026-11-26", "bot", "GPTBot", "/a", 3, 0)])


LOG = (line("/pricing", GPTBOT) * 3 + line("/old", GPTBOT, status=404) * 2 + line("/pricing", CLAUDEBOT)
       + line("/pricing", CHATGPT_USER) * 2 + line("/blog", SEARCHBOT)
       + line("/pricing", BROWSER, "https://chatgpt.com/") * 2 + line("/compare?utm_source=chatgpt.com", BROWSER, status=404)
       + line("/blog", BROWSER, "https://www.perplexity.ai/") + line("/pricing", BROWSER, "https://www.google.com/") * 5
       + line("/pricing", GOOGLEBOT) * 4 + line("/docs", GPTBOT, when="20/Nov/2026:08:00:00 +0000")
       + line("/ancient", GPTBOT, when="01/Oct/2026:08:00:00 +0000"))


class Store(Folder):
    def setUp(self):
        super().setUp()
        self.conn = config.db(self.dir)
        self.addCleanup(self.conn.close)

    def totals(self):
        return tuple(self.conn.execute("select count(*), sum(hits), sum(errors) from traffic").fetchone())

    def test_save_twice_gives_the_same_totals(self):
        path = self.write("access.log", LOG)
        self.assertEqual(traffic.save(self.conn, traffic.tally(traffic.read(path))), 3)
        first, report = self.totals(), traffic.summary(self.conn, today=TODAY)
        self.assertEqual(first, (10, 15, 3))
        self.assertEqual(traffic.save(self.conn, traffic.tally(traffic.read(path))), 3)
        self.assertEqual(self.totals(), first)
        self.assertEqual(traffic.summary(self.conn, today=TODAY), report)

    def test_a_later_import_adds_to_a_day_and_never_shrinks_it(self):
        traffic.save(self.conn, traffic.tally(traffic.read(self.write("access.log", LOG))))
        before = dict(self.conn.execute("select day, sum(hits) from traffic group by day").fetchall())
        later = line("/new", GPTBOT, when="26/Nov/2026:18:00:00 +0000")
        self.assertEqual(traffic.save(self.conn, traffic.tally(traffic.read(self.write("today.log", later)))), 1)
        days = dict(self.conn.execute("select day, sum(hits) from traffic group by day").fetchall())
        self.assertEqual(days, dict(before, **{"2026-11-26": before["2026-11-26"] + 1}))

    def test_rotated_logs_never_lose_part_of_a_day(self):
        hours = lambda day, a, b: "".join(line("/pricing", GPTBOT, when=f"{day}/Nov/2026:{h:02d}:30:00 +0000") for h in range(a, b))
        old = self.write("access.log.2.gz", hours(22, 6, 24) + hours(23, 0, 6), packed=True)
        mid = self.write("access.log.1", hours(23, 6, 24) + hours(24, 0, 6))
        traffic.save(self.conn, traffic.tally(traffic.read([old, mid])))      # Tuesday: Monday is whole
        monday = lambda: self.conn.execute("select sum(hits) from traffic where day = '2026-11-23'").fetchone()[0]
        self.assertEqual(monday(), 24)
        mid2 = self.write("access.log.2.gz.next", hours(23, 6, 24) + hours(24, 0, 6), packed=True)
        new = self.write("access.log.1.next", hours(24, 6, 24) + hours(25, 0, 6))
        traffic.save(self.conn, traffic.tally(traffic.read([mid2, new])))     # Wednesday: Monday's first hours are gone
        self.assertEqual(monday(), 24)

    def test_rows_with_the_same_key_add_up(self):
        row = ("2026-11-26", "bot", "GPTBot", "/a", 2, 1)
        traffic.save(self.conn, [row, row])
        self.assertEqual(self.totals(), (1, 4, 2))

    def test_a_failed_save_changes_nothing(self):
        traffic.save(self.conn, [("2026-11-26", "bot", "GPTBot", "/a", 2, 1)])
        with self.assertRaises(ValueError):
            traffic.save(self.conn, [("2026-11-26", "bot", "GPTBot", "/b", "many", 0)])
        self.assertEqual(self.totals(), (1, 2, 1))

    def test_summary_on_an_empty_database(self):
        empty = {"from": "2026-11-20", "to": "2026-11-26", "days_with_data": 0, "bot_hits": 0, "referrals": 0, "bots": [],
                 "answer_fetches": 0, "top_pages": [], "assistants": [], "landing": [], "broken": []}
        self.assertEqual(traffic.summary(self.conn, days=7, today=TODAY), empty)       # no traffic table yet
        self.assertEqual(traffic.save(self.conn, []), 0)
        self.assertEqual(traffic.summary(self.conn, days=7, today=TODAY), empty)       # the table, with nothing in it
        self.assertEqual(traffic.summary(self.conn, days=7, today="2026-11-26"), empty)
        out = traffic.text(empty)
        for words in ("No requests from AI bots", "combined", "JSON lines", "CSV", "gzipped"):
            self.assertIn(words, out)
        self.assertTrue(all(len(x) <= 100 for x in out.splitlines()))

    def test_summary(self):
        traffic.save(self.conn, traffic.tally(traffic.read(self.write("access.log", LOG))))
        s = traffic.summary(self.conn, days=30, today=TODAY)
        self.assertEqual((s["from"], s["to"], s["days_with_data"]), ("2026-10-28", "2026-11-26", 2))
        self.assertEqual((s["bot_hits"], s["referrals"], s["answer_fetches"]), (10, 4, 2))
        self.assertEqual(s["bots"], [{"name": "GPTBot", "owner": "OpenAI", "purpose": "training", "hits": 6, "errors": 2, "pages": 3},
                                     {"name": "ChatGPT-User", "owner": "OpenAI", "purpose": "answer", "hits": 2, "errors": 0, "pages": 1},
                                     {"name": "ClaudeBot", "owner": "Anthropic", "purpose": "training", "hits": 1, "errors": 0, "pages": 1},
                                     {"name": "OAI-SearchBot", "owner": "OpenAI", "purpose": "search", "hits": 1, "errors": 0, "pages": 1}])
        self.assertEqual(s["top_pages"], [{"path": "/pricing", "hits": 6, "bots": ["GPTBot", "ChatGPT-User", "ClaudeBot"]},
                                          {"path": "/old", "hits": 2, "bots": ["GPTBot"]}, {"path": "/blog", "hits": 1, "bots": ["OAI-SearchBot"]},
                                          {"path": "/docs", "hits": 1, "bots": ["GPTBot"]}])
        self.assertEqual(s["assistants"], [{"name": "ChatGPT", "visits": 3}, {"name": "Perplexity", "visits": 1}])
        self.assertEqual(s["landing"], [{"path": "/pricing", "visits": 2, "assistants": ["ChatGPT"], "errors": 0},
                                        {"path": "/blog", "visits": 1, "assistants": ["Perplexity"], "errors": 0},
                                        {"path": "/compare", "visits": 1, "assistants": ["ChatGPT"], "errors": 1}])
        self.assertEqual(s["broken"], [{"path": "/old", "errors": 2, "bots": ["GPTBot"]}])
        self.assertEqual(traffic.summary(self.conn, days=1, today=TODAY)["bot_hits"], 9)   # 20 November falls outside one day

    def test_text(self):
        long = "/" + "deep/" * 60
        traffic.save(self.conn, traffic.tally(traffic.read(self.write("access.log", LOG + line(long, GPTBOT, status=500)
                                                                       + line(long, BROWSER, "https://claude.ai/")))))
        out = traffic.text(traffic.summary(self.conn, today=TODAY))
        for words in ("AI bots made 11 requests: 2 fetched live", "People arrived from AI answers 5 times: ChatGPT 3, Claude 1, Perplexity 1.",
                      "GPTBot", "/old", "(1 got an error)", "can be faked"):
            self.assertIn(words, out)
        self.assertTrue(all(len(x) <= 100 for x in out.splitlines()), out)


class Hostile(Folder):
    def test_long_hostile_lines_parse_fast(self):
        head = "203.0.113.7 - - [26/Nov/2026:10:00:00 +0000] "
        shapes = {
            "brackets": "[" * 200_000,
            "quotes": '"' * 200_000,
            "open quote": head + '"' + "a" * 200_000,
            "escaped quotes": head + '"' + '\\"' * 100_000,
            "many times": '[26/Nov/2026:10:00:00 +0000] "x" 200 ' * 5_500,
            "open referrer": head + '"GET / HTTP/1.1" 200 1 "' + "a\\" * 100_000,
            "dates": "[1" * 100_000,
            "spaces": " " * 200_000 + "x",
            "nested json": '{"a":' + "[" * 200_000,
            "many keys": "{" + ",".join(f'"k{i}":1' for i in range(25_000)) + "}",
            "csv header": "a," * 100_000,
            "long agent": head + '"GET / HTTP/1.1" 200 1 "-" "' + "GPT " * 50_000 + '"',
            "long path": head + '"GET /' + "a?" * 100_000 + ' HTTP/1.1" 200 1 "-" "-"',
        }
        for i, (name, hostile) in enumerate(shapes.items()):
            self.assertGreaterEqual(len(hostile), 200_000, name)
            path = self.write(f"{i}.log", hostile + "\n" + line("/after", GPTBOT))
            start = time.perf_counter()
            got = list(traffic.read(path))
            self.assertLess(time.perf_counter() - start, 0.5, name)
            self.assertEqual(got[-1]["path"], "/after", name)                     # the next line still reads

    def test_hostile_record_classifies_fast(self):
        start = time.perf_counter()
        got = traffic.classify(rec("/", "x" * 200_000, "https://" + "a." * 100_000 + "chatgpt.com/", "utm_source=" + "&" * 200_000))
        self.assertLess(time.perf_counter() - start, 0.5)
        self.assertEqual(got, ("referral", "ChatGPT"))                         # a deep subdomain of chatgpt.com is still chatgpt.com
        start = time.perf_counter()
        got = traffic.classify(rec("/", "x" * 200_000, "https://" + "a." * 100_000 + "example.com/", "utm_source=" + "&" * 200_000))
        self.assertLess(time.perf_counter() - start, 0.5)
        self.assertIsNone(got)


if __name__ == "__main__":
    unittest.main()
