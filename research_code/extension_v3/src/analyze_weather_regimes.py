#!/usr/bin/env python3
"""Exploratory, retrospective effect-modification study from locked 2025 predictions.
No forecasting model retrained, original results read-only. Run preflight/freeze/verify/run.
"""
from __future__ import annotations
import argparse, hashlib, json, math
from datetime import datetime,timezone
from pathlib import Path
import numpy as np
import pandas as pd

VERSION='weather_regimes_exploratory_2025_v1.0'
MODELS=('HC','HC_ERA5_RICH')
REGIMES=('rain','solar','boundary_layer','wind_change')
HORIZONS=(1,12)
BOOT_DRAWS=10000
SEED=20260517
B_DAYS=7
WEATHER_COLS=('precipitation_mm_hour_ending_at_valid_time',
              'solar_radiation_W_m2_hour_ending_at_valid_time',
              'boundary_layer_height_m','wind_u10_m_s','wind_v10_m_s')

def sha(p):
    s=hashlib.sha256()
    with open(p,'rb') as fh:
        for b in iter(lambda:fh.read(1024*1024),b''):s.update(b)
    return s.hexdigest()

def paths(root):
    e=Path(root)/'extension_v3'
    return dict(pred=e/'results/validation_2025_predictions.csv',
        hist=e/'data/era5_marylebone_hourly_valid_time.csv',
        weather=e/'data/era5_marylebone_2025_hourly_valid_time.csv',
        code=e/'src/analyze_weather_regimes.py',
        protocol=e/'docs/WEATHER_REGIMES_EXPLORATORY_PROTOCOL.md',
        lock=e/'protocol/weather_regime_exploratory_lock.json',
        output=e/'results/weather_regime_analysis')

def load_weather(f):
    w=pd.read_csv(f)
    if any(k not in w.columns for k in ('valid_time_utc',*WEATHER_COLS)):
        raise ValueError('Unexpected ERA5 weather schema')
    w['issue']=pd.to_datetime(w.valid_time_utc,utc=True,errors='raise')
    if w.issue.duplicated().any() or w.issue.isna().any():
        raise ValueError('ERA5 duplicate/missing timestamps')
    for c in WEATHER_COLS:
        w[c]=pd.to_numeric(w[c],errors='raise')
    if not np.isfinite(w[list(WEATHER_COLS)].to_numpy()).all():
        raise ValueError('Nonfinite ERA5 weather')
    w=w.sort_values('issue')
    w['wind_change_m_s']=np.sqrt((w.wind_u10_m_s.diff())**2+(w.wind_v10_m_s.diff())**2)
    w.loc[w.issue.diff()!=pd.Timedelta(hours=1),'wind_change_m_s']=np.nan
    return w

def thresholds(hist):
    t=hist[(hist.issue>=pd.Timestamp('2021-01-01T00:00Z')) &
           (hist.issue<pd.Timestamp('2024-01-01T00:00Z'))]
    if len(t)!=26280 or t.issue.diff().dropna().ne(pd.Timedelta(hours=1)).any():
        raise ValueError('Reference-era 2021-2023 hourly grid incomplete')
    return dict(rain_mm=0.1,solar_W_m2=150.0,
        boundary_layer_q25_m=float(t.boundary_layer_height_m.quantile(.25)),
        boundary_layer_q75_m=float(t.boundary_layer_height_m.quantile(.75)),
        wind_change_q25_m_s=float(t.wind_change_m_s.quantile(.25)),
        wind_change_q75_m_s=float(t.wind_change_m_s.quantile(.75)))

def input_hashes(p):
    return {k:sha(p[k]) for k in ('pred','hist','weather','code','protocol')}

def preflight(p):
    for k in ('pred','hist','weather','code','protocol'):
        if not p[k].is_file():raise FileNotFoundError(p[k])
    ref=load_weather(p['hist']);w=load_weather(p['weather'])
    t=thresholds(ref)
    if len(w)!=8760 or w.issue.min()!=pd.Timestamp('2025-01-01T00:00Z') or w.issue.max()!=pd.Timestamp('2025-12-31T23:00Z') or w.issue.diff().dropna().ne(pd.Timedelta(hours=1)).any():
        raise ValueError('2025 ERA5 time grid incomplete')
    info=dict(version=VERSION,source_hashes=input_hashes(p),thresholds=t,
        label='EXPLORATORY after 2025 outcomes viewed; not operational',
        primary_reporting_family='KC1 ozone, four regime-interaction contrasts; 95% Bonferroni-adjusted bootstrap intervals',
        bootstrap_draws=BOOT_DRAWS,days_per_block=B_DAYS,bootstrap_seed=SEED)
    print('PREFLIGHT PASS: source checksums and 2021-2025 ERA5 clocks. No predictions evaluated.')
    print('TRAINING-ERA WEATHER THRESHOLDS:',json.dumps(t,indent=2))
    return info

