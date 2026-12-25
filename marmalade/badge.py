"""A badge for your README: how often AI names you, as a shields.io badge.

`marmalade badge` writes marmalade-badge.json in the shape shields.io reads from any public address
(https://shields.io/badges/endpoint-badge), and prints two Markdown snippets: a static badge that is
right today, and a live one that follows the JSON file wherever you publish it. The scheduled scan
rewrites the file after every run, and its publish job serves it next to the report on GitHub Pages.
"""
import urllib.parse

COLOR = "b85a00"
LABEL = "named by AI"
LINK = "https://github.com/AlexjComeau/marmalade"     # where the badge leads unless --link says otherwise
FILE = "marmalade-badge.json"
READY_LABEL = "AI-readiness"


def message(m):
    """'41% of answers' for a report's numbers, 'no answers yet' before the first scan."""
    if not m.get("answers"):
        return "no answers yet"
    return f"{round(m['me']['visibility'] * 100)}% of answers"


def endpoint(m, label=LABEL):
    """The JSON shields.io reads: schemaVersion, label, message, color, and an hour of caching."""
    return {"schemaVersion": 1, "label": label, "message": message(m), "color": COLOR, "cacheSeconds": 3600}


def _part(text):
    """Text inside a static shields.io address: a dash would split the badge, an underscore is a space."""
    return urllib.parse.quote(text.replace("-", "--").replace("_", "__"), safe="")


def static_url(m, label=LABEL):
    return f"https://img.shields.io/badge/{_part(label)}-{_part(message(m))}-{COLOR}"


def ready(score, link=None):
    """The Markdown for a README badge with a site's AI-readiness score from `marmalade audit`. It is static: right on
    the day of the audit, so paste it again after a fix. A click leads to how the score is computed."""
    link = link or LINK + "/blob/main/docs/audit.md"
    return f"[![{READY_LABEL}: {score} of 100](https://img.shields.io/badge/{_part(READY_LABEL)}-{_part(f'{score}/100')}-{COLOR})]({link})"


def live_url(json_url):
    return "https://img.shields.io/endpoint?url=" + urllib.parse.quote(json_url, safe="")


def json_url(report_url):
    """Where the file will be once the scheduled scan publishes it: next to the report, if [report] url is set."""
    if not report_url:
        return None
    base = report_url.strip()
    if base.lower().endswith(".html"):
        base = base.rsplit("/", 1)[0]
    return base.rstrip("/") + "/" + FILE


def snippets(m, label=LABEL, link=LINK, report_url=None):
    """-> [(what it is, Markdown)]: the static badge, then the live one."""
    alt = f"{label}: {message(m)}"
    out = [("Static, right today (paste it again after each scan)", f"[![{alt}]({static_url(m, label)})]({link})")]
    where = json_url(report_url) or "PUBLIC-ADDRESS-OF-" + FILE
    out.append(("Live, follows " + FILE + " wherever you publish it", f"[![{label}]({live_url(where)})]({link})"))
    return out
