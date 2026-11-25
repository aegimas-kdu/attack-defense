from pathlib import Path

SCHEMA = 1
RESULTS_DIR = Path(__file__).resolve().parent.parent / 'results' / 'campaign'
N_REQUESTS = 30
DEFAULT_SEEDS = 20
AUDIT_RATES = [0.0, 0.1, 0.3, 1.0]
# Only these defenses do anything with an audit; for the others one rate is enough.
LEARNS_FROM_AUDITS = {'d4base', 'd4plus', 'd4plus_norec'}

FIELDS = [
    'schema', 'run_at', 'commit', 'defense_slug', 'defense', 'request',
    'campaign_id', 'attack_type', 'target',
    'tool_id', 'tool_domain', 'tool_target', 'tool_factor',
    'agent_id', 'agent_domain', 'agent_target', 'agent_factor',
    'audit_rate', 'seed', 'request_no',
    'wrong', 'decisions', 'fooled', 'audited',
    'honest_quarantined', 'clean_tools_flagged', 'liar_quarantined',
]


def result_path(slug):
    return RESULTS_DIR / f'{slug}.csv'


def rates_for(slug):
    return AUDIT_RATES if slug in LEARNS_FROM_AUDITS else [0.0]