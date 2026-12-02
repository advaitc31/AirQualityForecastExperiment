"""Run from project root: python -m src.run --stage qc|development|factorial|robustness|holdout.

Holdout REQUIRES a reviewed, immutable protocol lock and an explicit confirmation flag.
Development, factorial and robustness outputs retain their historical filenames.
"""
import argparse
from pathlib import Path
import yaml
import pandas as pd
from .core import *

ap=argparse.ArgumentParser()
ap.add_argument('--stage',required=True,choices=['qc','development','holdout','factorial','robustness'])
ap.add_argument('--quick',action='store_true',help='small smoke-test, NOT manuscript evidence; forbidden for holdout')
ap.add_argument('--confirm-locked-holdout',action='store_true',help='one-time deliberate holdout release after human verification')
args=ap.parse_args()

# Reject accidental holdout calls before even loading the data.
if args.stage=='holdout':
    if args.quick:
        raise SystemExit('Never perform a partial/quick final holdout.')
    if not args.confirm_locked_holdout:
        raise SystemExit('2024 HOLDOUT BLOCKED: freeze method first; then deliberately pass --confirm-locked-holdout.')
    from .protocol import verify_lock
    verify_lock()
elif args.confirm_locked_holdout:
    raise SystemExit('Holdout confirmation flag is for --stage holdout only.')

conf=yaml.safe_load(open('config.yaml'))
raw,qc=load_raw(conf['raw_file'])
Path('results').mkdir(exist_ok=True)
# QC reports were previously created and may be overwritten; predictions are not.
qc.to_csv('results/data_qc.csv',index=False)
pd.DataFrame({'variable':raw.columns,'missing':raw.isna().sum().values}).to_csv('results/missingness.csv',index=False)
print('Raw hours:',len(raw),' / missing pollutants:',raw[POLLUTANTS].isna().sum().to_dict())
if args.stage=='qc':
    for h in conf['horizons']:
        d=construct(raw,h,conf['max_forward_fill_hours'])
        for p in POLLUTANTS:
            available=mask_usable(d,p,'HCW')
            print('QC',p,'h=',h,'eligible=',int(available.sum()),'target time audit=',
                  bool(((d.target_timestamp-d.index)==pd.Timedelta(hours=h)).all()))
    raise SystemExit(0)


def paired(d,p,h,kind,start,end,train_start,train_end,architecture='rf',seed=42,sets=('HC','HCW')):
    common=mask_usable(d,p,'HCW')
    preds=[]
    for groups in sets:
        x=fit_predict(d,p,groups,train_start,train_end,start,end,architecture,
                      conf['rf'] if architecture=='rf' else {},seed,common)
        x['model']=groups or 'ZERO';x['pollutant']=p;x['horizon']=h;x['scheme']=kind
        x['test_start']=start;x['test_end']=end;x['architecture']=architecture;x['seed']=seed
        x['train_start']=train_start;x['train_end']=train_end
        preds.append(x)
    return pd.concat(preds,ignore_index=True)


if args.stage in ('development','holdout'):
    out=f'results/{args.stage}_predictions.csv'
    if Path(out).exists():
        raise SystemExit(f'{out} already exists. Do not overwrite (including partial outputs) without documented handling.')
    year=2023 if args.stage=='development' else 2024
    boundaries=[f'{year}-{m:02d}-01' for m in (1,4,7,10)]+[f'{year+1}-01-01']
    horizons=[1,3] if args.quick else conf['horizons']
    pollutants=['pm25'] if args.quick else POLLUTANTS
    for h in horizons:
        d=construct(raw,h,conf['max_forward_fill_hours'])
        for p in pollutants:
            if args.stage=='holdout':
                # Two FIXED training sets. Neither is updated with 2024 observations.
                # Quarterly partitions are solely for evaluation/diagnostics.
                plans=[('fixed_pre2024_all','2021-01-01','2024-01-01'),
                       ('fixed_pre2024_trailing365','2023-01-01','2024-01-01')]
            else:
                plans=[]
                for scheme in ('expanding','rolling'):
                    plans.append((scheme,None,None))
            for scheme, fixed_start, fixed_end in plans:
                for k in range(4):
                    s,e=boundaries[k:k+2]
                    if args.stage=='holdout':
                        train_start,train_end=fixed_start,fixed_end
                    else:
                        train_end=s
                        train_start=('2021-01-01' if scheme=='expanding' else
                                     str((pd.Timestamp(s)-pd.Timedelta(days=conf['window_days'])).date()))
                    if (pd.Timestamp(train_end)-pd.Timestamp(train_start)).days<conf['min_train_days']:
                        continue
                    print(args.stage,p,h,scheme,s,e,'train',train_start,train_end,flush=True)
                    x=paired(d,p,h,scheme,s,e,train_start,train_end)
                    append_rows(out,x)
    print('Saved:',out,'; holdout is never used to choose settings.')

elif args.stage=='factorial':
    out='results/factorial_predictions.csv'
    if Path(out).exists(): raise SystemExit(f'{out} already exists')
    groups=['','H','C','W','HC','HW','CW','HCW']
    for h in ([1,3] if args.quick else conf['horizons']):
        d=construct(raw,h,conf['max_forward_fill_hours'])
        for p in (['pm25'] if args.quick else POLLUTANTS):
            print('factorial',p,h,flush=True)
            x=paired(d,p,h,'factorial','2023-07-01','2024-01-01',
                     '2021-01-01','2023-07-01',sets=groups)
            append_rows(out,x)
    print('Factorial is DEVELOPMENT ONLY.')

elif args.stage=='robustness':
    out='results/robustness_predictions.csv'
    if Path(out).exists(): raise SystemExit(f'{out} already exists')
    architectures=[('rf',s) for s in ([1,2] if args.quick else range(10))]+[('ridge',42),('hgb',42)]
    for h in ([1,3] if args.quick else conf['horizons']):
        d=construct(raw,h,conf['max_forward_fill_hours'])
        for p in (['pm25'] if args.quick else POLLUTANTS):
            for arch,seed in architectures:
                print('robustness',p,h,arch,seed,flush=True)
                x=paired(d,p,h,'robustness','2023-07-01','2024-01-01',
                         '2021-01-01','2023-07-01',arch,seed)
                append_rows(out,x)
