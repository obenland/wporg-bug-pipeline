"""Tests for how the shepherd handles PRs their owner opened by hand (bin/follow-pr).

Run from the repo root: python3 -m unittest discover -s tests
The state is a throwaway repository and `gh` is stubbed on PATH, so nothing reaches GitHub.
"""
import json
import os
import subprocess
import tempfile
import unittest
from datetime import datetime, timedelta, timezone

import test_retro
from test_retro import BIN, StateRepo, git

URL = 'https://github.com/WordPress/wporg-make/pull/7'
FAKE_GH = """#!/bin/sh
case "$2" in
	*/pulls/7) jq -r "${4:-.}" "$FAKE_PR" ;;
	user) echo me ;;
	*/pulls/7/comments*) echo '[{"body": "'"$FAKE_BODY"'", "updated_at": "2026-12-01T02:00:00Z", "user": {"type": "'"$FAKE_BY"'", "login": "'"$FAKE_BY"'"}}]' ;;
	*/check-runs*) echo '{"check_runs": []}' ;;
	*) echo '[]' ;;
esac
"""


class OwnPrTest(unittest.TestCase):
	def setUp(self):
		self.state = StateRepo()
		self.tmp = tempfile.TemporaryDirectory()
		gh = os.path.join(self.tmp.name, 'gh')
		with open(gh, 'w') as f:
			f.write(FAKE_GH)
		os.chmod(gh, 0o755)

	def tearDown(self):
		self.tmp.cleanup()
		self.state.cleanup()

	def run_bin(self, *args, head='WordPress/wporg-make', idle=timedelta(hours=3), author='me', by='Bot', body='This misses a check.', draft=False):
		pr = os.path.join(self.tmp.name, 'pr.json')
		with open(pr, 'w') as f:
			json.dump({'state': 'open', 'draft': draft, 'user': {'login': author}, 'created_at': '2026-12-01T00:00:00Z', 'updated_at': (datetime.now(timezone.utc) - idle).strftime('%Y-%m-%dT%H:%M:%SZ'),
				'mergeable': False, 'base': {'sha': 'b'}, 'head': {'sha': 'h', 'ref': 'fix/thing', 'repo': {'full_name': head}}}, f)
		return subprocess.run([os.path.join(BIN, args[0]), *args[1:]], capture_output=True, text=True,
			env={**os.environ, 'PATH': self.tmp.name + os.pathsep + os.environ['PATH'], 'FAKE_PR': pr, 'FAKE_BY': by, 'FAKE_BODY': body, 'WPORG_STATE_DIR': self.state.dir})

	def test_a_followed_pr_is_listed_for_feedback_but_never_for_a_rebase(self):
		"""Listing the conflict would have the shepherd force-push a branch its owner has checked out."""
		self.state.put('items/pr-wporg-make-7/claim.json', {'status': 'pr-open', 'repo': 'wporg-make', 'pr': URL}, '2026-12-01T00:00:00Z')
		item = json.loads(self.run_bin('shepherd-intake').stdout)
		self.assertEqual((item['reasons'], item['branch']), (['feedback'], 'fix/thing'))

	def test_the_owners_own_comments_are_not_feedback(self):
		"""Every reply and Props Bot command of theirs would otherwise cost a cloud run."""
		self.state.put('items/pr-wporg-make-7/claim.json', {'status': 'pr-open', 'repo': 'wporg-make', 'pr': URL}, '2026-12-01T00:00:00Z')
		self.assertEqual(self.run_bin('shepherd-intake', by='me').stdout, '')

	def test_the_pipelines_replies_are_not_feedback(self):
		"""Those posted before the repo was renamed would otherwise come back as new reviews."""
		self.state.put('items/pr-wporg-make-7/claim.json', {'status': 'pr-open', 'repo': 'wporg-make', 'pr': URL}, '2026-12-01T00:00:00Z')
		for name in ('wporg-pipeline', 'wporg-bug-pipeline'):
			self.assertEqual(self.run_bin('shepherd-intake', body=f'Fixed. <!-- {name} -->').stdout, '', name)

	def test_a_draft_is_left_alone(self):
		"""An owner who turns a PR back into a draft is reworking it."""
		self.state.put('items/pr-wporg-make-7/claim.json', {'status': 'pr-open', 'repo': 'wporg-make', 'pr': URL}, '2026-12-01T00:00:00Z')
		self.assertEqual(self.run_bin('shepherd-intake', draft=True).stdout, '')

	def test_a_pr_someone_is_working_on_is_left_alone(self):
		"""The shepherd would otherwise push while the owner answers the same review."""
		self.state.put('items/pr-wporg-make-7/claim.json', {'status': 'pr-open', 'repo': 'wporg-make', 'pr': URL}, '2026-12-01T00:00:00Z')
		self.assertEqual(self.run_bin('shepherd-intake', idle=timedelta(minutes=30)).stdout, '')

	def test_following_a_pr_the_pipeline_already_has_adds_no_second_claim(self):
		"""Two claims on one PR would have the shepherd handle its feedback twice."""
		self.state.put('items/gh-wporg-make-5/claim.json', {'status': 'pr-open', 'repo': 'wporg-make', 'pr': URL}, '2026-12-01T00:00:00Z')
		self.assertIn('already followed', self.run_bin('follow-pr', 'wporg-make', '7').stdout)
		self.assertFalse(os.path.exists(os.path.join(self.state.dir, 'items/pr-wporg-make-7')))

	def test_a_pr_outside_the_wordpress_organization_is_followed_there(self):
		"""The shepherd would otherwise never list it, and its reviews would go unanswered."""
		slug = 'GlotPress/gp-translation-helpers'
		self.assertEqual(self.run_bin('follow-pr', 'gp-translation-helpers', '7', head=slug).returncode, 0)
		item = json.loads(self.run_bin('shepherd-intake', head=slug).stdout)
		self.assertEqual((item['repo'], item['pr'], item['push_to']), ('gp-translation-helpers', f'https://github.com/{slug}/pull/7', slug))

	def test_only_your_own_pr_the_shepherd_can_push_to_is_followed(self):
		"""A mistyped number would have an unattended run push to a colleague's branch."""
		self.state.put('items/trac-1/route.json', {'repo': 'wporg-make'}, '2026-12-01T00:00:00Z')
		self.assertEqual(self.run_bin('follow-pr', 'wporg-make', '7', head='someone/wporg-make').returncode, 1)
		self.assertEqual(self.run_bin('follow-pr', 'wporg-make', '7', author='colleague').returncode, 1)
		self.assertEqual(self.run_bin('follow-pr', 'wporg-make', '7').returncode, 0)
		with open(os.path.join(self.state.dir, 'items/pr-wporg-make-7/claim.json')) as f:
			self.assertEqual(json.load(f)['pr'], URL)


