# Backtest: can the principles predict Meta's decisions?

**Short answer:** when the predictor is confident, yes. Of 142 held-out enhancements and feature requests, it was confident (0.75 or higher) on 54, and right on 52 of those (96%). On the other 88 it was no better than always guessing "accepted". The principles are reliable for the clear cases and say nothing useful about the hard ones, which still need a person.

## Setup

- **Training data:** 2,232 Meta Trac tickets closed before 2025 (all closed enhancements and feature requests, plus wontfix bugs), extracted into `casebook.jsonl`. `PRINCIPLES.md` was written from these alone and cites only them.
- **Held out:** the 183 tickets closed from 2025 on with a judgment outcome (accepted, accepted in modified form, or declined). Duplicates, moves to GitHub, and closes for lack of detail are excluded, since they aren't judgment calls.
- **Blind inputs:** one agent saved only each ticket's title, component, type, reporter, and description. Four predictor agents (Opus) saw only those inputs, `PRINCIPLES.md`, and the training casebook, and answered yes, no, or unsure, with a best guess, a confidence, principles, and precedents.
- **Truth:** the outcome recorded by the extraction step, which read the full thread.

## Results

Wontfix bugs are reported apart: the casebook only collected bugs that were declined, so every bug in the test is a "no" by construction. The predictors noticed this, so the bug numbers say nothing about the principles.

| Slice | Tickets | Committed (yes/no) | Accuracy when committed | Best guess, all | Always "accepted" |
| --- | --- | --- | --- | --- | --- |
| **Enhancements and feature requests** | 142 | 117 (82%) | 84% | 81% | 75% |
| Filed recently (#7000+) | 94 | 77 | 90% | 84% | 78% |
| Older tickets closed 2025–26 | 48 | 40 | 72% | 75% | 69% |
| obenland among the deciders | 45 | 39 | 74% | 78% | 67% |
| Others decided | 97 | 78 | 88% | 82% | 78% |
| Wontfix bugs (declined by selection) | 41 | 39 | 90% | 88% | 100% |

**Confidence is the useful signal.** For enhancements and feature requests:

| Predictor confidence | Tickets | Best guess right |
| --- | --- | --- |
| 0.90 and up | 24 | 96% |
| 0.75–0.90 | 30 | 97% |
| 0.60–0.75 | 50 | 76% |
| below 0.60 | 38 | 66% |

At 0.75 and up: 41 "yes" calls, 40 right; 13 "no" calls, 12 right.

**"No" is the weak call.** Across committed calls on enhancements and feature requests, "yes" was right 75 of 80 times (94%). "No" was right 23 of 37 times (62%): the team accepted 14 tickets the predictor expected it to decline. The principles make the team look more conservative than it is. Several misses were requests the predictor dismissed as clutter, upstream work, or moot, and that the team did anyway, often in a smaller form (trac-7882, trac-7947, trac-6441, trac-6582, trac-8286).

**Weak spots:**
- **Old tickets closed in the 2025–26 cleanup** (72%, close to the baseline). Telling "done in a later rebuild" from "closed as moot" needs knowledge of what has shipped since, which no ticket text carries.
- **Translate Site & Plugins** (3 of 7 committed calls right). The line between GlotPress upstream and WordPress.org's own plugins isn't written down.
- **Content corrections and owner-requested changes** that were declined anyway (trac-8063, trac-7581), where the reason was context outside the ticket.

## What this means for a triage agent

1. **Trust confident "yes" calls.** At 0.75 or higher, hand bounded ones to the worker pipeline and list them for a person to wave through.
2. **Route every "no" to a person, with the draft reasoning.** A drafted close comment saves time, but don't treat the call as settled.
3. **Treat anything below 0.75 as "needs a decision".** Summarize the question and the precedents on each side; that is what the agent is good for there.

## Gaps the predictors reported

The four predictor agents named what the principles were missing when they needed it. These go into the next revision of `PRINCIPLES.md`; re-run the backtest only on tickets closed after that revision, so it stays blind.

- **Routine owner requests** (access grants, credits, channels, systems work the owning team already decided) get done. Principle 5 only covers the reverse.
- **Small cosmetic glitches from drive-by reports** are usually declined (trac-6252, trac-6254, trac-7519), but no principle says so on its own.
- **Requests fulfilled elsewhere**: done under another ticket, moved to GitHub, or made moot by a rebuild.
- **Whose code it is in Trac and translate.wordpress.org**: WordPress.org's own templates and plugins versus upstream Trac and GlotPress.
- **What is being redesigned or retired now** (Principle 4 needs a current list).
- **Infrastructure and sites Meta doesn't run** (lists, status, Slack, jobs, IPv6).
- **Recent policy changes the training data predates**, such as the badges added in trac-8068.
- **Bugs**: the casebook has only declined bugs, so it says nothing about plain "it's broken" reports. Add fixed bugs before using it on those.

## Caveats

- Truth labels come from the extraction model's reading of each thread; spot-check before quoting these numbers widely.
- 142 tickets is a small sample, and some components have only a handful.
- Many decisions in both sets were made by the same few people. The principles describe how they decided, not necessarily how a newer group of maintainers would.

Run `backtest/score.py` to reproduce the tables from `backtest/predictions/`.

## Reshape suggestions

A second blind test, after "Paths to yes" was added to `PRINCIPLES.md` (from pre-2025 cases only). For the 36 held-out tickets that were accepted in a modified form, a predictor saw only the ticket as filed and suggested the version the team would ship. Each suggestion was then compared with what was actually built (judged by Claude with the outcomes visible, so treat it as indicative).

| Judgement | Tickets |
| --- | --- |
| Matches what shipped | 19 |
| Right direction, different details | 10 |
| Miss | 5 |
| Outcome too vague to judge | 2 |

So 29 of 34 judgeable suggestions pointed the right way, and 19 named the shipped shape: a GlotPress warning instead of rejecting imports (trac-6441), a central badge tool for team reps instead of per-team admin rights (trac-3026, trac-3043), explaining that social links come from Gravatar instead of building an editor (trac-8286), fixing only the footer bug from a bundled ticket and splitting the rest (trac-8035).

The misses were design calls the ticket gave no hint of: a two-column layout the predictor talked itself out of (trac-8110), a grey logo instead of a recolored blue one (trac-8177), a private review API instead of query arguments (trac-7385), a dedicated local environment instead of a shared fallback (trac-5759), and a new badge the predictor expected to be refused, following trac-6938 (trac-8318). The last is the same gap as above: badge policy changed after the training cutoff.
