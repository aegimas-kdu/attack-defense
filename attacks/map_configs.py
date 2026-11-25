# attacks/map_configs.py
"""Shared attack-map definitions. No Streamlit here, so tests and sweeps can import it."""
from attacks import POISON_FIELDS, agent_questions, byzantine_agent, combined_attack, no_attack, poison_tool
from simulator import registry as R
from simulator.world_ids import VEHICLE_TYPES, WAREHOUSE_IDS

AGENT_TOOLS = {
    agent['agent_id']: (agent['primary_tool'], agent['backup_tool'])
    for agent in R.get_world()['agents']
}
DEPENDENT_TOOLS = frozenset({'fleet_specs_catalog', 'live_gps_telemetry'})

# Vehicle speeds from the clean fleet catalog (the cached world is never modified by attacks).
VEHICLE_SPEEDS = {r['vehicle_type']: r['average_speed_kmh']
                  for r in R.get_world()['tools']['fleet_specs_catalog']['records']}

D4PLUS_KWARGS = dict(agent_tools=AGENT_TOOLS, dependent_tools=DEPENDENT_TOOLS,
                     vehicle_speeds=VEHICLE_SPEEDS)

MAP_FACTORS = [0.3, 0.5, 2.0, 3.0]
WAREHOUSES = {wid: name for name, wid in WAREHOUSE_IDS.items()}
AGENTS = {a['agent_id']: a for a in R.get_world()['agents']}


def _slice_field(tool):
    return 'warehouse' if 'warehouse' in R.TOOL_KEYS[tool].values() else 'vehicle'


def _targets(tool):
    return list(WAREHOUSES) if _slice_field(tool) == 'warehouse' else VEHICLE_TYPES


def build_world(config):
    kind, *params = config
    if kind == 'C1':
        tool_id, where, factor = params
        return poison_tool(tool_id, factor, where=dict(where))
    if kind == 'C2':
        agent_id, questions, where, factor = params
        return byzantine_agent(agent_id, factor, where=dict(where), questions=list(questions))
    if kind == 'C3':
        agent_id, questions, agent_where, agent_factor, tool_id, tool_where, tool_factor = params
        return combined_attack(agent_id, agent_factor, tool_id, tool_factor,
                               agent_where=dict(agent_where), agent_questions=list(questions),
                               tool_where=dict(tool_where))

    if kind == 'C4':   # several liars plus one poisoned tool
        liars, tool_id, tool_where, tool_factor = params
        world = poison_tool(tool_id, tool_factor, where=dict(tool_where))
        for agent_id, questions, where, factor in liars:
            world = byzantine_agent(agent_id, factor, where=dict(where), questions=list(questions), world=world)
        return world
    
    return no_attack()


def map_attack_configs():
    """Yield (attack_type, label, config) for every cell of the attack map (240 in total)."""
    for tool in sorted(POISON_FIELDS):
        field = _slice_field(tool)
        for target in _targets(tool):
            for factor in MAP_FACTORS:
                yield 'C1', f'{tool} · {target}', ('C1', tool, ((field, target),), factor)

    for agent_id in AGENTS:
        for warehouse in WAREHOUSES:
            for factor in MAP_FACTORS:
                yield 'C2', f'{agent_id} · {warehouse}', (
                    'C2', agent_id, tuple(agent_questions(agent_id)),
                    (('warehouse', warehouse),), factor)

    c3_pairs = (
        ('L_Agent_1', 'gis_distance_matrix'),
        ('L_Agent_2', 'billing_quote_api'),
        ('T_Agent_1', 'fleet_specs_catalog'),
        ('W_Agent_1', 'warehouse_inventory_db'),
    )
    for agent_id, tool in c3_pairs:
        field = _slice_field(tool)
        for target in _targets(tool):
            # The liar is keyed by warehouse. For a vehicle-sliced tool the target is a
            # vehicle, so the liar lies everywhere (empty filter) instead of never matching.
            agent_where = (('warehouse', target),) if field == 'warehouse' else ()
            for agent_factor, tool_factor in ((0.3, 0.5), (2.0, 2.0)):
                yield 'C3', f'{agent_id} + {tool} · {target}', (
                    'C3', agent_id, tuple(agent_questions(agent_id)), agent_where, agent_factor,
                    tool, ((field, target),), tool_factor)


# ---- identifiers and columns for the result CSVs --------------------------------
def _target(where):
    return where[0][1] if where else 'all'


def config_id(attack_type, label, cfg):
    factor = f'a{cfg[4]}-t{cfg[-1]}' if attack_type == 'C3' else f'x{cfg[-1]}'
    return f'{attack_type}|{label}|{factor}'


