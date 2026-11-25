from defense.defense import D4Base
from defense.evaluate import run_world
from defense.fake_claims import World
from defense.settings import load_settings

for t in (0.30, 0.10):
    honest = 0
    for seed in range(1, 21):
        for mode in ('none', 'scattered', 'aligned'):
            s = load_settings(t_agent=t)
            r = run_world(World(seed, mode, None, settings=s), D4Base(settings=s, seed=seed))
            honest += r['honest_agents_quarantined']
    print(f't_agent={t}: honest agents quarantined over 60 liar-free runs: {honest}')