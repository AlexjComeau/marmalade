# Words Marmalade uses

Each entry is one or two sentences. The guides link here the first time they use one of these words.

**Treg.** The service ([treg.to](https://treg.to)) Marmalade uses to ask the apps buyers use: ChatGPT, Gemini, Perplexity, Google AI Mode and AI Overviews, Copilot and Claude. You sign up there, make one key and pay per answer, and there is no Marmalade account.

**Coding agent.** Claude Code, Codex or Gemini CLI on your own machine, asked through its own command on the plan you already have, with no key and no Treg cost. It answers from what its model knows, so the report labels its answers "Coding agent" and keeps them apart from the apps' answers. `marmalade start yoursite.com --engine claude_code` sets up a project this way.

**Jev.** The model that grades each answer: which brand it really means, how it describes each one, which one it recommends and whether it gets your facts right. TypeSafe makes it, Marmalade reaches it through Treg, it costs about $0.0001 an answer and it is on by default ([how it works](judging.md)).

**Engine.** One AI product Marmalade asks: ChatGPT, Gemini, Perplexity, Google AI Mode, Google AI Overviews, Copilot or Claude. In `marmalade.toml` and on the command line they are `chatgpt`, `gemini`, `perplexity`, `aimode`, `overview`, `copilot` and `claude` ([engines](engines.md)).

**API answer.** What a model says when software asks it through its maker's API. It often differs from what the maker's app shows a buyer, so the report lists the two apart ([your own key](own-key.md)).

**Router.** A service that passes a question to many models behind one key, such as OpenRouter. An engine named `api:MODEL` is asked through yours, with no Treg key.

**Scan.** Asking every question on every engine you track, once. It costs money, and it asks only what has no answer yet that day, so a scan that stopped early picks up where it left off. `marmalade run` is a scan plus the analysis, the report and the message to Slack, Discord or Teams.

**First look.** A small first scan: 10 questions on ChatGPT, Google AI Overviews and Perplexity, about 5 cents. `marmalade start` offers it before anything bigger.

**Competitor.** A brand you track against yours. Each one is a `[[competitor]]` entry in `marmalade.toml`, and `marmalade add-competitor` adds one.

**Namesake.** A different company or product with the same name as yours. Listing it under `[[namesake]]` lets Marmalade leave out answers that are really about it.

**Closest miss.** A question you nearly have: the engines cite your site in its answers but none names you, or a competitor is named only a little more often than you, within 25 points. The report lists them above the Questions table.

**Fading page.** A page of yours that half as many answers cite as in the previous scan, or fewer. It shows under "Since the last scan", with the two counts.

**The plan.** What `marmalade analyse` builds from the stored answers: the pages worth writing or fixing, the sites worth getting listed on and the site setup worth changing, with the work that touches the most answers first. Each item is an action. `marmalade plan` prints the whole list and `marmalade next` picks the few worth doing now.

**Action.** One item on the plan, with an id such as `wr_0e7dbfd7`. Its kind is one of: write a page, fix a page, site setup, get listed, or join a thread. Its status is one of these:

- `open`: waiting for you.
- `doing`: you have started it.
- `pitched`: you have approached the site or thread owner.
- `shipped`: the work is live. Marking it shipped, with `--url`, records where visibility stood, and `marmalade verify` compares later answers with that.
- `worked` or `no_change`: set by `marmalade verify`. An action worked when visibility on its questions rose by ten points or more and past the noise band, or when your new page was cited in two answers.
- `skipped`: you set it aside.
- `stale`: the latest analysis no longer proposes it. It returns to `open` if a later analysis proposes it again.

**Brief.** The outline and requirements for one page, written by `marmalade brief ID` to `briefs/ID.md`. It holds the question, who is named now, what the cited pages look like, an outline, what the page must do and the facts you may use ([next-steps.md](next-steps.md)).

**Instructions for your agent.** The text `marmalade action ID` prints for an action, written so your own AI agent can do the work. In the code it is called the handoff.

**Visibility.** The share of answers that name you. The report also shows it for every competitor.

**Citation share.** The share of answers that link to your site.

**Share of voice.** Each brand's part of all the times a tracked brand is named. Across the brands you track it adds up to 100%.

**Open question.** A question with three or more answers that name no competitor at all, tracked or not, and name you in a third of them or fewer. Nobody wins it yet, so the plan lists it as a page to write.

**Noise band.** How far a share can move by chance with this many answers. A change smaller than the band is not a change, and the report labels it as within noise ([how the numbers work](scoring.md)).

**Question.** What a buyer would ask an AI assistant, with no brand in it. Each one is a `[[prompt]]` entry in `marmalade.toml`, and `marmalade add-prompt` adds one. A question that names you or a competitor is still asked, and is left out of the scores.

**Question types.** A label for who is asking, set as `persona` on a question. The values are `newcomer` (the default), `shopper` and `expert`. The other two, `names_competitor` and `names_you`, mark a question that names a brand, and those are left out of the scores.

**Buyer stages.** Where the buyer is in choosing, set as `intent` on a question. The values are `problem` (has a problem), `shortlist` (making a shortlist), `choosing` (choosing now), `versus` (head to head) and `checking_you` (checking you out). The report breaks your numbers down by stage and by type.
