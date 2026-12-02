import importlib.util
import pathlib
import numpy as np
import pandas as pd

SCRIPT=pathlib.Path(__file__).resolve().parents[1]/'src'/'extension_replication_phase1.py'
spec=importlib.util.spec_from_file_location('phase1',SCRIPT)
m=importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

def test_same_eligibility_for_all_weather_sets():
    d=pd.date_range('2023-11-01', '2024-03-01', freq='h',tz='UTC',inclusive='left')
    g=pd.DataFrame({'pollution_hour_start_utc':d,'pollution_hour_end_utc':d+pd.Timedelta(hours=1),
                    'assumed_retrospective_issue_utc':d+pd.Timedelta(hours=1), 'o3':np.arange(len(d),dtype=float)%80})
    for model in m.MODEL_SETS:
        for feat in m.features('o3',model):
            if feat.startswith('era5_'):g[feat]=10.0
    x,tr,te=m.frame_for_horizon(g,'o3',12)
    assert not tr.empty and not te.empty and not (x.loc[tr,'target_hour_end_utc']>m.CUTOFF).any()
    assert x.loc[te,'assumed_retrospective_issue_utc'].min()>=m.CUTOFF
    assert x.loc[te,'target_hour_end_utc'].max()<=m.EVAL_END

def test_bootstrap_hourly_weighted_and_reproducible():
    days=pd.date_range('2024-01-01',periods=49,freq='D',tz='UTC')
    ts=[];v=[]
    for j,d in enumerate(days):
        for hour in range(3 if j%2 else 24):
            ts.append(d+pd.Timedelta(hours=hour)); v.append(2.0 if j%2==0 else -1.0)
    assert abs(np.mean(v)-0.0)>0.1
    a=m.circular_day_block_ci(ts,v,7,200,42)
    assert a==m.circular_day_block_ci(ts,v,7,200,42)
    assert a[0]<=a[1] and a[1]>0

def test_primary_feature_group_and_no_future_era5():
    f=m.features('o3','HC_ERA5_RICH')
    assert all(not s.startswith('era5_previous_') for s in f)
    assert 'era5_end_precipitation_mm_hour_ending_at_valid_time' in f
    assert len(m.features('o3','HC'))==15
    assert m.HORIZONS==(1,3,6,12,24)
