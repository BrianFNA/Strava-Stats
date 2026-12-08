"""Builds 365 daily facts. Days that match the calendar date of a past activity get an
'an diesem Tag' fact; all other days are filled from a pool of general facts."""
import json, math, random
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta

R = json.load(open('work/stats.json'))
U = json.load(open('work/ultra.json'))
OK = [r for r in R if not r['broken']]
for r in R:
    if r.get('orig_name'): pass
CATS = ['Skateboard', 'Laufen', 'Wandern & Gehen', 'Radfahren']
MON = ['Januar', 'Februar', 'März', 'April', 'Mai', 'Juni', 'Juli', 'August', 'September', 'Oktober', 'November', 'Dezember']
WD = ['Montag', 'Dienstag', 'Mittwoch', 'Donnerstag', 'Freitag', 'Samstag', 'Sonntag']

def de(x, d=0):
    s = f'{x:,.{d}f}'
    return s.replace(',', 'X').replace('.', ',').replace('X', '.')
def hms(s):
    s = int(round(s)); h, m, x = s // 3600, s % 3600 // 60, s % 60
    return f'{h}:{m:02d}:{x:02d}' if h else f'{m}:{x:02d}'
def hm(s):
    m = int(round(s / 60)); return f'{m // 60} h {m % 60:02d} min' if m >= 60 else f'{m} min'
def pace(s, km):
    p = int(round(s / km)); return f'{p // 60}:{p % 60:02d}/km'
def dd(iso): y, m, d = iso[:10].split('-'); return f'{d}.{m}.{y}'
def foot(r): return r['cat'] in ('Laufen', 'Wandern & Gehen')
def spd(r, s, km): return pace(s, km) if foot(r) else f'{de(km / (s / 3600), 1)} km/h'
def hav(a, b, c, d):
    a, b, c, d = map(math.radians, (a, b, c, d))
    return 2 * 6371 * math.asin(math.sqrt(math.sin((c - a) / 2) ** 2 + math.cos(a) * math.cos(c) * math.sin((d - b) / 2) ** 2))
VERB = {'Skateboard': 'gerollt', 'Laufen': 'gelaufen', 'Wandern & Gehen': 'gegangen', 'Radfahren': 'geradelt'}

pool = []
def add(t, x, id=None): pool.append({'t': t, 'x': x, 'id': id})

tot = sum(r['km'] for r in OK)
catkm = {c: sum(r['km'] for r in OK if r['cat'] == c) for c in CATS}

# --- per-activity highlights (used for "an diesem Tag") ---
def act_fact(r, years_ago):
    bits = [f'{de(r["km"], 1)} km {VERB[r["cat"]]}', f'in {hm(r["moving_s"])} Bewegung']
    if r['moving_s'] > 0: bits.append(f'Ø {spd(r, r["moving_s"], r["km"])}')
    extra = []
    if r['night_km'] > 2: extra.append(f'{de(r["night_km"], 1)} km davon im Dunkeln')
    if r['gain_m'] > 150: extra.append(f'{de(r["gain_m"])} Höhenmeter')
    if r.get('nonstop_km', 0) > 10: extra.append(f'{de(r["nonstop_km"], 1)} km ohne Pause')
    start = r['start'][11:16]
    head = 'Heute vor einem Jahr' if years_ago == 1 else f'Heute vor {years_ago} Jahren'
    x = f'„{r["name"]}“ am {dd(r["date"])}, Start {start} Uhr: ' + ', '.join(bits) + '.'
    if extra: x += ' ' + extra[0][0].upper() + extra[0][1:] + ('' if len(extra) == 1 else ', ' + ', '.join(extra[1:])) + '.'
    return head, x

