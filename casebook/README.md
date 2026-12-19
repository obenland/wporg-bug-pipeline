# Meta casebook

How the WordPress.org Meta team decides enhancement and feature requests, recorded so an agent can triage new ones within the project's philosophy and a person can check its reasoning.

- **`casebook.jsonl`**: one record per closed Meta Trac enhancement, feature request, and wontfix bug (2,462 tickets), plus decisions from make.wordpress.org/meta and make/plugins posts. Each record has the request, the outcome (`accepted`, `accepted-modified`, `declined`, `superseded`, `not-actionable`), who decided, up to three verbatim reasons, and principle tags.
- **`PRINCIPLES.md`**: 15 principles and a per-component table, written from tickets closed before 2025, each citing its precedents. It ends with how to triage a ticket with it.
- **`backtest/`**: a blind test of the principles on the 183 tickets decided since 2025. See `BACKTEST.md`. In short: when the predictor is confident (0.75+), it matched the team on 52 of 54 enhancements and feature requests; below that it is no better than guessing "accepted", and its "no" calls are unreliable.
- **`method/`**: the instructions the extraction, fetch, and predictor agents followed, and `merge.py`, so the casebook can be rebuilt or extended. Set `$CASEBOOK` to this folder.

## Using it

Agents recommend; people decide. A triage agent reads a ticket, finds precedents here, and answers likely yes, likely no, or needs a decision, with the principle and precedent it relied on. It never closes, comments on, or changes a ticket.

Per `BACKTEST.md`: hand confident "yes" calls on bounded tickets to the worker pipeline, send every "no" to a person with the drafted reasoning, and treat anything below 0.75 confidence as a question for the owning team.

## Keeping it current

- **New decisions:** run `method/EXTRACT.md` on tickets closed since the last run (a Trac query with `changetime`), merge with `method/merge.py`, and append.
- **Principles:** revise `PRINCIPLES.md` through PRs, like `LESSONS.md`. When a person overrules a recommendation, that ticket becomes a case; repeated overrules are a principle to fix. `BACKTEST.md` lists the gaps found so far.
- **Re-testing:** a backtest is only blind on tickets closed after the principles were last revised. Hold those out, then follow `method/FETCH.md` and `method/PREDICT.md`, and score with `backtest/score.py`.

## Known limits

- The casebook collected bugs only when they were declined, so it says nothing about plain bug reports.
- Post records (about 260 decisions from roughly 290 make/meta and 330 make/plugins posts, of which about 240 were read) come from fetched page summaries. Quotes are kept only where the fetch marked them verbatim, so many post records have empty reasons. Posts are not part of the backtest.
- `opened` is null: the Trac tools don't return creation dates. `closed` is approximate where a ticket closed without a comment.
- Many tickets closed in 2025–26 were old ones closed in a cleanup; their `closed` date is the cleanup, not the original discussion.
