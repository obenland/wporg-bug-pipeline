#!/usr/bin/env bash
# Shared helpers for the wporg pipeline scripts. Sourced, not executed.

WPORG_REPO="${WPORG_REPO:-$HOME/Documents/code/wordpress.org}"
WPORG_GH_REPO="${WPORG_GH_REPO:-WordPress/wordpress.org}"
WPORG_EVENT_LOG="${WPORG_EVENT_LOG:-$HOME/.cache/wporg-pipeline/events.jsonl}"
# The headless sessions' model, pinned so the pipeline does not follow whatever /model last saved.
WPORG_MODEL="${WPORG_MODEL:-claude-opus-5-6}"
# The second reviewer, another provider's model: agy (Antigravity), codex, auto for the first of the two that answers, or none.
WPORG_SECOND="${WPORG_SECOND:-auto}"
# Pinned to a Gemini model, since Antigravity offers Claude ones too.
WPORG_AGY_MODEL="${WPORG_AGY_MODEL:-gemini-4-neon-high}"

if [[ -t 2 ]]; then
	_BOLD=$'\e[1m'; _RED=$'\e[31m'; _GREEN=$'\e[32m'; _YELLOW=$'\e[33m'; _RESET=$'\e[0m'
else
	_BOLD=''; _RED=''; _GREEN=''; _YELLOW=''; _RESET=''
fi

log()     { echo "${_BOLD}▸${_RESET} $*" >&2; }
ok()      { echo "${_GREEN}✔${_RESET} $*" >&2; }
warn()    { echo "${_YELLOW}!${_RESET} $*" >&2; }
die()     { echo "${_RED}✖${_RESET} $*" >&2; exit 1; }

# event <step> <status> [pr] [detail] — one JSON line per pipeline step, so a stalled run can be located later.
event() {
	local step=$1 status=$2 pr=${3:-} detail=${4:-}
	mkdir -p "$(dirname "$WPORG_EVENT_LOG")"
	jq -nc --arg ts "$(date -u +%Y-%m-%dT%H:%M:%SZ)" --arg repo "$WPORG_REPO_NAME" --arg step "$step" --arg status "$status" --arg pr "$pr" --arg detail "$detail" \
		'{ts: $ts, repo: $repo, step: $step, status: $status, pr: $pr, detail: $detail}' >> "$WPORG_EVENT_LOG"
}

# ── Repo profiles ─────────────────────────────────────────────────────────────
# Every repo the pipeline covers has a profile in this repo's repos.json: default branch, push target, site,
# dependency links, and the checks CI runs. The shared review policy and wordpress.org's suite selection are
# here too. Checkouts of the covered repos live at $WPORG_CODE_DIR/<repo>. Any other checkout of a GitHub repo works as
# well, by its folder's name there or by its path: git and GitHub answer for the profile, and wporg-test works out the checks.
WPORG_CODE_DIR="${WPORG_CODE_DIR:-$HOME/Documents/code}"
WPORG_PIPELINE_DIR="${WPORG_PIPELINE_DIR:-$(cd -P "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)}"
WPORG_REPO_NAME="wordpress.org"

# profile_get <repo> <jq path> — one field of a repo's profile; empty when unset.
profile_get() { jq -r --arg r "$1" ".repos[\$r]$2 // empty" "$WPORG_PIPELINE_DIR/repos.json" 2>/dev/null || true; }

has_profile() { jq -e --arg r "$1" '.repos[$r]' "$WPORG_PIPELINE_DIR/repos.json" >/dev/null 2>&1; }

# github_slug <dir> <remote> — the <owner>/<repo> a checkout's remote points at on github.com, or nothing.
github_slug() {
	local url
	url=$(git -C "$1" remote get-url "$2" 2>/dev/null) || return 0
	if [[ $url =~ github\.com[:/]([A-Za-z0-9-]+/[A-Za-z0-9._-]+)$ ]]; then echo "${BASH_REMATCH[1]%.git}"; fi
}