# --- category facts ---
for c in CATS:
    A = [r for r in OK if r['cat'] == c]; km = catkm[c]; mov = sum(r['moving_s'] for r in A)
    add(f'{de(km)} km', f'{c} insgesamt, verteilt auf {len(A)} Aktivitäten. Das sind {de(km / tot * 100)} % aller Kilometer.')
    add(f'{de(mov / 3600, 1)} h', f'So lange warst du beim {c} in Bewegung. Im Schnitt {hm(mov / len(A))} pro Aktivität.')
    L = max(A, key=lambda r: r['km']); add(f'{de(L["km"], 1)} km', f'Deine längste Aktivität beim {c}: „{L["name"]}“ am {dd(L["date"])}.', L['id'])
    G = max(A, key=lambda r: r['gain_m']); add(f'{de(G["gain_m"])} Hm', f'Die meisten Höhenmeter beim {c} sammelte „{G["name"]}“ am {dd(G["date"])}.', G['id'])
    E = min(A, key=lambda r: r['hour']); add(f'{int(E["hour"])}:{int(E["hour"] % 1 * 60):02d} Uhr', f'Dein frühester Start beim {c}: „{E["name"]}“ am {dd(E["date"])}.', E['id'])
    La = max(A, key=lambda r: r['hour']); add(f'{int(La["hour"])}:{int(La["hour"] % 1 * 60):02d} Uhr', f'Dein spätester Start beim {c}: „{La["name"]}“ am {dd(La["date"])}.', La['id'])
    add(f'{de(sum(r["night_km"] for r in A))} km', f'So viel {c} fand nach der Abenddämmerung statt.')

# --- best efforts top 3 ---
BEL = {400: '400 m', 1000: '1 km', 5000: '5 km', 10000: '10 km', 21097: 'Halbmarathon', 30000: '30 km', 42195: 'Marathon', 50000: '50 km', 100000: '100 km', 200000: '200 km'}
for c in CATS:
    A = [r for r in OK if r['cat'] == c]
    for d, lab in BEL.items():
        k = f'be_{d}'; cand = sorted([r for r in A if r.get(k)], key=lambda r: r[k])
        for i, r in enumerate(cand[:3]):
            place = ['Bestzeit', 'Zweitbeste Zeit', 'Drittbeste Zeit'][i]
            add(hms(r[k]), f'{place} über {lab} beim {c}: „{r["name"]}“ am {dd(r["date"])}, {spd(r, r[k], d / 1000)}.', r['id'])

# --- top-10 lists ---
def top(lst, key, n, fmt, text):
    for i, r in enumerate(sorted(lst, key=key, reverse=True)[:n]):
        add(fmt(r), text(r, i + 1), r['id'])
SK = [r for r in OK if r['cat'] == 'Skateboard']; RU = [r for r in OK if r['cat'] == 'Laufen']
top([r for r in SK if r['km'] >= 20], lambda r: r['avg_kmh'], 10, lambda r: f'{de(r["avg_kmh"], 1)} km/h', lambda r, i: f'Platz {i} der schnellsten Skate-Touren ab 20 km: „{r["name"]}“ ({de(r["km"], 1)} km, {dd(r["date"])}).')
top(OK, lambda r: r['nonstop_km'], 12, lambda r: f'{de(r["nonstop_km"], 1)} km', lambda r, i: f'Platz {i} der längsten Strecken ohne Pause: „{r["name"]}“, {hm(r["nonstop_s"])} am Stück.')
top(OK, lambda r: r['night_km'], 10, lambda r: f'{de(r["night_km"], 1)} km', lambda r, i: f'Platz {i} bei den Nachtkilometern: „{r["name"]}“ am {dd(r["date"])}.')
top(RU, lambda r: r['km'], 10, lambda r: f'{de(r["km"], 1)} km', lambda r, i: f'Platz {i} deiner längsten Läufe: „{r["name"]}“ am {dd(r["date"])}, {hms(r["elapsed_s"])} unterwegs.')
top(SK, lambda r: r['km'], 12, lambda r: f'{de(r["km"], 1)} km', lambda r, i: f'Platz {i} deiner längsten Skate-Touren: „{r["name"]}“ am {dd(r["date"])}.')
top(OK, lambda r: r['elapsed_s'], 8, lambda r: hms(r['elapsed_s']), lambda r, i: f'Platz {i} der längsten Aktivitäten nach Gesamtzeit: „{r["name"]}“ ({r["cat"]}).')
top([r for r in SK if r['km'] >= 30], lambda r: r['moving_s'] / r['elapsed_s'], 8, lambda r: f'{de(r["moving_s"] / r["elapsed_s"] * 100)} %', lambda r, i: f'Platz {i} der Touren ab 30 km mit den wenigsten Pausen: „{r["name"]}“.')
top([r for r in OK if r['ele_max']], lambda r: r['ele_max'], 5, lambda r: f'{de(r["ele_max"])} m', lambda r, i: f'Platz {i} der höchsten Punkte: „{r["name"]}“ am {dd(r["date"])}.')
top(SK, lambda r: r['vmax_kmh'], 6, lambda r: f'{de(r["vmax_kmh"], 1)} km/h', lambda r, i: f'Platz {i} der höchsten Skate-Geschwindigkeiten (30-s-Schnitt): „{r["name"]}“.')

