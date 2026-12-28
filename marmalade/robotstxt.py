"""robots.txt read the way the large crawlers read it.

The rules come from two documents, read in December 2026:
RFC 9309, "Robots Exclusion Protocol": https://www.rfc-editor.org/rfc/rfc9309.txt
Google, "How Google interprets the robots.txt specification":
https://developers.google.com/search/docs/crawling-indexing/robots/robots_txt

In short. A bot follows every group that names it, joined, and the `*` groups only when none does. A name matches as a
whole, whatever its case. Of the Allow and Disallow rules that match a path, the longest decides, and Allow wins a tie.
`*` stands for any run of characters and a `$` at the end of a rule for the end of the address.

Python's urllib.robotparser is not used: it has no wildcards, matches part of a name and stops at the first group.
"""

from __future__ import annotations

import re
from typing import NamedTuple

LIMIT = 500 * 1024          # bytes of a file that are read: what both documents ask a crawler to manage
_PLAIN = frozenset("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-._~")     # RFC 3986: never needs encoding
_ODD = re.compile(r'%([0-9A-Fa-f]{2})|[^!#-;=?-\[\]_a-z~%]')      # an encoded byte, or a character an address cannot carry as it is


class Rule(NamedTuple):
    allow: bool
    path: str               # as the file writes it
    line: int               # from 1
    group: str              # the name whose group it is in
    size: int               # of the path in its compared form: the longer rule is the more specific one
    parts: tuple            # the path cut at its "*"s
    anchored: bool          # ended with "$"

    def matches(self, path: str) -> bool:
        """Whether this rule covers a path in its compared form. Each piece between "*"s is looked for once, after the
        one before it, so no rule can make this slow."""
        first, *rest = self.parts
        if not path.startswith(first):
            return False
        at = len(first)
        if not rest:
            return not self.anchored or at == len(path)
        for piece in rest[:-1]:
            at = path.find(piece, at)
            if at < 0:
                return False
            at += len(piece)
        if self.anchored:
            return len(path) - len(rest[-1]) >= at and path.endswith(rest[-1])
        return path.find(rest[-1], at) >= 0

    def __str__(self):
        return f"{'Allow' if self.allow else 'Disallow'}: {self.path} (line {self.line}, in the group for {self.group})"


def token(agent: str) -> str:
    """The name in a User-agent line or a bot's user agent, in lower case: its leading letters, "_" and "-", so that
    "GPTBot/1.2" is "gptbot". "*" is the group for everyone else."""
    agent = agent.strip()
    if agent == "*" or agent[:1] == "*" and agent[1:2].isspace():
        return "*"
    return re.match(r"[A-Za-z_-]*", agent)[0].lower()


def _encoded(m: re.Match) -> str:
    """One spelling for each character: an encoded letter or digit is decoded, any other encoding is in capitals, and
    a character an address cannot carry is encoded."""
    if m[1]:
        char = chr(int(m[1], 16))
        return char if char in _PLAIN else "%" + m[1].upper()
    return "".join(f"%{b:02X}" for b in m[0].encode("utf-8", "replace"))


def _rule(allow: bool, value: str, line: int, group: str) -> Rule:
    path = _ODD.sub(_encoded, value)
    anchored = path.endswith("$")
    body = (path[:-1] if anchored else path).replace("$", "%24")        # a "$" anywhere else is the character itself
    return Rule(allow, value, line, group, len(path), tuple(re.sub(r"\*+", "*", body).split("*")), anchored)


def _ordered(rules) -> tuple:
    """Longest first, Allow before Disallow at one length: the first that matches is the one that decides."""
    return tuple(sorted(rules, key=lambda r: (-r.size, not r.allow, r.line)))


def target(url: str) -> str:
    """The part of an address that rules are held against, in its compared form: the path and the query."""
    url = url.partition("#")[0]
    start = re.match(r"(?i)[a-z][a-z0-9+.-]*://[^/?]*", url)
    path = url[start.end():] if start else url
    path = path if path.startswith("/") else "/" + path
    return _ODD.sub(_encoded, path).replace("*", "%2A").replace("$", "%24")


def _read(text: str) -> str:
    """The part of a file a crawler reads, without a byte order mark. A line the limit cuts in two is left out: half a
    path would close more than the whole one."""
    text = text.removeprefix("\ufeff")
    if len(text) * 4 <= LIMIT:
        return text
    data = text.encode("utf-8", "replace")
    if len(data) <= LIMIT:
        return text
    kept = data[:LIMIT]
    return kept[:max(kept.rfind(b"\n"), kept.rfind(b"\r")) + 1].decode("utf-8", "ignore")


class Robots:
    """One robots.txt. `allowed(agent, url)` answers for a bot, `rule(agent, url)` says which line decided."""

    def __init__(self, text: str):
        groups: dict[str, list] = {}
        names: list[str] = []
        naming = False                                      # still reading a group's User-agent lines
        for number, line in enumerate(re.split(r"\r\n|\r|\n", _read(text)), 1):
            field, colon, value = line.partition("#")[0].partition(":")
            field, value = field.strip().lower(), value.strip()
            if not colon:
                continue
            if field == "user-agent":
                if not naming:
                    names, naming = [], True
                names.append(token(value))
                groups.setdefault(names[-1], [])
            elif field in ("allow", "disallow"):            # any other line neither belongs to a group nor ends one
                naming = False
                if value:
                    for name in dict.fromkeys(names):
                        groups[name].append(_rule(field == "allow", value, number, name))
        self.groups = {name: _ordered(rules) for name, rules in groups.items()}
        self._seen: dict[tuple, Rule | None] = {}

    def rule(self, agent: str, url: str) -> Rule | None:
        """The rule that decides whether `agent` may fetch `url`, or None when no rule covers it."""
        name = token(agent)
        name = name if name in self.groups else "*"
        path = target(url)
        if path == "/robots.txt":
            return None
        if (name, path) not in self._seen:
            self._seen[name, path] = next((r for r in self.groups.get(name, ()) if r.matches(path)), None)
        return self._seen[name, path]

    def allowed(self, agent: str, url: str) -> bool:
        rule = self.rule(agent, url)
        return rule is None or rule.allow


def parse(text: str) -> Robots:
    return Robots(text)


def allows(rules: list, url: str) -> bool:
    """Whether the Allow and Disallow lines among `rules`, [(field, value)] taken as one group, let `url` be fetched."""
    found = _ordered(_rule(f == "allow", v, 0, "") for f, v in rules if f in ("allow", "disallow") and v)
    path = target(url)
    return next((r.allow for r in found if r.matches(path)), True)


def covers(value: str, url: str) -> bool:
    """Whether a rule with this path matches this address."""
    return bool(value) and _rule(False, value, 0, "").matches(target(url))
