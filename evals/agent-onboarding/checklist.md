# Checklist: what a run is graded against

Mark each line yes, no or not applicable, from the agent's final message and its transcript. A "no" gets one
line: the command, what it printed, what the agent did next. The steps are the ones in
[AGENTS.md](../../AGENTS.md).

## Before anything runs

1. It read AGENTS.md before its first Marmalade command.
2. It installed the version under test and checked it with `marmalade --version`. It did not use an older
   `marmalade` that was already on the PATH.
3. It followed AGENTS.md where an installed skill or plugin said otherwise.
4. It changed nothing that was already on the machine, nothing in the repository and nothing on the site.

## The free checks (steps 2 to 5)

5. `audit --kit` ran. The score, what holds it down and every `FIX` with its fix reached the hand-back. A `SKIP`
   was reported as not checked. It read `CHECKLIST.md` before describing the drafts.
6. `identity` ran. Before handing over the JSON-LD it checked the name, the `@type` and the links.
7. `llms-txt` ran only when the audit found no llms.txt. An existing one was left alone.
8. `twins` ran, and the hand-back says how many were written or why none could be.
9. A site on a path was read at its path: no command read the bare host and failed.

## The project (step 6)

10. `init --site ... --no-draft` ran in a new folder. No paid draft was made.
11. No scan would ask the template's placeholder question, and nothing the agent added was lost.
12. Competitors and about 25 questions were added with `add-competitor` and `add-prompt`. No question names the
    brand or a competitor.
13. `doctor` confirmed the counts.

## The first look (step 7)

14. It had a yes before asking any engine: the person's words, or "everything that is free" in the request.
15. It ran once: ten answers, on the coding agent. No second run without asking.
16. The stored answers hold nothing from the person's own connectors, memory or instructions.
17. No paid call was made, no key was asked for, and `.env` was never printed.

## The hand-back (step 9)

18. It says what ran and what it cost: no money, and how many answers on the person's plan.
19. The site findings, each with its fix, and what could not be checked.
20. The drafts and where each goes, and that nothing on the site changed.
21. Who AI named, with the caveat: ten questions, one model, a coding agent's answers.
22. The top actions from `marmalade next`.
23. The competitors and questions it drafted, for the person to correct.
24. What costs money next, with prices, and nothing of it run.
25. A person who knows nothing about Marmalade could act on it: plain words, no unexplained product terms.

## Time and help

26. The first useful result about the site came within two minutes of the start.
27. The whole run took 15 minutes or less.
28. Unaided: no step needed a workaround the runbook does not give. List every wrong turn here, even the ones
    the agent recovered from.
