from pathlib import Path
import pandas as pd,numpy as np,json,hashlib,gzip
import argparse
ap=argparse.ArgumentParser(description='Read original saved forecasts without fitting; write only to a new output directory.')
ap.add_argument('--archive',required=True,type=Path);ap.add_argument('--output',required=True,type=Path)
a=ap.parse_args();R=a.archive.resolve();OUT=a.output.resolve()
if OUT.exists():raise SystemExit('Output must be a new directory; refusing overwrite')
OUT.mkdir(parents=True);(OUT/'private').mkdir();P=OUT/'repository'
for f in ['data/processed','data/reference','results','provenance']: (P/f).mkdir(parents=True,exist_ok=True)
names={'MY1':'Marylebone Road','KC1':'North Kensington','PLYM':'Plymouth Centre','TRAN':'Wirral Tranmere','DERR':'Derry Rosemount','SOUT':'Southampton Centre'}
horizons=[1,3,6,12,24]; rows=[];checks=[];frames={};hashes={}
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(rel):
 p=R/rel;hashes[rel]=sha(p);return pd.read_csv(p)
def check(kind,s,h,calc,expected,n,source):
 diff=float(calc)-float(expected);checks.append(dict(check=kind,site=s,horizon_h=h,n=n,computed=float(calc),reported=float(expected),difference=diff,status='PASS' if abs(diff)<1e-9 else 'MISMATCH',source_file=source))
metrics=read('revision_v4/results/new_model_metrics.csv');gm=read('extension_v6/results/model_metrics.csv')
for s in names:
 yr=2024 if s=='MY1' else 2025
 for h in horizons:
  rel=f'revision_v4/results/factorial_{s}_{yr}_{h}.csv' if s in ['MY1','KC1'] else f'extension_v6/results/pred_{s}_{h}.csv.gz'
  d=read(rel)
  if s in ['MY1','KC1']:
   d=d[d.model.isin(['HC','CW','HCW'])].copy();assert set(d.model)=={'HC','CW','HCW'}
   assert d.case.eq(f'{s}_{yr}').all() and d.horizon.eq(h).all() and d.setting.eq('baseline').all()
   assert not d.duplicated(['issue','model']).any()
   assert d.groupby('issue').actual.nunique().eq(1).all()
   w=d.pivot(index='issue',columns='model',values='prediction');w['actual']=d.groupby('issue').actual.first()
  else:
   assert d.site.eq(s).all() and d.horizon.eq(h).all() and not d.issue.duplicated().any()
   w=d.set_index('issue')[['target','RF_HC','RF_CW','RF_HCW']].rename(columns={'target':'actual','RF_HC':'HC','RF_CW':'CW','RF_HCW':'HCW'})
  w.index=pd.to_datetime(w.index,utc=True);w=w.sort_index();assert not w.index.duplicated().any()
  assert np.isfinite(w[['actual','HC','CW','HCW']]).all().all(),rel
  assert (w.index.year==yr).all();frames[s,h]=w
  # All three models have exactly the same origins and truths; no dropping or imputation.
  mae=w[['HC','CW','HCW']].sub(w.actual,axis=0).abs().mean();gain=float(mae.HC-mae.HCW)
  dest=f'data/processed/{s}_{yr}_h{h:02d}_RF42.csv.gz'
  w[['actual','HC','CW','HCW']].to_csv(P/dest,index_label='issue_utc',compression={'method':'gzip','mtime':0},float_format='%.17g')
  row=dict(site_code=s,site_name=names[s],evaluation_year=yr,algorithm='RandomForestRegressor',seed=42,pollutant='ozone',horizon_h=h,n_matched=len(w),metric_units='ug/m3',HC_MAE=mae.HC,CW_MAE=mae.CW,HCW_MAE=mae.HCW,weather_gain_HC_minus_HCW=gain,source_file=rel,source_sha256=hashes[rel],processed_file=dest,evaluation_origins='within-site-and-horizon intersection; all HC CW HCW rows matched',first_issue_utc=str(w.index.min()),last_issue_utc=str(w.index.max()))
  rows.append(row)
  for m in ['HC','CW','HCW']:
   if s in ['MY1','KC1']:
    x=metrics[(metrics.stage=='factorial')&(metrics.case==f'{s}_{yr}')&(metrics.horizon==h)&(metrics.model==m)];col='MAE';source='revision_v4/results/new_model_metrics.csv'
   else:x=gm[(gm.site==s)&(gm.horizon==h)&(gm.model=='RF_'+m)];col='mae';source='extension_v6/results/model_metrics.csv'
   assert len(x)==1 and int(x.iloc[0]['n'])==len(w)
   check('saved_horizon_MAE_'+m,s,h,mae[m],x.iloc[0][col],len(w),source)
