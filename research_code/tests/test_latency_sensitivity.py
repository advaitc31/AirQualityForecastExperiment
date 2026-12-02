import numpy as np
import pandas as pd
from latency_sensitivity import lagged_frame, summarize


def synthetic():
    idx = pd.date_range('2022-01-01',periods=90,freq='h',tz='UTC')
    x = np.arange(len(idx),dtype=float)
    return pd.DataFrame({'pm25':x,'pm10':x+100,'o3':x+200,'no2':x+300,
        'temperature':x+10,'humidity':x+20,'pressure':x+900,
        'wind_speed':x+2,'wind_direction':np.repeat(90.,len(x))},index=idx)


def test_features_lagged_but_targets_unchanged():
    raw=synthetic()
    d=lagged_frame(raw,12,2)
    t=raw.index[29]
    assert d.loc[t,'pm25_lag_0']==raw.loc[raw.index[27],'pm25']
    assert d.loc[t,'pm25_lag_5']==raw.loc[raw.index[22],'pm25']
    assert d.loc[t,'temperature']==raw.loc[raw.index[27],'temperature']
    assert np.isclose(d.loc[t,'wind_u'],raw.loc[raw.index[27],'wind_speed'])
    assert d.loc[t,'pm25_target']==raw.loc[raw.index[41],'pm25']
    assert d.loc[t,'target_timestamp']==raw.index[41]


def test_lag_missingness_not_filled():
    raw=synthetic()
    raw.loc[raw.index[27],'temperature']=np.nan
    d=lagged_frame(raw,1,2)
    assert np.isnan(d.loc[raw.index[29],'temperature'])
    assert not np.isnan(d.loc[raw.index[29],'pm25_lag_0'])


def test_pair_metrics():
    t=pd.date_range('2023-07-01',periods=20,freq='h',tz='UTC')
    rows=[]
    for lag in [1,2]:
        for h in [1,12]:
            for mod in ['HC','HCW']:
                for origin in t:
                    rows.append({'origin':origin, 'pollutant':'pm25','horizon':h,
                                 'lag_hours':lag,'model':mod,'actual':10.,
                                 'prediction':8. if mod=='HC' else 9.})
    met,contrast=summarize(pd.DataFrame(rows))
    assert len(met)==4
    assert np.allclose(met.MAE_improvement,1.)
    assert np.allclose(contrast.h_minus_1_gain,0.)
