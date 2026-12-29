"""Starter question packs: 20 questions for one kind of business, with a slot for your own category.

A pack is a TOML file in marmalade/packs/. `{category}` (and `{city}` in the local pack) is filled with
what you pass to `marmalade init --example NAME --category "..."`.
"""
import tomllib
from pathlib import Path

DIR = Path(__file__).parent / "packs"


def names():
    """The starter packs there are, by file name."""
    return sorted(p.stem for p in DIR.glob("*.toml"))


def load(name):
    """One pack's TOML as a dict, or stop with the list of packs."""
    path = DIR / f"{name}.toml"
    if not path.exists():
        raise SystemExit(f"No starter pack called {name}. Choose from: {', '.join(names())}. `marmalade init --example list` describes them.")
    return tomllib.loads(path.read_text(encoding="utf-8"))


def needs_city(pack):
    """The local pack has a {city} slot in its questions."""
    return any("{city}" in p["text"] for p in pack["prompt"])


def fill(pack, category, city=None):
    """The pack's questions with the slots filled -> prompt dicts ready for marmalade.toml."""
    category = " ".join(category.split()).lower()
    if not category:
        raise SystemExit(f"Give your category with --category ({pack.get('category_hint', 'what a buyer would call what you sell')}).")
    if needs_city(pack) and not (city or "").strip():
        raise SystemExit(f"This pack is for local businesses: add --city, for example --city \"{pack.get('example_city', 'Austin')}\".")
    city = " ".join((city or "").split()).lower()
    return [{"text": p["text"].replace("{category}", category).replace("{city}", city), "topic": p["topic"], "persona": "shopper",
             "intent": p.get("intent"), "audience": p.get("audience")} for p in pack["prompt"]]


def listing():
    """One line per pack for `marmalade init --example list`."""
    rows = []
    for n in names():
        p = load(n)
        rows.append(f"{n:<10} {p['label']}. --category is {p['category_hint']}" + (", plus --city" if needs_city(p) else ""))
    return "\n".join(rows)
