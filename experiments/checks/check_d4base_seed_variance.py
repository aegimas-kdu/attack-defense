'''from experiments.sweep import load_results

for slug in ('d1b', 'd4base'):
    df = load_results([slug])
    v = df.groupby('config_id').agg(f=('fooled', 'nunique'), w=('wrong', 'nunique'))
    print(slug, 'configs that vary:', ((v.f > 1) | (v.w > 1)).sum(), 'of', len(v))
'''


#### d1b

import csv
from experiments import sweep, sweep_schema as S
from experiments.sweep import load_results

df = load_results(['d4base'])
g = df.groupby('config_id').agg(f=('fooled', 'nunique'), w=('wrong', 'nunique'))
bad = set(g[(g.f > 1) | (g.w > 1)].index)

path = S.result_path('d4base')
with path.open(newline='', encoding='utf-8') as fh:
    rows = list(csv.DictReader(fh))
with path.open('w', newline='', encoding='utf-8') as fh:
    w = csv.DictWriter(fh, fieldnames=S.FIELDS)
    w.writeheader()
    w.writerows(r for r in rows if r['config_id'] not in bad)

print(sweep.run_sweep('d4base', n_seeds=20))   # should say ran 3, skipped 237