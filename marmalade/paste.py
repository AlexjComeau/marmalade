"""The paste pack: the apps' own answers with no key. `marmalade paste` writes this week's questions to a file; the
person asks each one in the app they are signed in to (ChatGPT, Gemini, Perplexity, Copilot, or Google for AI Mode
and AI Overviews), a new chat for each, and pastes the answer under it. `marmalade paste --import FILE` reads the
answers back and stores them like a scan's: the brands they name, the links they cite, kept with every other answer,
so the report and the trend count them. They cost nothing and are marked as pasted.

The same questions go in the pack every week (the first ones that count toward the scores, in the order of
marmalade.toml), so the trend compares like with like.
"""
import datetime
import json
import re
from pathlib import Path

from . import engines, scan, score

ENGINES = ("chatgpt", "gemini", "perplexity", "copilot", "aimode", "overview")
WHERE = {"chatgpt": "chatgpt.com", "gemini": "gemini.google.com", "perplexity": "perplexity.ai", "copilot": "copilot.microsoft.com",
         "aimode": "google.com (the AI Mode tab)", "overview": "google.com (the AI Overview at the top of the results)"}
QUESTIONS = 10
EMPTY = "(paste the answer here)"
VIA = {"paste": True}                   # kept with each pasted answer: the person copied it from the app
_HEAD = re.compile(r"^=== Q(\d+): (.*?) ===\s*$", re.M)
_META = re.compile(r"^<!-- marmalade paste: engine=([a-z_]+) day=(\d{4}-\d{2}-\d{2}) -->", re.M)
_URL = re.compile(r"https?://[^\s<>()\[\]\"'`]+")


def questions(cfg, n=QUESTIONS):
    """The questions for the pack: the first `n` that count toward the scores, the same ones every week."""
    from .services import scored_questions
    return scored_questions(cfg)[:max(1, n)]


def filename(engine, day):
    return f"paste-{engine}-{day.isoformat()}.md"


def pack(cfg, engine, n=QUESTIONS, today=None):
    """The pack as text: a short guide, then one block per question with a space for the answer."""
    if engine not in ENGINES:
        raise SystemExit(f"--engine is one of {', '.join(ENGINES)}.")
    day = today or datetime.date.today()
    qs = questions(cfg, n)
    label = engines.ENGINES[engine]["label"]
    out = [f"<!-- marmalade paste: engine={engine} day={day.isoformat()} -->",
           f"# {cfg.brand.name}: {len(qs)} question{'s' if len(qs) != 1 else ''} for {label}", "",
           f"1. Open {WHERE[engine]}. A logged-out or temporary chat is best: your own chat history can shape the answer.",
           "2. For each question below: start a new chat, paste the question, and copy the whole answer back here,",
           f"   under its question, in place of {EMPTY}. Copy the links too if the app shows them.",
           "3. Save this file and run: marmalade paste --import " + filename(engine, day), "",
           "Leave a question's answer empty to skip it. Do not change the lines that start with ===."]
    if len(cfg.prompts) > len(questions(cfg, len(cfg.prompts))):
        out.append("Questions that name a tracked brand are not here: they do not count toward the scores.")
    out.append("")
    for i, p in enumerate(qs, 1):
        out += [f"=== Q{i}: {p['text']} ===", EMPTY, ""]
    return "\n".join(out)


def parse(text):
    """A filled-in pack -> (engine, day, [(question, answer)]). Answers left empty are dropped."""
    meta = _META.search(text)
    engine, day = (meta.group(1), datetime.date.fromisoformat(meta.group(2))) if meta else (None, None)
    heads = list(_HEAD.finditer(text))
    items = []
    for i, h in enumerate(heads):
        end = heads[i + 1].start() if i + 1 < len(heads) else len(text)
        answer = text[h.end():end].strip()
        if answer and answer != EMPTY:
            items.append((h.group(2).strip(), answer.replace(EMPTY, "").strip()))
    return engine, day, items


def links(text):
    """The links in a pasted answer, in order, without repeats or trailing punctuation."""
    seen = []
    for u in _URL.findall(text):
        u = u.rstrip(".,;:!?")
        if u not in seen:
            seen.append(u)
    return seen


def store(conn, cfg, engine, items, day=None):
    """Store pasted answers -> (saved, skipped questions, already stored). Each is scored as a scan's answer is: the
    brands it names, a namesake kept apart from you, the links it cites. A question already answered on that engine that
    day gets the next repeat number, so a scan's answer is never replaced; the same answer imported twice is kept once."""
    if engine not in ENGINES:
        raise SystemExit(f"The engine is one of {', '.join(ENGINES)}.")
    day = (day or datetime.date.today()).isoformat()
    by_text = {p["text"].strip().lower(): p for p in cfg.prompts}
    saved, skipped, already = 0, [], 0
    for question, text in items:
        p = by_text.get(question.strip().lower())
        if not p:
            skipped.append(question)
            continue
        urls = links(text)
        brands = scan.meant(score.brands_in(text, cfg.brands), None, urls, cfg)
        if cfg.brand.name in brands and score.confused_with(text, urls, cfg):
            brands = [b for b in brands if b != cfg.brand.name]
        country = p.get("country") or cfg.country.upper()
        if conn.execute("select 1 from answers where day = ? and prompt = ? and country = ? and engine = ? and text = ?",
                        (day, p["text"], country, engine, text)).fetchone():
            already += 1
            continue
        rep = conn.execute("select coalesce(max(rep) + 1, 0) from answers where day = ? and prompt = ? and country = ? and engine = ?",
                           (day, p["text"], country, engine)).fetchone()[0]
        conn.execute("insert into answers (day, prompt, country, topic, persona, engine, rep, answered, text, brands, urls, queries, cost, grade, via) "
                     "values (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                     (day, p["text"], country, p["topic"], p["persona"], engine, rep, 1, text, json.dumps(brands), json.dumps(urls), None, 0.0, None,
                      json.dumps(VIA)))
        saved += 1
    conn.commit()
    return saved, skipped, already


def import_file(conn, cfg, path, engine=None, root=None):
    """Read a filled-in pack from disk and store it -> (engine, day, saved, skipped, already stored).

    A bare file name is looked for in the current folder, then in the project folder (`root`)."""
    found_at = Path(path)
    if not found_at.exists() and root and not found_at.is_absolute():
        found_at = Path(root) / found_at
    if not found_at.is_file():
        raise SystemExit(f"{path} is not here. Run `marmalade paste` to write the pack first, or give the path to the filled-in file.")
    text = found_at.read_text(encoding="utf-8-sig")
    found, day, items = parse(text)
    engine = engine or found
    if not engine:
        raise SystemExit(f"{path} does not say which app the answers came from. Add --engine (one of {', '.join(ENGINES)}).")
    if not items:
        raise SystemExit(f"{path} has no answers in it yet: paste each answer under its === Q line, then import it again.")
    saved, skipped, already = store(conn, cfg, engine, items, day)
    return engine, day, saved, skipped, already


def is_pasted(answer):
    """Was this stored answer pasted by a person (not asked by Marmalade)?"""
    via = answer.get("via")
    if isinstance(via, str):
        try:
            via = json.loads(via)
        except ValueError:
            return False
    return isinstance(via, dict) and bool(via.get("paste"))

