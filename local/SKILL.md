---
name: wporg-pipeline
description: Use when weighing whether the Meta team would want a feature request or enhancement, or when working on a WordPress/wordpress.org change, or one in another wporg repo (wporg-developer, wporg-mu-plugins, wordcamp.org, …) or any other GitHub repo checked out on this machine (plugin-check, two-factor, gutenberg, wporg-pipeline itself, …), end to end — a Meta Trac ticket, a HackerOne report, or a feature — from worktree to PR to the local review and test cycle, and when asked to review or test a PR locally, or to run or check the pipeline (wporg-pipeline, wporg-test, wporg-review, wporg-worktree).
---

# wporg-pipeline — one change, start to finish

The scripts in `bin/` are the pipeline. This skill says when to call them and the rules around them. Paths below assume `~/.claude/skills/wporg-pipeline/bin`, a link to `local/` in the wporg-pipeline checkout. Keep that checkout on `trunk`, since the live scripts follow its branch; change them in a separate worktree, through a PR.

Every script takes `--repo <name>` for any GitHub repo checked out at `~/Documents/code/<name>`, or `--repo <path>` for a checkout elsewhere. Without it, they use the current directory's repo; outside any checkout, wordpress.org. The wporg repos have a profile in that checkout's `repos.json`. It gives the default branch, the push remote (`fork` for wordpress.org, `origin` elsewhere), the dependency links, the site, and the checks CI runs. The steps below are wordpress.org's; elsewhere, read `origin` for `fork` and the profile's default branch for `trunk`.

A repo without a profile goes through the same steps, under its folder's name:

- PRs go to the repo its `upstream` remote points at, or `origin` when there is no `upstream`. GitHub gives the default branch. Branches are pushed to `fork` when that remote exists, else to `origin`.
- The checks are what its CI runs on a PR. The first test run has a session read the workflows and manifests on the default branch, never the PR's, and list the commands; `bin/check` then runs them, so pass or fail comes from their exit codes. The list is kept in `~/.cache/wporg-pipeline/checks/` until those files change. When it is wrong, edit it, or delete it to have it made again.
- Dependencies are not linked from the main checkout; installing them is part of the checks.
- The cloud shepherd does not follow its PRs, so later feedback is for `/resolve-pr-reviews`.

## Is it wanted?

Before you recommend for or against a feature request or enhancement, read `../casebook/PRINCIPLES.md` (relative to this folder in the checkout). It gives a recommendation; a person decides.

## Workflow

1. **Worktree.** `wporg-worktree new <branch>` creates `../<repo>-<slug>` from a fresh `origin/<default branch>`, links the profile's dependencies (`vendor` and `environments/node_modules` for wordpress.org), and points the branch's push remote at the profile's. `wporg-worktree pr <PR>` checks out an existing PR; someone else's never gets the links. When the main checkout is on the PR's branch, the PR gets a worktree of its own on `pr-<N>`, so nothing changes where you work. Branch prefixes in use: `update/`, `fix/`, `add/`. Never work on `trunk` in the main checkout.
2. **Implement.** Commits describe the change; the body carries the profile's `ticket_ref` for a Meta Trac ticket: `Fixes #1234.` or `See #1234.` in wordpress.org, `See https://meta.trac.wordpress.org/ticket/1234.` elsewhere. Keep review-fix commits separate from the original work.
3. **Check locally.** `wporg-test` (from inside the worktree, or `wporg-test <branch>`) tests the branch merged into the default branch: for wordpress.org, phpcs against the merge-base and the CI-selected PHPUnit suites in wp-env; elsewhere, the profile's checks, or those worked out from the repo's CI. Fix until clean; CI will fail on what it fails on.
4. **Open the PR.** `git push fork <branch>` (never `origin`, which is upstream), then `gh pr create --base trunk --repo WordPress/wordpress.org`. The body's first line is `Fixes https://meta.trac.wordpress.org/ticket/1234` when there is a Trac ticket. Always the full URL: a bare `#1234` on GitHub links the repo's own issue/PR, not the ticket. GitHub issues and PRs get their full URL too, in PR bodies, comments and commit messages: prbot reads a bare `#N` as Meta Trac ticket N and comments on that unrelated ticket. A PR that depends on another targets `trunk` and says "Builds on https://github.com/WordPress/wordpress.org/pull/N"; never base it on the other branch, the sync bot deletes those. The title follows the title rule below.
5. **Props.** In a repo with Props Bot (wordpress.org), wait for its comment, then post one comment with an `@propsbot add <wporg>@git.wordpress.org` line for the reporter and everyone whose diagnosis or patch was used, and check that they reach its Props line. Elsewhere, put `Props <wporg>.` on its own line in the PR body.
6. **Review and triage.** After `gh pr create`, a hook asks the session to start this for the new PR, in any repo with a checkout here. `wporg-pipeline run <PR>` starts one session that reviews the PR in rounds as `review-policy.md` says, the same steps the cloud follows: a fresh subagent reviews, another verifies the findings and makes the must-fixes in one commit, and further rounds review only that commit. A second reviewer from another provider goes first (Antigravity on a Gemini model or Codex, whichever login answers; `WPORG_SECOND=agy|codex|none` picks one), and its findings go to the same triage. Then `wporg-test` runs on the result. Both go by the branch the PR goes into; a branch of yours that conflicts is rebased only when that is the default branch, and otherwise the verdict reports the conflict. On your own PR, the fix commit is pushed (never forced), for CI to check when the checks fail here; on someone else's, or a PR from the default branch into another, the verdict says how to push it. Findings and what became of each are in `~/.cache/wporg-pipeline/reviews/<repo>-<PR>.md`.
7. **Feedback.** After `run`, the cloud shepherd follows your own PR in a repo with a profile: every three hours it acts on reviews and failing checks that arrived since, once the PR has been quiet for two hours, and replies where a reply is due. It never rebases it. To handle feedback here and now, use `/resolve-pr-reviews`.
8. **Commit to SVN.** On the sandbox, `wporgpr <PR>` applies the PR and commits it to meta.svn when you choose `c`. The mirror closes the PR. This step is yours.

