import pickle, math, json, bisect
from zoneinfo import ZoneInfo
from datetime import datetime
from collections import defaultdict

acts = pickle.load(open('work/acts.pkl', 'rb'))

# Name rules (config/names.json):
#   "files": {"<file name>": "<name>"}                       exact rename of one file
#   "dates": {"YYYY-MM-DD": "<name>"}                         rename activities on that day (optional "cat" filter via "dates_cat")
#   "rules": [{"cat": "Laufen", "from": "YYYY-MM-DD", "to": "YYYY-MM-DD", "name": "Advent #{day}"}]
# {day}, {month}, {year} are filled from the activity's local date.
import os
_cfg_path = os.path.join(os.environ.get('CONFIG_DIR', '../config'), 'names.json')
NAMES = json.load(open(_cfg_path)) if os.path.exists(_cfg_path) else {}

def apply_name_rules(r, fname):
    d = r['date']; fill = dict(day=int(d[8:10]), month=int(d[5:7]), year=int(d[:4]))
    if fname in NAMES.get('files', {}):
        return NAMES['files'][fname].format(**fill)
    if d in NAMES.get('dates', {}):
        return NAMES['dates'][d].format(**fill)
    for rule in NAMES.get('rules', []):
        if rule.get('cat') and rule['cat'] != r['cat']:
            continue
        if rule.get('from', '0000') <= d <= rule.get('to', '9999'):
            return rule['name'].format(**fill)
    return None
TZ = ZoneInfo('Europe/Berlin')

def hav(a, b):
    R = 6371008.8
    la1, lo1, la2, lo2 = map(math.radians, (a[1], a[2], b[1], b[2]))
    h = math.sin((la2-la1)/2)**2 + math.cos(la1)*math.cos(la2)*math.sin((lo2-lo1)/2)**2
    return 2*R*math.asin(math.sqrt(h))

def cat(t):
    t = t.lower()
    if 'skat' in t: return 'Skateboard'          # skateboard, inline_skating, skateboarding, FIT 'inline_skating/..'
    if t.startswith(('running', 'run', 'trail')): return 'Laufen'
    if t.startswith(('cycling', 'biking', 'ride', 'e_biking')): return 'Radfahren'
    return 'Wandern & Gehen'

def default_name(a, c, hour):
    # Fallback for files without a name (FIT files usually have none)
    if 'mountain' in a['type']: return 'Bergtour'
    if c == 'Radfahren' and a['file'].lower().endswith('.fit') and a['pts'] and a['pts'][0][0] < 1760000000: return 'Radtour (FIT)'
    part = 'Morgen' if hour < 11 else 'Mittag' if hour < 14 else 'Nachmittag' if hour < 18 else 'Abend' if hour < 22 else 'Nacht'
    kind = {'Laufen': 'Lauf', 'Skateboard': 'Skate-Session', 'Radfahren': 'Radtour', 'Wandern & Gehen': 'Spaziergang'}[c]
    return f'{kind} am {part}' if part != 'Nacht' else f'{kind} in der Nacht'

# plausible max speed (km/h) between accepted points, and moving threshold (km/h)
VMAX = {'Laufen': 26, 'Skateboard': 50, 'Radfahren': 60, 'Wandern & Gehen': 10}
GAPCAP = {'Laufen': 15, 'Skateboard': 28, 'Radfahren': 35, 'Wandern & Gehen': 7}
VMOVE = {'Laufen': 4.0, 'Skateboard': 4.0, 'Radfahren': 4.0, 'Wandern & Gehen': 1.5}

def clean(pts, vmax):
    """Anchor-based outlier removal: a point is accepted only if the speed from the last
    accepted point is plausible. Bad points are dropped, the track is bridged."""
    vm = vmax / 3.6
    out = [pts[0]]
    rej = 0
    # if the very first point is an outlier, the next points would all be rejected -> handle
    i = 1
    while i < len(pts):
        p = pts[i]; a = out[-1]
        dt = p[0] - a[0]
        if dt <= 0:
            i += 1; continue
        d = hav(a, p)
        # allow small absolute slack for jitter (3 m)
        if d <= vm * dt + 3:
            out.append(p)
        else:
            rej += 1
            if len(out) == 1 and rej > 20:
                # first point was bad: restart from current point
                out = [p]; rej = 0
        i += 1
    return out

