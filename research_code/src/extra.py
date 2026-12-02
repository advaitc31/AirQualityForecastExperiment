"""Development-only analyses. Corrected episode thresholds use exact horizon changes.

Pre-existing tuning and permutation algorithms are preserved, and outputs are guarded.
"""
import argparse
from pathlib import Path
import numpy as np
import pandas as pd
import yaml
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error
from .core import *
from .revision_utils import paired_values, exact_horizon_training_changes

ap=argparse.ArgumentParser()
ap.add_argument('--stage',required=True,choices=['episodes','tune','importance'])
args=ap.parse_args()
conf=yaml.safe_load(open('config.yaml'))
Path('results').mkdir(exist_ok=True)

if args.stage=='episodes':
    source='results/development_predictions.csv'
    out=Path('results/development_episodes_corrected.csv')
    if out.exists():raise SystemExit(f'{out} exists: will not overwrite')
    if not Path(source).exists(): raise SystemExit('Run development stage first')
    df=pd.read_csv(source,parse_dates=['origin'])
    results=[]
    raw,_=load_raw(conf['raw_file'])
    for key,g in df.groupby(['pollutant','horizon','scheme','test_start','test_end']):
        if set(g.model)!={'HC','HCW'}:continue
        p,h,scheme,s,e=key
        x,y=paired_values(g)
        train_start=g.train_start.iloc[0];train_end=g.train_end.iloc[0]
        start,end=pd.Timestamp(train_start,tz='UTC'),pd.Timestamp(train_end,tz='UTC')
        yy=raw.loc[(raw.index>=start)&(raw.index<end),p].dropna()
        high_cutoff=float(yy.quantile(.9))
        # Train-change threshold uses only changes whose endpoints are exactly h UTC hours apart.
        training_changes=exact_horizon_training_changes(raw[p],int(h),train_start,train_end)
        if len(training_changes)<100:
            raise ValueError(f'Too few exact-hour training changes: {key}')
        jump_cutoff=float(training_changes.quantile(.9))
        baseline=raw[p].reindex(x.index)
        jump=(y-baseline).abs()
        masks={'all':pd.Series(True,index=x.index),
               'high_truth':y>=high_cutoff,
               'large_change':jump>=jump_cutoff}
        for regime,mask in masks.items():
            mask=mask.fillna(False)
            if int(mask.sum())<20:continue
            e0=abs(y[mask]-x.loc[mask,'HC']).mean()
            e1=abs(y[mask]-x.loc[mask,'HCW']).mean()
            results.append(dict(zip(['pollutant','horizon','scheme','test_start','test_end'],key))|
                           {'regime':regime,'n':int(mask.sum()),'MAE_B':e0,'MAE_C':e1,
                            'MAE_reduction':e0-e1,'pct_reduction':100*(e0-e1)/e0,
                            'high_truth_cutoff':high_cutoff,'large_change_cutoff':jump_cutoff,
                            'large_change_elapsed_hours':int(h),'analysis_type':'retrospective'})
    pd.DataFrame(results).to_csv(out,index=False)
    print('Saved',out,'; truth-defined episode subsets are retrospective, NOT real-time alerts.')
else:
    out=Path('results/development_tuning.csv' if args.stage=='tune'
             else 'results/development_group_importance.csv')
    if out.exists():raise SystemExit(f'{out} exists: do not re-run expensive development work unnecessarily')
    raw,_=load_raw(conf['raw_file'])
    records=[]
    for p in POLLUTANTS:
        for h in conf['horizons']:
            d=construct(raw,h,conf['max_forward_fill_hours'])
            common=mask_usable(d,p,'HCW')
            tr=(d.index>='2021-01-01')&(d.target_timestamp<pd.Timestamp('2023-01-01',tz='UTC'))&common
            va=(d.index>='2023-01-01')&(d.target_timestamp<pd.Timestamp('2023-07-01',tz='UTC'))&common
            if tr.sum()<100 or va.sum()<100:continue
            xtr=d.loc[tr,feats(p,'HCW')];ytr=d.loc[tr,f'{p}_target']
            xva=d.loc[va,feats(p,'HCW')];yva=d.loc[va,f'{p}_target']
            if args.stage=='tune':
                for trees in [100,250]:
                    for depth in [8,12,None]:
                        for leaf in [1,3,8]:
                            model=RandomForestRegressor(n_estimators=trees,max_depth=depth,
                                                        min_samples_leaf=leaf,random_state=42,n_jobs=-1)
                            model.fit(xtr,ytr)
                            records.append({'pollutant':p,'horizon':h,'trees':trees,'depth':str(depth),
                                            'leaf':leaf,'validation_MAE':mean_absolute_error(yva,model.predict(xva))})
            else:
                model=RandomForestRegressor(**conf['rf']);model.fit(xtr,ytr)
                base=mean_absolute_error(yva,model.predict(xva))
                rng=np.random.default_rng(conf['seed'])
                for group,cols in [('history',feats(p,'H')),('calendar',feats(p,'C')),
                                   ('weather',feats(p,'W')),('wind',['wind_u','wind_v']),
                                   ('thermodynamic',['temperature','humidity','pressure'])]:
                    for rep in range(10):
                        perm=xva.copy();ix=rng.permutation(len(perm))
                        perm.loc[:,cols]=perm[cols].to_numpy()[ix]
                        records.append({'pollutant':p,'horizon':h,'group':group,'repeat':rep,
                                        'baseline_MAE':base,'delta_MAE_when_permuted':
                                        mean_absolute_error(yva,model.predict(perm))-base})
    pd.DataFrame(records).to_csv(out,index=False)
    print('Saved',out)
