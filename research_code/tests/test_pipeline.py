import numpy as np
import pandas as pd
from src.core import construct,feats,mask_usable

def example():
    idx=pd.date_range('2021-01-01',periods=60,freq='h',tz='UTC',name='timestamp')
    d=pd.DataFrame(index=idx)
    for p in ['pm25','pm10','o3','no2']:d[p]=np.arange(len(idx),dtype=float)
    d['temperature']=10.;d['humidity']=50.;d['pressure']=1000.
    d['wind_speed']=2.;d['wind_direction']=90.
    return d

def test_elapsed_hours_and_past_lags():
    raw=example();x=construct(raw,24)
    assert x.loc[raw.index[23],'pm25_lag_23']==0
    assert x.loc[raw.index[10],'pm25_target']==34
    assert x.loc[raw.index[10],'target_timestamp']==raw.index[34]

def test_no_future_interpolation_and_missing_truth():
    raw=example();raw.loc[raw.index[8],'pm25']=np.nan
    x=construct(raw,1,max_ffill=0)
    assert np.isnan(x.loc[raw.index[8],'pm25_lag_0'])
    assert np.isnan(x.loc[raw.index[7],'pm25_target'])
    assert not mask_usable(x,'pm25','HCW').loc[raw.index[7]]
    y=construct(raw,1,max_ffill=2)
    assert y.loc[raw.index[8],'pm25_lag_0']==7
    assert np.isnan(y.loc[raw.index[7],'pm25_target'])
