# experiments/sweep_schema.py
from pathlib import Path

SCHEMA = 1
RESULTS_DIR = Path(__file__).resolve().parent.parent / 'results' / 'attack_map'

FIELDS = [
    'schema', 'run_at', 'commit',
    'defense_slug', 'defense', 'request',
    'config_id', 'attack_type', 'target',
    'tool_id', 'tool_domain', 'tool_target', 'tool_factor',
    'agent_id', 'agent_domain', 'agent_target', 'agent_factor',
    'seed', 'fooled', 'plan', 'clean_plan', 'extra_cost', 'wrong', 'decisions',
]

DEFENSE_SLUGS = ['none', 'd1', 'd1b', 'd4base', 'd4plus', 'd4plus_norec']
DEFAULT_SEEDS = {
    'none': 20,    # picks a random agent by design
    'd1': 20,      # random tie-break changes the corrupted-decision count
    'd1b': 5,      # identical across seeds in the test
    'd4base': 5,   # identical across seeds in the test
    'd4plus': 5,   # provisional until it is checked after the decision_id fix
    'd4plus_norec': 5,   # identical across seeds in the test
}


def result_path(slug):
    return RESULTS_DIR / f'{slug}.csv'


def plan_text(plan):
    return 'rejected' if plan is None else f'{plan[0]}|{plan[1]}'