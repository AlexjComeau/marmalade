"""`marmalade indexnow`: tell search engines that pages are new or changed, with the IndexNow protocol.

You make a key, put a text file holding it at the root of your site (or of its folder, for a site that lives in one),
and send the addresses that changed. The key file is how the engines know the request comes from someone who controls
the site. One POST to the shared endpoint is
passed on to every search engine taking part. Free, and no account.
"""
import http.client
import json
import re
import secrets
import urllib.error
import urllib.parse
import urllib.request

ENDPOINT = "https://api.indexnow.org/indexnow"
LIMIT = 10_000      # addresses the protocol takes in one request
STATUS = {
    200: "The addresses were received.",
    202: "The addresses were received, and the key is still being checked. Keep the key file where it is.",
    400: "The endpoint could not read the request. Check the site and the addresses, then send again.",
    403: "The endpoint rejected the key. Check that the key file is live and holds the key, then send again.",
    422: "The endpoint refused the addresses: they are not on your site, or the key does not fit the protocol. "
         "Check both, then send again.",
    429: "Too many requests, which the endpoint may treat as spam. Wait a while before you send again.",
}


def new_key():
    return secrets.token_hex(16)


def valid_key(key):
    """8 to 128 letters, digits or dashes, as the protocol asks."""
    return isinstance(key, str) and bool(re.fullmatch(r"[A-Za-z0-9-]{8,128}", key))


def key_file(key):
    """-> (the file's name, what goes in it)."""
    return f"{key}.txt", key


def _host(site):
    """The host of `example.com`, `example.com/docs` or a full address of either."""
    site = (site or "").strip()
    try:
        host = urllib.parse.urlsplit(site if "://" in site else f"https://{site}").netloc.lower()
    except ValueError:
        host = ""
    if not host or "@" in host or any(c.isspace() for c in host):
        raise ValueError(f"{site!r} is not a site address. Give it as example.com or example.com/docs.")
    return host


def key_url(site, key):
    """Where the key file must answer: the root of the host, or of the folder a site is typed with (pages.example/tracker).
    IndexNow takes a key in a folder for the pages under that folder, which is all a site in a folder can publish."""
    path = urllib.parse.urlsplit(site if "://" in site else f"https://{site}").path.strip("/")
    return f"https://{_host(site)}/" + (f"{path}/" if path else "") + key_file(key)[0]


def _on_host(url, host):
    try:
        u = urllib.parse.urlsplit(url)
    except ValueError:
        return False
    return u.scheme in ("http", "https") and u.netloc.lower() == host


def payload(site, key, urls):
    """The body of one request. Raises ValueError, with a sentence to show, for anything the protocol would refuse."""
    host = _host(site)
    if not valid_key(key):
        raise ValueError("The key must be 8 to 128 letters, digits or dashes.")
    urls = list(dict.fromkeys(urls))
    if not urls:
        raise ValueError("There are no addresses to send. Give at least one page that is new or changed.")
    folder = key_url(site, key).rsplit("/", 1)[0] + "/"
    under = urllib.parse.urlsplit(folder).path
    for url in urls:
        if not _on_host(url, host):
            raise ValueError(f"{url} is not an http or https address on {host}. Send only your own site's pages.")
        if not (urllib.parse.urlsplit(url).path + "/").startswith(under):
            raise ValueError(f"{url} is outside {folder}, where the key file is. A key vouches only for the pages under it.")
    if len(urls) > LIMIT:
        raise ValueError(f"{len(urls):,} addresses is more than the {LIMIT:,} one request takes. Send them in parts.")
    return {"host": host, "key": key, "keyLocation": key_url(site, key), "urlList": urls}


def key_live(site, key, get):
    """Is the key file on the site? `get(url)` -> (status, text). -> (ok, a sentence saying what was found)."""
    url = key_url(site, key)
    status, body = get(url)
    if status != 200:
        found = f"answered with status {status}" if status else "could not be reached"
        return False, f"{url} {found}. Put the key file there, then check again."
    if body.strip("\ufeff \t\r\n") != key:
        return False, f"{url} is there but does not hold the key. The file must contain the key and nothing else."
    return True, f"The key file is live at {url}."


def _post(url, body, headers):
    """-> (status, text). Never raises: a network failure is status 0."""
    try:
        with urllib.request.urlopen(urllib.request.Request(url, data=body, headers=headers), timeout=20) as r:
            return r.status, r.read(2000).decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, ""
    except (urllib.error.URLError, http.client.HTTPException, OSError) as e:
        return 0, str(getattr(e, "reason", e))


def submit(site, key, urls, post=None):
    """Send the addresses -> {"ok", "status", "sent", "detail"}. Status 0 means no answer came: either nothing could be
    sent, and the detail says why, or the network failed."""
    try:
        data = payload(site, key, urls)
    except ValueError as e:
        return {"ok": False, "status": 0, "sent": 0, "detail": str(e)}
    status, reply = (post or _post)(ENDPOINT, json.dumps(data).encode(), {"Content-Type": "application/json; charset=utf-8"})
    ok = status in (200, 202)
    if status == 0:
        why = f" ({reply})" if reply else ""
        detail = f"Could not reach the IndexNow endpoint{why}. Check your connection, then send again."
    else:
        detail = STATUS.get(status, f"The endpoint answered with status {status}. Try again later.")
    return {"ok": ok, "status": status, "sent": len(data["urlList"]) if ok else 0, "detail": detail}


def text(result, site, key):
    """What the command prints, as plain lines."""
    if result["ok"]:
        n = result["sent"]
        return f"Sent {n:,} {'address' if n == 1 else 'addresses'} for {_host(site)} to IndexNow.\n{result['detail']}"
    out = ["Nothing was accepted by IndexNow.", result["detail"]]
    if result["status"] == 403:
        out.append(f"The key file should be at {key_url(site, key)}")
    return "\n".join(out)
