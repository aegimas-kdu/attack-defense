# experiments/checks/check_d4plus.py   usage: python -m experiments.checks.check_d4plus
import sys
from pathlib import Path

from attacks import byzantine_agent, combined_attack, evaluate, no_attack, poison_tool, run_request
from defense.baselines import ReadingVote
from defense.defense import D4Plus
from defense.settings import load_settings
from simulator import registry as R

label = sys.argv[1] if len(sys.argv) > 1 else 'before'
REQUEST = ('Malaria Treatment', 50, 'Muyinga Health Centre')

AGENT_TOOLS = {a['agent_id']: (a['primary_tool'], a['backup_tool']) for a in R.get_world()['agents']}
DEPENDENT_TOOLS = frozenset({
    'fleet_specs_catalog', 'live_gps_telemetry', 'route_eta_calculator',
    'gis_distance_matrix', 'fuel_and_toll_rates', 'billing_quote_api'})


def d4plus(s):
    return D4Plus(settings=load_settings(), seed=s, agent_tools=AGENT_TOOLS, dependent_tools=DEPENDENT_TOOLS)


def d1b(s):  # control: does not use pending, so its numbers must NOT change
    return ReadingVote(settings=load_settings(), seed=s)


CONFIGS = {
    'C0 none': lambda: no_attack(),
    'C1 gis x0.5 W3': lambda: poison_tool('gis_distance_matrix', 0.5, where={'warehouse': 'W3'}),
    'C1 gis x0.5 all': lambda: poison_tool('gis_distance_matrix', 0.5),
    'C2 LA1 x0.3 W1': lambda: byzantine_agent('L_Agent_1', 0.3, where={'warehouse': 'W1'}),
    'C3 split (LA1 W1, gis W3)': lambda: combined_attack(
        'L_Agent_1', 0.3, 'gis_distance_matrix', 0.5,
        agent_where={'warehouse': 'W1'}, tool_where={'warehouse': 'W3'}),
    'C3 same (LA1 W1, gis W1)': lambda: combined_attack(
        'L_Agent_1', 0.3, 'gis_distance_matrix', 0.5,
        agent_where={'warehouse': 'W1'}, tool_where={'warehouse': 'W1'}),
    'C3 transport (TA1 + fleet Van)': lambda: combined_attack(
        'T_Agent_1', 0.3, 'fleet_specs_catalog', 0.5, tool_where={'vehicle': 'Van'}),
}

lines = [f'# {label}']
for cname, make_world in CONFIGS.items():
    world = make_world()
    for dname, make in (('d4plus', d4plus), ('d1b', d1b)):
        r = evaluate(world, make, REQUEST, range(3))
        lines.append(f"{cname:32} {dname:7} success={r['success_rate']:.3f} "
                     f"corruption={r['corruption_rate']:.4f} extra={r['avg_extra_cost']}")

_, ch = run_request(CONFIGS['C0 none'](), d4plus(0), REQUEST)
ids = {d['decision_id'] for d in ch.real_defense_decisions}
lines.append(f"decisions={len(ch.real_defense_decisions)} distinct_ids={len(ids)}")

d = d4plus(0)
run_request(CONFIGS['C3 split (LA1 W1, gis W3)'](), d, REQUEST)
lines.append(f"agent_seen={dict(sorted(d.memory.agent_seen.items()))}")
lines.append(f"agent_bad={dict(sorted(d.memory.agent_bad.items()))}")
lines.append(f"tool_seen={dict(sorted(d.memory.tool_seen.items()))}")
lines.append(f"tool_wrong={dict(sorted(d.memory.tool_wrong.items()))}")
lines.append(f"ledger_entries={len(d.ledger.entries)} "
             f"with_verdict={sum(e['agreed_with_verdict'] is not None for e in d.ledger.entries)}")

out = Path(__file__).resolve().parents[2] / 'results' / 'attacks' / f'd4plus_{label}.txt'
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text('\n'.join(lines) + '\n', encoding='utf-8')
print('\n'.join(lines))