# --- months / years ---
bym = defaultdict(list)
for r in OK: bym[r['date'][:7]].append(r)
for m, A in sorted(bym.items()):
    km = sum(r['km'] for r in A); L = max(A, key=lambda r: r['km']); y, mm = m.split('-')
    cats = Counter(r['cat'] for r in A)
    add(f'{de(km)} km', f'Im {MON[int(mm) - 1]} {y} warst du {len(A)}× unterwegs ({", ".join(f"{n}× {c}" for c, n in cats.most_common())}). Längste Aktivität: „{L["name"]}“.', L['id'])
mk = sorted(((sum(r['km'] for r in A), m) for m, A in bym.items()), reverse=True)
for i, (km, m) in enumerate(mk[:5]):
    add(f'Platz {i + 1}', f'{MON[int(m[5:]) - 1]} {m[:4]} ist mit {de(km)} km dein Monat Nummer {i + 1}.')
byy = defaultdict(list)
for r in OK: byy[r['date'][:4]].append(r)
for y, A in sorted(byy.items()):
    km = sum(r['km'] for r in A)
    add(f'{de(km)} km', f'Dein Jahr {y}: {len(A)} Aktivitäten, {de(sum(r["moving_s"] for r in A) / 3600, 1)} h in Bewegung, {de(sum(r["gain_m"] for r in A))} Höhenmeter.')
    add(f'{len(set(r["date"] for r in A))} Tage', f'An so vielen Tagen warst du {y} aktiv. Am meisten: {Counter(r["cat"] for r in A).most_common(1)[0][0]}.')

# --- weekday / hour ---
for i in range(7):
    A = [r for r in OK if r['weekday'] == i]
    if A: add(f'{de(sum(r["km"] for r in A))} km', f'An {WD[i]}en zusammengerechnet, aus {len(A)} Aktivitäten. Längste: „{max(A, key=lambda r: r["km"])["name"]}“.', max(A, key=lambda r: r['km'])['id'])
hc = Counter(int(r['hour']) for r in R)
for h, n in sorted(hc.items()):
    add(f'{n} × {h} Uhr', f'So oft ging es zwischen {h} und {h + 1} Uhr los.')

