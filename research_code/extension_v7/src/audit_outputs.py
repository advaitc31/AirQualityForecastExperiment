"""Independent checks after fitting, separate from frozen fit/inference scripts."""
import json,sys,re
import numpy as np,pandas as pd
from run_study import P,OLD,SITES,HORIZONS,SEEDS,verify,old,frame
from analyze import EXPERIMENTS,load
verify()
metrics=pd.read_csv(P/'results/model_metrics.csv');primary=pd.read_csv(P/'results/primary_contrasts.csv');curves=pd.read_csv(P/'results/common_horizon_effects.csv')
paths=list((P/'results').glob('pred_*.csv.gz'));assert len(paths)==152,len(paths)
raw={s:pd.read_csv(OLD/f'data/{s}_air.csv',parse_dates=['time']).set_index('time').o3 for s in SITES}
for s in SITES:
 raw[s].index=pd.to_datetime(raw[s].index,utc=True)
 raw[s]=raw[s].where(np.isfinite(raw[s])&raw[s].ge(0))
cohorts={(y,s,h):frame(old.base(s),h,y) for y in [2024,2025] for s in SITES for h in HORIZONS}
rows=0;forecasts=0;fits=0
for path in paths:
 _,year,s,h,model,seed=path.name[:-7].split('_');year=int(year);h=int(h);seed=int(seed)
 d=pd.read_csv(path,parse_dates=['issue']).set_index('issue');assert d.index.is_unique
 assert len(d)>5000 and (d.index>=pd.Timestamp(f'{year}-01-01',tz='UTC')).all()
 target_label=d.index+pd.Timedelta(hours=h-1)
 actual=raw[s].reindex(target_label).values
 np.testing.assert_allclose(d.target,actual,rtol=0,atol=1e-10)
 np.testing.assert_allclose(d.o3,raw[s].reindex(d.index-pd.Timedelta(hours=1)).values,rtol=0,atol=1e-10)
 np.testing.assert_allclose(d.seasonal,raw[s].reindex(target_label-pd.Timedelta(hours=24)).values,rtol=0,atol=1e-10)
 f,tr,te=cohorts[year,s,h];np.testing.assert_array_equal(d.index,f.loc[te,'issue']);assert (d.n_train==int(tr.sum())).all()
 groups=['C','HC','CW','HCW'] if seed==42 else ['HC','CW','HCW']
 assert np.isfinite(d[groups]).all().all();rows+=len(d);forecasts+=len(d)*len(groups);fits+=len(groups)
 if seed==42:
  for group in groups+['o3','seasonal']:
   r=metrics.query('year==@year and site==@s and horizon==@h and model==@model and group==@group').iloc[0]
   e=(d[group]-d.target).to_numpy()
   np.testing.assert_allclose([r.mae,r.rmse,r.bias],[np.mean(abs(e)),np.sqrt(np.mean(e*e)),np.mean(e)],rtol=0,atol=1e-10)
assert fits==536
for year,model in EXPERIMENTS:
 effects=[]
 for s in SITES:
  d1=load(year,s,1,model);d12=load(year,s,12,model);common=d1.index.intersection(d12.index)
  g=[]
  for d in [d1.loc[common],d12.loc[common]]:g.append(abs(d.target-d.HC)-abs(d.target-d.HCW))
  effect=(g[1]-g[0]).mean();effects.append(effect)
  r=primary.query('year==@year and model==@model and site==@s')
  np.testing.assert_allclose(r.effect,effect,rtol=0,atol=1e-10);assert (r.n==len(common)).all()
  ds={h:load(year,s,h,model) for h in HORIZONS};c=ds[1].index
  for h in HORIZONS:c=c.intersection(ds[h].index)
  for h,d in ds.items():
   d=d.loc[c];hc=abs(d.target-d.HC).mean();cw=abs(d.target-d.CW).mean();hcw=abs(d.target-d.HCW).mean()
   for metric,effect in [('gain',hc-hcw),('dominance',hc-cw)]:
    r=curves.query('year==@year and model==@model and site==@s and horizon==@h and metric==@metric').iloc[0]
    assert r.n==len(c)
    np.testing.assert_allclose([r.effect,r.mae_HC,r.mae_CW,r.mae_HCW,r.relative_effect],[effect,hc,cw,hcw,100*effect/hc],rtol=0,atol=1e-10)
 r=primary.query("year==@year and model==@model and site=='Equal_site_mean'")
 np.testing.assert_allclose(r.effect,np.mean(effects),rtol=0,atol=1e-10)
