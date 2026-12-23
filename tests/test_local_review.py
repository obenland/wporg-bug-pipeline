"""Tests for the local pipeline (local/bin): what a review session may do, what is checked afterwards, and what is pushed.

Run from the repo root: python3 -m unittest discover -s tests
`claude` and `gh` are stubbed on PATH and every repository is a throwaway one, so nothing is reviewed or posted.
"""
import json
import os
import subprocess
import tempfile
import unittest

from test_retro import BIN, StateRepo, git

# The sections every record has.
REPORT = '## Findings (round 1)\n\nNone.\n\n## Triage (round 1)\n\nNone.\n\n'
LOCAL = os.path.join(os.path.dirname(BIN), 'local', 'bin')
FAKE_GH = """#!/bin/sh
case "$1 $2" in
	"pr view") for a in "$@"; do q=$a; done; case "$q" in .*) jq -r "$q" "$FAKE_PR" ;; *) cat "$FAKE_PR" ;; esac ;;
	"api user") echo me ;;
	"api repos/WordPress/wporg-make/pulls/7") printf 'me\tWordPress/wporg-make\n' ;;
	"api repos/"*) echo trunk ;;
	"api --paginate") jq '[{number: 7, draft: false, user: .author, head: {sha: .headRefOid}}]' "$FAKE_PR" ;;
	"search prs") printf 'elsewhere/thing\nme/tool\n' ;;
	"pr list") jq -r '"merged 7 " + .headRefOid' "$FAKE_PR" ;;
esac
"""
# Asked for a repo's checks, it keeps the files it was given and answers with the test's. Otherwise it records its arguments,
# then does what the test asks for in place of a review.
FAKE_CLAUDE = """#!/bin/sh
[ "$1" = -p ] || exit 1
case "$*" in *--json-schema*) cp -R . "$FAKE_ARGS.tree"; jq -n --argjson c "$FAKE_LIST" '{is_error: false, structured_output: {checks: $c}}'; exit ;; esac
for a in "$@"; do printf '%s\\n' "$a"; done > "$FAKE_ARGS"
cat > "$FAKE_ARGS.prompt"
sh -c "$FAKE_WORK" >&2
jq -n --arg r "$FAKE_REPORT" '{is_error: false, result: $r, num_turns: 1, total_cost_usd: 0}'
"""

# Signed out, as Antigravity answers then.
FAKE_AGY = """#!/bin/sh
[ "$1" != usage ] && touch "$FAKE_ARGS.agy"
echo "Error: Please sign in to view account usage. Launch the CLI without arguments to sign in."
exit 1
"""


