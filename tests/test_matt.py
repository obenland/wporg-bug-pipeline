"""Tests that the intakes hand on every open item Matt took part in, instead of skipping it unread.

Run from the repo root: python3 -m unittest discover -s tests
The state is a throwaway repository, and Trac and `gh` are stubbed, so nothing reaches either.
"""
import json
import os
import shutil
import subprocess
import tempfile
import unittest

from test_retro import BIN, StateRepo

ROOT = os.path.dirname(BIN)
# Ticket: component, type, keywords, status, reporter, commenters. 107 cannot be read, and 109 not with all its comments.
TICKETS = {
	101: ('Codex', 'enhancement', '', 'new', 'matt', []),
	102: ('Codex', 'enhancement', '', 'new', 'x', ['y']),
	103: ('General', 'feature request', '', 'new', 'x', ['matt']),
	104: ('General', 'feature request', '', 'new', 'x', []),
	105: ('General', 'enhancement', 'has-patch', 'new', 'matt', []),
	106: ('General', 'enhancement', 'has-patch', 'new', 'x', []),
	107: ('Codex', 'enhancement', '', 'new', 'x', []),
	108: ('General', 'enhancement', '', 'closed', 'matt', []),
	109: ('General', 'enhancement', 'has-patch', 'new', 'x', ['matt']),
}
FAKE_TRAC = f"""#!/usr/bin/env python3
import json, sys
TICKETS = {TICKETS!r}
tool, args = sys.argv[1], json.loads(sys.argv[2])
if tool == 'getTicket':
	if args['id'] == 107 or (args['id'] == 109 and args['commentLimit'] > 50):
		sys.exit('unreadable')
	c = TICKETS[args['id']]
	print(json.dumps({{'metadata': {{'ticket': {{'keywords': c[2], 'status': c[3], 'reporter': c[4], 'owner': ''}}, 'comments': [{{'author': a, 'comment': ''}} for a in c[5]]}}}}))
else:
	print(json.dumps({{'results': [{{'id': n, 'title': 't', 'metadata': {{'component': c[0], 'type': c[1]}}}} for n, c in TICKETS.items() if f'type={{c[1]}}&' in args.get('query', '')]}}))
"""
# Issue: labels, reporter, commenters, whether an open PR links to it. The comments of 5 and 7 cannot be read.
ISSUES = {
	1: (['Office Hours'], 'm', [], False),
	2: (['Office Hours'], 'x', ['m'], False),
	3: (['Office Hours'], 'x', ['y'], False),
	4: ([], 'x', ['m'], True),
	5: (['Office Hours'], 'x', [], False),
	6: ([], 'x', [], True),
	7: ([], 'x', ['m'], True),
}
FAKE_GH = f"""#!/usr/bin/env python3
import json, re, sys
ISSUES = {ISSUES!r}
path = sys.argv[2]
def issue(n):
	return {{'number': n, 'title': 't', 'state': 'open', 'html_url': 'u', 'assignees': [], 'user': {{'login': ISSUES[n][1]}}, 'labels': [{{'name': l}} for l in ISSUES[n][0]], 'created_at': '2026-01-01T00:00:00Z', 'updated_at': '2026-01-01T00:00:00Z'}}
m = re.search(r'/issues/(\\d+)(/\\w+)?', path)
if 'search/' in path:
	print('{{"items": []}}')
elif not m:
	print(json.dumps([issue(n) for n in ISSUES] if '/issues?' in path else []))
elif not m[2]:
	print(json.dumps(issue(int(m[1]))))
elif m[2] == '/comments':
	if m[1] in ('5', '7'):
		sys.exit('unreadable')
	print(json.dumps([{{'user': {{'login': a}}}} for a in ISSUES[int(m[1])][2]]))
else:
	print(json.dumps([{{'event': 'cross-referenced', 'source': {{'issue': {{'pull_request': {{'url': 'pr'}}, 'state': 'open', 'html_url': 'pr'}}}}}}] if ISSUES[int(m[1])][3] else []))
"""


