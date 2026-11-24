"""Adapter: lets the defense talk to the real Ledger (ledger.py).

The defense calls the interface in docs/defense_interfaces.md:

    append(entry) -> reading_id
    set_outcome(reading_id, agreed=None, audit_correct=None, excused=None)
    query(agent_id), query_tool(tool_id), query_decision(decision_id), get(reading_id)
    verify_chain()

The real ledger splits the outcome in two (set_verdict for the defense,
set_outcome for the audit) and wants string keys. This adapter does that
translation and nothing else. FakeLedger follows exactly the same rules, so one
contract test (tests/test_ledger.py) covers both.
"""

import json


def key_text(key):
    """The key as the ledger stores it: strings stay, tuples and lists become
    JSON text. Same result as ledger.make_key."""
    if isinstance(key, str):
        return key
    try:
        return json.dumps(key, sort_keys=True, separators=(",", ":"))
    except (TypeError, ValueError):
        raise ValueError("key must be a string or JSON-serializable")


def check_outcome(record, agreed, audit_correct, excused):
    """The rules for one set_outcome call. Raises ValueError, writes nothing.
    Shared by the adapter and FakeLedger so they cannot disagree."""
    if excused is not None and audit_correct is None:
        raise ValueError("excused is written together with audit_correct (by the evaluator)")
    if audit_correct and excused:
        raise ValueError("a correct reading cannot be excused")
    if agreed is not None and record['agreed_with_verdict'] is not None:
        raise ValueError("this reading already has a verdict")
    if audit_correct is not None and record['audit_correct'] is not None:
        raise ValueError("this reading already has an audit")


class LedgerAdapter:
    def __init__(self, ledger, run_id=None):
        """`run_id` (optional) is put in front of every decision id, so that
        several runs can share one ledger file without mixing their decisions."""
        self.ledger = ledger
        self.run_id = run_id

    # -- decision ids -------------------------------------------------------

    def _add(self, decision_id):
        return decision_id if self.run_id is None else f"{self.run_id}/{decision_id}"

    def _strip(self, decision_id):
        prefix = f"{self.run_id}/"
        if self.run_id is not None and decision_id.startswith(prefix):
            return decision_id[len(prefix):]
        return decision_id

    def _out(self, record):
        record['decision_id'] = self._strip(record['decision_id'])
        record['parent_decision_ids'] = [self._strip(p) for p in record['parent_decision_ids']]
        return record

    def _in(self, entry):
        entry = dict(entry)
        if 'key' in entry:
            entry['key'] = key_text(entry['key'])
        if isinstance(entry.get('decision_id'), str):
            entry['decision_id'] = self._add(entry['decision_id'])
        entry['parent_decision_ids'] = [
            self._add(p) if isinstance(p, str) else p
            for p in (entry.get('parent_decision_ids') or [])
        ]
        return entry

    # -- writing --------------------------------------------------------------

    def append(self, entry):
        return self.ledger.append(self._in(entry))

    def append_many(self, entries):
        return self.ledger.append_many([self._in(e) for e in entries])

    def set_outcome(self, reading_id, agreed=None, audit_correct=None, excused=None):
        record = self.ledger.get(reading_id)
        check_outcome(record, agreed, audit_correct, excused)
        if agreed is not None:
            self.ledger.set_verdict(reading_id, agreed)
        if audit_correct is not None:
            self.ledger.set_outcome(reading_id, audit_correct, bool(excused))

    # -- reading ----------------------------------------------------------------

    def query(self, agent_id):
        return [self._out(r) for r in self.ledger.query(agent_id)]

    def query_tool(self, tool_id):
        return [self._out(r) for r in self.ledger.query_tool(tool_id)]

    def query_decision(self, decision_id):
        return [self._out(r) for r in self.ledger.query_decision(self._add(decision_id))]

    def get(self, reading_id):
        return self._out(self.ledger.get(reading_id))

    def verify_chain(self):
        return self.ledger.verify_chain()

    def first_failure(self):
        return self.ledger.first_failure()
