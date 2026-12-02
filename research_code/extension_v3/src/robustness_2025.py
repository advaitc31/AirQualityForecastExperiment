#!/usr/bin/env python3
"""Post-outcome (EXPLORATORY) KC1 ozone 2025 architecture and RF-seed robustness.

Never overwrites the separately frozen 2025 validation; original 2025 model
choices and primary result have already been viewed. Full-information inputs
are retrospective ERA5 reanalysis, not verified real-time forecasts.

Usage: --stage preflight | freeze | verify | run [--project-root PATH]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from datetime import datetime, timezone
from pathlib import Path
import sys

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor, HistGradientBoostingRegressor
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

# Import the frozen 2025 workflow, without altering or copying its implementation.
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import validate_2025_extension as original

VERSION = 'kc1_o3_2025_postoutcome_robustness_v1'
SITE, POLLUTANT = 'KC1', 'o3'
HORIZONS = (1, 12)
FEATURE_MODELS = ('HC', 'HC_ERA5_RICH')
RF_SEEDS = (42, 101, 102, 103, 104, 105, 106, 107, 108, 109)
INNER_2024_START = pd.Timestamp('2024-01-01T00:00:00Z')
PRIMARY_2025_START = pd.Timestamp('2025-01-01T00:00:00Z')
VAL_MIN_ROWS = 5000
REG_ALPHA_GRID = (0.1, 1.0, 10.0, 100.0)
HGB_LEAVES_GRID = (15, 31)
BOOT_DRAWS = 2000
BOOT_SEED = 42


def sha(path):
    path=Path(path)
    hash_obj=hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda:f.read(1024*1024),b''):
            hash_obj.update(block)
    return hash_obj.hexdigest()


def paths(root):
    e=Path(root)/'extension_v3'
    return dict(
        original_model=e/'src/validate_2025_extension.py',
        original_protocol=e/'docs/VALIDATION_2025_PROTOCOL_V1.md',
        original_lock=e/'protocol/validation_2025_lock.json',
        original_pred=e/'results/validation_2025_predictions.csv',
        original_primary=e/'results/validation_2025_primary.json',
        dataset=e/'data/derived/extension_timebase_2021_2025_v1.csv',
        dataset_manifest=e/'docs/extension_2025_timebase_manifest.json',
        protocol=e/'docs/ROBUSTNESS_2025_PROTOCOL.md',
        script=e/'src/robustness_2025.py',
        lock=e/'protocol/robustness_2025_exploratory_lock.json',
        preflight=e/'docs/robustness_2025_preflight.json',
        out_dir=e/'results/robustness_2025',
    )


def eligible(root):
    op=original.paths(root)
    original.verify(op)  # Existing 2025 lock must still match ALL inputs and code.
    frames=list(original.load_frames(op))
    g=next((g for site,g in frames if site==SITE),None)
    if g is None:raise ValueError('KC1 missing from original timebase')
    out={}
    for horizon in HORIZONS:
        f,tr,te=original.frame_for_h(g,POLLUTANT,horizon)
        # The original 2025 training cutoff remains binding.
        inner_train=(tr & f.assumed_retrospective_issue_utc.lt(INNER_2024_START)
                     & f.target_hour_end_utc.le(INNER_2024_START))
        inner_val=(tr & f.assumed_retrospective_issue_utc.ge(INNER_2024_START)
                   & f.target_hour_end_utc.le(PRIMARY_2025_START))
        if int(inner_train.sum())<15000 or int(inner_val.sum())<VAL_MIN_ROWS or int(te.sum())<6000:
            raise ValueError(f'Temporal data insufficient for {horizon}h: '
                             f'{inner_train.sum()}, {inner_val.sum()}, {te.sum()}')
        if not f.loc[inner_train,'target_hour_end_utc'].le(INNER_2024_START).all():
            raise AssertionError('Inner training target crosses 2024 cutoff')
        if not f.loc[tr,'target_hour_end_utc'].le(PRIMARY_2025_START).all():
            raise AssertionError('Full training target crosses 2025 cutoff')
        if not f.loc[te,'assumed_retrospective_issue_utc'].ge(PRIMARY_2025_START).all():
            raise AssertionError('2025 test origin too early')
        out[horizon]=(f,tr,te,inner_train,inner_val)
    return out


def input_hashes(p):
    keys=['original_model','original_protocol','original_lock','original_pred',
          'original_primary','dataset','dataset_manifest','protocol','script']
    for k in keys:
        if not p[k].is_file():raise FileNotFoundError(f'{k}: {p[k]}')
    return {k:sha(p[k]) for k in keys}


def preflight(root,p):
    entries=input_hashes(p)
    co=eligible(root)
    summary={str(h): {'original_train':int(tr.sum()),'2025_test':int(te.sum()),
                       '2021_2023_inner_train':int(i.sum()),'2024_inner_validation':int(v.sum())}
             for h,(f,tr,te,i,v) in co.items()}
    # Verify model and test cohort against original output without evaluating any new models.
    pp=pd.read_csv(p['original_pred'],usecols=['site_code','pollutant','horizon_h','model',
          'assumed_retrospective_issue_utc','actual'])
    for h,(f,tr,te,i,v) in co.items():
        sub=pp.loc[(pp.site_code==SITE)&(pp.pollutant==POLLUTANT)&(pp.horizon_h==h)
                    &(pp.model=='HC')]
        if len(sub)!=int(te.sum()):raise ValueError(f'Original 2025 prediction count differs: {h}')
        expected=f.loc[te,['assumed_retrospective_issue_utc','target']].copy()
        a=expected.sort_values('assumed_retrospective_issue_utc').reset_index(drop=True)
        b=sub.copy();b['assumed_retrospective_issue_utc']=pd.to_datetime(b['assumed_retrospective_issue_utc'],utc=True)
        b=b.sort_values('assumed_retrospective_issue_utc').reset_index(drop=True)
        if not a.assumed_retrospective_issue_utc.equals(b.assumed_retrospective_issue_utc):
            raise ValueError(f'Original 2025 test origins differ at horizon {h}')
        if not np.allclose(a.target.to_numpy(float),b.actual.to_numpy(float),rtol=0,atol=1e-9):
            raise ValueError(f'Original 2025 targets differ at horizon {h}')
    print('PREFLIGHT PASS — all original 2025 input/code hashes verify and cohorts match.')
    for h,data in summary.items():print(f'  {h}h:',data)
    print('This is POST-OUTCOME EXPLORATORY robustness, not a new independent test.')
    return dict(version=VERSION,checks='passed',input_hashes=entries,cohorts=summary,
                study_scope='post-outcome exploratory retrospective')


def freeze(root,p):
    info=preflight(root,p)
    if p['lock'].exists():raise FileExistsError(f'Existing lock; will not overwrite: {p["lock"]}')
    if p['out_dir'].exists() and any(p['out_dir'].iterdir()):
        raise FileExistsError('Existing robustness results; cannot freeze after results exist')
    info['frozen_utc']=datetime.now(timezone.utc).isoformat()
    info['models']='10 RF seeds, Ridge and HistGradientBoosting, 1h and 12h, HC vs HC_ERA5_RICH'
    info['selection']='Ridge/HGB tuned on 2024 ONLY with 2021-2023 training, then refit through 2024'
    info['inference']='seed dispersion descriptive; 7-day moving-block intervals for each 2025 paired horizon contrast'
    info['important']='2025 effect already examined, results are sensitivity analyses only'
    p['lock'].parent.mkdir(parents=True,exist_ok=True)
    p['lock'].write_text(json.dumps(info,indent=2,sort_keys=True)+'\n')
    print('LOCKED exploratory robustness settings:',p['lock'])


def verify(root,p):
    if not p['lock'].exists():raise FileNotFoundError('Run --stage freeze first')
    lock=json.loads(p['lock'].read_text())
    if lock.get('version')!=VERSION or lock.get('input_hashes')!=input_hashes(p):
        raise ValueError('Robustness lock mismatch; no run permitted')
    original.verify(original.paths(root))
    return lock


def make_estimator(family,param=None,seed=42):
    if family=='RF':
        return RandomForestRegressor(n_estimators=100,max_depth=12,min_samples_leaf=2,
                                     random_state=seed,n_jobs=-1)
    if family=='Ridge':
        return make_pipeline(StandardScaler(),Ridge(alpha=float(param)))
    if family=='HGB':
        return HistGradientBoostingRegressor(max_iter=200,learning_rate=0.05,
           max_leaf_nodes=int(param),l2_regularization=1.0,min_samples_leaf=20,
           random_state=42)
    raise ValueError(f'Unknown model family {family}')


def select_param(family,x_tr,y_tr,x_val,y_val):
    grid=REG_ALPHA_GRID if family=='Ridge' else HGB_LEAVES_GRID
    details=[]
    for param in grid:
        m=make_estimator(family,param=param)
        m.fit(x_tr,y_tr)
        score=float(np.abs(y_val-m.predict(x_val)).mean())
        details.append(dict(setting=param,validation_mae=score))
    choice=min(details,key=lambda d:(d['validation_mae'],d['setting']))['setting']
    return choice,details


def paired_delta(predictions,horizon_1=1,horizon_12=12):
    """Compute matched-origin 12h minus 1h weather gain from two group predictions."""
    records=[]
    for h in (horizon_1,horizon_12):
        d=predictions[h].copy()
        required={'issue','y','pred_hc','pred_rich'}
        if not required.issubset(d.columns):raise ValueError(f'Missing {required-set(d.columns)}')
        if d.issue.duplicated().any():raise ValueError('Duplicate issue time')
        d['gain']=np.abs(d.y-d.pred_hc)-np.abs(d.y-d.pred_rich)
        records.append(d[['issue','gain']].rename(columns={'gain':f'gain_{h}'}))
    matched=records[0].merge(records[1],on='issue',validate='one_to_one')
    if matched.empty:raise ValueError('No matched 2025 origins')
    matched=matched.sort_values('issue').reset_index(drop=True)
    matched['horizon_contrast']=matched[f'gain_{horizon_12}']-matched[f'gain_{horizon_1}']
    return matched


def audit_original_seed42(p,case_preds):
    """RF seed 42 should reproduce 2025 canonical predictions in same environment."""
    orig=pd.read_csv(p['original_pred'])
    checks=[]
    for h in HORIZONS:
        for group in FEATURE_MODELS:
            s=orig.loc[(orig.site_code==SITE)&(orig.pollutant==POLLUTANT)
                       &(orig.horizon_h==h)&(orig.model==group)].copy()
            now=case_preds[(h,group)].copy()
            s['issue']=pd.to_datetime(s.assumed_retrospective_issue_utc,utc=True)
            comparison=now.merge(s[['issue','prediction','actual']],on='issue',validate='one_to_one')
            if len(comparison)!=len(now) or len(comparison)!=len(s):
                raise ValueError(f'RF seed42 cross-check not identical: {h}h/{group}')
            max_diff=float(np.max(np.abs(comparison['pred']-comparison['prediction'])))
            if max_diff>1e-7 or not np.allclose(comparison.y,comparison.actual,rtol=0,atol=1e-9):
                raise ValueError(f'RF seed42 predictions differ from frozen 2025 run: {h}h/{group}, {max_diff}')
            checks.append(dict(horizon_h=h,model=group,n=len(now),max_abs_prediction_difference=max_diff))
    return checks


def run(root,p):
    verify(root,p)
    if p['out_dir'].exists() and any(p['out_dir'].iterdir()):
        raise FileExistsError('Existing robustness result files: refusing overwrite')
    co=eligible(root)
    new_results=[];tuning=[];seed42={};contrasts=[]
    cases=[]
    for family in ('RF','Ridge','HGB'):
        # Prevent tuning model configurations against already-viewed 2025 outcomes.
        settings=RF_SEEDS if family=='RF' else ('tuned_on_2024',)
        for setting in settings:cases.append((family,setting))
    for family,setting in cases:
        per_h={}
        print('RUNNING',family,setting,flush=True)
        for h,(f,tr,te,inner_tr,inner_val) in co.items():
            base=f.loc[te,['assumed_retrospective_issue_utc','target']].copy()
            base=base.rename(columns={'assumed_retrospective_issue_utc':'issue','target':'y'})
            for group in FEATURE_MODELS:
                feats=original.features(POLLUTANT,group)
                if family=='RF':
                    chosen=int(setting);est=make_estimator('RF',seed=chosen)
                else:
                    x0=f.loc[inner_tr,feats].to_numpy(float)
                    y0=f.loc[inner_tr,'target'].to_numpy(float)
                    xv=f.loc[inner_val,feats].to_numpy(float)
                    yv=f.loc[inner_val,'target'].to_numpy(float)
                    chosen,details=select_param(family,x0,y0,xv,yv)
                    for row in details:
                        tuning.append(dict(architecture=family,horizon_h=h,group=group,
                                           setting=row['setting'],val_mae=row['validation_mae'],
                                           selected=row['setting']==chosen,
                                           training_period='target complete before 2024',
                                           validation_period='2024, target complete before 2025'))
                    est=make_estimator(family,param=chosen)
                xt=f.loc[tr,feats].to_numpy(float);yt=f.loc[tr,'target'].to_numpy(float)
                xe=f.loc[te,feats].to_numpy(float)
                est.fit(xt,yt)
                pred=est.predict(xe)
                rec=base.copy();rec['pred']=pred
                if group=='HC':base['pred_hc']=pred
                else:base['pred_rich']=pred
                if family=='RF' and setting==42:
                    seed42[(h,group)]=rec
                new_results.append(pd.DataFrame({
                    'site_code':SITE,'pollutant':POLLUTANT,'horizon_h':h,
                    'architecture':family,'setting':str(setting),'group':group,
                    'issue':base.issue,'actual':base.y,'prediction':pred,'n_train':int(tr.sum())}))
            per_h[h]=base[['issue','y','pred_hc','pred_rich']].copy()
        if family=='RF' and setting==42:
            # Stop immediately if this reproducer differs from the original locked fit.
            audit_original_seed42(p,seed42)
        aligned=paired_delta(per_h)
        delta=aligned.horizon_contrast.to_numpy(float)
        ci=original.bootstrap_ci(aligned.issue,delta,days=7,draws=BOOT_DRAWS,seed=BOOT_SEED)
        gain1=float(aligned.gain_1.mean());gain12=float(aligned.gain_12.mean())
        yield_result=dict(architecture=family,setting=str(setting),n_common_origins=len(aligned),
                          gain_1h_matched=gain1,gain_12h_matched=gain12,
                          difference_12h_minus_1h=float(delta.mean()),ci7_low=ci[0],ci7_high=ci[1],
                          interval_excludes_zero=bool(ci[0]>0 or ci[1]<0))
        print('  RESULT',yield_result,flush=True)
        contrasts.append(yield_result)
    parity=audit_original_seed42(p,seed42)
    # Independently assert the original study's locked contrast is reproduced for RF seed42.
    prim=json.loads(p['original_primary'].read_text())
    orig_est=float(prim['estimate'])
    this=next(row['difference_12h_minus_1h'] for row in contrasts
              if row['architecture']=='RF' and row['setting']=='42')
    if abs(orig_est-this)>1e-9:raise ValueError(f'RF seed42 original contrast mismatch: {this} != {orig_est}')
    df=pd.DataFrame(contrasts)
    rf=df.loc[df.architecture.eq('RF'),'difference_12h_minus_1h'].to_numpy(float)
    synopsis=dict(version=VERSION,scope='POST-OUTCOME EXPLORATORY, retrospective',
                  n_seeds=len(rf),seeds=list(RF_SEEDS),
                  rf_seed_mean=float(rf.mean()),rf_seed_std=float(rf.std(ddof=1)),
                  rf_seed_min=float(rf.min()),rf_seed_max=float(rf.max()),
                  rf_seed_positive=int((rf>0).sum()),
                  rf_seed_ci_positive=int(((df.architecture=='RF')&(df.ci7_low>0)).sum()),
                  seed42_parity=parity,
                  note='RF seeds are model variability, NOT independent test-period replicates; CIs resample 2025 time blocks',
                  data_quality='ERA5 released later than valid time unknown; LAQN per-value ratification unknown')
    p['out_dir'].mkdir(parents=True,exist_ok=False)
    files={'prediction_rows.csv':pd.concat(new_results,ignore_index=True),
           'horizon_contrasts.csv':df,
           'chronological_tuning.csv':pd.DataFrame(tuning)}
    for name,data in files.items():data.to_csv(p['out_dir']/name,index=False)
    synopsis['output_hashes']={name:sha(p['out_dir']/name) for name in files}
    (p['out_dir']/'summary.json').write_text(json.dumps(synopsis,indent=2,sort_keys=True)+'\n')
    print('SUCCESS: wrote',p['out_dir'],flush=True)
    print(json.dumps(synopsis,indent=2,sort_keys=True),flush=True)


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--stage',required=True,choices=('preflight','freeze','verify','run'))
    ap.add_argument('--project-root',type=Path,default=Path(__file__).resolve().parents[2])
    a=ap.parse_args();root=a.project_root.resolve();p=paths(root)
    if a.stage=='preflight':preflight(root,p)
    elif a.stage=='freeze':freeze(root,p)
    elif a.stage=='verify':verify(root,p);print('LOCK VERIFIED — exploratory robustness')
    else:run(root,p)

if __name__=='__main__':main()