# base_remote <checkout> — the remote its PRs go to: origin, or upstream in one without a profile whose origin is a fork.
base_remote() {
	if ! has_profile "$(basename "$1")" && git -C "$1" remote get-url upstream >/dev/null 2>&1; then echo upstream; else echo origin; fi
}

# gh_repo <repo> — <owner>/<repo> on GitHub; a profile names its owner when it is not the shared one.
gh_repo() {
	if has_profile "$1"; then
		jq -r --arg r "$1" '(.repos[$r].owner // .owner) + "/" + $r' "$WPORG_PIPELINE_DIR/repos.json"
	else
		github_slug "$WPORG_CODE_DIR/$1" "$(base_remote "$WPORG_CODE_DIR/$1")"
	fi
}

# repo_of_dir <dir> — the profiled repo a checkout's origin points at, else the path of its main checkout.
# Nothing outside a checkout.
repo_of_dir() {
	local slug main
	slug=$(github_slug "$1" origin)
	if [[ -n $slug ]] && has_profile "${slug#*/}" && [[ $(gh_repo "${slug#*/}") == "$slug" ]]; then echo "${slug#*/}"; return; fi
	main=$(git -C "$1" rev-parse --path-format=absolute --git-common-dir 2>/dev/null) || return 0
	dirname "$main"
}

# use_repo [<name>|<path>] — work on that repo, else the current directory's, else, outside any checkout, wordpress.org.
# Sets WPORG_REPO_NAME, WPORG_REPO (its main checkout), WPORG_GH_REPO, WPORG_BASE (the remote PRs go to), WPORG_DEFAULT_BRANCH,
# WPORG_BRANCH (the same until use_pr_base), WPORG_PUSH_REMOTE, WPORG_LINKS and WPORG_SITE.
use_repo() {
	local name=${1:-}
	if [[ -z $name ]]; then
		name=$(repo_of_dir "$PWD")
		[[ -n $name ]] || name=wordpress.org
	elif [[ $name == */* ]]; then
		name=$(git -C "$name" rev-parse --path-format=absolute --git-common-dir 2>/dev/null) || die "$1 is not in a git checkout."
		name=$(dirname "$name")
	fi
	# The scripts this one calls are given only the name, so they have to look for it in the same place.
	if [[ $name == */* ]]; then WPORG_CODE_DIR=$(dirname "$name"); export WPORG_CODE_DIR; name=$(basename "$name"); fi
	[[ $name =~ ^[A-Za-z0-9._-]+$ ]] || die "Bad repo name: $name"
	WPORG_REPO_NAME=$name
	WPORG_REPO="$WPORG_CODE_DIR/$name"
	[[ -d $WPORG_REPO/.git ]] || die "No checkout of $name at $WPORG_REPO."
	WPORG_GH_REPO=$(gh_repo "$name")
	WPORG_BASE=$(base_remote "$WPORG_REPO")
	WPORG_LINKS=()
	if has_profile "$name"; then
		WPORG_BRANCH=$(profile_get "$name" .branch)
		WPORG_PUSH_REMOTE=$([[ $(profile_get "$name" .push) == fork ]] && echo fork || echo origin)
		read -ra WPORG_LINKS <<< "$(profile_get "$name" '.links // [] | join(" ")')"
		WPORG_SITE=$(profile_get "$name" .site)
		# A repos.json from before the profiles has the branch and push target only.
		if [[ $name == wordpress.org ]] && ! jq -e '.repos["wordpress.org"] | has("links")' "$WPORG_PIPELINE_DIR/repos.json" >/dev/null; then
			WPORG_LINKS=(vendor environments/node_modules); WPORG_SITE=https://wordpress.org
		fi
	elif [[ $name == wordpress.org ]]; then
		warn "No wordpress.org profile in $WPORG_PIPELINE_DIR/repos.json; using built-in defaults. Set WPORG_PIPELINE_DIR to your wporg-pipeline checkout."
		WPORG_BRANCH=trunk; WPORG_PUSH_REMOTE=fork; WPORG_LINKS=(vendor environments/node_modules); WPORG_SITE=https://wordpress.org
	else
		[[ -n $WPORG_GH_REPO ]] || die "The $WPORG_BASE remote of $WPORG_REPO is not on github.com."
		WPORG_BRANCH=$(gh api "repos/$WPORG_GH_REPO" --jq .default_branch) || die "GitHub does not show $WPORG_GH_REPO to this login."
		WPORG_PUSH_REMOTE=$(git -C "$WPORG_REPO" remote get-url fork >/dev/null 2>&1 && echo fork || echo origin)
		WPORG_SITE=""
	fi
	[[ -n $WPORG_BRANCH ]] || die "The $name profile has no default branch."
	WPORG_DEFAULT_BRANCH=$WPORG_BRANCH
}

