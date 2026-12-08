"""Keeps the repo tidy after a build:
 - every activity file ends up in activities/ as 'YYYY-MM-DD <name>.<ext>' (name as shown on the page)
 - duplicates that were dropped get the kept activity's name plus ' (Original)'
 - recordings whose name starts with 'Fehler' are deleted
Zip archives are left alone. Uses git mv / git rm so the history follows the files."""
import os, re, json, subprocess

ROOT = os.path.abspath('..')
DEST = os.path.join(ROOT, 'activities')
meta = json.load(open('work/files.json'))
stats = {r['id']: r for r in json.load(open('work/stats.json'))}

def git(*args):
    subprocess.run(['git', '-C', ROOT, *args], check=True)

def safe(name):
    return re.sub(r'[\\/:*?"<>|\x00-\x1f]', '-', name).strip().rstrip('.') or 'Aktivitaet'

os.makedirs(DEST, exist_ok=True)
taken = {os.path.abspath(m['path']) for m in meta if m['status'] != 'error'}
moves = 0; removed = 0
for m in sorted(meta, key=lambda m: (m['status'] != 'ok', m['path'])):
    src = m['path']
    if not os.path.exists(src):
        continue
    if m['status'] == 'error':
        git('rm', '-q', '--', os.path.relpath(src, ROOT)); removed += 1
        continue
    r = stats[m['id'] if m['status'] == 'ok' else m['kept']]
    base = f"{r['date']} {safe(r['name'])}" + (' (Original)' if m['status'] == 'duplicate' else '')
    ext = os.path.splitext(src)[1].lower()
    target = os.path.join(DEST, base + ext); n = 2
    while os.path.abspath(target) != os.path.abspath(src) and (os.path.exists(target) or os.path.abspath(target) in taken):
        target = os.path.join(DEST, f'{base} ({n}){ext}'); n += 1
    if os.path.abspath(target) == os.path.abspath(src):
        continue
    taken.discard(os.path.abspath(src)); taken.add(os.path.abspath(target))
    git('mv', '--', os.path.relpath(src, ROOT), os.path.relpath(target, ROOT)); moves += 1
print(f'tidy: {moves} renamed/moved, {removed} error recordings removed')
