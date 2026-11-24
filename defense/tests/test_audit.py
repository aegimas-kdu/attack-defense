from defense.defense import D4Base
from defense.settings import load_settings


def claim(agent, t1, v1, t2, v2, inputs=None):
    return {'mission_id': 1, 'question': 'dist', 'key': ('W1', 'H1'), 'agent_id': agent,
            'domain': 'x', 'answer': v1, 'inputs': inputs or {},
            'readings': [{'tool_id': t1, 'value': v1}, {'tool_id': t2, 'value': v2}]}


# Three-way tie: A is right on X and poisoned on Z, B lies, C is right on Y and poisoned on Z.
TIE = [claim('A', 'X', 100, 'Z', 140), claim('B', 'Y', 70, 'X', 70), claim('C', 'Z', 140, 'Y', 100)]
CLEAN = [claim('A', 'X', 100, 'Z', 100), claim('B', 'Y', 100, 'X', 100), claim('C', 'Z', 100, 'Y', 100)]


def decide(claims):
    d = D4Base(settings=load_settings(), seed=0)
    dec = d.decide('dist', ('W1', 'H1'), ['A', 'B', 'C'], lambda ids: [c for c in claims if c['agent_id'] in ids])
    return d, dec


def test_vote_alone_learns_nothing_from_a_tie():
    d, _ = decide(TIE)
    assert not d.memory.agent_seen


def test_audit_blames_the_liar_and_the_poisoned_tool():
    d, dec = decide(TIE)
    assert d.learn_audit(dec['decision_id'], 100) is True
    assert d.memory.agent_bad['B'] == 1
    assert d.memory.agent_bad['A'] == 0 and d.memory.agent_bad['C'] == 0
    assert d.memory.tool_wrong['Z'] == 1


def test_audit_writes_audit_correct_to_every_ledger_entry():
    d, dec = decide(TIE)
    d.learn_audit(dec['decision_id'], 100)
    assert all(e['audit_correct'] is not None for e in d.ledger.entries)
    assert sum(e['audit_correct'] for e in d.ledger.entries) == 2   # the two right readings


def test_a_decision_is_audited_once():
    d, dec = decide(TIE)
    d.learn_audit(dec['decision_id'], 100)
    assert d.learn_audit(dec['decision_id'], 100) is False
    assert d.memory.agent_seen['B'] == 1


def test_no_double_counting_when_the_vote_already_learned_it():
    d, dec = decide(CLEAN)
    assert d.memory.agent_seen['A'] == 1
    d.learn_audit(dec['decision_id'], 100)
    assert d.memory.agent_seen['A'] == 1
    assert all(e['audit_correct'] for e in d.ledger.entries)


def test_unknown_decision_is_ignored():
    d, _ = decide(CLEAN)
    assert d.learn_audit('nope', 5) is False