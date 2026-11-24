import json

import pytest

ledger_module = pytest.importorskip('ledger')
Ledger = ledger_module.Ledger


def reading(agent='LA1', tool='L1', value=120, decision_id='1:dist', **extra):
    out = {'decision_id': decision_id, 'agent_id': agent, 'tool_id': tool,
           'key': '["W1","H1"]', 'value': value}
    out.update(extra)
    return out


@pytest.fixture
def ledger(tmp_path):
    return Ledger(tmp_path / 'ledger.jsonl')


def test_append_returns_the_reading_id_which_is_the_chain_position(ledger):
    first = ledger.append(reading())
    second = ledger.append(reading('LA2', 'L2'))
    ledger.set_verdict(first, True)
    third = ledger.append(reading('LA3', 'L3'))

    assert (first, second) == (0, 1)
    assert third == 3  # the verdict took position 2
    assert ledger.get(third)['reading_id'] == 3


def test_decision_id_groups_the_readings_of_one_question(ledger):
    ledger.append(reading('LA1', 'L1'))
    ledger.append(reading('LA2', 'L2'))
    ledger.append(reading('TA1', 'T1', decision_id='1:time', parent_decision_ids=['1:dist']))

    assert [r['agent_id'] for r in ledger.query_decision('1:dist')] == ['LA1', 'LA2']
    assert len(ledger.query_decision('1:time')) == 1
    assert ledger.query_decision('nothing') == []


def test_decision_id_is_required_and_must_be_text(ledger):
    for bad in (None, '', '   ', 17):
        with pytest.raises(ValueError):
            ledger.append(reading(decision_id=bad))
    assert ledger.verify_chain() is True
    assert ledger.query('LA1') == []


def test_parents_must_be_earlier_decisions(ledger):
    with pytest.raises(ValueError):
        ledger.append(reading(decision_id='1:time', parent_decision_ids=['1:dist']))
    ledger.append(reading())
    with pytest.raises(ValueError):
        ledger.append(reading(decision_id='1:dist', parent_decision_ids=['1:dist']))
    with pytest.raises(ValueError):
        ledger.append(reading(decision_id='1:time', parent_decision_ids=[0]))


def test_a_parent_can_come_earlier_in_the_same_batch(ledger):
    ids = ledger.append_many([
        reading('LA1', 'L1'),
        reading('TA1', 'T1', decision_id='1:time', parent_decision_ids=['1:dist']),
    ])
    assert ids == [0, 1]


def test_keys_must_be_text_but_a_task_dict_is_turned_into_one(ledger):
    with pytest.raises(ValueError):
        ledger.append(reading(key=('W1', 'H1')))
    rid = ledger.append({'decision_id': '1:dist', 'agent': 'LA1', 'source': 'L1',
                         'answer': 5, 'task': {'b': 1, 'a': 2}})
    assert ledger.get(rid)['key'] == '{"a":2,"b":1}'


def test_verdict_and_audit_are_written_once_and_separately(ledger):
    rid = ledger.append(reading())

    ledger.set_verdict(rid, True)
    ledger.set_outcome(rid, False, excused_by_parent=True)

    record = ledger.get(rid)
    assert record['agreed_with_verdict'] is True
    assert record['audit_correct'] is False
    assert record['excused_by_parent'] is True
    with pytest.raises(ValueError):
        ledger.set_verdict(rid, False)
    with pytest.raises(ValueError):
        ledger.set_outcome(rid, True)
    with pytest.raises(ValueError):
        ledger.set_verdict(99, True)


def test_a_correct_reading_cannot_be_excused(ledger):
    rid = ledger.append(reading())
    with pytest.raises(ValueError):
        ledger.set_outcome(rid, True, excused_by_parent=True)
    assert ledger.get(rid)['audit_correct'] is None


def test_records_have_ten_fields_and_are_copies(ledger):
    rid = ledger.append(reading(value=[1, 2]))
    record = ledger.get(rid)

    assert len(record) == 10 and 'reading_id' in record
    record['value'].append(3)
    assert ledger.get(rid)['value'] == [1, 2]


def test_a_new_ledger_object_reads_the_same_file(tmp_path):
    path = tmp_path / 'ledger.jsonl'
    first = Ledger(path)
    rid = first.append(reading())
    first.set_verdict(rid, True)

    again = Ledger(path)

    assert again.get(rid)['agreed_with_verdict'] is True
    assert again.query_decision('1:dist') == first.query_decision('1:dist')


def test_changing_a_stored_value_breaks_the_chain(tmp_path):
    path = tmp_path / 'ledger.jsonl'
    ledger = Ledger(path)
    ledger.append(reading())
    ledger.append(reading('LA2', 'L2'))
    ledger.append(reading('LA3', 'L3'))
    assert ledger.verify_chain() is True

    lines = path.read_text().splitlines()
    row = json.loads(lines[1])
    row['value'] = 999
    lines[1] = json.dumps(row)
    path.write_text('\n'.join(lines) + '\n')

    assert ledger.verify_chain() is False
    assert ledger.first_failure() == 1
    with pytest.raises(ledger_module.LedgerTamperedError):
        ledger.query('LA1')


def test_deleting_an_entry_breaks_the_chain(tmp_path):
    path = tmp_path / 'ledger.jsonl'
    ledger = Ledger(path)
    for agent in ('LA1', 'LA2', 'LA3'):
        ledger.append(reading(agent, 'L1'))
    lines = path.read_text().splitlines()
    path.write_text('\n'.join([lines[0], lines[2]]) + '\n')

    assert ledger.verify_chain() is False


def test_the_chain_still_verifies_after_outcomes(ledger):
    rid = ledger.append(reading())
    ledger.set_verdict(rid, True)
    ledger.set_outcome(rid, True)

    assert ledger.verify_chain() is True


def test_a_file_in_the_old_format_is_refused(tmp_path):
    path = tmp_path / 'old.jsonl'
    entry = {'id': 0, 'time': 'x', 'kind': 'reading', 'decision_id': 0, 'agent_id': 'A',
             'tool_id': 'T', 'key': 'k', 'value': 1, 'parent_decision_ids': [], 'ref': None,
             'agreed_with_verdict': None, 'audit_correct': None, 'excused_by_parent': None,
             'prev_hash': ledger_module.GENESIS}
    entry['hash'] = ledger_module._hash(entry)
    path.write_text(json.dumps(entry) + '\n')

    with pytest.raises(ValueError, match='older format'):
        Ledger(path).query('A')


def test_module_level_functions_follow_ledger_file(tmp_path, monkeypatch):
    monkeypatch.setattr(ledger_module, 'LEDGER_FILE', tmp_path / 'default.jsonl')
    monkeypatch.setattr(ledger_module, '_default', None)

    rid = ledger_module.append(reading())
    ledger_module.set_verdict(rid, True)

    assert ledger_module.get(rid)['agreed_with_verdict'] is True
    assert len(ledger_module.query_decision('1:dist')) == 1
    assert len(ledger_module.query_tool('L1')) == 1
    assert ledger_module.verify_chain() is True


def test_strict_mode_notices_a_change_made_behind_its_back(tmp_path):
    path = tmp_path / 'ledger.jsonl'
    strict = Ledger(path, strict=True)
    strict.append(reading())
    Ledger(path).append(reading('LA2', 'L2'))

    assert len(strict.query_decision('1:dist')) == 2
