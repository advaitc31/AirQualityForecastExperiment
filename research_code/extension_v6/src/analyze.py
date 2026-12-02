"""Locked paired inference using synchronized calendar resampling across sites."""
from pathlib import Path
import sys
import numpy as np,pandas as pd
from study import P,sites,HORIZONS,verify
DAYS=pd.date_range('2025-01-01','2026-01-01',freq='D',inclusive='left',tz='UTC')
def weights(block,draws=10000,seed=20261102):
 rng=np.random.default_rng(seed);starts=rng.integers(0,365,(draws,int(np.ceil(365/block))));idx=((starts[:,:,None]+np.arange(block))%365).reshape(draws,-1)[:,:365]
 w=np.zeros((draws,365),dtype=float)
 np.add.at(w,(np.repeat(np.arange(draws),365),idx.ravel()),1)
 return w

def daily(series):
 z=series.groupby(series.index.floor('D')).agg(['sum','count']).reindex(DAYS,fill_value=0)
 return z['sum'].values,z['count'].values

def boot_mean(series,w):
 sums,counts=daily(series);den=w@counts; assert (den>0).all(); return (w@sums)/den

def interval(v,alpha=.05):return np.quantile(v,[alpha/2,1-alpha/2])
def load():
 return {(s,h):pd.read_csv(P/f'results/pred_{s}_{h}.csv.gz',parse_dates=['issue']).set_index('issue') for s in sites() for h in HORIZONS}
def analyze():
 verify(); data=load(); metrics=[];quarter=[];primary=[];secondary=[];curves=[]
 for (s,h),d in data.items():
  for col in ['o3','seasonal']+[m+'_'+g for m in ['RF','Ridge'] for g in ['C','HC','CW','HCW']]:
   e=d[col]-d.target;metrics.append(dict(site=s,horizon=h,model=col,n=len(d),mae=e.abs().mean(),rmse=np.sqrt((e**2).mean()),bias=e.mean()))
   for q in range(1,5):
    eq=e[e.index.quarter==q];quarter.append(dict(site=s,horizon=h,model=col,quarter=q,n=len(eq),mae=eq.abs().mean()))
 for model in ['RF','Ridge']:
  contrasts={}
  for s in sites():
   gains={h:(data[s,h].target-data[s,h][model+'_HC']).abs()-(data[s,h].target-data[s,h][model+'_HCW']).abs() for h in HORIZONS}
   contrasts[s]=(gains[12]-gains[1]).dropna()
  for block in [3,7,14,28]:
   w=weights(block); bs=[]
   for s in sites():
    z=contrasts[s];b=boot_mean(z,w);bs.append(b);lo,hi=interval(b);al,ah=interval(b,.05/len(sites()))
    primary.append(dict(model=model,site=s,block_days=block,n=len(z),effect=z.mean(),ci_low=lo,ci_high=hi,family_low=al,family_high=ah))
   bp=np.mean(bs,axis=0);lo,hi=interval(bp);primary.append(dict(model=model,site='Equal_site_mean',block_days=block,n=sum(len(z) for z in contrasts.values()),effect=np.mean([z.mean() for z in contrasts.values()]),ci_low=lo,ci_high=hi,family_low=np.nan,family_high=np.nan))
  w=weights(7)
  for s in sites():
   common=data[s,1].index
   for h in HORIZONS:common=common.intersection(data[s,h].index)
   for h in HORIZONS:
    d=data[s,h].loc[common];hc=(d.target-d[model+'_HC']).abs();hcw=(d.target-d[model+'_HCW']).abs();cw=(d.target-d[model+'_CW']).abs();gain=hc-hcw;dominance=hc-cw
    bhc=boot_mean(hc,w)
    for kind,z in [('gain',gain),('dominance',dominance)]:
     b=boot_mean(z,w);lo,hi=interval(b,.05/(len(sites())*len(HORIZONS)))
     r=100*b/bhc;rl,rh=interval(r,.05/(len(sites())*len(HORIZONS)))
     curves.append(dict(model=model,site=s,horizon=h,n=len(d),metric=kind,effect=z.mean(),family_low=lo,family_high=hi,relative_effect=100*z.mean()/hc.mean(),relative_family_low=rl,relative_family_high=rh,mae_HC=hc.mean(),mae_HCW=hcw.mean(),mae_CW=cw.mean()))
 pd.DataFrame(metrics).to_csv(P/'results/model_metrics.csv',index=False);pd.DataFrame(quarter).to_csv(P/'results/quarter_metrics.csv',index=False);pd.DataFrame(primary).to_csv(P/'results/primary_contrasts.csv',index=False);pd.DataFrame(curves).to_csv(P/'results/common_horizon_effects.csv',index=False)
 print(pd.DataFrame(primary).query('block_days==7').to_string(index=False))
if __name__=='__main__':analyze()
