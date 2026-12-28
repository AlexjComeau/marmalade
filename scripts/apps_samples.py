#!/usr/bin/env python3
"""The data for tests/apps_host.html, the stand-in chat app: the page and real results from this checkout's own server.

    python3 scripts/apps_samples.py FOLDER

It writes apps-samples.json and apps-samples.js (the same data, which a page opened from a file can load) and a copy of the
host page into FOLDER. The results come from a made-up demo project and a made-up site, so nothing is fetched and nothing
is spent. Open FOLDER/apps_host.html in a browser."""
import json
import shutil
import socket
import sys
import tempfile
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from marmalade import demo, mcp, research, views  # noqa: E402

HOSTILE = '<img src=x onerror=alert(1)></script>"><svg onload=alert(2)>'
CLIENT = {"capabilities": {"extensions": {views.EXTENSION: {"mimeTypes": [views.MIME]}}}}


def rpc(root, method, **params):
    return mcp.handle({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}, str(root))["result"]


def call(root, tool, args):
    return rpc(root, "tools/call", name=tool, arguments=args)


def sample(root, tool, args):
    """One call as the host page plays it: the tool, what it was asked and what came back."""
    return {"tool": tool, "arguments": args, "result": call(root, tool, args)}


def site(title, blocked):
    """A made-up site at lumen.example, in place of the network. `blocked` names a bot its robots.txt turns away."""
    home = "https://lumen.example"
    page = f"<html><head><title>{title}</title></head><body><h1>Lumen</h1><p>{'words about a made up job ' * 60}</p></body></html>"
    pages = {f"{home}/": page, home: page, f"{home}/robots.txt": f"User-agent: {blocked}\nDisallow: /\n\nUser-agent: *\nAllow: /\n",
             f"{home}/sitemap.xml": f"<urlset><url><loc>{home}/</loc></url></urlset>"}

    def get(url, *a, **k):
        return (200, pages[url]) if url in pages else (404, "")

    def refuse(*a, **k):
        raise OSError("the samples use no network")

    real = research.audit_site
    return [mock.patch.object(research, "_get", get), mock.patch.object(research, "_get_page", lambda url, **k: (*get(url), {})),
            mock.patch.object(research, "_public", lambda url: True), mock.patch.object(research, "audit_site", lambda d, **k: real(d, get=get)),
            mock.patch.object(socket, "getaddrinfo", refuse), mock.patch.object(socket, "create_connection", refuse)]


def site_check(root, title, blocked):
    patches = site(title, blocked)
    for p in patches:
        p.start()
    try:
        return sample(root, "run_site_check", {})
    finally:
        for p in patches:
            p.stop()


def after_clicks(base, work, plan):
    """What a status button gets back: for each card and status, the two calls the page makes, on a copy of the project."""
    out = {}
    for n, row in enumerate(plan["result"]["structuredContent"]["actions"][:views.CARDS]):
        for status in ("doing", "pitched", "open", "skipped", "shipped"):
            copy = work / "click"
            shutil.copytree(base, copy)
            args = {"id": row["id"], "status": status}
            out[f"{row['id']} {status}"] = {"set": call(copy, "set_action_status", args), "read": call(copy, "read_actions", plan["arguments"])}
            shutil.rmtree(copy)
    return out


def hostile(base, work):
    """The demo project with a brand, a question and action titles that try to be markup."""
    copy = work / "hostile"
    shutil.copytree(base, copy)
    toml = copy / "marmalade.toml"
    text = toml.read_text(encoding="utf-8").replace('name = "Lumen"\n', f"name = {json.dumps('Lumen ' + HOSTILE)}\n", 1)
    toml.write_text(text, encoding="utf-8")
    cfg_db = mcp.config.db(copy)
    cfg_db.execute("update actions set title = ? || title, why = ? || why", (HOSTILE + " ", HOSTILE + " "))
    cfg_db.commit()
    cfg_db.close()
    return copy


def samples(work):
    base = work / "demo"
    cfg, conn = demo.build(base)
    conn.close()
    rpc(base, "initialize", **CLIENT)
    bad = hostile(base, work)
    out = {"template": rpc(base, "resources/read", uri=views.URI)["contents"][0]["text"],
           "kinds": {"site-check": site_check(base, "Lumen", "GPTBot"), "report": sample(base, "get_report", {}), "plan": sample(base, "read_actions", {}),
                     "plan-new-pages": sample(base, "read_actions", {"kind": "write"}),     # cards that ask for the live page's address
                     "hostile-site-check": site_check(bad, HOSTILE, HOSTILE), "hostile-report": sample(bad, "get_report", {}),
                     "hostile-plan": sample(bad, "read_actions", {})}}
    out["calls"] = {kind: after_clicks(root, work, out["kinds"][kind]) for kind, root in (("plan", base), ("plan-new-pages", base), ("hostile-plan", bad))}    # the ids are the same
    return out


def main(argv):
    if len(argv) != 1:
        print("usage: python3 scripts/apps_samples.py FOLDER", file=sys.stderr)
        return 2
    folder = Path(argv[0])
    folder.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as work:
        made = samples(Path(work).resolve())
        text = json.dumps(made, ensure_ascii=False).replace(str(Path(work).resolve()), "/demo")
    (folder / "apps-samples.json").write_text(text, encoding="utf-8")
    (folder / "apps-samples.js").write_text("window.SAMPLES = " + text.replace("</", "<\\/") + ";\n", encoding="utf-8")
    shutil.copyfile(ROOT / "tests" / "apps_host.html", folder / "apps_host.html")
    print(f"Wrote {len(made['kinds'])} results. Open {folder.resolve() / 'apps_host.html'} in a browser.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
