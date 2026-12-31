---
description: Check a site for AI readers with the free checks, and draft what it is missing
argument-hint: "[your domain]"
---

Check the site `$ARGUMENTS` for AI readers (ask me for the domain if none was given). Every command here is
free, needs no key and only reads the site. Change nothing on the site or in its code unless I ask.

1. Run `marmalade --version`. If the command is missing, tell me it has to be installed first, as this
   plugin's README says, and wait for me to do it.
2. Run `marmalade audit <domain>`. It prints a score out of 100 and up to 19 checks in five groups. Tell me the
   score and what holds it down, then explain each `FIX` line in plain words with its fix. A `SKIP` could not
   be checked, so never call it a pass. Blocking the bots that only collect training data is my choice and
   costs no points.
3. Run `marmalade identity <domain>`. It checks that the home page says which company runs the site. Show me
   the JSON-LD it drafts, say that it goes in the home page's `<head>`, and ask me to check each link is mine.
   A `LOOK` line lists sites that share my name: ask me whether each is mine before you say anything about it.
4. If the audit marked llms.txt `FIX`, run `marmalade llms-txt <domain>` and show me the draft to review. It
   goes at `/llms.txt`.
5. Offer these, and run each only if I take it up:
   - Every page. `marmalade audit <domain> --all` reads the pages the sitemap lists (500 at most, `--pages N`
     changes that) and names the ones AI bots cannot read or use, with the reason. The score stays the same.
   - Rivals. `marmalade audit <domain> --vs RIVAL.com` (up to four) sets our sites side by side, check by
     check. Tell me what they pass that I fail.
   - Markdown twins, a plain Markdown copy of each page for AI bots. `marmalade twins <domain> --check` asks
     for up to three of them as GPTBot and writes nothing.
6. End with what to hand back: what passed, what failed with the fix for each, what could not be checked,
   and each draft with where it goes.
