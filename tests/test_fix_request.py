"""Tests for fix requests: bin/fix_request.py, and how bin/intake and bin/existing_pr.py treat them.

Run from the repo root: python3 -m unittest discover -s tests
Each test builds its own state branch in a temporary directory; `gh` is stubbed on PATH, so nothing reaches GitHub.
"""
import json
import os
import stat
import subprocess
import sys
import tempfile
import unittest

from test_retro import BIN, StateRepo

sys.path.insert(0, BIN)
import existing_pr  # noqa: E402

FAKE_GH = """#!/bin/sh
echo '[]'
"""
REQUEST = {'title': 'Build: Pin the GatherPress version CI uses', 'problem': 'composer install fails on a clean checkout.', 'fix': 'Bump the pin.'}


class FixRequestTest(unittest.TestCase):
	def setUp(self):
		self.state = StateRepo()
		self.home = tempfile.TemporaryDirectory()
		gh = os.path.join(self.home.name, 'gh')
		with open(gh, 'w') as f:
			f.write(FAKE_GH)
		os.chmod(gh, os.stat(gh).st_mode | stat.S_IXUSR)
		self.env = {**os.environ, 'HOME': self.home.name, 'WPORG_STATE_DIR': self.state.dir, 'PYTHONDONTWRITEBYTECODE': '1',
			'PATH': self.home.name + os.pathsep + os.environ['PATH'],
			'GIT_AUTHOR_NAME': 't', 'GIT_AUTHOR_EMAIL': 't@t', 'GIT_COMMITTER_NAME': 't', 'GIT_COMMITTER_EMAIL': 't@t'}

	def tearDown(self):
		self.state.cleanup()
		self.home.cleanup()

	def request(self, repo, slug, body=REQUEST):
		path = os.path.join(self.home.name, 'fix.json')
		with open(path, 'w') as f:
			f.write(body if isinstance(body, str) else json.dumps(body))
		return subprocess.run([os.path.join(BIN, 'fix_request.py'), repo, slug, path], capture_output=True, text=True, env=self.env)

	def listed(self, repo):
		out = subprocess.run([os.path.join(BIN, 'fix_request.py'), repo, '--list'], capture_output=True, text=True, env=self.env, check=True)
		return [json.loads(line)['key'] for line in out.stdout.splitlines()]

	def stored(self, key):
		subprocess.run(['git', '-C', self.state.dir, 'pull', '-q', '--rebase', 'origin', 'claude/state'], check=True, env=self.env)
		with open(os.path.join(self.state.dir, f'items/{key}/request.json')) as f:
			return json.load(f)

	def test_queues_a_request_with_who_asked(self):
		out = self.request('wordcamp.org', 'gatherpress-pin')
		self.assertEqual(out.returncode, 0, out.stderr)
		self.assertEqual(out.stdout.strip(), 'fix-wordcamp.org-gatherpress-pin')
		req = self.stored('fix-wordcamp.org-gatherpress-pin')
		self.assertEqual({k: req[k] for k in ('repo', 'from', 'title')}, {'repo': 'wordcamp.org', 'from': 'worker', 'title': REQUEST['title']})
		open(os.path.join(self.home.name, '.wporg-pipeline-retro'), 'w').close()
		self.assertEqual(self.request('wordpress.org', 'stale-lock').returncode, 0)
		self.assertEqual(self.stored('fix-wordpress.org-stale-lock')['from'], 'retro')

	def test_refuses_what_it_cannot_store_safely(self):
		for repo, slug, body in (('not-covered', 'x-y', REQUEST), ('wordcamp.org', 'Bad_Slug', REQUEST), ('wordcamp.org', 'a' * 51, REQUEST),
				('wordcamp.org', '-x', REQUEST), ('wordcamp.org', 'x', {**REQUEST, 'extra': 'y'}), ('wordcamp.org', 'x', {**REQUEST, 'fix': ' '}),
				('wordcamp.org', 'x', {'title': 'x', 'problem': 'y'}), ('wordcamp.org', 'x', {**REQUEST, 'title': 'x' * 100}),
				('wordcamp.org', 'x', 'not json'), ('wordcamp.org', 'x', '[1]')):
			out = self.request(repo, slug, body)
			self.assertEqual(out.returncode, 1, f'{repo} {slug} {body}')
			self.assertIn('fix_request:', out.stderr)

	def test_a_slug_is_used_once_and_a_repo_holds_two_open(self):
		self.assertEqual(self.request('wordcamp.org', 'one').returncode, 0)
		self.assertEqual(self.request('wordcamp.org', 'one').returncode, 1)
		self.assertEqual(self.request('wordcamp.org', 'two').returncode, 0)
		out = self.request('wordcamp.org', 'three')
		self.assertEqual(out.returncode, 1)
		self.assertIn('2 open requests', out.stderr)
		self.assertEqual(self.request('Learn', 'one').returncode, 0)
		self.assertEqual(self.listed('wordcamp.org'), ['fix-wordcamp.org-one', 'fix-wordcamp.org-two'])

	def test_the_retro_queues_three_a_day(self):
		open(os.path.join(self.home.name, '.wporg-pipeline-retro'), 'w').close()
		self.state.put('items/fix-Learn-old/request.json', {**REQUEST, 'repo': 'Learn', 'from': 'retro'}, '2026-01-01T00:00:00Z')
		for repo in ('wordcamp.org', 'Learn', 'wordpress.org'):
			self.assertEqual(self.request(repo, 'one').returncode, 0, repo)
		out = self.request('wporg-mu-plugins', 'one')
		self.assertEqual(out.returncode, 1)
		self.assertIn('Left for a person', out.stderr)
		os.remove(os.path.join(self.home.name, '.wporg-pipeline-retro'))
		self.assertEqual(self.request('wporg-mu-plugins', 'one').returncode, 0)
		self.assertEqual(self.request('wporg-two-factor', 'one', {**REQUEST, 'title': 'x' * 99}).returncode, 0)

	def test_a_request_ends_with_its_pr_or_a_decision_against_it(self):
		self.request('wordcamp.org', 'one')
		self.request('wordcamp.org', 'two')
		self.state.put('items/fix-wordcamp.org-one/claim.json', {'status': 'pr-open', 'repo': 'wordcamp.org'})
		self.state.put('items/fix-wordcamp.org-two/wordcamp.org.json', {'status': 'ready'})
		self.assertEqual(len(self.listed('wordcamp.org')), 2)
		self.state.put('items/fix-wordcamp.org-one/claim.json', {'status': 'done', 'outcome': 'merged'})
		self.state.put('items/fix-wordcamp.org-two/wordcamp.org.json', {'status': 'already-fixed'})
		self.assertEqual(self.listed('wordcamp.org'), [])
		self.assertEqual(self.request('wordcamp.org', 'three').returncode, 0)

	def intake(self, repo):
		out = subprocess.run([os.path.join(BIN, 'intake'), repo, '--dry-run'], capture_output=True, text=True, env=self.env)
		self.assertEqual(out.returncode, 0, out.stderr)
		return [json.loads(line) for line in out.stdout.splitlines()]

	def test_intake_lists_open_requests_to_their_repo_only(self):
		self.request('wordcamp.org', 'one')
		self.request('wordcamp.org', 'two')
		self.request('Learn', 'one')
		items = self.intake('wordcamp.org')
		self.assertEqual([i['key'] for i in items], ['fix-wordcamp.org-one', 'fix-wordcamp.org-two'])
		self.assertEqual({k: items[0][k] for k in ('source', 'problem', 'fix', 'from')},
			{'source': 'pipeline', 'problem': REQUEST['problem'], 'fix': REQUEST['fix'], 'from': 'worker'})
		self.state.put('items/fix-wordcamp.org-one/claim.json', {'status': 'pr-open', 'repo': 'wordcamp.org'})
		self.state.put('items/fix-wordcamp.org-two/wordcamp.org.json', {'status': 'not-ready', 'reason': 'does not reproduce'})
		self.assertEqual(self.intake('wordcamp.org'), [])

	def test_a_ready_request_comes_back_until_it_is_claimed(self):
		self.request('wordcamp.org', 'one')
		self.state.put('items/fix-wordcamp.org-one/wordcamp.org.json', {'status': 'ready'})
		self.assertEqual([i['key'] for i in self.intake('wordcamp.org')], ['fix-wordcamp.org-one'])

	def test_no_one_else_holds_a_request(self):
		self.assertIsNone(existing_pr.for_key('fix-wordcamp.org-gh-1'))
		self.assertIsNone(existing_pr.item_closed('fix-wordcamp.org-gh-1'))
