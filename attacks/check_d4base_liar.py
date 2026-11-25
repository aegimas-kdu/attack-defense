import random

from attacks import combined_attack, run_request
from attacks.experiment import truth_value
from attacks.sweep import REQUEST
from defense.defense import D4Base
from defense.settings import load_settings

world = combined_attack('L_Agent_2', 0.3, 'billing_quote_api', 0.5,
                        agent_where={'warehouse': 'W1'}, tool_where={'warehouse': 'W1'})

for rate in (0.0, 0.1, 0.3, 1.0):
    d = D4Base(settings=load_settings(), seed=0)
    rng = random.Random('audit-0')
    for i in range(30):
        _, ch = run_request(world, d, REQUEST, mission_id=i + 1)
        for dec in ch.real_defense_decisions:
            if rng.random() < rate:
                d.learn_audit(dec['decision_id'], truth_value(dec['question'], dec['key']))
    seen, bad = d.memory.agent_seen['L_Agent_2'], d.memory.agent_bad['L_Agent_2']
    print(f'audit {rate}: L_Agent_2 bad {bad} / seen {seen} = {bad / max(1, seen):.2f}  '
          f'quarantined: {"L_Agent_2" in d.memory.quarantined_agents()}')