import unittest
import numpy as np,pandas as pd
import study_persistence as s
class Tests(unittest.TestCase):
 def test_past_window(self):
  rng=np.random.default_rng(7);idx=pd.date_range('2020-01-01',periods=1000,freq='h',tz='UTC');v=pd.Series(rng.normal(size=1000),index=idx);v.iloc[800:810]=np.nan;b=pd.DataFrame({'o3':v});e=s.exposure(b,v,12)
  z=pd.concat([v.iloc[280:1000].rename('x'),v.shift(12).iloc[280:1000].rename('y')],axis=1).dropna()
  self.assertAlmostEqual(e.iloc[-1].rho,z.x.corr(z.y));self.assertAlmostEqual(e.iloc[-1].weakness,1-z.x.corr(z.y)**2)
 def test_future_invariance(self):
  rng=np.random.default_rng(4);idx=pd.date_range('2020-01-01',periods=1500,freq='h',tz='UTC');v=pd.Series(rng.normal(size=1500),index=idx);b=pd.DataFrame({'o3':v})
  e=s.exposure(b,v,24);c=v.copy();c.iloc[1001:]=1000;c2=pd.DataFrame({'o3':c});f=s.exposure(c2,c,24)
  pd.testing.assert_frame_equal(e.iloc[:1001],f.iloc[:1001])
 def test_climatology_training_isolation(self):
  base=s.prior.old.base(s.SITES[0]);other=base.copy();other.loc[other.issue>pd.Timestamp('2024-01-01',tz='UTC'),'o3']=99999
  a=s.climatology(base,2024);b=s.climatology(other,2024);mask=base.issue<=pd.Timestamp('2024-01-01',tz='UTC');np.testing.assert_allclose(a[mask],b[mask],equal_nan=True)
 def test_daily_weighted_ols(self):
  rng=np.random.default_rng(8);idx=pd.date_range('2024-01-01',periods=240,freq='h',tz='UTC');x=pd.DataFrame({'intercept':1.,'z':rng.normal(size=240),'c':rng.normal(size=240)},index=idx);y=rng.normal(size=(240,3));xx,xy=s.moments(x,y,2024)
  w=np.zeros((1,366));w[0,:10]=np.arange(1,11);actual=s.boot_slopes(xx,xy,w)[0]
  repeats=np.repeat(np.arange(1,11),24);xx2=np.repeat(x.to_numpy(),repeats,axis=0);yy=np.repeat(y,repeats,axis=0)
  np.testing.assert_allclose(actual,np.linalg.lstsq(xx2,yy,rcond=None)[0][1],rtol=0,atol=1e-12)
 def test_leap_calendar(self):
  for year,n in [(2024,366),(2025,365)]:
   w=s.previous.weights(year,28,draws=20,seed=1);self.assertEqual(w.shape,(20,n));np.testing.assert_equal(w.sum(1),n)
if __name__=='__main__':unittest.main()
