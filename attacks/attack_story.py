"""Animated figures for the Attack Design section of the report (No defense vs Majority vote).

    python -m attacks.attack_story            # recompute the data, write the standalone page
    python -m attacks.attack_story --open     # same, then open it in the browser

Writes attacks/results/attack_design.json (the numbers, from the simulator),
attacks/results/figures/attack_design.html (a self-contained animated page) and
attacks/results/figures/system_architecture.html (the system architecture diagram).
The Streamlit tab (attacks/report_tab.py) embeds the same page.
"""
import argparse
import json
import webbrowser
from pathlib import Path

from attacks import agent_questions, byzantine_agent, combined_attack, evaluate, no_attack, poison_tool, run_request
from attacks.experiment import chosen_plan, truth_value
from attacks.map_configs import AGENTS
from defense.baselines import MajorityVote
from defense.settings import load_settings
from simulator.nodefense import NoDefense

HERE = Path(__file__).resolve().parent
TEMPLATE = HERE / 'story' / 'attack_design.html'
DATA_PATH = HERE / 'results' / 'attack_design.json'
PAGE_PATH = HERE / 'results' / 'figures' / 'attack_design.html'
ARCH_TEMPLATE = HERE / 'story' / 'architecture.html'
ARCH_PATH = HERE / 'results' / 'figures' / 'system_architecture.html'

REQUEST = ('Malaria Treatment', 50, 'Muyinga Health Centre')
LIAR, TOOL, TARGET, ALPHA = 'L_Agent_2', 'billing_quote_api', 'W2', 2.0   # the worked example (§1.5)
SEEDS = 60
SWEEP_SEEDS = 30

DEFENSES = {
    'none': lambda s: NoDefense(seed=s),
    'mv': lambda s: MajorityVote(settings=load_settings(), seed=s),
}


def _w(wh):
    return {'warehouse': wh}


def _c3(liar, tool, a_agent, a_tool, wh=TARGET):
    return combined_attack(liar, a_agent, tool, a_tool, agent_where=_w(wh),
                           agent_questions=agent_questions(liar), tool_where=_w(wh))


# id -> (world factory, short title, one-line explanation)
SCENARIOS = {
    'C0': (lambda: no_attack(), 'No attack', 'All claims pass through unmodified.'),
    'C1': (lambda: poison_tool(TOOL, ALPHA, where=_w(TARGET)), 'Poisoned tool',
           f'{TOOL} ×{ALPHA:g} on {TARGET}. Two readings turn bad, but only one agent uses it as primary.'),
    'C2': (lambda: byzantine_agent(LIAR, ALPHA, where=_w(TARGET), questions=agent_questions(LIAR)),
           'Byzantine agent', f'{LIAR} reads honestly, then reports ×{ALPHA:g} in both readings.'),
    'C3': (lambda: _c3(LIAR, TOOL, ALPHA, ALPHA), 'Combined',
           f'{LIAR} lies ×{ALPHA:g} AND {TOOL} is poisoned ×{ALPHA:g}. Two agents now answer the same wrong value.'),
    'same': (lambda: _c3('L_Agent_3', TOOL, ALPHA, ALPHA), 'tp = t*',
             f'The liar is L_Agent_3, whose primary tool IS {TOOL}. Both attacks hit the same agent.'),
    'cross': (lambda: _c3('W_Agent_1', 'warehouse_inventory_db', ALPHA, ALPHA), 'Cross-domain',
              'A warehouse agent and the inventory tool inflate stock. Cost votes are never touched.'),
    'deflate': (lambda: _c3(LIAR, TOOL, 0.5, 0.5), 'Wrong direction',
                f'Same pair at ×0.5: {TARGET} only looks cheaper, and it is already the chosen warehouse.'),
    'unequal': (lambda: _c3(LIAR, TOOL, 2.0, 3.0), 'Unequal factors',
                'Liar ×2, tool ×3: three different answers, no majority, the vote is a random tie-break.'),
}


