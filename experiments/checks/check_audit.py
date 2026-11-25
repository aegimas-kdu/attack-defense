# experiments/checks/check_audit.py   usage: python -m experiments.checks.check_audit
import random

from attacks import combined_attack, run_request
from attacks.experiment import truth_value
from experiments.map_configs import D4PLUS_KWARGS
from experiments.sweep import REQUEST
from defense.defense import D4Plus
from defense.settings import load_settings

world = combined_attack('L_Agent_2', 0.3, 'billing_quote_api', 0.5,
                        agent_where={'warehouse': 'W1'}, tool_where={'warehouse': 'W1'})


def run(audit_rate, n_requests=30):
    d = D4Plus(settings=load_settings(), seed=0, **D4PLUS_KWARGS)
    rng = random.Random('audit-0')
    wrong = []
    for i in range(n_requests):
        _, ch = run_request(world, d, REQUEST, mission_id=i + 1)
        wrong.append(sum(v != truth_value(q, dict(k)) for (q, k), v in ch.decisions.items()))
        for dec in ch.real_defense_decisions:     # in order, so a distance is audited before its time question
            if rng.random() < audit_rate:
                d.learn_audit(dec['decision_id'], truth_value(dec['question'], dec['key']))
    return d, wrong


for rate in (0.0, 0.1, 0.3, 1.0):
    d, wrong = run(rate)
    print(f'audit_rate={rate}  wrong per request: {wrong}')
    print('   agent_bad  :', dict(d.memory.agent_bad))
    print('   quarantined:', d.memory.quarantined_agents())
    print('   tool flags :', sorted({(f[0], f[1]) for f in d.report()['flags']}))