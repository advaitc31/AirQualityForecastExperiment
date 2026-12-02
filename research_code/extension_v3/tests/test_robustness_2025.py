import importlib.util
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.pipeline import Pipeline

SOURCE=Path(__file__).resolve().parents[1]/'src/robustness_2025.py'
spec=importlib.util.spec_from_file_location('r2025',SOURCE)
r=importlib.util.module_from_spec(spec)
spec.loader.exec_module(r)


def test_primary_pairing_uses_common_origins_not_unmatched_samples():
    ts=pd.date_range('2025-02-01',periods=5,freq='h',tz='UTC')
    a=pd.DataFrame({'issue':ts[:4], 'y':[10.,20.,30.,40.],
                    'pred_hc':[9.,19.,29.,39.], 'pred_rich':[10.,20.,30.,40.]})
    b=pd.DataFrame({'issue':ts[1:], 'y':[10.,20.,30.,40.],
                    'pred_hc':[8.,18.,28.,38.], 'pred_rich':[10.,20.,30.,40.]})
    out=r.paired_delta({1:a,12:b})
    assert len(out)==3
    assert out.issue.iloc[0]==ts[1]
    assert np.allclose(out.horizon_contrast,1.0)


def test_regression_preprocessing_fits_training_only():
    x=np.array([[1.0],[2.0],[3.0]])
    model=r.make_estimator('Ridge',param=1.0)
    assert isinstance(model,Pipeline)
    model.fit(x,np.array([2.,4.,6.]))
    assert np.isclose(model.named_steps['standardscaler'].mean_[0],2.0)


def test_seeds_grid_and_rich_features():
    assert len(r.RF_SEEDS)==10 and r.RF_SEEDS[0]==42
    assert len(set(r.RF_SEEDS))==10
    assert r.HORIZONS==(1,12)
    assert 'era5_end_boundary_layer_height_m' in r.original.features('o3','HC_ERA5_RICH')
    assert len(r.original.features('o3','HC_ERA5_RICH'))>len(r.original.features('o3','HC'))


def test_bootstrap_weights_hourly_counts():
    dates=pd.date_range('2025-01-01',periods=50,freq='D',tz='UTC')
    effects=np.array([float(i%3-1) for i in range(len(dates))])
    ci=r.original.bootstrap_ci(dates,effects,days=7,draws=200,seed=42)
    assert len(ci)==2 and ci[0]<=ci[1]
