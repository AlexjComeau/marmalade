"""Tell a Slack channel what the latest scan found.

The webhook URL is a secret: it is read from the environment (or the project's .env file), never from
marmalade.toml. `marmalade slack --print` shows the message without sending it.
"""
import http.client
import json
import os
import urllib.error
import urllib.request

from . import metrics
from .engines import ENGINES

ENV = "MARMALADE_SLACK_WEBHOOK"


def webhook():
    """The Slack webhook URL from the environment, or "" when none is set."""
    return os.environ.get(ENV, "").strip()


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
    band = f" (plus or minus {me['margin'] * 100:.0f} points)" if me.get("margin") else ""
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


def test_payload(brand):
    """The one-line message `marmalade slack --test` sends."""
    return {"text": f"Marmalade can post here. Reports for {brand} will arrive in this channel."}


def post(url, body, opener=urllib.request.urlopen):
    """Send one message to a Slack incoming webhook -> HTTP status. `body` is a payload dict or plain text."""
    if not url.startswith("https://"):
        raise SystemExit("The webhook must be an https:// URL.")
    if isinstance(body, str):
        body = {"text": body}
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"}, method="POST")
    try:
        with opener(req, timeout=20) as r:
            return r.status
    except urllib.error.HTTPError as e:
        raise SystemExit(f"Slack refused the message ({e.code}: {e.read().decode('utf-8', 'replace')[:120]}). Check the webhook URL in {ENV}.")
    except (urllib.error.URLError, http.client.HTTPException, OSError) as e:
        raise SystemExit(f"Could not reach Slack: {e}")