class OwnBranchPushTest(unittest.TestCase):
	setUp, tearDown, commit = test_retro.PrePushTest.setUp, test_retro.PrePushTest.tearDown, test_retro.PrePushTest.commit

	def push(self, ref, sha, old, url='https://github.com/WordPress/wporg-make.git'):
		with open(os.path.join(self.home, '.wporg-pipeline-branches'), 'w') as f:
			f.write(''.join(f'WordPress/wporg-make refs/heads/{b}\n' for b in ('fix/thing', 'claude/mine', 'trunk')))
		return subprocess.run([self.hook, 'origin', url], input=f'refs/heads/x {sha} {ref} {old}\n',
			capture_output=True, text=True, cwd=self.repo, env={**os.environ, 'HOME': self.home}).returncode

	def test_only_the_listed_branch_and_never_forced(self):
		"""The guard is what keeps an unattended run off every branch but the PR's."""
		new = self.commit('a.php', 'x\n')
		self.assertEqual(self.push('refs/heads/fix/thing', new, self.base), 0)
		self.assertEqual(self.push('refs/heads/fix/other', new, self.base), 1)
		self.assertEqual(self.push('refs/heads/fix/thing', new, self.base, 'https://github.com/WordPress/wporg-learn'), 1)
		self.assertEqual(self.push('refs/heads/fix/thing', new, self.base, 'https://github.com/someone/wporg-make'), 1)
		self.assertEqual(self.push('refs/heads/fix/thing', new, self.base, 'http://proxy@127.0.0.1:80/git/WordPress/wporg-make'), 0)
		self.assertEqual(self.push('refs/heads/trunk', new, self.base), 1)
		git(self.repo, 'reset', '-q', '--hard', self.base)
		other = self.commit('b.php', 'y\n')
		self.assertEqual(self.push('refs/heads/fix/thing', other, new), 1)
		# An owner's PR on a claude/* branch is no exception; the pipeline's own unlisted ones may be rebased.
		self.assertEqual(self.push('refs/heads/claude/mine', other, new), 1)
		self.assertEqual(self.push('refs/heads/claude/trac-1', other, new), 0)


if __name__ == '__main__':
	unittest.main()
