"""A made-up agency with eight made-up clients and one pitch, so HQ, the branded reports and a snapshot can be seen
without a key. Every brand is fictional and every domain ends in .example, which cannot exist. The answers are
generated, not fetched, and each client is set up to show one situation HQ watches for.
"""
import contextlib
import datetime
import io
import json
import random
from pathlib import Path

from .. import config, engines, research, score
from . import workspace

AGENCY_NAME = "Northlight Growth"
ENGINES6 = ["chatgpt", "gemini", "perplexity", "aimode", "overview", "copilot"]

# name, domain, rivals, questions, base share, recent lift, owner, retainer, renews in days, situation
CLIENTS = [
    ("Brightwater Dental", "brightwaterdental.example", ["Smileway", "Cove Dental", "Parkside Smiles"],
     ["best dentist for nervous patients near downtown", "dental clinic open on saturdays", "where to get invisible braces for adults",
      "emergency dentist that takes walk ins", "family dentist that sees kids and parents"], 0.30, 0.22, "maya", 4500, 120, "rising"),
    ("Northpine Outfitters", "northpine.example", ["Ridgeline Supply", "Alder & Ash", "Summitcraft"],
     ["best place to buy a winter tent", "outdoor store with good hiking boots", "where to rent camping gear for a weekend",
      "warmest sleeping bag for winter camping", "shop for ultralight backpacking gear"], 0.55, 0.0, "sam", 6000, 30, "drop"),
    ("Kestrel Payroll", "kestrelpayroll.example", ["Paywise", "Ledgerly", "Crewpay"],
     ["payroll software for a 20 person company", "easiest payroll app for restaurants", "payroll that handles contractors and employees",
      "cheap payroll for a small business", "payroll software with time tracking"], 0.40, 0.05, "maya", 8500, 200, "wrong_fact"),
    ("Lumafold Studio", "lumafold.example", ["Framestack", "Pixelyard", "Canvasly"],
     ["tool for designers to share mockups with clients", "best app to collect design feedback", "design review tool for small agencies",
      "where to present brand concepts to a client", "software for approving creative work"], 0.25, 0.0, "jo", 3000, 150, "no_shipped"),
    ("Corvid Analytics", "corvidanalytics.example", ["Metricloom", "Tracewell", "Signalpost"],
     ["product analytics for a small saas", "privacy friendly web analytics", "analytics tool with session replay",
      "cheap alternative to big analytics suites", "analytics that works without cookies"], 0.35, 0.05, "sam", 7000, 90, "stale"),
    ("Harbor & Hearth", "harborhearth.example", ["Homestead Goods", "Linen Lane", "Oakroom"],
     ["where to buy linen bedding online", "best online store for handmade ceramics", "home goods shop with free returns",
      "gift shop for a housewarming present", "store for sustainable kitchen goods"], 0.45, 0.12, "jo", 3500, 200, "healthy"),
    ("Tidepool Legal", "tidepoollegal.example", ["Brightline Law", "Stern & Vale", "Cobalt Counsel"],
     ["small business lawyer for contracts", "lawyer to review a commercial lease", "law firm for startup incorporation",
      "employment lawyer for a small company", "trademark lawyer for a new brand"], 0.0, 0.0, "maya", 5000, 300, "new"),
    ("Meridian Freight", "meridianfreight.example", ["Haulwise", "Crossdock Co", "Laneway Logistics"],
     ["freight broker for small shippers", "cheapest way to ship pallets", "trucking company for regional delivery",
      "logistics partner for a growing brand", "freight quote for one pallet"], 0.30, 0.0, "jo", 0, 0, "paused"),
]
PITCH = ("Fernhollow Cycles", "fernhollowcycles.example", ["Spokewell", "Gearhaus", "Trailbent"],
         ["bike shop that services electric bikes", "best place to buy a commuter bike", "bike fitting near me",
          "used bike shop with warranty", "where to get a road bike tuned"], 0.10)


def _toml(name, domain, rivals, questions, eng):
    q = config.quote
    out = f"[brand]\nname = {q(name)}\ndomain = {q(domain)}\naliases = []\n\n"
    out += "".join(f"[[competitor]]\nname = {q(r)}\ndomain = {q(r.lower().replace(' & ', '').replace(' ', '') + '.example')}\naliases = []\n\n" for r in rivals)
    out += f"[scan]\nengines = [{', '.join(q(x) for x in eng)}]\nmax_cost = 2.00\n\n"
    out += "".join(f"[[prompt]]\ntext = {q(t)}\ntopic = {q(name + ' buyers')}\npersona = \"shopper\"\n\n" for t in questions)
    return out


