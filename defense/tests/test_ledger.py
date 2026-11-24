"""The ledger contract. check_ledger works for ANY ledger that follows
docs/defense_interfaces.md: FakeLedger, and the real Ledger behind LedgerAdapter."""

import pytest

from defense.fake_ledger import FakeLedger
from defense.ledger_adapter import LedgerAdapter


def make_entry(agent_id, tool_id, value, decision_id='1:dist', **extra):
    entry = {'decision_id': decision_id, 'agent_id': agent_id, 'tool_id': tool_id,
             'key': ('W1', 'H1'), 'value': value}
    entry.update(extra)
    return entry


def check_ledger(ledger):
    # append returns an integer reading_id, one per reading
    id_a = ledger.append(make_entry('LA1', 'L1', 120))
    id_b = ledger.append(make_entry('LA2', 'L2', 140))
    id_c = ledger.append(make_entry('TA1', 'T1', 120, decision_id='1:time'))
    assert all(type(i) is int for i in (id_a, id_b, id_c))
    assert len({id_a, id_b, id_c}) == 3

    # a fresh record has the ten fields, with every outcome still unwritten
    fresh = ledger.query('LA1')[0]
    assert set(fresh) == {'reading_id', 'decision_id', 'agent_id', 'tool_id', 'key', 'value',
                          'parent_decision_ids', 'agreed_with_verdict', 'audit_correct',
                          'excused_by_parent'}
    assert fresh['reading_id'] == id_a
    assert fresh['decision_id'] == '1:dist'
    assert fresh['key'] == '["W1","H1"]'  # tuples are stored as JSON text
    assert fresh['parent_decision_ids'] == []
    assert fresh['agreed_with_verdict'] is None
    assert fresh['audit_correct'] is None
    assert fresh['excused_by_parent'] is None

    # query returns only that agent's readings, and keeps the tool id and value
    assert len(ledger.query('LA1')) == 1
    assert ledger.query('LA1')[0]['tool_id'] == 'L1'
    assert ledger.query('LA2')[0]['value'] == 140
    assert ledger.query('LA3') == []
    assert len(ledger.query_tool('L1')) == 1
    assert ledger.query_tool('L9') == []

    # query_decision returns every reading behind a decision
    assert len(ledger.query_decision('1:dist')) == 2
    assert len(ledger.query_decision('1:time')) == 1
    assert ledger.query_decision('9:none') == []

    # get returns one reading by id, and refuses an unknown id
    assert ledger.get(id_a)['value'] == 120
    with pytest.raises(ValueError):
        ledger.get(999)

    # the verdict and the audit are independent, in either order
    ledger.set_outcome(id_a, agreed=True)
    entry = ledger.get(id_a)
    assert entry['agreed_with_verdict'] is True
    assert entry['audit_correct'] is None
    ledger.set_outcome(id_a, audit_correct=False)
    entry = ledger.get(id_a)
    assert entry['agreed_with_verdict'] is True
    assert entry['audit_correct'] is False
    assert entry['excused_by_parent'] is False  # written with the audit

    ledger.set_outcome(id_b, audit_correct=True)
    ledger.set_outcome(id_b, agreed=False)
    entry = ledger.get(id_b)
    assert entry['audit_correct'] is True
    assert entry['agreed_with_verdict'] is False

    # each outcome is written once and never rewritten
    with pytest.raises(ValueError):
        ledger.set_outcome(id_a, agreed=False)
    with pytest.raises(ValueError):
        ledger.set_outcome(id_a, audit_correct=True)
    assert ledger.get(id_a)['agreed_with_verdict'] is True
    assert ledger.get(id_a)['audit_correct'] is False

    # excused comes with the audit, never alone, and only for a wrong reading
    with pytest.raises(ValueError):
        ledger.set_outcome(id_c, excused=True)
    with pytest.raises(ValueError):
        ledger.set_outcome(id_c, audit_correct=True, excused=True)
    assert ledger.get(id_c)['audit_correct'] is None  # failed calls wrote nothing
    ledger.set_outcome(id_c, audit_correct=False, excused=True)
    assert ledger.get(id_c)['excused_by_parent'] is True
    assert ledger.get(id_b)['agreed_with_verdict'] is False  # other readings untouched

    # a failed call writes nothing at all, not even its valid half
    id_d = ledger.append(make_entry('LA3', 'L3', 120))
    with pytest.raises(ValueError):
        ledger.set_outcome(id_d, agreed=True, audit_correct=True, excused=True)
    assert ledger.get(id_d)['agreed_with_verdict'] is None

    # parent decisions must already exist, and be listed once
    before = len(ledger.query_decision('1:time'))
    ledger.append(make_entry('TA2', 'T2', 120, decision_id='1:time', parent_decision_ids=['1:dist']))
    assert ledger.query('TA2')[0]['parent_decision_ids'] == ['1:dist']
    with pytest.raises(ValueError):
        ledger.append(make_entry('TA3', 'T3', 120, decision_id='1:time', parent_decision_ids=['7:dist']))
    with pytest.raises(ValueError):
        ledger.append(make_entry('TA3', 'T3', 120, decision_id='1:time',
                                 parent_decision_ids=['1:dist', '1:dist']))
    assert len(ledger.query_decision('1:time')) == before + 1  # only TA2 was written

    # bad readings are rejected, and append_many writes all or nothing
    with pytest.raises(ValueError):
        ledger.append({'decision_id': '2:dist', 'tool_id': 'L1', 'key': ('W1', 'H1'), 'value': 1})
    with pytest.raises(ValueError):
        ledger.append(make_entry('LA1', 'L1', float('nan'), decision_id='2:dist'))
    with pytest.raises(ValueError):
        ledger.append_many([make_entry('LA1', 'L1', 5, decision_id='3:dist'),
                            make_entry('LA2', 'L2', 5, decision_id='')])
    assert ledger.query_decision('3:dist') == []
    ids = ledger.append_many([make_entry('LA1', 'L1', 5, decision_id='3:dist'),
                              make_entry('LA2', 'L2', 5, decision_id='3:dist')])
    assert len(ids) == 2 and len(ledger.query_decision('3:dist')) == 2

    # the ledger keeps its own copy of what it was given
    original = make_entry('LA3', 'L3', 120, decision_id='4:dist')
    ledger.append(original)
    original['value'] = 999
    assert ledger.query_decision('4:dist')[0]['value'] == 120
    returned = ledger.query_decision('4:dist')[0]
    returned['value'] = 555
    assert ledger.query_decision('4:dist')[0]['value'] == 120

    assert ledger.verify_chain() is True


def test_fake_ledger():
    check_ledger(FakeLedger())


def test_real_ledger_through_the_adapter(tmp_path):
    ledger_module = pytest.importorskip('ledger')
    check_ledger(LedgerAdapter(ledger_module.Ledger(tmp_path / 'ledger.jsonl')))
