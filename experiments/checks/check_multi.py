# experiments/checks/check_multi.py   usage: python -m experiments.checks.check_multi
from attacks import combined_attack, run_request
from attacks.experiment import truth_value
from experiments.map_configs import AGENT_TOOLS, DEPENDENT_TOOLS
from experiments.sweep import REQUEST
from defense.baselines import ReadingVote
from defense.defense import D4Plus
from defense.settings import load_settings

world = combined_attack('L_Agent_2', 0.3, 'billing_quote_api', 0.5,
                        agent_where={'warehouse': 'W1'}, tool_where={'warehouse': 'W1'})


def d4plus(support):
    return D4Plus(settings=load_settings(support_needed=support), seed=0,
                  agent_tools=AGENT_TOOLS, dependent_tools=DEPENDENT_TOOLS)


# The same object is reused for all 30 requests, so trust carries over between them.
makers = {
    'd1b': ReadingVote(settings=load_settings(), seed=0),
    'd4plus (support_needed=3)': d4plus(3),
    'd4plus (support_needed=2)': d4plus(2),
}

for name, d in makers.items():
    wrong = []
    for _ in range(30):
        _, ch = run_request(world, d, REQUEST)
        wrong.append(sum(v != truth_value(q, dict(k)) for (q, k), v in ch.decisions.items()))
    print(name, wrong)

print()
for name, d in makers.items():
    if hasattr(d, 'memory'):
        print(name)
        print('  agent_bad  :', dict(d.memory.agent_bad))
        print('  tool_wrong :', dict(d.memory.tool_wrong))
        print('  quarantined:', d.memory.quarantined_agents(), d.report()['flags'])