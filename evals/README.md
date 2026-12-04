# The grader's report card

How often does Marmalade count a brand rightly, and where should its cut-offs sit? This folder holds the
labelled cases that answer that, and `scripts/eval.py` is the script that scores them.

It measures the whole chain a scan uses, not Jev alone:

1. the name match finds the tracked names in an answer;
2. Jev says how likely each one means that product ([how answers are graded](../docs/judging.md));
3. the cut-off decides whether the name counts.

A name the name match never finds is a miss no cut-off can win back, and the report card says how many there
were. The same goes for the facts check: each line of a facts file is scored against its label.

## Run it

```bash
python3 scripts/eval.py score evals/sample.jsonl     # free and offline: reads the kept replies
python3 scripts/eval.py run evals/sample.jsonl       # live: asks Jev about each case, about $0.0001 a case, and asks first
```

`run` keeps every raw reply beside the set, as `sample.replies.jsonl`. `score` reads them again with today's
parsing and cut-offs, so a change to either is measured without paying again. A kept reply is tied to the exact
wording it answered: change a question in `engines.py` and `score` reports the replies as stale until `run`
asks again.

`score` prints, for every cut-off, how many names were counted rightly, counted wrongly and missed; whether a
score means what it says (of the names scored 0.4 to 0.6, how many were really meant); the same per kind of case
and for each line of facts; and every case where the count and the label disagree. `--check evals/floor.json`
exits 1 when precision or recall falls under its floor, which is how a change that hurts accuracy fails the
tests.

## The cases

`sample.jsonl` is the public sample: every brand in it is made up, with a `.example` domain. One case per line:

| Field | Meaning |
| - | - |
| `id`, `kind`, `lang` | A name for the case, what makes it hard, and the language of the answer |
| `brands` | The tracked brands, each with a `name` and a `domain`. The first is the brand the report is for |
| `question` | What the assistant was asked |
| `facts` | Optional: lines about the first brand, as in a `facts.md` |
| `answer` | The assistant's answer |
| `truth.mention` | For every tracked brand whose name appears: does the answer mean that product? |
| `truth.recommended` | The tracked brand the answer recommends above the others, or null |
| `truth.wrong_facts` | The positions of the `facts` lines the answer contradicts |
| `note` | What the label rests on |

The kinds are chosen to be hard: a name that is also an ordinary word (`common_word`), another company or thing
with the same name (`same_name`), a tool used alongside and not instead (`alongside`), a brand named in order to
warn against it (`negation`), long answers, answers in other languages, and answers that contradict a fact by a
little (`fact`). A few plain cases keep the set honest.

A larger set, with real brands and real stored answers, is kept outside this repository, because its answers
name real companies. The numbers in [docs/judging.md](../docs/judging.md) come from both sets together.

`sample.replies.jsonl` holds what Jev answered for each case on the day it was asked, and `floor.json` the
precision and recall the sample must keep. The tests re-score the replies on every change, so a change to the
parsing or to a cut-off that hurts accuracy fails, and so does a reworded question until its cases are asked
again.

## Adding a case

Add a line to `sample.jsonl` with made-up brands, run `eval.py run` on the file, and commit the set and its
replies together. A new question for Jev does not ship without cases here that test it.
