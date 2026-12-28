"""`audit --html`: the audit as one file to hand to a colleague or a client. It opens in any browser, runs no script and
fetches nothing. Its sentences come from the functions that print the audit in the terminal, so the two say the same.

Much of what it shows was written by other people's websites (titles, addresses, robots.txt lines), so every string is
escaped, only http and https addresses become links, and a Content-Security-Policy stops anything else from loading."""
import calendar
import datetime
import html
import os
import re
from pathlib import Path

from . import __version__, benchmark, compare, ready, report, research, services, sweep

MARKER = "<!-- marmalade audit page -->"        # how a page this command wrote is told from any other file
FILE = "marmalade-audit.html"
POLICY = "default-src 'none'; style-src 'unsafe-inline'; img-src data:"
SHOWN = 10                                      # pages listed per problem before the rest fold away
# characters that reorder the line they sit in, or break it
_HIDDEN = re.compile(r"[\u061c\u200e\u200f\u2028-\u202e\u2066-\u2069]")

# colours are the report's own, so what tests/test_a11y.py holds them to holds here too
EXTRA = """
main{max-width:860px}h3{font-size:15px;font-weight:650;margin:22px 0 4px}h4{font-size:14px;font-weight:650;margin:16px 0 2px}
.score{font-size:64px;font-weight:700;letter-spacing:-2px;line-height:1.1;margin:18px 0 6px}.score small{font-size:20px;font-weight:500;letter-spacing:0;color:var(--ink2)}
p,h1,h2,h3,h4,li,dd{overflow-wrap:anywhere}p{margin:0 0 8px}
.checks,.pages{list-style:none;margin:0 0 12px;padding:0}.checks>li{display:grid;grid-template-columns:88px minmax(0,1fr);gap:0 10px;padding:12px 0;border-bottom:1px solid var(--grid)}
.checks>li>span{justify-self:start;align-self:start}.checks b{display:block;font-weight:600}.checks .why{display:block}.why{color:var(--ink2)}.todo{display:block;margin-top:6px}
code{font-size:13px;background:var(--chip);border-radius:6px;padding:1px 5px;overflow-wrap:anywhere}
.cmd{display:block;margin-top:4px;padding:8px 10px;white-space:pre-wrap;user-select:all;-webkit-user-select:all}
.pages li{padding:5px 0;border-bottom:1px solid var(--grid)}.pages a,.pages .at{margin-right:10px;color:var(--ink)}
.vs th,.vs td{text-align:center;padding:7px 8px}.vs thead th:first-child{text-align:left}.vs thead th{white-space:normal;overflow-wrap:anywhere;min-width:112px;vertical-align:bottom}
.vs th[scope=row]{text-align:left;white-space:normal;color:var(--ink);font-weight:400;font-size:13.5px;min-width:130px;position:sticky;left:0;background:var(--page)}
.vs th[scope=colgroup]{text-align:left;color:var(--ink);font-weight:650;padding-top:16px}
footer p{margin:0 0 6px}footer a{color:var(--ink2)}footer code{color:var(--ink2)}
.scroll:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
@media print{.score{font-size:48px}.vs th[scope=row]{position:static;background:none}details>summary{display:none}details::details-content{content-visibility:visible;display:block}}
"""


def e(text):
    """Any string, safe as text or inside a quoted attribute. Control characters and lone surrogates are taken out."""
    text = _HIDDEN.sub("", research._CTRL.sub("", str(text))).encode("utf-8", "replace").decode("utf-8")
    return html.escape(text, quote=True)


def _said(sentence):
    """One of the tool's own sentences, with what it puts between backticks set as code."""
    said = re.sub(r"`([^`]+)`", r"<code>\1</code>", e(sentence))
    return re.sub(r"(?<=\s)(--[a-z]+)", r'<span class="nw">\1</span>', said)      # a flag is not broken at its dashes


def _address(url, name):
    """A page's address: a link only when it is a web address, otherwise the same words as plain text."""
    if str(url).lower().startswith(("http://", "https://")):
        return f'<a href="{e(url)}" title="{e(url)}" rel="noopener noreferrer">{e(name)}</a>'
    return f'<span class="at">{e(name)}</span>'


def _chip(word):
    kind = {"pass": " good", "FIX": " bad"}.get(word, "")
    return f'<span class="chip{kind}">{e(word)}</span>'


