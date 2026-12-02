"""Revised paired-MAE inference with hour-weighted UTC-day block bootstrap.

Usage:
  python -m src.analyze results/development_predictions.csv
  python -m src.analyze results/holdout_predictions.csv --annual

Writes *_revised_*.csv; never overwrites old analyses (or prior revised ones).
The annual option is deliberately restricted to the one-time 2024 holdout.
"""
import argparse
from pathlib import Path
import numpy as np
import pandas as pd
import yaml
from .core import score_predictions
from .revision_utils import hourly_paired_gain, paired_values, stable_seed, weighted_circular_day_bootstrap

parser=argparse.ArgumentParser()
parser.add_argument('file')
parser.add_argument('--annual',action='store_true',help='2024 holdout annual pooled and matched-origin horizon contrasts')
args=parser.parse_args()
conf=yaml.safe_load(open('config.yaml'))
input_path=Path(args.file)
if args.annual:
    if input_path.name != 'holdout_predictions.csv':
        raise SystemExit('Annual confirmatory report only accepts holdout_predictions.csv')
    from .protocol import verify_lock
    verify_lock()

pred=pd.read_csv(input_path)
required={'origin','target_time','model','pollutant','horizon','scheme','test_start',
          'test_end','architecture','seed','actual','prediction','train_start','train_end'}
if not required.issubset(pred.columns):
    raise ValueError(f'Missing prediction fields: {required-set(pred.columns)}')
pred['origin']=pd.to_datetime(pred['origin'],utc=True,errors='raise')
pred['target_time']=pd.to_datetime(pred['target_time'],utc=True,errors='raise')
if pred[['origin','target_time','actual','prediction']].isna().any().any():
    raise ValueError('Missing values in essential prediction columns')
if not np.isfinite(pred[['actual','prediction']].to_numpy()).all():
    raise ValueError('Non-finite observed or predicted values')
if not (pred.target_time==pred.origin+pd.to_timedelta(pred.horizon,unit='h')).all():
    raise ValueError('Forecast target does not equal origin + horizon')
# All predictions must be within their intended evaluation quarters and target cutoff.
start=pd.to_datetime(pred.test_start,utc=True)
end=pd.to_datetime(pred.test_end,utc=True)
if not ((pred.origin>=start)&(pred.origin<end)&(pred.target_time<end)).all():
    raise ValueError('Some predictions lie outside their tagged evaluation window')
if args.annual:
    if (pred.target_time>=pd.Timestamp('2025-01-01',tz='UTC')).any() or \
       (pred.origin<pd.Timestamp('2024-01-01',tz='UTC')).any():
        raise ValueError('Not a genuine 2024 holdout prediction set')
    if pred.train_end.nunique()!=1 or pred.train_end.iloc[0]!='2024-01-01':
        raise ValueError('Holdout train cutoff is not frozen at 2024-01-01')
    if not set(pred.scheme).issubset({'fixed_pre2024_all','fixed_pre2024_trailing365'}):
        raise ValueError('Mislabeled 2024 training protocol')

keys=['pollutant','horizon','scheme','test_start','test_end','architecture','seed']
pooled_keys=['pollutant','horizon','scheme','architecture','seed']
metrics=[];effects=[]
blocks=[int(v) for v in conf['bootstrap_block_days']]


def effect_row(group,labels,primary_family=1):
    wide,truth=paired_values(group)
    gain=(abs(wide.HC-truth)-abs(wide.HCW-truth)).rename('gain')
    base=float(abs(wide.HC-truth).mean())
    row={**labels,'n_hours':len(gain),'n_days_with_predictions':gain.index.floor('D').nunique(),
         'MAE_improvement':float(gain.mean()),
         'percent_improvement':float(100*gain.mean()/base) if base else np.nan,
         'baseline_MAE':base,'bootstrap_estimator':'hour_weighted_ratio',
         'ci_method':'circular_UTC_calendar_day_block_percentile'}
    for block in blocks:
        stats=weighted_circular_day_bootstrap(gain,block,int(conf['bootstrap_draws']),
            stable_seed(conf['seed'],*[str(x) for x in labels.values()],block),primary_family)
        row[f'ci_{block}d_low']=stats['ci_low'];row[f'ci_{block}d_high']=stats['ci_high']
        # Only relevant when family_size > 1; no false implication of 20 independent tests.
        if primary_family>1:
            row[f'family_{primary_family}_ci_{block}d_low']=stats['family_ci_low']
            row[f'family_{primary_family}_ci_{block}d_high']=stats['family_ci_high']
    return row


