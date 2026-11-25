# experiments/checks/check_cascade.py   usage: python -m experiments.checks.check_cascade
from attacks import combined_attack, run_request
from experiments import map_configs as M
from attacks.experiment import truth_value
from experiments.sweep import REQUEST
from defense.defense import D4Plus
from defense.settings import load_settings

kwargs = getattr(M, 'D4PLUS_KWARGS',
                 dict(agent_tools=M.AGENT_TOOLS, dependent_tools=M.DEPENDENT_TOOLS))

world = combined_attack('L_Agent_2', 0.3, 'billing_quote_api', 0.5,
                        agent_where={'warehouse': 'W1'}, tool_where={'warehouse': 'W1'})
d = D4Plus(settings=load_settings(), seed=0, **kwargs)

wrong, revised = [], []
for i in range(30):
    _, ch = run_request(world, d, REQUEST, mission_id=i + 1)
    wrong.append(sum(v != truth_value(q, dict(k)) for (q, k), v in ch.decisions.items()))
    revised.append(sum(x.get('revised_parent') is not None for x in ch.real_defense_decisions))

print('wrong  :', wrong)
print('revised:', revised)
print('agent_bad:', dict(d.memory.agent_bad), 'quarantined:', d.memory.quarantined_agents())
print('tool flags:', sorted({(f[0], f[1]) for f in d.report()['flags']}))