#!/usr/bin/env python3
"""Prospectively specified *retrospective* 2025 extension of the 2024 KC1 RF study.

No original or 2024-result files are modified. Commands: preflight, freeze, verify, run.
The year 2025 was downloaded and coverage-inspected before this protocol was finalized;
no 2025 forecast-performance results were examined during protocol specification.
ERA5 validity is NOT its operational release time; LAQN QC ratification is unknown.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import math
import os
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor

VERSION='retrospective_2025_v1.0'
SITES=('KC1','MY1')
POLLUTANTS=('o3','no2')
HORIZONS=(1,3,6,12,24)
LAGS=(0,1,2,5,23)
MODELS=('HC','HC_ERA5_BASIC','HC_ERA5_RICH','HC_ERA5_PREVIOUS_RICH')
WX_BASE=('temperature_C','derived_relative_humidity_pct','surface_pressure_hPa','wind_u10_m_s','wind_v10_m_s')
WX_ADD=('precipitation_mm_hour_ending_at_valid_time','solar_radiation_W_m2_hour_ending_at_valid_time','boundary_layer_height_m')
WEATHER_RAW=('temperature_C','dewpoint_C','wind_u10_m_s','wind_v10_m_s',
    'surface_pressure_hPa','precipitation_mm_hour_ending_at_valid_time',
    'solar_radiation_W_m2_hour_ending_at_valid_time','boundary_layer_height_m')
RF=dict(n_estimators=100,max_depth=12,min_samples_leaf=2,random_state=42,n_jobs=-1)
BOOT_DRAWS=2000
BOOT_SEED=42
CUTOFF=pd.Timestamp('2025-01-01T00:00:00Z')
END=pd.Timestamp('2026-01-01T00:00:00Z')
QC={'o3':(0.0,300.0),'no2':(0.0,400.0)}


def sha(p):
    h=hashlib.sha256()
    with Path(p).open('rb') as f:
        for b in iter(lambda:f.read(2**20),b''):h.update(b)
    return h.hexdigest()


def paths(root):
    e=Path(root)/'extension_v3'
    return dict(
        old=e/'data/derived/extension_timebase_retro.csv',
        old_man=e/'docs/extension_timebase_manifest.json',
        era=e/'data/era5_marylebone_2025_hourly_valid_time.csv',
        era_man=e/'data/era5_marylebone_2025_hourly_valid_time.audit.json',
        laqn=e/'data/laqn_multisite/laqn_my1_kc1_2025_unshifted.csv',
        laqn_man=e/'docs/laqn_my1_kc1_2025_manifest.json',
        laqn_coverage=e/'docs/laqn_my1_kc1_2025_coverage.csv',
        derived=e/'data/derived/extension_timebase_2021_2025_v1.csv',
        derived_man=e/'docs/extension_2025_timebase_manifest.json',
        preflight=e/'docs/2025_validation_preflight.json',
        script=e/'src/validate_2025_extension.py',
        protocol=e/'docs/VALIDATION_2025_PROTOCOL_V1.md',
        lock=e/'protocol/validation_2025_lock.json',
        pred=e/'results/validation_2025_predictions.csv',
        metrics=e/'results/validation_2025_metrics.csv',
        quarterly=e/'results/validation_2025_quarterly_metrics.csv',
        contrasts=e/'results/validation_2025_contrasts.csv',
        primary=e/'results/validation_2025_primary.json')


def rh(t,td):
    v=100*np.exp((17.625*td/(243.04+td))-(17.625*t/(243.04+t)))
    return np.clip(v,0,100)


def exact_hour_series(series):
    t=pd.to_datetime(series,utc=True,errors='raise')
    if t.isna().any() or t.dt.minute.ne(0).any() or t.dt.second.ne(0).any():
        raise ValueError('Invalid UTC hour labels')
    return t


def validate_sources(p):
    for k in ('old','old_man','era','era_man','laqn','laqn_man','laqn_coverage','script','protocol'):
        if not p[k].is_file():raise FileNotFoundError(f'Missing {p[k]}')
    o=json.loads(p['old_man'].read_text())
    e=json.loads(p['era_man'].read_text())
    l=json.loads(p['laqn_man'].read_text())
    if o.get('schema')!='retro_hour_beginning_clock_v1':raise ValueError('Old timebase schema changed')
    for key,meta,file_key in [('old',o,'derived_sha256'),('era',e,'output_csv_sha256'),('laqn',l,'consolidated_sha256')]:
        if sha(p[key])!=meta[file_key]:raise ValueError(f'SHA256 mismatch for {key}')
    if e.get('year')!=2025 or l.get('year')!=2025:raise ValueError('2025 source metadata mismatch')
    return {key:sha(p[key]) for key in ('old','old_man','era','era_man','laqn','laqn_man','laqn_coverage')}


def validate_grid(df,col,expected,site=None):
    d=exact_hour_series(df[col])
    if len(d)!=len(expected) or not pd.DatetimeIndex(d).equals(expected):
        raise ValueError(f'Unexpected or gapped hourly calendar for {site or col}')


def create_derived(root,p):
    source_hashes=validate_sources(p)
    if p['derived'].exists() or p['derived_man'].exists():
        if not (p['derived'].exists() and p['derived_man'].exists()):
            raise FileExistsError('Incomplete derived file and manifest pair')
        doc=json.loads(p['derived_man'].read_text())
        if doc.get('source_hashes')!=source_hashes or sha(p['derived'])!=doc.get('derived_sha256'):
            raise ValueError('Existing 2025 derived data mismatch: no overwrite is allowed')
        return doc
    old=pd.read_csv(p['old'])
    if len(old)!=70128 or set(old.site_code.unique())!=set(SITES):
        raise ValueError('Unexpected 2021–2024 timebase')
    old['pollution_hour_start_utc']=exact_hour_series(old['pollution_hour_start_utc'])
    old['pollution_hour_end_utc']=exact_hour_series(old['pollution_hour_end_utc'])
    old['assumed_retrospective_issue_utc']=exact_hour_series(old['assumed_retrospective_issue_utc'])
    year25=pd.date_range(CUTOFF,END-pd.Timedelta(hours=1),freq='h',tz='UTC')
    t=pd.read_csv(p['laqn'])
    if len(t)!=17520 or t.duplicated(['site_code','MeasurementDateGMT']).any():
        raise ValueError('2025 LAQN row count or duplicate keys failed')
    t['pollution_hour_start_utc']=exact_hour_series(t.MeasurementDateGMT)
    rows=[]
    for site in SITES:
        s=t[t.site_code==site].sort_values('pollution_hour_start_utc').reset_index(drop=True)
        validate_grid(s,'pollution_hour_start_utc',year25,site)
        n=pd.DataFrame({c:np.nan for c in old.columns},index=range(len(s)))
        n['site_code']=site
        n['pollution_hour_start_utc']=s['pollution_hour_start_utc']
        n['pollution_hour_end_utc']=s['pollution_hour_start_utc']+pd.Timedelta(hours=1)
        n['assumed_retrospective_issue_utc']=n['pollution_hour_end_utc']
        n['source_quality_flag']='LAQN_bulk_2025_unknown_ratification'
        for pollutant in ('o3','no2','pm10','pm25'):
            n[pollutant]=pd.to_numeric(s[f'{pollutant}_ug_m3'],errors='coerce')
        rows.append(n)
    new=pd.concat(rows,ignore_index=True)
    w=pd.read_csv(p['era']);w['valid_time_utc']=exact_hour_series(w.valid_time_utc)
    validate_grid(w,'valid_time_utc',year25,'ERA5')
    if not set(WEATHER_RAW).issubset(w.columns):raise ValueError('Missing ERA5 weather variables')
    for c in WEATHER_RAW:
        w[c]=pd.to_numeric(w[c],errors='raise')
    if w[list(WEATHER_RAW)].isna().any().any():raise ValueError('Missing weather')
    w['derived_relative_humidity_pct']=rh(w.temperature_C,w.dewpoint_C)
    fields=WEATHER_RAW+('derived_relative_humidity_pct',)
    for prefix,timecol in [('end','pollution_hour_end_utc'),('previous','pollution_hour_start_utc')]:
        ww=w[['valid_time_utc']+list(fields)].rename(columns={'valid_time_utc':timecol,**{c:f'era5_{prefix}_{c}' for c in fields}})
        new=new.drop(columns=[f'era5_{prefix}_{c}' for c in fields],errors='ignore').merge(ww,on=timecol,how='left',validate='many_to_one')
    # Check old last hour of 2024; the 2025 ERA5 file supplies validity at 2025-01-01 00Z.
    boundary=old['pollution_hour_end_utc'].eq(CUTOFF)
    if int(boundary.sum())!=2:raise ValueError('Expected one 2024 boundary hour per site')
    vv=w.loc[w.valid_time_utc.eq(CUTOFF)]
    if len(vv)!=1:raise ValueError('Missing ERA5 boundary value')
    for c in fields:
        old.loc[boundary,f'era5_end_{c}']=float(vv[c].iloc[0])
    joined=pd.concat([old,new],ignore_index=True)
    joined=joined.sort_values(['site_code','pollution_hour_start_utc']).reset_index(drop=True)
    expected5=pd.date_range('2021-01-01T00:00:00Z',END-pd.Timedelta(hours=1),freq='h',tz='UTC')
    if len(joined)!=87648 or joined.duplicated(['site_code','pollution_hour_start_utc']).any():
        raise ValueError('Wrong 5-year row count or duplicate keys')
    for site,g in joined.groupby('site_code'):
        validate_grid(g.reset_index(drop=True),'pollution_hour_start_utc',expected5,site)
    if not (joined.pollution_hour_end_utc==joined.pollution_hour_start_utc+pd.Timedelta(hours=1)).all():
        raise ValueError('Incorrect pollutant measurement end times')
    if not (joined.assumed_retrospective_issue_utc==joined.pollution_hour_end_utc).all():
        raise ValueError('Incorrect issue-time convention')
    for c in ('pollution_hour_start_utc','pollution_hour_end_utc','assumed_retrospective_issue_utc'):
        joined[c]=joined[c].dt.strftime('%Y-%m-%dT%H:%M:%SZ')
    p['derived'].parent.mkdir(parents=True,exist_ok=True)
    joined.to_csv(p['derived'],index=False)
    doc=dict(version=VERSION,source_hashes=source_hashes,derived_sha256=sha(p['derived']),
        rows=len(joined),sites=list(SITES),
        timezone='UTC',pollution_clock='printed LAQN/AURN hour beginning, [t,t+1)',
        issue_clock='retrospective assumed t+1; not verified public availability',
        era5_clock='valid at t+1 for end fields; t for previous fields; historical reanalysis NOT real-time release',
        weather_boundary='ERA5 validity 2025-01-01 00Z filled only into two 2024-12-31 23Z old rows',
        data_quality='LAQN sitewide CSV missing per-measurement ratification; no imputation')
    p['derived_man'].parent.mkdir(parents=True,exist_ok=True)
    p['derived_man'].write_text(json.dumps(doc,indent=2,sort_keys=True)+'\n')
    return doc


def features(p, model):
    base=[f'{p}_lag_{x}' for x in LAGS]
    cal=['hour_sin','hour_cos','hour_sin2','hour_cos2','dow_sin','dow_cos','doy_sin','doy_cos','doy_sin2','doy_cos2']
    if model=='HC':return base+cal
    prefix='era5_previous_' if model=='HC_ERA5_PREVIOUS_RICH' else 'era5_end_'
    wx=WX_BASE if model=='HC_ERA5_BASIC' else WX_BASE+WX_ADD
    return base+cal+[prefix+x for x in wx]


def frame_for_h(g,p,h):
    out=g.copy()
    for lag in LAGS:out[f'{p}_lag_{lag}']=out[p].shift(lag)
    out['target']=out[p].shift(-h)
    out['target_hour_start_utc']=out.pollution_hour_start_utc+pd.Timedelta(hours=h)
    out['target_hour_end_utc']=out.target_hour_start_utc+pd.Timedelta(hours=1)
    t=out.assumed_retrospective_issue_utc
    for k,v,period in [('hour',t.dt.hour.to_numpy(),24),('dow',t.dt.dayofweek.to_numpy(),7),('doy',t.dt.dayofyear.to_numpy(),365.25)]:
        out[f'{k}_sin']=np.sin(2*np.pi*v/period)
        out[f'{k}_cos']=np.cos(2*np.pi*v/period)
        if k!='dow':
            out[f'{k}_sin2']=np.sin(4*np.pi*v/period)
            out[f'{k}_cos2']=np.cos(4*np.pi*v/period)
    cols=sorted(set().union(*(features(p,m) for m in MODELS)))
    valid=out[cols+['target']].notna().all(axis=1)
    train=valid & t.lt(CUTOFF) & out.target_hour_end_utc.le(CUTOFF)
    test=valid & t.ge(CUTOFF) & t.lt(END) & out.target_hour_end_utc.le(END)
    if (out.loc[train,'target_hour_end_utc']>CUTOFF).any() or (out.loc[test,'target_hour_end_utc']>END).any():
        raise AssertionError('Target timing audit failed')
    return out,train,test


def load_frames(p):
    if not (p['derived'].is_file() and p['derived_man'].is_file()):raise ValueError('Run --stage preflight')
    d=json.loads(p['derived_man'].read_text())
    if sha(p['derived'])!=d.get('derived_sha256'):raise ValueError('Derived input SHA mismatch')
    data=pd.read_csv(p['derived'])
    for col in ('pollution_hour_start_utc','pollution_hour_end_utc','assumed_retrospective_issue_utc'):
        data[col]=exact_hour_series(data[col])
    if len(data)!=87648:raise ValueError('Unexpected 5-year row count')
    for site in SITES:
        g=data[data.site_code==site].copy().sort_values('pollution_hour_start_utc').reset_index(drop=True)
        for p0,(lo,hi) in QC.items():
            g[p0]=pd.to_numeric(g[p0],errors='coerce')
            bad=g[p0].notna() & ~g[p0].between(lo,hi)
            g.loc[bad,p0]=np.nan
        yield site,g


def preflight(root,p):
    doc=create_derived(root,p)
    counts=[]
    qc={}
    for site,g in load_frames(p):
        qc[site]={}
        for pp,(lo,hi) in QC.items():
            raw=pd.read_csv(p['laqn'])
            raw=pd.to_numeric(raw.loc[raw.site_code.eq(site), f'{pp}_ug_m3'],errors='coerce')
            qc[site][pp]=dict(out_of_range_2025=int((raw.notna() & ~raw.between(lo,hi)).sum()),
                measured_2025=int(raw.notna().sum()))
        for pp in POLLUTANTS:
            for h in HORIZONS:
                _,train,test=frame_for_h(g,pp,h)
                counts.append(dict(site=site,pollutant=pp,horizon_h=h,n_train=int(train.sum()),n_test=int(test.sum())))
    primary=[r for r in counts if r['site']=='KC1' and r['pollutant']=='o3' and r['horizon_h'] in (1,12)]
    if any(r['n_train']<15000 or r['n_test']<6000 for r in primary):
        raise ValueError('Primary KC1 ozone cohort ineligible')
    d=dict(version=VERSION,passed=True,created_utc=datetime.now(timezone.utc).isoformat(),
        sources=doc['source_hashes'],derived_sha256=doc['derived_sha256'],
        forecast_performance_examined=False,forecast_origin_information='RETROSPECTIVE; not operational',
        qc_2025=qc,eligibility=counts)
    p['preflight'].parent.mkdir(parents=True,exist_ok=True)
    if p['preflight'].exists():
        prior=json.loads(p['preflight'].read_text())
        for key in ('sources','derived_sha256','eligibility','qc_2025'):
            if prior.get(key)!=d[key]:raise ValueError('Prior preflight disagrees with current input: refusing overwrite')
    else:p['preflight'].write_text(json.dumps(d,indent=2,sort_keys=True)+'\n')
    print('PREFLIGHT PASS; 2025 model outcomes NOT examined. Derived rows:',doc['rows'])
    for r in counts:
        print(f"{r['site']} {r['pollutant']} {r['horizon_h']:2d}h train={r['n_train']} test={r['n_test']}")
    print('Source QC data missing; ERA5 reanalysis availability NOT validated. Retrospective only.')
    return d


def hashes(p):
    return {key:sha(p[key]) for key in ('old','old_man','era','era_man','laqn','laqn_man','laqn_coverage','derived','derived_man','preflight','script','protocol')}


def freeze(root,p):
    preflight(root,p)
    if p['lock'].exists():raise FileExistsError('2025 lock already exists: refusing overwrite')
    for key in ('pred','metrics','quarterly','contrasts','primary'):
        if p[key].exists():raise FileExistsError(f'2025 result predates lock: {p[key]}')
    d=dict(version=VERSION,created_utc=datetime.now(timezone.utc).isoformat(),hashes=hashes(p),
        prespecified_primary=dict(site='KC1',pollutant='o3',
            comparison='HC_ERA5_RICH versus HC, 12h weather MAE gain minus 1h gain, matched forecast origins',
            inference='two-sided 95% circular moving-block bootstrap; 7 UTC issue-calendar days; 2000 draws; seed 42',
            primary_family_size=1),
        secondary='all other sites, pollutants, horizons, models and 3/14-day block intervals exploratory',
        caveat='ERA5 reanalysis and unverified LAQN ratification; not operational')
    p['lock'].parent.mkdir(parents=True,exist_ok=True)
    p['lock'].write_text(json.dumps(d,indent=2,sort_keys=True)+'\n')
    print('FROZEN:',p['lock'],'-- no forecasting run yet.')


def verify(p):
    if not p['lock'].is_file():raise FileNotFoundError('2025 experiment NOT FROZEN')
    lock=json.loads(p['lock'].read_text())
    if lock.get('version')!=VERSION or lock.get('hashes')!=hashes(p):
        raise ValueError('2025 protocol lock mismatch: code, data or protocol changed')
    return lock


def bootstrap_ci(issue_times,effects,days=7,draws=2000,seed=42):
    if len(issue_times)!=len(effects):raise ValueError('bootstrap input mismatch')
    d=pd.DataFrame({'issue':pd.to_datetime(issue_times,utc=True),'effect':np.asarray(effects,dtype=float)})
    if d.effect.isna().any():raise ValueError('missing bootstrap effects')
    grp=d.groupby(d.issue.dt.floor('D'))['effect'].agg(['sum','count'])
    calendar=pd.date_range(grp.index.min(),grp.index.max(),freq='D',tz='UTC')
    grp=grp.reindex(calendar,fill_value=0)
    s=grp['sum'].to_numpy();cnt=grp['count'].to_numpy();n=len(s)
    if n<days*2:raise ValueError('insufficient calendar support for bootstrap')
    k=math.ceil(n/days);rng=np.random.default_rng(seed);boot=[]
    for _ in range(draws):
        starts=rng.integers(n,size=k)
        ix=(starts[:,None]+np.arange(days)[None,:]).reshape(-1)[:n]%n
        denom=cnt[ix].sum()
        if denom:boot.append(float(s[ix].sum()/denom))
    if len(boot)<.99*draws:raise ValueError('too few nonempty bootstrap samples')
    return [float(x) for x in np.quantile(boot,[.025,.975])]


def predict_all(p):
    verify(p)
    for k in ('pred','metrics','quarterly','contrasts','primary'):
        if p[k].exists():raise FileExistsError('Previous 2025 outcome exists: no rerun/overwrite')
    predictions=[]
    for site,g in load_frames(p):
        for pollutant in POLLUTANTS:
            for h in HORIZONS:
                f,tr,te=frame_for_h(g,pollutant,h)
                if not tr.any() or not te.any():
                    print('SKIP insufficient',site,pollutant,h)
                    continue
                y=f.loc[tr,'target'].to_numpy(dtype=float)
                truth=f.loc[te,'target'].to_numpy(dtype=float)
                identities=f.loc[te,['pollution_hour_start_utc','assumed_retrospective_issue_utc','target_hour_start_utc','target_hour_end_utc']].copy()
                for name in MODELS:
                    feats=features(pollutant,name)
                    reg=RandomForestRegressor(**RF)
                    reg.fit(f.loc[tr,feats].to_numpy(dtype=float),y)
                    rec=identities.copy()
                    rec['site_code']=site
                    rec['pollutant']=pollutant
                    rec['horizon_h']=h
                    rec['model']=name
                    rec['actual']=truth
                    rec['prediction']=reg.predict(f.loc[te,feats].to_numpy(dtype=float))
                    rec['n_train']=int(tr.sum())
                    predictions.append(rec)
                print(f'{site} {pollutant} {h}h training={tr.sum()} test={te.sum()}',flush=True)
    allp=pd.concat(predictions,ignore_index=True)
    if allp.duplicated(['site_code','pollutant','horizon_h','model','pollution_hour_start_utc']).any():
        raise AssertionError('duplicate model forecast origin')
    # Write predictions only after all 80 model fits have completed.
    p['pred'].parent.mkdir(parents=True,exist_ok=True)
    allp.to_csv(p['pred'],index=False)
    print('WROTE model predictions:',p['pred'],len(allp))
    return allp


def summarize(p,allp):
    for col in ('pollution_hour_start_utc','assumed_retrospective_issue_utc','target_hour_start_utc','target_hour_end_utc'):
        allp[col]=exact_hour_series(allp[col])
    rows=[];quarters=[];contrasts=[];primary=None
    for site in SITES:
        for pollutant in POLLUTANTS:
            horizon_effects={}
            for h in HORIZONS:
                a=allp[(allp.site_code==site)&(allp.pollutant==pollutant)&(allp.horizon_h==h)]
                if a.empty:continue
                w=a.pivot(index='assumed_retrospective_issue_utc',columns='model',values='prediction')
                ref=a.groupby('assumed_retrospective_issue_utc')['actual'].agg(['min','max'])
                if w.isna().any().any() or len(w)!=len(ref) or (ref['max']-ref['min']).max()>1e-9:
                    raise AssertionError('unmatched predictions/targets')
                truth=ref['min'].reindex(w.index)
                ee={m:(truth-w[m]).abs() for m in MODELS}
                for m in MODELS:
                    err=truth-w[m]
                    rows.append(dict(site=site,pollutant=pollutant,horizon_h=h,model=m,n=len(w),
                        MAE=float(ee[m].mean()),RMSE=float(np.sqrt((err**2).mean()))))
                    for q in (1,2,3,4):
                        mask=w.index.quarter==q
                        if mask.any():
                            quarters.append(dict(site=site,pollutant=pollutant,horizon_h=h,model=m,
                                issue_quarter=q,n=int(mask.sum()),MAE=float(ee[m][mask].mean()),
                                RMSE=float(np.sqrt((err[mask]**2).mean()))))
                horizon_effects[h]=pd.DataFrame({
                    'rich':ee['HC']-ee['HC_ERA5_RICH'],
                    'basic':ee['HC']-ee['HC_ERA5_BASIC'],
                    'previous':ee['HC']-ee['HC_ERA5_PREVIOUS_RICH']})
                for key in ('rich','basic','previous'):
                    contrasts.append(dict(site=site,pollutant=pollutant,horizon_h=h,kind='annual_weather_MAE_gain',
                        weather=key,n=len(w),estimate=float(horizon_effects[h][key].mean())))
            if 1 not in horizon_effects or 12 not in horizon_effects:continue
            aligned=horizon_effects[1].join(horizon_effects[12],lsuffix='_1',rsuffix='_12',how='inner')
            if not len(aligned):continue
            for kind in ('rich','basic','previous'):
                effect=aligned[kind+'_12']-aligned[kind+'_1']
                ci7=bootstrap_ci(aligned.index,effect.to_numpy(),days=7,draws=BOOT_DRAWS,seed=BOOT_SEED)
                ci3=bootstrap_ci(aligned.index,effect.to_numpy(),days=3,draws=BOOT_DRAWS,seed=BOOT_SEED)
                ci14=bootstrap_ci(aligned.index,effect.to_numpy(),days=14,draws=BOOT_DRAWS,seed=BOOT_SEED)
                contrasts.append(dict(site=site,pollutant=pollutant,horizon_h=12,kind='12h_minus_1h_matched_origin',
                    weather=kind,n=len(aligned),estimate=float(effect.mean()),ci7_low=ci7[0],ci7_high=ci7[1],
                    ci3_low=ci3[0],ci3_high=ci3[1],ci14_low=ci14[0],ci14_high=ci14[1]))
                if site=='KC1' and pollutant=='o3' and kind=='rich':
                    primary=dict(site=site,pollutant=pollutant,comparison='HC_ERA5_RICH vs HC',
                        effect='(MAE_HC − MAE_RICH)_12h minus (MAE_HC − MAE_RICH)_1h on matched origins',
                        units='ug/m3',estimate=float(effect.mean()),matched_origins=len(effect),
                        issue_day_bootstrap_7day_95_ci=ci7,ci_excludes_zero=bool(ci7[0]>0 or ci7[1]<0),
                        draws=BOOT_DRAWS,seed=BOOT_SEED,scope='Retrospective; LAQN QC unverified, ERA5 release unavailable')
    if primary is None:raise AssertionError('prespecified primary not computed')
    p['metrics'].parent.mkdir(parents=True,exist_ok=True)
    pd.DataFrame(rows).to_csv(p['metrics'],index=False)
    pd.DataFrame(quarters).to_csv(p['quarterly'],index=False)
    pd.DataFrame(contrasts).to_csv(p['contrasts'],index=False)
    p['primary'].write_text(json.dumps(primary,indent=2,sort_keys=True)+'\n')
    print('RESULTS WRITTEN; primary outcome:',json.dumps(primary,indent=2))


def main():
    a=argparse.ArgumentParser()
    a.add_argument('--stage',required=True,choices=('preflight','freeze','verify','run'))
    a.add_argument('--project-root',type=Path,default=Path(__file__).resolve().parents[2])
    v=a.parse_args();root=v.project_root.resolve();p=paths(root)
    if v.stage=='preflight':preflight(root,p)
    elif v.stage=='freeze':freeze(root,p)
    elif v.stage=='verify':verify(p);print('PASS 2025 lock matched')
    else:
        pred=predict_all(p)
        summarize(p,pred)

if __name__=='__main__':main()
