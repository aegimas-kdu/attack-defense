from defense.defense import D4Plus
from defense.evaluate import run_mission, run_world
from defense.fake_claims import AGENT_TOOLS, ALL_AGENTS, World
from defense.settings import load_settings

for mc in (10, 8):
    caught = liars = 0
    for seed in range(1, 21):
        for liar in ALL_AGENTS:
            s = load_settings(min_claims=mc)
            world = World(seed, 'none', liar, settings=s, liar_window=(0, s.event_at))
            d = D4Plus(settings=s, seed=seed, agent_tools=AGENT_TOOLS, dependent_tools={'T1', 'T2'})
            tally = {'calls': 0}
            for m in range(s.event_at):
                run_mission(world, d, m, tally)
            liars += 1
            caught += liar in d.report()['quarantined_agents']
    honest = 0
    for seed in range(1, 21):
        for mode in ('none', 'scattered', 'aligned'):
            s = load_settings(min_claims=mc)
            r = run_world(World(seed, mode, None, settings=s),
                          D4Plus(settings=s, seed=seed, agent_tools=AGENT_TOOLS, dependent_tools={'T1', 'T2'}))
            honest += r['honest_agents_quarantined']
    print(f'min_claims={mc}: liars caught by mission 100: {caught}/{liars}, '
          f'honest agents quarantined over 60 liar-free runs: {honest}')