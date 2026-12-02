from datetime import datetime
from pathlib import Path
import importlib.util
import tempfile
import csv

src=Path(__file__).resolve().parents[1]/'src'/'audit_laqn_readiness.py'
spec=importlib.util.spec_from_file_location('readiness',src)
r=importlib.util.module_from_spec(spec)
spec.loader.exec_module(r)

def test_calendar_and_missingness():
    t=datetime(2024,2,28)
    d={'KC1':{t:{'o3_ug_m3':20.0}, t.replace(hour=1):{'o3_ug_m3':None}}}
    z=r.period_metrics(d,'KC1','o3_ug_m3',t,datetime(2024,2,29))
    assert z['expected_hours']==24
    assert z['valid_hours']==1
    assert z['longest_missing_hours']==23

def test_window_2024_hours():
    assert r.EXPECTED==35064
    assert int((datetime(2025,1,1)-datetime(2024,1,1)).total_seconds()/3600)==8784

def test_bad_negative_and_duplicates():
    with tempfile.TemporaryDirectory() as folder:
        f=Path(folder)/'toy.csv'
        with f.open('w',newline='') as out:
            w=csv.DictWriter(out,fieldnames=['site_code','MeasurementDateGMT',*r.POLLUTANTS]);w.writeheader()
            row={'site_code':'KC1','MeasurementDateGMT':'2024-01-01 00:00','no2_ug_m3':-0.5,'o3_ug_m3':'','pm10_ug_m3':'','pm25_ug_m3':''}
            w.writerow(row)
        obs,neg,total=r.read_hourly(f)
        assert total==1 and neg[('KC1','no2_ug_m3')]==1
        with f.open('a',newline='') as out:
            w=csv.DictWriter(out,fieldnames=['site_code','MeasurementDateGMT',*r.POLLUTANTS]);w.writerow(row)
        try: r.read_hourly(f)
        except ValueError as e: assert 'Duplicate timestamp' in str(e)
        else: raise AssertionError('duplicate was not detected')
