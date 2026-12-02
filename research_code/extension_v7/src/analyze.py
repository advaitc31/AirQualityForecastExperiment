"""Follow-up inference with locked families and leap-year-aware synchronized blocks."""
import sys
from pathlib import Path
import numpy as np,pandas as pd
from threadpoolctl import threadpool_limits
from run_study import P,OLD,SITES,HORIZONS,verify
EXPERIMENTS=[(2025,'HGB'),(2024,'RF'),(2024,'Ridge'),(2024,'HGB')]
def load(year,site,h,model,seed=42):
 if year==2025 and model in ['RF','Ridge'] and seed==42:
  d=pd.read_csv(OLD/f'results/pred_{site}_{h}.csv.gz',parse_dates=['issue']).set_index('issue')
  return d[['target','o3','seasonal','n_train']+[model+'_'+g for g in ['C','HC','CW','HCW']]].rename(columns={model+'_'+g:g for g in ['C','HC','CW','HCW']})
 return pd.read_csv(P/f'results/pred_{year}_{site}_{h}_{model}_{seed}.csv.gz',parse_dates=['issue']).set_index('issue')
def days(year):return pd.date_range(f'{year}-01-01',f'{year+1}-01-01',freq='D',inclusive='left',tz='UTC')
def weights(year,block,draws=100000,seed=20261103):
 n=len(days(year));rng=np.random.default_rng(seed);w=np.zeros((draws,n))
 # Chunk index generation to bound temporary memory while preserving RNG order.
 for lo in range(0,draws,1000):
  hi=min(draws,lo+1000);starts=rng.integers(0,n,(hi-lo,int(np.ceil(n/block))))
  idx=((starts[:,:,None]+np.arange(block))%n).reshape(hi-lo,-1)[:,:n]
  np.add.at(w,(np.repeat(np.arange(lo,hi),n),idx.ravel()),1)
 return w

def boot(z,w,year):
 d=z.dropna().groupby(z.dropna().index.floor('D')).agg(['sum','count']).reindex(days(year),fill_value=0)
 den=w@d['count'].to_numpy();assert (den>0).all()
 return (w@d['sum'].to_numpy())/den

def ci(b,family=1):return np.quantile(b,[.025/family,1-.025/family])
def errors(d,g):return (d.target-d[g]).abs()
def gain(d):return errors(d,'HC')-errors(d,'HCW')
def dominance(d):return errors(d,'HC')-errors(d,'CW')
def horizons(data,site):
 common=data[site,1].index
 for h in HORIZONS:common=common.intersection(data[site,h].index)
 return common