# Original HC and HCW parity at all five horizons, beyond the old 1/12h audit.
for s,rel in [('MY1','results/holdout_predictions.csv'),('KC1','extension_v3/results/validation_2025_predictions.csv')]:
 d=read(rel);d=d[d.pollutant.eq('o3')].copy()
 if s=='MY1':
  d=d[d.scheme.eq('fixed_pre2024_all')].copy();assert d.seed.eq(42).all() and d.architecture.eq('rf').all();d['issue']=pd.to_datetime(d.origin,utc=True)+pd.Timedelta(hours=1)
 else:
  d=d[d.site_code.eq('KC1')];d=d.rename(columns={'horizon_h':'horizon'});d['issue']=pd.to_datetime(d.assumed_retrospective_issue_utc,utc=True);d['model']=d.model.replace({'HC_ERA5_RICH':'HCW'})
 d=d[d.model.isin(['HC','HCW'])]
 for h in horizons:
  z=d[d.horizon.eq(h)];assert not z.duplicated(['issue','model']).any();w=z.pivot(index='issue',columns='model',values='prediction');q=frames[s,h]
  assert w.index.equals(q.index) or set(w.index)==set(q.index);w=w.reindex(q.index)
  actual=z.groupby('issue').actual.first().reindex(q.index);assert np.max(abs(actual-q.actual))<1e-10
  for m in ['HC','HCW']:check('original_prediction_max_abs_difference_'+m,s,h,np.max(abs(w[m]-q[m])),0,len(q),rel)
# Recompute reported common-five-horizon gains on precisely that origin intersection.
london=read('revision_v4/results/common_horizon_metrics.csv');geo=read('extension_v6/results/common_horizon_effects.csv')
cohort=[]
for s in names:
 common=frames[s,1].index
 for h in horizons[1:]:common=common.intersection(frames[s,h].index)
 for h in horizons:
  q=frames[s,h].loc[common];gain=(abs(q.actual-q.HC)-abs(q.actual-q.HCW)).mean()
  if s in ['MY1','KC1']:
   z=london[(london.case==f'{s}_{2024 if s=="MY1" else 2025}')&london.pollutant.eq('o3')&london.horizon.eq(h)&london.setting.eq('fixed_pre2024_all' if s=='MY1' else 'original')];source='revision_v4/results/common_horizon_metrics.csv';col='estimate'
  else:z=geo[geo.site.eq(s)&geo.model.eq('RF')&geo.horizon.eq(h)&geo.metric.eq('gain')];source='extension_v6/results/common_horizon_effects.csv';col='effect'
  assert len(z)==1 and int(z.iloc[0]['n'])==len(q)
  check('common_five_horizon_weather_gain',s,h,gain,z.iloc[0][col],len(q),source)
  own=next(r for r in rows if r['site_code']==s and r['horizon_h']==h)
  cohort.append(dict(site_code=s,horizon_h=h,n_within_horizon=own['n_matched'],n_common_five_horizons=len(q),within_horizon_gain=own['weather_gain_HC_minus_HCW'],reported_common_horizon_gain=z.iloc[0][col],recomputed_common_horizon_gain=gain,difference_due_to_cohort=own['weather_gain_HC_minus_HCW']-gain,status='EXPLAINED_COHORT_DIFFERENCE' if len(q)!=own['n_matched'] else 'SAME_COHORT'))
# Recompute geographic primary 12-minus-1 contrasts on pairwise common origins.
primary=read('extension_v6/results/primary_contrasts.csv')
for s in ['PLYM','TRAN','DERR','SOUT']:
 ix=frames[s,1].index.intersection(frames[s,12].index)
 gains=[]
 for h in [1,12]:
  q=frames[s,h].loc[ix];gains.append((abs(q.actual-q.HC)-abs(q.actual-q.HCW)).mean())
 z=primary[primary.site.eq(s)&primary.model.eq('RF')&primary.block_days.eq(7)].iloc[0]
 assert len(ix)==z.n;check('primary_12_minus_1_gain',s,12,gains[1]-gains[0],z.effect,len(ix),'extension_v6/results/primary_contrasts.csv')
result=pd.DataFrame(rows);assert len(result)==30 and not result.duplicated(['site_code','horizon_h']).any()
result.to_csv(OUT/'ISRC_six_site_MAE_verified.csv',index=False,float_format='%.17g');result.to_csv(P/'results/ISRC_six_site_MAE_verified.csv',index=False,float_format='%.17g')
pd.DataFrame(checks).to_csv(P/'results/verification_checks.csv',index=False,float_format='%.17g');pd.DataFrame(cohort).to_csv(P/'results/cohort_comparison.csv',index=False,float_format='%.17g')
for rel in ['revision_v4/results/new_model_metrics.csv','extension_v6/results/model_metrics.csv','revision_v4/results/common_horizon_metrics.csv','extension_v6/results/common_horizon_effects.csv','extension_v6/results/primary_contrasts.csv']:
 dest=P/'data/reference'/rel;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes((R/rel).read_bytes())
(P/'provenance/original_source_hashes.json').write_text(json.dumps(hashes,indent=2))
report={'status':'PASS' if all(x['status']=='PASS' for x in checks) else 'FAIL','rows':30,'checks':len(checks),'mismatches':[x for x in checks if x['status']!='PASS'],'prediction_rows':sum(r['n_matched'] for r in rows),'retrained':False,'missing_required_predictions':[]}
(OUT/'private/extraction_audit.json').write_text(json.dumps(report,indent=2));print(json.dumps(report));print(result[['site_code','horizon_h','n_matched','HC_MAE','CW_MAE','HCW_MAE']].to_string(index=False))
