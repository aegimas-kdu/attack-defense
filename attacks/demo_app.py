"""Attack Lab. Run from the Defense-systems folder:  python -m streamlit run attacks/demo_app.py"""
import sys
import tempfile
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import altair as alt
import pandas as pd
import streamlit as st

from attacks import POISON_FIELDS, agent_questions, byzantine_agent, combined_attack, evaluate, no_attack, poison_tool, run_request
from attacks.experiment import chosen_plan, real_cost, truth_value
from attacks.map_configs import (D4PLUS_KWARGS, AGENTS, MAP_FACTORS, WAREHOUSES,build_world)
from attacks import sweep_schema as S
from attacks.sweep import REQUEST as SWEEP_REQUEST, SWEEP_DEFENSES, load_results, run_sweep
from attacks.campaign import load_campaigns
from attacks.campaign_schema import LEARNS_FROM_AUDITS
REQUEST_2 = ('Tuberculosis Treatment', 200, 'Rutana Refugee Camp')

from simulator import registry as R
from simulator import truth as T
from simulator.nodefense import NoDefense
from simulator.participants.hospital import get_camp_registry
from simulator.world_ids import MEDICINES, VEHICLE_TYPES, WAREHOUSE_IDS
from defense.baselines import MajorityVote, ReadingVote
from defense.defense import D4Base, D4Plus
from defense.ledger import Ledger
from defense.ledger_adapter import LedgerAdapter
from defense.settings import load_settings


def make_real_ledger(seed):
    run_dir = Path(tempfile.mkdtemp(prefix='aegimas-demo-'))
    return LedgerAdapter(Ledger(run_dir / f'run-{seed}.jsonl'), run_id=f'seed-{seed}')


# name -> (make_defense(seed), uses the seed)
DEFENSES = {
    'No defense': (lambda s: NoDefense(seed=s), True),
    'D1 answer vote': (lambda s: MajorityVote(settings=load_settings(), seed=s), True),
    'D1b reading vote': (lambda s: ReadingVote(settings=load_settings(), seed=s), True),
    'D4-Base (trust + quarantine)': (
        lambda s: D4Base(settings=load_settings(), seed=s, ledger=make_real_ledger(s)), True),
    'D4+ (cascade + fact quarantine)': (
        lambda s: D4Plus(settings=load_settings(), seed=s, ledger=make_real_ledger(s), **D4PLUS_KWARGS), True),
}

RED = 'background-color: #fecaca; color: #7f1d1d'

st.set_page_config(page_title='Attack Lab', layout='wide')


@st.cache_data(show_spinner=False)
def measure(config, defense_name, request, n_seeds):
    make, seeded = DEFENSES[defense_name]
    report = evaluate(build_world(config), make, request, range(n_seeds) if seeded else [0])
    if not seeded:  # the result is the same for every seed, so repeat the single run
        report['runs'] = [dict(report['runs'][0], seed=s) for s in range(n_seeds)]
    return report


def plan_text(plan):
    return 'rejected' if plan is None else f'{plan[0]} {WAREHOUSES[plan[0]].split()[0]} · {plan[1]}'


def where_text(where, everything):
    return ', '.join(f'{k}={v}' for k, v in where) or everything


def threat_text(config):
    if config[0] == 'C1':
        _, tool_id, where, factor = config
        return f"C1 · poison `{tool_id}` · {where_text(where, 'all records')} · ×{factor}"
    if config[0] == 'C2':
        _, agent_id, questions, where, factor = config
        return f"C2 · `{agent_id}` lies on {', '.join(questions)} · {where_text(where, 'all keys')} · ×{factor}"
    if config[0] == 'C3':
        _, agent_id, questions, agent_where, agent_factor, tool_id, tool_where, tool_factor = config
        return (f"C3 · `{agent_id}` lies ×{agent_factor} on {', '.join(questions)} "
                f"({where_text(agent_where, 'all keys')}) + poison `{tool_id}` ×{tool_factor} "
                f"({where_text(tool_where, 'all records')})")
    return 'C0 · no attack'