def _answers(conn, cfg, rng, base, lift, situation, today, eng):
    """A scan every other day for 60 days (the stale client stops 20 days ago; a pitch is one scan today), shaped to
    its situation. Each question keeps its own draw on each engine, so a client moves only where its situation says."""
    rivals = [b.name for b in cfg.competitors]
    days = {"stale": range(78, 19, -2), "pitch": [0]}.get(situation, range(58, -1, -2))
    last = min(days)
    keep = {(p["text"], e): rng.random() for p in cfg.prompts for e in eng}
    keep_r = {(p["text"], e, r): rng.random() for p in cfg.prompts for e in eng for r in rivals}
    for back in days:
        day = today - datetime.timedelta(days=back)
        share = base + lift * min(1.0, max(0.0, (30 - back) / 30))
        if situation == "rising" and back == last:
            share += 0.25                                # the latest scan steps up, past the normal swing
        if situation == "drop":
            share = base + 0.10 if back != last else 0.12
        for p in cfg.prompts:
            for engine in eng:
                wobble = rng.uniform(-0.03, 0.03)
                names = [r for i, r in enumerate(rivals) if keep_r[(p["text"], engine, r)] < (0.6, 0.42, 0.25)[i % 3] + wobble]
                if keep[(p["text"], engine)] < share + wobble:
                    names.insert(min(1, len(names)), cfg.brand.name)
                if not names:
                    text = f"For {p['text']}, it depends on what you need most: compare prices, read recent reviews and ask for a trial before you commit."
                else:
                    text = f"For {p['text']}, people often look at {', '.join(names)}. Each has strengths; check reviews and pricing before you choose."
                named = score.brands_in(text, cfg.brands)
                urls = [f"https://{cfg.brand.domain}/"] if cfg.brand.name in named and keep[(p["text"], engine)] < 0.2 else []
                urls += [f"https://reviews.example/{cfg.brand.domain.split('.')[0]}-alternatives"] if keep[(p["text"], engine)] > 0.5 else []
                grade = None
                if situation == "wrong_fact" and back == last and cfg.brand.name in named:
                    grade = {"tone": "neutral", "tones": {n: "neutral" for n in named}, "wrong_fact": 0.92, "wrong_product": 0.02,
                             "model": engines.JUDGE_MODEL, "mention": {n: 0.97 for n in named}}
                conn.execute("insert or replace into answers (day, prompt, country, topic, persona, engine, answered, text, brands, urls, queries, cost, grade) "
                             "values (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                             (day.isoformat(), p["text"], p["country"], p["topic"], p["persona"], engine, 1, text, json.dumps(named), json.dumps(urls),
                              None, engines.ENGINES[engine]["est"], json.dumps(grade) if grade else None))
    conn.commit()


def _project(folder, name, domain, rivals, questions, base, lift, situation, today, seed):
    folder.mkdir(parents=True, exist_ok=True)
    eng = ["chatgpt", "overview", "perplexity"] if situation in ("new", "pitch") else ENGINES6
    (folder / config.CONFIG).write_text(_toml(name, domain, rivals, questions, eng), encoding="utf-8")
    (folder / "facts.md").write_text(config.FACTS_TEMPLATE.replace("- What it is, in one sentence.", f"- {name} is a fictional business made for the demo."), encoding="utf-8")
    cfg, conn = config.load(folder), config.db(folder)
    try:
        if situation != "new":
            _answers(conn, cfg, random.Random(seed), base, lift, situation, today, eng)
            research.save_audit(conn, {"robots": (True, "AI bots allowed"), "llms_txt": (situation == "healthy", "found" if situation == "healthy" else "not found"),
                                       "sitemap": (True, "48 URLs listed"), "renders": (True, "520 words readable without JavaScript"),
                                       "schema": (situation in ("rising", "healthy"), "Organization" if situation in ("rising", "healthy") else "no structured data")})
            research.write_plan(conn, cfg)
            if situation in ("rising", "healthy", "wrong_fact", "drop"):
                shipped = (today - datetime.timedelta(days=9)).isoformat()
                for a in research.plan(conn)[:2]:
                    conn.execute("update actions set status = 'shipped', updated = ? where id = ?", (shipped, a["id"]))
                conn.commit()
    finally:
        conn.close()
    return cfg


def build(root, today=None):
    """Write the demo agency under `root` -> its Agency. Building it again replaces it."""
    from .. import services
    from . import pitch
    today = today or datetime.date.today()
    root = Path(root)
    if (root / workspace.AGENCY).exists():
        import shutil
        if workspace.load(root).name != AGENCY_NAME:      # only the demo's own folder is ever replaced
            raise SystemExit(f"{root} holds another agency. The demo is built in an empty folder or in its own.")
        for sub in (workspace.CLIENTS, workspace.PITCHES):
            shutil.rmtree(root / sub, ignore_errors=True)
        (root / workspace.AGENCY).unlink()
    workspace.init(root, AGENCY_NAME)
    text = (root / workspace.AGENCY).read_text(encoding="utf-8")
    text = text.replace('contact = ""', 'contact = "hello@northlight.example"', 1).replace('colour = ""', 'colour = "#b45309"', 1)
    (root / workspace.AGENCY).write_text(text, encoding="utf-8")
    for i, (name, domain, rivals, questions, base, lift, owner, retainer, renews, situation) in enumerate(CLIENTS):
        folder = f"{workspace.CLIENTS}/{workspace.slug(domain)}"
        cfg = _project(root / folder, name, domain, rivals, questions, base, lift, situation, today, seed=100 + i)
        workspace.add_client(root, folder, name, owner=owner, retainer=retainer, renews=today + datetime.timedelta(days=renews) if renews else None)
        if situation != "new":
            conn = config.db(root / folder)
            try:
                services.write_report(cfg, conn, 30)
            finally:
                conn.close()
    text = (root / workspace.AGENCY).read_text(encoding="utf-8")
    text = text.replace('folder = "clients/meridianfreight-example"\nname = "Meridian Freight"\nowner = "jo"\nstatus = "active"',
                        'folder = "clients/meridianfreight-example"\nname = "Meridian Freight"\nowner = "jo"\nstatus = "paused"', 1)
    (root / workspace.AGENCY).write_text(text, encoding="utf-8")
    name, domain, rivals, questions, base = PITCH
    folder = root / workspace.PITCHES / workspace.slug(domain)
    _project(folder, name, domain, rivals, questions, base, 0.0, "pitch", today, seed=900)
    agency = workspace.load(root)
    with contextlib.redirect_stdout(io.StringIO()):     # the snapshot's own lines would read as a real pitch
        pitch._finish(type("A", (), {"open": False})(), agency, folder)
    return agency
