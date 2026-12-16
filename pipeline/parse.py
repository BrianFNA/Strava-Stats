import os, sys, glob, pickle, re, hashlib
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
import fitdecode

UP = sys.argv[1]
NS = {'g': 'http://www.topografix.com/GPX/1/1'}
acts = []

def parse_gpx(p):
    root = ET.parse(p).getroot()
    trk = root.find('g:trk', NS)
    name = (trk.findtext('g:name', default='', namespaces=NS) or '').strip()
    typ = trk.findtext('g:type', default='', namespaces=NS)
    pts = []
    for tp in trk.iter('{http://www.topografix.com/GPX/1/1}trkpt'):
        t = tp.findtext('g:time', namespaces=NS)
        e = tp.findtext('g:ele', namespaces=NS)
        if t is None:
            continue
        ts = datetime.fromisoformat(t.replace('Z', '+00:00')).timestamp()
        hr = next((x.text for x in tp.iter() if x.tag.endswith('}hr') and x.text), None)
        pts.append((ts, float(tp.get('lat')), float(tp.get('lon')), float(e) if e else None, float(hr) if hr else None))
    return name, typ, pts, root.get('creator', '')

def _hav(a, b):
    import math
    la1, lo1, la2, lo2 = map(math.radians, (a[1], a[2], b[1], b[2]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * 6371008.8 * math.asin(math.sqrt(h))

def fill_missing_gps(pts, speed_only, watch_dist, watch_gps_part=None):
    """Watches often get their first GPS fix late (or lose it at the end) while still measuring speed.
    If the watch's own distance is longer than the GPS track, the missing start/end is rebuilt
    as a straight line at even pace, continuing the first/last direction of travel."""
    import math
    if not pts or not watch_dist:
        return pts, False
    gps_dist = sum(_hav(pts[i - 1], pts[i]) for i in range(1, len(pts)))
    if watch_dist - gps_dist < 30:
        return pts, False
    head = sorted([s_ for s_ in speed_only if s_[0] < pts[0][0]], key=lambda s_: -s_[0])
    tail = sorted([s_ for s_ in speed_only if s_[0] > pts[-1][0]], key=lambda s_: s_[0])
    secs = (pts[0][0] - head[-1][0] if head else 0) + (tail[-1][0] - pts[-1][0] if tail else 0)
    if secs <= 0:
        return pts, False
    # Usually the whole difference to the watch is the missing start. If that would mean an implausible
    # pace, part of the difference was lost mid-run (stuck GPS): then fill only what the watch itself
    # counted outside its GPS part (watch total minus its own speed sum while it had GPS).
    v_fill = (watch_dist - gps_dist) / secs
    if v_fill > 7 and watch_gps_part:
        v_fill = (watch_dist - watch_gps_part) / secs
    if v_fill > 7 or v_fill * secs < 30:
        return pts, False
    def extend(anchor, away_from, samples):
        # samples: [(ts, speed m/s, hr)] ordered by distance from the anchor (nearest first)
        dy = (anchor[1] - away_from[1]) * 111320.0
        dx = (anchor[2] - away_from[2]) * 111320.0 * math.cos(math.radians(anchor[1]))
        n = math.hypot(dx, dy)
        if n < 1:
            return []
        ux, uy = dx / n, dy / n
        out = []; d = 0.0; prev_t = anchor[0]
        for ts, v, hr in samples:
            d += v_fill * abs(prev_t - ts); prev_t = ts
            out.append((ts, anchor[1] + uy * d / 111320.0, anchor[2] + ux * d / (111320.0 * math.cos(math.radians(anchor[1]))), anchor[3], hr))
        return out
    def ref_point(seq):
        return next((q for q in seq if _hav(seq[0], q) >= 30), seq[-1])
    new_head = extend(pts[0], ref_point(pts), head)[::-1] if head else []
    new_tail = extend(pts[-1], ref_point(pts[::-1]), tail) if tail else []
    if not new_head and not new_tail:
        return pts, False
    return new_head + pts + new_tail, True

def parse_fit(p):
    pts = []; sport = None; sub = None; speed_only = []; watch_dist = None; gps_speed_sum = 0.0
    with fitdecode.FitReader(p) as fr:
        for fr_ in fr:
            if not isinstance(fr_, fitdecode.FitDataMessage):
                continue
            if fr_.name == 'session':
                for f in fr_.fields:
                    if f.name == 'total_distance' and isinstance(f.value, (int, float)) and f.value: watch_dist = float(f.value)
            if fr_.name == 'record':
                d = {f.name: f.value for f in fr_.fields}
                v = d.get('enhanced_speed')
                if v is None: v = d.get('speed')
                if d.get('timestamp') is not None and d.get('position_lat') is None:
                    if isinstance(v, (int, float)): speed_only.append((d['timestamp'].timestamp(), float(v), d.get('heart_rate') or None))
                if d.get('position_lat') is None or d.get('timestamp') is None:
                    continue
                if isinstance(v, (int, float)): gps_speed_sum += float(v)
                lat = d['position_lat'] * 180 / 2**31
                lon = d['position_long'] * 180 / 2**31
                ele = d.get('enhanced_altitude') or d.get('altitude')
                hr = d.get('heart_rate')
                pts.append((d['timestamp'].timestamp(), lat, lon, ele, hr))
            elif fr_.name in ('sport', 'session'):
                for f in fr_.fields:
                    if f.name == 'sport' and f.value is not None: sport = f.value
                    if f.name == 'sub_sport' and f.value is not None: sub = f.value
    pts.sort(key=lambda x: x[0])
    pts, fixed = fill_missing_gps(pts, speed_only, watch_dist, gps_speed_sum or None)
    return '', f'{sport}/{sub}', pts, 'fit (korrigiert: GPS-Lücke ergänzt)' if fixed else 'fit'

# Zip archives inside activities/ are unpacked first, so many files can be uploaded as one.
import zipfile
_unz = os.path.join('work', 'unzipped')
for z in sorted(z for z in glob.glob(os.path.join(UP, '**', '*.zip'), recursive=True) if os.path.relpath(z, UP).split(os.sep)[0] not in ('.git', 'pipeline', 'site')):
    with zipfile.ZipFile(z) as zf:
        for m in zf.namelist():
            if m.lower().endswith(('.gpx', '.fit')) and not m.startswith('__MACOSX'):
                dst = os.path.join(_unz, os.path.basename(z)[:-4], os.path.basename(m))
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                with zf.open(m) as src, open(dst, 'wb') as out:
                    out.write(src.read())

_SKIP_DIRS = {'.git', 'pipeline', 'site', '.github', 'node_modules'}
def _in_repo(p):
    rel = os.path.relpath(p, UP).split(os.sep)
    return rel[0] not in _SKIP_DIRS
_files = [p for p in glob.glob(os.path.join(UP, '**', '*'), recursive=True) if _in_repo(p)] + glob.glob(os.path.join(_unz, '**', '*'), recursive=True)
meta = []   # one entry per activity file in the repo, used by tidy.py
for p in sorted(_files, key=os.path.basename):
    fn = os.path.basename(p)
    if not fn.lower().endswith(('.gpx', '.fit')):
        continue
    # Stable id from the file content, so renaming a file does not change its id
    sid = hashlib.sha1(open(p, 'rb').read()).hexdigest()[:12]
    if p.lower().endswith('.gpx'):
        name, typ, pts, creator = parse_gpx(p)
    else:
        name, typ, pts, creator = parse_fit(p)
    pts.sort(key=lambda x: x[0])
    in_zip = os.path.abspath(p).startswith(os.path.abspath(_unz))
    if name.strip().lower().startswith('fehler'):
        print('SKIP', sid, name)
        if not in_zip: meta.append(dict(path=os.path.abspath(p), id=sid, status='error'))
        continue
    acts.append(dict(id=sid, file=fn, name=name, type=typ, pts=pts, creator=creator, path=None if in_zip else os.path.abspath(p)))
    print(sid, typ, repr(name), len(pts), datetime.fromtimestamp(pts[0][0]).isoformat() if pts else '-')

# --- Drop duplicates: the same activity uploaded twice (e.g. watch original + corrected export).
# Two recordings count as the same activity when their time ranges overlap by more than half of the shorter one.
# Preference: corrected/edited export > more track points.
def _rank(a):
    c = a['creator'].lower()
    auto = c.startswith('fit (korrigiert')   # gap filled by this pipeline
    edited = any(k in c for k in ('korrig', 'korrektur', 'flickzeug', 'routen-editor', 'repair'))
    return (2 if edited and not auto else 1 if auto else 0, len(a['pts']))

def _overlap(a, b):
    a0, a1 = a['pts'][0][0], a['pts'][-1][0]; b0, b1 = b['pts'][0][0], b['pts'][-1][0]
    inter = min(a1, b1) - max(a0, b0)
    return inter > 0 and inter > 0.5 * min(a1 - a0, b1 - b0)

acts = [a for a in acts if a['pts']]
acts.sort(key=_rank, reverse=True)
kept = []
for a in acts:
    dup = next((k for k in kept if _overlap(a, k)), None)
    if dup:
        print('DUPLICATE', a['file'], '-> kept', dup['file'])
        if a['path']: meta.append(dict(path=a['path'], id=a['id'], status='duplicate', kept=dup['id']))
        continue
    kept.append(a)
acts = sorted(kept, key=lambda a: a['pts'][0][0])

for a in acts:
    if a['path']: meta.append(dict(path=a['path'], id=a['id'], status='ok'))
import json
json.dump(meta, open('work/files.json', 'w'), ensure_ascii=False, indent=0)
pickle.dump(acts, open('work/acts.pkl', 'wb'))
