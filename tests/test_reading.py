"""Four things the site check got wrong: words in scripts written without spaces, a canonical that spells the same page
another way, a page that drips its bytes, and a refused llms-full.txt or Markdown twin (no network)."""
try:
    import tidy  # noqa: F401
except ImportError:
    from tests import tidy  # noqa: F401
import gzip
import http.client
import socket
import sys
import threading
import time
import unittest
from unittest import mock

from marmalade import build, ready, research, twins

ROOT = "https://quill.example"
CHINESE = "这是一个很长的中文文章内容，描述我们的产品和服务。"
JAPANESE = "これは製品とサービスを説明する長い日本語の記事です。"
THAI = "นี่คือบทความภาษาไทยที่อธิบายผลิตภัณฑ์และบริการของเรา"


def words(seed, n):
    return " ".join(f"{seed}{i}" for i in range(n))


def page(text, head=""):
    return f"<html><head><title>Quill</title>{head}</head><body><main><p>{text}</p></main></body></html>"


def stand_in(pages):
    """research._get with made-up answers: {address: text or (status, text)}; anything else is 404."""
    def get(url, **kw):
        got = pages.get(url, (404, ""))
        return (200, got) if isinstance(got, str) else got
    return get


class Words(unittest.TestCase):
    def test_text_with_spaces_counts_as_it_did(self):
        for text in ("", "   ", "One two, three.", "Don't stop - e.g. v2.0 costs $5/mo!", "Ünïcode café naïve Привет мир Γειά σου مرحبا بالعالم",
                     "한국어는 단어 사이에 공백을 씁니다", "a\u3000b\xa0c\nd", "one → two • three"):
            self.assertEqual(research.count_words(text), len(text.split()), text)

    def test_a_script_written_without_spaces_counts_a_word_for_two_letters(self):
        self.assertEqual(research.count_words("中文内容"), 2)
        self.assertEqual(research.count_words("中"), 1)
        self.assertEqual(research.count_words("中文内。容，"), 2)                       # their punctuation is no word
        self.assertEqual(research.count_words("使用 Python 开发"), 3)                  # one English word, and two words for four Han letters
        self.assertEqual(research.count_words("使用Python开发"), 3)
        self.assertEqual(research.count_words("カタカナ ひらがな ﾊﾝｶｸ"), 6)
        self.assertEqual(research.count_words("ที่นี่"), 1)                              # vowel and tone marks are not letters
        for text in ("ພາສາລາວ", "ភាសាខ្មែរ", "မြန်မာဘာသာ"):
            self.assertGreater(research.count_words(text), 1, text)
            self.assertEqual(len(text.split()), 1, text)

    def test_a_long_page_in_such_a_script_is_readable(self):
        for text in (CHINESE, JAPANESE, THAI):
            long = page(text * 40)
            self.assertLess(len(research._TAG.sub(" ", long).split()), 120)          # what it counted before
            out = research.audit_site("quill.example", get=stand_in({ROOT + "/": long}))
            self.assertTrue(out["renders"][0], (text, out["renders"]))
            self.assertGreaterEqual(research._words(research._blocks(long)), research.THIN)
            self.assertGreaterEqual(twins.to_markdown(long, ROOT + "/")[1], twins.THIN)
        self.assertFalse(research.audit_site("quill.example", get=stand_in({ROOT + "/": page("很短")}))["renders"][0])

    def test_twins_count_latin_text_as_they_did(self):
        self.assertEqual(twins.to_markdown(page("Don't stop e.g. here"), ROOT + "/")[1], len("Don t stop e g here".split()))

    def test_a_draft_in_chinese_has_a_length(self):
        cfg = mock.Mock()
        cfg.brand.name, cfg.brand.aliases, cfg.brand.domain = "Quill", [], "quill.example"
        cfg.brands, cfg.facts_text.return_value = [cfg.brand], ""
        brief = {"question": "", "needs": [{"id": "length", "label": "About 100 words", "required": False, "words": 100}]}
        said = build.check("# 标题\n\n" + CHINESE * 20, brief, cfg)
        self.assertTrue(said["results"][0]["ok"])
        self.assertGreater(said["words"], 100)


