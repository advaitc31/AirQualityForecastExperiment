import numpy as np
import pandas as pd
import pytest
from src.revision_utils import (paired_values, hourly_paired_gain,
    weighted_circular_day_bootstrap, exact_horizon_training_changes)


def sample_predictions():
    dates=pd.date_range('2023-07-01',periods=12,freq='h',tz='UTC')
    rows=[]
    for i,t in enumerate(dates):
        rows.append({'origin':t,'model':'HC','actual':10.,'prediction':11.+i/10})
        rows.append({'origin':t,'model':'HCW','actual':10.,'prediction':10.5+i/10})
    return pd.DataFrame(rows)


def test_exact_pairing_and_truth_integrity():
    g=sample_predictions()
    wide,y=paired_values(g)
    assert len(wide)==12
    gain=hourly_paired_gain(g)
    assert np.allclose(gain,0.5)
    bad=g.copy(); bad.loc[1,'actual']=13
    with pytest.raises(ValueError,match='Inconsistent'):
        paired_values(bad)
    bad=pd.concat([g,g.iloc[[0]]],ignore_index=True)
    with pytest.raises(ValueError,match='Duplicate'):
        paired_values(bad)


def test_bootstrap_is_hour_weighted_not_equal_day_weighted():
    # Day1 one forecast gain 10, day2 24 forecasts gain 0: mean gain must be 10/25.
    times=[pd.Timestamp('2023-07-01 12:00',tz='UTC')]
    times+=list(pd.date_range('2023-07-02',periods=24,freq='h',tz='UTC'))
    # More days satisfy circular bootstrap two-block minimum.
    times+=list(pd.date_range('2023-07-03',periods=24,freq='h',tz='UTC'))
    times+=list(pd.date_range('2023-07-04',periods=24,freq='h',tz='UTC'))
    gain=pd.Series([10.]+[0.]*72,index=pd.DatetimeIndex(times))
    out=weighted_circular_day_bootstrap(gain,1,300,42,4)
    assert np.isclose(out['observed_hourly_mean'],10/73)
    assert out['n_hours']==73
    assert out['family_ci_low']<=out['ci_low']
    assert out['family_ci_high']>=out['ci_high']


def test_changes_use_exact_elapsed_hours_and_skip_gaps():
    dates=pd.date_range('2023-01-01',periods=10,freq='h',tz='UTC')
    values=pd.Series(np.arange(10,dtype=float),index=dates)
    values.iloc[3]=np.nan
    out=exact_horizon_training_changes(values,2,'2023-01-01','2023-01-01 10:00')
    # 8 possible differences, 2 crossing the missing observation removed.
    assert len(out)==6
    assert (out==2).all()
    observed_only=values.dropna()
    out2=exact_horizon_training_changes(observed_only,2,'2023-01-01','2023-01-01 10:00')
    pd.testing.assert_series_equal(out,out2)


def test_no_mechanical_future_dependence_of_episode_training_threshold():
    times=pd.date_range('2023-01-01',periods=200,freq='h',tz='UTC')
    x=pd.Series(np.arange(200,dtype=float),index=times)
    start='2023-01-01';end='2023-01-04'
    threshold_series=exact_horizon_training_changes(x,12,start,end)
    y=x.copy();y.loc[y.index>=pd.Timestamp(end,tz='UTC')]=1e9
    threshold_series2=exact_horizon_training_changes(y,12,start,end)
    pd.testing.assert_series_equal(threshold_series,threshold_series2)
