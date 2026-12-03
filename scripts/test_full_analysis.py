"""Scientific and integrity checks for the saved-analysis reproduction adapters."""
import json,hashlib,tempfile,unittest
from pathlib import Path
import numpy as np
import pandas as pd
import reproduce_full_analysis as r

class ReproductionTests(unittest.TestCase):
 def test_corrupted_input_rejected(self):
  original=r.ROOT
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp);(root/'data/analysis').mkdir(parents=True)
   (root/'data/analysis/x.csv').write_text('original')
   row=dict(public_file='data/analysis/x.csv',public_sha256=hashlib.sha256(b'original').hexdigest())
   (root/'data/analysis/SOURCE_MANIFEST.json').write_text(json.dumps([row]))
   try:
    r.ROOT=root;r.verify_inputs();(root/'data/analysis/x.csv').write_text('changed')
    with self.assertRaises(AssertionError):r.verify_inputs()
   finally:r.ROOT=original
 def test_leap_year_and_synchronized_weights(self):
  a,_=r.functions('extension_v7/src/analyze.py',['days','weights'])
  for year,n in [(2024,366),(2025,365)]:
   w=a.weights(year,28,draws=20,seed=1);self.assertEqual(w.shape,(20,n));np.testing.assert_equal(w.sum(1),n)
   np.testing.assert_array_equal(w,a.weights(year,28,draws=20,seed=1))
 def test_ols_daily_moments_equal_repeated_hourly_rows(self):
  previous,_=r.functions('extension_v7/src/analyze.py',['days'])
  s,_=r.functions('extension_v8/src/study_persistence.py',['moments','boot_slopes'],previous=previous)
  rng=np.random.default_rng(8);idx=pd.date_range('2024-01-01',periods=240,freq='h',tz='UTC')
  x=pd.DataFrame({'intercept':1.,'z':rng.normal(size=240),'c':rng.normal(size=240)},index=idx);y=rng.normal(size=(240,3));xx,xy=s.moments(x,y,2024)
  w=np.zeros((1,366));w[0,:10]=np.arange(1,11);actual=s.boot_slopes(xx,xy,w)[0]
  repeats=np.repeat(np.arange(1,11),24)
  expected=np.linalg.lstsq(np.repeat(x.to_numpy(),repeats,axis=0),np.repeat(y,repeats,axis=0),rcond=None)[0][1]
  np.testing.assert_allclose(actual,expected,rtol=0,atol=1e-12)
 def test_future_changes_leave_trailing_exposure_unchanged(self):
  s,_=r.functions('extension_v8/src/study_persistence.py',['exposure'])
  rng=np.random.default_rng(4);idx=pd.date_range('2020-01-01',periods=1500,freq='h',tz='UTC');v=pd.Series(rng.normal(size=1500),index=idx)
  e=s.exposure(pd.DataFrame({'o3':v}),v,24);c=v.copy();c.iloc[1001:]=1000
  f=s.exposure(pd.DataFrame({'o3':c}),c,24);pd.testing.assert_frame_equal(e.iloc[:1001],f.iloc[:1001])

if __name__=='__main__':unittest.main()
