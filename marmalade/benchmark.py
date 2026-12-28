"""Where a score sits among real startup sites: benchmark.json holds counts from the same site audit run on a few thousand
of them. Counts only, no site is named in it. `scripts/benchmark.py` writes the file and docs/benchmark.md says what
was scored and how. Without the file, or with one made under other weights, the audit prints no comparison."""
import calendar
import functools
import hashlib
import json
from pathlib import Path

from . import ready

PATH = Path(__file__).with_name("benchmark.json")
FORMAT = 1
MOST = 0.75                 # "most sites pass these" starts at three in four
NAMED = 4                   # and names at most this many


def weights_hash():
    """Changes when a check's weight or a cap does, because scores made before and after cannot be compared."""
    used = [[[k, v[2]] for k, v in ready.CHECKS.items()], ready.CAPS, ready.HOME_CAPS]
    return hashlib.sha256(json.dumps(used, sort_keys=True).encode()).hexdigest()[:16]


@functools.cache
def load():
    """The benchmark, or None when the file is missing, unreadable, or made under other weights."""
    try:
        data = json.loads(PATH.read_text(encoding="utf-8"))
        scores = data["scores"]
        ok = (data["version"] == FORMAT and data["weights"] == weights_hash() and len(scores) == 101
              and sum(scores) == data["scored"] > 0 and isinstance(data["checks"], dict) and data["made"][:4].isdigit()
              and 1 <= int(data["made"][5:7]) <= 12)
    except (OSError, ValueError, KeyError, TypeError):
        return None
    return data if ok else None


def higher_than(score):
    """The share of benchmark sites with a strictly lower score, 0 to 1, or None without a benchmark."""
    data = load()
    return sum(data["scores"][:score]) / data["scored"] if data else None


def pass_share(key):
    """The share of benchmark sites that pass a check, among those it could be judged on, or None when none were."""
    data = load()
    counts = data["checks"].get(key) if data else None
    judged = counts["pass"] + counts["fail"] if counts else 0
    return counts["pass"] / judged if judged else None


def percent(share):
    """A share as a whole percent, rounded down and never 100: a site is not higher than itself."""
    return min(99, int(share * 100 + 1e-9))


def score_of(results):
    """The score to compare: without the price check, which only a project has and no benchmark site was given."""
    s = ready.score({k: v for k, v in results.items() if k != "pricing"})
    return s["score"] if s else None


def when():
    """"December 2026", from the date the file was made."""
    made = load()["made"]
    return f"{calendar.month_name[int(made[5:7])]} {made[:4]}"


def place(score):
    """The sentence under the score, or "" without a score or a benchmark."""
    data = load()
    if score is None or not data:
        return ""
    n, share = data["scored"], higher_than(score)
    group = f"startup sites scored in {when()}."
    if not share:
        # "lower than all" only when no site scored the same or less
        return f"Lower than all {n:,} {group}" if not data["scores"][score] else f"Higher than none of the {n:,} {group}"
    if share < 0.01:
        return f"Higher than fewer than 1% of the {n:,} {group}"
    return f"Higher than {percent(share)}% of the {n:,} {group}"


def common(results):
    """The line naming the failed checks that most benchmark sites pass, most common first, or ""."""
    shares = [(pass_share(k), k) for k, (ok, _) in results.items() if ok is not None and not ok and k in ready.CHECKS]
    often = sorted((x for x in shares if x[0] is not None and x[0] >= MOST), key=lambda x: -x[0])[:NAMED]
    if not often:
        return ""
    named = ", ".join(f"{ready.LABELS[k]} ({int(s * 100 + 1e-9)}%)" for s, k in often)
    return f"Most of them pass {'these' if len(often) > 1 else 'this'}, and this site does not: {named}"


def lines(results):
    """What goes under the score in the audit's text: none, one or two lines."""
    said = place(score_of(results))
    return [x for x in (said, common(results)) if x] if said else []


def as_json(results):
    """The "benchmark" key of `audit --json`, or None without a score or a benchmark. Shares are whole percents."""
    data, score = load(), score_of(results)
    if score is None or not data:
        return None
    failed = {k: pass_share(k) for k, (ok, _) in results.items() if ok is not None and not ok}
    return {"higher_than": percent(higher_than(score)), "sites": data["scored"], "made": data["made"], "source": data["source"],
            "pass_share": {k: int(s * 100 + 1e-9) for k, s in failed.items() if s is not None}}
