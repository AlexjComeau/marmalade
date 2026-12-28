"""Agent analytics from server logs: every log format, every kind of AI request, the store, and hostile lines.
Nothing here touches the network: every log is a file written to a temporary folder."""
try:
    import tidy  # noqa: F401  (the run's temporary folders are removed when it ends)
except ImportError:                     # run as tests.test_x from the top folder
    from tests import tidy  # noqa: F401
import calendar
import contextlib
import datetime
import gzip
import io
import json
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from marmalade import cli, config, traffic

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
        """The records read, without the client address: the Address tests check that."""
        return [{k: v for k, v in r.items() if k != "ip"} for r in traffic.read(self.write(name, text, packed))]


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

    def test_iis(self):
        plus = lambda ua: ua.replace(" ", "+")               # IIS writes a space inside a value as "+"
        start = "#Software: Microsoft Internet Information Services 10.0\n#Version: 1.0\n#Date: 2026-11-26 10:00:00\n"
        fields = ("#Fields: date time s-ip cs-method cs-uri-stem cs-uri-query s-port cs-username c-ip cs(User-Agent) cs(Referer) "
                  "sc-status sc-substatus sc-win32-status time-taken\n")
        rows = (f"2026-11-26 10:00:01 10.0.0.4 GET /pricing plan=pro 443 - 203.0.113.7 {plus(BROWSER)} https://chatgpt.com/ 200 0 0 15\n"
                f"2026-11-26 10:00:02 10.0.0.4 GET /docs/setup - 443 - 203.0.113.8 {plus(GPTBOT)} - 404 0 2 3\n"
                "2026-11-26 10:00:03 10.0.0.4 GET /cut-short\n")
        # IIS writes the header again when it restarts, and the fields can have changed by then
        again = f"#Fields: date time c-ip cs-uri-stem sc-status cs(User-Agent)\n2026-11-27 00:00:01 203.0.113.9 /blog 200 {plus(CLAUDEBOT)}\n"
        text = start + fields + rows + start + again
        got = self.records("u_ex261126.log", text)
        self.assertEqual(got, [rec("/pricing", plus(BROWSER), "https://chatgpt.com/", "plan=pro"),
                               rec("/docs/setup", plus(GPTBOT), status=404), rec("/blog", plus(CLAUDEBOT), day="2026-11-27")])
        self.assertEqual(sorted(traffic.tally(traffic.read(self.write("u_ex.log", text)))),
                         [("2026-11-26", "bot", "GPTBot", "/docs/setup", 1, 1, 0, 0), ("2026-11-26", "referral", "ChatGPT", "/pricing", 1, 0, 0, 0),
                          ("2026-11-27", "bot", "ClaudeBot", "/blog", 1, 0, 0, 0)])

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
        for ua in (CHATGPT_USER, CLAUDE_USER, "Perplexity-User/1.0", "MistralAI-User/1.0", "DuckAssistBot/1.2",
                   "Claude-Agent/1.0", "Google-Agent", "Google-GeminiNotebook", "Google-NotebookLM", "meta-externalfetcher/1.1"):
            self.assertEqual(purpose(ua), "answer", ua)
        for ua in (SEARCHBOT, "Claude-SearchBot/1.0", PERPLEXITYBOT, "MistralAI-Index/1.0", "meta-webindexer/1.1"):
            self.assertEqual(purpose(ua), "search", ua)
        for ua in (GPTBOT, CLAUDEBOT, "anthropic-ai", CCBOT, "Bytespider", "Amazonbot/0.1", "meta-externalagent/1.1", "cohere-ai",
                   "MistralAI-Training/1.0"):
            self.assertEqual(purpose(ua), "training", ua)

    def test_a_browsing_agent_is_counted_by_its_pages(self):
        for ua in ("Claude-Agent/1.0", "Google-Agent"):
            self.assertIsNone(traffic.classify(rec("/app.css", ua)), ua)
            self.assertEqual(traffic.classify(rec("/pricing", ua))[3], "answer", ua)
        self.assertEqual(traffic.classify(rec("/logo.png", GPTBOT))[1], "GPTBot")      # a crawler that asks for a file read it

    def test_every_address_list_belongs_to_a_known_bot(self):
        self.assertLessEqual(set(traffic.RANGES), {b[1] for b in traffic.BOTS})
        for name in ("Amazonbot", "Amzn-SearchBot", "Amzn-User", "Google-Agent", "MistralAI-Index"):
            self.assertIn(name, traffic.RANGES)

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
        self.assertEqual(traffic.tally(hops), [("2026-11-26", "referral", "ChatGPT", "/old", 1, 0, 0, 0),
                                               ("2026-11-26", "referral", "ChatGPT", "/pricing/", 1, 0, 0, 0)])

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
        self.assertEqual(traffic.tally(records), [("2026-11-25", "bot", "GPTBot", "/a", 1, 0, 0, 0), ("2026-11-26", "bot", "GPTBot", "/a", 5, 2, 0, 0),
                                                  ("2026-11-26", "referral", "ChatGPT", "/a", 1, 1, 0, 0)])

    def test_tally_streams(self):
        self.assertEqual(traffic.tally(iter([rec("/a", GPTBOT)] * 3)), [("2026-11-26", "bot", "GPTBot", "/a", 3, 0, 0, 0)])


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
                 "answer_fetches": 0, "verified_hits": 0, "fake_hits": 0, "top_pages": [], "assistants": [], "landing": [], "broken": [],
                 "never_read": None, "goals": 0, "goals_by": []}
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
        self.assertEqual(s["bots"], [{"name": "GPTBot", "owner": "OpenAI", "purpose": "training", "hits": 6, "errors": 2, "pages": 3, "verified": 0, "fake": 0, "checkable": True},
                                     {"name": "ChatGPT-User", "owner": "OpenAI", "purpose": "answer", "hits": 2, "errors": 0, "pages": 1, "verified": 0, "fake": 0, "checkable": True},
                                     {"name": "ClaudeBot", "owner": "Anthropic", "purpose": "training", "hits": 1, "errors": 0, "pages": 1, "verified": 0, "fake": 0, "checkable": True},
                                     {"name": "OAI-SearchBot", "owner": "OpenAI", "purpose": "search", "hits": 1, "errors": 0, "pages": 1, "verified": 0, "fake": 0, "checkable": True}])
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



