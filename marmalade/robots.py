"""A corrected robots.txt: the bots that answer questions can read the site, the rules written for other
crawlers stay, and blocking the bots that collect training data is the owner's choice.

Python's robots parser reads a file differently from one version to the next: older ones take the first rule
that matches and the first group that names the bot, newer ones let Allow win a tie (RFC 9309). The draft is
written to mean the same under both."""

from __future__ import annotations

import re
import urllib.parse
import urllib.robotparser

from marmalade.research import AI_BOTS, TRAINING_BOTS

ANSWER_BOTS = tuple(b for b in AI_BOTS if b not in TRAINING_BOTS)
RULES = ("allow", "disallow", "crawl-delay", "request-rate")    # the fields that end a group's list of agents
TRAINING = ("keep", "block", "allow")


def groups(text: str) -> list[dict]:
    """The groups of a robots.txt: who each one names, its rules, and its first and last line. Blank lines and
    comments neither belong to a group nor end one."""
    out: list[dict] = []
    naming = False                                  # still reading the group's User-agent lines
    for i, line in enumerate(text.removeprefix("\ufeff").splitlines()):
        field, colon, value = line.partition("#")[0].partition(":")
        field, value = field.strip().lower(), value.strip()
        if not colon:
            continue
        if field == "user-agent":
            if not naming:
                out.append({"agents": [], "rules": [], "start": i, "end": i})
                naming = True
            out[-1]["agents"].append(value)
        elif not out:
            continue
        else:
            out[-1]["rules"].append((field, value))
            naming = naming and field not in RULES
        out[-1]["end"] = i
    return out


def blocked(text: str, base: str = "https://site.example") -> list[str]:
    """The AI bots that may not fetch the home page, by the same parser the site check uses."""
    rp = urllib.robotparser.RobotFileParser()
    rp.parse(text.splitlines())
    return [b for b in AI_BOTS if not rp.can_fetch(b, base + "/")]


def _covers_root(value: str) -> bool:
    """Whether a rule's path matches "/", such as "/", "/*" or "/$"."""
    path = urllib.parse.unquote(value)
    pattern = re.escape(path.removesuffix("$")).replace(r"\*", ".*") + ("$" if path.endswith("$") else "")
    return bool(path) and re.match(pattern, "/") is not None


def _root_rules(rules: list) -> list[str]:
    return [f for f, v in rules if f in ("allow", "disallow") and _covers_root(v)]


def _closed(rules: list) -> bool:
    """Shut out by every reading: the home page is disallowed and nothing allows it."""
    found = _root_rules(rules)
    return "disallow" in found and "allow" not in found


def _open(rules: list) -> bool:
    """Let in by every reading: no rule covers the home page, or the first that does is an Allow."""
    return _root_rules(rules)[:1] != ["disallow"]


def _token(agent: str) -> str:
    return agent.split("/")[0].strip().lower()


def _reading(found: list[dict], bot: str) -> tuple[list, list, bool]:
    """The groups that name a bot exactly, the rules it follows, and whether an older parser would follow
    a different, earlier group (one naming only part of the bot's name)."""
    name = bot.lower()
    exact = [g for g in found if name in map(_token, g["agents"])]
    partial = [g for g in found if any(a != "*" and a.lower() in name for a in g["agents"])]
    used = exact or partial or [g for g in found if "*" in g["agents"]]
    rules = [r for g in used for r in g["rules"]]
    return exact, rules, bool(partial) and partial[0] is not used[0]


def _narrow(rules: list) -> list:
    """The Allow and Disallow rules for single paths, which say nothing about the home page."""
    return [(f, v) for f, v in rules if f in ("allow", "disallow") and v and not _covers_root(v)]


def _names(bots: list[str]) -> str:
    return bots[0] if len(bots) == 1 else ", ".join(bots[:-1]) + " and " + bots[-1]


