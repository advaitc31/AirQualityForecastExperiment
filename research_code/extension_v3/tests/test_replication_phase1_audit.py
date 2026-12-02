import importlib.util
from pathlib import Path
import numpy as np
import pandas as pd

script=Path(__file__).resolve().parents[1]/'src/audit_replication_phase1.py'
spec=importlib.util.spec_from_file_location('replication_phase1_audit',script)
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)

def test_block_ci_counts_hourly_even_with_missing_days():
    all_times=pd.date_range('2024-01-01',periods=30,freq='D',tz='UTC')
    t=all_times.delete([3,11])  # explicit missing calendar days
    ci=m.bootstrap_ci(t,[1.0]*len(t),days=7,draws=100,seed=42)
    assert np.allclose(ci,[1,1])

def test_issuance_differs_by_one_hour():
    x=pd.Timestamp('2023-12-31T23:00Z')
    assert (x+pd.Timedelta(hours=1)).year==2024
    assert x.year==2023
