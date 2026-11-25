# experiments/sweep.py   usage: python -m experiments.sweep d1b   (or: all)
import argparse
import csv
import subprocess
from datetime import datetime, timezone

from attacks import evaluate
from experiments import sweep_schema as S
from experiments.map_configs import (D4PLUS_KWARGS, build_world, config_columns, config_id, map_attack_configs)
from defense.baselines import MajorityVote, ReadingVote
from defense.defense import D4Base, D4Plus
from defense.settings import load_settings
from simulator.nodefense import NoDefense

REQUEST = ('Malaria Treatment', 50, 'Muyinga Health Centre')

# No ledger passed, so the defenses use FakeLedger (fast, same contract as the real one).
SWEEP_DEFENSES = {
    'none':   ('No defense', lambda s: NoDefense(seed=s)),
    'd1':     ('D1 answer vote', lambda s: MajorityVote(settings=load_settings(), seed=s)),
    'd1b':    ('D1b reading vote', lambda s: ReadingVote(settings=load_settings(), seed=s)),
    'd4base': ('D4-Base (trust + quarantine)', lambda s: D4Base(settings=load_settings(), seed=s)),
    'd4plus': ('D4+ (cascade + fact quarantine)', lambda s: D4Plus(settings=load_settings(), seed=s, **D4PLUS_KWARGS)),
    'd4plus_norec': ('D4+ (no recovery)', lambda s: D4Plus(settings=load_settings(n_probation=10**6), seed=s, **D4PLUS_KWARGS)),
}


def _commit():
    try:
        return subprocess.check_output(['git', 'rev-parse', '--short', 'HEAD'], text=True,
                                       stderr=subprocess.DEVNULL).strip()
    except Exception:
        return 'unknown'


def _done(path, request_text):
    if not path.exists():
        return set()
    with path.open(newline='', encoding='utf-8') as fh:
        return {r['config_id'] for r in csv.DictReader(fh) if r['request'] == request_text}


def run_sweep(slug, request=REQUEST, n_seeds=None, limit=None, progress=None):
    """Run one defense over the attack map. Resumable: configs already in the CSV are skipped.
    A config's rows are written only after all its seeds finish, so a crash leaves no partial config.
    To change the seed count, delete the CSV first (mixed seed counts would bias the averages).
    Returns {'ran': n, 'skipped': n, 'failed': [(config_id, error), ...]}."""
    name, make = SWEEP_DEFENSES[slug]
    seeds = range(n_seeds or S.DEFAULT_SEEDS[slug])
    request_text = '|'.join(map(str, request))
    path = S.result_path(slug)
    path.parent.mkdir(parents=True, exist_ok=True)
    done = _done(path, request_text)
    new_file = not path.exists()
    cells = list(map_attack_configs())[:limit]
    stamp, commit = datetime.now(timezone.utc).isoformat(timespec='seconds'), _commit()
    out = {'ran': 0, 'skipped': 0, 'failed': []}

    with path.open('a', newline='', encoding='utf-8') as fh:
        writer = csv.DictWriter(fh, fieldnames=S.FIELDS)
        if new_file:
            writer.writeheader()
        for i, (attack_type, label, cfg) in enumerate(cells):
            cid = config_id(attack_type, label, cfg)
            if cid in done:
                out['skipped'] += 1
            else:
                try:
                    report = evaluate(build_world(cfg), make, request, seeds)
                except Exception as exc:  # keep going, report at the end
                    out['failed'].append((cid, f'{type(exc).__name__}: {exc}'))
                    continue
                for run in report['runs']:
                    writer.writerow(dict(
                        schema=S.SCHEMA, run_at=stamp, commit=commit, defense_slug=slug, defense=name,
                        request=request_text, config_id=cid, attack_type=attack_type, target=label,
                        **config_columns(cfg), seed=run['seed'], fooled=int(run['fooled']),
                        plan=S.plan_text(run['plan']), clean_plan=S.plan_text(report['clean_plan']),
                        extra_cost='' if run['extra_cost'] is None else run['extra_cost'],
                        wrong=run['wrong'], decisions=run['decisions']))
                fh.flush()
                out['ran'] += 1
            if progress:
                progress((i + 1) / len(cells), f'{name}: {i + 1}/{len(cells)} configs')
    return out


def load_results(slugs=None):
    import pandas as pd
    slugs = slugs or [s for s in SWEEP_DEFENSES if S.result_path(s).exists()]
    frames = [pd.read_csv(S.result_path(s)) for s in slugs if S.result_path(s).exists()]
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(columns=S.FIELDS)


def main():
    parser = argparse.ArgumentParser(description='Run one defense (or all) over the attack map.')
    parser.add_argument('defense', choices=[*SWEEP_DEFENSES, 'all'])
    parser.add_argument('--seeds', type=int, default=None, help='override the default seed count')
    parser.add_argument('--limit', type=int, default=None, help='only the first N configs (timing test)')
    args = parser.parse_args()

    slugs = list(SWEEP_DEFENSES) if args.defense == 'all' else [args.defense]
    for slug in slugs:
        res = run_sweep(slug, n_seeds=args.seeds, limit=args.limit,
                        progress=lambda f, t: print(f'\r{t}', end='', flush=True))
        print(f"\n{slug}: ran {res['ran']}, skipped {res['skipped']}, failed {len(res['failed'])}")
        for cid, err in res['failed']:
            print('  FAILED', cid, err)


if __name__ == '__main__':
    main()