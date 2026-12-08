"""all_ultras.csv (Eric Duminil, Data dump) -> work/ultra.json  |  Aufruf: python3 ultra_build.py all_ultras.csv 206.20"""
import sys, json, pandas as pd
src, my = sys.argv[1], float(sys.argv[2]) if len(sys.argv) > 2 else 206.20
df = pd.read_csv(src, sep=';', encoding='utf-8-sig')
push = df[df.discipline == 'Push'].copy(); push['country'] = push['country'].fillna('?')
def bestrows(d):
    b = d.loc[d.groupby('name')['kilometers'].idxmax()].sort_values('kilometers', ascending=False)
    return [[r.name, round(r.kilometers, 1), r.country, f"{r.venue} {int(r.year)}", 1 if r.division == 'Women' else 0] for r in b.itertuples()]
out = {'my': my, 'rows': bestrows(push), 'de': bestrows(push[push.country == 'DE']),
       'events': int(push[['venue', 'year']].drop_duplicates().shape[0]), 'perf': int(len(push)),
       'years': [int(df.year.min()), int(df.year.max())]}
json.dump(out, open('work/ultra.json', 'w'), ensure_ascii=False, separators=(',', ':'))
print('Welt', len(out['rows']), 'DE', len(out['de']))
