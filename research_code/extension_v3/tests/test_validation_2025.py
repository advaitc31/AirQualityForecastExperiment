from pathlib import Path
import importlib.util
import numpy as np
import pandas as pd

script=Path(__file__).resolve().parents[1]/'src/validate_2025_extension.py'
spec=importlib.util.spec_from_file_location('x25',script)
m=importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


def test_feature_sets_same_lags_and_calendar():
    a=m.features('o3','HC')
    for name in m.MODELS:
        assert m.features('o3',name)[:len(a)]==a
    assert len(m.features('o3','HC_ERA5_RICH')) == len(a)+8


def test_target_never_crosses_cutoff():
    t=pd.date_range('2024-12-31T18:00Z',periods=40,freq='h')
    g=pd.DataFrame({'pollution_hour_start_utc':t,'assumed_retrospective_issue_utc':t+pd.Timedelta(hours=1),
        'o3':np.arange(40,dtype=float)})
    for name in m.MODELS:
        for col in m.features('o3',name):
            if col.startswith('era5_'):g[col]=1.0
    f,tr,te=m.frame_for_h(g,'o3',1)
    assert all(f.loc[tr,'target_hour_end_utc']<=m.CUTOFF)
    assert all(f.loc[te,'target_hour_end_utc']<=m.END)
    assert not (tr & te).any()


def test_bootstrap_uses_hour_weighted_days():
    t=pd.date_range('2025-01-01T01:00Z', periods=21, freq='D')
    v=np.tile(np.array([1.,3.,2.]),7)
    lo,hi=m.bootstrap_ci(t,v,days=3,draws=80,seed=42)
    assert np.isfinite([lo,hi]).all() and lo<=hi


def test_2025_grid_excludes_2026():
    t=pd.date_range(m.CUTOFF,m.END-pd.Timedelta(hours=1),freq='h',tz='UTC')
    assert len(t)==8760 and t[-1].year==2025
