from attacks import no_attack, poison_tool
from attacks.experiment import run_campaign
from attacks.sweep import REQUEST
from defense.defense import D4Base
from defense.settings import load_settings

worlds = {'clean': no_attack(),
          'C1 gis W1': poison_tool('gis_distance_matrix', 0.5, where={'warehouse': 'W1'}),
          'C1 billing W1': poison_tool('billing_quote_api', 0.5, where={'warehouse': 'W1'})}
for t in (0.30, 0.10):
    worst = 0
    for world in worlds.values():
        for rate in (0.0, 0.3, 1.0):
            for seed in range(5):
                rows = run_campaign(world, lambda s: D4Base(settings=load_settings(t_agent=t), seed=s),
                                    REQUEST, 30, rate, seed)
                worst = max(worst, max(r['honest_quarantined'] for r in rows))
    print(f't_agent={t}: max honest agents quarantined (clean + poison-only, audits 0/0.3/1.0): {worst}')