def _checks(site, res):
    out = []
    for title, rows in services.audit_groups(res):
        out.append(f'<h2>{e(title)}</h2><ul class="checks">')
        for key, ok, detail in rows:
            out.append(f"<li>{_chip('not checked' if ok is None else 'pass' if ok else 'FIX')}<div><b>{e(services.AUDIT_LABELS.get(key, key))}</b>"
                       f'<span class="why">{e(detail)}</span>')
            if ok is not None and not ok:
                what, command = ready.title(key), ready.fix(key, site)
                if what or command:
                    out.append(f'<span class="todo">{e(what)}' + (":" if what and command else "")
                               + (f' <code class="cmd">{e(command)}</code>' if command else "") + "</span>")
            out.append("</div></li>")
        out.append("</ul>")
    return "".join(out)


def _table(made):
    """The comparison as a table, then the two lists under it."""
    cols = made["sites"]
    head = "".join(f'<th scope="col">{e(c["site"])}{" (you)" if c["you"] else ""}</th>' for c in cols)
    line = lambda label, cells: f'<tr><th scope="row">{e(label)}</th>{"".join(f"<td>{c}</td>" for c in cells)}</tr>'
    top, groups = compare.rows(made)
    body = [line(label, [e(c) for c in cells]) for label, cells in top]
    for title, found in groups:
        body.append(f'<tr><th scope="colgroup" colspan="{len(cols) + 1}">{e(title)}</th></tr>')
        body += [line(label, [e(c) if c == "-" else _chip(c) for c in cells]) for label, cells in found]
    out = [f'<h2>{e(compare.heading(made))}</h2><div class="scroll" tabindex="0" role="region" aria-label="Sites side by side">'
           f'<table class="vs"><thead><tr><th scope="col">Check</th>{head}</tr></thead><tbody>{"".join(body)}</tbody></table></div>']
    out += [f'<p class="note">{e(n)}</p>' for n in compare.notes(made)]
    if why := compare.nothing_to_compare(made):
        return "".join(out) + f"<p>{e(why)}</p>"
    for title, found in (("They pass and you fail", made["they_pass_you_fail"]), ("You pass and they fail", made["you_pass_they_fail"])):
        out.append(f"<h3>{title}</h3>")
        if not found:
            out.append("<p>nothing</p>")
            continue
        out.append('<ul class="pages">')
        for x in found:
            todo = (f'<code class="cmd">{e(x["fix"])}</code>' if x.get("fix") else
                    f'<span class="todo">to do: {e(x["what"])}</span>' if x.get("what") else "")
            out.append(f"<li><b>{e(ready.LABELS[x['check']])}</b>: {e(', '.join(x['sites']))}{todo}</li>")
        out.append("</ul>")
    return "".join(out)


def _listed(rows, same):
    """The pages with one problem: the first few, and every other one folded under them."""
    def items(some):
        return "".join(f"<li>{_address(url, name)}" + ("" if same else f'<span class="why">{e(why)}</span>') + "</li>" for url, name, why in some)

    out = f'<ul class="pages">{items(rows[:SHOWN])}</ul>'
    if len(rows) > SHOWN:
        out += f'<details><summary>and {len(rows) - SHOWN:,} more</summary><ul class="pages">{items(rows[SHOWN:])}</ul></details>'
    return out


def _every_page(result, site):
    """What `--all` found, with every page of every problem."""
    out = [f"<h2>Every page of {e(site)}</h2>"]
    out += [f"<p>{_said(x)}</p>" for x in sweep.intro(result) + sweep.not_judged(result)]
    part = None
    for section, heading, same, rows in sweep.problems(result, site):
        if section != part:
            part = section
            out.append(f"<h3>{e(section)}</h3>")
        out.append(f"<h4>{e(heading)}" + (f": {e(same)}" if same else "") + "</h4>" + _listed(rows, same))
    if later := sweep.unread_pages(result, site):
        out.append(f"<h3>{e(sweep.UNREAD_TITLE)}</h3>" + _listed(later, ""))
    if result["with_a_problem"]:
        out.append(f"<p>{e(sweep.UNCHANGED)}</p>")
    return "".join(out)


