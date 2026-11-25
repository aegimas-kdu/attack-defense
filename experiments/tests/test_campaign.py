from attacks import combined_attack, no_attack
from attacks.experiment import run_campaign
from experiments.map_configs import D4PLUS_KWARGS
from experiments.sweep import REQUEST
from defense.baselines import ReadingVote
from defense.defense import D4Plus
from defense.settings import load_settings
from simulator.nodefense import NoDefense

WORLD = combined_attack('L_Agent_2', 0.3, 'billing_quote_api', 0.5,
                        agent_where={'warehouse': 'W1'}, tool_where={'warehouse': 'W1'})
d4 = lambda s: D4Plus(settings=load_settings(), seed=s, **D4PLUS_KWARGS)


def test_one_row_per_request_with_expected_fields():
    rows = run_campaign(WORLD, d4, REQUEST, n_requests=2)
    assert [r['request'] for r in rows] == [1, 2]
    assert set(rows[0]) == {'request', 'wrong', 'decisions', 'fooled', 'audited',
                            'honest_quarantined', 'clean_tools_flagged', 'liar_quarantined'}
    assert rows[0]['decisions'] == 39


def test_same_seed_same_result():
    a = run_campaign(WORLD, d4, REQUEST, n_requests=2, audit_rate=0.3, seed=1)
    b = run_campaign(WORLD, d4, REQUEST, n_requests=2, audit_rate=0.3, seed=1)
    assert a == b


def test_audits_only_happen_for_defenses_that_learn():
    assert all(r['audited'] == 0 for r in run_campaign(WORLD, d4, REQUEST, 2, audit_rate=0.0))
    assert all(r['audited'] == 39 for r in run_campaign(WORLD, d4, REQUEST, 2, audit_rate=1.0))
    rv = lambda s: ReadingVote(settings=load_settings(), seed=s)
    assert all(r['audited'] == 0 for r in run_campaign(WORLD, rv, REQUEST, 2, audit_rate=1.0))


def test_no_defense_and_no_attack_work():
    nd = lambda s: NoDefense(seed=s)
    assert len(run_campaign(no_attack(), nd, REQUEST, n_requests=2)) == 2
    assert all(r['audited'] == 0 for r in run_campaign(no_attack(), nd, REQUEST, 2, audit_rate=1.0))