def draft(text: str, training: str = "keep", sitemap: str | None = None) -> tuple[str, list[str]]:
    """The corrected file and one sentence for each change. A file that needs none comes back as it was."""
    if training not in TRAINING:
        raise ValueError(f"training must be keep, block or allow, not {training!r}")
    bare = text.removeprefix("\ufeff")
    if not bare.strip():
        return _new_file(training, sitemap)
    nl = "\r\n" if "\r\n" in bare else "\n"
    lines = bare.splitlines(keepends=True)
    found = groups(bare)
    shut_out = blocked(bare)                        # what this Python's parser makes of the file as it stands

    unblock, block, own = [], [], {}
    for bot in AI_BOTS:
        choice = training if bot in TRAINING_BOTS else "allow"
        if choice == "keep":
            continue
        exact, rules, shadowed = _reading(found, bot)
        if choice == "block":
            if not _closed(rules) or bot not in shut_out:
                block.append(bot)
        elif not _open(rules) or bot in shut_out:
            unblock.append(bot)
            own[bot] = (exact, rules, shadowed)

    # A bot is fixed where it stands when every group naming it names only bots being unblocked.
    ours = {b.lower() for b in unblock}
    stays = {b.lower() for b, (exact, rules, shadowed) in own.items()
             if exact and not shadowed and not _open(rules) and all(_token(a) in ours for g in exact for a in g["agents"])}
    moves = {b.lower() for b in unblock + block} - stays

    # A bot let back in through a group of its own stops following the group for every crawler, so the paths
    # closed there are written into its group: opening the site to it must not open what was closed to all.
    shared = _narrow([r for g in found if "*" in g["agents"] for r in g["rules"]])
    inherits: set[str] = set()
    drop: set[int] = set()
    add_after: dict[int, str] = {}
    for g in found:
        span = range(g["start"], g["end"] + 1)
        fields = {i: _field(lines[i]) for i in span}
        agents = [i for i in span if fields[i][0] == "user-agent"]
        leaving = [i for i in agents if _token(fields[i][1]) in moves]
        rules = [i for i in span if fields[i][0] in RULES]
        drop.update(leaving)
        if leaving and len(leaving) == len(agents):
            drop.update(rules)
        elif any(_token(fields[i][1]) in stays for i in agents):
            shut = [i for i in rules if fields[i][0] == "disallow" and _covers_root(fields[i][1])]
            drop.update(shut)
            extra = [f"{f.capitalize()}: {v}" for f, v in shared if shut and (f, v) not in g["rules"]]
            if extra:
                inherits.update(_token(fields[i][1]) for i in agents)
            if shut and "allow" not in _root_rules(g["rules"]):
                extra.append("Allow: /")
            if extra:
                add_after[rules[-1]] = nl.join(extra)
            if shut:                                # older parsers end a group at a blank line
                drop.update(i for i in range(g["start"], rules[-1]) if not lines[i].strip())

    new_groups: dict[tuple, list[str]] = {}
    for bot in unblock:
        if bot.lower() in stays:
            continue
        exact, rules, _ = own[bot]
        keep = RULES if exact else ("allow", "disallow")
        copied = [(f, v) for f, v in rules if f in keep and v and not (f in ("allow", "disallow") and _covers_root(v))]
        missing = [r for r in shared if r not in copied]
        if missing:
            copied += missing
            inherits.add(bot.lower())
        new_groups.setdefault((*copied, ("allow", "/")), []).append(bot)
    if block:
        new_groups[(("disallow", "/"),)] = block

    out: list[str] = []
    top = found[0]["start"] if found else len(lines)
    while top and lines[top - 1].lstrip().startswith("#"):     # a comment above a group belongs with it
        top -= 1
    written = [line for rules, bots in new_groups.items()
               for line in [*(f"User-agent: {b}" for b in bots), *(f"{f.capitalize()}: {v}" for f, v in rules), ""]]
    for i in range(len(lines) + 1):
        if i == top and written:
            if out and out[-1].strip():
                out.append(_ended(out.pop(), nl) + nl)
            out += [line + nl for line in (written if i < len(lines) else written[:-1])]
        if i == len(lines):
            break
        if i not in drop:
            out.append(lines[i])
        if i in add_after:
            if out:
                out.append(_ended(out.pop(), nl))
            out.append(add_after[i] + nl)

    changes = _sentences(unblock, block, stays, own, inherits)
    everyone = [r for g in found if "*" in g["agents"] for r in g["rules"]]
    if unblock and _closed(everyone):
        changes.insert(0, "Check this first: the file closes the site to every crawler, which is usually deliberate (a staging "
                          "or private site). Use this draft only if AI answer bots are meant to read it.")
    if sitemap and not any(_field(line)[0] == "sitemap" for line in lines):
        if out and out[-1].strip():
            out += [_ended(out.pop(), nl), nl]
        out.append(f"Sitemap: {sitemap}{nl}")
        changes.append(f"Added a Sitemap line pointing to {sitemap}.")
    if not changes:
        return text, []
    if bare != text:
        changes.append("Removed the invisible byte order mark at the start, which some crawlers read as part of the first line.")
    return "".join(out), changes


def _field(line: str) -> tuple[str, str]:
    field, colon, value = line.partition("#")[0].partition(":")
    return (field.strip().lower(), value.strip()) if colon else ("", "")


def _ended(line: str, nl: str) -> str:
    return line if line.endswith(("\n", "\r")) else line + nl


def _new_file(training: str, sitemap: str | None) -> tuple[str, list[str]]:
    out = ["User-agent: *", "Allow: /"]
    changes = ["The site had no rules in robots.txt, so this file says that every crawler may read it."]
    if training == "block":
        bots = [b for b in AI_BOTS if b in TRAINING_BOTS]
        out += ["", *(f"User-agent: {b}" for b in bots), "Disallow: /"]
        changes += _sentences([], bots, set(), {}, set())
    if sitemap:
        out += ["", f"Sitemap: {sitemap}"]
        changes.append(f"Added a Sitemap line pointing to {sitemap}.")
    return "\n".join(out) + "\n", changes


def _sentences(unblock: list[str], block: list[str], stays: set[str], own: dict, inherits: set[str]) -> list[str]:
    out = []
    here = [b for b in unblock if b.lower() in stays]
    moved = [b for b in unblock if b.lower() not in stays]
    kept = " The paths closed to every crawler stay closed to {}."
    if here:
        out.append(f"{_names(here)} can now read the site: the blanket Disallow in "
                   f"{'its' if len(here) == 1 else 'their'} group is gone."
                   + (kept.format("it" if len(here) == 1 else "them") if any(b.lower() in inherits for b in here) else ""))
    if moved:
        paths = any(f == "disallow" and v and not _covers_root(v) for b in moved for f, v in own[b][1])
        out.append(f"{_names(moved)} can now read the site from a new group near the top of the file."
                   + (" The narrower paths that were closed before stay closed." if paths else
                      kept.format("it" if len(moved) == 1 else "them") if any(b.lower() in inherits for b in moved) else ""))
    if block:
        out.append(f"{_names(block)} can no longer read the site. {'This bot collects' if len(block) == 1 else 'These bots collect'} "
                   "pages for training.")
    return out


def text(new_text: str, changes: list[str]) -> str:
    """What the command prints: the file, then what changed in it."""
    listed = "Changes:\n" + "\n".join(f"- {c}" for c in changes) if changes else "Nothing needed changing."
    return new_text.rstrip("\r\n") + "\n\n" + listed
