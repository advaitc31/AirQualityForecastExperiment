"""Independent reconstruction of climatology, past-window correlations and coefficients."""
import json
import numpy as np,pandas as pd
import study_persistence as s
s.verify();cal=pd.read_csv(s.P/'results/calibration.csv');cells=pd.read_csv(s.P/'results/cell_slopes.csv');pool=pd.read_csv(s.P/'results/pooled_slopes.csv')
def window_sum(v):
 c=np.r_[0.,np.cumsum(v)];end=np.arange(1,len(v)+1);start=np.maximum(0,end-720)
 return c[end]-c[start]
checks=[];total=0
for year in [2024,2025]:
 for site in s.SITES:
  b=s.prior.old.base(site);training=(b.issue<=pd.Timestamp(f'{year}-01-01',tz='UTC'))&b.o3.notna()
  ct=b[s.prior.old.C].to_numpy();train=ct[training];mu=train.mean(0);sd=train.std(0);z=(ct-mu)/sd;ym=b.loc[training,'o3'].mean();co=np.linalg.solve(z[training].T@z[training]+np.eye(z.shape[1]),z[training].T@(b.loc[training,'o3'].values-ym));res=b.o3.to_numpy()-(ym+z@co)
  # Validate against the source implementation, but independently reconstruct windows below.
  np.testing.assert_allclose(res,s.climatology(b,year),rtol=0,atol=1e-9,equal_nan=True)
  for h in s.HS:
   d=pd.read_csv(s.P/f'results/rows_{year}_{site}_{h}.csv.gz',parse_dates=['issue']).set_index('issue');assert d.index.is_unique
   xx=res;yy=np.r_[np.full(h,np.nan),res[:-h]];valid=np.isfinite(xx)&np.isfinite(yy);n=window_sum(valid.astype(float));vx=np.where(valid,xx,0);vy=np.where(valid,yy,0)
   sx=window_sum(vx);sy=window_sum(vy);sxx=window_sum(vx*vx);syy=window_sum(vy*vy);sxy=window_sum(vx*vy)
   with np.errstate(invalid='ignore',divide='ignore'):rho=(n*sxy-sx*sy)/np.sqrt((n*sxx-sx*sx)*(n*syy-sy*sy))
   ix=pd.DatetimeIndex(b.issue).get_indexer(d.index);assert (ix>=0).all();np.testing.assert_allclose(d.rho,rho[ix],rtol=0,atol=1e-7);np.testing.assert_equal(d.pair_n,n[ix]);assert (d.pair_n>=576).all()
   r=cal.query('year==@year and site==@site and horizon==@h').iloc[0]
   np.testing.assert_allclose(d.weakness,((1-rho[ix]**2)-r.weakness_mean)/r.weakness_sd,rtol=0,atol=1e-6)
   cols=['intercept','weakness']+s.prior.old.C+['level','log_sd'];x=d[cols].to_numpy();q,rr=np.linalg.qr(x,mode='reduced')
   for model in s.MODELS:
    pred=s.previous.load(year,site,h,model).loc[d.index];g=(abs(pred.target-pred.HC)-abs(pred.target-pred.HCW)).values
    np.testing.assert_allclose(g,d['gain_'+model],rtol=0,atol=1e-10)
    coef=np.linalg.solve(rr,q.T@g)[1];row=cells.query('year==@year and site==@site and horizon==@h and model==@model').iloc[0]
    assert row.n==len(d);np.testing.assert_allclose(coef,row.adjusted_slope,rtol=0,atol=1e-9)
   checks.append(dict(year=year,site=site,horizon=h,n=len(d),min_pairs=int(d.pair_n.min())));total+=len(d)
assert len(cells)==120 and len(pool)==24 and len(checks)==40
for (year,model),g in cells.groupby(['year','model']):
 assert len(g)==20;np.testing.assert_allclose(pool.query('year==@year and model==@model').effect,g.adjusted_slope.mean(),rtol=0,atol=1e-10)
assert (pool.family_n==6).all() and (pool.family_low<=pool.ci_low).all() and (pool.family_high>=pool.ci_high).all()
report=dict(status='PASS',cells=40,algorithm_specific_coefficients=120,association_rows=total,model_gain_rows=total*3,checks=['locked inputs and code','independent closed-form training-only climatology','independent cumulative-sum past-window correlations','past-window pair counts','source forecast error differences','independent QR regression coefficients','equal cell pooling','multiplicity family sizes'])
(s.P/'results/audit.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
