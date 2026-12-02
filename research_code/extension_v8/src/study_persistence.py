"""Frozen exploratory association of past autocorrelation weakness with weather gain."""
from pathlib import Path
import sys,json,hashlib
import numpy as np,pandas as pd
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import Ridge
from threadpoolctl import threadpool_limits
P=Path(__file__).resolve().parents[1]
V7=P.parent/('extension_v7' if (P.parent/'extension_v7').exists() else 'followup')
sys.path.insert(0,str(V7/'src'))
import run_study as prior
import analyze as previous
SITES=prior.SITES;HS=prior.HORIZONS;MODELS=['RF','Ridge','HGB'];DRAW=20000

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def climatology(base,year):
 train=(base.issue<pd.Timestamp(f'{year}-01-01',tz='UTC'))&base.o3.notna()
 # Observation ending exactly at the cutoff is available for training.
 train=(base.issue<=pd.Timestamp(f'{year}-01-01',tz='UTC'))&base.o3.notna()
 m=make_pipeline(StandardScaler(),Ridge(alpha=1.))
 m.fit(base.loc[train,prior.old.C],base.loc[train,'o3'])
 return base.o3-pd.Series(m.predict(base[prior.old.C]),index=base.index)

def exposure(base,residual,h,window=720,min_pairs=576):
 other=residual.shift(h);rho=residual.rolling(window,min_periods=min_pairs).corr(other)
 n=(residual.notna()&other.notna()).astype(int).rolling(window,min_periods=window).sum()
 rho=rho.where(n>=min_pairs).clip(-1,1)
 raw=base.o3.rolling(window,min_periods=min_pairs)
 return pd.DataFrame({'rho':rho,'weakness':1-rho**2,'level':raw.mean(),'log_sd':np.log1p(raw.std(ddof=1)),'pair_n':n},index=base.index)

def prepare(site,year):
 base=prior.old.base(site);resid=climatology(base,year);out={};cal=[]
 for h in HS:
  e=exposure(base,resid,h);ref=(base.issue<=pd.Timestamp(f'{year}-01-01',tz='UTC'))&e[['weakness','level','log_sd']].notna().all(axis=1)
  mu=e.loc[ref,['weakness','level','log_sd']].mean();sd=e.loc[ref,['weakness','level','log_sd']].std(ddof=1);assert (sd>0).all()
  z=(e[['weakness','level','log_sd']]-mu)/sd
  x=pd.concat([z[['weakness']],base[prior.old.C],z[['level','log_sd']]],axis=1)
  x.index=base.issue;e.index=base.issue
  ds={m:previous.load(year,site,h,m) for m in MODELS}
  common=ds['RF'].index.intersection(x.dropna().index)
  for m in MODELS:assert ds[m].index.equals(ds['RF'].index);np.testing.assert_allclose(ds[m].target,ds['RF'].target,rtol=0,atol=1e-10)
  xx=x.loc[common].copy();xx.insert(0,'intercept',1.)
  assert len(xx)>=2000 and len(xx.index.floor('D').unique())>=100
  cond=np.linalg.cond(xx.to_numpy().T@xx.to_numpy());assert cond<1e10,cond
  ys=np.column_stack([(abs(ds[m].loc[common,'target']-ds[m].loc[common,'HC'])-abs(ds[m].loc[common,'target']-ds[m].loc[common,'HCW'])).values for m in MODELS])
  out[h]=(xx,ys,e.loc[common])
  cal.append(dict(site=site,year=year,horizon=h,reference_n=int(ref.sum()),test_n=len(xx),original_test_n=len(ds['RF']),distinct_days=len(xx.index.floor('D').unique()),condition_number=cond,**{f'{v}_{k}':float(stats[v]) for k,stats in [('mean',mu),('sd',sd)] for v in mu.index}))
 return out,cal

def moments(x,y,year):
 days=previous.days(year);idx=days.get_indexer(x.index.floor('D'));assert (idx>=0).all()
 a=x.to_numpy();p=a.shape[1];xx=np.zeros((len(days),p,p));xy=np.zeros((len(days),p,y.shape[1]))
 np.add.at(xx,idx,a[:,:,None]*a[:,None,:]);np.add.at(xy,idx,a[:,:,None]*y[:,None,:])
 return xx,xy

