#!/usr/bin/env python3
"""Add commit data from commits/C*.jsonl to casebook records: `commits` and `built`.

usage: enrich.py <casebook.jsonl> <commits dir>
"""
import glob
import json
import os
import sys

path, cdir = sys.argv[1:3]
extra = {}
for f in glob.glob(os.path.join(cdir, 'C*.jsonl')):
	for line in open(f):
		if line.strip():
			c = json.loads(line)
			if not c.get('error'):
				extra[c['id']] = c

cases = [json.loads(l) for l in open(path) if l.strip()]
n = 0
for c in cases:
	e = extra.get(c['id'])
	if e and e.get('commits'):
		c['commits'] = [{'rev': x.get('rev'), 'date': x.get('date'), 'message': x.get('message')} for x in e['commits']]
		c['built'] = e.get('built')
		n += 1
	elif isinstance(c.get('commits'), list) and c['commits'] and not isinstance(c['commits'][0], dict):
		c['commits'] = [{'rev': r} for r in c['commits']]
with open(path, 'w') as f:
	for c in cases:
		f.write(json.dumps(c, ensure_ascii=False) + '\n')
print(f'enriched {n} of {len(cases)} records with commits')
