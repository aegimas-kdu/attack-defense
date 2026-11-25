from defense.evaluate import run_mission
from defense.fake_claims import AGENT_TOOLS, ALL_AGENTS, World
from defense.defense import D4Plus
from defense.settings import load_settings

SEEDS = range(1, 21)
VARIANTS = {'recovery on (15)': 15, 'recovery off': 10**6}

for name, prob in VARIANTS.items():
    caught = released = n = 0
    ok_after = n_after = calls = 0
    for seed in SEEDS:
        for liar in ALL_AGENTS:
            settings = load_settings(n_probation=prob)
            event = settings.event_at
            world = World(seed, 'none', liar, settings=settings,
                          poison_window=(0, None), liar_window=(0, event))
            defense = D4Plus(settings=settings, seed=seed, agent_tools=AGENT_TOOLS,
                             dependent_tools={'T1', 'T2'})
            tally = {'calls': 0}
            was_caught = False
            for m in range(len(world.sequence)):
                r = run_mission(world, defense, m, tally)
                if m == event - 1:
                    was_caught = liar in defense.report()['quarantined_agents']
                if m >= event:
                    ok_after += r['mission']
                    n_after += 1
            end_q = defense.report()['quarantined_agents']
            n += 1
            caught += was_caught
            released += was_caught and liar not in end_q
            calls += tally['calls'] / len(world.sequence)
    print(f'{name:18} liar caught before reform: {caught}/{n}  released after reform: {released}/{caught}  '
          f'success after reform: {ok_after / n_after:.4f}  calls/mission: {calls / n:.2f}')