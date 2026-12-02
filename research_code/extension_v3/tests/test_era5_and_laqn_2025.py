"""Offline verification of the 2025 delivery files; no network access."""
from pathlib import Path
import csv
import hashlib
import json
import sys

HERE=Path(__file__).resolve().parents[1]
DATA=HERE/'data'/'era5_marylebone_2025_hourly_valid_time.csv'
AUDIT=HERE/'data'/'era5_marylebone_2025_hourly_valid_time.audit.json'
SRC=HERE/'src'
sys.path.insert(0,str(SRC))


def test_era5_csv_exact_2025_clock():
    import pandas as pd
    df=pd.read_csv(DATA)
    t=pd.to_datetime(df['valid_time_utc'],utc=True)
    expected=pd.date_range('2025-01-01T00:00:00Z','2025-12-31T23:00:00Z',freq='h')
    assert t.equals(pd.Series(expected,name='valid_time_utc'))
    assert len(df)==8760 and df.notna().all().all()


def test_csv_checksum_matches_audit():
    manifest=json.loads(AUDIT.read_text())
    assert manifest['number_of_hours']==8760
    assert manifest['actual_era5_grid_point']=={'latitude':51.5,'longitude':-0.25}
    assert hashlib.sha256(DATA.read_bytes()).hexdigest()==manifest['output_csv_sha256']


def test_laqn_coverage_hours_and_missing_are_separate():
    import download_laqn_2025 as script
    from datetime import datetime
    rows=[{'site_code':'KC1','MeasurementDateGMT':'2025-01-01 00:00',
           'no2_ug_m3':3.0,'o3_ug_m3':'','pm10_ug_m3':'','pm25_ug_m3':''}]
    start=datetime(2025,1,1);end=datetime(2025,1,1,2)
    report=script.audit_coverage(rows,('KC1',),start,end)
    p={r['pollutant']:r for r in report}
    assert p['no2_ug_m3']['nonmissing_hours']==1
    assert p['o3_ug_m3']['nonmissing_hours']==0
    assert p['o3_ug_m3']['missing_hours']==2