class Canonical(unittest.TestCase):
    def test_the_same_page_spelled_another_way(self):
        for a, b in ((ROOT + "/docs/", ROOT + "/docs/index.html"), (ROOT + "/docs", ROOT + "/docs/index.htm"), (ROOT + "/", ROOT + "/index.php"),
                     (ROOT + "/a", ROOT + "/a/"), (ROOT + "/a", "http://WWW.Quill.Example:80/a"), (ROOT + ":443/a", ROOT + "/a"),
                     (ROOT + "/a?x=1&y=2", ROOT + "/a?x=1&y=2"), (ROOT + "/a?utm_source=chatgpt.com", ROOT + "/a"),
                     (ROOT + "/a?ref=nav#top", ROOT + "/a")):
            self.assertTrue(research._same_page(a, b), (a, b))

    def test_another_page_is_still_another_page(self):
        for a, b in ((ROOT + "/a", ROOT + "/b"), (ROOT + "/a?x=1", ROOT + "/a?x=2"), (ROOT + "/a?x=1&y=2", ROOT + "/a?y=2&x=1"),
                     (ROOT + "/a", "https://other.example/a"), (ROOT + "/a", "https://docs.quill.example/a"), (ROOT + "/docs/", ROOT + "/docs/indexes.html"),
                     (ROOT + "/myindex.html", ROOT + "/my"), (ROOT + "/index.html.bak", ROOT + "/")):
            self.assertFalse(research._same_page(a, b), (a, b))

    def test_a_query_left_off_is_the_same_page_and_a_changed_one_is_not(self):
        self.assertTrue(research._same_page(ROOT + "/a", ROOT + "/a?sort=new"))
        self.assertTrue(research._same_page(ROOT + "/a?sort=new", ROOT + "/a"))
        changed = page("x", f'<link rel="canonical" href="{ROOT}/item?id=2">')
        self.assertFalse(ready._indexable({ROOT + "/item?id=1": (changed, {})})[0])

    def test_the_audit_no_longer_calls_an_index_file_another_page(self):
        named = page("x", f'<link rel="canonical" href="{ROOT}/docs/index.html">')
        self.assertTrue(ready._indexable({ROOT + "/docs/": (named, {})})[0])
        other = page("x", f'<link rel="canonical" href="{ROOT}/elsewhere">')
        self.assertFalse(ready._indexable({ROOT + "/docs/": (other, {})})[0])

    def test_a_forward_to_an_index_file_is_still_followed(self):
        stub = '<meta http-equiv="refresh" content="0; url=index.html">'
        self.assertEqual(research._forwards_to(stub, ROOT + "/", ROOT), ROOT + "/index.html")


