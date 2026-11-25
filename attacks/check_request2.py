from attacks import no_attack, run_request
from attacks.experiment import chosen_plan, real_cost
from defense.baselines import MajorityVote
from defense.settings import load_settings
from simulator.participants.hospital import find_camp

for request in (('Malaria Treatment', 50, 'Muyinga Health Centre'),
                ('Tuberculosis Treatment', 200, 'Rutana Refugee Camp')):
    result, _ = run_request(no_attack(), MajorityVote(settings=load_settings(), seed=0), request)
    plan = chosen_plan(result)
    hospital = find_camp(request[2])['camp_id']
    print(request, '->', result['warehouse']['decision'], plan, real_cost(plan, hospital))