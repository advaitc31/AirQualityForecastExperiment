#!/usr/bin/env python3
"""Exploratory, SAME-STATION Heathrow-versus-ERA5 retrospective forecast comparison.

Work is isolated under extension_v3/results/weather_source_comparison/.
All original 2024 and 2025 outputs are READ ONLY. Run: preflight, freeze, verify, run.
Results from 2024 have already been inspected in prior research; this is NOT an
independent confirmatory holdout and does NOT establish real-time feasibility.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import math
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import r2_score

VERSION='weather_source_exploratory_2024_v1.0'
POLLUTANTS=('pm25','pm10','o3','no2')
HORIZONS=(1,3,6,12,24)
LAGS=(0,1,2,5,23)
MODELS=('HC','HEATHROW','ERA5_BASIC_END','ERA5_RICH_END','ERA5_RICH_PREVIOUS')
BASIC=('temperature','humidity','pressure','wind_u','wind_v')
RICH_EXTRA=('precipitation','solar_radiation','boundary_layer_height')
COMPARE=(('HC','HEATHROW'),('HC','ERA5_BASIC_END'),('HC','ERA5_RICH_END'),
         ('HEATHROW','ERA5_BASIC_END'),('ERA5_BASIC_END','ERA5_RICH_END'),
         ('ERA5_RICH_PREVIOUS','ERA5_RICH_END'))
TRAIN_CUTOFF=pd.Timestamp('2024-01-01T00:00:00Z')
END=pd.Timestamp('2025-01-01T00:00:00Z')
START=pd.Timestamp('2021-01-01T00:00:00Z')
RF=dict(n_estimators=100,max_depth=12,min_samples_leaf=2,random_state=42,n_jobs=-1)
BOOT_DRAWS=2000
BLOCK_DAYS=7
BOUNDS={'pm25':(0,500),'pm10':(0,600),'o3':(0,300),'no2':(0,400),
        'temperature':(-20,45),'humidity':(0,100),'pressure':(900,1100),
        'wind_speed':(0,60),'wind_direction':(0,360)}
EXPECTED_HOURS=35064


def sha(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
    return h.hexdigest()


def getpaths(root):
    root=Path(root)
    e=root/'extension_v3'
    out=e/'results/weather_source_comparison'
    return dict(raw=root/'data/raw/london_heathrow_data.csv',
                era=e/'data/era5_marylebone_hourly_valid_time.csv',
                script=e/'src/compare_weather_sources.py',
                protocol=e/'docs/WEATHER_SOURCE_EXPLORATORY_PROTOCOL.md',
                out=out,lock=e/'protocol/weather_source_exploratory_lock.json',
                preflight=e/'docs/weather_source_preflight.json',
                preds=out/'predictions.csv',metrics=out/'annual_metrics.csv',
                quarterly=out/'quarterly_metrics.csv',contrasts=out/'paired_contrasts.csv',
                manifest=out/'run_manifest.json')


def to_utc(values):
    x=pd.to_datetime(values,utc=True,errors='raise')
    if x.isna().any() or not x.dt.minute.eq(0).all() or not x.dt.second.eq(0).all():
        raise ValueError('Bad hourly UTC timestamp')
    return x


def relative_humidity(temp,dew):
    return np.clip(100*np.exp(17.625*dew/(243.04+dew)-17.625*temp/(243.04+temp)),0,100)


def load_data(p):
    for key in ('raw','era','script','protocol'):
        if not p[key].is_file():raise FileNotFoundError(str(p[key]))
    raw=pd.read_csv(p['raw'])
    orig_cols=['timestamp',*POLLUTANTS,'temperature','humidity','pressure','wind_speed','wind_direction']
    if any(k not in raw for k in orig_cols):raise ValueError('Missing original Heathrow/raw columns')
    raw['timestamp']=to_utc(raw['timestamp'])
    raw=raw.sort_values('timestamp').reset_index(drop=True)
    hours=pd.date_range(START,END-pd.Timedelta(hours=1),freq='h',tz='UTC')
    if len(raw)!=EXPECTED_HOURS or not pd.DatetimeIndex(raw.timestamp).equals(hours):
        raise ValueError('Original data hourly grid is incorrect')
    wx=pd.read_csv(p['era'])
    fields=('temperature_C','dewpoint_C','surface_pressure_hPa',
            'wind_u10_m_s','wind_v10_m_s','precipitation_mm_hour_ending_at_valid_time',
            'solar_radiation_W_m2_hour_ending_at_valid_time','boundary_layer_height_m')
    if any(k not in wx for k in ['valid_time_utc',*fields]):
        raise ValueError('ERA5 fields are missing')
    wx['valid_time_utc']=to_utc(wx.valid_time_utc)
    wx=wx.sort_values('valid_time_utc').reset_index(drop=True)
    if len(wx)!=EXPECTED_HOURS or not pd.DatetimeIndex(wx.valid_time_utc).equals(hours):
        raise ValueError('ERA5 UTC hourly grid mismatch')
    for col,(lo,hi) in BOUNDS.items():
        raw[col]=pd.to_numeric(raw[col],errors='coerce')
        raw.loc[~raw[col].between(lo,hi),col]=np.nan
    for col in fields:wx[col]=pd.to_numeric(wx[col],errors='coerce')
    if not np.isfinite(wx[list(fields)].to_numpy(dtype=float)).all():
        raise ValueError('ERA5 NaN/inf values')
    wx['humidity']=relative_humidity(wx.temperature_C,wx.dewpoint_C)
    wdd=np.deg2rad(raw.wind_direction)
    # Preserve original project's sign/directional representation, not a claim
    # about meteorological u/v direction. Sign changes alone are invertible.
    raw['hw_wind_u']=raw.wind_speed*np.sin(wdd)
    raw['hw_wind_v']=raw.wind_speed*np.cos(wdd)
    for src,dst in [('temperature','temperature'),('humidity','humidity'),
                    ('pressure','pressure'),('hw_wind_u','wind_u'),('hw_wind_v','wind_v')]:
        raw['heathrow_'+dst]=raw[src]
    wx_names={'temperature':'temperature_C','humidity':'humidity',
              'pressure':'surface_pressure_hPa','wind_u':'wind_u10_m_s',
              'wind_v':'wind_v10_m_s','precipitation':'precipitation_mm_hour_ending_at_valid_time',
              'solar_radiation':'solar_radiation_W_m2_hour_ending_at_valid_time',
              'boundary_layer_height':'boundary_layer_height_m'}
    # ERA5 END: valid at t+1 (same completed pollution hour [t,t+1)).
    # ERA5 PREVIOUS: valid at t (the preceding completed hour for accumulations).
    # Either alignment remains a RETROSPECTIVE reanalysis, not a weather forecast.
    for suff,delta in [('end',1),('previous',0)]:
        w=wx[['valid_time_utc',*wx_names.values()]].rename(columns={v:f'era5_{suff}_{k}' for k,v in wx_names.items()})
        w=w.rename(columns={'valid_time_utc':'weather_valid_time_utc'})
        raw['_weather_key']=raw.timestamp+pd.Timedelta(hours=delta)
        raw=raw.merge(w,left_on='_weather_key',right_on='weather_valid_time_utc',
                      how='left',validate='one_to_one')
        raw=raw.drop(columns=['weather_valid_time_utc','_weather_key'])
    raw['issue']=raw.timestamp+pd.Timedelta(hours=1)
    # Calendar is computed at the same assumed issuance time for EVERY model.
    for name,arr,period in [('hour',raw.issue.dt.hour.to_numpy(),24),
                            ('dow',raw.issue.dt.dayofweek.to_numpy(),7),
                            ('doy',raw.issue.dt.dayofyear.to_numpy(),365.25)]:
        raw[f'{name}_sin']=np.sin(2*np.pi*arr/period)
        raw[f'{name}_cos']=np.cos(2*np.pi*arr/period)
        if name!='dow':
            raw[f'{name}_sin2']=np.sin(4*np.pi*arr/period)
            raw[f'{name}_cos2']=np.cos(4*np.pi*arr/period)
    if raw.timestamp.duplicated().any():raise ValueError('Duplicate timestamps after merging')
    return raw


def model_features(pol,model):
    common=[f'{pol}_lag_{x}' for x in LAGS]
    common+=['hour_sin','hour_cos','hour_sin2','hour_cos2','dow_sin','dow_cos',
             'doy_sin','doy_cos','doy_sin2','doy_cos2']
    if model=='HC':return common
    if model=='HEATHROW':return common+['heathrow_'+k for k in BASIC]
    if model=='ERA5_BASIC_END':return common+['era5_end_'+k for k in BASIC]
    if model=='ERA5_RICH_END':return common+['era5_end_'+k for k in BASIC+RICH_EXTRA]
    if model=='ERA5_RICH_PREVIOUS':return common+['era5_previous_'+k for k in BASIC+RICH_EXTRA]
    raise KeyError(model)


def build_frame(raw,pol,h):
    d=raw.copy()
    for lag in LAGS:d[f'{pol}_lag_{lag}']=d[pol].shift(lag)
    d['target']=d[pol].shift(-h)
    d['target_hour_start']=d.timestamp+pd.Timedelta(hours=h)
    d['target_hour_end']=d.target_hour_start+pd.Timedelta(hours=1)
    req=set(['target']).union(*[set(model_features(pol,m)) for m in MODELS])
    valid=d[list(req)].notna().all(axis=1)
    train=valid & d.timestamp.ge(START) & d.target_hour_end.le(TRAIN_CUTOFF)
    test=valid & d.issue.ge(TRAIN_CUTOFF) & d.issue.lt(END) & d.target_hour_end.le(END)
    assert not (d.loc[train,'target_hour_end']>TRAIN_CUTOFF).any()
    assert not (d.loc[test,'target_hour_end']>END).any()
    return d,train,test


def source_hashes(p):
    return {k:sha(p[k]) for k in ('raw','era','script','protocol')}


def preflight(p):
    raw=load_data(p)
    counts=[]
    for pol in POLLUTANTS:
        for h in HORIZONS:
            d,tr,te=build_frame(raw,pol,h)
            ntr,nte=int(tr.sum()),int(te.sum())
            if ntr<1000 or nte<300:raise ValueError(f'Insufficient sample {pol} {h}h: {ntr}/{nte}')
            counts.append(dict(pollutant=pol,horizon_h=h,train=ntr,test=nte))
    payload=dict(version=VERSION,inputs_sha256=source_hashes(p),cohort=counts,
                 prior_2024_results_examined=True,statistical_scope='EXPLORATORY, not untouched holdout',
                 information_scope='retrospective measured weather and ERA5 reanalysis; publication delays unknown')
    p['preflight'].parent.mkdir(parents=True,exist_ok=True)
    if p['preflight'].exists() and json.loads(p['preflight'].read_text())!=payload:
        raise ValueError('Preflight changed; halt and investigate')
    if not p['preflight'].exists():p['preflight'].write_text(json.dumps(payload,indent=2)+'\n')
    print('PREFLIGHT PASS: all weather sources on identical training/test rows for each pollutant+horizon')
    for x in counts:print('{pollutant:4s} {horizon_h:2d}h train={train:5d} test={test:5d}'.format(**x))
    print('No models fitted. This experiment is EXPLORATORY; the 2024 data have already been examined.')
    return payload


def lock(p):
    if p['lock'].exists():raise FileExistsError('Weather-source lock already exists; not overwriting')
    payload=preflight(p)
    obj=dict(version=VERSION,created_utc=datetime.now(timezone.utc).isoformat(),
             inputs_sha256=source_hashes(p),preflight_sha256=sha(p['preflight']),
             cohort=payload['cohort'],label='EXPLORATORY retrospective 2024 weather-source comparison',
             models=list(MODELS),horizons=list(HORIZONS),pollutants=list(POLLUTANTS),
             rf_params={k:v for k,v in RF.items() if k!='n_jobs'},
             inference='Descriptive paired 7-day bootstrap 95% CIs, no confirmatory significance claims')
    p['lock'].parent.mkdir(parents=True,exist_ok=True)
    p['lock'].write_text(json.dumps(obj,indent=2)+'\n')
    print('FROZEN (exploratory protocol only):',p['lock'])


def verify(p):
    if not p['lock'].exists():raise FileNotFoundError('Freeze first')
    obj=json.loads(p['lock'].read_text())
    if obj.get('version')!=VERSION or obj['inputs_sha256']!=source_hashes(p):
        raise ValueError('Locked inputs changed; do not run')
    if sha(p['preflight'])!=obj['preflight_sha256']:
        raise ValueError('Locked preflight changed; do not run')
    if obj['cohort']!=json.loads(p['preflight'].read_text())['cohort']:
        raise ValueError('Cohort counts do not match lock')
    print('LOCK VERIFIED: exploratory weather-source protocol')
    return obj


def score(group):
    y=group.actual.to_numpy(dtype=float)
    v=group.prediction.to_numpy(dtype=float)
    return dict(n=len(group),MAE=float(np.mean(np.abs(y-v))),RMSE=float(np.sqrt(np.mean((y-v)**2))),
                R2=float(r2_score(y,v)) if len(y)>1 else None)


def summarise(pred):
    annual=[];quarter=[];contrasts=[]
    for (pol,h,model),g in pred.groupby(['pollutant','horizon_h','model'],sort=True):
        annual.append(dict(pollutant=pol,horizon_h=h,model=model,**score(g)))
        g=g.copy()
        g['quarter']=g.issue_utc.dt.to_period('Q').astype(str)
        for q,qq in g.groupby('quarter'):
            quarter.append(dict(pollutant=pol,horizon_h=h,model=model,quarter=q,**score(qq)))
    for (pol,h),g in pred.groupby(['pollutant','horizon_h'],sort=True):
        pv=g.pivot(index='issue_utc',columns='model',values='prediction')
        if set(pv.columns)!=set(MODELS) or pv.isna().any().any():
            raise ValueError('Unmatched model predictions')
        y=g.groupby('issue_utc')['actual'].agg(['nunique','first']).sort_index()
        if y['nunique'].max()!=1 or not y.index.equals(pv.index):
            raise ValueError('Inconsistent targets/origins')
        true=y['first'].to_numpy(dtype=float)
        errors={m:np.abs(true-pv[m].to_numpy(dtype=float)) for m in MODELS}
        issues=pv.index
        groups=pd.date_range(issues.min().normalize(),issues.max().normalize(),freq='D',tz='UTC')
        dayids=groups.get_indexer(issues.normalize())
        if (dayids<0).any():raise ValueError('bad issue day indexing')
        nd=len(groups)
        counts=np.bincount(dayids,minlength=nd)
        rng=np.random.default_rng(42+POLLUTANTS.index(pol)*100+h)
        nblocks=math.ceil(nd/BLOCK_DAYS)
        starts=rng.integers(0,nd,size=(BOOT_DRAWS,nblocks))
        block_ids=(starts[:,:,None]+np.arange(BLOCK_DAYS)[None,None,:])%nd
        ix=block_ids.reshape(BOOT_DRAWS,-1)
        denominator=counts[ix].sum(axis=1)
        if not (denominator>0).all():raise ValueError('zero observations in bootstrap')
        for a,b in COMPARE:
            delta=errors[a]-errors[b]  # positive => model B has LOWER MAE
            sums=np.bincount(dayids,weights=delta,minlength=nd)
            boots=sums[ix].sum(axis=1)/denominator
            ci=np.quantile(boots,[.025,.975]);mean=float(delta.mean())
            contrasts.append(dict(pollutant=pol,horizon_h=h,model_a=a,model_b=b,
                n_matched=len(delta),MAE_gain_of_b_vs_a=mean,
                percent_of_model_a_MAE=100*mean/float(errors[a].mean()),
                exploratory_7day_CI_low=float(ci[0]),exploratory_7day_CI_high=float(ci[1]),
                scope='post-2024-examination exploratory; intervals unadjusted for multiple comparisons'))
    return pd.DataFrame(annual),pd.DataFrame(quarter),pd.DataFrame(contrasts)


def run(p):
    obj=verify(p)
    if any(p[k].exists() for k in ('preds','metrics','quarterly','contrasts','manifest')):
        raise FileExistsError('An output already exists; never overwrite completed predictions')
    raw=load_data(p)
    parts=[]
    for pol in POLLUTANTS:
        for h in HORIZONS:
            d,tr,te=build_frame(raw,pol,h)
            ytr=d.loc[tr,'target'].to_numpy(dtype=float)
            yte=d.loc[te,'target'].to_numpy(dtype=float)
            print(f'{pol} {h}h train={len(ytr)} test={len(yte)}',flush=True)
            for model in MODELS:
                f=model_features(pol,model)
                est=RandomForestRegressor(**RF)
                est.fit(d.loc[tr,f].to_numpy(dtype=float),ytr)
                yp=est.predict(d.loc[te,f].to_numpy(dtype=float))
                parts.append(pd.DataFrame(dict(
                    pollutant=pol,horizon_h=h,model=model,
                    issue_utc=d.loc[te,'issue'].dt.strftime('%Y-%m-%dT%H:%M:%SZ').to_numpy(),
                    target_hour_start_utc=d.loc[te,'target_hour_start'].dt.strftime('%Y-%m-%dT%H:%M:%SZ').to_numpy(),
                    actual=yte,prediction=yp)))
    pred=pd.concat(parts,ignore_index=True)
    pred['issue_utc']=to_utc(pred['issue_utc'])
    annual,quarter,contrasts=summarise(pred)
    p['out'].mkdir(parents=True,exist_ok=True)
    outpred=pred.copy()
    outpred['issue_utc']=outpred.issue_utc.dt.strftime('%Y-%m-%dT%H:%M:%SZ')
    outpred.to_csv(p['preds'],index=False)
    annual.to_csv(p['metrics'],index=False)
    quarter.to_csv(p['quarterly'],index=False)
    contrasts.to_csv(p['contrasts'],index=False)
    meta=dict(version=VERSION,status='completed',lock_sha256=sha(p['lock']),
              output_hashes={k:sha(p[k]) for k in ('preds','metrics','quarterly','contrasts')},
              n_predictions=len(pred),n_annual_metric_rows=len(annual),
              n_quarterly_metric_rows=len(quarter),n_paired_contrasts=len(contrasts),
              caveat='Exploratory; not a fresh holdout. Heathrow original source-time semantics unresolved; ERA5 reanalysis not available at valid time; no claims of real-time operation.')
    p['manifest'].write_text(json.dumps(meta,indent=2)+'\n')
    print('COMPLETE, exploratory retrospective source-comparison. Outputs:',p['out'])
    print('Rows:',len(pred),'annual:',len(annual),'quarterly:',len(quarter),'contrasts:',len(contrasts))


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--stage',choices=('preflight','freeze','verify','run'),required=True)
    ap.add_argument('--root',default='.')
    args=ap.parse_args()
    p=getpaths(args.root)
    if args.stage=='preflight':preflight(p)
    if args.stage=='freeze':lock(p)
    if args.stage=='verify':verify(p)
    if args.stage=='run':run(p)

if __name__=='__main__':main()
