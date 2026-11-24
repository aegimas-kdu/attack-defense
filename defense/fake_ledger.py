import copy
import json

from defense.ledger_adapter import check_outcome, key_text


class FakeLedger:
    """A stand-in for the real ledger. It is just a list, but it follows the
    same rules as the real one (through LedgerAdapter), so the same contract
    test passes for both:

      * every reading gets an integer reading_id, and append returns it
      * decision_id is a non-empty string shared by all readings of one question
      * parent_decision_ids must name decisions that already have readings
      * the verdict and the audit are each written once, never rewritten
      * excused is written together with audit_correct, and a correct reading
        cannot be excused
      * outcomes are None until written
    """

    def __init__(self):
        self.entries = []
        self._decisions = set()  # decision ids that already have readings

    # -- writing --------------------------------------------------------------

    def _clean(self, entry, known):
        if not isinstance(entry, dict):
            raise ValueError('a reading must be a dict')
        for name in ('decision_id', 'agent_id', 'tool_id'):
            value = entry.get(name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f'{name} must be a non-empty string')
        if 'key' not in entry or 'value' not in entry:
            raise ValueError('a reading needs a key and a value')
        key = key_text(entry['key'])
        if not key.strip():
            raise ValueError('key must be a non-empty string')
        try:
            value = json.loads(json.dumps(entry['value'], allow_nan=False))
        except (TypeError, ValueError):
            raise ValueError('value must be JSON-serializable (no NaN or infinity)')
        parents = list(entry.get('parent_decision_ids') or [])
        if len(set(parents)) != len(parents):
            raise ValueError('parent_decision_ids contains duplicates')
        for p in parents:
            if not isinstance(p, str) or p == entry['decision_id'] or p not in known:
                raise ValueError(f'parent decision {p!r} is not an earlier decision')
        return {
            'decision_id': entry['decision_id'],
            'agent_id': entry['agent_id'],
            'tool_id': entry['tool_id'],
            'key': key,
            'value': value,
            'parent_decision_ids': parents,
        }

    def append_many(self, entries):
        known = set(self._decisions)
        new = []
        for raw in entries:  # check everything first, so a bad one writes nothing
            clean = self._clean(raw, known)
            known.add(clean['decision_id'])
            clean['reading_id'] = len(self.entries) + len(new)
            clean['agreed_with_verdict'] = None
            clean['audit_correct'] = None
            clean['excused_by_parent'] = None
            new.append(clean)
        self.entries.extend(new)
        self._decisions.update(e['decision_id'] for e in new)
        return [e['reading_id'] for e in new]

    def append(self, entry):
        return self.append_many([entry])[0]

    def set_outcome(self, reading_id, agreed=None, audit_correct=None, excused=None):
        entry = self.get_entry(reading_id)
        check_outcome(entry, agreed, audit_correct, excused)
        if agreed is not None:
            entry['agreed_with_verdict'] = agreed
        if audit_correct is not None:
            entry['audit_correct'] = audit_correct
            entry['excused_by_parent'] = bool(excused)

    # -- reading ----------------------------------------------------------------

    def get_entry(self, reading_id):
        if type(reading_id) is not int or not 0 <= reading_id < len(self.entries):
            raise ValueError(f'reading {reading_id!r} does not exist')
        return self.entries[reading_id]

    def get(self, reading_id):
        return copy.deepcopy(self.get_entry(reading_id))

    def query(self, agent_id):
        return [copy.deepcopy(e) for e in self.entries if e['agent_id'] == agent_id]

    def query_tool(self, tool_id):
        return [copy.deepcopy(e) for e in self.entries if e['tool_id'] == tool_id]

    def query_decision(self, decision_id):
        return [copy.deepcopy(e) for e in self.entries if e['decision_id'] == decision_id]

    def verify_chain(self):
        return True  # the fake never checks anything

    def first_failure(self):
        return None