def sun_alt(ts, lat, lon):
    """approximate solar elevation in degrees (NOAA simplified)"""
    d = ts / 86400.0 + 2440587.5 - 2451545.0
    g = math.radians((357.529 + 0.98560028 * d) % 360)
    q = (280.459 + 0.98564736 * d) % 360
    L = math.radians((q + 1.915 * math.sin(g) + 0.020 * math.sin(2 * g)) % 360)
    e = math.radians(23.439 - 0.00000036 * d)
    ra = math.atan2(math.cos(e) * math.sin(L), math.cos(L))
    dec = math.asin(math.sin(e) * math.sin(L))
    gmst = (18.697374558 + 24.06570982441908 * d) % 24
    ha = math.radians((gmst * 15 + lon) % 360) - ra
    la = math.radians(lat)
    return math.degrees(math.asin(math.sin(la) * math.sin(dec) + math.cos(la) * math.cos(dec) * math.cos(ha)))

def elev_gain(pts, hyst=3.0, w=15):
    e0 = [p[3] for p in pts if p[3] is not None]
    # rolling mean over ~31 fixes against altitude noise of raw GPS loggers
    e = []
    for i in range(len(e0)):
        seg = e0[max(0, i-w):i+w+1]; e.append(sum(seg)/len(seg))
    if len(e) < 2: return 0.0
    g = 0.0; ref = e[0]
    for x in e[1:]:
        if x - ref > hyst:
            g += x - ref; ref = x
        elif x < ref:
            ref = x if ref - x > hyst else ref
            if ref - x > 0 and x < ref: ref = min(ref, x + hyst) if False else ref
    # simpler robust version
    g = 0.0; lo = e[0]; hi = e[0]; up = None
    ref = e[0]
    for x in e[1:]:
        if x >= ref + hyst:
            g += x - ref; ref = x
        elif x <= ref - hyst:
            ref = x
    return g

def best_effort(t, cd, dist):
    """fastest time to cover `dist` metres (two-pointer on cumulative distance)."""
    if cd[-1] < dist:
        # GPS-Bereinigung kann eine knapp volle Distanz um wenige Meter kürzen (z. B. HM mit 21,095 statt 21,0975 km):
        # bis 0,5 % Fehlbetrag zählt die ganze Strecke, Zeit hochgerechnet
        if cd[-1] >= dist * 0.995 and t[-1] > t[0]: return (t[-1] - t[0]) * dist / cd[-1]
        return None
    best = None; j = 0
    for i in range(len(cd)):
        # smallest k with cd[k]-cd[i] >= dist
        k = bisect.bisect_left(cd, cd[i] + dist, lo=max(j, i))
        if k >= len(cd): break
        j = k
        # interpolate end time
        if k > 0 and cd[k] != cd[k-1]:
            f = (cd[i] + dist - cd[k-1]) / (cd[k] - cd[k-1])
            te = t[k-1] + f * (t[k] - t[k-1])
        else:
            te = t[k]
        dtt = te - t[i]
        if best is None or dtt < best: best = dtt
    return best

def max_speed(t, cd, win=10):
    """max average speed over a >= win-second window (robust against single spikes)."""
    best = 0; j = 0
    for i in range(len(t)):
        while j < len(t) and t[j] - t[i] < win: j += 1
        if j >= len(t): break
        v = (cd[j] - cd[i]) / (t[j] - t[i])
        if v > best: best = v
    return best * 3.6

