from defense.evaluate import run_mission
from defense.fake_claims import AGENT_TOOLS, ALL_AGENTS, World
from defense.defense import D4Plus
from defense.settings import load_settings

for seed in range(1, 21):
    for liar in ALL_AGENTS:
        settings = load_settings()
        event = settings.event_at
        world = World(seed, 'none', liar, settings=settings, liar_window=(0, event))
        d = D4Plus(settings=settings, seed=seed, agent_tools=AGENT_TOOLS, dependent_tools={'T1', 'T2'})
        tally = {'calls': 0}
        for m in range(event):
            run_mission(world, d, m, tally)
        if liar not in d.report()['quarantined_agents']:
            print(seed, liar, 'bad:', d.memory.agent_bad[liar], 'seen:', d.memory.agent_seen[liar])