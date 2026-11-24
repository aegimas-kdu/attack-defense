"""Run relief requests on an attacked world and measure what the attack did.

This module plays the evaluator: it may read truth.py and world['attack']. The defense never sees either.

Metrics (per defense, over many seeds):
  success_rate     share of runs where the chosen plan differs from the clean plan
  corruption_rate  share of the defense's decisions that differ from the truth
  avg_extra_cost   mean extra REAL cost the NGO pays, over the runs where the plan changed
"""
import random

from collections import Counter

from attacks.c0_no_attack import no_attack
from attacks.c2_byzantine_agent import lie
from defense.baselines import MajorityVote
from defense.settings import load_settings
from simulator import truth as T
from simulator.agents.coordinator import AgentCoordinator
from simulator.defense import MajorityVoteDefense
from simulator.participants.hospital import find_camp
from simulator.world_ids import WAREHOUSE_IDS


class AttackedChannel:
    """Sits between agents and a defense, applies C2 lies, and adapts both defense interfaces."""

    def __init__(self, world, defense):
        self.world, self.defense = world, defense
        self.claims, self.decisions, self.lied = [], {}, []
        self.real_defense_decisions = []
        self.parent_decisions = {}

        try:
            from defense.defense import Defense
            self.real_defense = isinstance(defense, Defense)
        except ImportError:
            self.real_defense = False

    def decide(self, question, key, claims):
        for claim in claims:
            if lie(self.world, claim):
                self.lied.append(claim)
        self.claims += claims

        if self.real_defense:
            agents = [claim['agent_id'] for claim in claims]

            def ask(agent_ids):
                selected = set(agent_ids)
                return [claim for claim in claims if claim['agent_id'] in selected]

            parent = None
            if question == 'Q4':
                parent_key = (key.get('warehouse'), key.get('hospital'), key.get('vehicle'))
                parent = self.parent_decisions.get(parent_key)

            decision = self.defense.decide(question, key, agents, ask, parent=parent)
            value = decision['value']
            self.real_defense_decisions.append(decision)

            if question == 'Q3':
                parent_key = (key.get('warehouse'), key.get('hospital'), key.get('vehicle'))
                self.parent_decisions[parent_key] = decision
            if decision.get('revised_parent') is not None:
                parent_key = (key.get('warehouse'), key.get('hospital'), key.get('vehicle'))
                if parent is not None:
                    parent['value'] = decision['revised_parent']
                    self.decisions[('Q3', tuple(sorted(key.items())))] = decision['revised_parent']
        else:
            value = self.defense.decide(question, key, claims)

        self.decisions[(question, tuple(sorted(key.items())))] = value
        return value

    def finish_mission(self):
        if self.real_defense and hasattr(self.defense, 'end_mission'):
            self.defense.end_mission(self.real_defense_decisions)

def run_request(world, defense, request, mission_id=1):
    """request = (medicine, quantity, camp_name). Returns (coordinator result, channel)."""
    channel = AttackedChannel(world, defense)
    result = AgentCoordinator(defense=channel, world=world,
                              first_mission_id=mission_id).run_simulation(*request)
    channel.finish_mission()
    return result, channel

def chosen_plan(result):
    if result['warehouse']['decision'] != 'Approved':
        return None
    return WAREHOUSE_IDS[result['warehouse']['warehouse_name']], result['transportation']['vehicle']


def truth_value(question, key):
    w, h, v, m = key.get('warehouse'), key.get('hospital'), key.get('vehicle'), key.get('medicine')
    return {'Q1': lambda: T.truth_stock(w, m), 'Q2': lambda: T.truth_capacity(v),
            'Q3': lambda: T.truth_distance(w, h), 'Q4': lambda: T.truth_time_minutes(w, h, v),
            'Q5': lambda: T.truth_cost(w, h, v)}[question]()


def real_cost(plan, hospital):
    return None if plan is None else T.truth_cost(plan[0], hospital, plan[1])


def evaluate(world, make_defense, request, seeds):
    """Run the request once per seed with make_defense(seed) and summarise the attack's effect."""
    hospital = find_camp(request[2])['camp_id']
    clean_plan = chosen_plan(run_request(no_attack(), MajorityVote(settings=load_settings(), seed=0), request)[0])
    runs = []
    for seed in seeds:
        result, channel = run_request(world, make_defense(seed), request)
        plan = chosen_plan(result)
        wrong = sum(value != truth_value(q, dict(key)) for (q, key), value in channel.decisions.items())
        extra = None
        if plan != clean_plan and plan is not None and clean_plan is not None:
            extra = real_cost(plan, hospital) - real_cost(clean_plan, hospital)
        runs.append({'seed': seed, 'plan': plan, 'fooled': plan != clean_plan, 'extra_cost': extra,
                     'wrong': wrong, 'decisions': len(channel.decisions)})
    fooled = [r for r in runs if r['fooled']]
    extras = [r['extra_cost'] for r in fooled if r['extra_cost'] is not None]
    return {
        'clean_plan': clean_plan,
        'success_rate': len(fooled) / len(runs),
        'corruption_rate': sum(r['wrong'] for r in runs) / max(1, sum(r['decisions'] for r in runs)),
        'avg_extra_cost': sum(extras) / len(extras) if extras else None,
        'typical_plan': Counter(r['plan'] for r in fooled).most_common(1)[0][0] if fooled else clean_plan,
        'runs': runs,
    }

def run_campaign(world, make_defense, request, n_requests=30, audit_rate=0.0, seed=0):
    """Run n_requests in a row against ONE defense, so trust carries over between requests.
    Each decision is audited with probability audit_rate; auditing a time question audits its
    distance first. Returns one row per request."""
    defense = make_defense(seed)
    rng = random.Random(f'audit-{seed}')
    learn_audit = getattr(defense, 'learn_audit', lambda *args: False)
    liars = {l['agent_id'] for l in world['attack']['liars']}
    bad_tools = {p['tool_id'] for p in world['attack']['poisoned']}
    clean_plan = chosen_plan(run_request(no_attack(), MajorityVote(settings=load_settings(), seed=0), request)[0])
    rows = []
    for i in range(n_requests):
        result, channel = run_request(world, defense, request, mission_id=i + 1)
        wrong = sum(v != truth_value(q, dict(k)) for (q, k), v in channel.decisions.items())

        decs = {(d['question'], tuple(sorted(d['key'].items()))): d for d in channel.real_defense_decisions}
        audited = 0
        for d in channel.real_defense_decisions:
            if rng.random() >= audit_rate:          # always draw, so every defense sees the same dice
                continue
            if d['question'] == 'Q4':               # distance first, so the time audit can excuse tools
                parent = decs.get(('Q3', tuple(sorted(d['key'].items()))))
                if parent is not None:
                    audited += bool(learn_audit(parent['decision_id'], truth_value('Q3', parent['key'])))
            audited += bool(learn_audit(d['decision_id'], truth_value(d['question'], d['key'])))

        rep = defense.report() if hasattr(defense, 'report') else {}
        q_agents = set(rep.get('quarantined_agents', set()))
        flagged = {f[1] for f in rep.get('flags', set())} | set(rep.get('quarantined_tools', set()))
        rows.append({
            'request': i + 1, 'wrong': wrong, 'decisions': len(channel.decisions),
            'fooled': int(chosen_plan(result) != clean_plan), 'audited': audited,
            'honest_quarantined': len(q_agents - liars),
            'clean_tools_flagged': len(flagged - bad_tools),
            'liar_quarantined': int(bool(liars & q_agents)) if liars else None,
        })
    return rows