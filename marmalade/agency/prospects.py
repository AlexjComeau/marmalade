"""`marmalade agency prospects "CATEGORY"`: who AI recommends for a category, and who it leaves out, as a lead list.

It asks a starter pack's questions for the category (the local pack with --city, or the one --pack names), or the
questions in your own file (--questions-file, one per line), on the
engines a first look uses, then ranks every business the answers name. The few named most set the bar; everyone named
less is a lead: a business that is in the running and losing, which is the easiest pitch there is. With --check, a CSV
of businesses you want to approach (name and domain), each is measured exactly, and those AI never names go to the top.
The list is written as leads.html, under the agency's brand, and leads.csv, under prospects/ in the workspace. Each
lead carries the command for a full snapshot, `marmalade agency pitch SITE`. Run again, it rebuilds from what is
stored, free.
"""
import csv
import datetime
import html
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

from .. import build, cli, config, engines, packs, scan, score
from . import workspace

e = html.escape
DIR = "prospects"
QUESTIONS = 8
TOP = 5                     # the brands named most: the bar to beat, not leads
HOLDER = "Prospect list"    # the project's own brand: a name no answer uses, since the list has no client of its own
# Sites the answers send buyers to rather than businesses that sell: listed apart, since being listed there is work to pitch
DIRECTORIES = {"google", "google maps", "google business profile", "google reviews", "yelp", "zocdoc", "healthgrades", "vitals", "webmd",
               "angi", "angie's list", "homeadvisor", "thumbtack", "houzz", "nextdoor", "facebook", "instagram", "reddit", "tripadvisor",
               "opentable", "bbb", "better business bureau", "yellow pages", "yellowpages", "g2", "capterra", "trustpilot", "clutch",
               "upwork", "fiverr", "linkedin", "youtube", "tiktok", "amazon", "etsy", "bing", "apple maps", "foursquare", "groupon",
               "care.com", "avvo", "justia", "findlaw", "martindale", "martindale-hubbell", "lawyers.com", "lawyer.com", "super lawyers",
               "best lawyers", "nolo", "expertise", "expertise.com", "attorneys.com", "zillow", "realtor.com", "redfin", "indeed", "glassdoor"}
# Words that name a place or a direction, not a business ("Downtown", "South Austin")
PLACES = {"downtown", "uptown", "midtown", "north", "south", "east", "west", "central", "northwest", "northeast", "southwest", "southeast",
          "round", "near", "nearby", "local", "metro", "area", "city", "county", "suburbs"}


# Words that make a name a public body, a group of businesses or a place, not a business that sells
NOT_SELLERS = re.compile(r"(?i)\b(association|associations|bar association|state bar|bar of|society|council|foundation|federation|forum|legal aid|"
                         r"(?:superior|district|supreme|county|circuit|municipal|family|probate|federal) courts?|courts? of|courthouse|department|"
                         r"police|sheriff|patrol|dps|university|college|school|highway|freeway|interstate|state of|city of|county of|"
                         r"referral service)\b|\b(?:county|parish|township|act)$")
# Words a category, an honour or a kind of case is named with: a name made only of these is not a business
KINDS = {"personal", "injury", "injuries", "trial", "law", "lawyer", "lawyers", "attorney", "attorneys", "civil", "board", "certified", "certification",
         "wrongful", "death", "accident", "accidents", "car", "truck", "motorcycle", "medical", "malpractice", "premises", "liability", "workers",
         "compensation", "specialist", "specialists", "practice", "firm", "firms", "legal", "&", "and", "of", "the", "in", "for"}
FIRMISH = re.compile(r"(?i)\b(law|lawyers?|attorneys?|legal|llp|llc|pllc|p\.?a\.?|p\.?c\.?|group|firm|associates|partners|co\.?)\b|&| and ")
FIRM_TAIL = {"law", "laws", "firm", "group", "office", "offices", "injury", "accident", "trial", "attorneys", "attorney", "lawyers", "lawyer",
             "legal", "associates", "partners", "llp", "llc", "pllc", "pa", "pc", "p.a.", "p.c.", "co", "co.", "inc", "inc.", "at", "the"}
PREPOSITIONS = {"on", "in", "at", "off", "near", "along", "via", "from", "to", "around", "inside", "outside"}
IGNORE = "ignore.txt"        # in a prospects folder: one name per line that is never a lead (a word, a place, a group)


