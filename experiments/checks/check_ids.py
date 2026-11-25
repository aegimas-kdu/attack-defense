# experiments/checks/check_ids.py   usage: python -m experiments.checks.check_ids
from collections import Counter

from attacks import combined_attack, run_request
from defense.defense import D4Plus
from defense.settings import load_settings
from simulator import registry as R

REQUEST = ('Malaria Treatment', 50, 'Muyinga Health Centre')

AGENT_TOOLS = {a['agent_id']: (a['primary_tool'], a['backup_tool'])
               for a in R.get_world()['agents']}
DEPENDENT_TOOLS = frozenset({
    'fleet_specs_catalog', 'live_gps_telemetry', 'route_eta_calculator',
    'gis_distance_matrix', 'fuel_and_toll_rates', 'billing_quote_api'})

world = combined_attack('L_Agent_1', 0.3, 'gis_distance_matrix', 0.5,
                        agent_where={'warehouse': 'W1'}, tool_where={'warehouse': 'W3'})

defense = D4Plus(settings=load_settings(), seed=0,
                 agent_tools=AGENT_TOOLS, dependent_tools=DEPENDENT_TOOLS)
result, channel = run_request(world, defense, REQUEST)

ids = Counter(d['decision_id'] for d in channel.real_defense_decisions)
print('decisions made:', len(channel.real_defense_decisions))
print('distinct decision_ids:', len(ids))
print('most repeated:', ids.most_common(5))