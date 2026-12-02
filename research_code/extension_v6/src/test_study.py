import unittest
import numpy as np,pandas as pd
import study,analyze
class Tests(unittest.TestCase):
 def test_alignment_and_cutoff(self):
  a=study.base(study.sites()[0]);f,tr,te=study.frame(a,12)
  ix=f.index[100];self.assertEqual(f.loc[ix,'target'],a.loc[ix+pd.Timedelta(hours=12),'o3'])
  self.assertEqual(f.loc[ix,'target_end'],ix+pd.Timedelta(hours=13))
  self.assertTrue((f.loc[tr,'target_end']<=study.CUT).all());self.assertTrue((f.loc[te,'issue']>=study.CUT).all())
  self.assertTrue((f.loc[te,'target_end']<=study.END).all());self.assertFalse(bool((tr&te).any()))
 def test_synchronized_weights(self):
  w=analyze.weights(7,draws=100);np.testing.assert_equal(w.sum(1),365)
  s=pd.Series(2.,index=pd.date_range('2025-01-01',periods=8760,freq='h',tz='UTC'));s.iloc[10:70]=np.nan
  np.testing.assert_allclose(analyze.boot_mean(s.dropna(),w),2.)
  np.testing.assert_allclose(analyze.boot_mean(-s.dropna(),w),-2.)
 def test_weather_matches_issue(self):
  import json
  s=study.sites()[0];a=study.base(s);j=json.loads((study.P/f'data/raw/{s}_era5.json').read_text());w=pd.DataFrame(j['hourly']);w.index=pd.to_datetime(w.time,utc=True)
  ix=a.index[100];self.assertEqual(a.loc[ix,'temperature_2m'],w.loc[ix+pd.Timedelta(hours=1),'temperature_2m'])
 def test_site_rule_and_ratification(self):
  s=pd.read_csv(study.P/'data/site_selection.csv');self.assertEqual(s.loc[s.selected,'site_id'].tolist(),['PLYM','TRAN','DERR','SOUT']);self.assertTrue((s.loc[s.selected,'ratified_to']>='2025-12-31').all())
if __name__=='__main__':unittest.main()
