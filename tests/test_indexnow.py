try:
    import tidy  # noqa: F401
except ImportError:
    from tests import tidy  # noqa: F401

import json
import unittest
import urllib.error
from unittest import mock

from marmalade import indexnow

KEY = "0123456789abcdef0123456789abcdef"
SITE = "quillbase.example/docs"
PAGE = "https://quillbase.example/docs/start"


def answer(status, reply=""):
    return lambda url, body, headers: (status, reply)


class Keys(unittest.TestCase):
    def test_new_key_shape(self):
        key = indexnow.new_key()
        self.assertRegex(key, r"^[0-9a-f]{32}$")
        self.assertNotEqual(key, indexnow.new_key())
        self.assertTrue(indexnow.valid_key(key))

    def test_valid_key_limits(self):
        self.assertTrue(indexnow.valid_key("Ab-12345"))
        self.assertTrue(indexnow.valid_key("a" * 128))
        for bad in ("a" * 7, "a" * 129, "abc_defgh", "abcdefgh\n", None):
            self.assertFalse(indexnow.valid_key(bad), bad)

    def test_key_file(self):
        self.assertEqual(indexnow.key_file(KEY), (f"{KEY}.txt", KEY))


class Payload(unittest.TestCase):
    def test_a_site_in_a_folder_keeps_its_key_there_and_sends_only_its_own_pages(self):
        data = indexnow.payload(SITE, KEY, [PAGE])
        self.assertEqual(data["host"], "quillbase.example")
        self.assertEqual(data["keyLocation"], f"https://quillbase.example/docs/{KEY}.txt")
        with self.assertRaises(ValueError) as caught:
            indexnow.payload(SITE, KEY, [PAGE, "https://quillbase.example/pricing"])
        self.assertIn("is outside https://quillbase.example/docs/", str(caught.exception))
        whole = indexnow.payload("quillbase.example", KEY, [PAGE, "http://QuillBase.example/pricing"])
        self.assertEqual(whole["keyLocation"], f"https://quillbase.example/{KEY}.txt")
        self.assertEqual(len(whole["urlList"]), 2)

    def test_duplicates_dropped_and_order_kept(self):
        b = "https://quillbase.example/docs/b"
        self.assertEqual(indexnow.payload(SITE, KEY, [b, PAGE, b])["urlList"], [b, PAGE])

    def test_foreign_address_is_named(self):
        for bad in ("https://other.example/a", "https://www.quillbase.example/a", "ftp://quillbase.example/a", "/docs/start",
                    "https://quillbase.example@other.example/a", "https://[bad"):
            with self.assertRaises(ValueError, msg=bad) as caught:
                indexnow.payload(SITE, KEY, [PAGE, bad])
            self.assertIn(bad, str(caught.exception))

    def test_limit(self):
        urls = [f"{PAGE}/{n}" for n in range(indexnow.LIMIT + 1)]
        self.assertEqual(len(indexnow.payload(SITE, KEY, urls[:-1])["urlList"]), 10_000)
        with self.assertRaisesRegex(ValueError, "10,001"):
            indexnow.payload(SITE, KEY, urls)


class Submit(unittest.TestCase):
    def test_posts_json_to_the_endpoint(self):
        calls = []
        result = indexnow.submit(SITE, KEY, [PAGE, PAGE], post=lambda *a: calls.append(a) or (200, ""))
        url, body, headers = calls[0]
        self.assertEqual(url, "https://api.indexnow.org/indexnow")
        self.assertEqual(json.loads(body)["urlList"], [PAGE])
        self.assertEqual(headers["Content-Type"], "application/json; charset=utf-8")
        self.assertEqual((result["ok"], result["status"], result["sent"]), (True, 200, 1))

    def test_each_status_says_what_to_do(self):
        for status, ok, words in ((200, True, "received"), (202, True, "still being checked"), (400, False, "could not read"),
                                  (403, False, "key file is live and holds the key"), (422, False, "not on your site"),
                                  (429, False, "Wait"), (503, False, "status 503")):
            result = indexnow.submit(SITE, KEY, [PAGE], post=answer(status))
            self.assertEqual((result["ok"], result["sent"]), (ok, int(ok)), status)
            self.assertIn(words, result["detail"], status)

    def test_nothing_is_posted_when_the_input_is_wrong(self):
        calls = []
        for urls in ([], ["https://other.example/a"]):
            result = indexnow.submit(SITE, KEY, urls, post=lambda *a: calls.append(a) or (200, ""))
            self.assertFalse(result["ok"])
        self.assertEqual(calls, [])

    def test_network_failure(self):
        with mock.patch("urllib.request.urlopen", side_effect=urllib.error.URLError("name not found")):
            result = indexnow.submit(SITE, KEY, [PAGE])
        self.assertEqual((result["ok"], result["status"], result["sent"]), (False, 0, 0))
        self.assertIn("name not found", result["detail"])

    def test_default_post_keeps_a_refusal_status(self):
        refusal = urllib.error.HTTPError(indexnow.ENDPOINT, 403, "Forbidden", {}, None)
        with mock.patch("urllib.request.urlopen", side_effect=refusal):
            self.assertEqual(indexnow.submit(SITE, KEY, [PAGE])["status"], 403)

    def test_printed_lines(self):
        sent = indexnow.text(indexnow.submit(SITE, KEY, [PAGE], post=answer(200)), SITE, KEY)
        self.assertIn("Sent 1 address for quillbase.example", sent)
        refused = indexnow.text(indexnow.submit(SITE, KEY, [PAGE], post=answer(403)), SITE, KEY)
        self.assertIn(f"https://quillbase.example/docs/{KEY}.txt", refused)


class KeyLive(unittest.TestCase):
    def test_true(self):
        asked = []
        ok, detail = indexnow.key_live(SITE, KEY, lambda url: asked.append(url) or (200, f"\ufeff{KEY}\n"))
        self.assertTrue(ok)
        self.assertEqual(asked, [f"https://quillbase.example/docs/{KEY}.txt"])
        self.assertIn(asked[0], detail)

    def test_false(self):
        for reply, words in (((404, ""), "status 404"), ((0, ""), "could not be reached"),
                             ((200, "<html>Home</html>"), "does not hold the key")):
            ok, detail = indexnow.key_live(SITE, KEY, lambda url, reply=reply: reply)
            self.assertFalse(ok)
            self.assertIn(words, detail)


if __name__ == "__main__":
    unittest.main()