def boot_slopes(xx,xy,weights):
 out=np.empty((len(weights),xy.shape[-1]));p=xx.shape[-1]
 for lo in range(0,len(weights),500):
  hi=min(lo+500,len(weights));w=weights[lo:hi]
  a=(w@xx.reshape(len(xx),-1)).reshape(-1,p,p)
  b=(w@xy.reshape(len(xy),-1)).reshape(-1,p,xy.shape[-1])
  coef=np.linalg.solve(a,b);assert np.isfinite(coef).all();out[lo:hi]=coef[:,1,:]
 return out

def freeze():
 prior.verify();assert not (P/'docs/lock.json').exists();assert not list((P/'results').glob('*.csv*'))
 files=list((P/'src').glob('*.py'))+[P/'docs/PROTOCOL.md']
 lock=dict(created_utc=str(pd.Timestamp.now(tz='UTC')),scope='exploratory post-outcome association',files={str(p.relative_to(P)):sha(p) for p in files},prior_lock=sha(V7/'docs/followup_lock.json'),prior_predictions={str(p.relative_to(V7)):sha(p) for p in (V7/'results').glob('pred_*.csv.gz')})
 (P/'docs/lock.json').write_text(json.dumps(lock,indent=2));print('LOCKED',lock['created_utc'])
def verify():
 prior.verify();j=json.loads((P/'docs/lock.json').read_text());assert sha(V7/'docs/followup_lock.json')==j['prior_lock']
 for f,h in j['files'].items():assert sha(P/f)==h,f
 for f,h in j['prior_predictions'].items():assert sha(V7/f)==h,f

def run():
 verify();cells=[];calibrations=[];pooled=[];summaries=[]
 for year in [2024,2025]:
  sufficient=[];effects=[]
  for site in SITES:
   dat,cal=prepare(site,year);calibrations+=cal
   for h,(x,y,e) in dat.items():
    a=x.to_numpy();full=np.linalg.lstsq(a,y,rcond=None)[0][1]
    raw=np.linalg.lstsq(a[:,:2],y,rcond=None)[0][1]
    season=np.linalg.lstsq(a[:,:-2],y,rcond=None)[0][1]
    effects.append(full);sufficient.append(moments(x,y,year))
    frame=x.join(e[['rho','pair_n']]);
    for k,m in enumerate(MODELS):frame['gain_'+m]=y[:,k]
    frame.to_csv(P/f'results/rows_{year}_{site}_{h}.csv.gz',compression='gzip',index_label='issue')
    for k,m in enumerate(MODELS):cells.append(dict(year=year,site=site,horizon=h,model=m,n=len(x),adjusted_slope=full[k],calendar_slope=season[k],unadjusted_slope=raw[k]))
    summaries.append(dict(year=year,site=site,horizon=h,n=len(e),rho_mean=e.rho.mean(),rho_min=e.rho.min(),rho_max=e.rho.max(),weakness_mean=e.weakness.mean(),weakness_sd=e.weakness.std(),min_pairs=e.pair_n.min()))
   print('PREPARED',year,site,flush=True)
  estimate=np.mean(effects,axis=0)
  for block in [7,14,28,56]:
   w=previous.weights(year,block,draws=DRAW,seed=20261104);draws=np.zeros((DRAW,len(MODELS)))
   for xx,xy in sufficient:draws+=boot_slopes(xx,xy,w)/len(sufficient)
   for k,m in enumerate(MODELS):
    lo,hi=np.quantile(draws[:,k],[.025,.975]);al,ah=np.quantile(draws[:,k],[.025/6,1-.025/6])
    pooled.append(dict(year=year,model=m,block_days=block,cells=len(sufficient),effect=estimate[k],ci_low=lo,ci_high=hi,family_n=6,family_low=al,family_high=ah,draws=DRAW))
   print('BOOTSTRAPPED',year,block,flush=True)
 for name,data in [('cell_slopes',cells),('calibration',calibrations),('pooled_slopes',pooled),('exposure_summary',summaries)]:pd.DataFrame(data).to_csv(P/f'results/{name}.csv',index=False)
 print(pd.DataFrame(pooled).query('block_days==28').to_string(index=False))
if __name__=='__main__':
 with threadpool_limits(limits=2):globals()[sys.argv[1]]()
