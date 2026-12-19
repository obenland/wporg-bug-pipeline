#!/usr/bin/env python3
"""Turn <repo>.issues.json and <repo>.comments.json (from fetch.sh) into one thread file per issue
in threads/, plus batch lists ids-GNN of 150 issues each, for method/GITHUB.md."""
import collections, glob, json, os

def cut(s, n):
	s = s or ''
	return s if len(s) <= n else s[:n * 2 // 3] + ' […] ' + s[-n // 3:]

os.makedirs('threads', exist_ok=True)
keys = []
for f in sorted(glob.glob('*.issues.json')):
	repo = f[:-len('.issues.json')]
	com = collections.defaultdict(list)
	for line in open(f'{repo}.comments.json'):
		c = json.loads(line)
		com[c['issue']].append(c)
	for line in open(f):
		i = json.loads(line)
		cs = sorted(com.get(i['number'], []), key=lambda c: c['created_at'])
		t = {
			'id': f'gh-{repo}-{i["number"]}', 'url': i['html_url'], 'repo': repo, 'title': i['title'],
			'labels': i['labels'], 'reporter': i['user'], 'created': i['created_at'][:10],
			'closed': (i['closed_at'] or '')[:10], 'state_reason': i['state_reason'], 'body': cut(i['body'], 2500),
			'comments': [{'who': c['user'], 'role': c['author_association'], 'date': c['created_at'][:10], 'text': cut(c['body'], 1200)} for c in cs],
		}
		if len(t['comments']) > 15:
			t['comments'] = t['comments'][:3] + [{'who': '…', 'text': f'{len(cs) - 15} comments omitted'}] + t['comments'][-12:]
		k = f'{repo}-{i["number"]}'
		json.dump(t, open(f'threads/{k}.json', 'w'), ensure_ascii=False)
		keys.append(k)
for b in range(0, len(keys), 150):
	open(f'ids-G{b // 150 + 1:02d}', 'w').write('\n'.join(keys[b:b + 150]) + '\n')
print(len(keys), 'threads')