def analyze():
 verify();primary=[];curves=[];metrics=[];quarter=[];direct=[];direct_curve=[];seedrows=[]
 for year,model in EXPERIMENTS:
  data={(s,h):load(year,s,h,model) for s in SITES for h in HORIZONS}
  for (s,h),d in data.items():
   for group in ['C','HC','CW','HCW','o3','seasonal']:
    e=d[group]-d.target
    metrics.append(dict(year=year,model=model,site=s,horizon=h,group=group,n=len(d),mae=e.abs().mean(),rmse=np.sqrt((e**2).mean()),bias=e.mean()))
    for q in range(1,5):
     eq=e[e.index.quarter==q];quarter.append(dict(year=year,model=model,site=s,horizon=h,group=group,quarter=q,n=len(eq),mae=eq.abs().mean()))
  delta={s:(gain(data[s,12])-gain(data[s,1])).dropna() for s in SITES}
  for block in [3,7,14,28]:
   w=weights(year,block);bs=[]
   for s in SITES:
    z=delta[s];b=boot(z,w,year);bs.append(b);lo,hi=ci(b);al,ah=ci(b,16)
    primary.append(dict(year=year,model=model,site=s,block_days=block,n=len(z),effect=z.mean(),ci_low=lo,ci_high=hi,family_n=16,family_low=al,family_high=ah))
   b=np.mean(bs,axis=0);lo,hi=ci(b);al,ah=ci(b,4)
   primary.append(dict(year=year,model=model,site='Equal_site_mean',block_days=block,n=sum(len(x) for x in delta.values()),effect=np.mean([x.mean() for x in delta.values()]),ci_low=lo,ci_high=hi,family_n=4,family_low=al,family_high=ah))
  w=weights(year,7)
  for s in SITES:
   common=horizons(data,s)
   for h in HORIZONS:
    d=data[s,h].loc[common];hc=errors(d,'HC');bhc=boot(hc,w,year)
    for metric,z in [('gain',gain(d)),('dominance',dominance(d))]:
     b=boot(z,w,year);lo,hi=ci(b);al,ah=ci(b,80);rl,rh=ci(100*b/bhc,80)
     curves.append(dict(year=year,model=model,site=s,horizon=h,n=len(d),metric=metric,effect=z.mean(),ci_low=lo,ci_high=hi,family_n=80,family_low=al,family_high=ah,relative_effect=100*z.mean()/hc.mean(),relative_family_low=rl,relative_family_high=rh,mae_HC=hc.mean(),mae_CW=errors(d,'CW').mean(),mae_HCW=errors(d,'HCW').mean()))
  print('ANALYZED',year,model,flush=True)
 # Direct algorithm differences share the exact origins and targets.
 year=2025;rf={(s,h):load(year,s,h,'RF') for s in SITES for h in HORIZONS};hgb={(s,h):load(year,s,h,'HGB') for s in SITES for h in HORIZONS}
 for key in rf:
  assert rf[key].index.equals(hgb[key].index);np.testing.assert_allclose(rf[key].target,hgb[key].target,rtol=0,atol=1e-10)
 delta={s:((gain(hgb[s,12])-gain(hgb[s,1]))-(gain(rf[s,12])-gain(rf[s,1]))).dropna() for s in SITES}
 for block in [3,7,14,28]:
  w=weights(year,block);bs=[]
  for s in SITES:
   z=delta[s];b=boot(z,w,year);bs.append(b);lo,hi=ci(b);al,ah=ci(b,4)
   direct.append(dict(site=s,block_days=block,n=len(z),effect=z.mean(),ci_low=lo,ci_high=hi,family_n=4,family_low=al,family_high=ah))
  b=np.mean(bs,axis=0);lo,hi=ci(b)
  direct.append(dict(site='Equal_site_mean',block_days=block,n=sum(len(z) for z in delta.values()),effect=np.mean([z.mean() for z in delta.values()]),ci_low=lo,ci_high=hi,family_n=1,family_low=lo,family_high=hi))
 w=weights(year,7)
 for s in SITES:
  common=horizons(rf,s)
  for h in HORIZONS:
   z=dominance(hgb[s,h].loc[common])-dominance(rf[s,h].loc[common]);b=boot(z,w,year);lo,hi=ci(b,20)
   direct_curve.append(dict(site=s,horizon=h,n=len(z),effect=z.mean(),family_n=20,family_low=lo,family_high=hi))
  for seed in [42]+list(range(101,110)):
   d1=load(year,s,1,'RF',seed);d12=load(year,s,12,'RF',seed)
   np.testing.assert_array_equal(d1.index,rf[s,1].index);np.testing.assert_array_equal(d12.index,rf[s,12].index)
   z=(gain(d12)-gain(d1)).dropna()
   seedrows.append(dict(site=s,seed=seed,metric='horizon_contrast',n=len(z),effect=z.mean()))
   for h,d in [(1,d1),(12,d12)]:
    z=dominance(d.loc[common]);seedrows.append(dict(site=s,seed=seed,metric=f'dominance_{h}h',n=len(z),effect=z.mean()))
 seeds=pd.DataFrame(seedrows);summary=seeds.groupby(['site','metric']).effect.agg(['count','mean','std','min','max']).reset_index()
 summary['positive_count']=[int(((seeds.site==r.site)&(seeds.metric==r.metric)&(seeds.effect>0)).sum()) for r in summary.itertuples()]
 pool=seeds.query("metric=='horizon_contrast'").groupby('seed').effect.mean().reset_index();pool.to_csv(P/'results/seed_pooled.csv',index=False)
 for name,rows in [('primary_contrasts',primary),('common_horizon_effects',curves),('model_metrics',metrics),('quarter_metrics',quarter),('algorithm_differences',direct),('algorithm_dominance_differences',direct_curve),('seed_effects',seedrows)]:pd.DataFrame(rows).to_csv(P/f'results/{name}.csv',index=False)
 summary.to_csv(P/'results/seed_summary.csv',index=False)
 print(pd.DataFrame(primary).query("block_days==7 and site=='Equal_site_mean'").to_string(index=False))
 print(pd.DataFrame(curves).query("site=='SOUT' and metric=='dominance' and horizon in [1,12]").to_string(index=False))
 print(summary.to_string(index=False))
if __name__=='__main__':
 with threadpool_limits(limits=2):analyze()
