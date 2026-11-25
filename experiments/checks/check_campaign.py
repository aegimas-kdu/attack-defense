from attacks import combined_attack
from attacks.experiment import run_campaign
from experiments.map_configs import D4PLUS_KWARGS
from experiments.sweep import REQUEST, SWEEP_DEFENSES

world = combined_attack('L_Agent_2', 0.3, 'billing_quote_api', 0.5,
                        agent_where={'warehouse': 'W1'}, tool_where={'warehouse': 'W1'})

for rate in (0.0, 0.3, 1.0):
    for slug in ('d1b', 'd4base', 'd4plus'):
        rows = run_campaign(world, SWEEP_DEFENSES[slug][1], REQUEST, n_requests=30, audit_rate=rate)
        print(f'audit={rate} {slug:7} wrong={[r["wrong"] for r in rows]}')
        print(f'    audited={sum(r["audited"] for r in rows)} honest_q={rows[-1]["honest_quarantined"]} '
              f'clean_flagged={rows[-1]["clean_tools_flagged"]} liar_q={rows[-1]["liar_quarantined"]}')