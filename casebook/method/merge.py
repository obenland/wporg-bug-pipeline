#!/usr/bin/env python3
"""Merge raw batch files into one casebook, validate, and report coverage.

usage: merge.py <raw dir> <ids dir> <out.jsonl>
"""
import collections
import glob
import json
import os
import sys

raw_dir, ids_dir, out = sys.argv[1:4]
OUTCOMES = {'accepted', 'accepted-modified', 'declined', 'superseded', 'not-actionable'}

cases, bad, dropped = {}, [], []
for path in sorted(glob.glob(os.path.join(raw_dir, '*.jsonl'))):
	for n, line in enumerate(open(path), 1):
		line = line.strip()
		if not line:
			continue
		try:
			c = json.loads(line)
		except json.JSONDecodeError as e:
			bad.append(f'{os.path.basename(path)}:{n} {e}')
			continue
		if c.get('error'):
			bad.append(f'{c.get("id")} error: {c["error"]}')
			continue
		if c.get('outcome') not in OUTCOMES:
			bad.append(f'{c.get("id")} outcome={c.get("outcome")!r}')
		for r in c.get('reasons') or []:
			if len((r.get('quote') or '').split()) > 25:
				r['quote'] = ' '.join(r['quote'].split()[:25]) + ' …'
		name = os.path.basename(path)
		if name.startswith('D'):
			# Fixed-bug batches: keep only fixed tickets, never replace a fuller record.
			if (c.get('resolution') or '').lower() != 'fixed' or c['id'] in cases:
				dropped.append(c['id'])
				continue
		cases[c['id']] = c

listed = set()
for path in glob.glob(os.path.join(ids_dir, '*.txt')):
	if os.path.basename(path).startswith('D'):
		continue  # fixed-bug lists were paged inconsistently; coverage is checked separately
	listed |= {f'trac-{l.strip().lstrip("#")}' for l in open(path) if l.strip()}
trac = {k for k in cases if k.startswith('trac-')}

with open(out, 'w') as f:
	for k in sorted(cases, key=lambda k: (k.split('-')[0], int(k.split('-')[1]) if k.startswith('trac-') else 0, k)):
		f.write(json.dumps(cases[k], ensure_ascii=False) + '\n')

print(f'cases: {len(cases)} (trac {len(trac)}, posts {len(cases) - len(trac)})')
print(f'listed trac ids: {len(listed)}, missing: {len(listed - trac)}, extra: {len(trac - listed)}')
if listed - trac:
	print('missing sample:', sorted(listed - trac, key=lambda k: int(k[5:]))[:20])
print('dropped from fixed-bug batches:', len(dropped))
print('problems:', len(bad))
for b in bad[:20]:
	print('  ', b)
print('outcomes:', dict(collections.Counter(c.get('outcome') for c in cases.values())))
print('signal:', dict(collections.Counter(c.get('signal') for c in cases.values())))
tags = collections.Counter(t for c in cases.values() for t in c.get('principles') or [])
print('tags:', tags.most_common(40))
