# The benchmark: where a score sits

Under the score, `marmalade audit` says what share of a set of startup sites got a lower score than yours. This page
says what those sites are and how far the number goes.

## What was scored

- **The list.** The sites named by the Active and Public companies in the yc-oss project's daily copy of Y Combinator's
  public company directory (https://github.com/yc-oss/api), read on 27 December 2026. The Public ones are companies
  that are now on a stock exchange.
- **The filter.** A company was kept when its website has a host name with a dot, in plain ASCII, once `www.` is taken
  off. It was left out when that host is one of these, or a subdomain of one, because the site is not the company's
  own: `angel.co`, `apple.com`, `bit.ly`, `calendly.com`, `carrd.co`, `crunchbase.com`, `discord.com`, `discord.gg`,
  `facebook.com`, `github.com`, `github.io`, `google.com`, `herokuapp.com`, `instagram.com`, `linkedin.com`,
  `linktr.ee`, `medium.com`, `netlify.app`, `notion.site`, `notion.so`, `producthunt.com`, `substack.com`, `t.me`,
  `tiktok.com`, `twitter.com`, `typeform.com`, `vercel.app`, `webflow.io`, `wellfound.com`, `x.com`, `ycombinator.com`,
  `youtube.com`. Each host was counted once.
- **With what.** `marmalade audit --batch`, which reads public pages the way the audit always does: up to 19 checks a
  site. The price check needs a project, so no benchmark site had it.

## The figures

<!-- figures: printed by scripts/benchmark.py --describe, pasted as they are -->
Scored with Marmalade 0.22.0 on 27 December 2026.

| Sites | Listed | Scored | Not scored | Share not scored | Lowest | 1 in 4 | Middle | 3 in 4 | Highest |
|---|---|---|---|---|---|---|---|---|---|
| All | 4,375 | 4,143 | 232 | 5.3% | 15 | 80 | 88 | 94 | 100 |
| B2B | 2,266 | 2,184 | 82 | 3.6% | 15 | 83 | 91 | 95 | 100 |
| Healthcare | 548 | 514 | 34 | 6.2% | 30 | 80 | 84 | 91 | 99 |
| Fintech | 489 | 451 | 38 | 7.8% | 30 | 80 | 88 | 94 | 100 |
| Industrials | 425 | 408 | 17 | 4.0% | 30 | 78 | 83 | 91 | 100 |
| Consumer | 411 | 366 | 45 | 10.9% | 30 | 77 | 85 | 92 | 100 |
<!-- /figures -->

"1 in 4", "Middle" and "3 in 4" are scores: at least that share of the scored sites got that score or a lower one. An
industry has its own row when at least 100 of its sites were scored.

The counts behind the table are in [`marmalade/benchmark.json`](../marmalade/benchmark.json): how many got each score
from 0 to 100, and how many passed and failed each check. No site is named in it.

## Sites that were not scored

Some sites on the list did not answer, or turned the check away. They are listed and not scored. They are not counted
as low scores, because nothing was judged: a site that was down that evening, or one whose firewall refuses automated
requests from one machine, may be perfectly readable to the bots. The percentage under your score is over the scored
sites only.

## What the number means

It compares how readable a site is to AI bots, among these startup sites. "Higher than" a share means that share of the
scored sites got a strictly lower score, rounded down.

It says nothing about whether ChatGPT, Perplexity or any other engine recommends anyone, or about how good a product,
a site or a company is. Companies that went through one accelerator are not every website: a documentation site, a shop
or a local business may sit very differently. Each score comes from one reading of a site, and sites change.

A project's audit can include the price check, which no benchmark site had. When that changes the score, the line says
which score it compares.

The second line, "Most sites pass these where it could be checked", names checks your site fails that at least three in
four of the sites pass. A check's share is over the sites it could be judged on, so a check about docs counts only
sites that have docs.

## When there is no comparison

The audit prints no comparison when it has no score, or when `benchmark.json` is missing, damaged, or was made under
other check weights: scores made before and after a change of weights cannot be set side by side. A test in the
repository fails when the weights change and the file does not.

## Making it again

Download `https://yc-oss.github.io/api/companies/all.json` as `companies.json`. The copy changes daily, so a later
download gives a somewhat different list. Then, from the repository:

```
python3 scripts/benchmark.py --sites companies.json --into run
marmalade audit --batch run/sites.txt --csv run/scores.csv
python3 scripts/benchmark.py run/scores.csv --industry run/industry.csv --listed 4375 --source "The sites named by the Active and Public companies in the yc-oss project's daily copy of Y Combinator's public company directory (https://github.com/yc-oss/api), read on 27 December 2026." --made 2026-12-27 --out marmalade/benchmark.json --describe
```

The first command writes the list and says how many sites it holds: give that number to `--listed`, the day you read
the directory in `--source`, and the day you scored the sites to `--made`. `--scored-with` names the version that ran
the audits when it is not the one running the script. Several CSVs can be given at once when the list was split across
runs. The script stops if a row's score does not follow from its checks under today's weights, or if two CSVs disagree
about a site. `--describe` prints the figures above: paste them between the two comments, and a test fails until they
match the data file.