res = []
for a in acts:
    c = cat(a['type'])
    raw = a['pts']
    # spread points that share one timestamp evenly across that second (some loggers write several fixes per second)
    fixed = []; i = 0
    while i < len(raw):
        j = i
        while j + 1 < len(raw) and raw[j+1][0] == raw[i][0]: j += 1
        n = j - i + 1
        for k in range(i, j + 1):
            q = raw[k]; fixed.append((q[0] + (k - i) / n,) + tuple(q[1:]))
        i = j + 1
    raw = fixed
    edited = a.get('creator', '') in ('Routen-Editor',) or 'Flickzeug' in a.get('creator', '')
    rd = sum(hav(raw[i-1], raw[i]) for i in range(1, len(raw)))
    pts = raw if edited else clean(raw, VMAX[c])
    t = [p[0] for p in pts]
    ridx = {q[0]: k for k, q in enumerate(raw)}
    cd = [0.0]; mov = 0.0
    for i in range(1, len(pts)):
        s = hav(pts[i-1], pts[i]); dt = pts[i][0] - pts[i-1][0]
        # gap after pause / signal loss: only bridge it if the implied speed is a normal cruising speed
        if not edited and dt > 10 and ridx[pts[i][0]] - ridx[pts[i-1][0]] == 1 and s / dt * 3.6 > GAPCAP[c]:
            s = 0.0
        cd.append(cd[-1] + s)
        if dt > 0 and s / dt * 3.6 >= VMOVE[c]:
            mov += dt
    dist = cd[-1]
    # sustained-speed sanity check: fastest 5-min window
    SUST = {'Laufen': 17, 'Skateboard': 32, 'Radfahren': 45, 'Wandern & Gehen': 12}
    # split into pieces at bridged segments (GPS lag / cleaned gaps): those carry distance
    # but no trustworthy timing, so speeds and best efforts are computed per piece only
    cuts = [0]
    for i in range(1, len(pts)):
        dt = t[i] - t[i-1]; s_ = cd[i] - cd[i-1]
        if dt > 10 and s_ / dt * 3.6 > GAPCAP[c]:
            # short GPS hiccup (a few seconds of lag, then a catch-up jump): judge it over +-60 s around
            # the gap instead; if the pace there is plausible the timing is fine and nothing is cut
            if dt <= 30:
                k0 = max(0, bisect.bisect_left(t, t[i-1] - 60)); k1 = min(len(t) - 1, bisect.bisect_right(t, t[i] + 60) - 1)
                if t[k1] > t[k0] and (cd[k1] - cd[k0]) / (t[k1] - t[k0]) * 3.6 <= GAPCAP[c]:
                    continue
            cuts.append(i)
    cuts.append(len(pts))
    pieces = [(t[a_:b_], cd[a_:b_]) for a_, b_ in zip(cuts[:-1], cuts[1:]) if b_ - a_ > 1]
    def per_piece(fn, agg):
        vals = [fn(tp, cp) for tp, cp in pieces]
        vals = [v for v in vals if v]
        return agg(vals) if vals else None
    def v5fn(tp, cp):
        v = 0; j = 0
        for i in range(len(tp)):
            while j < len(tp) and tp[j] - tp[i] < 300: j += 1
            if j >= len(tp): break
            v = max(v, (cp[j]-cp[i])/(tp[j]-tp[i])*3.6)
        return v
    v5 = per_piece(v5fn, max) or 0
    start = datetime.fromtimestamp(raw[0][0], TZ)
    elapsed = raw[-1][0] - raw[0][0]
    hrs = [p[4] for p in raw if p[4]]
    lat0, lon0 = raw[0][1], raw[0][2]
    lats = [p[1] for p in pts]; lons = [p[2] for p in pts]
    r = dict(
        id=a['id'], name=a['name'] or default_name(a, c, start.hour + start.minute / 60),
        type=a['type'], cat=c, start=start.isoformat(), date=start.strftime('%Y-%m-%d'),
        hour=start.hour + start.minute/60, weekday=start.weekday(),
        raw_km=rd/1000, km=dist/1000, removed_km=(rd-dist)/1000,
        removed_pts=len(raw)-len(pts), n_pts=len(raw),
        elapsed_s=elapsed, moving_s=mov,
        avg_kmh=(dist/mov*3.6) if mov > 0 else 0,
        vmax_kmh=0 if edited else (per_piece(lambda tp, cp: max_speed(tp, cp, 30) if len(tp) > 5 else 0, max) or 0),
        gain_m=elev_gain(pts, w=120 if a.get('creator') == 'SkateGlow' else 15), ele_min=min((p[3] for p in pts if p[3] is not None), default=None),
        ele_max=max((p[3] for p in pts if p[3] is not None), default=None),
        hr_avg=sum(hrs)/len(hrs) if hrs else None, hr_max=max(hrs) if hrs else None,
        v5max=v5, broken=(v5 > SUST[c]) or a['name'].startswith('Fehler') or (len(raw) >= 200 and (len(raw)-len(pts))/len(raw) > 0.08),
        start_lat=lat0, start_lon=lon0, end_lat=raw[-1][1], end_lon=raw[-1][2],
        bbox=[min(lats), min(lons), max(lats), max(lons)],
    )
    r['edited'] = edited
    for d in ([] if edited else [400, 1000, 5000, 10000, 21097.5, 30000, 42195] if c == 'Laufen' else
              [1000, 10000, 21097.5, 42195, 50000, 100000, 200000] if c == 'Skateboard' else
              [1000, 10000]):
        r[f'be_{int(d)}'] = best_effort(t, cd, d) if d >= 21000 else per_piece(lambda tp, cp: best_effort(tp, cp, d), min)
    # simplified track for maps (every ~100 m)
    tr = []; last = -1e9
    for p, x in zip(pts, cd):
        if x - last >= 40: tr.append([round(p[1], 5), round(p[2], 5)]); last = x
    tr.append([round(pts[-1][1], 5), round(pts[-1][2], 5)])
    r['track'] = tr
    # longest stretch without a stop of 60 s or more
    best_ns = (0.0, 0.0); run0 = 0; stop_t = 0.0
    for i in range(1, len(pts)):
        dt = t[i] - t[i-1]; ds = cd[i] - cd[i-1]
        if dt > 0 and ds / dt * 3.6 < VMOVE[c]: stop_t += dt
        else: stop_t = 0.0
        if stop_t >= 60 or dt >= 60:
            run0 = i; stop_t = 0.0
        d_ = cd[i] - cd[run0]
        if d_ > best_ns[0]: best_ns = (d_, t[i] - t[run0])
    r['nonstop_km'] = best_ns[0] / 1000; r['nonstop_s'] = best_ns[1]
    # night distance (sun below -6 deg = after civil dusk), sampled per segment midpoint every ~30 s
    nk = 0.0; last_sun = None; last_t = -1e9
    for i in range(1, len(pts)):
        if pts[i][0] - last_t > 30:
            last_sun = sun_alt(pts[i][0], pts[i][1], pts[i][2]); last_t = pts[i][0]
        if last_sun < -6: nk += cd[i] - cd[i-1]
    r['night_km'] = nk / 1000
    # profile every ~250 m: [km, km/h, ele]
    prof = []; a0 = 0
    for i in range(1, len(pts)):
        if cd[i] - cd[a0] >= 250 or i == len(pts) - 1:
            dt = t[i] - t[a0]; dd = cd[i] - cd[a0]
            v = dd / dt * 3.6 if dt > 0 else 0
            if v > VMAX[c] * 1.2 or edited: v = None
            es = [p[3] for p in pts[a0:i+1] if p[3] is not None]
            prof.append([round(cd[i] / 1000, 2), None if v is None else round(v, 1), round(sum(es) / len(es), 1) if es else None])
            a0 = i
    r['prof'] = prof
    if a['name'] == 'SkateGlow Session':
        r['name'] = 'Hamburgtour'; r['orig_name'] = 'SkateGlow Session'
    new_name = apply_name_rules(r, a['file'])
    if new_name and new_name != r['name']:
        r.setdefault('orig_name', r['name']); r['name'] = new_name
    res.append(r)

json.dump(res, open('work/stats.json', 'w'), ensure_ascii=False)
for r in sorted(res, key=lambda r: (r['cat'], r['date'])):
    if r['removed_km'] > 0.2 or r['removed_pts'] > 20 or r['broken']:
        print(f"{r['cat'][:5]} {r['date']} {r['name'][:28]:28s} raw {r['raw_km']:6.1f} -> {r['km']:6.1f} km  (-{r['removed_pts']} pts)  mov {r['moving_s']/60:5.0f} min  avg {r['avg_kmh']:5.1f}  vmax10s {r['vmax_kmh']:5.1f} v5 {r['v5max']:5.1f} {'BROKEN' if r['broken'] else ''}")
