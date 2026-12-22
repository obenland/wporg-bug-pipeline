#!/usr/bin/env python3
#
# fix_request.py <repo> <slug> <file> — queue a fix to a covered repository itself, for that repo's worker to make.
# fix_request.py <repo> --list — the repo's open requests, one JSON object per line, to check for one that covers it first.
#
# A request is a defect in the repository, not in the pipeline, that got in a run's way: a broken setup
# script, a lint config that misfires, a stale pin, a flaky test. <file> holds JSON with exactly "title",
# "problem" (what fails and how to reproduce it), and "fix" (the change, in a sentence or two). It is stored at
# items/fix-<repo>-<slug>/request.json on the public claude/state branch, and intake lists it to the repo's worker
# as an item, which triages, fixes, verifies, and opens the PR like any other.
# A request stays open until a worker decides against it or its PR closes. A repo holds at most MAX_OPEN open
# requests, so no run can bury a repo in PRs, and the retro queues at most RETRO_DAILY in a day; a slug is used once.
# Prints the key; exits 1 on a refusal.
#
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timedelta, timezone

BIN = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(BIN)
STATE_DIR = os.environ.get('WPORG_STATE_DIR', os.path.expanduser('~/.wporg-state'))
# preflight retro leaves this marker; it records who asked.
RETRO_MARKER = os.path.expanduser('~/.wporg-pipeline-retro')
MAX_OPEN = 2
RETRO_DAILY = 3
SLUG = re.compile(r'^[a-z0-9]+(-[a-z0-9]+)*$')
FIELDS = {'title', 'problem', 'fix'}
# Worker decisions that end a request; a ready one is still waiting for its fix.
ENDED = {'skip', 'not-ready', 'wrong-repo', 'already-fixed', 'obsolete', 'needs-decision'}


def read(path):
	try:
		with open(os.path.join(STATE_DIR, path)) as f:
			return json.load(f)
	except (FileNotFoundError, json.JSONDecodeError):
		return None


def is_open(key, repo):
	claim = read(f'items/{key}/claim.json') or {}
	decision = read(f'items/{key}/{repo}.json') or {}
	answer = read(f'items/{key}/answer.json')
	answered = answer and decision and answer['updated'] > decision['updated']
	return claim.get('status') != 'done' and (decision.get('status') not in ENDED or answered)


def open_requests(repo):
	"""(key, request) for each of the repo's open requests, oldest first."""
	items = os.path.join(STATE_DIR, 'items')
	found = []
	for key in os.listdir(items) if os.path.isdir(items) else []:
		if not key.startswith(f'fix-{repo}-'):
			continue
		req = read(f'items/{key}/request.json')
		if req and req.get('repo') == repo and is_open(key, repo):
			found.append((key, req))
	return sorted(found, key=lambda kr: (kr[1].get('updated', ''), kr[0]))


def retro_requests_since(since):
	"""How many requests the retro queued after since, in any repo."""
	items = os.path.join(STATE_DIR, 'items')
	n = 0
	for key in os.listdir(items) if os.path.isdir(items) else []:
		req = read(f'items/{key}/request.json') if key.startswith('fix-') else None
		n += bool(req and req.get('from') == 'retro' and req.get('updated', '') > since)
	return n


def refuse(message):
	print(f'fix_request: {message}', file=sys.stderr)
	sys.exit(1)


def main():
	args = sys.argv[1:]
	if len(args) not in (2, 3) or (len(args) == 2 and args[1] != '--list'):
		sys.exit('Usage: fix_request.py <repo> <slug> <file> | fix_request.py <repo> --list')
	repo = args[0]
	with open(os.path.join(ROOT, 'repos.json')) as f:
		if repo not in json.load(f)['repos']:
			refuse(f'{repo} is not in repos.json')
	subprocess.run([os.path.join(BIN, 'state'), 'ls', 'items'], capture_output=True, check=True)
	pending = open_requests(repo)
	if len(args) == 2:
		for key, req in pending:
			print(json.dumps({'key': key, **{k: req.get(k) for k in ('title', 'problem', 'fix', 'from', 'updated')}}))
		return

	slug, file = args[1], args[2]
	if not SLUG.match(slug) or len(slug) > 50:
		refuse('the slug is lowercase words joined by hyphens, at most 50 characters')
	key = f'fix-{repo}-{slug}'
	if read(f'items/{key}/request.json'):
		refuse(f'{key} exists already; pick another slug, or leave it if it is the same fix')
	if len(pending) >= MAX_OPEN:
		refuse(f'{repo} has {len(pending)} open requests ({", ".join(k for k, _ in pending)}); queue more once one is done')
	try:
		with open(file) as f:
			req = json.load(f)
	except (OSError, json.JSONDecodeError) as e:
		refuse(f'cannot read {file}: {e}')
	if not isinstance(req, dict) or set(req) != FIELDS or not all(isinstance(v, str) and v.strip() for v in req.values()):
		refuse(f'{file} holds exactly "title", "problem", and "fix", each a non-empty string')
	if len(req['title']) >= 100:
		refuse('the title is under 100 characters')
	retro = os.path.exists(RETRO_MARKER)
	if retro and retro_requests_since((datetime.now(timezone.utc) - timedelta(days=1)).strftime('%Y-%m-%dT%H:%M:%SZ')) >= RETRO_DAILY:
		refuse(f'the retro queued {RETRO_DAILY} requests in the last day; list the rest under "Left for a person"')
	req = {**req, 'repo': repo, 'from': 'retro' if retro else 'worker'}
	subprocess.run([os.path.join(BIN, 'state'), 'put', f'items/{key}/request.json', json.dumps(req)], check=True, stdout=subprocess.DEVNULL)
	print(key)


if __name__ == '__main__':
	main()
