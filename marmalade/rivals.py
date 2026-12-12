"""The rival board: each competitor in turn, what it wins and how.

For each tracked rival: its share of answers against yours, the questions where it is named most (it owns them), its own
pages the answers cite and how often, and its pages cited for the first time since the scan before. That is the brief
for beating it: the questions to take, the pages to answer, and what it just shipped. Read from stored answers: free.
"""
from . import score


OWN_ANSWERS, OWN_GAP = 3, 0.05   # a rival owns a question named most in at least 3 answers, 5 points or more ahead of you


def board(m, cfg=None, limit=3):
    """-> [{"brand", "domain", "visibility", "you", "owns": [{"prompt", "share", "you"}], "pages": [{"url", "answers"}], "new_pages": [...]}],
    rivals by share of answers, most named first."""
    me = m["brand"]
    doms = {c.name: c.domain for c in cfg.competitors} if cfg is not None else m.get("rival_domains") or {}
    you = m["me"]["visibility"]
    new = (m.get("changes") or {}).get("new_rival_pages") or []
    out = []
    for b in m.get("board") or []:
        if b["brand"] == me or not b["answers"]:
            continue
        name, dom = b["brand"], doms.get(b["brand"], "")
        owns = [{"prompt": p["prompt"], "share": p["winner_visibility"], "you": p["visibility"], "answers": p["answers"]}
                for p in m.get("prompts") or [] if p.get("winner") == name and p["answers"] >= OWN_ANSWERS
                and p["winner_visibility"] - p["visibility"] >= OWN_GAP]
        owns.sort(key=lambda o: -(o["share"] - o["you"]))
        pages = [{"url": p["url"], "answers": p["answers"]} for p in (m.get("sources") or {}).get("pages") or []
                 if dom and p["kind"] == "competitor" and (score.domain(p["url"]) == dom or score.domain(p["url"]).endswith("." + dom))]
        band = max(m["me"].get("margin") or 0, b.get("margin") or 0)
        side = "even" if abs(b["visibility"] - you) <= band else "ahead" if b["visibility"] > you else "behind"
        row = {"brand": name, "domain": dom, "visibility": b["visibility"], "answers": b["answers"], "you": you, "side": side, "owns": owns,
               "pages": pages[:4], "new_pages": [r for r in new if r.get("brand") == name][:3]}
        if row["owns"] or row["pages"] or row["new_pages"]:     # a rival that wins nothing and is cited nowhere has nothing to beat
            out.append(row)
    return out[:limit]


def text(rows, me):
    if not rows:
        return "No rival owns a question or has a cited page in the stored answers yet."
    out = [f"A rival owns a question when it is named most in at least {OWN_ANSWERS} answers, {round(OWN_GAP * 100)} points or more ahead of you.", ""]
    for r in rows:
        side = {"ahead": "ahead of you", "behind": "behind you", "even": "too close to call"}[r["side"]]
        out.append(f"{r['brand']}: named in {r['visibility'] * 100:.0f}% of {r['answers']} answers ({me}: {r['you'] * 100:.0f}%), {side}.")
        if r["owns"]:
            o = r["owns"][0]
            out.append(f"  Take first: \"{o['prompt']}\", where it leads you by {round((o['share'] - o['you']) * 100)} points. "
                       f"See what its cited pages have that yours lack: marmalade why \"{o['prompt']}\"")
            out.append(f"  Owns {len(r['owns'])} question{'s' if len(r['owns']) != 1 else ''}:")
            out += [f"    {o['prompt']}  ({o['share'] * 100:.0f}% against your {o['you'] * 100:.0f}%, {o['answers']} answers)" for o in r["owns"]]
        if r["pages"]:
            out.append("  Its pages the answers cite most:")
            out += [f"    {p['url']}  ({p['answers']} answers)" for p in r["pages"][:3]]
        for p in r["new_pages"]:
            out.append(f"  New since the scan before: {p['url']} ({p['answers']} answers)")
        out.append("")
    return "\n".join(out).rstrip()


def html(rows, me, L=None):
    """The board as cards, one per rival -> HTML, or "" with no rival to beat."""
    import html as h_
    e, L = h_.escape, L or (lambda s, **k: s.format(**k) if k else s)
    if not rows:
        return ""
    pct = lambda v: f"{v * 100:.0f}%"
    cards = []
    for r in rows:
        owns = "".join(f'<li>{e(o["prompt"])} <span class="note">{pct(o["share"])} {e(L("against your"))} {pct(o["you"])}</span></li>' for o in r["owns"][:4])
        more = f'<li class="note">{L("and {n} more", n=len(r["owns"]) - 4)}</li>' if len(r["owns"]) > 4 else ""
        pages = "".join(f'<li class="wrap">{e(p["url"].split("//", 1)[-1])} <span class="note">{L("{n} answers", n=p["answers"])}</span></li>' for p in r["pages"][:3])
        new = "".join(f'<li class="wrap"><span class="chip">{e(L("New"))}</span> {e(p["url"].split("//", 1)[-1])} <span class="note">{L("{n} answers", n=p.get("answers", 0))}</span></li>'
                      for p in r["new_pages"])
        chip = {"ahead": ("bad", L("named more than you")), "behind": ("good", L("named less than you")), "even": ("", L("too close to call"))}[r["side"]]
        first = (f'<p style="margin:0"><b>{L("Take first")}:</b> {e(r["owns"][0]["prompt"])} '
                 f'<span class="note">{L("it leads you by {n} points", n=round((r["owns"][0]["share"] - r["owns"][0]["you"]) * 100))}</span></p>') if r["owns"] else ""
        cards.append(f'<div class="card rv"><div class="rv-h"><b>{e(r["brand"])}</b><span class="chip {chip[0]}">{chip[1]}</span></div>'
                     f'<div class="note">{L("{brand} {theirs}, you {yours}, of {n} answers", brand=e(r["brand"]), theirs=pct(r["visibility"]), yours=pct(r["you"]), n=r["answers"])}</div>'
                     + first
                     + (f'<div class="pf-l">{L("Questions it owns")}</div><ul>{owns}{more}</ul>' if owns else "")
                     + (f'<div class="pf-l">{L("Its pages the answers cite")}</div><ul>{pages}{new}</ul>' if pages or new else "")
                     + "</div>")
    return (f'<h2>{L("Rival board")}</h2><p class="note">{L("What each rival wins and how. A rival owns a question when it is named most there, in at least 3 answers and 5 points or more ahead of you. Take first is the question it leads by most. New marks a page of theirs cited for the first time since the scan before.")}</p>'
            f'<div class="proof">{"".join(cards)}</div>')