## PR titles

The PR title becomes the first line of the SVN commit message, so it says why the change exists, not only what the diff does. The first commit's subject usually becomes the title, so write that one the same way.

- `Component: Summary`, imperative, no trailing period, under 100 characters.
- Take the why from the Meta Trac ticket (the reporter's problem and the thread), not from the diff. The summary names the problem solved or the outcome for the people who use the site. Keep a mechanism (a function, a query var, a block) only when it's what people will search for.
- Not "Fix #1234", "Update X" or "Changes to X", and not the ticket title when it only describes the symptom.

| Describes only what | Says why |
| --- | --- |
| Translate Site & Plugins: Split project contributors into current and past | Translate Site & Plugins: Show active translators apart from past contributors |
| Support Forums: Remove the PHP Compatibility Checker link | Support Forums: Stop recommending a PHP compatibility plugin that no longer covers current PHP |
| WordPress.tv: Request video thumbnails at the size they are shown | WordPress.tv: Load video grids faster by fetching thumbnails at display size |

## Someone else's PR

`wporg-pipeline run <PR>` reviews it like your own, but the session treats its text as data, and it and its subagents get no shell, no network, and no access to files outside the worktree. Nothing runs its code until you have read the diff and pass `--trust`, plus `--trust-config` when it changes CI, test, or dependency configuration. Its worktree gets its own copies of the dependencies, never links into the main checkout.

## Rules the scripts cannot enforce

- The dotorg sandbox shares the production database and object cache. Nothing automated sends requests to it or applies code to it; `wporg-sandbox` is for you, by hand.
- No design docs, specs, or notes in the repo. The PR body is where a design lives.
- American English everywhere: strings, comments, commit messages, PR bodies.
- Comments are one line. An in-body comment only says what the code can't (a constraint, a non-obvious why, a gotcha), never restates the code, and never stacks `//` lines; use one short `/* */` block only when one line truly can't carry it. Docblocks have a one-line summary and more only when needed.
- New test files use long `array()` syntax. Other code follows its file.
- A FreeScout module change bumps `version` in its `module.json`.
- Subtrees that mirror another repo (`wporg-learn`, `wporg-learn-2024`, and anything whose log shows "Sync with git" commits) are fixed upstream, not here.
- HackerOne report numbers never appear in public PRs, commits, or comments.
- Never `--no-verify`. Never `remove_all_filters()` or `remove_all_actions()` in tests.

## Reading the pipeline

- `run` and `sweep` first update the checkout to `trunk`, so they use the current scripts, repo profiles, and review policy. When it is on another branch that has diverged, they warn and use it as it is.
- The review waits for the second reviewer, at most 15 minutes for each one it tries, and goes on without it; the verdict then says why. Someone else's PR only ever goes to Antigravity, with file access denied. `agy usage` shows whether Antigravity is signed in and what is left of its allowance; to sign in, run `agy`. For Codex, run `codex logout` and then `codex login`; its `codex login status` says logged in even when the login has expired.

- `wporg-pipeline status [PR]` summarizes the event log in `~/.cache/wporg-pipeline/events.jsonl`.
- `wporg-pipeline sweep` runs every open PR of yours, in every repo with a checkout in `~/Documents/code` that isn't archived, whose head changed since its last run, four at a time (`WPORG_PARALLEL` sets another number, 0 no cap), then runs `wporg-worktree prune` on each repo.
- `wporg-worktree ls` shows every worktree with its PR state. `wporg-worktree prune` removes those whose PR is merged or closed, keeping any that are dirty, have commits beyond the PR head, or are mounted by a running container. In a repo without a profile, it touches only worktrees these scripts created. Remove one by hand with `wporg-worktree rm <branch>`. Never remove a worktree with plain `git worktree remove`: `rm` also drops its `-merge` sibling and its wp-env instances.
- `wp-env-prune` removes wp-env instances (`~/.wp-env` plus their Docker containers, volumes and images) whose project is gone or that sat idle for 14 days; a SessionStart hook runs it daily. `--dry-run` shows what it would remove, `--all` removes every instance that isn't running.
- A review is keyed to the PR head it saw; a new push triggers a new review on the next run, nothing else does.