def freeze(p):
    if p['lock'].exists():raise FileExistsError('Existing protocol lock not overwritten')
    x=preflight(p)
    x['created_utc']=datetime.now(timezone.utc).isoformat()
    p['lock'].parent.mkdir(parents=True,exist_ok=True)
    p['lock'].write_text(json.dumps(x,indent=2)+'\n')
    print('FROZEN EXPLORATORY PROTOCOL:',p['lock'])

def verify(p):
    if not p['lock'].exists():raise FileNotFoundError('Run --stage freeze first')
    expected=json.loads(p['lock'].read_text())
    present=preflight(p)
    for k in present:
        if expected[k]!=present[k]:raise ValueError('Frozen input/protocol/threshold mismatch: '+k)
    print('LOCK VERIFIED: no inputs changed')
    return expected

def define_groups(w,th):
    w=w.copy()
    rules={
     'rain':np.select([w[WEATHER_COLS[0]]>=th['rain_mm'],w[WEATHER_COLS[0]]<th['rain_mm']],['high','low'],default='omit'),
     'solar':np.select([w[WEATHER_COLS[1]]>=th['solar_W_m2'],w[WEATHER_COLS[1]]<th['solar_W_m2']],['high','low'],default='omit'),
     'boundary_layer':np.select([w.boundary_layer_height_m>=th['boundary_layer_q75_m'],w.boundary_layer_height_m<=th['boundary_layer_q25_m']],['high','low'],default='omit'),
     'wind_change':np.select([w.wind_change_m_s>=th['wind_change_q75_m_s'],w.wind_change_m_s<=th['wind_change_q25_m_s']],['high','low'],default='omit')}
    for key,labels in rules.items():w['regime_'+key]=labels
    return w

def matched_gain(pred,site,pol):
    d=pred[(pred.site_code==site)&(pred.pollutant==pol)&pred.horizon_h.isin(HORIZONS)&pred.model.isin(MODELS)].copy()
    if d.empty:raise ValueError(f'No prediction data for {site}/{pol}')
    if d.duplicated(['assumed_retrospective_issue_utc','horizon_h','model']).any():
        raise ValueError('Duplicate prediction origins')
    if d[['actual','prediction']].isna().any().any():raise ValueError('Missing prediction or target')
    d['delta']=(d.actual-d.prediction).abs()
    d['issue']=pd.to_datetime(d.assumed_retrospective_issue_utc,utc=True)
    z=d.pivot(index='issue',columns=['horizon_h','model'],values='delta').dropna()
    expected={(h,m) for h in HORIZONS for m in MODELS}
    if set(z.columns)!=expected:raise ValueError('Missing model/horizon columns')
    # Time-concordant pollutant error gains, positive = weather reduces MAE.
    z=z.sort_index()
    out=pd.DataFrame({'issue':z.index,'gain_1':z[(1,'HC')]-z[(1,'HC_ERA5_RICH')],
                      'gain_12':z[(12,'HC')]-z[(12,'HC_ERA5_RICH')]})
    out['contrast_12_minus_1']=out.gain_12-out.gain_1
    return out.reset_index(drop=True)

def boots_for_groups(d,labels,n=BOOT_DRAWS,seed=SEED):
    dates=d.issue.dt.normalize()
    days=pd.date_range(dates.min(),dates.max(),freq='D',tz='UTC')
    ids=days.get_indexer(dates)
    if (ids<0).any():raise ValueError('Bad calendar-day groups')
    v=d.contrast_12_minus_1.to_numpy(float)
    is_hi=labels=='high';is_lo=labels=='low'
    if is_hi.sum()<60 or is_lo.sum()<60: return None
    counts_hi=np.bincount(ids,weights=is_hi.astype(float),minlength=len(days))
    counts_lo=np.bincount(ids,weights=is_lo.astype(float),minlength=len(days))
    sum_hi=np.bincount(ids,weights=v*is_hi,minlength=len(days))
    sum_lo=np.bincount(ids,weights=v*is_lo,minlength=len(days))
    rng=np.random.default_rng(seed)
    nblocks=math.ceil(len(days)/B_DAYS)
    starts=rng.integers(0,len(days),size=(n,nblocks))
    ix=((starts[:,:,None]+np.arange(B_DAYS)[None,None,:])%len(days)).reshape(n,-1)
    nchi=counts_hi[ix].sum(axis=1);nclo=counts_lo[ix].sum(axis=1)
    valid=(nchi>0)&(nclo>0)
    draws=sum_hi[ix[valid]].sum(axis=1)/nchi[valid]-sum_lo[ix[valid]].sum(axis=1)/nclo[valid]
    return draws