# Independently reconstruct all seed effects and direct algorithm point differences.
seed_table=pd.read_csv(P/'results/seed_effects.csv');seed_summary=pd.read_csv(P/'results/seed_summary.csv');seed_pool=pd.read_csv(P/'results/seed_pooled.csv')
ad=pd.read_csv(P/'results/algorithm_differences.csv');ac=pd.read_csv(P/'results/algorithm_dominance_differences.csv')
computed=[];between=[]
for s in SITES:
 original={h:load(2025,s,h,'RF') for h in HORIZONS};common=original[1].index
 for h in HORIZONS:common=common.intersection(original[h].index)
 rf_delta=None
 for seed in [42]+SEEDS:
  ds={h:load(2025,s,h,'RF',seed) for h in [1,12]};paired=ds[1].index.intersection(ds[12].index)
  gs={h:(abs(ds[h].loc[paired,'target']-ds[h].loc[paired,'HC'])-abs(ds[h].loc[paired,'target']-ds[h].loc[paired,'HCW'])) for h in [1,12]}
  delta=(gs[12]-gs[1]).mean()
  if seed==42:rf_delta=delta
  measures={'horizon_contrast':(delta,len(paired))}
  for h in [1,12]:
   d=ds[h].loc[common];measures[f'dominance_{h}h']=((abs(d.target-d.HC)-abs(d.target-d.CW)).mean(),len(common))
  for metric,(effect,n) in measures.items():
   row=seed_table.query('site==@s and seed==@seed and metric==@metric').iloc[0];assert row.n==n
   np.testing.assert_allclose(row.effect,effect,rtol=0,atol=1e-10);computed.append(dict(site=s,seed=seed,metric=metric,effect=effect))
 hgb={h:load(2025,s,h,'HGB') for h in HORIZONS};paired=hgb[1].index.intersection(hgb[12].index)
 gs={h:(abs(hgb[h].loc[paired,'target']-hgb[h].loc[paired,'HC'])-abs(hgb[h].loc[paired,'target']-hgb[h].loc[paired,'HCW'])) for h in [1,12]}
 diff=(gs[12]-gs[1]).mean()-rf_delta;between.append(diff)
 np.testing.assert_allclose(ad.query('site==@s').effect,diff,rtol=0,atol=1e-10)
 for h in HORIZONS:
  d=hgb[h].loc[common];o=original[h].loc[common]
  diff=((abs(d.target-d.HC)-abs(d.target-d.CW))-(abs(o.target-o.HC)-abs(o.target-o.CW))).mean()
  row=ac.query('site==@s and horizon==@h').iloc[0]
  assert row.n==len(common);np.testing.assert_allclose(row.effect,diff,rtol=0,atol=1e-10)
c=pd.DataFrame(computed)
for (site,metric),g in c.groupby(['site','metric']):
 row=seed_summary.query('site==@site and metric==@metric').iloc[0]
 np.testing.assert_allclose([row['mean'],row['std'],row['min'],row['max']],[g.effect.mean(),g.effect.std(ddof=1),g.effect.min(),g.effect.max()],rtol=0,atol=1e-10)
 assert row['count']==10 and row.positive_count==int((g.effect>0).sum())
for seed,g in c.query("metric=='horizon_contrast'").groupby('seed'):
 np.testing.assert_allclose(seed_pool.query('seed==@seed').effect,g.effect.mean(),rtol=0,atol=1e-10)
np.testing.assert_allclose(ad.query("site=='Equal_site_mean'").effect,np.mean(between),rtol=0,atol=1e-10)

# Validate fixed multiplicity family sizes and nested interval ordering.
assert len(curves)==160 and len(metrics)==480
assert set(curves.family_n)=={80}
assert (curves.family_low<=curves.ci_low+1e-12).all() and (curves.family_high>=curves.ci_high-1e-12).all()
report=dict(status='PASS',new_fit_count=fits,forecast_files=len(paths),forecast_rows=rows,model_forecasts=forecasts,source_target_reconstruction='PASS',source_persistence_reconstruction='PASS',chronological_cohorts='PASS',independent_metrics='PASS',independent_horizon_and_dominance_effects='PASS',locked_hashes='PASS',multiplicity_families='PASS',independent_seed_summaries='PASS',independent_algorithm_differences='PASS')
(P/'results/output_audit.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