def ordinary_words(texts, names):
    """Names that are not businesses, read from how the answers use them:
    - a one-word name the answers also write in lower case mid-sentence, or only ever as a label ("**Helmets:** riders..."):
      an ordinary word a heading capitalised;
    - a name the answers write as "<name> County" or the like, or a one-word name after "in" or "near" ("offices near
      Leawood"): a place;
    - two or three capital letters (MO, PIP, FHP): a state or an abbreviation."""
    body = "\n".join(texts)
    out = set()
    for n in names:
        if FIRMISH.search(n):
            continue
        esc = re.escape(n)
        one = " " not in n and n.replace("'", "").isalpha()
        if one and re.search(r"(?<![.!?:\n*#-])[ \t,(]" + re.escape(n.lower().rstrip("s")) + r"s?\b", body):
            out.add(n)
        elif one and all(body[m.end():m.end() + 3].lstrip("*").startswith(":") for m in re.finditer(r"\b" + esc + r"\b", body)):
            out.add(n)
        elif re.search(esc + r"\s+(?:County|Parish|Township|Highway|Freeway)\b", body) or (one and re.search(r"\b(?:in|near|around|serving)\s+" + esc + r"\b(?!\s+[A-Z])", body)):
            out.add(n)
        elif re.fullmatch(r"[A-Z]{2,3}", n):
            out.add(n)
    return out


def _key(name):
    """One firm's name however it is written: "Lerner & Rowe", "Lerner and Rowe Injury Attorneys", "Hare, Wynn, Newell & Newton"."""
    k = re.sub(r"\s(?:&|and|\+)\s", " ", name.lower().replace(",", " "))
    k = re.sub(r"\b(?:injury|accident|trial)?\s*(?:law firm|law group|law offices?|lawyers|attorneys|law|llp|llc|pllc|p\.?a|p\.?c)\.?$", "", k.strip())
    return " ".join(re.sub(r"[^a-z0-9 ]", " ", k).split())


def spellings(names):
    """Group the ways one firm is written -> {shown name: [every spelling]}. The longest spelling is shown."""
    groups = defaultdict(set)
    for n in names:
        groups[_key(n) or n.lower()].add(n)
    keys = sorted(groups, key=len)
    for i, a in enumerate(keys):                         # "loncar lyon" and "loncar lyon injury group": the same firm; "austin dental spa" is not "austin dental"
        for b in keys[i + 1:]:
            if a and len(a.split()) >= 2 and b.startswith(a + " ") and set(b[len(a):].split()) <= FIRM_TAIL and a in groups and b in groups:
                groups[b] |= groups.pop(a)
                break
    return {max(v, key=len): sorted(v) for v in groups.values()}


def fragments(names):
    """Parts of a firm's name that also turned up alone ("Lerner" and "Rowe" beside "Lerner and Rowe"): one firm, not three."""
    joined = [n for n in names if re.search(r",|\s(?:&|and|\+)\s", n)]
    parts = {p.strip() for n in joined for p in re.split(r",|\s(?:&|and|\+)\s", n)}
    return {n for n in names if n in parts and n not in joined}


def _not_a_business(name, city):
    """A place, a direction or the city itself rather than a business. A business with the city in its name stays."""
    low = name.lower().strip()
    words = low.split()
    city = (city or "").lower().strip()
    rest = [w for w in words if w not in PLACES and w not in city.split()] if city else [w for w in words if w not in PLACES]
    return (low in PLACES or not rest or (bool(words) and words[0] in PLACES and all(w.strip(",.") in KINDS for w in rest))
            or bool(NOT_SELLERS.search(name)) or low.startswith(("i-", "us-", "route ")) or (bool(words) and words[0] in PREPOSITIONS)
            or all(w.strip(",.") in KINDS for w in words) or low.startswith(("don't", "do not")))


def _directory(name):
    low = name.lower().strip()
    return low in DIRECTORIES or any(low.startswith(d + " ") for d in DIRECTORIES)


def _slug(category, city):
    return re.sub(r"[^a-z0-9]+", "-", f"{category} {city or ''}".lower()).strip("-")[:60] or "prospects"


