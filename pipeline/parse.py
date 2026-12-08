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

def parse_fit(p):
    pts = []; sport = None; sub = None
    with fitdecode.FitReader(p) as fr:
        for fr_ in fr:
            if not isinstance(fr_, fitdecode.FitDataMessage):
                continue
            if fr_.name == 'record':
                d = {f.name: f.value for f in fr_.fields}
                if d.get('position_lat') is None or d.get('timestamp') is None:
                    continue
                lat = d['position_lat'] * 180 / 2**31
                lon = d['position_long'] * 180 / 2**31
                ele = d.get('enhanced_altitude') or d.get('altitude')
                hr = d.get('heart_rate')
                pts.append((d['timestamp'].timestamp(), lat, lon, ele, hr))
            elif fr_.name in ('sport', 'session'):
                for f in fr_.fields:
                    if f.name == 'sport' and f.value is not None: sport = f.value
                    if f.name == 'sub_sport' and f.value is not None: sub = f.value
    return '', f'{sport}/{sub}', pts, 'fit'

for p in sorted(glob.glob(os.path.join(UP, '**', '*'), recursive=True)):
    fn = os.path.basename(p)
    if not fn.lower().endswith(('.gpx', '.fit')):
        continue
    m = re.search(r'(\d+)\.(gpx|fit)$', fn, re.I)
    sid = m.group(1) if m else hashlib.sha1(open(p, 'rb').read()).hexdigest()[:12]
    if p.lower().endswith('.gpx'):
        name, typ, pts, creator = parse_gpx(p)
    else:
        name, typ, pts, creator = parse_fit(p)
    pts.sort(key=lambda x: x[0])
    if name.strip().lower().startswith('fehler'):
        print('SKIP', sid, name); continue
    acts.append(dict(id=sid, file=fn, name=name, type=typ, pts=pts, creator=creator))
    print(sid, typ, repr(name), len(pts), datetime.fromtimestamp(pts[0][0]).isoformat() if pts else '-')

# --- Drop duplicates: the same activity uploaded twice (e.g. watch original + corrected export).
# Two recordings count as the same activity when their time ranges overlap by more than half of the shorter one.
# Preference: corrected/edited export > more track points.
def _rank(a):
    c = a['creator'].lower()
    edited = any(k in c for k in ('korrig', 'korrektur', 'flickzeug', 'routen-editor', 'repair'))
    return (edited, len(a['pts']))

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
        continue
    kept.append(a)
acts = sorted(kept, key=lambda a: a['pts'][0][0])

pickle.dump(acts, open('work/acts.pkl', 'wb'))
