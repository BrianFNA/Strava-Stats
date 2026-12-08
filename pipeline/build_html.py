"""Setzt die Seite zusammen (heutiger Stand: Daten inline). In Phase 1 wird das auf separate JSON-Dateien umgestellt."""
import json
s = open('template.html').read()
R = json.load(open('work/stats.json'))
for r in R: r.pop('bbox', None)
esc = lambda t: t.replace('</', '<\\/')
d = esc(json.dumps(R, ensure_ascii=False, separators=(',', ':')))
u = esc(open('work/ultra.json').read()); dl = esc(open('work/daily.json').read())
page = s.replace('__DATA__', d).replace('__ULTRA__', u).replace('__DAILY__', dl)
open('work/index.html', 'w').write(page)
# Standalone document for GitHub Pages (and for publishing as an artifact)
import os
out = os.environ.get('OUT', '../site/index.html')
os.makedirs(os.path.dirname(out), exist_ok=True)
open(out, 'w').write('<!doctype html><html lang="de"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover"><style>[hidden]{display:none!important}</style></head><body>' + page + '</body></html>')
print(out, 'written')
print('work/index.html geschrieben')
