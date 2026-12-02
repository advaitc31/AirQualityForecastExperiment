"""Local tests; do not access the network."""
import csv
import importlib.util
from pathlib import Path
import unittest

SCRIPT = Path(__file__).resolve().parents[1]/'src'/'download_laqn_sites.py'
spec = importlib.util.spec_from_file_location('laqn',SCRIPT)
laqn=importlib.util.module_from_spec(spec)
spec.loader.exec_module(laqn)

class LAQNTests(unittest.TestCase):
    def test_url_and_station_codes(self):
        from datetime import datetime
        u=laqn.make_url('BL0',datetime(2023,1,1),datetime(2023,2,1))
        self.assertIn('SiteCode=BL0',u)
        self.assertIn('EndDate=01-Feb-2023',u)
        self.assertEqual(laqn.SITE_INFO['CD1']['name'],'Camden - Swiss Cottage')
    def test_partial_end_boundary(self):
        from datetime import datetime
        csvb=(b'MeasurementDateGMT,Camden - Bloomsbury: Nitrogen Dioxide (ug/m3),Camden - Bloomsbury: Ozone (ug/m3)\n'
              b'2023-01-01 00:00,3,4\n2023-01-01 01:00,,6\n2023-02-01 00:00,,\n')
        rows,qc=laqn.parse_csv(csvb,'BL0',datetime(2023,1,1),datetime(2023,2,1))
        self.assertEqual(len(rows),2)
        self.assertEqual(qc['source_rows'],3)
        self.assertEqual(qc['excluded_outside_requested_interval'][0]['nonempty'],0)
        self.assertEqual(qc['in_range_nonmissing_by_pollutant']['no2_ug_m3'],1)
    def test_reject_wrong_site(self):
        from datetime import datetime
        bad=b'MeasurementDateGMT,Other Site: Nitrogen Dioxide (ug/m3)\n2023-01-01 00:00,12\n'
        with self.assertRaises(ValueError):
            laqn.parse_csv(bad,'BL0',datetime(2023,1,1),datetime(2023,2,1))
    def test_calendar_leap_hour_count(self):
        from datetime import datetime
        rows=laqn.coverage([],('KC1',),datetime(2021,1,1),datetime(2024,12,1))
        d=[r for r in rows if r['period_start_inclusive']=='2024-01-01T00:00:00' and r['pollutant']=='o3_ug_m3']
        self.assertEqual(len(d),1)
        self.assertEqual(d[0]['expected_hours'],8784)
    def test_real_supplied_sample_when_available(self):
        p=Path('/mnt/data/KC1_2023_Jan_api_raw.csv')
        if not p.exists(): self.skipTest('real uploaded CSV not mounted on Mac')
        from datetime import datetime
        rows,qc=laqn.parse_csv(p.read_bytes(),'KC1',datetime(2023,1,1),datetime(2023,2,1))
        self.assertEqual(len(rows),744)
        self.assertEqual(qc['in_range_nonmissing_by_pollutant']['no2_ug_m3'],738)
        self.assertEqual(qc['in_range_nonmissing_by_pollutant']['o3_ug_m3'],738)
        self.assertEqual(qc['nonempty_excluded_boundary_rows'],0)

if __name__=='__main__':unittest.main()
