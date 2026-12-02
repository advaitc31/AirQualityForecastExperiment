#!/usr/bin/env python3
"""Independent read-only audit of KC1 phase-1 predictions.

Outputs separately named audit files; never overwrites the frozen model or
original results. All reports are secondary/diagnostic and calculated after
phase-1 outcome inspection. Run from any directory:
  python extension_v3/src/audit_replication_phase1.py
"""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
import numpy as np
import pandas as pd

N_DRAWS=2000
SEED=42
BLOCK_DAYS=7
EXPECTED_MODELS={"HC","HC_ERA5_BASIC","HC_ERA5_RICH","HC_ERA5_PREVIOUS_RICH"}
EXPECTED_HORIZONS={1,3,6,12,24}


def sha256(path:Path)->str:
    h=hashlib.sha256()
    with path.open('rb') as fh:
        for block in iter(lambda:fh.read(1 << 20),b''):h.update(block)
    return h.hexdigest()


def bootstrap_ci(issuance_times, effects, days=7, draws=2000, seed=42):
    """Circular moving-calendar-day block bootstrap with hourly count weights."""
    t=pd.to_datetime(issuance_times,utc=True)
    effect=np.asarray(effects,dtype=float)
    if len(t)!=len(effect) or len(t)==0 or not np.isfinite(effect).all():
        raise ValueError('Invalid bootstrap inputs')
    df=pd.DataFrame({'day':t.floor('D'),'effect':effect})
    d=df.groupby('day',sort=True).effect.agg(['sum','count'])
    full=pd.date_range(d.index.min(),d.index.max(),freq='D',tz='UTC')
    d=d.reindex(full,fill_value=0)
    sums=d['sum'].to_numpy(float);counts=d['count'].to_numpy(int)
    n=len(sums)
    if n<days*2:raise ValueError('Time span shorter than two bootstrap blocks')
    rng=np.random.default_rng(seed)
    replicates=[]
    for _ in range(draws):
        starts=rng.integers(0,n,size=int(np.ceil(n/days)))
        ix=np.concatenate([np.arange(start,start+days)%n for start in starts])[:n]
        denom=int(counts[ix].sum())
        if denom: replicates.append(float(sums[ix].sum()/denom))
    if len(replicates)<.99*draws:raise ValueError('Too many empty bootstrap samples')
    return list(map(float,np.quantile(replicates,[.025,.975])))


