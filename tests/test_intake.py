"""Tests for which GitHub issues bin/intake finds.

Run from the repo root: python3 -m unittest discover -s tests
The state is a throwaway repository and `gh` is stubbed on PATH, so nothing reaches GitHub.
"""
import json
import os
import subprocess
import tempfile
import unittest

from test_retro import BIN, StateRepo

PULL = {'number': 1, 'pull_request': {}, 'created_at': '2026-11-02T00:00:00Z'}
ISSUE = {'number': 5, 'title': 't', 'state': 'open', 'assignees': [], 'labels': [], 'created_at': '2026-11-02T00:00:00Z', 'updated_at': '2026-11-02T00:00:00Z', 'html_url': 'u'}
FAKE_GH = """#!/bin/sh
case "$2" in
	*/issues?state=open*page=1) echo '%s' ;;
	*/issues?state=open*page=2) echo '%s' ;;
	*/issues/[45]) echo '{"state": "open"}' ;;
	*) echo '[]' ;;
esac
""" % (json.dumps([{**PULL, 'number': n} for n in range(100, 199)] + [ISSUE]), json.dumps([ISSUE, {**ISSUE, 'number': 4}]))


class IntakeTest(unittest.TestCase):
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

	def test_every_new_issue_is_listed_once(self):
		"""Nothing else picks up a new issue past the first hundred, and one updated between two page reads is on both."""
		self.state.put('baselines/wporg-make.json', {'since': '2026-11-01T00:00:00Z'})
		out = subprocess.run([os.path.join(BIN, 'intake'), 'wporg-make', '--dry-run'], capture_output=True, text=True,
			env={**os.environ, 'PATH': self.tmp.name + os.pathsep + os.environ['PATH'], 'WPORG_STATE_DIR': self.state.dir})
		self.assertEqual([json.loads(line)['key'] for line in out.stdout.splitlines()], ['gh-wporg-make-5', 'gh-wporg-make-4'], out.stderr)


if __name__ == '__main__':
	unittest.main()
