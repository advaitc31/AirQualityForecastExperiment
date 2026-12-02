import sys
from pathlib import Path
import numpy as np
import pandas as pd

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from compare_weather_sources import relative_humidity,model_features,build_frame,MODELS,COMPARE


def test_relative_humidity():
    vals=relative_humidity(np.array([20.,10.]),np.array([20.,0.]))
    assert np.isclose(vals[0],100.0)
    assert 40<vals[1]<60


def test_complete_case_is_identical_for_weather_sets():
    hours=pd.date_range('2023-12-30',periods=80,freq='h',tz='UTC')
    d=pd.DataFrame({'timestamp':hours,'issue':hours+pd.Timedelta(hours=1),'o3':np.arange(80,dtype=float)+4})
    cols=set().union(*(model_features('o3',x) for x in MODELS))
    for col in cols:
        if col not in d:d[col]=1.0
    # Force a specific weather source to be missing: all models must lose the hour.
    d.loc[50,'heathrow_temperature']=np.nan
    out,tr,te=build_frame(d,'o3',1)
    assert not bool(te.iloc[50]);assert tr.sum()>0
    assert not (out.loc[tr,'target_hour_end']>pd.Timestamp('2024-01-01T00:00Z')).any()


def test_model_signs_and_scope():
    assert ('HEATHROW','ERA5_BASIC_END') in COMPARE
    assert ('ERA5_BASIC_END','ERA5_RICH_END') in COMPARE
    assert set(MODELS)=={'HC','HEATHROW','ERA5_BASIC_END','ERA5_RICH_END','ERA5_RICH_PREVIOUS'}


def test_future_target_boundary_excluded():
    hours=pd.date_range('2023-12-29',periods=100,freq='h',tz='UTC')
    d=pd.DataFrame({'timestamp':hours,'issue':hours+pd.Timedelta(hours=1),'o3':2.0})
    for col in set().union(*(model_features('o3',x) for x in MODELS)):
        if col not in d:d[col]=1.0
    out,tr,te=build_frame(d,'o3',12)
    assert not (out.loc[tr,'target_hour_end']>pd.Timestamp('2024-01-01T00:00Z')).any()
