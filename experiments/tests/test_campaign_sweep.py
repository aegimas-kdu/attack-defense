import csv

from experiments import campaign, campaign_schema as C
from experiments import map_configs as M


def test_eight_attacks_are_unique_and_build_the_right_worlds():
    ids = [M.config_id(t, label, cfg) for t, label, cfg in M.CAMPAIGN_ATTACKS]
    assert len(ids) == 12 and len(set(ids)) == 12
    for t, _, cfg in M.CAMPAIGN_ATTACKS:
        world = M.build_world(cfg)
        assert bool(world['attack']['poisoned']) == (t in ('C1', 'C3'))
        assert bool(world['attack']['liars']) == (t in ('C2', 'C3'))


def test_audit_rates_per_defense():
    assert C.rates_for('d1b') == [0.0] and C.rates_for('none') == [0.0]
    assert C.rates_for('d4plus') == C.AUDIT_RATES


def test_campaign_sweep_writes_and_resumes(tmp_path, monkeypatch):
    monkeypatch.setattr(C, 'RESULTS_DIR', tmp_path)
    first = campaign.run_campaigns('d4plus', n_seeds=2, n_requests=2, limit=2)
    assert first == {'ran': 2, 'skipped': 0, 'failed': []}
    with C.result_path('d4plus').open(newline='', encoding='utf-8') as fh:
        rows = list(csv.DictReader(fh))
    assert len(rows) == 8                        # 2 units x 2 seeds x 2 requests
    assert list(rows[0]) == C.FIELDS
    again = campaign.run_campaigns('d4plus', n_seeds=2, n_requests=2, limit=2)
    assert again['ran'] == 0 and again['skipped'] == 2


def test_every_defense_runs_one_unit(tmp_path, monkeypatch):
    monkeypatch.setattr(C, 'RESULTS_DIR', tmp_path)
    for slug in campaign.SWEEP_DEFENSES:
        res = campaign.run_campaigns(slug, n_seeds=1, n_requests=1, limit=1)
        assert res['failed'] == [], (slug, res)