def run(p):
    obj=verify(p)
    if p['output'].exists():raise FileExistsError('Output directory already exists; will not overwrite')
    weather=define_groups(load_weather(p['weather']),obj['thresholds'])
    preds=pd.read_csv(p['pred'])
    needed={'site_code','pollutant','horizon_h','model','assumed_retrospective_issue_utc','actual','prediction'}
    if not needed.issubset(preds):raise ValueError('Unexpected 2025 prediction schema')
    outputs=[];families=[]
    for site in ('KC1','MY1'):
      for pol in ('o3','no2'):
        d=matched_gain(preds,site,pol)
        d=d.merge(weather[['issue']+[f'regime_{i}' for i in REGIMES]],on='issue',how='left',validate='one_to_one')
        if d[f'regime_{REGIMES[0]}'].isna().any():raise ValueError('ERA5 missing at an issue time')
        overall=float(d.contrast_12_minus_1.mean())
        for idx,reg in enumerate(REGIMES):
            vals=d[f'regime_{reg}'].to_numpy()
            low=d.loc[vals=='low','contrast_12_minus_1']
            high=d.loc[vals=='high','contrast_12_minus_1']
            row=dict(site=site,pollutant=pol,regime=reg,n_paired_origins=len(d),
                     n_low=len(low),n_high=len(high),n_omitted=int((vals=='omit').sum()),
                     overall_gain_difference_12_minus_1=overall,
                     mean_low=float(low.mean()) if len(low) else None,
                     mean_high=float(high.mean()) if len(high) else None,
                     regime_interaction_high_minus_low=float(high.mean()-low.mean()) if len(high) and len(low) else None,
                     exploratory=True)
            outputs.append(row)
            if site=='KC1' and pol=='o3':
                bs=boots_for_groups(d,vals,n=BOOT_DRAWS,seed=SEED+idx)
                if bs is None:raise ValueError('Insufficient KC1 ozone weather regime exposure: '+reg)
                u=np.quantile(bs,[.025,.975]);v=np.quantile(bs,[.00625,.99375])
                families.append(dict(regime=reg,n_high=len(high),n_low=len(low),
                    interaction_high_minus_low=float(high.mean()-low.mean()),
                    unadjusted_ci_95_low=float(u[0]),unadjusted_ci_95_high=float(u[1]),
                    bonferroni_4_family_ci_95_low=float(v[0]),bonferroni_4_family_ci_95_high=float(v[1]),
                    family_size=4,draws=BOOT_DRAWS,days_per_block=B_DAYS))
        print(site,pol,'matched origins',len(d),'overall 12-minus-1 gain=',round(overall,4),flush=True)
    p['output'].mkdir(parents=True,exist_ok=False)
    pd.DataFrame(outputs).to_csv(p['output']/'all_site_regime_descriptives.csv',index=False)
    pd.DataFrame(families).to_csv(p['output']/'kc1_ozone_four_regime_interactions.csv',index=False)
    man=dict(version=VERSION,scope='Post-outcome exploratory, retrospective ERA5; NOT operational or confirmatory',
             lock_sha256=sha(p['lock']),source_hashes=obj['source_hashes'],
             thresholds=obj['thresholds'],outputs_sha256={n:sha(p['output']/n) for n in ('all_site_regime_descriptives.csv','kc1_ozone_four_regime_interactions.csv')})
    (p['output']/'run_manifest.json').write_text(json.dumps(man,indent=2)+'\n')
    print('WROTE',p['output'])

def main():
    a=argparse.ArgumentParser()
    a.add_argument('--stage',required=True,choices=('preflight','freeze','verify','run'))
    a.add_argument('--root',default='.')
    args=a.parse_args(); p=paths(args.root)
    if args.stage=='preflight':preflight(p)
    elif args.stage=='freeze':freeze(p)
    elif args.stage=='verify':verify(p)
    else:run(p)

if __name__=='__main__':main()
