"""Tell a Slack, Discord or Teams channel what the latest scan found.

Each webhook URL is a secret: it is read from the environment (or the project's .env file), never from
marmalade.toml. `marmalade notify --print` shows the messages without sending them.
"""
import http.client
import json
import os
import re
import unicodedata
import urllib.error
import urllib.request

from . import metrics
from .engines import ENGINES

ENV = "MARMALADE_SLACK_WEBHOOK"
ENVS = {"slack": ENV, "discord": "MARMALADE_DISCORD_WEBHOOK", "teams": "MARMALADE_TEAMS_WEBHOOK"}
LABELS = {"slack": "Slack", "discord": "Discord", "teams": "Teams"}
COLOR = 0xB85A00


def webhook(kind="slack"):
    """The webhook URL for one channel kind from the environment, or "" when none is set."""
    return os.environ.get(ENVS[kind], "").strip()


def webhooks():
    """Every channel with a webhook set -> {kind: url}, in the order Slack, Discord, Teams."""
    return {k: webhook(k) for k in ENVS if webhook(k)}


def _esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _bullets(items, limit=5):
    lines = ["• " + _esc(x) for x in items[:limit]]
    if len(items) > limit:
        lines.append(f"and {len(items) - limit} more")
    return "\n".join(lines)


def payload(m, actions=(), report_url=""):
    """The Slack message for one report: a plain-text fallback plus Block Kit blocks."""
    me, c = m["me"], m["changes"]
    label = lambda e: ENGINES.get(e, {}).get("label", e)
    section = lambda text: {"type": "section", "text": {"type": "mrkdwn", "text": text[:2900]}}
    band = f" (plus or minus {metrics.band(me) * 100:.0f} points)" if metrics.band(me) else ""
    numbers = (f"*Visibility* {me['visibility'] * 100:.0f}%{band}   *Cited* {me['citation'] * 100:.0f}%   "
               f"*Position* {'-' if me['position'] is None else format(me['position'], '.1f')}")
    if c and c["visibility"] is not None and c["visibility_before"] is not None:
        quiet = c.get("noise") is not None and abs(c["visibility"] - c["visibility_before"]) <= c["noise"]
        numbers += (f"\nLatest scan {metrics.date_text(c['day'])}: {c['visibility'] * 100:.0f}%, was {c['visibility_before'] * 100:.0f}% on {metrics.date_text(c['previous'])}"
                    + (" (within normal variation between scans)" if quiet else ""))
    blocks = [{"type": "header", "text": {"type": "plain_text", "text": f"{m['brand']}: named in {me['visibility'] * 100:.0f}% of AI answers"[:150]}},
              section(numbers)]
    if m.get("alerts"):
        blocks.append(section("*Needs a look*\n" + _bullets(m["alerts"])))
    if c and (c["gained"] or c["lost"]):
        fields = []
        for title, key in (("Now naming you", "gained"), ("No longer naming you", "lost")):
            if c[key]:
                rows = [f"{x['prompt']} ({label(x['engine'])})" for x in c[key]]
                fields.append({"type": "mrkdwn", "text": (f"*{title} ({len(rows)})*\n" + _bullets(rows, 4))[:1900]})
        blocks.append({"type": "section", "fields": fields})
    if c and c["new_own_pages"]:
        blocks.append(section("*Cited for the first time*\n" + _bullets(c["new_own_pages"], 3)))
    todo = [a for a in actions if a.get("status") == "open"]
    if todo:
        blocks.append(section(f"*Next on the plan*\n{_esc(todo[0]['title'])}\n_{_esc(todo[0]['why'])}_"))
    foot = f"{m['answers']:,} answers to {m['prompts_n']} questions on {m['engines_n']} engines over {m['days']} days"
    last = m.get("last_scan")
    if last:
        foot += f". Latest scan: {last['answers']} answers for ${last['cost']:.2f}"
    if report_url.strip().startswith(("https://", "http://")):
        foot += f". <{_esc(report_url.strip()).replace('|', '%7C')}|Open the report>"
    blocks.append({"type": "context", "elements": [{"type": "mrkdwn", "text": foot[:2900]}]})
    return {"text": _esc(metrics.digest(m).splitlines()[0]), "blocks": blocks}