# Stand-in lists in the companies' format. The addresses are documentation ranges and other made-up ones, never fetched.
OPENAI_LIST = json.dumps({"creationTime": "2026-12-01T00:00:00", "prefixes": [{"ipv4Prefix": "192.0.2.0/24"}, {"ipv6Prefix": "2001:db8::/32"}]})
ANTHROPIC_LIST = '{"prefixes": [{"ipv4Prefix": "198.51.100.0/25"}]}'


def stand_in(lists, calls=None):
    """A fetch that serves `lists` ({url: body}) and answers 404 for any other address, counting each call."""
    def get(url):
        if calls is not None:
            calls.append(url)
        return (200, lists[url]) if url in lists else (404, "")
    return get


def run_cli(*argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
        code = cli.main([str(a) for a in argv])
    return code, out.getvalue()


def ip_line(ip, path, ua, status=200, when="26/Nov/2026:10:00:00 +0000"):
    return f'{ip} - - [{when}] "GET {path} HTTP/1.1" {status} 512 "-" "{ua}"\n'


class Address(Folder):
    def test_the_client_address_is_read_from_every_format(self):
        recs = list(traffic.read(self.write("a.log", ip_line("192.0.2.9", "/a", GPTBOT) + 'vhost.example:443 2001:db8::7 - - [26/Nov/2026:10:00:00 +0000] "GET /b HTTP/1.1" 200 1 "-" "x"\n')))
        self.assertEqual([r["ip"] for r in recs], ["192.0.2.9", "2001:db8::7"])
        js = [{"timestamp": "2026-11-26T10:00:00Z", "path": "/c", "proxy": {"clientIp": "192.0.2.10", "userAgent": [GPTBOT]}},
              {"ClientIP": "198.51.100.3", "ClientRequestURI": "/d", "EdgeStartTimestamp": "2026-11-26T10:00:00Z"},
              {"time": "2026-11-26T10:00:00Z", "uri": "/e", "x_forwarded_for": "192.0.2.11, 10.0.0.1"}]
        got = list(traffic.read(self.write("v.json", "\n".join(json.dumps(j) for j in js))))
        self.assertEqual([r["ip"] for r in got], ["192.0.2.10", "198.51.100.3", "192.0.2.11"])
        iis = ("#Fields: date time s-ip cs-uri-stem c-ip sc-status\n2026-11-26 10:00:00 192.0.2.1 /f 192.0.2.12 200\n"
               "#Fields: date time s-ip cs-uri-stem c-ip sc-status X-Forwarded-For\n2026-11-26 10:00:00 192.0.2.1 /g 10.0.0.1 200 192.0.2.13,+10.0.0.1\n")
        self.assertEqual([r["ip"] for r in traffic.read(self.write("iis.log", iis))], ["192.0.2.12", "192.0.2.13"])

    def test_address_forms(self):
        for text, want in (("192.0.2.1:5678", None), ("8.8.8.8:5678", "8.8.8.8"), ("[2606:4700::1]:443", "2606:4700::1"),
                           ("::ffff:8.8.4.4", "8.8.4.4"), ("10.0.0.1", None), ("127.0.0.1", None), ("not an address", None), ("", None)):
            a = traffic._address(text)
            self.assertEqual(str(a) if a else None, want, text)


class Verify(Folder):
    def setUp(self):
        super().setUp()
        self.conn = config.db(self.dir)
        self.addCleanup(self.conn.close)
        self.lists = {traffic.RANGES["GPTBot"]: OPENAI_LIST, traffic.RANGES["ClaudeBot"]: ANTHROPIC_LIST}

    def ranges(self, nets):
        return {name: traffic.parse_ranges(body) for name, body in nets.items()}

    def test_parse_ranges(self):
        self.assertEqual([str(n) for n in traffic.parse_ranges(OPENAI_LIST)], ["192.0.2.0/24", "2001:db8::/32"])
        for bad in ("", "not json", "[]", '{"prefixes": [{"ipv4Prefix": "nope"}]}', '{"prefixes": "x"}'):
            self.assertIsNone(traffic.parse_ranges(bad), bad)

    def test_real_fake_and_unchecked(self):
        # The fake's address must be public to be judged: 8.8.8.8 is, the documentation ranges are not.
        r = {"GPTBot": traffic.parse_ranges('{"prefixes": [{"ipv4Prefix": "8.8.4.0/24"}]}')}
        log = (ip_line("8.8.4.4", "/a", GPTBOT) * 3 + ip_line("1.1.1.1", "/a", GPTBOT) * 2 + ip_line("1.1.1.1", "/wp-login.php", GPTBOT, 404)
               + ip_line("10.0.0.5", "/b", GPTBOT) + ip_line("1.1.1.1", "/c", CLAUDEBOT))
        rows = traffic.tally(traffic.read(self.write("a.log", log)), r)
        self.assertIsNone(rows.note)
        self.assertEqual(sorted(rows), [("2026-11-26", "bot", "ClaudeBot", "/c", 1, 0, 0, 0),
                                        ("2026-11-26", "bot", "GPTBot", "/a", 5, 0, 3, 2),
                                        ("2026-11-26", "bot", "GPTBot", "/b", 1, 0, 0, 0),
                                        ("2026-11-26", "bot", "GPTBot", "/wp-login.php", 1, 0, 0, 1)])   # a fake's error is not the bot's
        traffic.save(self.conn, rows)
        s = traffic.summary(self.conn, today=TODAY)
        gpt = next(b for b in s["bots"] if b["name"] == "GPTBot")
        self.assertEqual((gpt["hits"], gpt["verified"], gpt["fake"], gpt["pages"]), (4, 3, 3, 2))
        self.assertEqual((s["bot_hits"], s["verified_hits"], s["fake_hits"]), (5, 3, 3))
        self.assertNotIn("/wp-login.php", [p["path"] for p in s["top_pages"]])
        out = traffic.text(s)
        self.assertIn("3 came from them, 2 could not be checked. 3 more used a bot's name", " ".join(out.split()))
        self.assertIn("Verified", out)
        self.assertTrue(all(len(x) <= 100 for x in out.splitlines()), out)

    def test_a_proxy_address_on_every_line_calls_nothing_fake(self):
        r = {"GPTBot": traffic.parse_ranges('{"prefixes": [{"ipv4Prefix": "8.8.4.0/24"}]}')}
        rows = traffic.tally(traffic.read(self.write("a.log", ip_line("1.1.1.1", "/a", GPTBOT) * 4)), r)
        self.assertEqual(rows, [("2026-11-26", "bot", "GPTBot", "/a", 4, 0, 0, 0)])
        self.assertIn("proxy", rows.note)

    def test_lists_are_fetched_once_a_week_and_kept(self):
        calls = []
        got = traffic.load_ranges(self.conn, stand_in(self.lists, calls), today=TODAY)
        self.assertEqual(set(got), {"GPTBot", "ClaudeBot", "Claude-User", "Claude-SearchBot", "anthropic-ai"})
        self.assertEqual(len(calls), len(set(traffic.RANGES.values())))
        calls.clear()
        traffic.load_ranges(self.conn, stand_in({}, calls), today=TODAY + datetime.timedelta(days=3))
        self.assertEqual(calls, [u for u in sorted(set(traffic.RANGES.values())) if u not in self.lists])   # fresh lists are not fetched again
        stale = traffic.load_ranges(self.conn, stand_in({}), today=TODAY + datetime.timedelta(days=30))
        self.assertIn("GPTBot", stale)                                       # a failed fetch falls back to the stored list
        self.assertEqual(traffic.load_ranges(None, stand_in({})), {})

    def test_the_command_checks_and_says_what_it_could_not(self):
        root = Path(self.dir)
        (root / "marmalade.toml").write_text('[brand]\nname = "Lumen"\ndomain = "lumen.example"\n', encoding="utf-8")
        day = datetime.date.today() - datetime.timedelta(days=2)                 # the command shows the last 30 days, so the log is a recent one
        when = f"{day.day:02d}/{calendar.month_abbr[day.month]}/{day.year}:10:00:00 +0000"
        log = str(self.write("access.log", ip_line("8.8.4.4", "/a", GPTBOT, when=when) + ip_line("1.1.1.1", "/a", GPTBOT, when=when)))
        lists = {traffic.RANGES["GPTBot"]: '{"prefixes": [{"ipv4Prefix": "8.8.4.0/24"}]}'}
        with mock.patch("marmalade.research._get", stand_in(lists)):
            code, out = run_cli("-C", self.dir, "traffic", log, "--json")
        self.assertEqual(code, 0)
        data = json.loads(out)
        self.assertEqual((data["verified_hits"], data["fake_hits"]), (1, 1))
        with mock.patch("marmalade.research._get", side_effect=AssertionError("fetched")):
            code, out = run_cli("-C", self.dir, "traffic", log, "--no-verify")
        self.assertEqual(code, 0)

    def test_never_read_comes_from_the_stored_sitemap(self):
        config.set_meta(self.conn, "sitemap", {"checked": "2026-11-25", "urls": ["https://lumen.example/", "https://lumen.example/a/",
                                                                                  "https://lumen.example/b", "https://lumen.example/c%20d"]})
        traffic.save(self.conn, [("2026-11-26", "bot", "GPTBot", "/a", 2, 0, 0, 0), ("2026-11-26", "bot", "GPTBot", "/b", 1, 0, 0, 1)])
        nr = traffic.summary(self.conn, today=TODAY)["never_read"]
        self.assertEqual((nr["sitemap"], nr["read"], nr["unread"]), (4, 1, 3))      # /b was only read by a fake
        self.assertEqual(nr["pages"], ["https://lumen.example/", "https://lumen.example/b", "https://lumen.example/c%20d"])
        self.assertIn("no AI bot read in this period: 3 of 4", traffic.text(traffic.summary(self.conn, today=TODAY)))

    def test_an_old_table_gains_the_new_columns(self):
        self.conn.execute("create table traffic (day text, kind text, name text, path text, hits integer, errors integer, primary key (day, kind, name, path))")
        self.conn.execute("insert into traffic values ('2026-11-26', 'bot', 'GPTBot', '/a', 2, 0)")
        self.assertEqual(traffic.summary(self.conn, today=TODAY)["bot_hits"], 2)
        traffic.save(self.conn, [("2026-11-26", "bot", "GPTBot", "/a", 2, 0, 1, 0)])
        self.assertEqual(traffic.summary(self.conn, today=TODAY)["verified_hits"], 1)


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


class Goals(Folder):
    def test_a_visitor_from_an_ai_answer_who_reaches_a_goal_counts_once(self):
        log = (f'198.51.100.7 - - [24/Nov/2026:10:00:00 +0000] "GET /pricing HTTP/1.1" 200 1 "https://chatgpt.com/" "{BROWSER}"\n'
               f'198.51.100.7 - - [26/Nov/2026:11:00:00 +0000] "GET /thank-you/ HTTP/1.1" 200 1 "-" "{BROWSER}"\n'
               f'198.51.100.7 - - [26/Nov/2026:11:05:00 +0000] "GET /thank-you HTTP/1.1" 200 1 "-" "{BROWSER}"\n'
               f'198.51.100.9 - - [26/Nov/2026:11:00:00 +0000] "GET /thank-you HTTP/1.1" 200 1 "-" "{BROWSER}"\n'           # never came from AI
               f'198.51.100.8 - - [10/Nov/2026:10:00:00 +0000] "GET / HTTP/1.1" 200 1 "https://www.perplexity.ai/" "{BROWSER}"\n'
               f'198.51.100.8 - - [26/Nov/2026:10:00:00 +0000] "GET /app/welcome HTTP/1.1" 200 1 "-" "{BROWSER}"\n')     # too late
        rows = traffic.tally(traffic.read(self.write("a.log", log)), None, ["/thank-you", "/app/*"])
        goals = [r for r in rows if r[1] == "goal"]
        self.assertEqual(goals, [("2026-11-26", "goal", "ChatGPT", "/thank-you", 1, 0, 0, 0)])
        conn = config.db(self.dir)
        self.addCleanup(conn.close)
        traffic.save(conn, rows)
        s = traffic.summary(conn, today=TODAY)
        self.assertEqual((s["goals"], s["goals_by"]), (1, [{"name": "ChatGPT", "goals": 1, "visits": 1}]))
        self.assertIn("went on to reach a goal page", traffic.text(s))

    def test_no_goals_no_rows(self):
        log = f'198.51.100.7 - - [24/Nov/2026:10:00:00 +0000] "GET /thank-you HTTP/1.1" 200 1 "https://chatgpt.com/" "{BROWSER}"\n'
        self.assertFalse([r for r in traffic.tally(traffic.read(self.write("a.log", log))) if r[1] == "goal"])
