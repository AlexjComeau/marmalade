"""`marmalade ui`: the report as a page on this machine that you can act on. Every load renders it fresh from the
project, and its forms post back here to do the free things: mark work, add a question or a competitor, run the
analysis and the site check. Nothing here spends money: there is no route to a scan, a draft or a volume lookup.

The server listens on 127.0.0.1 only. A POST needs the token made when the server started, every request needs the
address it was started on in its Host header (so a web page elsewhere cannot reach it by pointing its own domain
at this machine), and it serves no files."""
import hmac
import secrets
import socketserver
import sys
import threading
import webbrowser
from errno import EADDRINUSE
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, quote

from . import config, demo, metrics, report, research, scan, services, workbench

ADDRESS = "127.0.0.1"                      # never "localhost" or "": the first can resolve elsewhere, the second is every network
DAYS = 30                                  # the period the page and the analysis cover, as `report` and `analyse` do by default
MAX_BODY = 64 * 1024
LONGEST = 400                              # characters in a question or an address; a name or a topic gets 80
SETTABLE = ("open", "doing", "pitched", "shipped", "skipped")      # worked and no_change are for `verify` to give
FORM = "application/x-www-form-urlencoded"
# Referrer-Policy is same-origin, not no-referrer: with no-referrer a browser sends "Origin: null" on this page's own
# forms, and they would be refused with the forms of other sites.
HEADERS = (("Cache-Control", "no-store"), ("X-Content-Type-Options", "nosniff"), ("Referrer-Policy", "same-origin"),
           ("X-Frame-Options", "DENY"),
           ("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; img-src data:; "
                                       "form-action 'self'; base-uri 'none'; frame-ancestors 'none'"))


def _page(root, token, notice):
    """The report as `marmalade report` builds it, with the forms switched on. `scan` is what a scan would ask and
    cost, (answers, dollars): the page lists the paid commands with their price and has no button for them."""
    from .agency import workspace  # a client folder inside an agency workspace carries the agency's brand
    cfg = config.load(root)
    conn = config.db(root)
    try:
        m = metrics.compute(conn, cfg, DAYS, with_picks=True)
        site = config.rows(conn, "select * from site order by ok, key")
        brand = workspace.brand_for(cfg.root)
        return report.render(m, research.plan(conn), site, demo=demo.is_demo(cfg), title=cfg.report_title, lang=cfg.report_language,
                             brand=brand, made=workbench.made(root), letter_for=None if brand else services.plan_letter(cfg, conn),
                             live={"token": token, "notice": notice, "keep": _keep(notice), "scan": scan.estimate(cfg)})
    finally:
        conn.close()


def _keep(notice):
    """Should this message stay on screen until the next click? Yes when it carries a command to copy or says that
    nothing was done; a plain confirmation fades."""
    return "`" in notice or any(said in notice for said in ("Nothing was", "nothing added", "not a status", "No action", "Could not", "did not work", "first, then"))


# ------------------------------------------------------------------ what the forms do: (root, cfg, conn, fields) -> (notice, anchor)
def _action(root, cfg, conn, fields):
    action_id, status = fields.get("id", ""), fields.get("status", "")
    if status not in SETTABLE:
        return f"{status[:40]!r} is not a status this page sets. Choose one of: {', '.join(SETTABLE)}.", "plan"
    url = fields.get("url", "").strip() if status == "shipped" else ""
    if url and not url.lower().startswith(("http://", "https://")) or len(url) > LONGEST:
        return "The address of the live page starts with https:// or http://. Nothing was changed.", "a-" + quote(action_id[:40], safe="")
    try:
        a = research.set_status(conn, cfg, action_id, status, url=url or None)
    except KeyError:
        return f"No action {action_id[:40]}. Reload the page to see the current plan.", "plan"
    except ValueError:                         # http(s), but no site in it: "https://www."
        return "The address of the live page starts with https:// or http:// and names a site. Nothing was changed.", "a-" + quote(action_id[:40], safe="")
    if status in ("skipped", "stale"):         # it leaves the plan, so there is no card to land on
        return f"Marked {status}: {a['title']}. It is off the plan; `marmalade action {a['id']} --status open` brings it back.", "plan"
    return f"Marked {status}: {a['title']}", "a-" + quote(a["id"], safe="")


def _question(root, cfg, conn, fields):
    text = " ".join(fields.get("text", "").split())
    if not text:
        return "The question was empty. Type what a buyer would ask, then add it.", "questions"
    if len(text) > LONGEST:                # config.add_prompts would skip it and it would read as "already tracked"
        return f"That question is longer than {LONGEST} characters. Shorten it and add it again.", "questions"
    added = config.add_prompt(root, text, " ".join(fields.get("topic", "").split())[:80] or "General")
    return (f"Now tracking: {text}" if added else "Already tracked, nothing added."), "questions"


