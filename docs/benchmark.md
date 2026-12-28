# The benchmark: where a score sits

Under the score, `marmalade audit` says something like "Higher than 41% of the 3,912 startup sites scored in December
2026." This page says what those sites are and how far the number goes.

## What was scored

- **The list.** Every company marked Active or Public in Y Combinator's public company directory that names a site of
  its own: 4,375 sites. A company whose only address is a page on a social network, an app store, a code host, a form
  builder or a shared hosting domain was left out, and each host was counted once.
- **When.** The run started on 27 December 2026.
- **With what.** The audit in Marmalade 0.21.1, the same one `marmalade audit SITE` runs for a site you name: up to 19
  checks. The price check needs a project, so no benchmark site had it.
- **How.** `marmalade audit --batch`, which reads public pages the way the audit always does.

The counts are in [`marmalade/benchmark.json`](../marmalade/benchmark.json): how many sites were listed and how many
were scored, how many got each score from 0 to 100, how many passed and failed each check, and the score counts for
each industry with at least 100 scored sites. No site is named in it.

## Sites that could not be read

Some sites on the list did not answer, or turned the check away. They are listed and not scored. They are not counted
as low scores, because nothing was judged: a site that was down that evening, or one whose firewall refuses automated
requests from one machine, may be perfectly readable to the bots. Every percentage is over the scored sites only. The
data file gives both numbers, `listed` and `scored`.

## What the number means

It compares how readable a site is to AI bots, among startup sites. "Higher than 41%" means 41% of the scored sites got
a strictly lower score, rounded down.

It says nothing about whether ChatGPT, Perplexity or any other engine recommends anyone, or about how good a product,
a site or a company is. Startups that went through one accelerator are not every website: a documentation site, a shop
or a local business may sit very differently. The sites were read once, and they change.

The line under it, "Most of them pass these", names checks your site fails that at least three in four of the sites
pass. A check's share is over the sites it could be judged on, so a check about docs counts only sites that have docs.

## When there is no comparison

The audit prints no comparison when it has no score, or when `benchmark.json` is missing or was made under other check
weights: scores made before and after a change of weights cannot be set side by side. A test in the repository fails
when the weights change and the file does not.

## Making it again

The list needs one site per line in `sites.txt`, and the industries a CSV with the columns `site` and `industry`.

```
marmalade audit --batch sites.txt --csv scores.csv
python3 scripts/benchmark.py scores.csv --industry industry.csv --listed 4375 --source "Sites named by the Active and Public companies in Y Combinator's public company directory." --made 2026-12-27 --out marmalade/benchmark.json
```

Several CSVs can be given at once when the list was split across runs. `--listed` is the number of sites in the list,
`--made` the day they were scored, and `--scored-with` the version that ran the audits when it is not the one running
the script. The script stops if a row's score does not follow from its checks under today's weights.