def audit(root:Path):
    ext=root/'extension_v3'
    results=ext/'results'
    pred=results/'replication_phase1_kc1_2024_predictions.csv'
    summ=results/'replication_phase1_kc1_2024_summary.csv'
    quarter=results/'replication_phase1_kc1_2024_quarter_metrics.csv'
    primary=results/'replication_phase1_kc1_2024_primary.json'
    lock=ext/'protocol/replication_phase1_lock.json'
    for path in [pred,summ,quarter,primary,lock]:
        if not path.is_file():raise FileNotFoundError(path)
    locked=json.loads(lock.read_text())
    for key, rel in [('script','src/extension_replication_phase1.py'),('protocol','docs/REPLICATION_PHASE1_PROTOCOL.md'),('data','data/derived/extension_timebase_retro.csv'),('manifest','docs/extension_timebase_manifest.json')]:
        expected=locked.get('hashes',{}).get(key)
        actual=sha256(ext/rel)
        if expected!=actual:raise AssertionError(f'Frozen {key} hash mismatch: refuse to audit ambiguous version')
    p=pd.read_csv(pred,parse_dates=['pollution_hour_start_utc','assumed_retrospective_issue_utc','target_hour_start_utc','target_hour_end_utc'])
    if len(p)!=312364:raise AssertionError(f'Unexpected prediction count: {len(p)}')
    if p.isna().any().any():raise AssertionError('Null prediction field')
    if p.duplicated(['site_code','pollutant','horizon_h','model','pollution_hour_start_utc']).any():
        raise AssertionError('Duplicate prediction identity')
    if set(p.model)!=EXPECTED_MODELS or set(p.horizon_h)!=EXPECTED_HORIZONS or set(p.pollutant)!={'o3','no2'} or set(p.site_code)!={'KC1'}:
        raise AssertionError('Unexpected model or cohort')
    if not (p.assumed_retrospective_issue_utc==p.pollution_hour_start_utc+pd.Timedelta(hours=1)).all():
        raise AssertionError('Forecast issue clock mismatch')
    if not (p.target_hour_start_utc==p.pollution_hour_start_utc+pd.to_timedelta(p.horizon_h,unit='h')).all():
        raise AssertionError('Target horizon mismatch')
    if not (p.target_hour_end_utc==p.target_hour_start_utc+pd.Timedelta(hours=1)).all():
        raise AssertionError('Target end clock mismatch')
    if not ((p.assumed_retrospective_issue_utc>=pd.Timestamp('2024-01-01T00:00Z')) & (p.target_hour_end_utc<=pd.Timestamp('2025-01-01T00:00Z'))).all():
        raise AssertionError('Evaluation clock outside frozen cutoff')
    annual=pd.read_csv(summ);priorq=pd.read_csv(quarter)
    p['abserr']=(p.actual-p.prediction).abs()
    p['sqerr']=(p.actual-p.prediction)**2
    ann=p.groupby(['site_code','pollutant','horizon_h','model'],as_index=False).agg(n_test=('actual','size'),MAE=('abserr','mean'),mse=('sqerr','mean'))
    ann['RMSE']=np.sqrt(ann.pop('mse'))
    comp=ann.merge(annual,on=['site_code','pollutant','horizon_h','model'],validate='one_to_one',suffixes=('_derived','_reported'))
    if len(comp)!=40:raise AssertionError('Annual metric group count mismatch')
    for col in ['n_test','MAE','RMSE']:
        if not np.allclose(comp[col+'_derived'],comp[col+'_reported'],atol=1e-10,rtol=0):
            raise AssertionError('Annual metric mismatch: '+col)
    # Original quarterly metrics are reproducible under *origin-hour-start*
    # quarters, but issue-time quarters are the defensible reporting convention.
    p['legacy_origin_quarter']=p.pollution_hour_start_utc.dt.quarter
    p['issue_quarter']=p.assumed_retrospective_issue_utc.dt.quarter
    oq=p.groupby(['site_code','pollutant','horizon_h','legacy_origin_quarter','model'],as_index=False).agg(n_test=('actual','size'),MAE=('abserr','mean'),mse=('sqerr','mean'))
    oq['RMSE']=np.sqrt(oq.pop('mse'));oq=oq.rename(columns={'legacy_origin_quarter':'quarter'})
    old=oq.merge(priorq,on=['site_code','pollutant','horizon_h','quarter','model'],suffixes=('_derived','_reported'),validate='one_to_one')
    if len(old)!=160:raise AssertionError('Quarterly metric count mismatch')
    for col in ['n_test','MAE','RMSE']:
        if not np.allclose(old[col+'_derived'],old[col+'_reported'],atol=1e-10,rtol=0):
            raise AssertionError('Legacy quarter metrics mismatch: '+col)
    cq=p.groupby(['site_code','pollutant','horizon_h','issue_quarter','model'],as_index=False).agg(n_test=('actual','size'),MAE=('abserr','mean'),mse=('sqerr','mean'))
    cq['RMSE']=np.sqrt(cq.pop('mse'));cq=cq.rename(columns={'issue_quarter':'quarter'}).sort_values(['pollutant','horizon_h','quarter','model'])
    print('All 40 annual and 160 original quarterly model metrics independently reproduced.')
    out=[];quarter_contrasts=[]
    for pollutant in ('o3','no2'):
        subset=p.loc[p.pollutant==pollutant]
        label=subset.groupby(['pollution_hour_start_utc','horizon_h']).actual.agg(['min','max','count'])
        if (label['count']!=4).any() or (label['max']-label['min']>1e-10).any():raise AssertionError('Unmatched model labels')
        wide=subset.pivot(index=['pollution_hour_start_utc','horizon_h'],columns='model',values='prediction')
        actual=label['min'].reindex(wide.index)
        gain=(actual-wide['HC']).abs()-(actual-wide['HC_ERA5_RICH']).abs()
        g1=gain.xs(1,level='horizon_h');g12=gain.xs(12,level='horizon_h')
        matched=g1.to_frame('gain_1h').join(g12.to_frame('gain_12h'),how='inner').dropna()
        delta=matched.gain_12h-matched.gain_1h
        issue=matched.index+pd.Timedelta(hours=1)
        ci_issue=bootstrap_ci(issue,delta)
        ci_legacy=bootstrap_ci(matched.index,delta)
        row={'pollutant':pollutant,'n_common_origins':len(delta),'estimate_ug_m3':float(delta.mean()),
             'original_origin_start_ci_95':ci_legacy,'corrected_issue_day_ci_95':ci_issue,
             'corrected_ci_excludes_zero':bool(ci_issue[0]>0 or ci_issue[1]<0),
             'n_nonempty_days_original_clock':int(len(pd.unique(matched.index.floor('D')))),
             'n_nonempty_days_issue_clock':int(len(pd.unique(issue.floor('D')))),
             'n_calendar_days_original_clock':int((matched.index.floor('D').max()-matched.index.floor('D').min()).days+1),
             'n_calendar_days_issue_clock':int((issue.floor('D').max()-issue.floor('D').min()).days+1)}
        out.append(row)
        frame=matched.copy();frame['quarter']=issue.quarter;frame['contrast']=delta
        fq=frame.groupby('quarter').agg(n=('contrast','size'),gain_1h=('gain_1h','mean'),gain_12h=('gain_12h','mean'),contrast=('contrast','mean')).reset_index()
        fq['pollutant']=pollutant
        quarter_contrasts.append(fq)
    original=json.loads(primary.read_text())
    o3=next(z for z in out if z['pollutant']=='o3')
    if abs(o3['estimate_ug_m3']-original['estimate_ug_m3'])>1e-10:
        raise AssertionError('Primary estimate not independently reproducible')
    if not np.allclose(o3['original_origin_start_ci_95'],original['bootstrap_95pct_ci_7day'],rtol=0,atol=1e-10):
        raise AssertionError('Primary bootstrap not independently reproducible')
    result={'status':'independent_metric_and_timing_audit_pass',
        'note':'Performed after phase-1 outcomes were examined: correct issue-day grouping is a documented reporting correction; never treat it as preregistered new evidence.',
        'scope':'Retrospective; ERA5 release times and LAQN per-value ratification unverified; no operational claims.',
        'rows':len(p),'models_per_site_pollutant_horizon':4,
        'annual_metric_groups_verified':len(comp),'original_quarter_groups_verified':len(old),
        'source_prediction_sha256':sha256(pred),'source_primary_sha256':sha256(primary),
        'frozen_lock_verified':True,
        'daily_and_quarterly_reporting_issue':'Original code grouped by pollutant-hour start; actual assumed issuance is one hour later. Correction affects bootstrap day counts and occasional quarterly assignment; not fitted forecasts.',
        'primary_and_no2':out}
    outjson=results/'replication_phase1_independent_audit.json'
    outq=results/'replication_phase1_corrected_issue_quarter_metrics.csv'
    outcontrast=results/'replication_phase1_issue_quarter_contrasts.csv'
    for path in (outjson,outq,outcontrast):
        if path.exists():raise FileExistsError(f'Non-overwrite audit output exists: {path}')
    outjson.write_text(json.dumps(result,indent=2)+'\n')
    cq.to_csv(outq,index=False)
    pd.concat(quarter_contrasts,ignore_index=True).to_csv(outcontrast,index=False)
    print('WROTE:',outjson)
    print('WROTE:',outq)
    print('WROTE:',outcontrast)
    print(json.dumps(out,indent=2))
    return result

if __name__=='__main__':
    audit(Path(__file__).resolve().parents[2])
