#!/usr/bin/env python3
"""Frozen-design retrospective KC1 ozone replication, phase 1. No original files modified.

From the project root:
 python extension_v3/src/extension_replication_phase1.py --stage preflight
 python extension_v3/src/extension_replication_phase1.py --stage freeze
 python extension_v3/src/extension_replication_phase1.py --stage run

This does NOT certify actual pollutant or ERA5 release times, or LAQN ratification.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor

VERSION = 'phase1_kc1_retro_1.0'
SITE = 'KC1'
POLLUTANTS = ('o3', 'no2')
HORIZONS = (1, 3, 6, 12, 24)
LAGS = (0, 1, 2, 5, 23)
MODEL_SETS = ('HC','HC_ERA5_BASIC','HC_ERA5_RICH','HC_ERA5_PREVIOUS_RICH')
BASIC = ('temperature_C','derived_relative_humidity_pct','surface_pressure_hPa','wind_u10_m_s','wind_v10_m_s')
EXTRAS = ('precipitation_mm_hour_ending_at_valid_time',
          'solar_radiation_W_m2_hour_ending_at_valid_time','boundary_layer_height_m')
PARAMS = {'n_estimators':100, 'max_depth':12,'min_samples_leaf':2,'random_state':42,'n_jobs':-1}
SEED = 42
BLOCK_DAYS = (3,7,14)
BOOTSTRAP_DRAWS = 2000
CUTOFF = pd.Timestamp('2024-01-01T00:00:00Z')
EVAL_END = pd.Timestamp('2025-01-01T00:00:00Z')
QC_BOUNDS = {'o3':(0.0,300.0),'no2':(0.0,400.0)}


def hash_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open('rb') as f:
        for chunk in iter(lambda:f.read(2**20),b''):
            h.update(chunk)
    return h.hexdigest()


def paths(root: Path) -> dict:
    ext=root/'extension_v3'
    return {
        'data':ext/'data/derived/extension_timebase_retro.csv',
        'manifest':ext/'docs/extension_timebase_manifest.json',
        'protocol':ext/'docs/REPLICATION_PHASE1_PROTOCOL.md',
        'script':ext/'src/extension_replication_phase1.py',
        'lock':ext/'protocol/replication_phase1_lock.json',
        'pred':ext/'results/replication_phase1_kc1_2024_predictions.csv',
        'summary':ext/'results/replication_phase1_kc1_2024_summary.csv',
        'contrast':ext/'results/replication_phase1_kc1_2024_contrasts.csv',
        'quarter':ext/'results/replication_phase1_kc1_2024_quarter_metrics.csv',
        'primary':ext/'results/replication_phase1_kc1_2024_primary.json',
    }


def features(p: str, model_set: str):
    base=[f'{p}_lag_{lag}' for lag in LAGS]
    cal=['hour_sin','hour_cos','hour_sin2','hour_cos2','dow_sin','dow_cos','doy_sin','doy_cos','doy_sin2','doy_cos2']
    if model_set == 'HC': return base+cal
    if model_set=='HC_ERA5_BASIC': wx=('era5_end_'+c for c in BASIC)
    elif model_set=='HC_ERA5_RICH': wx=('era5_end_'+c for c in BASIC+EXTRAS)
    elif model_set=='HC_ERA5_PREVIOUS_RICH': wx=('era5_previous_'+c for c in BASIC+EXTRAS)
    else: raise ValueError('unknown model set '+model_set)
    return base+cal+list(wx)


def frame_for_horizon(site_df: pd.DataFrame, pollutant: str, horizon: int):
    # It is crucial to shift within one site's complete, monotonic hourly grid.
    g=site_df.copy()
    for lag in LAGS: g[f'{pollutant}_lag_{lag}']=g[pollutant].shift(lag)
    g['target']=g[pollutant].shift(-horizon)
    g['target_hour_start_utc']=g['pollution_hour_start_utc']+pd.Timedelta(hours=horizon)
    g['target_hour_end_utc']=g['target_hour_start_utc']+pd.Timedelta(hours=1)
    t=g['assumed_retrospective_issue_utc']
    hod=t.dt.hour.to_numpy()
    dow=t.dt.dayofweek.to_numpy()
    doy=t.dt.dayofyear.to_numpy()
    for label,v,period in [('hour',hod,24),('dow',dow,7),('doy',doy,365.25)]:
        g[f'{label}_sin']=np.sin(2*np.pi*v/period)
        g[f'{label}_cos']=np.cos(2*np.pi*v/period)
        if label!='dow':
            g[f'{label}_sin2']=np.sin(4*np.pi*v/period)
            g[f'{label}_cos2']=np.cos(4*np.pi*v/period)
    required=sorted(set().union(*(features(pollutant, m) for m in MODEL_SETS)))
    valid=g[required+['target']].notna().all(axis=1)
    # Target must be completed before the 2024 cutoff in training; no 2024 target leakage.
    train=valid & (g['target_hour_end_utc'] <= CUTOFF) & (t<CUTOFF)
    test=valid & (t>=CUTOFF) & (g['target_hour_end_utc'] <= EVAL_END)
    if bool((g.loc[train,'target_hour_end_utc']>CUTOFF).any()):
        raise AssertionError('leakage: training target ends after 2024 cutoff')
    if bool((g.loc[test,'target_hour_end_utc']>EVAL_END).any()):
        raise AssertionError('leakage: out of period evaluation target')
    return g, train, test


def load_checked(root: Path):
    pp=paths(root)
    for k in ('data','manifest','protocol','script'):
        if not pp[k].is_file():raise FileNotFoundError(f'Missing {pp[k]}')
    man=json.loads(pp['manifest'].read_text())
    if man.get('schema')!='retro_hour_beginning_clock_v1' or man.get('rows')!=70128:
        raise ValueError('Unexpected timebase schema or record count')
    if hash_file(pp['data']) != man.get('derived_sha256'):
        raise ValueError('Derived dataset does not match the verified timebase manifest')
    for rel, expected in man.get('source_sha256',{}).items():
        p=root/rel
        if not p.exists() or hash_file(p)!=expected:
            raise ValueError(f'Missing or changed raw source input: {rel}')
    df=pd.read_csv(pp['data'])
    for name in ['pollution_hour_start_utc','pollution_hour_end_utc','assumed_retrospective_issue_utc']:
        df[name]=pd.to_datetime(df[name],utc=True,errors='raise')
    if len(df)!=70128:raise ValueError('Unexpected size')
    if df.duplicated(['site_code','pollution_hour_start_utc']).any():
        raise ValueError('Duplicate timestamps')
    g=df[df.site_code==SITE].copy().sort_values('pollution_hour_start_utc').reset_index(drop=True)
    if len(g)!=35064:raise ValueError('KC1 rows are incomplete')
    if not g.pollution_hour_start_utc.diff().dropna().eq(pd.Timedelta(hours=1)).all():
        raise ValueError('Missing timestamp in KC1')
    if not (g.assumed_retrospective_issue_utc == g.pollution_hour_end_utc).all():
        raise ValueError('Unexpected forecast issue time')
    if not (g.pollution_hour_end_utc-g.pollution_hour_start_utc==pd.Timedelta(hours=1)).all():
        raise ValueError('Unexpected measurement length')
    # Explicit QC rule: out-of-range values are missing, never clipped or interpolated.
    qc={}
    for p,(lo,hi) in QC_BOUNDS.items():
        g[p]=pd.to_numeric(g[p],errors='coerce')
        bad=g[p].notna() & ~g[p].between(lo,hi)
        qc[p]=int(bad.sum())
        g.loc[bad,p]=np.nan
    weather=sorted(set().union(*(features('o3',m)[15:] for m in MODEL_SETS)))
    for c in weather:
        if c not in g.columns:raise ValueError('Missing weather column '+c)
        g[c]=pd.to_numeric(g[c],errors='coerce')
        if np.isinf(g[c].to_numpy()).any():raise ValueError('Non-finite weather '+c)
    return g,man,qc


def preflight(root:Path):
    g,man,qc=load_checked(root)
    print('PASS: timebase hashes; 70,128 total rows; 35,064 KC1 rows; UTC hourly clock')
    print('KC1 invalid pollutant measurements excluded:',qc)
    for p in POLLUTANTS:
        for h in (1,12):
            _,tr,te=frame_for_horizon(g,p,h)
            if int(tr.sum())<5000 or int(te.sum())<4000:
                raise ValueError(f'Insufficient complete matched rows for {p} h={h}: train={tr.sum()} test={te.sum()}')
            print(f'ELIGIBLE {p} +{h}h: train={int(tr.sum())}, 2024 test={int(te.sum())}; all four models use exactly the same rows')
    print('CAUTION: LAQN bulk quality flags not supplied; ERA5 release times unverified. This is RETROSPECTIVE, not operational.')
    return g,man,qc


def frozen_hashes(root:Path):
    pp=paths(root)
    return {k:hash_file(pp[k]) for k in ('data','manifest','protocol','script')}


def freeze(root:Path):
    preflight(root)
    pp=paths(root)
    if pp['lock'].exists():raise FileExistsError('Phase 1 lock already exists; refuse overwrite')
    if any(pp[k].exists() for k in ('pred','summary','contrast','quarter','primary')):
        raise FileExistsError('Phase 1 result file already exists: results must never predate protocol lock')
    doc={'version':VERSION,'created_utc':datetime.now(timezone.utc).isoformat(),
         'site':'KC1','primary_pollutant':'o3',
         'primary_test':'HC vs HC_ERA5_RICH; 12h weather gain minus 1h weather gain on matched 2024 forecast-origin hours',
         'hypothesis':'positive expected from original MY1 result, but two-sided test',
         'primary_inference':'two-sided 95% 7-day circular moving-block bootstrap percentile CI; 2000 draws; seed 42; ONE primary test',
         'other_tests':'NO2; intermediate and 24h horizons; ERA5 basic/previous rich; 3- and 14-day intervals; quarterly reporting are secondary/exploratory',
         'model':'RandomForestRegressor 100 trees depth 12 min_samples_leaf 2 seed 42',
         'data_scope':'KC1 2021-2023 training targets complete before 2024 UTC; test hourly origins in 2024 with target complete by 2025 UTC',
         'information_scope':'Retrospective hour-end issue assumption, ERA5 reanalysis valid-time not release-time, LAQN bulk QA status unknown',
         'original_holdout':'not changed; original 2024 performance already viewed',
         'hashes':frozen_hashes(root)}
    pp['lock'].parent.mkdir(parents=True,exist_ok=True)
    pp['lock'].write_text(json.dumps(doc,indent=2,sort_keys=True)+'\n')
    print('FROZEN new KC1 replication protocol:',pp['lock'])
    print('No models have been fitted; original 2024 experiment unchanged.')


def verify_lock(root:Path):
    p=paths(root)['lock']
    if not p.exists():raise FileNotFoundError('Phase1 protocol is NOT frozen; read protocol then run --stage freeze')
    doc=json.loads(p.read_text())
    if doc.get('version')!=VERSION or doc.get('hashes')!=frozen_hashes(root):
        raise ValueError('Phase 1 freeze mismatch: code, data, manifest, or protocol modified')
    return doc


def run_predictions(root:Path):
    pp=paths(root)
    verify_lock(root)
    if any(pp[k].exists() for k in ('pred','summary','contrast','quarter','primary')):
        raise FileExistsError('Existing 2024 results: stop rather than overwrite or rerun post-hoc')
    g, _, qc=preflight(root)
    res=[]
    for p in POLLUTANTS:
        for h in HORIZONS:
            frame,train,test=frame_for_horizon(g,p,h)
            ntr=int(train.sum());nte=int(test.sum())
            if ntr<5000 or nte<4000:raise ValueError(f'Insufficient data {p},{h}: {ntr}/{nte}')
            yt=frame.loc[train,'target'].to_numpy(dtype=float)
            yv=frame.loc[test,'target'].to_numpy(dtype=float)
            ids=frame.loc[test,['pollution_hour_start_utc','assumed_retrospective_issue_utc','target_hour_start_utc','target_hour_end_utc']].copy()
            print(f'KC1 {p} +{h}h: training {ntr}, test {nte}',flush=True)
            for name in MODEL_SETS:
                ff=features(p,name)
                model=RandomForestRegressor(**PARAMS)
                model.fit(frame.loc[train,ff].to_numpy(dtype=float),yt)
                pred=model.predict(frame.loc[test,ff].to_numpy(dtype=float))
                x=ids.copy()
                x['site_code']=SITE;x['pollutant']=p;x['horizon_h']=h
                x['model']=name;x['actual']=yv;x['prediction']=pred
                x['n_train']=ntr
                res.append(x)
    result=pd.concat(res,ignore_index=True)
    # Only commit after all predictions complete successfully.
    pp['pred'].parent.mkdir(parents=True,exist_ok=True)
    result.to_csv(pp['pred'],index=False)
    print('WROTE:',pp['pred'],'rows=',len(result))
    return result


def circular_day_block_ci(origins, hourly_values, block_days=7, n_draws=2000, seed=42):
    v=pd.DataFrame({'origin':pd.to_datetime(origins,utc=True),'effect':np.asarray(hourly_values,dtype=float)})
    if len(v)==0 or v.effect.isna().any():raise ValueError('Missing bootstrap inputs')
    dates=v.origin.dt.floor('D')
    day=v.groupby(dates,sort=True)['effect'].agg(['sum','count'])
    # Fill missing calendar days with 0/0 to preserve temporal gaps.
    full=pd.date_range(day.index.min(),day.index.max(),freq='D',tz='UTC')
    day=day.reindex(full,fill_value=0)
    if len(day)<2*block_days:raise ValueError('Not enough dates for block bootstrap')
    sums=day['sum'].to_numpy(dtype=float)
    counts=day['count'].to_numpy(dtype=int)
    n=len(day)
    num_blocks=int(np.ceil(n/block_days))
    rng=np.random.default_rng(seed)
    effects=[]
    for _ in range(n_draws):
        starts=rng.integers(0,n,size=num_blocks)
        ix=np.concatenate([(np.arange(s,s+block_days)%n) for s in starts])[:n]
        denom=counts[ix].sum()
        if denom:effects.append(float(sums[ix].sum()/denom))
    if len(effects)<.99*n_draws:raise ValueError('Bootstraps lacked eligible observations')
    return tuple(float(x) for x in np.quantile(effects,[.025,.975]))


def report(root:Path, result:pd.DataFrame):
    pp=paths(root)
    for col in ['pollution_hour_start_utc','assumed_retrospective_issue_utc','target_hour_start_utc','target_hour_end_utc']:
        result[col]=pd.to_datetime(result[col],utc=True)
    if result.duplicated(['site_code','pollutant','horizon_h','model','pollution_hour_start_utc']).any():
        raise ValueError('Duplicate prediction identities')
    # Ensure predictions from different feature groups match labels AND origins.
    summary=[];contrast=[];quarter=[];prim={}
    for p in POLLUTANTS:
        by_h={}
        for h in HORIZONS:
            x=result[(result.pollutant==p)&(result.horizon_h==h)]
            wide=x.pivot(index='pollution_hour_start_utc',columns='model',values='prediction')
            truth=x.groupby('pollution_hour_start_utc')['actual'].agg(['min','max'])
            if (truth['max']-truth['min']).max()>1e-9:raise ValueError('Inconsistent targets across models')
            if len(wide)!=len(truth) or wide.isna().any().any():raise ValueError('Unpaired test rows')
            actual=truth['min'].reindex(wide.index)
            e={m:(actual-wide[m]).abs() for m in MODEL_SETS}
            for m in MODEL_SETS:
                for q in (1,2,3,4):
                    chosen=(wide.index.quarter==q)
                    if chosen.any():
                        quarter.append({'site_code':SITE,'pollutant':p,'horizon_h':h,'quarter':q,
                            'model':m,'n_test':int(chosen.sum()),
                            'MAE':float(e[m].loc[chosen].mean()),
                            'RMSE':float(np.sqrt(((actual-wide[m]).loc[chosen]**2).mean()))})
                summary.append({'site_code':SITE,'pollutant':p,'horizon_h':h,'model':m,
                                'n_test':len(wide),'MAE':float(e[m].mean()),
                                'RMSE':float(np.sqrt(((actual-wide[m])**2).mean()))})
            by_h[h]=pd.DataFrame({'gain_rich':e['HC']-e['HC_ERA5_RICH'],
                                   'gain_basic':e['HC']-e['HC_ERA5_BASIC'],
                                   'gain_prev':e['HC']-e['HC_ERA5_PREVIOUS_RICH']})
            for feat in ['gain_rich','gain_basic','gain_prev']:
                contrast.append({'site_code':SITE,'pollutant':p,'horizon_h':h,'type':'annual_gain',
                                 'feature':feat,'n_common_origins':len(wide),'estimate':float(by_h[h][feat].mean())})
        base=by_h[1].join(by_h[12],how='inner',lsuffix='_h1',rsuffix='_h12')
        if base.empty:raise ValueError('No matched h1 h12 forecast origins')
        for feature in ('rich','basic','prev'):
            delta=base[f'gain_{feature}_h12']-base[f'gain_{feature}_h1']
            est=float(delta.mean())
            ci7=circular_day_block_ci(base.index,delta,7,BOOTSTRAP_DRAWS,SEED)
            ci3=circular_day_block_ci(base.index,delta,3,BOOTSTRAP_DRAWS,SEED)
            ci14=circular_day_block_ci(base.index,delta,14,BOOTSTRAP_DRAWS,SEED)
            contrast.append({'site_code':SITE,'pollutant':p,'horizon_h':12,'type':'12_minus_1_matched_origin',
                             'feature':feature,'n_common_origins':len(base), 'estimate':est,
                             'ci7_low':ci7[0],'ci7_high':ci7[1],
                             'ci3_low':ci3[0],'ci3_high':ci3[1],
                             'ci14_low':ci14[0],'ci14_high':ci14[1]})
            if p=='o3' and feature=='rich':
                prim={'site':'KC1','pollutant':'ozone','comparison':'ERA5 rich vs HC',
                      'contrast':'12-hour minus 1-hour incremental MAE gain',
                      'n_common_origins':len(base), 'estimate_ug_m3':est,
                      'bootstrap_95pct_ci_7day':ci7,
                      'two_sided_95pct_ci_excludes_zero': bool(ci7[0]>0 or ci7[1]<0),
                      'primary_family_size':1,'draws':BOOTSTRAP_DRAWS,'seed':SEED,
                      'scope':'2024 retrospective KC1 replication, origin-time ERA5 reanalysis, unverified input publication time and LAQN QA flags'}
    pd.DataFrame(summary).to_csv(pp['summary'],index=False)
    pd.DataFrame(quarter).to_csv(pp['quarter'],index=False)
    pd.DataFrame(contrast).to_csv(pp['contrast'],index=False)
    if not prim:raise AssertionError('Primary contrast missing')
    pp['primary'].write_text(json.dumps(prim,indent=2)+'\n')
    print('WROTE',pp['summary'], pp['quarter'], pp['contrast'], pp['primary'])
    print('PRIMARY',json.dumps(prim,indent=2))


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--stage',choices=('preflight','freeze','verify','run'),required=True)
    parser.add_argument('--project-root',type=Path,default=Path(__file__).resolve().parents[2])
    a=parser.parse_args()
    root=a.project_root.resolve()
    if a.stage=='preflight':preflight(root)
    elif a.stage=='freeze':freeze(root)
    elif a.stage=='verify':
        verify_lock(root);print('PASS: phase1 freeze hashes match')
    elif a.stage=='run':
        result=run_predictions(root)
        report(root,result)

if __name__=='__main__':main()
