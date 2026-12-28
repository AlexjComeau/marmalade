"""Where a score sits among real startup sites: benchmark.json holds counts from the same site audit run on a few thousand
of them. Counts only, no site is named in it. `scripts/benchmark.py` writes the file and docs/benchmark.md says what
was scored and how. Without the file, or with one made under other weights, the audit prints no comparison."""
import calendar
import datetime
import functools
import hashlib
import json
import textwrap
from pathlib import Path

from . import ready

PATH = Path(__file__).with_name("benchmark.json")
FORMAT = 1
MOST = 0.75                 # "most sites pass these" starts at three in four
NAMED = 4                   # and names at most this many
WIDE = 99                   # the lines under the score are wrapped here
LARGEST = 200_000           # bytes: the file is a few KB, so anything near this is not it


def weights_hash():
    """Changes when a check's weight or a cap does, because scores made before and after cannot be compared."""
    used = [[[k, v[2]] for k, v in ready.CHECKS.items()], ready.CAPS, ready.HOME_CAPS]
    return hashlib.sha256(json.dumps(used, sort_keys=True).encode()).hexdigest()[:16]


def _count(n):
    """A whole number of sites: not negative, and not so big that it cannot be one."""
    return type(n) is int and 0 <= n <= 10_000_000


def _spread(scores, total):
    """101 counts, one per score, that add up to `total`."""
    return isinstance(scores, list) and len(scores) == 101 and all(_count(n) for n in scores) and sum(scores) == total


def _sound(d):
    """Every field that is read later has the right type and the counts add up. A wrong shape raises or gives False."""
    checks, industries, scored = d["checks"], d["industries"], d["scored"]
    return (type(d["version"]) is int and d["version"] == FORMAT and d["weights"] == weights_hash()
            and _count(d["listed"]) and _count(scored) and 0 < scored <= d["listed"] and _spread(d["scores"], scored)
            and isinstance(d["source"], str) and isinstance(d["scored_with"], str)
            and datetime.date.fromisoformat(d["made"]).isoformat() == d["made"]
            and isinstance(checks, dict) and isinstance(industries, dict)
            and all(isinstance(c, dict) and _count(c["pass"]) and _count(c["fail"]) and c["pass"] + c["fail"] <= scored
                    for c in checks.values())
            and all(_count(g["sites"]) and g["sites"] <= scored and _spread(g["scores"], g["sites"])
                    and ("listed" not in g or _count(g["listed"]) and g["sites"] <= g["listed"] <= d["listed"])
                    for g in industries.values()))


@functools.cache
def load():
    """The benchmark, or None when the file is missing, damaged, or made under other weights. It never raises: a bad
    file must cost the comparison and nothing else."""
    try:
        with PATH.open("rb") as f:
            raw = f.read(LARGEST + 1)
        data = json.loads(raw.decode("utf-8")) if len(raw) <= LARGEST else None
        return data if data is not None and _sound(data) else None
    except (OSError, ValueError, KeyError, TypeError, RecursionError):
        return None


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


def place(score, shown=None):
    """The sentence under the score, or "" without a score or a benchmark. `shown` is the score printed above it: when
    that one includes the price check and differs, the sentence says which score it compares."""
    said = _place(score)
    if said and shown is not None and shown != score:
        return f"Without the price check, which none of those sites had, this site scores {score}: {said[0].lower()}{said[1:]}"
    return said


def _place(score):
    data = load()
    if score is None or not data:
        return ""
    n, share = data["scored"], higher_than(score)
    group = f"startup sites scored in {when()}."
    if not share:
        # no site scored less: "lower than all" when none scored the same either, else this score is the lowest of theirs
        return f"Lower than all {n:,} {group}" if not data["scores"][score] else f"Level with the lowest score among the {n:,} {group}"
    if share < 0.01:
        return f"Fewer than 1% of the {n:,} {group[:-1]} have a lower score."
    return f"Higher than {percent(share)}% of the {n:,} {group}"


def common(results):
    """The line naming the failed checks that most benchmark sites pass, most common first, or ""."""
    shares = [(pass_share(k), k) for k, (ok, _) in results.items() if ok is not None and not ok and k in ready.CHECKS]
    often = sorted((x for x in shares if x[0] is not None and x[0] >= MOST), key=lambda x: -x[0])[:NAMED]
    if not often:
        return ""
    named = ", ".join(f"{ready.LABELS[k]} ({int(s * 100 + 1e-9)}%)" for s, k in often)
    return f"Most sites pass {'these' if len(often) > 1 else 'this'} where it could be checked, and this site does not: {named}"


def lines(results):
    """What goes under the score in the audit's text: none, one or two lines."""
    s = ready.score(results)
    said = place(score_of(results), s["score"] if s else None)
    if not said:
        return []
    # a share stays on the line of the name it belongs to: the space before "(" is not a place to break
    return [line.replace("\u00a0", " ") for x in (said, common(results)) if x
            for line in textwrap.wrap(x.replace(" (", "\u00a0("), WIDE, break_long_words=False, break_on_hyphens=False)]


def as_json(results):
    """The "benchmark" key of `audit --json`, or None without a score or a benchmark. Shares are whole percents, and
    `compared_score` is the score they rank: the audit's own, without the price check."""
    data, score = load(), score_of(results)
    if score is None or not data:
        return None
    failed = {k: pass_share(k) for k, (ok, _) in results.items() if ok is not None and not ok}
    return {"compared_score": score, "higher_than": percent(higher_than(score)), "sites": data["scored"], "made": data["made"], "source": data["source"],
            "pass_share": {k: int(s * 100 + 1e-9) for k, s in failed.items() if s is not None}}