def sections(m, actions=(), report_url=""):
    """The report message as plain parts, shared by Discord and Teams -> (title, [(heading or None, text)], footer,
    report url or ""). Markdown here is the small common set both read: **bold** and lines that start with "- "."""
    me, c = m["me"], m["changes"]
    label = lambda e: ENGINES.get(e, {}).get("label", e)
    band = f" (plus or minus {metrics.band(me) * 100:.0f} points)" if metrics.band(me) else ""
    numbers = (f"**Visibility** {me['visibility'] * 100:.0f}%{band}, **cited** {me['citation'] * 100:.0f}%, "
               f"**position** {'-' if me['position'] is None else format(me['position'], '.1f')}")
    if c and c["visibility"] is not None and c["visibility_before"] is not None:
        quiet = c.get("noise") is not None and abs(c["visibility"] - c["visibility_before"]) <= c["noise"]
        numbers += (f"\nLatest scan {metrics.date_text(c['day'])}: {c['visibility'] * 100:.0f}%, was {c['visibility_before'] * 100:.0f}% on {metrics.date_text(c['previous'])}"
                    + (" (within normal variation between scans)" if quiet else ""))
    parts = [(None, numbers)]
    dash = lambda items, limit=5: "\n".join("- " + str(x) for x in items[:limit]) + (f"\n- and {len(items) - limit} more" if len(items) > limit else "")
    if m.get("alerts"):
        parts.append(("Needs a look", dash(m["alerts"])))
    if c:
        for title, key in (("Now naming you", "gained"), ("No longer naming you", "lost")):
            if c[key]:
                parts.append((f"{title} ({len(c[key])})", dash([f"{x['prompt']} ({label(x['engine'])})" for x in c[key]], 4)))
        if c["new_own_pages"]:
            parts.append(("Cited for the first time", dash(c["new_own_pages"], 3)))
    todo = [a for a in actions if a.get("status") == "open"]
    if todo:
        parts.append(("Next on the plan", f"{todo[0]['title']}\n{todo[0]['why']}"))
    foot = f"{m['answers']:,} answers to {m['prompts_n']} questions on {m['engines_n']} engines over {m['days']} days"
    last = m.get("last_scan")
    if last:
        foot += f". Latest scan: {last['answers']} answers for ${last['cost']:.2f}"
    url = report_url.strip() if report_url.strip().startswith(("https://", "http://")) else ""
    return f"{m['brand']}: named in {me['visibility'] * 100:.0f}% of AI answers", parts, foot, url


def discord_payload(m, actions=(), report_url=""):
    """The Discord message for one report: one embed, which Discord renders with bold and bullets."""
    title, parts, foot, url = sections(m, actions, report_url)
    body = "\n\n".join((f"**{h}**\n" if h else "") + t for h, t in parts)
    embed = {"title": title[:256], "description": body[:4000], "color": COLOR, "footer": {"text": foot[:2000]}}
    if url:
        embed["url"] = url
    return {"content": "", "embeds": [embed]}


def teams_payload(m, actions=(), report_url=""):
    """The Teams message for one report: an Adaptive Card, the shape a Teams Workflows webhook takes."""
    title, parts, foot, url = sections(m, actions, report_url)
    body = [{"type": "TextBlock", "size": "Large", "weight": "Bolder", "wrap": True, "text": title}]
    for h, t in parts:
        if h:
            body.append({"type": "TextBlock", "weight": "Bolder", "wrap": True, "spacing": "Medium", "text": h})
        body.append({"type": "TextBlock", "wrap": True, "text": t})
    body.append({"type": "TextBlock", "wrap": True, "isSubtle": True, "size": "Small", "text": foot})
    return _card(body, url)


PAYLOADS = {"slack": payload, "discord": discord_payload, "teams": teams_payload}


def message(kind, m, actions=(), report_url=""):
    """The report message for one channel kind."""
    return PAYLOADS[kind](m, actions, report_url)