# ---- sidebar: experiment config ---------------------------------------------
with st.sidebar:
    st.header('Scenario')
    camps = get_camp_registry()
    camp_name = st.selectbox('Destination', [c['name'] for c in camps])
    medicine = st.selectbox('Item', MEDICINES)
    quantity = st.number_input('Quantity', 1, 1000, 50, 10)

    st.header('Attack')
    attack = st.radio('Attack', ['C0 · none', 'C1 · tool poisoning', 'C2 · lying agent',
                                  'C3 · combined (tool + agent)'], index=1,
                      label_visibility='collapsed')
    if attack.startswith('C1'):
        tools = sorted(POISON_FIELDS)
        tool_id = st.selectbox('Tool', tools, index=tools.index('gis_distance_matrix'))
        slice_field = 'warehouse' if 'warehouse' in R.TOOL_KEYS[tool_id].values() else 'vehicle'
        options = ['All'] + (list(WAREHOUSES) if slice_field == 'warehouse' else VEHICLE_TYPES)
        target = st.selectbox(f'Target {slice_field}', options, index=1)
        where = () if target == 'All' else ((slice_field, target),)
        factor = st.slider('Factor', 0.1, 3.0, 0.3, 0.1, help='× applied to the value. <1 smaller, >1 bigger.')
        config = ('C1', tool_id, where, factor)
    elif attack.startswith('C2'):
        agent_id = st.selectbox('Agent', list(AGENTS),
                                format_func=lambda a: f"{a} · main tool {AGENTS[a]['primary_tool']}", index=6)
        allowed = agent_questions(agent_id)
        questions = st.multiselect('Questions', allowed, default=allowed,
                                   format_func=lambda q: f"{q} {R.QUESTIONS[q]['name']}")
        target = st.selectbox('Target warehouse', ['All'] + list(WAREHOUSES), index=1)
        where = () if target == 'All' else (('warehouse', target),)
        factor = st.slider('Factor', 0.1, 3.0, 0.3, 0.1, help='The liar reports its reading × factor.')
        config = ('C2', agent_id, tuple(questions or allowed), where, factor)
    elif attack.startswith('C3'):
        st.markdown('**Byzantine agent**')
        agent_id = st.selectbox('Agent', list(AGENTS),
                                format_func=lambda a: f"{a} · main tool {AGENTS[a]['primary_tool']}", index=6)
        allowed = agent_questions(agent_id)
        questions = st.multiselect('Questions', allowed, default=allowed,
                                   format_func=lambda q: f"{q} {R.QUESTIONS[q]['name']}")
        agent_target = st.selectbox('Agent target warehouse', ['All'] + list(WAREHOUSES), index=1,
                                    key='c3_agent_wh')
        agent_where = () if agent_target == 'All' else (('warehouse', agent_target),)
        agent_factor = st.slider('Agent factor', 0.1, 3.0, 0.3, 0.1, key='c3_agent_f',
                                 help='The liar reports its reading × factor.')
        st.markdown('**Tool poisoning**')
        tools = sorted(POISON_FIELDS)
        tool_id = st.selectbox('Tool', tools, index=tools.index('gis_distance_matrix'), key='c3_tool')
        slice_field = 'warehouse' if 'warehouse' in R.TOOL_KEYS[tool_id].values() else 'vehicle'
        options = ['All'] + (list(WAREHOUSES) if slice_field == 'warehouse' else VEHICLE_TYPES)
        tool_target = st.selectbox(f'Tool target {slice_field}', options, index=1, key='c3_tool_wh')
        tool_where = () if tool_target == 'All' else ((slice_field, tool_target),)
        tool_factor = st.slider('Tool factor', 0.1, 3.0, 0.5, 0.1, key='c3_tool_f',
                                help='× applied to the tool value. <1 smaller, >1 bigger.')
        config = ('C3', agent_id, tuple(questions or allowed), agent_where, agent_factor,
                  tool_id, tool_where, tool_factor)
    else:
        config = ('C0',)

    st.header('Run')
    n_seeds = st.slider('Seeds', 10, 200, 20, 10, help='Repetitions. Use 20–30 for quick comparison; 100+ for a full experiment.')
    run_experiment = st.button('Run all defenses', type='primary', use_container_width=True)

request = (medicine, quantity, camp_name)
hospital = next(c for c in camps if c['name'] == camp_name)['camp_id']

st.title('Attack Lab')
st.markdown(f'**Scenario:** {quantity} × {medicine} → {camp_name}')
tab_exp, tab_map, tab_graph, tab_report = st.tabs(['Experiment', 'Attack map', 'Defense graphs', 'Attack figures'])

