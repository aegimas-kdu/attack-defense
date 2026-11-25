from attacks import combined_attack
from attacks.experiment import run_campaign
from experiments.map_configs import D4PLUS_KWARGS
from experiments.sweep import REQUEST
from defense.defense import D4Plus
from defense.settings import load_settings

world = combined_attack('L_Agent_2', 0.3, 'billing_quote_api', 0.5,
                        agent_where={'warehouse': 'W1'}, tool_where={'warehouse': 'W1'})

for prob in (15, 10**6):
    make = lambda s: D4Plus(settings=load_settings(n_probation=prob), seed=s, **D4PLUS_KWARGS)
    runs = [run_campaign(world, make, REQUEST, 30, 0.3, s) for s in range(20)]
    late = [r[i] for r in runs for i in range(20, 30)]
    print('n_probation =', prob,
          'fooled:', round(sum(x['fooled'] for x in late) / len(late), 2),
          'wrong:', round(sum(x['wrong'] for x in late) / len(late), 2))