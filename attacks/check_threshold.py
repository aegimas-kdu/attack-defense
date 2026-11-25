from attacks.experiment import run_campaign
from attacks.map_configs import CAMPAIGN_ATTACKS, build_world
from attacks.sweep import REQUEST
from defense.defense import D4Base
from defense.settings import load_settings

for t in (0.30, 0.20, 0.10):
    honest = caught = liars = 0
    for _, label, cfg in CAMPAIGN_ATTACKS:
        world = build_world(cfg)
        for seed in range(5):
            rows = run_campaign(world, lambda s: D4Base(settings=load_settings(t_agent=t), seed=s),
                                REQUEST, 30, 0.3, seed)
            honest = max(honest, max(r['honest_quarantined'] for r in rows))
            if rows[-1]['liar_quarantined'] is not None:
                liars += 1
                caught += rows[-1]['liar_quarantined']
    print(f't_agent={t}: liars quarantined at the end {caught}/{liars}, max honest agents quarantined {honest}')