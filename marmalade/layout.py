"""An engine's answer, laid out to read.

The engines send their answers in different shapes, and what is stored keeps every word but not always the
layout. ChatGPT's comes one line per point, its bullets and bold gone. Gemini's tables arrive one cell per line.
Perplexity's is markdown, tables included. Google AI Mode and Google AI Overviews come as one long line, with wide
gaps where the sections were and the source cards it showed mixed in. `answer_html` turns any of them into plain
HTML: paragraphs, headings, numbered items with their notes, bullet lists and tables. Only the layout changes.
Every word is kept, escaped, with the tracked brands marked. The exceptions are two bits of Google's page that
are not the answer: the "Shared" button label, and the logo text it repeats before a name ("Brevo Brevo: ...").
"""
import html
import math
import re
from collections import Counter

from . import score

e = html.escape

_NUM = re.compile(r"^(\d{1,2}[.)])\s+(\S.*)$")
_BULLET = re.compile(r"^[-*\u2022]\s+(\S.*)$")
_HEAD = re.compile(r"^#{1,6}\s+(\S.*)$")
_LABEL = re.compile(r"^([A-Z0-9][^:.!?*]{0,58}):\s+(\S.*)$")             # "My take: ..." or "Best for sales teams: ..."
_PIPE = re.compile(r"^\|.*\|$")
_RULE = re.compile(r"^\|[\s:|-]*-[\s:|-]*\|$")                            # |---|:---:|
_ITEM = re.compile(r"(?<=[.!?])\s+(?=[A-Z][^.!?:\n]{1,58}:\s)")           # Google: "... tools. Best for sales - Pipedrive: ..."
_GLUED = re.compile(r"(?<=[A-Za-z0-9)]\.)(?=[A-Z][a-z]{2,})|(?<=\))(?=[A-Z][\w' ]{2,40}:\s)")  # Google: "teams.Why it's easy: ...", "(Best Value)Key features: ..."
_TAIL = re.compile(r"^(.*[.!?](?:\*\*)?)\s+([A-Z][^.!?:;,]{2,60}:?)$")    # Google: "... simplicity. Top Picks by Team Need"
_DATED = re.compile(r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.? \d{1,2}, \d{4}\s*(?:\u2014|-)")
STOP = {"num", "head", "grid", "pipe"}                                     # what ends a numbered item's notes


def marked(text, roster):
    """The text, escaped, with every tracked brand name marked. One pass, so marks never nest. Roster entries
    flagged "untracked" (names the engines list that you do not track) help find tables but are not marked."""
    spans = []
    for b in roster:
        if b.get("untracked"):
            continue
        for term in [b["name"]] + list(b["aliases"]):
            if term.strip():
                spans += [(x.start(), x.end(), b["own"]) for x in score._pattern(term).finditer(text)]
    out, pos = [], 0
    for a, z, own in sorted(spans, key=lambda x: (x[0], -x[1])):     # at the same place the longest name wins
        if a < pos:
            continue
        out.append(e(text[pos:a]) + f'<mark{" class=\"me\"" if own else ""}>{e(text[a:z])}</mark>')
        pos = z
    return "".join(out) + e(text[pos:])


def _inline(text, roster):
    """One line: escaped, brands marked, **bold** and *italic* kept as such, stray markdown dropped."""
    out = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", marked(text, roster))
    out = re.sub(r"(?<![\w*])\*(?=\S)([^*\n]+?)(?<=\S)\*(?![\w*])", r"<em>\1</em>", out)
    return out.replace("**", "").replace("`", "")


def _labelled(text, roster):
    """A line that opens with a short label, "My take: ...", gets the label in bold."""
    m = _LABEL.match(text)
    return f"<strong>{_inline(m.group(1), roster)}:</strong> {_inline(m.group(2), roster)}" if m else _inline(text, roster)


def _short(x):
    """A heading, or one cell of a table: a few words with no full stop."""
    return len(x) <= 60 and not x.endswith((".", "!", "?", ":", ";", ",")) and not x.startswith("|")


def _ends(x):
    return x.rstrip("*").endswith((".", "!", "?"))


def _titled(s):
    words = re.findall(r"[A-Za-z][\w'&-]*", s)
    return 1 <= len(words) <= 7 and sum(w[0].isupper() for w in words) * 2 > len(words)


def _highlights(t):
    """Google marks the passage it highlights. It reads as bold."""
    t = re.sub(r" ?\[Highlight start\] ?", " **", t)
    return re.sub(r"\*\* +(?=[.,;:!?)])", "**", re.sub(r" ?\[Highlight end\] ?", "** ", t))


def _google(t, roster):
    """Google's answers come as one line. A wide gap ends a section; a label after a full stop starts an item;
    a full stop with no space after it was a line break; a few title-case words closing a section head the next
    one; and an item's number, left at the end of the section before, goes back in front of it."""
    t = re.sub(r"^\s*Shared (?=[A-Z])", "", t)
    t = re.sub(r"\b([A-Z][\w.&'+-]*(?: [A-Z][\w.&'+-]*){0,3}) \1(?= ?:)", r"\1", t)          # "Brevo Brevo : ..." (logo, then name)
    t = re.sub(r"\( (?=\S)", "(", re.sub(r"(?<=\S) ([,.;:!?)])", r"\1", t))                  # "bots , rule-based": a link's edge, not a gap
    names = sorted((x for b in roster for x in [b["name"]] + list(b["aliases"]) if len(x) > 2), key=len, reverse=True)
    named = re.compile(r"(?<=[.!?])\s+(?=(?:%s)\s+[A-Z])" % "|".join(map(re.escape, names))) if names else None
    lines = []
    for seg in re.split(r"\s{2,}", t.strip()):
        for part in (x for y in _ITEM.split(seg.strip()) for x in (named.split(y) if named else [y])):     # ". Klaviyo Built for ...": a new item
            for piece in _GLUED.split(part):
                piece = piece.strip()
                m = _TAIL.match(piece)
                if m and _titled(m.group(2)):
                    lines += [m.group(1), m.group(2)]
                elif piece:
                    lines.append(piece)
    for i in range(len(lines) - 1):                                           # "... use cases: 1." + "Less Annoying CRM"
        if m := re.search(r"(?<=[.:!?)])\s+(\d{1,2}[.)])$", lines[i]):
            lines[i], lines[i + 1] = lines[i][:m.start()], f"{m.group(1)} {lines[i + 1]}"
    return [x for x in lines if x]


def _units(blocks, google):
    """Each block (the lines between blank lines) as the parts it is made of."""
    out = []
    for n, b in enumerate(blocks):
        lines = [x.strip() for x in b]
        if len(lines) >= 2 and all(_PIPE.match(x) for x in lines):
            out.append({"kind": "pipe", "lines": lines, "block": n})
            continue
        if len(lines) >= 3 and not any(_NUM.match(x) or _BULLET.match(x) or _HEAD.match(x) for x in lines):
            ends = sum(_ends(x) for x in lines)
            if len(lines) >= 4 and ends * 2 < len(lines):
                out.append({"kind": "grid", "lines": lines, "block": n})      # a table that came one cell per line
                continue
            if ends >= len(lines) - 1:
                out.append({"kind": "list", "lines": lines, "block": n})      # one point per line, the bullets gone
                continue
        for raw, x in zip(b, lines):
            u = {"block": n, "indent": raw[:1] in (" ", "\t"), "text": x}
            if m := _HEAD.match(x):
                u.update(kind="head", text=m.group(1))
            elif _NUM.match(x):
                u["kind"] = "num"
            elif m := _BULLET.match(x):
                u.update(kind="bullet", text=m.group(1))
            elif google and (x.endswith(("...", "\u2026")) or _DATED.search(x) or re.search(r"\w\u00b7\w", x)):
                u["kind"] = "snip"                                            # a source card Google showed
            else:
                u["kind"] = "short" if _short(x) else "text"
            out.append(u)
    return out


def _shape(c, fine=False):
    """What kind of cell, feature by feature: a sentence, a number or price, a long cell; with `fine`, also a
    name or label (two words at most) rather than a phrase."""
    return (_ends(c), bool(re.search(r"[$\u20ac\u00a3\d]", c)), len(c) > 60) + ((len(c.split()) > 2,) if fine else ())


def _fit(data, w, fine):
    """How well each column holds one kind of cell, 0 to 1: per feature, the share of cells that agree with
    their column, averaged over the features. One odd cell costs little; the wrong width costs a lot."""
    shapes = [[_shape(r[j], fine) for r in data] for j in range(w)]
    n = len(shapes[0][0])
    return sum(max(Counter(x[f] for x in col).values()) for col in shapes for f in range(n)) / (len(data) * w * n)


def _grid(cells, roster, leads=(0, 1), exact=False):
    """Rows and columns back from a table that came one cell per line. -> (before, header, rows, after) or None.

    A reading is a row width plus how many cells before the table are a heading. `leads` lists the counts to try.
    It is none when a line ending in a colon introduced the table, or when the cells are `exact`ly one table.
    A reading must have a header row and every tracked brand in one column, the first or the last. Each column
    must hold one kind of cell: names, phrases, sentences or prices. When two readings fit equally well, it gives
    up, because rows read wrongly would pin one brand's words on another."""
    names = [t.lower() for b in roster for t in [b["name"]] + list(b["aliases"]) if t.strip()]
    at = [i for i, c in enumerate(cells) if len(c) <= 40 and any(c.lower() == n or c.lower().startswith((n + " ", n + "(", n + ",")) for n in names)]
    gap = 0
    for x, y in zip(at, at[1:]):
        gap = math.gcd(gap, y - x)
    n, options = len(cells), []
    for w in range(2, 7):
        if gap and gap % w:
            continue
        for lead in leads:
            trail = (n - lead) % w
            if trail > (0 if exact or not gap else 2) or (not gap and lead) or (at and (at[0] < lead or at[-1] >= n - trail)):
                continue                                                      # with no brands to go by, every cell must fit
            rows = [cells[i:i + w] for i in range(lead, n - trail, w)]
            first, col = divmod(at[0] - lead, w) if at else (1, 0)          # the first row, and the column, of a tracked brand
            if first < 1 or col not in (0, w - 1) or len(rows) - 1 < (2 if gap else 3):
                continue
            kinds = [Counter(_shape(r[j], True) for r in rows[1:]).most_common(1)[0][0] for j in range(w)]
            if not gap and len(set(kinds)) == 1:
                continue                                                      # every column the same kind: a list, not a table
            options.append((_fit(rows[1:], w, False), _fit(rows[1:], w, True), w, lead, trail))
    if not options or max(o[0] for o in options) < (0.8 if gap else 0.9):
        return None
    top = [o for o in options if o[0] >= max(x[0] for x in options) - 0.1]
    top = [o for o in top if o[1] >= max(x[1] for x in top) - 0.02]
    widths = sorted({o[2] for o in top})
    if len({o[3] for o in top}) > 1 or any(x % widths[0] for x in widths):
        return None                                                           # more than one way to read the rows
    _, _, w, lead, trail = next(o for o in top if o[2] == widths[0])         # a width that fits as well as its multiples
    rows = [cells[i:i + w] for i in range(lead, n - trail, w)]
    return cells[:lead], rows[0], rows[1:], cells[n - trail:]


def _table(head, rows, roster):
    cell = lambda tag, c: f"<{tag}>{_inline(c, roster)}</{tag}>"
    return ("<table>" + (f'<tr>{"".join(cell("th", c) for c in head)}</tr>' if head else "")
            + "".join(f'<tr>{"".join(cell("td", c) for c in r)}</tr>' for r in rows) + "</table>")


def _pipe(lines, roster):
    rows, head = [], None
    for i, x in enumerate(lines):
        if _RULE.match(x):
            if i == 1 and rows:
                head = rows.pop()
            continue
        rows.append([c.strip() for c in x.strip().strip("|").split("|")])
    return _table(head, rows, roster)


def _ul(lines, roster):
    return f'<ul>{"".join(f"<li>{_labelled(x, roster)}</li>" for x in lines)}</ul>'


def _item(u, notes, roster):
    """A numbered item and its notes, as a list under it. Four or more short notes in a row that make a table
    come out as one."""
    num, body = _NUM.match(u["text"]).groups()
    title = f"<strong>{_inline(body, roster)}</strong>" if len(body) <= 80 and "**" not in body else _labelled(body, roster)
    out, pending, k = [], [], 0
    while k < len(notes):
        j = k
        while j < len(notes) and notes[j]["kind"] == "short":
            j += 1
        if j - k >= 4 and _grid([x["text"] for x in notes[k:j]], roster, (0,)):
            out += ([_ul(pending, roster)] if pending else []) + [_cells([x["text"] for x in notes[k:j]], roster, (0,))]
            pending, k = [], j
            continue
        j = max(j, k + 1)
        pending += [x for n in notes[k:j] for x in (n["lines"] if "lines" in n else [n["text"]])]
        k = j
    out += [_ul(pending, roster)] if pending else []
    return f'<div class="item"><p class="it"><span class="num">{e(num)}</span> {title}</p>{"".join(out)}</div>'


def _last_notes(units, k, j, taken, ends):
    """Where the last item of a list stops, when the engine dropped the list markers and nothing else says.
    Earlier items that all close on the same kind of line ("Explore X", "X website") say it; else the last
    item takes no more lines than any earlier one did. A closing paragraph is then not read as its note."""
    first = {x.split()[0] for x in ends if x.split()}
    last = {x.split()[-1] for x in ends if x.split()}
    for word, at in ((first, 0), (last, -1)):
        if len(ends) >= 2 and len(word) == 1:
            sign = word.pop()
            for i in range(k + 1, j):
                words = units[i].get("text", "").split()
                if words and words[at] == sign:
                    return i + 1
    return min(j, k + 1 + max(taken, default=0))


def answer_html(text, roster):
    """An engine's answer as HTML to read: see the module notes."""
    text = _highlights(text or "")
    google = "\n" not in text.strip()
    if google:
        blocks = [[x] for x in _google(text, roster)]
    else:
        blocks = [b for b in ([x for x in p.split("\n") if x.strip()] for p in re.split(r"\n[ \t]*\n", text)) if b]
    units = _units(blocks, google)
    flat = not any(u.get("indent") or u["kind"] == "bullet" for u in units)  # the engine dropped its list markers
    number = lambda u: int(re.match(r"\d+", u["text"]).group())
    out, k, taken, ends, last = [], 0, [], [], 0
    while k < len(units):
        u = units[k]
        kind = u["kind"]
        if kind == "num":
            if number(u) <= last:
                taken, ends = [], []                                          # the numbering starts again: a new list
            last = number(u)
            j = k + 1
            while j < len(units) and units[j]["kind"] not in STOP and (
                    flat or units[j]["block"] == u["block"] or units[j].get("indent") or units[j]["kind"] == "bullet"):
                j += 1
            nxt = units[j] if j < len(units) else None
            if flat and not (nxt and nxt["kind"] == "num" and number(nxt) > last):
                j = _last_notes(units, k, j, taken, ends)
            taken.append(j - k - 1)
            if j - k > 1 and "text" in units[j - 1]:
                ends.append(units[j - 1]["text"])
            out.append(_item(u, units[k + 1:j], roster))
            k = j
            continue
        j, intro = k + 1, k > 0 and units[k - 1].get("text", "").endswith(":")
        if kind in ("bullet", "short"):
            while j < len(units) and units[j]["kind"] == kind:
                j += 1
        if kind == "bullet":
            out.append(_ul([x["text"] for x in units[k:j]], roster))
        elif kind == "short" and j - k >= 4:
            out.append(_cells([x["text"] for x in units[k:j]], roster, (0,) if intro else (0, 1)))     # four short lines in a row: a table
        elif kind == "short":
            out += [f'<p class="h">{_inline(x["text"], roster)}</p>' for x in units[k:j]]
        elif kind == "grid":
            out.append(_cells(u["lines"], roster, (0,), exact=True))
        elif kind == "pipe":
            out.append(_pipe(u["lines"], roster))
        elif kind == "list":
            out.append(_ul(u["lines"], roster))
        elif kind == "head":
            out.append(f'<p class="h">{_inline(u["text"], roster)}</p>')
        elif kind == "snip":
            out.append(f'<p class="snip">{_inline(u["text"], roster)}</p>')
        elif u["text"].endswith(":"):                                         # "I'd look for:" and the points under it
            while j < len(units) and units[j]["kind"] == "text" and len(units[j]["text"]) <= 160 and not units[j]["text"].endswith(":"):
                j += 1
            lead = f'<p class="h">{_inline(u["text"], roster)}</p>' if len(u["text"]) <= 60 and _titled(u["text"]) else f"<p>{_labelled(u['text'], roster)}</p>"
            out.append(lead + (_ul([x["text"] for x in units[k + 1:j]], roster) if j - k > 2 else
                                                                   "".join(f"<p>{_labelled(x['text'], roster)}</p>" for x in units[k + 1:j])))
        else:
            out.append(f"<p>{_labelled(u['text'], roster)}</p>")
        k = j
    return "".join(out)


def _cells(cells, roster, leads=(0, 1), exact=False):
    """Cells that lost their table: the table back if its rows can be told apart, else the cells one per line."""
    g = _grid(cells, roster, leads, exact)
    if not g:
        return _ul(cells, roster) if all(len(c) <= 40 for c in cells) else f'<p class="cells">{"<br>".join(_inline(c, roster) for c in cells)}</p>'
    before, head, rows, after = g
    return ("".join(f'<p class="h">{_inline(x, roster)}</p>' for x in before) + _table(head, rows, roster)
            + "".join(f'<p class="h">{_inline(x, roster)}</p>' for x in after))