def _card(body, url=""):
    """An Adaptive Card inside the envelope a Teams Workflows webhook takes."""
    card = {"$schema": "http://adaptivecards.io/schemas/adaptive-card.json", "type": "AdaptiveCard", "version": "1.4", "body": body}
    if url:
        card["actions"] = [{"type": "Action.OpenUrl", "title": "Open the report", "url": url}]
    return {"type": "message", "attachments": [{"contentType": "application/vnd.microsoft.card.adaptive", "contentUrl": None, "content": card}]}


def plain(text, kind="slack"):
    """One line of text as the message each channel takes."""
    if kind == "discord":
        return {"content": text}
    if kind == "teams":
        return _card([{"type": "TextBlock", "wrap": True, "text": text}])
    return {"text": text}


_LINKS = str.maketrans("[]<>", "\uff3b\uff3d\uff1c\uff1e")          # the same shapes, wider: no channel reads them as a link or a mention
_MARKS = str.maketrans("*_~`|\\", "\uff0a\uff3f\uff5e\uff40\uff5c\uff3c")    # bold, italics, code and the like


def _inert(text):
    """Text from a site with its markup taken out and its addresses broken, by a space of no width, so nothing opens."""
    broken = text.translate(_MARKS).replace("://", ":\u200b//")
    return re.sub(r"(?<=\w)\.(?=[^\W\d_]{2})", "\u200b.", broken)


def _safe(text):
    """Any line of an alert: no control characters, nothing that reads as a mention or a masked link."""
    return "".join(" " if unicodedata.category(c)[0] == "C" and c != "\u200b" else c for c in text).translate(_LINKS).replace("@", "@\u200b")


def alert(title, lines, kind="slack"):
    """A short plain message, a first line and then one line per item, for `marmalade watch`. A line is text, or a pair
    [ours, theirs] where theirs was read from a site: it must not ping anyone or carry a link."""
    title, lines = _safe(title), [_safe(x if isinstance(x, str) else x[0] + _inert(x[1])) for x in lines]
    if kind == "discord":                   # 4: no previews under any address
        return {"content": "\n".join([title, *lines])[:2000], "allowed_mentions": {"parse": []}, "flags": 4}
    if kind == "teams":                     # one block per line: Teams runs single line breaks together
        return _card([{"type": "TextBlock", "weight": "Bolder", "wrap": True, "text": title}, *({"type": "TextBlock", "wrap": True, "text": t} for t in lines)])
    return {"text": _esc("\n".join([title, *lines]))[:30_000], "unfurl_links": False, "unfurl_media": False}


def test_payload(brand, kind="slack"):
    """The one-line message `marmalade notify --test` sends."""
    return plain(f"Marmalade can post here. Reports for {brand} will arrive in this channel.", kind)


def post(url, body, opener=urllib.request.urlopen, kind="slack"):
    """Send one message to an incoming webhook -> HTTP status. `body` is a payload dict or plain text."""
    name = LABELS.get(kind, "Slack")
    if not url.startswith("https://"):
        raise SystemExit("The webhook must be an https:// URL.")
    if isinstance(body, str):
        body = plain(body, kind)
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"}, method="POST")
    try:
        with opener(req, timeout=20) as r:
            return r.status
    except urllib.error.HTTPError as e:
        raise SystemExit(f"{name} refused the message ({e.code}: {e.read().decode('utf-8', 'replace')[:120]}). Check the webhook URL in {ENVS.get(kind, ENV)}.")
    except (urllib.error.URLError, http.client.HTTPException, OSError) as e:
        raise SystemExit(f"Could not reach {name}: {e}")


def post_all(m, actions=(), report_url="", opener=urllib.request.urlopen, log=None):
    """Post the report to every channel with a webhook set -> [kind, ...] that took it. One channel's trouble does not
    stop the others: `log` gets the complaint and the next channel is tried."""
    sent = []
    for kind, url in webhooks().items():
        try:
            post(url, message(kind, m, actions, report_url), opener, kind)
            sent.append(kind)
        except SystemExit as e:
            (log or print)(f"Not posted to {LABELS[kind]}. {e}")
    return sent
