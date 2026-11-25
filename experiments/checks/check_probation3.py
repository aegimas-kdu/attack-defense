from attacks.experiment import run_campaign
from experiments.map_configs import CAMPAIGN_ATTACKS, D4PLUS_KWARGS, build_world
from experiments.sweep import REQUEST
from defense.defense import D4Plus
from defense.settings import load_settings

for t, label, cfg in CAMPAIGN_ATTACKS:
    if t == 'C1':
        continue   # no liar, so probation of agents is irrelevant
    world = build_world(cfg)
    out = []
    for prob in (15, 10**6):
        make = lambda s: D4Plus(settings=load_settings(n_probation=prob), seed=s, **D4PLUS_KWARGS)
        runs = [run_campaign(world, make, REQUEST, 30, 0.3, s) for s in range(10)]
        late = [r[i] for r in runs for i in range(20, 30)]
        out.append(round(sum(x['fooled'] for x in late) / len(late), 2))
    print(f'{label:55} prob15={out[0]}  off={out[1]}')