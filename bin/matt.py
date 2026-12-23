#
# matt.py — whether Matt took part in an item. Those go to a person, so the intakes never skip one
# before a model run has put its question to the owner. intake and router-intake import it.
#
import json
import os
import subprocess
import sys

import existing_pr

BIN = os.path.dirname(os.path.abspath(__file__))


def took_part(key):
	"""Whether Matt reported, owns, or commented on ticket or issue <key>; None when it cannot be read."""
	if key.startswith('trac-'):
		out = subprocess.run([os.path.join(BIN, 'trac'), 'getTicket', json.dumps({'id': int(key[5:]), 'commentLimit': 500})], capture_output=True, text=True)
		if out.returncode != 0:
			print(f'matt: {key}: {out.stderr.strip()}', file=sys.stderr)
			return None
		meta = json.loads(out.stdout)['metadata']
		return 'matt' in {meta['ticket'].get('reporter'), meta['ticket'].get('owner'), *(c.get('author') for c in meta['comments'])}
	repo, n = key[3:].rsplit('-', 1)
	path = f'repos/{existing_pr.slug(repo)}/issues/{n}'
	issue, comments = existing_pr.gh(path), existing_pr.gh_list(f'{path}/comments')
	if issue is None or comments is None:
		return None
	return 'm' in {p['login'] for p in [issue['user'], *issue['assignees'], *(c['user'] for c in comments)]}
