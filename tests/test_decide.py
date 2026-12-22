"""Tests for how an answer given with bin/decide reaches the next worker run.

Run from the repo root: python3 -m unittest discover -s tests
The state is a throwaway repository and `gh` is stubbed on PATH, so nothing reaches GitHub.
"""
import json
import os
import subprocess
import tempfile
import unittest

from test_retro import BIN, StateRepo

ISSUE = {'title': 't', 'state': 'open', 'assignees': [], 'labels': []}
ISSUES = [
	{**ISSUE, 'number': 6, 'created_at': '2026-11-03T00:00:00Z', 'updated_at': '2026-11-03T00:00:00Z', 'html_url': 'https://github.com/WordPress/wporg-make/issues/6'},
	{**ISSUE, 'number': 5, 'created_at': '2026-11-02T00:00:00Z', 'updated_at': '2026-11-02T00:00:00Z', 'html_url': 'https://github.com/WordPress/wporg-make/issues/5'},
]
FAKE_GH = """#!/bin/sh
case "$2" in
	*/issues?state=open*) echo '%s' ;;
	*/issues/404) echo '{"state": "closed", "html_url": "x"}' ;;
	*/issues/[0-9]) echo '{"state": "open"}' ;;
	*) echo '[]' ;;
esac
""" % json.dumps(ISSUES)
PATH = 'items/gh-wporg-make-5/wporg-make.json'


class DecideTest(unittest.TestCase):
	def setUp(self):
		self.state = StateRepo()
		self.tmp = tempfile.TemporaryDirectory()
		gh = os.path.join(self.tmp.name, 'gh')
		with open(gh, 'w') as f:
			f.write(FAKE_GH)
		os.chmod(gh, 0o755)
		self.state.put('baselines/wporg-make.json', {'since': '2026-11-01T00:00:00Z'})
		self.state.put(PATH, {'status': 'needs-decision', 'question': 'A or B?', 'recommendation': 'A, as before.'}, '2026-11-10T00:00:00Z')

	def tearDown(self):
		self.tmp.cleanup()
		self.state.cleanup()

	def run_bin(self, *args):
		return subprocess.run([os.path.join(BIN, args[0]), *args[1:]], capture_output=True, text=True,
			env={**os.environ, 'PATH': self.tmp.name + os.pathsep + os.environ['PATH'], 'WPORG_STATE_DIR': self.state.dir})

	def listed(self):
		return [json.loads(line) for line in self.run_bin('intake', 'wporg-make').stdout.splitlines()]

	def test_an_answered_item_comes_back_first_with_the_answer(self):
		"""An answer that never reaches a worker leaves the item waiting for good."""
		self.assertIn('Recommended: A, as before.', self.run_bin('digest', 'wporg-make', '--decisions').stdout)
		self.assertEqual([i['number'] for i in self.listed()], [6])
		self.assertEqual(self.run_bin('decide', 'https://github.com/WordPress/wporg-make/issues/5', 'B, with a filter').returncode, 0)
		items = self.listed()
		self.assertEqual([(i['number'], i.get('answer')) for i in items], [(5, 'B, with a filter'), (6, None)])
		self.assertEqual(self.run_bin('digest', 'wporg-make', '--decisions').stdout.strip(), 'No open questions.')

	def test_the_answer_outlives_the_run_that_triages_the_item(self):
		"""Most ready items wait for a later run, which would build the wrong option without the answer."""
		self.run_bin('decide', 'https://github.com/WordPress/wporg-make/issues/5', 'B, with a filter')
		self.run_bin('state', 'put', PATH, '{"status": "ready", "reason": "r"}')
		self.assertEqual({i['number']: i.get('answer') for i in self.listed()}, {5: 'B, with a filter', 6: None})

	def test_a_changed_mind_replaces_the_answer_until_the_fix_starts(self):
		"""Ready items can wait several runs for a slot, and would then be built the way the owner no longer wants."""
		self.run_bin('decide', 'gh-wporg-make-5', 'B')
		self.run_bin('state', 'put', PATH, '{"status": "ready", "reason": "B"}')
		self.assertEqual(self.run_bin('decide', 'gh-wporg-make-5', 'A instead').returncode, 0)
		self.assertEqual([(i['number'], i.get('answer')) for i in self.listed()], [(5, 'A instead'), (6, None)])
		self.assertEqual(self.run_bin('state', 'get', PATH).stdout, '')
		self.state.put('items/gh-wporg-make-5/claim.json', {'status': 'pr-open', 'repo': 'wporg-make'}, '2026-11-11T00:00:00Z')
		self.assertEqual(self.run_bin('decide', 'gh-wporg-make-5', 'C').returncode, 1)

	def test_a_fix_request_can_be_answered(self):
		"""Its question is listed too, and an ended request is otherwise never offered again."""
		self.state.put('items/fix-wporg-make-slow/request.json', {'repo': 'wporg-make', 'title': 't', 'problem': 'p', 'fix': 'f'}, '2026-11-10T00:00:00Z')
		self.state.put('items/fix-wporg-make-slow/wporg-make.json', {'status': 'needs-decision', 'question': 'D?'}, '2026-11-10T00:00:00Z')
		self.assertEqual(self.run_bin('decide', 'fix-wporg-make-slow', 'yes').returncode, 0)
		self.assertIn(('fix-wporg-make-slow', 'yes'), [(i['key'], i.get('answer')) for i in self.listed()])

	def test_an_answer_reopens_an_item_whose_fix_failed(self):
		"""A failed claim holds an item until it changes, and an answer changes nothing on GitHub."""
		self.state.put('items/gh-wporg-make-5/claim.json', {'status': 'failed', 'repo': 'wporg-make'}, '2026-11-11T00:00:00Z')
		self.run_bin('decide', 'https://github.com/WordPress/wporg-make/issues/5', 'B')
		self.assertIn(5, [i['number'] for i in self.listed()])

	def test_a_closed_issue_asks_nothing(self):
		"""An answer on a closed issue is work nobody picks up."""
		self.state.put('items/gh-wporg-make-404/wporg-make.json', {'status': 'needs-decision', 'question': 'C?'}, '2026-11-10T00:00:00Z')
		self.assertNotIn('C?', self.run_bin('digest', 'wporg-make', '--decisions').stdout)
		self.assertEqual(self.run_bin('decide', 'gh-wporg-make-404', 'yes').returncode, 1)

	def test_an_item_without_an_open_question_takes_no_answer(self):
		"""A mistyped URL must not look like a recorded answer."""
		self.assertEqual(self.run_bin('decide', 'https://github.com/WordPress/wporg-make/issues/6', 'yes').returncode, 1)


if __name__ == '__main__':
	unittest.main()
