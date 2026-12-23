"""Tests for how bin/existing_pr.py reads a PR's outcome.

Run from the repo root: python3 -m unittest discover -s tests
GitHub's answers are stubbed, so nothing reaches it.
"""
import os
import sys
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'bin'))
import existing_pr

PR = 'https://github.com/WordPress/wordpress.org/pull/1'
CLOSED = {'state': 'closed', 'merged_at': None}


class PrStateTest(unittest.TestCase):
	def state(self, events, pr=PR):
		with mock.patch.object(existing_pr, 'gh', return_value=CLOSED), mock.patch.object(existing_pr, 'gh_list', return_value=events):
			return existing_pr.pr_state(pr)

	def test_a_pr_closed_by_its_svn_commit_landed(self):
		"""The digest listed every fix committed to meta.svn as closed without merging."""
		self.assertEqual(self.state([{'event': 'closed', 'commit_id': 'abc123'}]), 'merged')

	def test_a_pr_closed_by_hand_did_not_land(self):
		"""A rejected fix must not count as landed, even when an earlier close came from a commit."""
		events = [{'event': 'closed', 'commit_id': 'abc123'}, {'event': 'reopened'}, {'event': 'closed', 'commit_id': None}]
		self.assertEqual(self.state(events), 'closed')

	def test_elsewhere_only_a_merge_counts(self):
		"""Another PR's "Closes #1" commit closes this one without landing it."""
		self.assertEqual(self.state([{'event': 'closed', 'commit_id': 'abc123'}], 'https://github.com/WordPress/wporg-developer/pull/1'), 'closed')


class OwnerTest(unittest.TestCase):
	def test_a_repo_outside_the_wordpress_organization_is_read_there(self):
		"""Under WordPress/ its issues and PRs do not exist, so every closed or contested item would look free to take."""
		with mock.patch.object(existing_pr, 'gh', return_value={'state': 'closed', 'html_url': 'u'}) as gh:
			self.assertEqual(existing_pr.for_key('gh-gp-translation-helpers-216'), ('closed', 'u'))
			gh.assert_called_once_with('repos/GlotPress/gp-translation-helpers/issues/216')
			gh.return_value = {'state': 'open'}
			self.assertEqual(existing_pr.pr_state('https://github.com/GlotPress/gp-translation-helpers/pull/258'), 'open')


if __name__ == '__main__':
	unittest.main()