def _checked(path):
    """The businesses to check, from a CSV with a name and a domain (or site) column -> [(name, domain)]."""
    try:
        with open(path, newline="", encoding="utf-8-sig") as f:
            rows = [{(k or "").strip().lower(): (v or "").strip() for k, v in r.items()} for r in csv.DictReader(f)]
    except FileNotFoundError:
        raise SystemExit(f"There is no file {path}.") from None
    out = [(r.get("name") or "", config._dom(r.get("domain") or r.get("site") or "")) for r in rows]
    out = [(n or d.split(".")[0].title(), d) for n, d in out if n or d]
    if not out:
        raise SystemExit(f"{path} lists no businesses. Its first line should name the columns: name, domain.")
    return out


MOST = 50


def own_questions(path, category, city=None):
    """Your own questions, one per line, {category} and {city} filled -> prompt dicts. Blank lines and # notes are skipped."""
    try:
        lines = Path(path).read_text(encoding="utf-8-sig").splitlines()
    except OSError as err:
        raise SystemExit(f"Could not read {path}: {err.strerror or err}.") from None
    except UnicodeError:
        raise SystemExit(f"{path} is not UTF-8 text. Save it as UTF-8 and run again.") from None
    category = " ".join(category.split()).lower()
    city = " ".join((city or "").split()).lower()
    out, seen = [], set()
    for line in lines:
        t = " ".join(line.split())
        if not t or t.startswith("#"):
            continue
        if "{city}" in t and not city:
            raise SystemExit(f"{path} asks about {{city}}: add --city.")
        t = t.replace("{category}", category).replace("{city}", city)
        if re.search(r"\{[^}]*\}", t):
            raise SystemExit(f"{path}: \"{line.strip()}\" has a slot Marmalade does not fill. Use {{category}} and {{city}}, in lower case.")
        if t.lower() not in seen:
            seen.add(t.lower())
            out.append({"text": t, "topic": "Your questions", "persona": "shopper", "intent": None, "audience": None})
    if not out:
        raise SystemExit(f"{path} has no questions: write one per line.")
    if len(out) > MOST:
        raise SystemExit(f"{path} has {len(out)} questions; {MOST} is the most one list asks. Split it.")
    return out


def setup(root, category, city=None, pack=None, check=None, n=QUESTIONS, how="treg", questions_file=None):
    """Write the prospect project -> (folder, cfg). Its questions are the pack's first `n`, filled with the category,
    or every question in `questions_file` (its first `n` when `n` is given)."""
    category = " ".join((category or "").split())
    if not category:
        raise SystemExit('Name the category: `marmalade agency prospects "dentist" --city Austin`.')
    if questions_file:
        name = Path(questions_file).name
        prompts = own_questions(questions_file, category, city)[:max(1, n or MOST)]
    else:
        name = pack or ("local" if city else "saas")
        prompts = packs.fill(packs.load(name), category, city)[:max(1, n or QUESTIONS)]
    folder = Path(root) / DIR / _slug(category, city)
    folder.mkdir(parents=True, exist_ok=True)
    q = json.dumps
    lines = [f"# Prospects for {category}" + (f" in {city}" if city else "") + ", written by `marmalade agency prospects`.",
             "[brand]", f"name = {q(HOLDER)}", 'domain = ""', ""]
    for biz, dom in _checked(check) if check else []:
        lines += ["[[competitor]]", f"name = {q(biz)}", f"domain = {q(dom)}", ""]
    if how and how != "treg":
        lines += ["[scan]", f"engines = [{q(how)}]", ""]
    for p in prompts:
        lines += ["[[prompt]]", f"text = {q(p['text'])}", f"topic = {q(p['topic'])}", 'persona = "shopper"', ""]
    meta = {"category": category, "city": city or "", "pack": name, "questions": len(prompts), "engine": how or "",
            "questions-file": str(questions_file or ""), "made": datetime.date.today().isoformat()}
    (folder / config.CONFIG).write_text("\n".join(lines), encoding="utf-8", newline="\n")
    (folder / "prospects.json").write_text(json.dumps(meta, indent=1) + "\n", encoding="utf-8", newline="\n")
    return folder, config.load(folder)


def _ignore(cfg):
    path = Path(getattr(cfg, "root", "") or ".") / IGNORE
    return path.read_text(encoding="utf-8").splitlines() if path.exists() else []