def _vote(world):
    """The Q5 (cost) vote for TARGET → hospital by Van under Majority vote, seed 0."""
    result, ch = run_request(world, MajorityVote(settings=load_settings(), seed=0), REQUEST)
    agents = []
    truth = None
    for c in ch.claims:
        if c['question'] == 'Q5' and c['key'][0] == TARGET and c['key'][2] == 'Van':
            key = dict(warehouse=c['key'][0], hospital=c['key'][1], vehicle=c['key'][2])
            truth = truth_value('Q5', key)
            lied = c in ch.lied
            agents.append(dict(
                agent=c['agent_id'], primary=AGENTS[c['agent_id']]['primary_tool'],
                backup=AGENTS[c['agent_id']]['backup_tool'],
                readings=[dict(tool=r['tool_id'], value=r['value'],
                               bad=r['value'] != truth, cause='lie' if lied else 'poison')
                          for r in c['readings']],
                answer=c['answer'], bad=c['answer'] != truth, liar=lied))
    decided = next(v for (q, k), v in ch.decisions.items()
                   if q == 'Q5' and dict(k)['warehouse'] == TARGET and dict(k)['vehicle'] == 'Van')
    plan = chosen_plan(result)
    options = []
    for (q, k), v in ch.decisions.items():
        k = dict(k)
        if q == 'Q5' and k['vehicle'] == 'Van':
            options.append(dict(warehouse=k['warehouse'], believed=v, real=truth_value('Q5', k)))
    options.sort(key=lambda o: o['warehouse'])
    real_plan = next((o['real'] for o in options if plan and o['warehouse'] == plan[0] and plan[1] == 'Van'), None)
    return dict(agents=sorted(agents, key=lambda a: a['agent']), truth=truth, decided=decided,
                plan=None if plan is None else f'{plan[0]} · {plan[1]}', plan_cost=real_plan, options=options)


def _rates(world, seeds):
    out = {}
    for name, make in DEFENSES.items():
        r = evaluate(world, make, REQUEST, range(seeds))
        out[name] = dict(success=r['success_rate'], extra=r['avg_extra_cost'] or 0,
                         corrupted=r['corruption_rate'])
    return out


def build_data(progress=print):
    data = dict(request=list(REQUEST), liar=LIAR, tool=TOOL, target=TARGET, alpha=ALPHA, seeds=SEEDS,
                sweep_seeds=SWEEP_SEEDS, scenarios={}, sweep=[])
    clean = _vote(no_attack())
    data['clean_plan'], data['clean_cost'] = clean['plan'], clean['plan_cost']
    for sid, (make, title, note) in SCENARIOS.items():
        progress(f'scenario {sid}')
        world = make()
        data['scenarios'][sid] = dict(id=sid, title=title, note=note, vote=_vote(world),
                                      rates=_rates(world, SEEDS))
    alphas = [round(a / 10, 1) for a in range(1, 31) if a != 10]
    for a in alphas:
        progress(f'sweep ×{a:g}')
        data['sweep'].append(dict(alpha=a, **{k: v['success'] for k, v in _rates(_c3(LIAR, TOOL, a, a), SWEEP_SEEDS).items()}))
    return data


def load_data(rebuild=False):
    if rebuild or not DATA_PATH.exists():
        data = build_data()
        DATA_PATH.parent.mkdir(parents=True, exist_ok=True)
        DATA_PATH.write_text(json.dumps(data, indent=1), encoding='utf-8')
        return data
    return json.loads(DATA_PATH.read_text(encoding='utf-8'))


def page(data):
    return TEMPLATE.read_text(encoding='utf-8').replace('/*__DATA__*/null', json.dumps(data))


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument('--open', action='store_true', help='open the page when done')
    p.add_argument('--cached', action='store_true', help='reuse attack_design.json instead of re-running')
    args = p.parse_args()
    data = load_data(rebuild=not args.cached)
    PAGE_PATH.parent.mkdir(parents=True, exist_ok=True)
    PAGE_PATH.write_text(page(data), encoding='utf-8')
    ARCH_PATH.write_text(ARCH_TEMPLATE.read_text(encoding='utf-8'), encoding='utf-8')
    for path in (DATA_PATH, PAGE_PATH, ARCH_PATH):
        print('wrote', path.relative_to(HERE.parent))
    if args.open:
        webbrowser.open(PAGE_PATH.as_uri())


if __name__ == '__main__':
    main()
