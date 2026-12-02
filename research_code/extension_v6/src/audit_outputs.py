"""Independent output reconstruction; no training or selection changes."""
import json,hashlib
import pandas as pd,numpy as np
from study import P,sites,HORIZONS,verify
verify(); total=0;checks=[]
metrics=pd.read_csv(P/'results/model_metrics.csv');primary=pd.read_csv(P/'results/primary_contrasts.csv')
for s in sites():
 a=pd.read_csv(P/f'data/{s}_air.csv');a.index=pd.to_datetime(a.time,utc=True);gains={}
 for h in HORIZONS:
  d=pd.read_csv(P/f'results/pred_{s}_{h}.csv.gz');t=pd.to_datetime(d.issue,utc=True);assert not t.duplicated().any()
  target_index=pd.DatetimeIndex(t)+pd.Timedelta(hours=h-1)
  np.testing.assert_allclose(d.target,a.o3.reindex(target_index).values,rtol=0,atol=1e-10)
  np.testing.assert_allclose(d.o3,a.o3.reindex(pd.DatetimeIndex(t)-pd.Timedelta(hours=1)).values,rtol=0,atol=1e-10)
  assert (t>=pd.Timestamp('2025-01-01',tz='UTC')).all();assert ((t+pd.Timedelta(hours=h))<=pd.Timestamp('2026-01-01',tz='UTC')).all()
  assert np.isfinite(d.select_dtypes('number')).all().all()
  for m in ['RF','Ridge']:
   gain=abs(d.target-d[m+'_HC'])-abs(d.target-d[m+'_HCW']);gains[m,h]=pd.Series(gain.values,index=t)
   for f in ['C','HC','CW','HCW']:
    col=m+'_'+f;r=metrics.query('site==@s and horizon==@h and model==@col').iloc[0];assert abs(r.mae-abs(d.target-d[col]).mean())<1e-10
  total+=len(d);checks.append(dict(site=s,horizon=h,n=len(d)))
 for m in ['RF','Ridge']:
  effect=(gains[m,12]-gains[m,1]).dropna();r=primary.query('site==@s and model==@m and block_days==7').iloc[0]
  assert len(effect)==r.n;assert abs(effect.mean()-r.effect)<1e-10
for m in ['RF','Ridge']:
 z=primary.query('model==@m and block_days==7');pool=z[z.site=='Equal_site_mean'].iloc[0];assert abs(z[z.site!='Equal_site_mean'].effect.mean()-pool.effect)<1e-12
report=dict(status='PASS',site_horizon_outputs=len(checks),prediction_rows=total,fitted_model_forecasts=total*8,fitted_models=160,checks=['source target reconstruction','source persistence reconstruction','test boundaries','unique origins','finite predictions','MAE independent recalculation','primary contrast independent recalculation','equal-site pooling','all locked hashes'])
(P/'results/output_audit.json').write_text(json.dumps(report,indent=2));print(report)
