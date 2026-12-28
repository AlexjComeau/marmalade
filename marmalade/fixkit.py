"""`marmalade audit SITE --kit DIR`: every fix the audit can draft, written as files an agent can turn into one pull request.

The audit says what is wrong. The kit holds what to put in its place: a corrected robots.txt that keeps the site's own
rules, an llms.txt draft, the identity JSON-LD, a Markdown twin of each page with llms-full.txt built from them, an
IndexNow key file, a workflow that fails a pull request which makes the site worse for AI bots, and CHECKLIST.md, which
says where each file goes for the framework the site is built with. Only the fixes for checks that failed are written,
so a site with nothing to fix gets a short kit, and a failure with no draft (a CDN rule, a page that needs JavaScript)
is named with what to change. Everything is a draft: nothing is uploaded and nothing is changed.
"""
from pathlib import Path

from . import identity, indexnow, kit, ready, research, robots, twins

GATE = """# Fails a pull request that makes the site harder for AI bots to read.
# It checks the live site, so it catches a change once it is deployed. To catch one before that, point `site` at the
# pull request's preview address.
name: AI visibility gate
on: pull_request
permissions:
  contents: read
  pull-requests: write
jobs:
  gate:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: AlexjComeau/marmalade-gate@v1
        with:
          site: {site}
"""
TWIN_PAGES = 30             # pages read for the twins and llms-full.txt in a kit


# the file that fixes each check; a failed check that is not here, or whose file could not be drafted, is named as left to do
DRAFTED = {"robots": "robots.txt", "sitemap_named": "robots.txt", "llms_txt": "llms.txt", "schema": "identity.html",
           "identity": "identity.html", "profiles": "identity.html", "description": "identity.html", "twins": "twins/",
           "agent_docs": "twins/", "llms_full": "llms-full.txt"}


def _failed(res, *keys):
    return any(res.get(k, (None, ""))[0] in (False, 0) and res[k][0] is not None for k in keys)


def _old_key(out):
    """The IndexNow key of a kit written here before: a second run keeps it, as it may already be live."""
    for f in sorted(Path(out).glob("*.txt")):
        try:
            if indexnow.valid_key(f.stem) and len(f.stem) == 32 and f.read_text(encoding="utf-8").strip() == f.stem:
                return f.stem
        except (OSError, UnicodeError):
            continue
    return None