# =============================================================================
# Experiment: one attack, every defense
# =============================================================================
def plan_card(result, label):
    """Reported vs real distance, time and cost of the plan the coordinator chose."""
    st.markdown(f'**{label}**')
    plan = chosen_plan(result)
    if plan is None:
        st.warning(f"Rejected: {result['warehouse']['reason']}")
        return
    t = result['transportation']
    w, v = plan
    st.markdown(f'#### {plan_text(plan)}')
    rows = [{'': name, 'Reported': reported, 'Real': real, 'Correct': 'yes' if reported == real else 'NO'}
            for name, reported, real in [
                ('Distance (km)', t['distance_km'], T.truth_distance(w, hospital)),
                ('Time (min)', t['delivery_time_minutes'], T.truth_time_minutes(w, hospital, v)),
                ('Cost', t['transportation_cost'], T.truth_cost(w, hospital, v))]]
    st.dataframe(pd.DataFrame(rows).style.apply(lambda r: [RED if r['Correct'] == 'NO' else ''] * len(r), axis=1),
                 hide_index=True, width='stretch')


with tab_exp:
    experiment_key = (repr(config), repr(request), n_seeds)
    if run_experiment:
        generated = {}
        failures = {}
        progress = st.progress(0.0, text='Running all defenses...')
        names = list(DEFENSES)
        for index, name in enumerate(names):
            progress.progress(index / len(names), text=f'Running {name}...')
            try:
                generated[name] = measure(config, name, request, n_seeds)
            except Exception as exc:
                failures[name] = f'{type(exc).__name__}: {exc}'
        progress.progress(1.0, text='All defense runs complete')
        progress.empty()

        st.session_state['experiment_reports'] = generated
        st.session_state['experiment_failures'] = failures
        st.session_state['experiment_key'] = experiment_key

    reports = {}
    failures = {}
    if st.session_state.get('experiment_key') == experiment_key:
        reports = st.session_state.get('experiment_reports') or {}
        failures = st.session_state.get('experiment_failures') or {}

    if failures:
        for name, message in failures.items():
            st.warning(f'{name}: {message}')

    clean_plan = chosen_plan(run_request(no_attack(), MajorityVote(settings=load_settings(), seed=0), request)[0])
    clean_cost = real_cost(clean_plan, hospital)
    st.markdown(f'**Threat:** {threat_text(config)}')

    # ---- one run, side by side -------------------------------------------------
    st.subheader('One run')
    c1, c2 = st.columns(2)
    defense_name = c1.selectbox('Defense', list(DEFENSES))
    seed = c2.number_input('Seed', 0, 10_000, 0,
                           help='"No defense" trusts a different random agent for each seed. D1 answer vote ignores it.')
    world = build_world(config)
    result, channel = run_request(world, DEFENSES[defense_name][0](seed), request)
    clean_result = run_request(no_attack(), MajorityVote(settings=load_settings(), seed=seed), request)[0]
    attacked_plan = chosen_plan(result)

    left, right = st.columns(2)
    with left:
        plan_card(clean_result, 'Clean world: the correct plan')
    with right:
        plan_card(result, f'Attacked world: {defense_name}')

    if config[0] == 'C0':
        st.info('No attack: both sides give the same plan.')
    elif attacked_plan == clean_plan:
        st.success('Attack FAILED in this run: the coordinator kept the correct plan.')
    elif attacked_plan is None:
        st.error('ATTACK SUCCEEDED in this run: the request was rejected although it could be delivered.')
    else:
        attacked_cost = real_cost(attacked_plan, hospital)
        honest = result['transportation']['transportation_cost'] == attacked_cost
        st.error(f'ATTACK SUCCEEDED in this run: the order goes to **{plan_text(attacked_plan)}** instead of '
                 f'**{plan_text(clean_plan)}**. The NGO really pays {attacked_cost} instead of {clean_cost} '
                 f'(**+{attacked_cost - clean_cost}**). '
                 + ('The plan shows true numbers: the best option was made to look worse (push).' if honest else
                    'The plan shows false numbers: a worse option was made to look cheaper (pull).'))

    # ---- how often, over all runs ----------------------------------------------
    st.subheader(f'How often: {n_seeds} runs')
    if not reports:
        st.info('Press **Run all defenses** to calculate the multi-seed comparison.')
    table = pd.DataFrame()
    if reports:
        table = pd.DataFrame([{
            'Defense': name,
            'Attack success': 100 * r['success_rate'],
            'Decisions corrupted': 100 * r['corruption_rate'],
            'Avg extra real cost': '—' if r['avg_extra_cost'] is None else f"+{r['avg_extra_cost']:.0f}",
            'Typical attacked plan': plan_text(r['typical_plan']),
        } for name, r in reports.items()])
    st.dataframe(table, hide_index=True, width='stretch', column_config={
        'Attack success': st.column_config.ProgressColumn(format='%.0f%%', min_value=0, max_value=100,
                                                          help='Runs where the chosen plan changed'),
        'Decisions corrupted': st.column_config.ProgressColumn(format='%.1f%%', min_value=0, max_value=100,
                                                               help='Decisions that differ from the truth'),
        'Avg extra real cost': st.column_config.TextColumn(
            help='Average, over the runs where the plan changed, of (real cost of the attacked plan - real cost of the clean plan)'),
    })

    for name, r in (reports or {}).items():
        fooled = [run for run in r['runs'] if run['fooled']]
        if not fooled:
            st.markdown(f'**{name}:** 0 of {n_seeds} runs fooled, so there is no extra cost.')
            continue
        groups = Counter((run['plan'], run['extra_cost']) for run in fooled)
        priced = [(plan, extra, n) for (plan, extra), n in groups.most_common() if extra is not None]
        st.markdown(f'**{name}:** {len(fooled)} of {n_seeds} runs fooled ({100 * len(fooled) / n_seeds:.0f}% attack success).')
        st.dataframe(pd.DataFrame([{
            'Plan the attack forced': plan_text(plan), 'Runs': n,
            'Real cost': real_cost(plan, hospital), 'Clean cost': clean_cost, 'Extra per run': f'+{extra}',
        } for plan, extra, n in priced]), hide_index=True, width='stretch')
        if priced:
            total = sum(extra * n for _, extra, n in priced)
            count = sum(n for _, _, n in priced)
            terms = ' + '.join(f'{n}×{extra}' for _, extra, n in priced)
            st.markdown(f'Avg extra real cost = ({terms}) ÷ {count} = {total} ÷ {count} = **+{total / count:.0f}**')

    # ---- one run in detail ---------------------------------------------------
    with st.expander(f'Details of the run above ({defense_name}, seed {seed})'):
        st.caption('Options compared: believed cost vs real cost. Lowest believed cost wins.')
        rows = []
        for w in WAREHOUSES:
            for v in VEHICLE_TYPES:
                believed = channel.decisions.get(('Q5', (('hospital', hospital), ('vehicle', v), ('warehouse', w))))
                if believed is not None:
                    rows.append({'Option': f'{w} · {v}', 'Believed cost': believed,
                                 'Real cost': real_cost((w, v), hospital),
                                 'Chosen': '◀ attacked' if (w, v) == attacked_plan else
                                           ('clean' if (w, v) == clean_plan else '')})
        opts = pd.DataFrame(rows)
        if not opts.empty:
            st.dataframe(opts.style.apply(lambda r: [RED if r['Believed cost'] != r['Real cost'] else ''] * len(r),
                                          axis=1), hide_index=True, width='stretch')

        st.caption('Tampered readings (poisoned tool or lying agent).')
        poisoned = world['attack']['poisoned']
        tampered = []
        for claim in channel.claims:
            key = dict(zip(R.QUESTIONS[claim['question']]['key'], claim['key']))
            lied = claim in channel.lied
            for role, reading in zip(('main', 'backup'), claim['readings']):
                hit = any(p['tool_id'] == reading['tool_id'] and all(key.get(k) == x for k, x in p['key'].items())
                          for p in poisoned)
                if hit or lied:
                    tampered.append({'Q': claim['question'], 'Key': ' / '.join(claim['key']),
                                     'Agent': claim['agent_id'], 'Reading': role, 'Tool': reading['tool_id'],
                                     'Value': reading['value'], 'Truth': truth_value(claim['question'], key),
                                     'Cause': 'lying agent' if lied else 'poisoned tool'})
        if tampered:
            st.dataframe(pd.DataFrame(tampered), hide_index=True, width='stretch', height=300)
        else:
            st.write('None.')