for key,g in pred.groupby(keys,sort=True,dropna=False):
    labels=dict(zip(keys,key))
    for model,x in g.groupby('model'):
        if x.origin.duplicated().any(): raise ValueError('Duplicate origins within model')
        metrics.append({**labels,'model':model,'n':len(x),
                        **score_predictions(x.actual,x.prediction)})
    if {'HC','HCW'}.issubset(set(g.model)):
        effects.append(effect_row(g,labels))

prefix=Path('results')/(input_path.stem+'_revised')
outputs={f'{prefix}_metrics.csv':pd.DataFrame(metrics),
         f'{prefix}_effects.csv':pd.DataFrame(effects)}

if args.annual:
    annual_metrics=[];annual_effects=[]
    gains={}
    for key,g in pred.groupby(pooled_keys,sort=True,dropna=False):
        label=dict(zip(pooled_keys,key))
        if g.duplicated(['origin','model']).any():
            raise ValueError('A 2024 hour appears more than once after pooling quarters')
        for model,x in g.groupby('model'):
            annual_metrics.append({**label,'model':model,'n':len(x),
                                   **score_predictions(x.actual,x.prediction)})
        row=effect_row(g,label)
        annual_effects.append(row)
        gains[key]=hourly_paired_gain(g)
    outputs[f'{prefix}_annual_metrics.csv']=pd.DataFrame(annual_metrics)
    outputs[f'{prefix}_annual_effects.csv']=pd.DataFrame(annual_effects)
    contrasts=[]
    # Same forecast origins for 1-hour and longer-horizon model comparisons.
    for (p,h,scheme,arch,seed),gh in gains.items():
        if h==1:continue
        base_key=(p,1,scheme,arch,seed)
        if base_key not in gains:
            raise ValueError(f'Missing 1h reference for {p,h,scheme,arch,seed}')
        a,b=gh.align(gains[base_key],join='inner')
        if len(a)<100:
            raise ValueError(f'Insufficient matched origins for horizon contrast: {p,h,scheme}')
        contrast=(a-b).rename('gain_difference')
        is_primary=(h==12 and scheme=='fixed_pre2024_all' and arch=='rf' and int(seed)==42)
        family=4 if is_primary else 16
        row={'pollutant':p,'horizon':int(h),'reference_horizon':1,'scheme':scheme,
             'architecture':arch,'seed':seed,'n_matched_origins':len(contrast),
             'additional_weather_gain':float(contrast.mean()),
             'confirmatory_primary':bool(is_primary),'bonferroni_family_size':family}
        for block in blocks:
            vals=weighted_circular_day_bootstrap(contrast,block,int(conf['bootstrap_draws']),
                    stable_seed(conf['seed'],'contrast',p,h,scheme,arch,seed,block),family)
            row[f'ci_{block}d_low']=vals['ci_low'];row[f'ci_{block}d_high']=vals['ci_high']
            row[f'family_{family}_ci_{block}d_low']=vals['family_ci_low']
            row[f'family_{family}_ci_{block}d_high']=vals['family_ci_high']
        contrasts.append(row)
    outputs[f'{prefix}_horizon_contrasts.csv']=pd.DataFrame(contrasts)

for filename in outputs:
    if Path(filename).exists():
        raise SystemExit(f'{filename} already exists. No revised files written; archive intentionally before rerun.')
for filename,data in outputs.items():
    data.to_csv(filename,index=False)
    print('Saved',filename,'rows',len(data))
print('NOTE: tests presume a meaningful origin-time observation; observational release latency not verified.')
