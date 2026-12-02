"""Post-outcome v7 geographic robustness; keep v6 inputs and forecasts unchanged."""
from pathlib import Path
import sys,json,hashlib,time,platform,os
import numpy as np,pandas as pd,sklearn
from sklearn.ensemble import RandomForestRegressor,HistGradientBoostingRegressor
from sklearn.linear_model import Ridge
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from threadpoolctl import threadpool_limits
P=Path(__file__).resolve().parents[1]
OLD=P.parent/('extension_v6' if (P.parent/'extension_v6').exists() else 'geographic')
sys.path.append(str(OLD/'src'))
import study as old
SITES=old.sites();HORIZONS=old.HORIZONS;SETS=['C','HC','CW','HCW'];SEEDS=list(range(101,110))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def frame(a,h,year):
 f,_,_=old.frame(a,h)
 cut=pd.Timestamp(f'{year}-01-01',tz='UTC');end=pd.Timestamp(f'{year+1}-01-01',tz='UTC')
 good=f[old.H+old.C+old.W+['target','seasonal']].notna().all(axis=1)
 tr=good&(f.issue<cut)&(f.target_end<=cut)
 te=good&(f.issue>=cut)&(f.target_end<=end)
 assert not (tr&te).any()
 assert (f.loc[tr,'target_end']<=cut).all() and (f.loc[te,'target_end']>f.loc[te,'issue']).all()
 return f,tr,te

def estimator(name,seed=42):
 if name=='RF':return RandomForestRegressor(n_estimators=100,max_depth=12,min_samples_leaf=2,max_features=1.,random_state=seed,n_jobs=2)
 if name=='Ridge':return make_pipeline(StandardScaler(),Ridge(alpha=1.))
 if name=='HGB':return HistGradientBoostingRegressor(loss='squared_error',max_iter=200,learning_rate=.05,max_leaf_nodes=31,min_samples_leaf=20,l2_regularization=1.,max_bins=255,max_features=1.,early_stopping=False,random_state=42)
 raise ValueError(name)

def preflight():
 old.verify();rows=[]
 for s in SITES:
  a=old.base(s)
  for year in [2024,2025]:
   for h in HORIZONS:
    f,tr,te=frame(a,h,year)
    assert tr.sum()>15000 and te.sum()>5000
    if year==2025:
     d=pd.read_csv(OLD/f'results/pred_{s}_{h}.csv.gz',parse_dates=['issue'])
     np.testing.assert_array_equal(f.loc[te,'issue'].astype(str),d.issue.astype(str))
     np.testing.assert_allclose(f.loc[te,'target'],d.target,rtol=0,atol=1e-10)
    rows.append(dict(site=s,year=year,horizon=h,n_train=int(tr.sum()),n_test=int(te.sum()),last_training_target_end=str(f.loc[tr,'target_end'].max()),first_test_issue=str(f.loc[te,'issue'].min()),last_test_target_end=str(f.loc[te,'target_end'].max())))
 pd.DataFrame(rows).to_csv(P/'docs/eligibility.csv',index=False)
 print('PREFLIGHT PASS',len(rows),'cohorts')

def freeze():
 assert not list((P/'results').glob('*.csv.gz'))
 out=P/'docs/followup_lock.json';assert not out.exists()
 preflight()
 fs=list((P/'src').glob('*.py'))+[P/'docs/FOLLOWUP_PROTOCOL.md',P/'docs/eligibility.csv']
 prior=list((OLD/'results').glob('pred_*.csv.gz'))+[OLD/'docs/analysis_lock.json',OLD/'src/study.py']
 lock=dict(created_utc=str(pd.Timestamp.now(tz='UTC')),scope='post-outcome retrospective robustness',files={str(f.relative_to(P)):sha(f) for f in fs},prior_files={str(f.relative_to(OLD)):sha(f) for f in prior},expected_new_fits=536,python=sys.version,numpy=np.__version__,pandas=pd.__version__,sklearn=sklearn.__version__,platform=platform.platform(),estimators={k:repr(estimator(k)) for k in ['RF','Ridge','HGB']})
 out.write_text(json.dumps(lock,indent=2));print('FROZEN',lock['created_utc'])
def verify():
 old.verify();lock=json.loads((P/'docs/followup_lock.json').read_text())
 for name,h in lock['files'].items():assert sha(P/name)==h,name
 for name,h in lock['prior_files'].items():assert sha(OLD/name)==h,name

def run(stage):
 verify()
 jobs=[(2025,['HGB'],[42],HORIZONS,SETS)] if stage=='hgb' else ([(2024,['RF','Ridge','HGB'],[42],HORIZONS,SETS)] if stage=='year' else [(2025,['RF'],SEEDS,[1,12],['HC','CW','HCW'])])
 for year,models,seeds,horizons,sets in jobs:
  for s in SITES:
   a=old.base(s)
   for h in horizons:
    f,tr,te=frame(a,h,year)
    for model in models:
     for seed in seeds:
      path=P/f'results/pred_{year}_{s}_{h}_{model}_{seed}.csv.gz'
      if path.exists():continue
      out=f.loc[te,['issue','target','o3','seasonal']].copy();out['n_train']=int(tr.sum())
      start=time.monotonic()
      for group in sets:
       cols=sum([old.GROUPS[k] for k in group],[]);m=estimator(model,seed)
       with threadpool_limits(limits=2):
        m.fit(f.loc[tr,cols].values,f.loc[tr,'target'].values)
        out[group]=m.predict(f.loc[te,cols].values)
       if model=='HGB':assert m.n_iter_==200 and not m.do_early_stopping_
      assert np.isfinite(out[sets]).all().all()
      tmp=path.with_suffix('.tmp');out.to_csv(tmp,index=False,compression='gzip');tmp.replace(path)
      print('DONE',year,s,h,model,seed,len(out),'fits',len(sets),'seconds',round(time.monotonic()-start,1),flush=True)
if __name__=='__main__':
 action=sys.argv[1]
 if action in ['preflight','freeze','verify']:globals()[action]()
 else:run(action)
