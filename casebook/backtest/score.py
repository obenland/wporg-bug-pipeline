#!/usr/bin/env python3
"""Score backtest predictions against the held-out outcomes. Prints a markdown report."""
import collections
import glob
import json
import pathlib

HERE = pathlib.Path(__file__).resolve().parent

key = json.load(open(HERE / 'holdout.json'))
inputs = {int(f.split('/')[-1][:-5]): json.load(open(f)) for f in glob.glob(str(HERE / 'inputs' / '*.json'))}
preds = {}
for f in sorted(glob.glob(str(HERE / 'predictions' / '*.jsonl'))):
	for line in open(f):
		if line.strip():
			p = json.loads(line)
			preds[int(p['id'])] = p

rows = []
for k, v in key.items():
	n = int(k[5:])
	p = preds.get(n)
	if not p:
		continue
	rows.append({
		'id': n, 'truth': v['truth'], 'pred': p['prediction'], 'lean': p['lean'], 'conf': float(p.get('confidence') or 0),
		'component': v['component'], 'recent': n >= 7000,
		'obenland': 'obenland' in [d.lower() for d in v.get('deciders') or []],
		'reason': p.get('reason', ''), 'principles': p.get('principles', []), 'title': inputs.get(n, {}).get('title', ''), 'bug': inputs.get(n, {}).get('type', '').startswith('defect'),
	})


def stats(rs):
	committed = [r for r in rs if r['pred'] in ('yes', 'no')]
	acc = sum(r['pred'] == r['truth'] for r in committed) / max(1, len(committed))
	lean = sum(r['lean'] == r['truth'] for r in rs) / max(1, len(rs))
	base = max(sum(r['truth'] == 'yes' for r in rs), sum(r['truth'] == 'no' for r in rs)) / max(1, len(rs))
	return len(rs), len(committed), acc, lean, base


def line(label, rs):
	n, c, acc, lean, base = stats(rs)
	return f'| {label} | {n} | {c} ({c / max(1, n):.0%}) | {acc:.0%} | {lean:.0%} | {base:.0%} |'


print(f'Predictions scored: {len(rows)} of {len(key)}\n')
print('| Slice | Tickets | Committed (yes/no) | Accuracy when committed | Accuracy of best guess, all | Majority-class baseline |')
print('| --- | --- | --- | --- | --- | --- |')
print(line('All', rows))
print(line('**Enhancements and feature requests**', [r for r in rows if not r['bug']]))
print(line('Wontfix bugs (all declined by selection)', [r for r in rows if r['bug']]))
rows_all = rows
rows = [r for r in rows if not r['bug']]
print('\nSlices below: enhancements and feature requests only.\n')
print('| Slice | Tickets | Committed (yes/no) | Accuracy when committed | Accuracy of best guess, all | Majority-class baseline |')
print('| --- | --- | --- | --- | --- | --- |')
print(line('Filed recently (#7000+)', [r for r in rows if r['recent']]))
print(line('Older tickets closed 2025–26', [r for r in rows if not r['recent']]))
print(line('obenland among deciders', [r for r in rows if r['obenland']]))
print(line('Others decided', [r for r in rows if not r['obenland']]))
print(line('Truth: accepted', [r for r in rows if r['truth'] == 'yes']))
print(line('Truth: declined', [r for r in rows if r['truth'] == 'no']))

print('\nConfusion (prediction × truth):')
cm = collections.Counter((r['pred'], r['truth']) for r in rows)
for p in ('yes', 'no', 'unsure'):
	print(f'- {p}: truth yes {cm[(p, "yes")]}, truth no {cm[(p, "no")]}')

print('\nCalibration of best guess:')
for lo, hi in ((0, .6), (.6, .75), (.75, .9), (.9, 1.01)):
	b = [r for r in rows if lo <= r['conf'] < hi]
	if b:
		print(f'- confidence {lo:.2f}–{min(hi, 1):.2f}: {len(b)} tickets, {sum(r["lean"] == r["truth"] for r in b) / len(b):.0%} right')

print('\nBy component (5+ tickets):')
for comp, n in collections.Counter(r['component'] for r in rows).most_common():
	if n >= 5:
		print(line(comp, [r for r in rows if r['component'] == comp]))

print('\nCommitted misses:')
for r in sorted(rows, key=lambda r: -r['conf']):
	if r['pred'] in ('yes', 'no') and r['pred'] != r['truth']:
		print(f'- trac-{r["id"]} ({r["component"]}) predicted {r["pred"]} at {r["conf"]:.2f}, was {r["truth"]}: {r["title"][:90]} — {r["reason"][:220]}')
