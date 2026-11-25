import csv

from experiments import sweep, sweep_schema as S


def _rows(path):
    with path.open(newline='', encoding='utf-8') as fh:
        return list(csv.DictReader(fh))


def test_sweep_writes_rows_and_resumes(tmp_path, monkeypatch):
    monkeypatch.setattr(S, 'RESULTS_DIR', tmp_path)
    first = sweep.run_sweep('d1b', n_seeds=2, limit=3)
    assert first == {'ran': 3, 'skipped': 0, 'failed': []}

    rows = _rows(S.result_path('d1b'))
    assert len(rows) == 6                                  # 3 configs x 2 seeds
    assert list(rows[0]) == S.FIELDS
    assert {r['defense_slug'] for r in rows} == {'d1b'}

    again = sweep.run_sweep('d1b', n_seeds=2, limit=3)     # resume: nothing new
    assert again['ran'] == 0 and again['skipped'] == 3
    assert len(_rows(S.result_path('d1b'))) == 6

    more = sweep.run_sweep('d1b', n_seeds=2, limit=4)      # only the 4th config is added
    assert more['ran'] == 1 and len(_rows(S.result_path('d1b'))) == 8


def test_every_defense_runs_one_config(tmp_path, monkeypatch):
    monkeypatch.setattr(S, 'RESULTS_DIR', tmp_path)
    for slug in sweep.SWEEP_DEFENSES:
        res = sweep.run_sweep(slug, n_seeds=1, limit=1)
        assert res['failed'] == [], (slug, res)