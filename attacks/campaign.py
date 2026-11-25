# attacks/campaign.py   usage: python -m attacks.campaign d4plus   (or: all)
import argparse
import csv
from datetime import datetime, timezone

from attacks import campaign_schema as C
from attacks.experiment import run_campaign
from attacks.map_configs import CAMPAIGN_ATTACKS, MULTI_ATTACKS, build_world, config_columns, config_id
from attacks.sweep import REQUEST, SWEEP_DEFENSES, _commit


def _done(path, request_text):
    if not path.exists():
        return set()
    with path.open(newline='', encoding='utf-8') as fh:
        return {(r['campaign_id'], float(r['audit_rate']))
                for r in csv.DictReader(fh) if r['request'] == request_text}


def run_campaigns(slug, request=REQUEST, n_seeds=None, n_requests=C.N_REQUESTS,
                  limit=None, progress=None, attacks=None):
    """One unit = one attack at one audit rate, over all seeds. Rows are written when the unit
    finishes, so a crash leaves no partial unit. To change seeds or requests, delete the CSV first.
    Returns {'ran': n, 'skipped': n, 'failed': [(unit, error), ...]}."""
    name, make = SWEEP_DEFENSES[slug]
    seeds = range(n_seeds or C.DEFAULT_SEEDS)
    request_text = '|'.join(map(str, request))
    path = C.result_path(slug)
    path.parent.mkdir(parents=True, exist_ok=True)
    done = _done(path, request_text)
    new_file = not path.exists()
    units = [(attack, rate) for attack in (attacks or CAMPAIGN_ATTACKS) for rate in C.rates_for(slug)][:limit]
    stamp, commit = datetime.now(timezone.utc).isoformat(timespec='seconds'), _commit()
    out = {'ran': 0, 'skipped': 0, 'failed': []}

    with path.open('a', newline='', encoding='utf-8') as fh:
        writer = csv.DictWriter(fh, fieldnames=C.FIELDS)
        if new_file:
            writer.writeheader()
        for i, ((attack_type, label, cfg), rate) in enumerate(units):
            cid = config_id(attack_type, label, cfg)
            if (cid, rate) in done:
                out['skipped'] += 1
            else:
                try:
                    world = build_world(cfg)
                    rows = [(seed, row) for seed in seeds
                            for row in run_campaign(world, make, request, n_requests, rate, seed)]
                except Exception as exc:
                    out['failed'].append((f'{cid} @ {rate}', f'{type(exc).__name__}: {exc}'))
                    continue
                for seed, row in rows:
                    writer.writerow(dict(
                        schema=C.SCHEMA, run_at=stamp, commit=commit, defense_slug=slug, defense=name,
                        request=request_text, campaign_id=cid, attack_type=attack_type, target=label,
                        **config_columns(cfg), audit_rate=rate, seed=seed, request_no=row['request'],
                        wrong=row['wrong'], decisions=row['decisions'], fooled=row['fooled'],
                        audited=row['audited'], honest_quarantined=row['honest_quarantined'],
                        clean_tools_flagged=row['clean_tools_flagged'],
                        liar_quarantined='' if row['liar_quarantined'] is None else row['liar_quarantined']))
                fh.flush()
                out['ran'] += 1
            if progress:
                progress((i + 1) / len(units), f'{name}: {i + 1}/{len(units)} campaigns')
    return out


def load_campaigns(slugs=None, request=REQUEST):
    import pandas as pd
    slugs = slugs or list(SWEEP_DEFENSES)
    frames = [pd.read_csv(C.result_path(s)) for s in slugs if C.result_path(s).exists()]
    df = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(columns=C.FIELDS)
    if request is not None and not df.empty:
        df = df[df['request'] == '|'.join(map(str, request))]
    return df

def main():
    parser = argparse.ArgumentParser(description='Run multi-request campaigns for one defense (or all).')
    parser.add_argument('defense', choices=[*SWEEP_DEFENSES, 'all'])
    parser.add_argument('--seeds', type=int, default=None)
    parser.add_argument('--limit', type=int, default=None, help='only the first N units (timing test)')
    parser.add_argument('--request', nargs=3, metavar=('ITEM', 'QTY', 'CAMP'), default=None)
    parser.add_argument('--multi', action='store_true') 
    args = parser.parse_args()
    for slug in (list(SWEEP_DEFENSES) if args.defense == 'all' else [args.defense]):
        request = (args.request[0], int(args.request[1]), args.request[2]) if args.request else REQUEST
        res = run_campaigns(slug, request=request, n_seeds=args.seeds, limit=args.limit,
                            attacks=MULTI_ATTACKS if args.multi else None,
                            progress=lambda f, t: print(f'\r{t}', end='', flush=True))
        
        print(f"\n{slug}: ran {res['ran']}, skipped {res['skipped']}, failed {len(res['failed'])}")
        for unit, err in res['failed']:
            print('  FAILED', unit, err)


if __name__ == '__main__':
    main()