class Drip(unittest.TestCase):
    def reply(self, head, body):
        """A real HTTP reply over a socket pair on this machine; the far end sends this much and then nothing."""
        near, far = socket.socketpair()
        self.addCleanup(near.close)
        self.addCleanup(far.close)
        far.sendall(b"HTTP/1.1 200 OK\r\n" + head + b"\r\n" + body)
        r = http.client.HTTPResponse(near)
        r.begin()
        self.addCleanup(r.close)
        return r, far

    def test_a_page_that_stops_sending_is_cut_at_the_limit_and_marked(self):
        for head, body in ((b"Content-Length: 100000\r\n", b"<html>ab"), (b"Transfer-Encoding: chunked\r\n", b"ffff\r\n<html>ab"), (b"", b"<html>ab")):
            r, _ = self.reply(head, body)
            near = r.fp.raw._sock
            # Windows does not wake a waiting read when another thread hangs up, so there the read ends at the socket's own wait
            near.settimeout(2 if sys.platform == "win32" else 20)
            seen, start = {}, time.monotonic()
            self.assertEqual(research._read_until(r, 600_000, 0.2, seen), "<html>ab", head)
            self.assertLess(time.monotonic() - start, 5, head)
            self.assertEqual(seen[":cut"], "time", head)

    def test_a_drip_cannot_hold_the_read_past_the_limit(self):
        r, far = self.reply(b"Content-Length: 100000\r\n", b"")
        r.fp.raw._sock.settimeout(20)
        done = threading.Event()

        def drip():
            while not done.wait(0.02):
                try:
                    far.send(b"x")
                except OSError:
                    return
        sender = threading.Thread(target=drip)
        sender.start()
        self.addCleanup(sender.join)
        self.addCleanup(done.set)
        start = time.monotonic()
        got = research._read_until(r, 600_000, 0.3)
        self.assertLess(time.monotonic() - start, 5)
        self.assertTrue(got.startswith("x"))

    def test_the_time_is_looked_at_between_arrivals(self):
        class Slow:                                     # no socket to close: each read hands over one byte, ten seconds apart
            def __init__(self):
                self.now = 0

            def read1(self, n):
                self.now += 10
                return b"x"
        r = Slow()
        with mock.patch.object(research.time, "monotonic", lambda: r.now):
            self.assertEqual(research._read_until(r, 600_000, 60), "x" * 6)

    def test_a_whole_page_and_a_long_one(self):
        self.assertEqual(research._read_until(self.whole(b"y" * 300_000), 600_000, 30, seen := {}), "y" * 300_000)
        self.assertNotIn(":cut", seen)
        self.assertEqual(len(research._read_until(self.whole(b"y" * 300_000), 1000, 30, seen)), 1000)
        self.assertEqual(seen[":cut"], "size")
        packed = gzip.compress(b"<urlset></urlset>")
        self.assertEqual(research._read_until(self.whole(packed), 600_000, 30), "<urlset></urlset>")       # sent gzipped without being asked

    def whole(self, body):
        near, far = socket.socketpair()

        def send():
            try:
                far.sendall(b"HTTP/1.1 200 OK\r\nContent-Length: %d\r\n\r\n" % len(body) + body)
            except OSError:                             # the reader had enough and left
                pass
            far.close()
        sender = threading.Thread(target=send)
        sender.start()
        self.addCleanup(sender.join)                    # cleanups run last first: the reply and the socket close before this
        self.addCleanup(near.close)
        r = http.client.HTTPResponse(near)
        r.begin()
        self.addCleanup(r.close)
        return r

    def test_nothing_in_time_is_no_answer(self):
        r, _ = self.reply(b"Content-Length: 100\r\n", b"")
        r.fp.raw._sock.settimeout(20)
        with self.assertRaises(OSError):
            research._read_until(r, 600_000, 0.2)

    def test_an_address_with_a_space_is_asked_for(self):
        self.assertEqual(research._ascii(ROOT + "/my page?q=a b"), ROOT + "/my%20page?q=a%20b")
        self.assertEqual(research._ascii(ROOT + "/a%20b"), ROOT + "/a%20b")

    def test_a_home_page_that_did_not_arrive_is_not_judged(self):
        def get_page(url, **kw):
            return 200, "<html><body>Hel", {":cut": "time", ":url": url}
        with mock.patch.object(research, "_get_page", get_page), mock.patch.object(research, "_get", stand_in({})), \
                mock.patch.object(research, "find_sitemap", lambda *a: (404, "", "")):
            out = research.audit_site("quill.example", get=research._get, as_bot=lambda u, ua: (200, "ok"))
        self.assertIsNone(out["renders"][0])
        self.assertIn("did not arrive", out["renders"][1])