def _competitor(root, cfg, conn, fields):
    name, domain = " ".join(fields.get("name", "").split()), "".join(fields.get("domain", "").split())
    if not 2 <= len(name) <= 80:           # one letter would match half the words in every answer
        return "A competitor's name is 2 to 80 characters. Nothing was added.", "leaderboard"
    if len(domain) > 253:
        return "That site address is too long. Nothing was added.", "leaderboard"
    if not config.add_competitor(root, name, domain):
        return f"{name} is already tracked, nothing added.", "leaderboard"
    changed = scan.rescore(conn, config.load(root))
    return (f"Now tracking {name}. Re-read every stored answer with {name} tracked: {changed} changed. Nothing was asked. "
            f"To stop, take its [[competitor]] block out of {config.CONFIG}."), "leaderboard"


def _analyse(root, cfg, conn, fields):
    out = research.write_plan(conn, cfg, DAYS)
    n = len(research.plan(conn))               # what the page shows: the work under way and shipped stays on it
    return f"Plan written: {n} action{'' if n == 1 else 's'} on it ({out['new']} new, {out['stale']} no longer proposed).", "plan"


def _audit(root, cfg, conn, fields):
    domain = cfg.brand.domain
    if not domain:
        return "Set [brand] domain in marmalade.toml first, then check the site again.", "site"
    res = research.audit_site(domain)
    research.save_audit(conn, res)
    passed, failed = (sum(1 for ok, _ in res.values() if ok is want) for want in (True, False))
    unknown = len(res) - passed - failed
    if not passed and not failed:
        why = next((d for _, d in res.values()), "").removeprefix("could not check: ").rstrip(".")
        return f"Could not check {domain}, so the last results are kept. {why}.", "site"
    return (f"Checked {domain}: {failed} to fix, {passed} passed."
            + (f" {unknown} could not be checked." if unknown else "")), "site"


ROUTES = {"/action": (_action, "plan"), "/question": (_question, "questions"), "/competitor": (_competitor, "leaderboard"),
          "/analyse": (_analyse, "plan"), "/audit": (_audit, "site")}


def _do(root, path, fields):
    """Run one form -> (notice, anchor). Whatever goes wrong comes back as a sentence for the page."""
    run, anchor = ROUTES[path]
    try:
        cfg = config.load(root)
        conn = config.db(root)
        try:
            return run(root, cfg, conn, fields)
        finally:
            conn.close()
    except (Exception, SystemExit) as e:
        return _sentence(e), anchor


def _sentence(e):
    """An error as something to read on the page. Marmalade's own SystemExit messages are already sentences."""
    if isinstance(e, SystemExit):
        return str(e)
    if config.locked(e):
        return config.LOCKED
    print(f"marmalade ui: {type(e).__name__}: {e}", file=sys.stderr, flush=True)
    return f"That did not work: {e}. The terminal running `marmalade ui` shows the error."


# ------------------------------------------------------------------ the server
class _Server(ThreadingHTTPServer):
    """A thread per connection, because a browser opens spare connections and says nothing on them, which would stall
    a one-at-a-time server. The work itself runs under one lock, so the project is only ever touched by one request."""
    allow_reuse_address = sys.platform != "win32"     # on Windows it would let two servers share a port

    def __init__(self, root, port):
        self.root, self.token, self.notice = root, secrets.token_urlsafe(32), ""
        self.lock = threading.Lock()
        super().__init__((ADDRESS, port), _Handler)

    def handle_error(self, request, client_address):  # a browser that hangs up mid-request is not worth a traceback
        print(f"marmalade ui: a connection ended early ({type(sys.exception()).__name__}).", file=sys.stderr, flush=True)

    def server_bind(self):                            # HTTPServer's own looks the address up in DNS, which can hang
        socketserver.TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address[:2]