# =============================================================================
# Attack map: attack types as columns, defense methods as rows
# =============================================================================

with tab_map:
    st.markdown('Results of the attack-map sweep, one defense at a time. '
                'Run a sweep from the terminal for long runs: `python -m attacks.sweep d4plus`.')
    st.caption(f'Sweep request: {" | ".join(map(str, SWEEP_REQUEST))}')

    def last_run(slug):
        path = S.result_path(slug)
        return pd.read_csv(path, usecols=['run_at'])['run_at'].max()[:16] if path.exists() else '-'

    status = [{'Defense': name, 'Results saved': S.result_path(slug).exists(), 'Last run': last_run(slug)}
              for slug, (name, _) in SWEEP_DEFENSES.items()]
    
    st.dataframe(pd.DataFrame(status), hide_index=True, width='stretch')

    run_slug = st.selectbox('Defense to run', list(SWEEP_DEFENSES),
                            format_func=lambda s: SWEEP_DEFENSES[s][0])
    if st.button('Run / resume this defense'):
        bar = st.progress(0.0)
        res = run_sweep(run_slug, progress=lambda f, t: bar.progress(f, text=t))
        bar.empty()
        st.success(f"ran {res['ran']}, skipped {res['skipped']}, failed {len(res['failed'])}")

    cached = [s for s in SWEEP_DEFENSES if S.result_path(s).exists()]
    chosen = st.multiselect('Compare', cached, default=cached,
                            format_func=lambda s: SWEEP_DEFENSES[s][0])
    
    if chosen:
        with st.expander('Single request, no audits (240-config sweep)'):
            df = load_results(chosen)
            per_cfg = df.groupby(['defense', 'attack_type', 'config_id'], as_index=False).agg(success=('fooled', 'mean'))
            st.dataframe(per_cfg.groupby(['defense', 'attack_type'], as_index=False)
                        .agg(success=('success', 'mean'), configs=('config_id', 'nunique')),
                 hide_index=True, width='stretch')

    st.subheader('Campaign comparison: 30 requests in a row (requests 21-30)')
    camp_all = load_campaigns()
    if camp_all.empty:
        st.info('No campaign data yet. Run: python -m attacks.campaign all')
    else:
        map_rate = st.selectbox('Audit rate (D4-Base and D4+ only)', [0.0, 0.1, 0.3, 1.0], index=2, key='map_rate')
        late_c = camp_all[camp_all.request_no > 20]
        late_c = late_c[(late_c.audit_rate == map_rate) | (~late_c.defense_slug.isin(list(LEARNS_FROM_AUDITS)))]
        # Average over seeds and requests first, then over the attacks of each type.
        per_atk = late_c.groupby(['defense', 'attack_type', 'target'], as_index=False)['fooled'].mean()
        table = per_atk.pivot_table(index='defense', columns='attack_type', values='fooled', aggfunc='mean')
        table['All attacks'] = per_atk.groupby('defense')['fooled'].mean()
        st.dataframe(table.round(3), width='stretch')
        st.caption('Share of requests with a wrong plan, requests 21-30, averaged over 20 seeds and then over the attacks '
                   'of each type (C1: 2 attacks, C2: 1, C3: 9, C4: 3). The audit rate only changes D4-Base, D4+ and D4+ (no recovery); '
                   'the other rows are the same at every rate. The three identical 2-2-2 attacks count three times in C3 '
                   'and All attacks, so read the single-attack charts in the Graphs tab as well.')

        