class LocalReviewTest(unittest.TestCase):
	def setUp(self):
		self.tmp = tempfile.TemporaryDirectory()
		self.state = StateRepo()
		self.dir = os.path.realpath(self.tmp.name)
		self.bin = os.path.join(self.dir, 'bin')
		os.makedirs(self.bin)
		# The checks a profile lists are not what is tested here, so the tools they call only say yes or no.
		checks = '#!/bin/sh\nexit "${FAKE_CHECKS:-0}"\n'
		stubs = {'gh': FAKE_GH, 'claude': FAKE_CLAUDE, 'docker': '#!/bin/sh\n', 'agy': FAKE_AGY, 'lockf': '#!/bin/sh\nshift 2\nexec "$@"\n', **dict.fromkeys(('npm', 'npx', 'composer', 'yarn'), checks)}
		for name, body in stubs.items():
			with open(os.path.join(self.bin, name), 'w') as f:
				f.write(body)
			os.chmod(os.path.join(self.bin, name), 0o755)
		origin = os.path.join(self.dir, 'github.com', 'WordPress', 'wporg-make')
		subprocess.run(['git', 'init', '-q', '--bare', '-b', 'trunk', origin], check=True)
		self.repo = os.path.join(self.dir, 'code', 'wporg-make')
		subprocess.run(['git', 'init', '-q', '-b', 'trunk', self.repo], check=True)
		# HOME is a throwaway folder too, so neither repository can use the machine's own identity.
		for repo in (self.repo, self.state.dir):
			git(repo, 'config', 'user.name', 'ci')
			git(repo, 'config', 'user.email', 'ci@localhost')
			git(repo, 'config', 'commit.gpgsign', 'false')
		git(self.repo, 'remote', 'add', 'origin', origin)
		self.commit('a.php', 'one\n', 'Start')
		git(self.repo, 'push', '-q', 'origin', 'trunk')
		git(self.repo, 'checkout', '-q', '-b', 'fix/thing')
		self.head = self.commit('a.php', 'two\n', 'Change')
		git(self.repo, 'push', '-q', 'origin', 'fix/thing', 'fix/thing:refs/pull/7/head')
		git(self.repo, 'checkout', '-q', 'trunk')

	def tearDown(self):
		self.tmp.cleanup()
		self.state.cleanup()

	def commit(self, path, content, subject):
		with open(os.path.join(self.repo, path), 'w') as f:
			f.write(content)
		git(self.repo, 'add', '-A')
		git(self.repo, 'commit', '-q', '-m', subject)
		return git(self.repo, 'rev-parse', 'HEAD').strip()

	def review(self, author, work, report=REPORT, command=('wporg-review', '7'), checks='0', second='none', slug='WordPress/wporg-make', folder=None, listed='[]', base='trunk', ref='fix/thing'):
		owner, repo = slug.split('/')
		where = ['--repo', folder or repo] if folder != '' else []
		pr = os.path.join(self.dir, 'pr.json')
		with open(pr, 'w') as f:
			json.dump({'headRefName': ref, 'baseRefName': base, 'headRefOid': self.head, 'headRepository': {'name': repo},
				'headRepositoryOwner': {'login': owner}, 'author': {'login': author}, 'state': 'OPEN', 'isDraft': False}, f)
		out = subprocess.run([os.path.join(LOCAL, command[0]), *where, *command[1:]], capture_output=True, text=True, cwd=self.dir, env={
			**os.environ, 'HOME': self.dir, 'PATH': self.bin + os.pathsep + os.environ['PATH'], 'WPORG_SECOND': second, 'WPORG_STATE_DIR': self.state.dir,
			'WPORG_CODE_DIR': os.path.join(self.dir, 'code'), 'FAKE_PR': pr, 'FAKE_ARGS': os.path.join(self.dir, 'args'),
			'FAKE_WORK': work, 'FAKE_REPORT': report, 'FAKE_CHECKS': checks, 'FAKE_LIST': listed, 'WPORG_PIPELINE_UPDATED': '1'})
		if os.path.exists(os.path.join(self.dir, 'args')):
			with open(os.path.join(self.dir, 'args')) as f:
				self.args = f.read().splitlines()
		return out

	def subjects(self):
		return git(self.repo, 'log', '--format=%s', f'{self.head}..fix/thing').split('\n')[:-1]

	def test_someone_elses_code_gets_no_shell_and_its_fix_is_committed(self):
		"""Text in a contributor's diff could otherwise have commands run on the owner's machine."""
		out = self.review('someone', 'echo three > a.php', REPORT + 'Commit subject: Fix the thing')
		self.assertEqual(out.returncode, 0, out.stderr)
		self.assertEqual(self.args[self.args.index('--tools') + 1], 'Read,Grep,Glob,Edit,Write,Agent')
		self.assertEqual(self.args[self.args.index('--permission-mode') + 1], 'default')
		# The owner's settings allow reading any file, so they stay out.
		self.assertEqual(self.args[self.args.index('--setting-sources') + 1], '')
		self.assertEqual(self.subjects(), ['Fix the thing'])

	def test_your_own_pr_gets_a_shell_that_cannot_push(self):
		"""The session still reads text from bots and third parties, so nothing it runs may leave the machine."""
		out = self.review('me', 'echo three > a.php; git commit -qam "Fix the thing"; git -C . push origin fix/thing')
		self.assertEqual(out.returncode, 0, out.stderr)
		self.assertFalse(self.pushed())
		self.assertNotIn('--tools', self.args)
		deny = json.loads(self.args[self.args.index('--settings') + 1])['permissions']['deny']
		self.assertLessEqual({'Bash(git push:*)', 'Bash(gh api:*)', 'Bash(curl:*)', 'WebFetch'}, set(deny))

	def test_your_own_pr_outside_the_wordpress_organization_is_yours(self):
		"""Taken for a stranger's, it would be reviewed without a shell and its fixes never pushed."""
		slug = 'GlotPress/gp-translation-helpers'
		origin, repo = os.path.join(self.dir, 'github.com', slug), os.path.join(self.dir, 'code', 'gp-translation-helpers')
		os.makedirs(os.path.dirname(origin))
		os.rename(os.path.join(self.dir, 'github.com', 'WordPress', 'wporg-make'), origin)
		os.rename(self.repo, repo)
		git(repo, 'remote', 'set-url', 'origin', origin)
		git(repo, 'push', '-q', 'origin', 'trunk:main')
		out = self.review('me', ':', slug=slug)
		self.assertEqual(out.returncode, 0, out.stderr)
		self.assertNotIn('--tools', self.args)

	def test_the_event_log_survives_any_message(self):
		"""One line that is not JSON makes `wporg-pipeline status` fail for every PR."""
		log, detail = os.path.join(self.dir, 'events.jsonl'), 'a "quote", a \\ and\na second line'
		subprocess.run(['bash', '-c', 'source "$1"; event review failed 7 "$2"', '-', os.path.join(LOCAL, 'lib.sh'), detail], check=True, env={**os.environ, 'WPORG_EVENT_LOG': log})
		with open(log) as f:
			self.assertEqual([json.loads(line)['detail'] for line in f], [detail])

	def test_a_session_that_strays_from_the_steps_fails_the_run(self):
		"""The steps are instructions, and what comes out of them is tested and pushed without anyone looking."""
		self.assertIn("rewrote the PR's own commits", self.review('me', 'git commit -q --amend -m "Rewritten"').stderr)
		git(os.path.join(self.dir, 'code', 'wporg-make-fix-thing'), 'reset', '-q', '--hard', self.head)
		out = self.review('me', 'echo stray > b.php')
		self.assertIn('left uncommitted changes', out.stderr)
		self.assertEqual(out.returncode, 1)

	def test_findings_are_saved_when_the_edits_cannot_be_committed(self):
		"""The reply may leave out the subject line, and the review would have to be run and paid for again."""
		out = self.review('someone', 'echo three > a.php', REPORT + '- Fixed.\n\n**Commit subject: Fix**')
		self.assertIn('named no commit subject', out.stderr)
		with open(os.path.join(self.dir, '.cache', 'wporg-pipeline', 'reviews', 'wporg-make-7.md')) as f:
			self.assertIn('- Fixed.', f.read())

	def test_a_worktree_the_pr_has_moved_past_is_not_reviewed(self):
		"""The old code would be reviewed and the PR's new head recorded as done, so nobody would look at it."""
		self.review('someone', 'echo three > a.php', REPORT + 'Commit subject: Fix the thing')
		git(self.repo, 'checkout', '-q', '--detach', self.head)
		self.head = self.commit('b.php', 'new\n', 'More')
		git(self.repo, 'push', '-q', 'origin', 'HEAD:refs/heads/fix/thing', 'HEAD:refs/pull/7/head')
		os.remove(os.path.join(self.dir, 'args.prompt'))
		out = self.review('someone', 'true', command=('wporg-pipeline', 'run', '7'))
		self.assertIn('has commits that are not in the PR', out.stdout, out.stderr)
		self.assertFalse(os.path.exists(os.path.join(self.dir, 'args.prompt')))

	def test_a_session_that_did_not_review_does_not_count(self):
		"""It ends without an error and with a clean tree, and a head recorded as reviewed is never looked at again."""
		run = ('wporg-pipeline', 'run', '7')
		out = self.review('me', 'true', 'I could not start the reviewer subagent.', command=run)
		self.assertIn('the review did not finish', out.stdout, out.stderr)
		self.assertNotIn('did not finish', self.review('me', 'true', command=run).stdout)

	def test_your_own_unpushed_commit_is_not_taken_for_a_fix(self):
		"""It would be pushed as the review's, or offered for deletion as something a session left behind."""
		self.review('me', 'true', command=('wporg-pipeline', 'run', '7'))
		tree = os.path.join(self.dir, 'code', 'wporg-make-fix-thing')
		git(tree, 'commit', '-q', '--allow-empty', '-m', 'Mine')
		out = self.review('me', 'true', command=('wporg-pipeline', 'run', '7'))
		self.assertIn('has commits that are not in the PR; push them', out.stdout, out.stderr)
		self.assertFalse(self.pushed())

	def test_a_commit_you_make_during_a_run_is_not_pushed(self):
		"""The run goes on in the background, in the worktree you may be working in."""
		mine = 'env -u GIT_COMMITTER_NAME git commit -q --allow-empty -m Mine'
		fix = 'git commit -q --allow-empty -m "Fix the thing"'
		run = ('wporg-pipeline', 'run', '7')
		out = self.review('me', f'{fix}; {mine}', command=run)
		self.assertIn('has commits the review did not make', out.stderr)
		self.assertFalse(self.pushed())
		tree = os.path.join(self.dir, 'code', 'wporg-make-fix-thing')
		git(tree, 'reset', '-q', '--hard', self.head)
		# The first check of the profile stands in for the time the checks take.
		with open(os.path.join(self.bin, 'composer'), 'w') as f:
			f.write(f'#!/bin/sh\ngit -C "{tree}" commit -q --allow-empty -m Mine\n')
		self.review('me', fix, command=run)
		self.assertEqual(git(self.repo, 'log', '-1', '--format=%s', git(self.repo, 'ls-remote', 'origin', 'refs/heads/fix/thing').split()[0]).strip(), 'Fix the thing')

	def test_a_fix_on_another_branch_is_not_reported_as_pushed(self):
		"""Pushing the unchanged PR branch succeeds, and the fix would be lost behind a good verdict."""
		out = self.review('me', 'git checkout -qb other; git commit -q --allow-empty -m Fix', command=('wporg-pipeline', 'run', '7'))
		self.assertIn('on another branch', out.stderr)

	def test_a_second_reviewer_that_is_signed_out_is_named_in_the_verdict(self):
		"""Otherwise it goes missing from every review unnoticed, and a prompt would open the browser and wait."""
		out = self.review('me', 'true', command=('wporg-pipeline', 'run', '7'), second='agy')
		self.assertIn('(second reviewer: agy: Error: Please sign in', out.stdout, out.stderr)
		self.assertFalse(os.path.exists(os.path.join(self.dir, 'args.agy')))

	def pushed(self):
		return git(self.repo, 'ls-remote', 'origin', 'refs/heads/fix/thing').split()[0] != self.head

	def test_a_run_pushes_the_fix_to_your_own_pr(self):
		"""A fix that fails the checks here goes too, for CI to judge: held back, it was lost when the PR merged."""
		out = self.review('me', 'echo three > a.php; git commit -qam "Fix the thing"', command=('wporg-pipeline', 'run', '7'), checks='1')
		self.assertIn('checks failed locally; pushed 1 fix commit(s)', out.stdout, out.stderr)
		self.assertTrue(self.pushed())
		self.assertIn('items/pr-wporg-make-7/claim.json', git(self.state.origin, 'ls-tree', '-r', '--name-only', 'claude/state'), out.stderr)

	def test_a_fix_whose_push_was_refused_is_pushed_by_the_next_run(self):
		"""It is the one commit the PR may lack, and refusing it too would leave the review's work behind."""
		run = ('wporg-pipeline', 'run', '7')
		hook = os.path.join(self.dir, 'github.com', 'WordPress', 'wporg-make', 'hooks', 'pre-receive')
		with open(hook, 'w') as f:
			f.write('#!/bin/sh\nexit 1\n')
		os.chmod(hook, 0o755)
		self.assertIn('push refused', self.review('me', 'git commit -q --allow-empty -m "Fix the thing"', command=run).stdout)
		os.remove(hook)
		self.review('me', 'true', command=run)
		self.assertTrue(self.pushed())

	def test_a_run_never_pushes_a_strayed_review_or_someone_elses_pr(self):
		"""Both leave commits in the worktree that a person has to look at first."""
		out = self.review('someone', 'echo three > a.php', REPORT + 'Commit subject: Fix the thing', command=('wporg-pipeline', 'run', '7'))
		self.assertIn('tests not run', out.stdout, out.stderr)
		self.assertFalse(self.pushed())
		git(os.path.join(self.dir, 'code', 'wporg-make-fix-thing'), 'reset', '-q', '--hard', self.head)
		out = self.review('me', 'git commit -q --allow-empty -m "Fix"; echo stray > b.php', command=('wporg-pipeline', 'run', '7', '--force'))
		self.assertIn('look through them first', out.stdout, out.stderr)
		self.assertFalse(self.pushed())

	def test_a_pr_whose_branch_you_are_on_is_not_worked_on_there(self):
		"""The run would fast-forward, rebase, and commit under files you have open."""
		git(self.repo, 'checkout', '-q', 'fix/thing')
		out = self.review('me', 'echo three > a.php; git commit -qam "Fix the thing"', command=('wporg-pipeline', 'run', '7'))
		self.assertIn('pushed 1 fix commit(s)', out.stdout, out.stderr)
		self.assertEqual(git(self.repo, 'rev-parse', 'HEAD').strip(), self.head)

	def amend(self):
		"""Rewrite the PR's commit in the main checkout and force-push it."""
		git(self.repo, 'checkout', '-q', 'fix/thing')
		git(self.repo, 'commit', '-q', '--amend', '--allow-empty', '-m', 'Change ' + self.head)
		self.head = git(self.repo, 'rev-parse', 'HEAD').strip()
		git(self.repo, 'push', '-q', '-f', 'origin', 'fix/thing', 'fix/thing:refs/pull/7/head')

	def test_a_run_follows_your_force_push(self):
		"""Rebasing is how a PR is brought up to date, and every later run would be blocked by the head it replaced."""
		self.amend()
		run, tree = ('wporg-pipeline', 'run', '7'), os.path.join(self.dir, 'code', 'wporg-make-pr-7')
		self.review('me', 'true', command=run)
		self.amend()
		self.assertNotIn('blocked', self.review('me', 'true', command=run).stdout)
		self.assertEqual(git(tree, 'rev-parse', 'HEAD').strip(), self.head)

	def test_a_force_push_does_not_drop_an_unpushed_fix(self):
		"""It is nowhere else."""
		self.amend()
		run, tree = ('wporg-pipeline', 'run', '7'), os.path.join(self.dir, 'code', 'wporg-make-pr-7')
		self.review('someone', 'echo three > a.php', REPORT + 'Commit subject: Fix the thing', command=run)
		self.amend()
		self.assertIn('has commits that are not in the PR', self.review('someone', 'true', command=run).stdout)
		self.assertEqual(git(tree, 'log', '-1', '--format=%s').strip(), 'Fix the thing')

	def test_a_prs_own_worktree_stays_in_use(self):
		"""Abandoned when the main checkout moves on, it would take an unpushed fix with it."""
		def path():
			return self.review('me', 'true', command=('wporg-worktree', 'pr', '7')).stdout.split('\t')[1]
		git(self.repo, 'checkout', '-q', '-b', 'pr-7')
		other = path()
		self.assertNotEqual(other, self.repo)
		git(self.repo, 'worktree', 'remove', other)
		git(self.repo, 'checkout', '-q', 'fix/thing')
		git(self.repo, 'branch', '-q', '-D', 'pr-7')
		own = path()
		self.assertTrue(own.endswith('wporg-make-pr-7'), own)
		git(self.repo, 'checkout', '-q', 'trunk')
		self.assertEqual(path(), own)

	def test_a_fix_is_never_pushed_to_the_default_branch(self):
		"""A PR from trunk into production has trunk as its branch."""
		self.move('me/tool', 'tool')
		git(self.repo, 'push', '-q', 'origin', 'trunk:production')
		self.head = self.commit('a.php', 'two\n', 'Release')
		git(self.repo, 'push', '-q', '-f', 'origin', 'trunk', 'trunk:refs/pull/7/head')
		out = self.review('me', 'git commit -q --allow-empty -m "Fix the thing"', command=('wporg-pipeline', 'run', '7'), slug='me/tool', base='production', ref='trunk')
		self.assertIn('1 fix commit(s) to push with', out.stdout, out.stderr)
		self.assertEqual(git(self.repo, 'ls-remote', 'origin', 'refs/heads/trunk').split()[0], self.head)

	def test_a_pr_into_another_branch_goes_by_that_branch(self):
		"""Rebased onto trunk and force-pushed, it would carry the other PR's commits, and the review would cover both."""
		self.move('me/tool', 'tool')
		git(self.repo, 'checkout', '-q', '-b', 'stack', 'trunk')
		self.commit('b.php', 'from the other PR\n', 'Other')
		git(self.repo, 'checkout', '-q', '-B', 'fix/thing')
		self.head = self.commit('a.php', 'two\n', 'Change')
		git(self.repo, 'push', '-q', '-f', 'origin', 'stack', 'fix/thing', 'fix/thing:refs/pull/7/head')
		git(self.repo, 'checkout', '-q', 'trunk')
		self.commit('a.php', 'moved on\n', 'Conflict')
		git(self.repo, 'push', '-q', 'origin', 'trunk')
		out = self.review('me', 'true', command=('wporg-pipeline', 'run', '7'), slug='me/tool', base='stack')
		self.assertIn('ready: nothing to fix', out.stdout, out.stderr)
		with open(os.path.join(self.dir, 'args.prompt')) as f:
			self.assertNotIn('from the other PR', f.read())
		git(self.repo, 'checkout', '-q', 'stack')
		self.commit('a.php', 'moved on too\n', 'Conflict')
		git(self.repo, 'push', '-q', 'origin', 'stack')
		out = self.review('me', 'true', command=('wporg-pipeline', 'run', '7', '--force'), slug='me/tool', base='stack')
		self.assertIn('conflicts with stack', out.stdout, out.stderr)
		self.assertFalse(self.pushed())

	def test_a_clone_that_fetches_only_some_branches_gets_its_worktree(self):
		"""And a worktree that cannot be made is an error, not the path of a folder that isn't there."""
		git(self.repo, 'config', 'remote.origin.fetch', '+refs/heads/trunk:refs/remotes/origin/trunk')
		git(self.repo, 'branch', '-q', '-D', 'fix/thing')
		git(self.repo, 'update-ref', '-d', 'refs/remotes/origin/fix/thing')
		git(self.repo, 'branch', 'fix')
		out = self.review('me', 'true', command=('wporg-worktree', 'pr', '7'))
		self.assertNotEqual(out.returncode, 0, out.stdout)
		git(self.repo, 'branch', '-q', '-D', 'fix')
		out = self.review('me', 'true', command=('wporg-worktree', 'pr', '7'))
		self.assertEqual(git(out.stdout.split('\t')[1], 'rev-parse', 'HEAD').strip(), self.head, out.stderr)

	def move(self, slug, folder):
		"""Make the repository one that repos.json does not know, checked out in <folder>."""
		origin, repo = os.path.join(self.dir, 'github.com', slug), os.path.join(self.dir, 'code', folder)
		os.makedirs(os.path.dirname(origin), exist_ok=True)
		os.rename(os.path.join(self.dir, 'github.com', 'WordPress', 'wporg-make'), origin)
		os.rename(self.repo, repo)
		git(repo, 'remote', 'set-url', 'origin', origin)
		self.repo = repo

	def push_trunk(self, path, content):
		git(self.repo, 'checkout', '-q', 'trunk')
		os.makedirs(os.path.dirname(os.path.join(self.repo, path)), exist_ok=True)
		self.commit(path, content, 'Trunk')
		git(self.repo, 'push', '-q', 'origin', 'trunk')

	def test_a_repo_without_a_profile_runs_the_checks_of_its_default_branch(self):
		"""A failure has to reach the verdict, and a PR must not choose the commands that judge it."""
		self.move('me/tool', 'tool')
		ci = '.github/workflows/ci.yml'
		self.push_trunk(ci, 'ours\n')
		git(self.repo, 'checkout', '-q', '-B', 'fix/thing', 'trunk')
		self.head = self.commit(ci, "the PR's\n", 'Change')
		git(self.repo, 'push', '-q', '-f', 'origin', 'fix/thing', 'fix/thing:refs/pull/7/head')
		git(self.repo, 'checkout', '-q', 'trunk')
		out = self.review('me', 'echo three > a.php; git commit -qam "Fix the thing"', command=('wporg-pipeline', 'run', '7'), slug='me/tool',
			listed='[{"name": "Pass", "run": "true"}, {"name": "Unit tests", "run": "test -f a.php && exit 3"}]')
		self.assertIn('checks failed locally; pushed 1 fix commit(s)', out.stdout, out.stderr)
		self.assertIn('Unit tests failed', out.stderr)
		self.assertTrue(self.pushed())
		with open(os.path.join(self.dir, 'args.tree', ci)) as f:
			self.assertEqual(f.read(), 'ours\n')

	def test_a_repo_with_nothing_to_run_says_so(self):
		"""Ready would otherwise read as tested."""
		self.move('me/tool', 'tool')
		out = self.review('me', 'true', command=('wporg-pipeline', 'run', '7'), slug='me/tool')
		self.assertIn('ready: nothing to fix; no tests run', out.stdout, out.stderr)

	def test_a_pr_from_the_fork_a_checkout_has_as_its_origin_is_yours(self):
		"""The PR lives in the repo that upstream points at, and its fix goes back to the fork."""
		self.move('me/tool', 'my-tool')
		upstream = os.path.join(self.dir, 'github.com', 'maker', 'tool')
		subprocess.run(['git', 'clone', '-q', '--mirror', os.path.join(self.dir, 'github.com', 'me', 'tool'), upstream], check=True)
		git(self.repo, 'remote', 'add', 'upstream', upstream)
		out = self.review('me', 'git commit -q --allow-empty -m "Fix the thing"', command=('wporg-pipeline', 'run', '7'), slug='me/tool', folder='my-tool')
		self.assertIn('maker/tool#7: ready: pushed 1 fix commit(s)', out.stdout, out.stderr)
		self.assertNotIn('--tools', self.args)
		self.assertTrue(self.pushed())

	def test_a_collaborators_pr_on_your_own_repo_is_not_yours(self):
		"""The branch is in your repo, but the code is not your own."""
		self.move('me/tool', 'tool')
		out = self.review('someone', 'true', slug='me/tool')
		self.assertEqual(out.returncode, 0, out.stderr)
		self.assertIn('--tools', self.args)

	def test_a_sweep_covers_a_repo_without_a_profile(self):
		"""The folder's name may differ from the repo's, and repos without a checkout are passed over."""
		self.move('me/tool', 'my-tool')
		out = self.review('me', 'true', command=('wporg-pipeline', 'sweep'), slug='me/tool', folder='')
		self.assertIn('1 open PRs, 1 run', out.stderr)
		self.assertIn('my-tool-7: ready: nothing to fix', out.stderr)

	def test_prune_keeps_worktrees_you_made_in_a_repo_without_a_profile(self):
		"""The scripts share those repos with your other work, and a merged branch may still be in use there."""
		self.move('me/tool', 'tool')
		mine, theirs = (os.path.join(self.dir, 'code', name) for name in ('mine', 'tool-fix-thing'))
		git(self.repo, 'worktree', 'add', '-q', '-b', 'mine', mine, self.head)
		self.review('me', 'true', command=('wporg-test', '7'), slug='me/tool', listed='[{"name": "Pass", "run": "true"}]')
		self.assertTrue(os.path.isdir(theirs + '-merge/tool'))
		open(os.path.join(theirs + '-merge', '.DS_Store'), 'w').close()
		out = self.review('me', 'true', command=('wporg-worktree', 'prune'), slug='me/tool')
		self.assertFalse(os.path.isdir(theirs), out.stderr)
		self.assertEqual(os.listdir(theirs + '-merge'), ['.DS_Store'])
		self.assertNotIn('fix/thing', git(self.repo, 'branch', '--list', 'fix/thing'))
		self.assertTrue(os.path.isdir(mine))

	def queued(self, url, cwd):
		payload = {'tool_name': 'Bash', 'cwd': cwd, 'tool_input': {'command': 'gh pr create --fill'}, 'tool_response': {'stdout': url + '\n'}}
		return subprocess.run([os.path.join(LOCAL, 'wporg-on-pr-create')], input=json.dumps(payload), capture_output=True, text=True,
			env={**os.environ, 'HOME': self.dir, 'WPORG_CODE_DIR': os.path.join(self.dir, 'code')}).stdout

	def test_a_new_pr_starts_the_pipeline_in_any_repo_with_a_checkout(self):
		"""Found by its remote, since a folder may have another name, and in a checkout elsewhere by its path."""
		self.move('me/tool', 'my-tool')
		self.assertIn('--repo my-tool run 7', self.queued('https://github.com/me/tool/pull/7', self.dir))
		self.assertEqual(self.queued('https://github.com/else/tool/pull/7', self.repo), '')
		outside = os.path.join(self.dir, 'dotfiles')
		os.rename(self.repo, outside)
		self.assertIn(f'--repo {outside} run 7', self.queued('https://github.com/me/tool/pull/7', outside))
		out = self.review('me', 'true', command=('wporg-pipeline', 'run', '7'), slug='me/tool', folder=outside)
		self.assertIn('me/tool#7: ready', out.stdout, out.stderr)


if __name__ == '__main__':
	unittest.main()
