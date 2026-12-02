"""Tests for bin/open-pr's body checks.

Run from the repo root: python3 -m unittest discover -s tests
`gh` is stubbed on PATH, so nothing reaches GitHub.
"""
import os
import stat
import subprocess
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OPEN_PR = os.path.join(ROOT, 'bin', 'open-pr')

FAKE_GH = """#!/bin/sh
case "$*" in
	*"-X POST"*) echo https://github.com/example/repo/pull/1 ;;
esac
"""

BASE = 'Fixes #1\n\nWhat was broken.\n\n## Testing\n- `npm test`: pass.\n'


class OpenPrBodyTest(unittest.TestCase):
	def setUp(self):
		self.tmp = tempfile.TemporaryDirectory()
		gh = os.path.join(self.tmp.name, 'gh')
		with open(gh, 'w') as f:
			f.write(FAKE_GH)
		os.chmod(gh, os.stat(gh).st_mode | stat.S_IXUSR)

	def tearDown(self):
		self.tmp.cleanup()

	def run_open_pr(self, body):
		path = os.path.join(self.tmp.name, 'body.md')
		with open(path, 'w') as f:
			f.write(body)
		env = dict(os.environ, PATH=self.tmp.name + os.pathsep + os.environ['PATH'])
		return subprocess.run(
			[OPEN_PR, 'wporg-two-factor', 'claude/test-body', 'Title', path],
			env=env, capture_output=True, text=True,
		)

	def test_refuses_body_without_screenshot_decision(self):
		result = self.run_open_pr(BASE)
		self.assertEqual(1, result.returncode)
		self.assertIn('Screenshots', result.stderr)

	def test_refuses_screenshots_heading_without_images(self):
		result = self.run_open_pr(BASE + '\n## Screenshots\n| Before | After |\n| --- | --- |\n')
		self.assertEqual(1, result.returncode)

	def test_refuses_empty_screenshots_line(self):
		self.assertEqual(1, self.run_open_pr(BASE + '- Screenshots: \n').returncode)

	def test_accepts_screenshots_table(self):
		body = BASE + '\n## Screenshots\n| Before | After |\n| --- | --- |\n| ![Before](https://x/a.png) | ![After](https://x/b.png) |\n'
		result = self.run_open_pr(body)
		self.assertEqual(0, result.returncode, result.stderr)
		self.assertIn('/pull/1', result.stdout)

	def test_accepts_reason_for_no_screenshots(self):
		result = self.run_open_pr(BASE + '- Screenshots: none, because nothing visible changed.\n')
		self.assertEqual(0, result.returncode, result.stderr)


if __name__ == '__main__':
	unittest.main()