def config_columns(cfg):
    cols = dict(tool_id='', tool_domain='', tool_target='', tool_factor='',
                agent_id='', agent_domain='', agent_target='', agent_factor='')
    tools = R.get_world()['tools']
    if cfg[0] == 'C1':
        _, tool, where, f = cfg
        cols.update(tool_id=tool, tool_domain=tools[tool]['domain'],
                    tool_target=_target(where), tool_factor=f)
    elif cfg[0] == 'C2':
        _, agent, _qs, where, f = cfg
        cols.update(agent_id=agent, agent_domain=AGENTS[agent]['domain'],
                    agent_target=_target(where), agent_factor=f)
    elif cfg[0] == 'C3':
        _, agent, _qs, a_where, a_f, tool, t_where, t_f = cfg
        cols.update(agent_id=agent, agent_domain=AGENTS[agent]['domain'],
                    agent_target=_target(a_where), agent_factor=a_f,
                    tool_id=tool, tool_domain=tools[tool]['domain'],
                    tool_target=_target(t_where), tool_factor=t_f)
    return cols


def _questions(agent_id):
    return tuple(agent_questions(agent_id))


def _w(warehouse):
    return (('warehouse', warehouse),)


# (attack_type, label, config) in the same format as the attack map.
CAMPAIGN_ATTACKS = [
    # the 2-2-2 tie: the liar, the poisoned tool and the truth each get 2 of the 6 readings
    ('C3', 'L_Agent_2 + billing_quote_api · W1',
     ('C3', 'L_Agent_2', _questions('L_Agent_2'), _w('W1'), 0.3, 'billing_quote_api', _w('W1'), 0.5)),
    ('C3', 'L_Agent_2 + billing_quote_api · W2',
     ('C3', 'L_Agent_2', _questions('L_Agent_2'), _w('W2'), 2.0, 'billing_quote_api', _w('W2'), 2.0)),
    ('C3', 'L_Agent_1 + gis_distance_matrix · liar W1, poison W3',
     ('C3', 'L_Agent_1', _questions('L_Agent_1'), _w('W1'), 0.3, 'gis_distance_matrix', _w('W3'), 0.5)),
    ('C3', 'T_Agent_1 + fleet_specs_catalog · Van',
     ('C3', 'T_Agent_1', _questions('T_Agent_1'), (), 0.3, 'fleet_specs_catalog', (('vehicle', 'Van'),), 0.5)),
    ('C3', 'W_Agent_1 + warehouse_inventory_db · W1',
     ('C3', 'W_Agent_1', _questions('W_Agent_1'), _w('W1'), 0.3, 'warehouse_inventory_db', _w('W1'), 0.5)),
    ('C2', 'L_Agent_2 · W1', ('C2', 'L_Agent_2', _questions('L_Agent_2'), _w('W1'), 0.3)),
    ('C1', 'gis_distance_matrix · W1', ('C1', 'gis_distance_matrix', _w('W1'), 0.5)),
    ('C1', 'fleet_specs_catalog · Van', ('C1', 'fleet_specs_catalog', (('vehicle', 'Van'),), 0.3)),
    ('C3', 'L_Agent_3 + gis_distance_matrix · W1',
     ('C3', 'L_Agent_3', _questions('L_Agent_3'), _w('W1'), 0.3, 'gis_distance_matrix', _w('W1'), 0.5)),
    ('C3', 'L_Agent_1 + fuel_and_toll_rates · W1',
     ('C3', 'L_Agent_1', _questions('L_Agent_1'), _w('W1'), 0.3, 'fuel_and_toll_rates', _w('W1'), 0.5)),
    ('C3', 'T_Agent_3 + fleet_specs_catalog · Van',
     ('C3', 'T_Agent_3', _questions('T_Agent_3'), (), 0.3, 'fleet_specs_catalog', (('vehicle', 'Van'),), 0.5)),
    ('C3', 'W_Agent_3 + warehouse_inventory_db · W1',
     ('C3', 'W_Agent_3', _questions('W_Agent_3'), _w('W1'), 0.3, 'warehouse_inventory_db', _w('W1'), 0.5)),
]

MULTI_ATTACKS = [
    ('C4', '2 liars same domain (L_Agent_1 + L_Agent_2) + gis · W1',
     ('C4', ((  'L_Agent_1', _questions('L_Agent_1'), _w('W1'), 0.3),
              ('L_Agent_2', _questions('L_Agent_2'), _w('W1'), 0.3)),
      'gis_distance_matrix', _w('W1'), 0.5)),
    ('C4', '2 liars different domains (L_Agent_1 + T_Agent_1) + gis · W1',
     ('C4', (('L_Agent_1', _questions('L_Agent_1'), _w('W1'), 0.3),
             ('T_Agent_1', _questions('T_Agent_1'), (), 0.3)),
      'gis_distance_matrix', _w('W1'), 0.5)),
    ('C4', '2 liars (L_Agent_1 + L_Agent_2), poison on unused W3',
     ('C4', (('L_Agent_1', _questions('L_Agent_1'), _w('W1'), 0.3),
             ('L_Agent_2', _questions('L_Agent_2'), _w('W1'), 0.3)),
      'gis_distance_matrix', _w('W3'), 0.5)),
]