---
description: Check a site for AI readers with the free checks, and draft what it is missing
argument-hint: "[your domain]"
---

Check the site `$ARGUMENTS` for AI readers (ask me for the domain if none was given). Every command here is
free and needs no key. Change nothing on the site, and nothing in its code without my yes.

1. Run `marmalade --version`. If the command is missing, tell me the install line
   (`pipx install marmalade-ai`, which needs Python 3.12 or newer) and wait for me to run it.
2. Run `marmalade audit <domain>`. It prints a score out of 100 and up to 19 checks in five groups. Tell me the
   score and what holds it down, then explain each `FIX` line in plain words with its fix. A `SKIP` could not
   be checked, so never call it a pass. Blocking the bots that only collect training data is my choice and
   costs no points. If I ask for the fixes as files, run `marmalade audit <domain> --kit fixes`: it writes a
   draft of every fix it can make into `fixes/`, with `CHECKLIST.md` saying where each one goes.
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
   - Markdown twins, a plain Markdown copy of each page for AI bots. If I name my build folder (`dist`,
     `public`, `_site`, `out`) and ask for the files, run `marmalade twins --from FOLDER`.
   - Bing's and Google's own AI numbers. If I have an export from Bing Webmaster Tools or Search Console,
     run `marmalade webmaster FILE` in my Marmalade project folder. It needs a project: if I have none, say
     so and offer /marmalade-ai-visibility:setup.
   - A daily watch. `marmalade watch <domain>` saves today's result, and later runs say what broke or got
     fixed. It keeps a small state file in the current folder (in a project, its database) and posts to Slack,
     Discord or Teams when `.env` holds a webhook: tell me both first, or add `--no-post`. For a schedule,
     `--cron` and `--windows` print the lines, `--launchd` and `--github` write a file, so ask me before those.
6. If I want the fixes put into the site's own code and you have its repository, first run
   `marmalade fix <domain> --repo DIR --dry-run` and show me what it would write and what it leaves to me.
   Wait for my yes before you run it without `--dry-run`. It writes on a new branch and commits nothing:
   show me the changed files and let me decide about the commit and the pull request.
7. End with what to hand back: what passed, what failed with the fix for each, what could not be checked,
   and each draft with where it goes.