# --- distance comparisons ---
BS = (52.2689, 10.5268)
CITIES = [('Berlin', 52.52, 13.405), ('Hamburg', 53.5511, 9.9937), ('München', 48.1351, 11.582), ('Köln', 50.9375, 6.9603), ('Paris', 48.8566, 2.3522), ('Wien', 48.2082, 16.3738), ('Rom', 41.9028, 12.4964), ('Madrid', 40.4168, -3.7038), ('Lissabon', 38.7223, -9.1393), ('Kopenhagen', 55.6761, 12.5683), ('Prag', 50.0755, 14.4378), ('Amsterdam', 52.3676, 4.9041), ('London', 51.5074, -0.1278), ('Oslo', 59.9139, 10.7522), ('Stockholm', 59.3293, 18.0686), ('Warschau', 52.2297, 21.0122), ('Barcelona', 41.3874, 2.1686), ('Athen', 37.9838, 23.7275), ('Istanbul', 41.0082, 28.9784), ('Moskau', 55.7558, 37.6173)]
for n, a, b in CITIES:
    d = hav(*BS, a, b)
    add(f'{de(tot / d, 1)} ×', f'So oft hättest du mit allen {de(tot)} km die Luftlinie Braunschweig–{n} ({de(d)} km) zurückgelegt.')
for n, a, b in CITIES[:8]:
    d = hav(*BS, a, b)
    add(f'{de(catkm["Skateboard"] / d, 1)} ×', f'Nur auf dem Board: {de(catkm["Skateboard"])} km reichen {de(catkm["Skateboard"] / d, 1)}-mal für Braunschweig–{n}.')
add(f'{de(tot / 40075 * 100, 1)} %', f'So viel vom Erdumfang (40.075 km) hast du schon geschafft.')
add(f'{de(tot / 384400 * 1e6, 0)} ppm', f'Bis zum Mond (384.400 km) ist es noch ein Stück: {de(384400 - tot)} km fehlen.')

# --- totals / misc ---
mov = sum(r['moving_s'] for r in OK); el = sum(r['elapsed_s'] for r in OK); gain = sum(r['gain_m'] for r in OK)
cells = set(); cnt = Counter()
for r in OK:
    s = {(round(a / .0018), round(o / .0029)) for a, o in r['track']}; cells |= s; cnt.update(s)
add(f'{de(len(cells) * .04)} km²', f'Erkundete Fläche: {de(len(cells))} verschiedene 200×200-m-Quadrate. Braunschweig selbst hat 192 km².')
add(f'{de(gain / 8849 * 100)} % Everest', f'{de(gain)} Höhenmeter insgesamt. Zum Mount Everest fehlen noch {de(8849 - gain)} m.')
add(f'{de(gain / 1141, 1)} × Brocken', f'Deine Höhenmeter entsprechen {de(gain / 1141, 1)} Besteigungen des Brockens von Meereshöhe.')
add(f'{de(mov / 86400, 1)} Tage', f'Reine Bewegungszeit am Stück gerechnet. Dazu kommen {de((el - mov) / 3600)} Stunden Pause.')
add(f'{de(mov / 3600 / 2)} Filme', f'In deiner Bewegungszeit hättest du rund {de(mov / 3600 / 2)} Spielfilme à 2 Stunden schauen können.')
add(f'{de(tot / len(set(r["date"] for r in OK)), 1)} km', f'Durchschnitt pro aktivem Tag.')
add(f'{de(sum(1 for r in OK if r["km"] >= 50))} × 50+', f'So viele Aktivitäten waren 50 km oder länger.')
add(f'{de(sum(1 for r in OK if r["km"] >= 20))} × 20+', f'So viele Aktivitäten waren 20 km oder länger.')
add(f'{de(sum(1 for r in OK if r["km"] < 3))} × kurz', f'So viele Aktivitäten waren kürzer als 3 km, meistens Sprints oder kurze Wege.')
seasons = Counter()
for r in OK:
    m = int(r['date'][5:7]); seasons['Winter' if m in (12, 1, 2) else 'Frühling' if m < 6 else 'Sommer' if m < 9 else 'Herbst'] += r['km']
