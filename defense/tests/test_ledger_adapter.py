import pytest

from defense.fake_ledger import FakeLedger
from defense.ledger_adapter import LedgerAdapter, check_outcome, key_text

ledger_module = pytest.importorskip('ledger')


def entry(agent, tool, value, decision_id='1:dist', **extra):
    out = {'decision_id': decision_id, 'agent_id': agent, 'tool_id': tool,
           'key': ('W1', 'H2'), 'value': value}
    out.update(extra)
    return out


def test_key_text_matches_the_ledgers_own_key():
    assert key_text(('W1', 'H2')) == ledger_module.make_key(('W1', 'H2')) == '["W1","H2"]'
    assert key_text('already text') == 'already text'
    assert key_text(['W1', 'H2']) == key_text(('W1', 'H2'))


def test_key_text_rejects_things_that_are_not_json():
    with pytest.raises(ValueError):
        key_text({1, 2})


def test_the_adapter_writes_the_verdict_and_the_audit_as_separate_ledger_entries(tmp_path):
    real = ledger_module.Ledger(tmp_path / 'l.jsonl')
    adapter = LedgerAdapter(real)
    rid = adapter.append(entry('LA1', 'L1', 120))

    adapter.set_outcome(rid, agreed=True)
    adapter.set_outcome(rid, audit_correct=False, excused=True)

    kinds = [e['kind'] for e in real._entries]
    assert kinds == ['reading', 'verdict', 'audit']
    assert adapter.get(rid)['agreed_with_verdict'] is True
    assert adapter.get(rid)['excused_by_parent'] is True
    assert adapter.verify_chain() is True


def test_a_rejected_outcome_writes_nothing_even_for_its_valid_half(tmp_path):
    real = ledger_module.Ledger(tmp_path / 'l.jsonl')
    adapter = LedgerAdapter(real)
    rid = adapter.append(entry('LA1', 'L1', 120))

    with pytest.raises(ValueError):
        adapter.set_outcome(rid, agreed=True, audit_correct=True, excused=True)

    assert [e['kind'] for e in real._entries] == ['reading']


def test_run_ids_keep_runs_apart_in_one_ledger_file(tmp_path):
    real = ledger_module.Ledger(tmp_path / 'l.jsonl')
    run_a = LedgerAdapter(real, run_id='A')
    run_b = LedgerAdapter(real, run_id='B')

    run_a.append(entry('LA1', 'L1', 100))
    run_b.append(entry('LA1', 'L1', 200))
    run_b.append(entry('TA1', 'T1', 200, decision_id='1:time', parent_decision_ids=['1:dist']))

    assert [r['value'] for r in run_a.query_decision('1:dist')] == [100]
    assert [r['value'] for r in run_b.query_decision('1:dist')] == [200]
    # the prefix never leaks back out
    child = run_b.query_decision('1:time')[0]
    assert child['decision_id'] == '1:time'
    assert child['parent_decision_ids'] == ['1:dist']


def test_fake_ledger_and_adapter_give_the_same_records(tmp_path):
    fake = FakeLedger()
    real = LedgerAdapter(ledger_module.Ledger(tmp_path / 'l.jsonl'))
    for ledger in (fake, real):
        a = ledger.append(entry('LA1', 'L1', 120))
        ledger.append(entry('LA2', 'L2', 120))
        ledger.append(entry('TA1', 'T1', 120, decision_id='1:time', parent_decision_ids=['1:dist']))
        ledger.set_outcome(a, agreed=True)
        ledger.set_outcome(a, audit_correct=True)

    assert fake.query_decision('1:dist') == real.query_decision('1:dist')
    assert fake.query_decision('1:time') == real.query_decision('1:time')


def test_check_outcome_rules():
    record = {'agreed_with_verdict': None, 'audit_correct': None}
    check_outcome(record, True, None, None)
    check_outcome(record, None, False, True)
    with pytest.raises(ValueError):
        check_outcome(record, None, None, True)
    with pytest.raises(ValueError):
        check_outcome(record, None, True, True)
    with pytest.raises(ValueError):
        check_outcome({'agreed_with_verdict': True, 'audit_correct': None}, False, None, None)


def test_d4base_gives_identical_results_with_the_fake_and_the_real_ledger(tmp_path):
    from defense.defense import D4Base
    from defense.evaluate import run_world
    from defense.fake_claims import World
    from defense.settings import load_settings

    settings = load_settings(n_missions=40)

    def run(ledger):
        world = World(3, 'scattered', 'LA3', settings=settings)
        defense = D4Base(settings=settings, seed=3, ledger=ledger)
        return run_world(world, defense), defense

    fake_result, _ = run(FakeLedger())
    real = ledger_module.Ledger(tmp_path / 'run.jsonl')
    real_result, defense = run(LedgerAdapter(real, run_id='S3-seed3'))

    assert real_result == fake_result
    assert real.verify_chain() is True
    readings = [e for e in real._entries if e['kind'] == 'reading']
    verdicts = [e for e in real._entries if e['kind'] == 'verdict']
    assert len(readings) == 40 * 12          # one entry per reading
    assert 0 < len(verdicts) <= len(readings)  # only learned decisions get a verdict
