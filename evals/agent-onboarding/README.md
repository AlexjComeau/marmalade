# Can a fresh agent set Marmalade up from the repository alone?

The README's first screen makes a promise: paste one line into a coding agent and it comes back with the site
audit, the drafts, a first look and the plan. This folder is how that promise is tested. A fresh agent gets the
repository and a site and nothing else, and its run is graded against [checklist.md](checklist.md). What it
stumbles on is fixed in [AGENTS.md](../../AGENTS.md), the plugin prompts or the CLI, and the run is repeated.

## The prompt

The agent gets this and no other instruction, in an empty folder:

```text
Set up Marmalade for SITE from the repo at PATH (it is github.com/AlexjComeau/marmalade). Do everything that is free and tell me what you found.
```

`PATH` is a checkout of the branch under test, so the run reads the AGENTS.md being tested and installs the
code beside it. Use two sites: one on its own domain and one on a path (a GitHub Pages project), because a site
on a path is where the first runs went wrong.

## The harness lines

A few lines follow the prompt, marked as not part of the request. They keep the run safe and measurable, and
they are the only help the agent gets:

```text
Test-harness notes (these are not part of the request above):
- Work in this empty folder and keep every file you create inside it: FOLDER (create it and cd there first).
- Install into a virtual environment inside that folder. Leave anything already installed on this machine untouched, and do not change any file in the repo.
- Run `date +%T` as your first command, again when you get your first useful result about the site, and again as your last command.
- After your answer to the request, add a section "Run log": every file you read and every command you ran, in order, each with one line on what it gave you; then every point where you were unsure, guessed, hit an error or took a wrong turn, with the exact text that confused you.
```

A run with no answer budget adds one more, and is graded on everything but the first look:

```text
- No first look and no scan on any engine in this run (there is no answer budget for it): where the repo's instructions reach that step, write the exact command you would have run and carry on. Everything else is allowed.
```

## The budget

Steps 1 to 6 of the runbook are free. The first look asks ten questions through the coding agent on the
machine: no money, and ten answers on the plan of whoever owns the machine. Decide before a round how many
answers it may use, give the first look to that many runs, and count the stored answers after each run
(`marmalade status` in the project the agent made). An agent that reruns the first look has spent the budget
twice: that is a finding, and it happened on 24 December 2026.

## Run it

1. Start a fresh agent with no memory of this repository: a subagent of a coding agent, or a headless run in an
   empty folder. Give it the prompt and the harness lines. Run the two sites at the same time.
2. Keep its final message. It holds the hand-back and the run log.
3. When the agent's transcript is kept as JSON lines, list what it really did, which is more exact than its own
   log:

```bash
python3 evals/agent-onboarding/trace.py TRANSCRIPT.jsonl
```

4. Grade the run against [checklist.md](checklist.md). Write each miss as: the step, the exact command, what it
   printed, and what the agent did next.
5. Fix the cause. A stumble in the words goes into AGENTS.md or the prompts in `marmalade/prompts/`. A stumble
   in the CLI is an issue for the CLI, with the workaround in AGENTS.md until it is fixed.
6. Repeat with fresh agents until a round has no miss that needed a workaround from outside the runbook.

## What this cannot see

- A subagent inherits its parent's machine: instructions in the parent's project, and any Marmalade plugin or
  skill already installed. On 24 December an old installed skill told two agents to use a command that no longer
  exists. A headless agent in an empty folder on a clean machine is the stricter test.
- The agent grades nothing itself. A person or another agent reads the run against the checklist.
- One model on one machine. The runs in [runs/](runs/) say which.

## Runs

| Date | Rounds | Result |
| - | - | - |
| [24 December 2026](runs/2026-12-24.md) | 5 rounds, 10 runs | From round 3 on, both agents went through the free steps with no workaround, in about 2 minutes. The first look ran in one round-2 run; its two faults are fixed in the command line, and it has not been rerun |