for s_, km in seasons.items(): add(f'{de(km)} km', f'Im {s_} zusammengerechnet, über alle Jahre. Das sind {de(km / tot * 100)} %.')
home = Counter((round(r['start_lat'] / .0045), round(r['start_lon'] / .0073)) for r in OK).most_common(1)[0]
add(f'{home[1]} × Haustür', f'So viele Aktivitäten starten am selben Punkt, {de(home[1] / len(OK) * 100)} % von allen.')
hl = next(r for r in OK if (round(r['start_lat'] / .0045), round(r['start_lon'] / .0073)) == home[0])
far = max(((hav(hl['start_lat'], hl['start_lon'], a, o), r) for r in OK for a, o in r['track']), key=lambda x: x[0])
add(f'{de(far[0])} km', f'Weiteste Entfernung von zu Hause: „{far[1]["name"]}“.', far[1]['id'])
names = Counter(r['name'] for r in OK)
add(f'{names.most_common(1)[0][1]} × gleich', f'„{names.most_common(1)[0][0]}“ ist der Name, den du am häufigsten vergeben hast.')
add(f'{sum(1 for r in OK if r["date"][:4] == "2026")} Aktivitäten', f'2026 ist bisher dein aktivstes Jahr, mit {de(sum(r["km"] for r in OK if r["date"][:4] == "2026"))} km.')

# --- Hamburgtour ---
hh = next(r for r in OK if r['name'] == 'Hamburgtour'); P = hh['prof']
add(f'{de(hh["km"], 1)} km', f'Die Hamburgtour: {hms(hh["elapsed_s"])} von Braunschweig bis Hamburg, davon {hms(hh["moving_s"])} in Bewegung.', hh['id'])
add(f'{de(hh["night_km"], 1)} km', 'So viel der Hamburgtour bist du im Dunkeln gefahren. Start war um 21:47 Uhr, angekommen bist du am nächsten Abend.', hh['id'])
add(f'{de((hh["elapsed_s"] - hh["moving_s"]) / 3600, 1)} h', 'So viel Pause steckt in der Hamburgtour. Das ist der größte Hebel für die 300 km.', hh['id'])
add(f'{hms(hh["be_100000"])}', 'Deine schnellsten 100 km innerhalb der Hamburgtour.', hh['id'])
add(f'{hms(hh["be_42195"])}', 'Ein Marathon innerhalb der Hamburgtour, und danach noch 160 km weiter.', hh['id'])

# --- 24h ranking ---
MY = U['my']; W = U['rows']; DE_ = U['de']
rw = sum(1 for r in W if r[1] > MY) + 1; rd = sum(1 for r in DE_ if r[1] > MY) + 1
add(f'Platz {rw}', f'Weltweit in der 24h-Rangliste (Push) unter {len(W) + 1} Fahrern. Top {de(rw / (len(W) + 1) * 100)} %.')
add(f'Platz {rd}', f'In Deutschland unter {len(DE_) + 1} Fahrern, die je bei einem 24h-Ultraskate gepusht haben.')
for n in (1, 10, 25, 50, 100, 200, 300):
    add(f'{de(W[n - 1][1], 1)} km', f'Das bräuchtest du für Weltrang {n}. Aktuell hält {W[n - 1][0]} den Platz.')
for n in (1, 5, 10, 15, 20):
    add(f'{de(DE_[n - 1][1], 1)} km', f'So viel braucht es für Platz {n} in Deutschland. Dort steht {DE_[n - 1][0]} ({DE_[n - 1][3]}).')
for i, r in enumerate(DE_):
    diff = r[1] - MY
    if diff > 0: add(f'−{de(diff, 1)} km', f'So viel fehlt dir auf {r[0]} ({de(r[1], 1)} km, {r[3]}), Platz {i + 1} in Deutschland.')
    else: add(f'+{de(-diff, 1)} km', f'Vorsprung auf {r[0]} ({de(r[1], 1)} km, {r[3]}). Abgehakt.')
add(f'{de(300 - MY, 1)} km', 'Fehlen dir noch bis zum 300-km-Ziel.')
add(f'{de(321.87 - MY, 1)} km', 'Fehlen dir noch bis 200 Meilen in 24 h.')
add(f'Platz {sum(1 for r in W if r[1] > 300) + 1}', 'Diesen Weltrang hättest du mit 300 km.')
add(f'Platz {sum(1 for r in DE_ if r[1] > 300) + 1}', 'Diesen Deutschland-Rang hättest du mit 300 km.')


