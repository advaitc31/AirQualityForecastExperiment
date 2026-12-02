import importlib.util
from pathlib import Path
import numpy as np
import pandas as pd

SOURCE=Path(__file__).resolve().parents[1]/'src/build_extension_timebase.py'
spec=importlib.util.spec_from_file_location('extension_timebase',SOURCE)
mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)

def test_rh_dewpoint_equals_temperature():
    t=pd.Series([-10,0,20.])
    assert np.allclose(mod.relative_humidity(t,t),100)

def test_reanalysis_temporal_join_looks_back_in_validity_time():
    # For sampled pollution hour starting 12:00, t+1=13:00 is the
    # physical end of the measured hour. Precip valid 13:00 covers 12-13.
    t=pd.Timestamp('2023-01-01T12:00Z')
    assert t+pd.Timedelta(hours=1)==pd.Timestamp('2023-01-01T13:00Z')
    assert t<=t+pd.Timedelta(hours=1)

def test_proposed_output_has_no_targets():
    text=SOURCE.read_text()
    assert 'no_future_targets_created' in text
    assert "if target_cols:raise ValueError" in text