class _Handler(BaseHTTPRequestHandler):
    timeout = 30                                      # seconds a silent connection is kept

    def __getattr__(self, name):
        if name.startswith("do_"):                    # any method but GET and POST
            return self._other_method
        raise AttributeError(name)

    def version_string(self):
        return "marmalade"

    def log_message(self, format, *args):
        pass

    def end_headers(self):                            # on every answer, the error pages included
        for name, value in HEADERS:
            self.send_header(name, value)
        super().end_headers()

    def do_GET(self):
        if not self._host_ok():
            return self._refuse(403, "Refused: open the address `marmalade ui` printed.")
        if self.path.partition("?")[0] != "/":
            return self._refuse(404, "There is nothing at that address.")
        server = self.server
        with server.lock:
            try:
                status, kind, body = 200, "text/html", _page(server.root, server.token, server.notice)
                server.notice = ""                    # shown once
            except (Exception, SystemExit) as e:      # a mistake in marmalade.toml, or the database is busy
                status, kind, body = 503, "text/plain", _sentence(e) + "\n"
        self._send(status, kind, body)

    def do_POST(self):
        if not self._host_ok() or not self._from_this_page():
            return self._refuse(403, "Refused: open the address `marmalade ui` printed.")
        if self.path not in ROUTES:
            return self._refuse(404, "There is nothing at that address.")
        if self.headers.get_content_type() != FORM:
            return self._refuse(415, "Only this page's own forms are accepted.")
        length = self._length()
        if length is None:
            return self._refuse(400, "The request did not say how long it is.")
        if length > MAX_BODY:
            return self._refuse(413, "That is too long to accept.")
        body = self.rfile.read(length)
        if len(body) < length:
            return self._send(400, "text/plain", "The request stopped early.\n")
        try:
            fields = {k: v[0] for k, v in parse_qs(body.decode("utf-8", "replace"), max_num_fields=20).items()}
        except ValueError:
            return self._send(400, "text/plain", "Too many fields.\n")
        server = self.server
        if not hmac.compare_digest(fields.get("token", "").encode(), server.token.encode()):
            return self._send(403, "text/plain", "Refused: this page is from an earlier start. Reload it and try again.\n")
        with server.lock:
            server.notice, anchor = _do(server.root, self.path, fields)
        self.send_response(303)
        self.send_header("Location", "/#" + anchor)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def _other_method(self):
        if not self._host_ok():
            return self._refuse(403, "Refused: open the address `marmalade ui` printed.")
        self._refuse(405, "Only GET and POST are accepted.")

    def _names(self):
        """The names this server answers to. On port 80 a browser leaves the port out."""
        port = self.server.server_port
        return [f"{h}:{port}" for h in (ADDRESS, "localhost")] + ([ADDRESS, "localhost"] if port == 80 else [])

    def _host_ok(self):
        """Was the request addressed to this server by its own name? It stops a site that points its own name here."""
        return self.headers.get_all("Host") in [[n] for n in self._names()]

    def _from_this_page(self):
        """When the browser says where a form was sent from, was it this page? The token already proves it; this turns
        a form on another site away before anything is read."""
        origin = self.headers.get("Origin")
        return (origin is None or origin in [f"http://{n}" for n in self._names()]) and self.headers.get("Sec-Fetch-Site") not in ("cross-site", "same-site")

    def _length(self):
        """The body's length as the request states it, or None when it is missing or not a number."""
        said = (self.headers.get("Content-Length") or "").strip()
        return int(said) if said.isascii() and said.isdigit() and len(said) <= 10 else None

    def _refuse(self, status, why):
        """Say no. A body already on its way is read and thrown away first, or closing would cut off the answer."""
        left = min(self._length() or 0, 16 * MAX_BODY)
        try:
            self.connection.settimeout(1)
            while left > 0 and (chunk := self.rfile.read1(min(left, MAX_BODY))):
                left -= len(chunk)
        except OSError:
            pass
        self._send(status, "text/plain", why + "\n")

    def _send(self, status, kind, text):
        body = text.encode("utf-8", "replace")
        self.send_response(status)
        self.send_header("Content-Type", f"{kind}; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)


def make_server(root, port=0):
    """-> (httpd, url, token). Binds 127.0.0.1:port (0 picks a free port). Does not start serving."""
    httpd = _Server(root, port)
    return httpd, f"http://{ADDRESS}:{httpd.server_port}/", httpd.token


def serve(root, port=0, open_browser=True):
    """Run the dashboard until Ctrl-C. Prints the address and what it can and cannot do, opens the browser when asked."""
    config.load(root)                                 # no project: stop here with the sentence that says what to run
    try:
        httpd, url, _ = make_server(root, port)
    except (OSError, OverflowError) as e:
        why = "is already in use" if getattr(e, "errno", None) == EADDRINUSE else f"cannot be used ({e})"
        raise SystemExit(f"Port {port} {why}. Run `marmalade ui --port 0` to pick a free one.")
    print(f"Marmalade is at {url}\n"
          "It listens on this computer only, and anyone signed in to this computer can open it while it runs. Marking work, "
          "adding a question or a competitor, the analysis and the site check are free.\nScans, drafts and search volume are "
          "never started from the page. Press Ctrl-C to stop.", flush=True)
    if open_browser:                                  # in a thread: a browser in the terminal would hold up the server
        threading.Thread(target=webbrowser.open, args=(url,), daemon=True).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        httpd.server_close()
