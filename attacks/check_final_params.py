from attacks.experiment import run_campaign
from attacks.map_configs import CAMPAIGN_ATTACKS, MULTI_ATTACKS, D4PLUS_KWARGS, build_world
from attacks.sweep import REQUEST
from defense.defense import D4Plus
from defense.settings import load_settings

for mc, t in ((10, 0.30), (8, 0.30), (10, 0.10), (8, 0.10)):
    caught = liars = honest = fooled = n = 0
    for _, label, cfg in CAMPAIGN_ATTACKS + MULTI_ATTACKS:
        world = build_world(cfg)
        for seed in range(5):                       # development seeds only
            make = lambda s: D4Plus(settings=load_settings(min_claims=mc, t_agent=t), seed=s, **D4PLUS_KWARGS)
            rows = run_campaign(world, make, REQUEST, 30, 0.3, seed)
            honest = max(honest, max(r['honest_quarantined'] for r in rows))
            late = rows[20:]
            fooled += sum(r['fooled'] for r in late); n += len(late)
            if rows[-1]['liar_quarantined'] is not None:
                liars += 1; caught += rows[-1]['liar_quarantined']
    print(f'min_claims={mc} t_agent={t}: liars caught {caught}/{liars}, max honest quarantined {honest}, '
          f'fooled (req 21-30) {fooled / n:.3f}')
    