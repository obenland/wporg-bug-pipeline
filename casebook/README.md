# Meta casebook

How the WordPress.org Meta team decides enhancement and feature requests, recorded so an agent can triage new ones within the project's philosophy and a person can check its reasoning.

- **`casebook.jsonl`**: 11,110 decisions. Each record has the request, the outcome (`accepted`, `accepted-modified`, `declined`, `superseded`, `not-actionable`), who decided, up to three verbatim reasons, and principle tags.
  - 2,462 closed Meta Trac enhancements, feature requests and wontfix bugs (`trac-N`), full threads.
  - 3,399 Meta Trac bugs closed as fixed and 1,623 closed as invalid, worksforme, duplicate, reported-upstream or maybelater (`trac-N`), from the last 8 comments and the commits.
  - 3,401 closed GitHub issues from 19 WordPress.org site repositories (`gh-<repo>-N`). Learn's issue tracker is left out: it is mostly course content planning.
  - 225 decisions from make.wordpress.org/meta and make/plugins posts (`post-…`).
  - For 929 accepted Meta Trac tickets, `commits` (revision, date, message) and `built`, a sentence on what the commits shipped.
- **`PRINCIPLES.md`**: 15 principles and a per-component table, written from tickets closed before 2025, each citing its precedents. It ends with how to triage a ticket with it.
- **`CURRENT.md`**: what is true now that no ticket says: what is retired, what was just rebuilt, whose code is upstream, who decides, recent policy changes, and what Meta doesn't run. Triage reads it first. Keep it current by hand.
- **`backtest/`**: a blind test of the principles on the 183 tickets decided since 2025. See `BACKTEST.md`. In short: when the predictor is confident (0.75+), it matched the team on 52 of 54 enhancements and feature requests; below that it is no better than guessing "accepted", and its "no" calls are unreliable.
- **`method/`**: the instructions each agent followed (`EXTRACT.md` for Trac threads, `BUGS.md` and `OTHERBUGS.md` for bugs, `GITHUB.md` for GitHub issues, `POSTS.md` for blog posts, `COMMITS.md` for commits, `FETCH.md` and `PREDICT.md` for the backtest) and the scripts (`fetch.sh` and `build_threads.py` download and prepare GitHub threads; `merge.py` merges batches; `enrich.py` adds commits). Set `$CASEBOOK` to this folder.

## Using it

Agents recommend; people decide. A triage agent reads a ticket, finds precedents here, and answers likely yes, likely no, or needs a decision, with the principle and precedent it relied on. It never closes, comments on, or changes a ticket.

Per `BACKTEST.md`: hand confident "yes" calls on bounded tickets to the worker pipeline, send every "no" to a person with the drafted reasoning, and treat anything below 0.75 confidence as a question for the owning team.

## Keeping it current

- **New decisions:** run `method/EXTRACT.md` on tickets closed since the last run (a Trac query with `changetime`), merge with `method/merge.py`, and append.
- **Principles:** revise `PRINCIPLES.md` through PRs, like `LESSONS.md`. When a person overrules a recommendation, that ticket becomes a case; repeated overrules are a principle to fix. `BACKTEST.md` lists the gaps found so far.
- **Re-testing:** a backtest is only blind on tickets closed after the principles were last revised. Hold those out, then follow `method/FETCH.md` and `method/PREDICT.md`, and score with `backtest/score.py`.

## Known limits

- Most fixed-bug and GitHub records carry little stated reasoning (`signal` none or weak); filter on `"signal": "strong"` when looking for precedent.
- Post records (225 decisions from the 220 posts read, out of about 470 make/meta and 330 make/plugins posts listed) come from fetched page summaries. Quotes are kept only where the fetch marked them verbatim, so many post records have empty reasons. Posts are not part of the backtest.
- `opened` is null: the Trac tools don't return creation dates. `closed` is approximate where a ticket closed without a comment.
- Many tickets closed in 2025–26 were old ones closed in a cleanup; their `closed` date is the cleanup, not the original discussion.
