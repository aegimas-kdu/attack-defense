from attacks import no_attack, run_request
from experiments.map_configs import AGENT_TOOLS, DEPENDENT_TOOLS
from experiments.sweep import REQUEST
from defense.defense import D4Plus
from defense.settings import load_settings


def _defense():
    return D4Plus(settings=load_settings(), seed=0,
                  agent_tools=AGENT_TOOLS, dependent_tools=DEPENDENT_TOOLS)


def test_default_mission_id_is_one():
    _, ch = run_request(no_attack(), _defense(), REQUEST)
    assert {d['decision_id'].split(':')[0] for d in ch.real_defense_decisions} == {'1'}


def test_decision_ids_unique_across_requests():
    d = _defense()
    ids = []
    for m in (1, 2, 3):
        _, ch = run_request(no_attack(), d, REQUEST, mission_id=m)
        ids += [x['decision_id'] for x in ch.real_defense_decisions]
    assert len(ids) == 117          # 3 requests x 39 decisions
    assert len(set(ids)) == 117