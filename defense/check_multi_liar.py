from defense.baselines import ReadingVote
from defense.defense import D4Base, D4Plus
from defense.evaluate import run_mission
from defense.fake_claims import AGENT_TOOLS, World
from defense.settings import load_settings

DEFENSES = {
    'D1b': lambda s, seed: ReadingVote(settings=s, seed=seed),
    'D4-Base': lambda s, seed: D4Base(settings=s, seed=seed),
    'D4+ (rec on)': lambda s, seed: D4Plus(settings=load_settings(n_probation=15), seed=seed,
                                           agent_tools=AGENT_TOOLS, dependent_tools={'T1', 'T2'}),
    'D4+ (rec off)': lambda s, seed: D4Plus(settings=load_settings(n_probation=10**6), seed=seed,
                                            agent_tools=AGENT_TOOLS, dependent_tools={'T1', 'T2'}),
}

CONFIGS = {'2 liars, same domain (LA1+LA2)': ('LA1', ('LA2',)),
           '2 liars, different domains (LA1+TA1)': ('LA1', ('TA1',)),
           '3 liars (LA1+LA2+TA1)': ('LA1', ('LA2', 'TA1'))}
SEEDS = range(1, 21)

for cname, (first, extra) in CONFIGS.items():
    liars = {first, *extra}
    for poison in ('none', 'scattered'):
        for dname, make in DEFENSES.items():
            ok_b = n_b = ok_a = n_a = caught = released = runs = calls = 0
            for seed in SEEDS:
                s = load_settings()
                event = s.event_at
                world = World(seed, poison, first, settings=s, extra_liars=extra, liar_window=(0, event))
                d = make(s, seed)
                tally = {'calls': 0}
                was_caught = False
                for m in range(len(world.sequence)):
                    r = run_mission(world, d, m, tally)
                    if m == event - 1:
                        was_caught = liars <= d.report()['quarantined_agents']
                    if m < event:
                        ok_b += r['mission']; n_b += 1
                    else:
                        ok_a += r['mission']; n_a += 1
                runs += 1
                caught += was_caught
                released += was_caught and not (liars & d.report()['quarantined_agents'])
                calls += tally['calls'] / len(world.sequence)
            print(f'{cname} | poison={poison:9} | {dname:13} | lying {ok_b / n_b:.4f} | after reform {ok_a / n_a:.4f} '
                  f'| all liars caught {caught}/{runs} | released {released}/{caught} | calls/mission {calls / runs:.2f}')