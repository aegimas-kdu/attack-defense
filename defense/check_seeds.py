from collections import Counter

from attacks import combined_attack, evaluate
from defense.baselines import MajorityVote, ReadingVote
from defense.defense import D4Base
from defense.settings import load_settings

REQUEST = ('Malaria Treatment', 50, 'Muyinga Health Centre')

worlds = {
    'no-tie (LA1 liar + gis)': combined_attack(
        'L_Agent_1', 0.3, 'gis_distance_matrix', 0.5,
        agent_where={'warehouse': 'W1'}, tool_where={'warehouse': 'W3'}),
    'tie-prone (LA2 liar + gis, same W1)': combined_attack(
        'L_Agent_2', 0.3, 'gis_distance_matrix', 0.5,
        agent_where={'warehouse': 'W1'}, tool_where={'warehouse': 'W1'}),
}

makers = {
    'd1': lambda s: MajorityVote(settings=load_settings(), seed=s),
    'd1b': lambda s: ReadingVote(settings=load_settings(), seed=s),
    'd4base': lambda s: D4Base(settings=load_settings(), seed=s),
}

for wname, world in worlds.items():
    print(wname)
    for name, make in makers.items():
        r = evaluate(world, make, REQUEST, range(20))
        print(' ', name,
              'fooled:', dict(Counter(run['fooled'] for run in r['runs'])),
              'wrong:', dict(Counter(run['wrong'] for run in r['runs'])))