def write(site, res, out, get=None, repo=None, training="keep", key=None):
    """Write the kit for `site` into `out` from the audit's results `res` -> {"files": [{"name", "what", "goes", "fix"}],
    "manual": [{"key", "label", "detail", "todo"}], "framework", "evidence", "checklist", "indexnow_key"}. `repo` is the
    site's own code when it is on disk, which tells the framework apart better than the page does. `key` is the IndexNow
    key the site already uses; without one, a kit written here before keeps its key and a new kit gets a new one."""
    get = get or research._get
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    host = site.partition("/")[0]
    root, base = f"https://{host}", f"https://{site}".rstrip("/")
    files = []

    def add(name, text, what, goes, fix=True):
        (out / name).parent.mkdir(parents=True, exist_ok=True)
        (out / name).write_text(text, encoding="utf-8", newline="\n")
        files.append({"name": name, "what": what, "goes": goes, "fix": fix})

    status, home = get(base + "/")
    home = home if status == 200 else ""
    if _failed(res, "robots", "sitemap_named"):
        s, current = get(root + "/robots.txt")
        current = current if s == 200 and not current.lstrip().startswith("<") else ""
        found = (getattr(res, "found", None) or {}).get("sitemap")            # where this audit found it; a stored result holds no address
        sitemap = (found or f"{base}/sitemap.xml") if res.get("sitemap", (None, ""))[0] else None
        text, changes = robots.draft(current, training=training, sitemap=sitemap)
        if changes:
            lead = "the corrected file, with your own rules kept. " if current.strip() else "a robots.txt for the site. "
            add("robots.txt", text, lead + " ".join(changes).rstrip("."), "root")
    if _failed(res, "llms_txt"):
        text, info = research.llms_txt_draft(site, get=get, pages=TWIN_PAGES)
        if info["pages"]:
            n = info["pages"]
            add("llms.txt", text, "the site has no llms.txt, the plain index of key pages that agents read first. This draft "
                                  f"lists {n} page{'s' if n != 1 else ''}", "root")
    if _failed(res, "schema", "identity", "profiles", "description"):
        who = identity.read(site, get=get, lookups=False)
        if who["reached"] and who["draft"]:
            links = " and links its other profiles" if '"sameAs"' in who["draft"] else ""
            add("identity.html", who["draft"] + "\n", "the home page does not say who runs the site in a form engines read. "
                                                      f"This JSON-LD names {who['name']}{links}", "head")
    if _failed(res, "twins", "llms_full", "agent_docs"):
        made = twins.from_site(site, out / "twins", get=get, pages=TWIN_PAGES)
        if made["written"]:
            n = len(made["written"])
            files.append({"name": "twins/", "what": "AI bots get no plain-text copy of the pages. These are Markdown copies of "
                                                    f"{n} of them", "goes": "build", "fix": True})
            add("llms-full.txt", twins.full(made["written"], site), "agents that want the whole site at once look for this file: "
                                                                    "the same pages as one Markdown file", "root")
    written = {f["name"] for f in files}
    manual = []
    for k in ready.CHECKS:
        if _failed(res, k) and DRAFTED.get(k) not in written:
            thin = k in ("twins", "llms_full", "agent_docs") and _failed(res, "renders")
            detail = 'the pages hold too little text to copy until "text without JavaScript" is fixed' if thin else res[k][1]
            how = "" if thin or k not in research.TECH else research.TECH[k][2].format(
                domain=site, thin=research.THIN, detail=detail.removeprefix("blocks ") if k == "robots" else detail)
            manual.append({"key": k, "label": ready.LABELS[k], "todo": ready.title(k), "detail": detail, "how": how or ready.title(k)})
    key = next((k for k in (key, _old_key(out)) if indexnow.valid_key(k)), None) or indexnow.new_key()      # a key names a file: one that is not a key is never used
    name, body = indexnow.key_file(key)
    add(name, body, "the IndexNow key. Once it is live, `marmalade indexnow` tells Bing and the other engines that read "
                    "IndexNow the moment a page changes", "root", fix=False)
    add("marmalade-gate.yml", GATE.format(site=ready.typed(site)), "a check on every pull request, so a later change cannot "
                                                                   "quietly undo these fixes", "ci", fix=False)
    found = kit.detect(repo=repo, html=home)
    checklist = kit.checklist(found["framework"], files, site, manual=manual)
    (out / "CHECKLIST.md").write_text(checklist, encoding="utf-8", newline="\n")
    return {"files": files, "manual": manual, "framework": found["framework"], "evidence": found["evidence"],
            "checklist": str(out / "CHECKLIST.md"), "indexnow_key": key}


def text(made, out):
    """What the kit holds, as plain lines."""
    label = kit.FRAMEWORKS[made["framework"]]["label"]
    fixes = [f for f in made["files"] if f["fix"]]
    n = len(fixes)
    lines = [f"Wrote {n} fix{'es' if n != 1 else ''} into {out}/ ({label}: {made['evidence']})." if n else
             f"No fix could be drafted, so {out}/ holds only the two files below ({label}: {made['evidence']})."]
    for f in fixes:
        lines += [f"  {f['name']}", f"      {f['what']}."]
    lines += ["", "Two more files, for once the fixes are live:"] if n else []
    for f in made["files"]:
        if not f["fix"]:
            lines += [f"  {f['name']}", f"      {f['what']}."]
    if made["manual"]:
        m = len(made["manual"])
        lines += ["", f"No draft for {m} of the failures: {'it needs' if m == 1 else 'they need'} a change on your side."]
        lines += [f"  {x['label']}: {x['detail']}" for x in made["manual"]]
    lines += ["", f"{out}/CHECKLIST.md says where each file goes. Give the folder to a coding agent in the site's repository: "
                  "it is written as steps that end in one pull request. Every file is a draft, so read each before it ships."]
    return "\n".join(lines)
