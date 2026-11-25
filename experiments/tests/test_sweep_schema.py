# attacks/tests/test_sweep_schema.py
import csv
import pandas as pd
from experiments import sweep_schema as S


def test_row_roundtrip(tmp_path, monkeypatch):
    monkeypatch.setattr(S, 'RESULTS_DIR', tmp_path)
    path = S.result_path('d1')
    row = {f: '' for f in S.FIELDS}
    row.update(schema=S.SCHEMA, defense_slug='d1', attack_type='C1',
               seed=0, fooled=1, wrong=3, decisions=40, extra_cost=130)
    with path.open('w', newline='', encoding='utf-8') as fh:
        w = csv.DictWriter(fh, fieldnames=S.FIELDS)
        w.writeheader()
        w.writerow(row)
    df = pd.read_csv(path)
    assert list(df.columns) == S.FIELDS
    assert df.loc[0, 'fooled'] == 1
    assert pd.isna(df.loc[0, 'agent_id'])   # empty cell reads back as NaN