for y, A in sorted(byy.items()):
    for c in CATS:
        km = sum(r['km'] for r in A if r['cat'] == c)
        if km > 20: add(f'{de(km)} km', f'{c} im Jahr {y}, {de(km / sum(r["km"] for r in A) * 100)} % deines Jahres.')
run5 = sorted([r for r in OK if r.get('be_5000')], key=lambda r: r['be_5000'])
if run5:
    b = run5[0]['be_5000']
    for goal in (25 * 60, 24 * 60, 22 * 60, 20 * 60):
        if b > goal: add(f'−{int(b - goal)} s', f'So viel fehlt deinen besten 5 km ({hms(b)}) noch zu {goal // 60}:00 min.'); break

# ----- assemble 365 days -----
days = [None] * 365
base = date(2025, 1, 1)
def idx(d): return (date(2025, d.month, min(d.day, 28) if d.month == 2 and d.day == 29 else d.day) - base).days
# Jahrestage nur für besondere Aktivitäten, damit "vor einem Jahr" selten bleibt
holders = {}
for c in CATS:
    A = [r for r in OK if r['cat'] == c]
    if not A: continue
    holders.setdefault(max(A, key=lambda r: r['km'])['id'], []).append(f'längste Aktivität beim {c}')
    for d_, lab in BEL.items():
        k = f'be_{d_}'; cand = [r for r in A if r.get(k)]
        if cand: holders.setdefault(min(cand, key=lambda r: r[k])['id'], []).append(f'Bestzeit über {lab} beim {c}')
def notable(r):
    return r['id'] in holders or r['km'] >= 60 or (r['ele_max'] or 0) > 1100
last_date = max(r['date'] for r in OK)
ann = defaultdict(list)
for r in OK:
    if notable(r): ann[idx(date.fromisoformat(r['date']))].append(r)
MAX_ANN = 24
picked = sorted(ann.items(), key=lambda kv: -max((len(holders.get(r['id'], [])) * 100 + r['km']) for r in kv[1]))[:MAX_ANN]
for i, A in picked:
    A.sort(key=lambda r: -(len(holders.get(r['id'], [])) * 100 + r['km'])); r = A[0]
    head, x = act_fact(r, 1)
    if r['id'] in holders: x += ' Bis heute Rekord: ' + ', '.join(holders[r['id']]) + '.'
    since = sum(o['km'] for o in OK if o['cat'] == r['cat'] and o['date'] > r['date'])
    if since > 5: x += f' Seitdem kamen {de(since)} km {r["cat"]} dazu.'
    days[i] = {'t': '', 'x': x, 'id': r['id'], 'ann': r['date']}
# dedupe pool, shuffle deterministically
seen = set(); uniq = []
for f in pool:
    if f['x'] not in seen: seen.add(f['x']); uniq.append(f)
import re
def low(f):
    x = f['x']
    return x.startswith('So oft ging es zwischen') or x.startswith('Drittbeste') or bool(re.match(r'Platz (6|7|8|9|10|11|12) d', x))
hi = [f for f in uniq if not low(f)]; lo = [f for f in uniq if low(f)]
rng = random.Random(42); rng.shuffle(lo)
need = 365 - sum(1 for d in days if d)
uniq = (hi + lo)[:need]; rng.shuffle(uniq)
print('hi', len(hi), 'lo', len(lo))
free = [i for i in range(365) if days[i] is None]
print('anniversary days', 365 - len(free), 'pool', len(uniq), 'free', len(free))
assert len(uniq) >= len(free)
for i, f in zip(free, uniq): days[i] = f
json.dump(days, open('work/daily.json', 'w'), ensure_ascii=False, separators=(',', ':'))
print(len(days), days[idx(date(2026, 10, 9))])
