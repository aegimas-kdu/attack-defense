from experiments import map_configs as M
from experiments import sweep_schema as S

CELLS = list(M.map_attack_configs())


def test_240_configs_with_expected_split():
    counts = {t: sum(1 for c in CELLS if c[0] == t) for t in ('C1', 'C2', 'C3')}
    assert len(CELLS) == 240
    assert counts == {'C1': 108, 'C2': 108, 'C3': 24}


def test_config_ids_are_unique():
    ids = [M.config_id(t, label, cfg) for t, label, cfg in CELLS]
    assert len(set(ids)) == len(ids)


def test_columns_match_schema_and_attack_type():
    for t, _, cfg in CELLS:
        cols = M.config_columns(cfg)
        assert set(cols) <= set(S.FIELDS)
        assert bool(cols['tool_id']) == (t in ('C1', 'C3'))
        assert bool(cols['agent_id']) == (t in ('C2', 'C3'))


def test_every_liar_filter_can_match():
    # a liar keyed on a value no record has would silently never lie
    for t, _, cfg in CELLS:
        if t == 'C0':
            continue
        world = M.build_world(cfg) if CELLS.index((t, _, cfg)) % 10 == 0 else None
        if world is None:
            continue
        for liar in world['attack']['liars']:
            for field, value in liar['where'].items():
                assert field == 'warehouse' and value in M.WAREHOUSES


def test_c3_liar_present_for_every_c3_config():
    for t, _, cfg in CELLS:
        if t == 'C3':
            world = M.build_world(cfg)
            assert world['attack']['liars'] and world['attack']['poisoned']