def leads(conn, cfg, city=None):
    """Every business the answers name, most named first -> {"answers", "bar": [...], "leads": [...]}. Each row:
    {"name", "domain", "answers", "share", "engines", "questions", "checked"}. The domain comes from --check, or from a
    cited page whose site carries the name."""
    rows = config.rows(conn, "select prompt, engine, text, urls from answers where answered = 1")
    total = len(rows)
    checked = {c.name: c.domain for c in cfg.competitors}
    found = set()                                        # first every name any answer lists, then every answer that mentions one
    for a in rows:
        found |= {x for x in score.names_in_lists(a["text"] or "") if x.lower() != HOLDER.lower() and not _not_a_business(x, city)}
    ignore = {x.strip().lower() for x in (_ignore(cfg)) if x.strip() and not x.startswith("#")}
    found -= ordinary_words([a["text"] or "" for a in rows], found) | fragments(found)
    found = {n for n in found if n.lower() not in ignore and n not in checked}
    groups = spellings(found)
    groups.update({n: [n] for n in checked})
    pats = {n: [score._pattern(v) for v in vs] for n, vs in groups.items()}
    seen = defaultdict(lambda: {"answers": 0, "engines": set(), "questions": set(), "hosts": defaultdict(int)})
    for a in rows:
        text = a["text"] or ""
        hosts = [config._dom(u) for u in a["urls"] or []]
        for n, pat in pats.items():
            if not any(p.search(text) for p in pat):
                continue
            s = seen[n]
            s["answers"] += 1
            s["engines"].add(a["engine"])
            s["questions"].add(a["prompt"])
            key = score.squeeze(n)
            for h in hosts:
                if key and key in score.squeeze(h.split(".")[0]):
                    s["hosts"][h] += 1
    out = []
    for n, s in seen.items():
        dom = checked.get(n) or (max(s["hosts"], key=s["hosts"].get) if s["hosts"] else "")
        out.append({"name": n, "domain": dom, "answers": s["answers"], "share": s["answers"] / total if total else 0.0,
                    "engines": sorted(s["engines"]), "questions": len(s["questions"]), "checked": n in checked})
    for n, dom in checked.items():
        if n not in seen:
            out.append({"name": n, "domain": dom, "answers": 0, "share": 0.0, "engines": [], "questions": 0, "checked": True})
    out.sort(key=lambda r: (-r["answers"], r["name"].lower()))
    sites = [r for r in out if _directory(r["name"]) and not r["checked"]]
    out = [r for r in out if r not in sites]
    named = [r for r in out if r["answers"]]
    cut = named[max(1, min(TOP, len(named) // 3)) - 1]["answers"] if named else 0
    bar = [r for r in named if r["answers"] >= cut]           # the top third sets the bar, ties included: a lead is named strictly less
    rest = [r for r in out if r not in bar]
    rest.sort(key=lambda r: (not r["checked"] or r["answers"] > 0, -r["answers"], r["name"].lower()))   # checked and never named first
    return {"answers": total, "questions": len(cfg.prompts), "bar": bar, "leads": rest, "directories": sites}


def angle(r, bar, total):
    """One line to open a pitch with, from the numbers."""
    top = bar[0] if bar else None
    if not r["answers"]:
        return f"Not named in any of {total} AI answers" + (f"; {top['name']} is named in {top['answers']}." if top else ".")
    return f"Named in {r['answers']} of {total} answers" + (f", against {top['answers']} for {top['name']}." if top else ".")


SMALL = 8                   # under this many answers, one answer moves a share a lot: the page says so


def render(meta, d, brand):
    """leads.html: the bar to beat, then the leads, each with its opening line and the snapshot command."""
    where = e(meta["category"]) + (f" in {e(meta['city'])}" if meta.get("city") else "")
    label = lambda x: engines.ENGINES.get(x, {}).get("label", x)
    pct = lambda v: f"{v * 100:.0f}%"
    bar = "".join(f'<tr><td><b>{e(r["name"])}</b>' + (f'<div class="note">{e(r["domain"])}</div>' if r["domain"] else "") + f'</td><td class="n">{pct(r["share"])}</td>'
                  f'<td class="note">{e(", ".join(label(x) for x in r["engines"]))}</td></tr>' for r in d["bar"])
    rows = ""
    for r in d["leads"]:
        cmd = f"marmalade agency pitch {r['domain']}" if r["domain"] else ""
        rows += (f'<tr><td><b>{e(r["name"])}</b>' + (' <span class="chip">yours to check</span>' if r["checked"] else "")
                 + (f'<div class="note">{e(r["domain"])}</div>' if r["domain"] else "") + f'</td><td class="n">{pct(r["share"])}</td>'
                 f'<td class="wrap">{e(angle(r, d["bar"], d["answers"]))}</td><td>' + (f'<code>{e(cmd)}</code>' if cmd else '<span class="note">find its site first</span>') + "</td></tr>")
    rows = rows or '<tr><td colspan="4" class="note">Every business the answers named is in the bar above.</td></tr>'
    from .. import report
    who = e(brand.get("name") or "")
    mark = f'<img src="{brand["logo"]}" alt="{who}" style="max-height:34px;max-width:220px">' if brand.get("logo") else (f"<b>{who}</b>" if who else "")
    return (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>Leads: {where}</title><style>{report.CSS}{report._accent(brand)}code{{font-size:12px;white-space:nowrap}}</style></head><body><main>'
            f'<div style="display:flex;justify-content:space-between;align-items:center">{mark}<span class="note">{e(meta.get("made", ""))}</span></div>'
            f'<h1>Who AI recommends for {where}</h1>'
            f'<p class="sub">{d["answers"]} answers from AI assistants to {d["questions"]} questions a buyer asks. The businesses named most set the bar; '
            f'everyone named less, or not at all, is a lead.</p>'
            + (f'<p class="note" style="color:var(--bad)">A small sample: with {d["answers"]} answers, one answer moves a share by {round(100 / max(1, d["answers"]))} points. '
               f'Ask more questions (--questions) before you rely on the order.</p>' if d["answers"] < SMALL else "")
            + (f'<p class="note">These answers come from {e(", ".join(sorted({label(x) for r in d["bar"] for x in r["engines"]})))}, answering from what its model knows, '
               f'not from a live search like the apps buyers use.</p>' if any(x in engines.LOCAL for r in d["bar"] for x in r["engines"]) else "")
            + f'<h2>The bar to beat</h2><div class="card scroll"><table><tr><th>Business</th><th class="n">Named in</th><th>Named by</th></tr>{bar}</table></div>'
            + ('<h2>Where the answers send buyers</h2><p class="note">Buyers are sent to these directories and review sites. Check that each lead is listed on '
               'them: a business missing from them is easier for AI to leave out.</p><div class="card"><p>'
               + ", ".join(f'<b>{e(r["name"])}</b> <span class="note">({r["answers"]} of {d["answers"]})</span>' for r in d.get("directories") or [])
               + "</p></div>" if d.get("directories") else "")
            + f'<h2>Leads ({len(d["leads"])})</h2><p class="note">Named in few answers or none: in the running and losing. Each opening line comes from the numbers above. '
            f'The command makes a full snapshot of that business for a sales call.</p>'
            f'<div class="card scroll"><table><tr><th>Business</th><th class="n">Named in</th><th>Opening line</th><th>Snapshot</th></tr>{rows}</table></div>'
            f'<p class="note" style="margin-top:16px">A business no answer names at all only shows up here when it is on your --check list: AI cannot list who it does not know. '
            f'The names are read from the answers by rule. To drop a row that is not a business, add its name to ignore.txt in this folder and run again, free. A lead with no site needs one before a snapshot: '
            f'find it, or list the businesses with their sites in a CSV and run again with --check.</p>'
            "</main></body></html>")


def write(folder, meta, d, brand):
    (folder / "leads.html").write_text(render(meta, d, brand), encoding="utf-8", newline="\n")
    with open(folder / "leads.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["name", "domain", "named_in_answers", "share", "engines", "group", "opening_line", "snapshot_command"])
        for group, rs in (("bar", d["bar"]), ("lead", d["leads"])):
            for r in rs:
                w.writerow([r["name"], r["domain"], r["answers"], f"{r['share']:.3f}", " ".join(r["engines"]), group,
                            angle(r, d["bar"], d["answers"]) if group == "lead" else "",
                            f"marmalade agency pitch {r['domain']}" if r["domain"] else ""])
    return folder / "leads.html"


def run(args, root, agency, how, ok_to_spend):
    category, city = args.target, getattr(args, "city", None)
    own = getattr(args, "questions_file", None)
    n = getattr(args, "questions", None) or (None if own else QUESTIONS)
    folder = Path(root) / DIR / _slug(category or "", city)
    if (folder / config.DB).exists() and not getattr(args, "check", None):
        conn = config.db(folder)
        try:
            asked = conn.execute("select 1 from answers where answered = 1 limit 1").fetchone()
        finally:
            conn.close()
        if asked:
            print(f"Asked before: rebuilding the list from the stored answers, free. Delete {folder.as_posix()}/ to ask again.")
            try:
                old = json.loads((folder / "prospects.json").read_text(encoding="utf-8"))
            except (OSError, ValueError):
                old = {}
            changed = [f"--{k}" for k, v in (("questions", getattr(args, "questions", None)), ("pack", getattr(args, "pack", None)), ("questions-file", own),
                                             ("engine", how if getattr(args, "engine", None) else None))
                       if v and str(v) != str(old.get(k, "" if k == "questions-file" else v))]
            if changed:
                print(f"{', '.join(changed)} {'was' if len(changed) == 1 else 'were'} ignored: the stored answers were asked another way. Delete the folder to ask again.")
            return _finish(args, folder)
    if not how:
        raise SystemExit("The list needs answers, so it needs a way to ask: put TREG_TOKEN in .env, or use the coding agent on this machine "
                         "with --engine claude_code (or codex, gemini_cli).")
    folder, cfg = setup(root, category, city, getattr(args, "pack", None), getattr(args, "check", None), n, how, own)
    n = len(cfg.prompts)
    look = build.first_look(cfg) if how == "treg" else [how]
    count, est = scan.estimate(cfg, look, n)
    where = ", ".join(engines.ENGINES[x]["label"] for x in look)
    price = f"about {cli._usd(est)} through Treg" if how == "treg" else f"on your own {engines.ENGINES[how]['label']} plan, with no Treg cost"
    again = (folder / config.DB).exists()
    print(f"Leads for {category}" + (f" in {city}" if city else "") + f": {len(cfg.prompts)} questions on {where}, {count} answers, {price}."
          + (" This asks every question again, with the businesses from --check measured too." if again else ""))
    if not ok_to_spend(args, "Ask now?", f'marmalade agency prospects "{category}"' + (f' --city "{city}"' if city else "")
                       + (f" --engine {how}" if how != "treg" else "")):
        return 0
    conn = config.db(folder)
    try:
        print("Asking now.", flush=True)
        scan.run(cfg, conn, look, False, n=n, log=lambda s: None, progress=cli._progress(sys.stdout))
    except engines.TregError as err:
        print(err, file=sys.stderr)
        return 1
    finally:
        conn.close()
    return _finish(args, folder)


def _finish(args, folder):
    cfg, conn = config.load(folder), config.db(folder)
    try:
        try:
            city = json.loads((folder / "prospects.json").read_text(encoding="utf-8")).get("city")
        except (OSError, ValueError):
            city = None
        d = leads(conn, cfg, city)
    finally:
        conn.close()
    if not d["answers"]:
        print("No answer came back, so there is no list yet. Run it again later.")
        return 1
    try:
        meta = json.loads((folder / "prospects.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        meta = {"category": folder.name, "city": ""}
    path = write(folder, meta, d, workspace.brand_for(folder) or {})
    top = ", ".join(r["name"] for r in d["bar"][:3])
    print(f"{d['answers']} answers named {len(d['bar']) + len([r for r in d['leads'] if r['answers']])} businesses. Named most: {top or 'nobody'}. "
          f"Leads: {len(d['leads'])}.")
    print(f"Lead list: {cli._green(path.resolve().as_posix())} (and leads.csv beside it)")
    if d["answers"] < SMALL:
        print(f"A small sample: {d['answers']} answers. Ask more questions with --questions before you rely on the order.")
    if any(not r["domain"] for r in d["leads"]):
        print("Some leads have no site yet: find each one, or put the businesses with their sites in a CSV and run again with --check.")
    if getattr(args, "open", False) and cli._open_report(path):
        print("Opened it in your browser.")
    return 0