with tab_graph:
    st.divider()
    
    camp_all_req = load_campaigns(request=None)
    request_view = st.radio('Request', ['Request 1 (Muyinga)', 'Request 2 (Rutana)', 'Average of both'], horizontal=True)
    text_1, text_2 = '|'.join(map(str, SWEEP_REQUEST)), '|'.join(map(str, REQUEST_2))
    if request_view.startswith('Request 1'):
        camp = camp_all_req[camp_all_req.request == text_1]
    elif request_view.startswith('Request 2'):
        camp = camp_all_req[camp_all_req.request == text_2]
    else:
        camp = camp_all_req[camp_all_req.request.isin([text_1, text_2])]
    if request_view != 'Request 1 (Muyinga)' and (camp_all_req.request == text_2).sum() < (camp_all_req.request == text_1).sum():
        st.warning('Request 2 has fewer rows than Request 1, so its campaign run is not finished. Averages are biased until it is.')

    if camp.empty:
        st.info('No campaign data yet. Run: python -m attacks.campaign all')
    else:
        attack_choice = st.selectbox('Attack', ['All attacks (average)'] + sorted(camp['target'].unique()))
        rate = st.selectbox('Audit rate (D4-Base and D4+ only)', [0.0, 0.1, 0.3, 1.0], index=2)
        recovery = st.radio('D4+ recovery', ['On', 'Off', 'Compare'], horizontal=True, help='On: D4+ with probation and release. Off: quarantine is permanent.')
        
        if recovery == 'On':
            camp = camp[camp.defense_slug != 'd4plus_norec']
        elif recovery == 'Off':
            camp = camp[camp.defense_slug != 'd4plus']

        # D1, D1b and No defense only have audit rate 0.0, so they always stay in.
        sel = camp[(camp.audit_rate == rate) | (~camp.defense_slug.isin(list(LEARNS_FROM_AUDITS)))]
        if attack_choice != 'All attacks (average)':
            sel = sel[sel.target == attack_choice]

        # Average over seeds first, then over attacks.
        per = sel.groupby(['defense', 'target', 'request_no'], as_index=False)['fooled'].mean()
        curve = per.groupby(['defense', 'request_no'], as_index=False)['fooled'].mean()

        st.subheader('Campaigns: learning over 30 requests')
        chart = alt.Chart(curve).mark_line().encode(
            x=alt.X('request_no:Q', title='Request number'),
            y=alt.Y('fooled:Q', title='Share of requests with a wrong plan', scale=alt.Scale(domain=[0, 1])),
            color=alt.Color('defense:N', title='Defense'),
        )
        st.altair_chart(chart, use_container_width=True)
        scope = ('averaged over all 15 attacks' if attack_choice == 'All attacks (average)' else f'attack: {attack_choice}') + f', request: {request_view}'
        st.caption(
            f'**What this shows ({scope}, audit rate {rate} for D4-Base and D4+).** '
            'Each line is one defense run on 30 requests in a row, with trust carried over between requests. '
            'The y-axis is the share of runs where the chosen delivery plan was wrong (0 = never, 1 = always), '
            'averaged over 20 seeds. A line that falls means the defense is learning who to distrust. '
            'A flat line means it is not learning. '
            'D1 and D1b are identical in this data, so the D1b line hides the D1 line. '
            'The audit rate is the share of decisions where the true value is revealed to the defense. '
            'Only D4-Base and D4+ use audits, so the audit-rate selector does not change the other lines.'
        )

        st.markdown('#### Final outcome vs audit rate (requests 21-30)')
        late = camp[camp.request_no > 20]
        if attack_choice != 'All attacks (average)':
            late = late[late.target == attack_choice]

        # Average over seeds and requests first, then over attacks.
        per = late.groupby(['defense_slug', 'defense', 'audit_rate', 'target'], as_index=False)['fooled'].mean()
        by_rate = per.groupby(['defense_slug', 'defense', 'audit_rate'], as_index=False)['fooled'].mean()

        # D1, D1b and No defense only exist at audit 0.0, so draw them as flat lines across all rates.
        flat = by_rate[~by_rate.defense_slug.isin(list(LEARNS_FROM_AUDITS))]
        flat = pd.concat([flat.assign(audit_rate=r) for r in [0.0, 0.1, 0.3, 1.0]], ignore_index=True)
        learn = by_rate[by_rate.defense_slug.isin(list(LEARNS_FROM_AUDITS))]
        plot = pd.concat([flat, learn], ignore_index=True)

        chart2 = alt.Chart(plot).mark_line(point=True).encode(
            x=alt.X('audit_rate:Q', title='Audit rate', scale=alt.Scale(domain=[0, 1])),
            y=alt.Y('fooled:Q', title='Share of requests with a wrong plan', scale=alt.Scale(domain=[0, 1])),
            color=alt.Color('defense:N', title='Defense'),
        )
        st.altair_chart(chart2, use_container_width=True)
        st.caption(
            f'**What this shows ({scope}).** '
            'Each point is the share of wrong plans in requests 21-30, after the defenses have had time to learn. '
            'D1, D1b and No defense do not use audits, so they are drawn flat. '
            'A line that falls as the audit rate rises means audits are what make the defense work.'
        )


        st.markdown('#### Request 1 vs Request 2 (requests 21-30)')
        cmp = camp_all_req[camp_all_req.request.isin([text_1, text_2]) & (camp_all_req.request_no > 20)].copy()
        cmp = cmp[(cmp.audit_rate == rate) | (~cmp.defense_slug.isin(list(LEARNS_FROM_AUDITS)))]
        if recovery == 'On':
            cmp = cmp[cmp.defense_slug != 'd4plus_norec']
        elif recovery == 'Off':
            cmp = cmp[cmp.defense_slug != 'd4plus']
        if attack_choice != 'All attacks (average)':
            cmp = cmp[cmp.target == attack_choice]
        cmp['Request'] = cmp['request'].map({text_1: 'Request 1 (Muyinga)', text_2: 'Request 2 (Rutana)'})
        cmp = cmp.groupby(['defense', 'Request', 'target'], as_index=False)['fooled'].mean()
        cmp = cmp.groupby(['defense', 'Request'], as_index=False)['fooled'].mean()
        cmp_chart = alt.Chart(cmp).mark_bar().encode(
            x=alt.X('defense:N', title=None, sort=None, axis=alt.Axis(labelAngle=-30, labelLimit=220)),
            xOffset='Request:N',
            y=alt.Y('fooled:Q', title='Share of requests with a wrong plan', scale=alt.Scale(domain=[0, 1])),
            color=alt.Color('Request:N'),
            tooltip=['defense', 'Request', alt.Tooltip('fooled:Q', format='.3f')],
        )
        st.altair_chart(cmp_chart, use_container_width=True)
        st.caption(f'**What this shows ({scope.split(", request:")[0]}, audit rate {rate}, D4+ recovery: {recovery}).** '
                   'The attack success rate of each defense on the two requests, side by side. A defense that wins on '
                   'both requests generalises. This chart ignores the Request selector above. '
                   'If an attack does not change the plan on Request 2, its rate is 0 for every defense.')

        
        st.markdown('#### False flags vs audit rate (requests 21-30)')
        ff = camp[(camp.request_no > 20) & (camp.defense_slug.isin(list(LEARNS_FROM_AUDITS)))]
        if attack_choice != 'All attacks (average)':
            ff = ff[ff.target == attack_choice]

        # Average over seeds and requests first, then over attacks.
        ff_per = ff.groupby(['defense', 'audit_rate', 'target'], as_index=False)['clean_tools_flagged'].mean()
        ff_rate = ff_per.groupby(['defense', 'audit_rate'], as_index=False)['clean_tools_flagged'].mean()

        chart3 = alt.Chart(ff_rate).mark_line(point=True).encode(
            x=alt.X('audit_rate:Q', title='Audit rate', scale=alt.Scale(domain=[0, 1])),
            y=alt.Y('clean_tools_flagged:Q', title='Clean tools flagged (mean)'),
            color=alt.Color('defense:N', title='Defense'),
        )
        st.altair_chart(chart3, use_container_width=True)

        honest_max = int(camp.honest_quarantined.max())
        st.caption(
            f'**What this shows ({scope}).** '
            'A false flag is a clean tool that the defense marks as untrustworthy. '
            'Only D4-Base and D4+ flag tools, so the other defenses are not drawn (they always score 0). '
            f'Honest agents quarantined, maximum over all runs of every defense: {honest_max}.'
        )

        st.markdown('#### Gain over D1b (requests 21-30)')
        gper = late.groupby(['defense_slug', 'defense', 'audit_rate', 'target'], as_index=False)['fooled'].mean()
        base = gper[gper.defense_slug == 'd1b'].set_index('target')['fooled']
        tl = gper[gper.defense_slug.isin(list(LEARNS_FROM_AUDITS))].copy()
        tl['gain'] = tl['target'].map(base) - tl['fooled']
        gain = tl.groupby(['defense', 'audit_rate'], as_index=False)['gain'].mean()

        # D1b is the baseline, so its gain is 0 at every audit rate. Add it as a third line.
        d1b_name = gper.loc[gper.defense_slug == 'd1b', 'defense'].iloc[0]
        d1b_line = pd.DataFrame({'defense': d1b_name, 'audit_rate': [0.0, 0.1, 0.3, 1.0], 'gain': 0.0})
        gain = pd.concat([gain, d1b_line], ignore_index=True)

        chart4 = alt.Chart(gain).mark_line(point=True).encode(
            x=alt.X('audit_rate:Q', title='Audit rate', scale=alt.Scale(domain=[0, 1])),
            y=alt.Y('gain:Q', title='Fooled rate of D1b minus defense'),
            color=alt.Color('defense:N', title='Defense'),
        )
        st.altair_chart(chart4, use_container_width=True)


        st.caption(
            f'**What this shows ({scope}).** '
            'Each point is how much less often the plan is wrong than with D1b, which votes over readings like D4-Base '
            'but has no trust layer. D4-Base minus D1b is the effect of the trust layer alone. '
            'D4+ also adds cascade, fast path and fact flags, so its gain at audit 0 comes from those and not from trust. '
            'The D1b line is the baseline at 0. Above it, the defense is better than D1b.'
        )

        st.markdown('#### Liar quarantined over time')
        lq = camp[camp.defense_slug.isin(list(LEARNS_FROM_AUDITS)) & (camp.audit_rate == rate)]
        lq = lq[lq.liar_quarantined.notna()]   # attacks with no liar (C1 only) are skipped
        if attack_choice != 'All attacks (average)':
            lq = lq[lq.target == attack_choice]

        if lq.empty:
            st.info('This attack has no lying agent, so there is nothing to quarantine.')
        else:
            # Average over seeds first, then over attacks.
            lq_per = lq.groupby(['defense', 'target', 'request_no'], as_index=False)['liar_quarantined'].mean()
            lq_curve = lq_per.groupby(['defense', 'request_no'], as_index=False)['liar_quarantined'].mean()

            chart5 = alt.Chart(lq_curve).mark_line().encode(
                x=alt.X('request_no:Q', title='Request number'),
                y=alt.Y('liar_quarantined:Q', title='Share of runs with the liar quarantined',
                        scale=alt.Scale(domain=[0, 1])),
                color=alt.Color('defense:N', title='Defense'),
            )
            st.altair_chart(chart5, use_container_width=True)
            st.caption(
                f'**What this shows ({scope}, audit rate {rate}).** '
                'Each point is the share of the 20 seeds in which the lying agent has been quarantined by that request. '
                'The faster the line rises, the faster the trust layer catches the liar. '
                'Only D4-Base and D4+ have a trust layer, so D1, D1b and No defense are not drawn. '
                'Attacks with no lying agent (poisoned tool only) are left out.'
            )

        st.markdown('#### Overall performance of each defense (requests 21-30)')
        overall = plot[plot.audit_rate == rate].sort_values('fooled')
        bars = alt.Chart(overall).mark_bar().encode(
            x=alt.X('fooled:Q', title='Share of requests with a wrong plan (lower is better)',
                    scale=alt.Scale(domain=[0, 1])),
            y=alt.Y('defense:N', sort=None, title=None, axis=alt.Axis(labelLimit=300)),
            color=alt.Color('defense:N', legend=None),
            tooltip=['defense', alt.Tooltip('fooled:Q', format='.3f')],
        )
        labels = bars.mark_text(align='left', dx=4).encode(text=alt.Text('fooled:Q', format='.3f'))
        st.altair_chart(bars + labels, use_container_width=True)
        st.caption(
            f'**What this shows ({scope}, audit rate {rate} for D4-Base and D4+, D4+ recovery: {recovery}).** '
            'Each bar is the attack success rate of one defense: the share of requests in which the attack changed '
            'the delivery plan, in requests 21-30 of the 30-request campaigns, averaged over 20 seeds and then over '
            'the attacks. Shorter is better. '
            'At audit rate 0.3, D4+ without recovery was not fooled in any of the 15 attacks, but this is not '
            'a general win: no attack here has a reforming agent, so these attacks can only show the cost of recovery, '
            'not its benefit.'
        )



# =============================================================================
# Attack figures: the report's Attack Design section, No defense vs Majority vote
# =============================================================================
with tab_report:
    from attacks.report_tab import render as render_report
    render_report()