class MattTest(unittest.TestCase):
	def setUp(self):
		self.state = StateRepo()
		self.tmp = tempfile.TemporaryDirectory()
		self.bin = shutil.copytree(BIN, os.path.join(self.tmp.name, 'bin'))
		for name in ('repos.json', 'routing.json'):
			shutil.copy(os.path.join(ROOT, name), self.tmp.name)
		for path, code in ((os.path.join(self.bin, 'trac'), FAKE_TRAC), (os.path.join(self.tmp.name, 'gh'), FAKE_GH)):
			with open(path, 'w') as f:
				f.write(code)
			os.chmod(path, 0o755)

	def tearDown(self):
		self.tmp.cleanup()
		self.state.cleanup()

	def run_bin(self, *args):
		return subprocess.run([os.path.join(self.bin, args[0]), *args[1:]], capture_output=True, text=True,
			env={**os.environ, 'PATH': self.tmp.name + os.pathsep + os.environ['PATH'], 'WPORG_STATE_DIR': self.state.dir})

	def test_the_router_gets_his_tickets_whatever_would_skip_them(self):
		"""A ticket skipped here never becomes an open question, and one unreadable ticket must not stop the run."""
		self.state.put('baselines/router.json', {'ticket': 100})
		out = self.run_bin('router-intake')
		self.assertEqual(out.returncode, 0, out.stderr)
		self.assertEqual(sorted(json.loads(line)['ticket'] for line in out.stdout.splitlines()), [101, 103, 105])
		reasons = {n: json.loads(self.run_bin('state', 'get', f'items/trac-{n}/route.json').stdout or '{}').get('reason') for n in TICKETS}
		self.assertEqual({n: r for n, r in reasons.items() if r}, {102: 'out of scope', 106: 'has a patch', 108: 'closed'})

	def test_a_worker_gets_his_issues_whatever_would_skip_them(self):
		"""A skipped issue is not looked at again until it changes; an unreadable one must not pass for an empty queue."""
		self.state.put('baselines/Learn.json', {'since': '2026-06-01T00:00:00Z'})
		out = self.run_bin('intake', 'Learn')
		self.assertEqual(out.returncode, 3, out.stderr)
		self.assertEqual(sorted(json.loads(line)['number'] for line in out.stdout.splitlines()), [1, 2, 4])
		reasons = {n: json.loads(self.run_bin('state', 'get', f'items/gh-Learn-{n}/Learn.json').stdout or '{}').get('reason') for n in ISSUES}
		self.assertEqual({n: r for n, r in reasons.items() if r}, {3: 'out of scope', 6: 'has an open PR'})

	def test_his_approved_issue_comes_back_to_be_fixed(self):
		"""Once triaged ready it waits for a fix slot, and its skipped label would otherwise drop the owner's yes."""
		self.state.put('baselines/Learn.json', {'since': '2026-06-01T00:00:00Z'})
		self.state.put('items/gh-Learn-1/Learn.json', {'status': 'ready', 'reason': 'r'}, '2026-11-10T00:00:00Z')
		self.assertIn(1, [json.loads(line)['number'] for line in self.run_bin('intake', 'Learn').stdout.splitlines()])

	def test_a_skipped_label_does_not_undo_a_ready_decision(self):
		"""Someone else's issue gets no exception for its label, but recording a skip would lose the owner's yes for good."""
		self.state.put('baselines/Learn.json', {'since': '2026-06-01T00:00:00Z'})
		self.state.put('items/gh-Learn-3/Learn.json', {'status': 'ready', 'reason': 'r'}, '2026-11-10T00:00:00Z')
		self.assertNotIn(3, [json.loads(line)['number'] for line in self.run_bin('intake', 'Learn').stdout.splitlines()])
		self.assertEqual(json.loads(self.run_bin('state', 'get', 'items/gh-Learn-3/Learn.json').stdout)['status'], 'ready')


if __name__ == '__main__':
	unittest.main()
