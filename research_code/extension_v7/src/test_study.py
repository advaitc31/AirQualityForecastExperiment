import unittest
import numpy as np,pandas as pd
import run_study as r
import analyze as a
class Tests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):cls.base=r.old.base(r.SITES[0])
 def test_year_boundaries(self):
  for year in [2024,2025]:
   for h in r.HORIZONS:
    f,tr,te=r.frame(self.base,h,year);cut=pd.Timestamp(f'{year}-01-01',tz='UTC');end=pd.Timestamp(f'{year+1}-01-01',tz='UTC')
    self.assertTrue((f.loc[tr,'target_end']<=cut).all());self.assertTrue((f.loc[te,'issue']>=cut).all());self.assertTrue((f.loc[te,'target_end']<=end).all());self.assertFalse((tr&te).any())
    ix=f.index[100];self.assertEqual(f.loc[ix,'target'],self.base.loc[ix+pd.Timedelta(hours=h),'o3'])
 def test_original_cohort(self):
  for h in r.HORIZONS:
   _,tr,te=r.frame(self.base,h,2025);_,ot,oe=r.old.frame(self.base,h)
   np.testing.assert_array_equal(tr,ot);np.testing.assert_array_equal(te,oe)
 def test_future_changes_do_not_change_training(self):
  changed=self.base.copy();changed.loc[changed.index>=pd.Timestamp('2024-01-01',tz='UTC'),'o3']=9999
  f,tr,_=r.frame(self.base,12,2024);g,gt,_=r.frame(changed,12,2024)
  np.testing.assert_array_equal(tr,gt);np.testing.assert_allclose(f.loc[tr,'target'],g.loc[gt,'target'])
 def test_leap_bootstrap(self):
  for year,n in [(2024,366),(2025,365)]:
   w=a.weights(year,7,draws=50);self.assertEqual(w.shape,(50,n));np.testing.assert_equal(w.sum(axis=1),n)
   z=pd.Series(2.,index=pd.date_range(f'{year}-01-01',periods=n*24,freq='h',tz='UTC'));z.iloc[100:300]=np.nan
   np.testing.assert_allclose(a.boot(z,w,year),2.);np.testing.assert_allclose(a.boot(-z,w,year),-2.)
 def test_model_settings(self):
  m=r.estimator('HGB');self.assertFalse(m.early_stopping);self.assertEqual(m.max_iter,200)
  self.assertEqual(r.estimator('RF',101).random_state,101)
 def test_dominance_identity(self):
  d=pd.DataFrame(dict(target=[1,2,5],HC=[2,4,3],HCW=[1,3,4],CW=[0,1,2]))
  np.testing.assert_allclose(a.gain(d)-(a.errors(d,'CW')-a.errors(d,'HCW')),a.dominance(d))
if __name__=='__main__':unittest.main()