class Refused(unittest.TestCase):
    def audit(self, pages, site="quill.example"):
        return research.audit_site(site, get=stand_in({f"https://{site}/": page(words("w", 200)), **pages}))

    def test_llms_full_that_is_refused_could_not_be_checked(self):
        for status in (503, 0, 403, 429, 500):
            got = self.audit({ROOT + "/llms-full.txt": (status, "")})["llms_full"]
            self.assertEqual(got, (None, f"could not check: /llms-full.txt answered {status or 'nothing'}"))
        for status in (404, 410):
            self.assertEqual(self.audit({ROOT + "/llms-full.txt": (status, "")})["llms_full"], (False, "not found"))
        self.assertEqual(self.audit({ROOT + "/llms-full.txt": "<html>app</html>"})["llms_full"], (False, "not found"))

    def test_llms_full_in_a_folder(self):
        site, full = "quill.example/t", "all of it " * 50
        self.assertIsNone(self.audit({ROOT + "/t/llms-full.txt": (503, "")}, site)["llms_full"][0])          # the root has none, the folder unknown
        self.assertIsNone(self.audit({ROOT + "/llms-full.txt": (503, "")}, site)["llms_full"][0])
        self.assertTrue(self.audit({ROOT + "/t/llms-full.txt": (503, ""), ROOT + "/llms-full.txt": full}, site)["llms_full"][0])

    def test_a_twin_that_is_refused_could_not_be_checked(self):
        twin = "# Title\n\n" + words("m", 40)
        url = [ROOT + "/index.md", ROOT + "/a.md"]
        for status in (503, 0, 403):
            ok, detail = twins.check(url, get=stand_in({url[0]: twin, url[1]: (status, "")}))
            self.assertIsNone(ok)
            self.assertIn(f"could not check: quill.example/a.md answered {status or 'nothing'}", detail)
        self.assertFalse(twins.check(url, get=stand_in({url[0]: twin}))[0])                              # 404 is an answer
        self.assertFalse(twins.check(url, get=stand_in({url[1]: (503, "")}))[0])                         # and one known failure stands
        self.assertTrue(twins.check(url, get=stand_in({url[0]: twin, url[1]: twin}))[0])
        out = self.audit({ROOT + "/index.md": (503, "")})
        self.assertIsNone(out["twins"][0])
        self.assertIn("could not check", out["twins"][1])
        self.assertFalse(self.audit({})["twins"][0])

    def test_the_docs_check(self):
        docs = {ROOT + "/sitemap.xml": f"<urlset><url><loc>{ROOT}/docs/start</loc></url></urlset>"}
        for refused in (ROOT + "/llms-full.txt", ROOT + "/docs/start.md"):
            got = self.audit({**docs, refused: (503, "")})["agent_docs"]
            self.assertIsNone(got[0], got)
            self.assertIn("could not check", got[1])
        self.assertFalse(self.audit(docs)["agent_docs"][0])
        self.assertTrue(self.audit({**docs, ROOT + "/llms-full.txt": (503, ""), ROOT + "/docs/start.md": "# Start\n\ntext"})["agent_docs"][0])

    def test_each_docs_file_that_is_refused_times_out_or_fails_gives_no_verdict(self):
        docs = {ROOT + "/sitemap.xml": f"<urlset><url><loc>{ROOT}/docs/start</loc></url></urlset>"}
        for url in (ROOT + "/llms-full.txt", ROOT + "/docs/start.md"):
            for status in (0, 401, 403, 429, 500, 502, 503):
                self.assertIsNone(self.audit({**docs, url: (status, "")})["agent_docs"][0], (url, status))
            for status in (404, 410):
                self.assertFalse(self.audit({**docs, url: (status, "")})["agent_docs"][0], (url, status))

    def test_a_docs_folder_that_is_refused_is_not_read_as_no_docs(self):
        for status in (0, 401, 403, 429, 500, 503):
            got = self.audit({ROOT + "/docs": (status, "")})["agent_docs"]
            self.assertEqual(got, (None, f"could not check: quill.example/docs answered {status or 'nothing'}"))
        challenge = self.audit({ROOT + "/docs": "<title>Just a moment...</title>"})["agent_docs"]
        self.assertIn("challenge page", challenge[1])
        for status in (404, 410):
            self.assertNotIn("agent_docs", self.audit({ROOT + "/docs": (status, "")}))


if __name__ == "__main__":
    unittest.main()