# checkouts — "<owner>/<repo>	<folder>" for every main checkout of a GitHub repo in $WPORG_CODE_DIR, the first part in lower case.
checkouts() {
	local d slug
	for d in "$WPORG_CODE_DIR"/*/; do
		d=$(basename "$d")
		[[ $d =~ ^[A-Za-z0-9._-]+$ && -d $WPORG_CODE_DIR/$d/.git ]] || continue
		slug=$(gh_repo "$d")
		if [[ -n $slug ]]; then printf '%s\t%s\n' "${slug,,}" "$d"; fi
	done
}

# checkout_of <owner>/<repo> — its folder in the checkouts list on stdin: the one named like the repo, else the first.
checkout_of() {
	awk -F'\t' -v slug="${1,,}" '$1 == slug { if (tolower($2) == substr(slug, index(slug, "/") + 1)) { named = $2 } else if (!first) { first = $2 } }
		END { if (named || first) print (named ? named : first) }'
}

# pipeline_file <path> — a file of the wporg-pipeline checkout. Assign it (f=$(pipeline_file …)) so a missing file stops the script.
pipeline_file() {
	local f="$WPORG_PIPELINE_DIR/$1"
	[[ -f $f ]] || die "$f not found: that checkout predates the repo profiles. Pull it once they have merged, or set WPORG_PIPELINE_DIR to a checkout that has them."
	echo "$f"
}

# repo_arg <args...> — split --repo <name> off a command line: prints the name (maybe empty), then each other arg, one per line.
# Use: { read -r repo; mapfile -t args; } < <(repo_arg "$@")
repo_arg() {
	local repo="" rest=()
	while [[ $# -gt 0 ]]; do
		case $1 in
			--repo)   repo=${2:-}; shift; [[ $# -gt 0 ]] && shift ;;
			--repo=*) repo=${1#--repo=}; shift ;;
			*)        rest+=("$1"); shift ;;
		esac
	done
	printf '%s\n' "$repo" "${rest[@]+"${rest[@]}"}"
}

# pr_key <pr> — the name of a PR's state, review, and lock files: <repo>-<PR>.
pr_key() { echo "$WPORG_REPO_NAME-$1"; }

# migrate_legacy <dir> <suffix>... — wordpress.org files from before repo profiles were named <PR><suffix>; rename them to wordpress.org-<PR><suffix>.
migrate_legacy() {
	local dir=$1 f n sfx
	shift
	[[ -d $dir ]] || return 0
	for sfx in "$@"; do
		for f in "$dir"/[0-9]*"$sfx"; do
			[[ -f $f ]] || continue
			n=$(basename "$f" "$sfx")
			if [[ $n =~ ^[0-9]+$ && ! -e $dir/wordpress.org-$n$sfx ]]; then mv -n "$f" "$dir/wordpress.org-$n$sfx" 2>/dev/null || true; fi
		done
	done
}

# links_re — an extended regex matching exactly the profile's dependency links; it matches nothing when there are none.
links_re() {
	local alt
	alt=$(IFS='|'; echo "${WPORG_LINKS[*]+"${WPORG_LINKS[*]}"}")
	if [[ -n $alt ]]; then echo "^(${alt//./\\.})/?\$"; else echo '^$.'; fi
}

# untracked_links — drop the dependency links from `git status --porcelain` output; they are ours, not the branch's.
untracked_links() { local re; re=$(links_re); grep -vE "^\?\? ${re#^}" || true; }

# trust_of <path> — "own" or "other", as `wporg-worktree pr` recorded it for the worktree's branch. Branches from
# `wporg-worktree new` are yours; a pr-<N> branch from before the record is someone else's.
trust_of() {
	local b t
	b=$(git -C "$1" branch --show-current 2>/dev/null)
	t=$(git -C "$1" config "branch.$b.wporgTrust" 2>/dev/null || true)
	[[ -n $t ]] || t=$([[ $b == pr-* ]] && echo other || echo own)
	echo "$t"
}

# use_pr_base <path> — make WPORG_BRANCH the branch the worktree's PR goes into, as `wporg-worktree pr` recorded it.
use_pr_base() {
	local b
	b=$(git -C "$1" config "branch.$(git -C "$1" branch --show-current).wporgBase" 2>/dev/null || true)
	WPORG_BRANCH=${b:-$WPORG_BRANCH}
}

# Files that drive the tools rather than the site: CI and test config, dependency manifests, agent and editor
# instructions. Someone else's PR that changes one runs only with --trust-config, since installs and checks run them.
TOOLING_RE='^\.github/|(^|/)(composer\.(json|lock)|package(-lock)?\.json|npm-shrinkwrap\.json|yarn\.lock|pnpm-lock\.yaml|\.npmrc|\.yarnrc(\.yml)?|\.wp-env(\.[a-z]+)?\.json|phpcs\.xml(\.dist)?|\.phpcs\.xml(\.dist)?|phpunit\.xml(\.dist)?|AGENTS\.md|CLAUDE\.md|\.mcp\.json|Makefile|pyproject\.toml)$|(^|/)\.(claude|husky)/|^environments/'

# tooling_changes <path> — the files the worktree's PR changes that match TOOLING_RE.
tooling_changes() { git -C "$1" diff --name-only "$WPORG_BASE/$WPORG_BRANCH...HEAD" | grep -E "$TOOLING_RE" || true; }

# Headless sessions load the user's settings only, and no MCP servers: a checkout's .claude/, CLAUDE.md, hooks and
# .mcp.json are the PR's to change. repo_context puts the repo's own instructions back, from the default branch.
WPORG_ISOLATION=(--setting-sources user --strict-mcp-config)

# repo_context [<changed file>...] — AGENTS.md at the root and in every directory above a changed file, as the
# default branch has them, never the PR's copies.
repo_context() {
	local f d dirs="" out=""
	for f in "$@"; do
		d=$(dirname "$f")
		while [[ $d != . && $d != / ]]; do dirs+="$d"$'\n'; d=$(dirname "$d"); done
	done
	while IFS= read -r d; do
		local p=${d:+$d/}AGENTS.md text
		text=$(git -C "$WPORG_REPO" show "$WPORG_BASE/$WPORG_BRANCH:$p" 2>/dev/null) || continue
		out+=$'\n\n'"# $WPORG_GH_REPO: $p (from $WPORG_BASE/$WPORG_BRANCH)"$'\n\n'"$text"
	done < <({ echo ""; sort -u <<< "$dirs" | grep -v '^$'; } || true)
	printf '%s' "$out"
}

# review_policy — the shared review policy, with the repo's site in its realism test, or the repo itself when it serves none.
review_policy() {
	local f
	f=$(pipeline_file review-policy.md)
	if [[ -n $WPORG_SITE ]]; then
		sed "s|the site this repo serves|the site this repo serves ($WPORG_SITE)|g" "$f"
	else
		sed "s|a realistic request on the site this repo serves|realistic use of $WPORG_GH_REPO|g" "$f"
	fi
}

require() {
	local c
	for c in "$@"; do
		command -v "$c" >/dev/null 2>&1 || die "Required command not found: $c"
	done
}

# git_retry <args...> — a git command that may contend for a shared ref lock when runs overlap; retried briefly.
git_retry() {
	local n
	for n in 1 2 3 4 5; do
		git "$@" 2>/dev/null && return 0
		sleep $(( n * 2 ))
	done
	git "$@"
}