def _basis(score):
    """What the number at the top is, true whether or not a fault held it down, and what it does not say."""
    held = (f'Here "{ready.LABELS[score["capped_by"]]}" did: without that limit the score would be higher.' if score["capped_by"]
            else "No such fault lowered the score here.")
    return ("Each check has a weight. The score, out of 100, comes from the weight of the checks that passed, out of the weight of those "
            "that could be judged. A few faults hold it down whatever else passes, such as robots.txt turning the answer bots away or a "
            f"home page with almost no text before JavaScript runs. {held} It is about whether AI bots can read the site. It says nothing "
            "about whether AI recommends anyone.")


def page(site, res, command, *, today=None, extra="", swept=None, made=None, notes=(), kit=False):
    """The whole file, or "" when the site could not be judged: there is then nothing to hand on. `command` is how it was
    made, `extra` a project's lines about the pages AI answers cite, `swept` what `--all` found, `made` and `notes` what
    `--vs` built."""
    s = ready.score(res)
    if not s:
        return ""
    day = today or datetime.date.today()
    body = [f'<p class="brand">{report.LOGO}</p>', f"<h1>{e(services.audit_heading(site))}</h1>",
            f'<p class="sub">Checked on {day.day} {calendar.month_name[day.month]} {day.year}</p>',
            f'<p class="score">{s["score"]} <small>of 100, AI-readiness</small></p>']
    closing = services.audit_closing(site, res, kit)
    held = [x for x in closing if x.startswith("The score is held")]
    body += [f"<p><strong>{e(x)}</strong></p>" for x in held]
    body += [f"<p>{e(x)}</p>" for x in (benchmark.place(benchmark.score_of(res), s["score"]), benchmark.common(res)) if x]
    body.append(_checks(site, res))
    body += [f"<p>{_said(x)}</p>" for x in closing if x not in held]
    if extra:
        body.append("<h2>Pages that AI answers cite</h2>" + "".join(f"<p>{e(x)}</p>" for x in extra.split("\n") if x))
    if made:
        body.append(_table(made) + "".join(f'<p class="note">{e(n)}</p>' for n in notes))
    if swept:
        body.append(_every_page(swept, site))
    body.append(f"<footer><p>{e(_basis(s))}</p>"
                f"<p>Made with <code>{e(command)}</code>, Marmalade {e(__version__)}, open source: "
                f'<a href="{report.REPO}" rel="noopener noreferrer">{report.REPO.removeprefix("https://")}</a></p></footer>')
    return (f'<!DOCTYPE html>\n{MARKER}\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
            f'<meta http-equiv="Content-Security-Policy" content="{POLICY}">\n'
            '<meta name="viewport" content="width=device-width,initial-scale=1">\n'
            f"<title>AI-readiness of {e(site)}: {s['score']} of 100</title>\n<style>{report.CSS}{EXTRA}</style>\n</head>\n"
            f"<body>\n<main>\n{chr(10).join(body)}\n</main>\n</body>\n</html>\n")


def blocked(path):
    """Why the page cannot go to `path`, or "". A file is replaced only when this command wrote it."""
    at = Path(path)
    if at.suffix.lower() not in (".html", ".htm"):
        return (f"`--html` takes a file name that ends in .html, and got \"{path}\". "
                "To name the site, put it before `--html`: `marmalade audit yoursite.com --html`.")
    start = f"<!DOCTYPE html>\n{MARKER}".encode()
    try:                                        # a name the system will not take raises on the first look, not only on writing
        if at.is_symlink():
            return f"{path} is a link to another file. Name the file itself."
        if at.is_dir() or not at.parent.is_dir():
            return f"Cannot write {path}: there is no folder to put it in, or it is a folder itself."
        try:
            os.lstat(at)
        except FileNotFoundError:
            return ""
        if not at.is_file():
            return f"Cannot write {path}: it is not an ordinary file."
        with open(at, "rb") as f:
            head = f.read(200)
    except OSError as err:
        return f"Cannot write {path}: {err.strerror or err}."
    if head and not head.replace(b"\r\n", b"\n").startswith(start):
        return f"`--html` would replace {path}, which this command did not write. Name another file."
    return ""


def write(path, text):
    """Save the page -> "" or why it was not saved. The path is looked at again: reading every page takes a while."""
    if why := blocked(path):
        return why
    try:
        Path(path).write_text(text, encoding="utf-8")
    except OSError as err:
        return f"Could not write {path}: {err.strerror or err}."
    return ""
