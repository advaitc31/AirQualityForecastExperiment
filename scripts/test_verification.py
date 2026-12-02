"""Checks that invalid or unpaired forecast records cannot pass verification."""
import csv,tempfile,unittest
from pathlib import Path
from verify_results import load_predictions,mae,close,verify
class VerificationTests(unittest.TestCase):
 def test_saved_results(self):self.assertEqual(len(verify()),30)
 def test_hour_weighting(self):self.assertAlmostEqual(mae([{'actual':0,'HC':1},{'actual':0,'HC':1},{'actual':0,'HC':7}],'HC'),3)
 def test_duplicate_origin_rejected(self):
  with tempfile.TemporaryDirectory() as tmp:
   p=Path(tmp)/'bad.csv';p.write_text('issue_utc,actual,HC,CW,HCW\na,1,2,3,4\na,1,2,3,4\n')
   with self.assertRaises(ValueError):load_predictions(p)
 def test_nonfinite_rejected(self):
  with tempfile.TemporaryDirectory() as tmp:
   p=Path(tmp)/'bad.csv';p.write_text('issue_utc,actual,HC,CW,HCW\na,1,nan,3,4\n')
   with self.assertRaises(ValueError):load_predictions(p)
 def test_wrong_value_rejected(self):
  with self.assertRaises(AssertionError):close(1,1.01)
if __name__=='__main__':unittest.main()
