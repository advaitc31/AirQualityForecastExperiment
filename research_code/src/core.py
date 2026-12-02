"""Forecast-origin-safe data loading, feature construction and fitting."""
from pathlib import Path
import json
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor, HistGradientBoostingRegressor
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

POLLUTANTS = ['pm25','pm10','o3','no2']
WX = ['temperature','humidity','pressure','wind_u','wind_v']
TIME = ['hour_sin','hour_cos','hour_sin2','hour_cos2','dow_sin','dow_cos','doy_sin','doy_cos','doy_sin2','doy_cos2']

def load_raw(path):
    df = pd.read_csv(path)
    required = ['timestamp'] + POLLUTANTS + ['temperature','humidity','pressure','wind_speed','wind_direction']
    missing = set(required)-set(df.columns)
    if missing: raise ValueError(f'Missing columns: {missing}; verify R import mappings')
    df['timestamp'] = pd.to_datetime(df.timestamp, utc=True, errors='raise')
    if df.timestamp.isna().any() or df.timestamp.duplicated().any(): raise ValueError('Missing/duplicate timestamps')
    df = df.set_index('timestamp').sort_index()
    if not ((df.index.minute == 0).all() and (df.index.second == 0).all()):
        raise ValueError('Source timestamps not aligned to exact hours')
    # The full hourly grid is essential: shift(n) then represents n elapsed hours.
    df = df.reindex(pd.date_range('2021-01-01', '2024-12-31 23:00', freq='h', tz='UTC', name='timestamp'))
    bounds = {'pm25':(0,500),'pm10':(0,600),'o3':(0,300),'no2':(0,400),
              'temperature':(-20,45),'humidity':(0,100),'wind_speed':(0,60),
              'wind_direction':(0,360),'pressure':(900,1100)}
    log=[]
    for c,(lo,hi) in bounds.items():
        df[c] = pd.to_numeric(df[c],errors='coerce')
        bad = df[c].notna() & ~df[c].between(lo,hi)
        log.append({'variable':c,'bad_qc':int(bad.sum()),'missing_pre_qc':int(df[c].isna().sum())})
        df.loc[bad,c] = np.nan
    return df, pd.DataFrame(log)

def construct(raw, horizon, max_ffill=0):
    d=raw.copy()
    # Default avoids imputation altogether. If enabled, forward fill is CAUSAL only;
    # cap by elapsed hours and never use target values after the forecast origin.
    if max_ffill:
        d[POLLUTANTS+['temperature','humidity','pressure','wind_speed','wind_direction']] = (
            d[POLLUTANTS+['temperature','humidity','pressure','wind_speed','wind_direction']]
            .ffill(limit=int(max_ffill)))
    wd=np.deg2rad(d['wind_direction'])
    d['wind_u']=d.wind_speed*np.sin(wd)
    d['wind_v']=d.wind_speed*np.cos(wd)
    origin=d.index
    hour=origin.hour.to_numpy(); dow=origin.dayofweek.to_numpy(); doy=origin.dayofyear.to_numpy()
    for name,n,period in [('hour',hour,24),('dow',dow,7),('doy',doy,365.25)]:
        d[f'{name}_sin']=np.sin(2*np.pi*n/period)
        d[f'{name}_cos']=np.cos(2*np.pi*n/period)
        if name!='dow':
            d[f'{name}_sin2']=np.sin(4*np.pi*n/period)
            d[f'{name}_cos2']=np.cos(4*np.pi*n/period)
    for p in POLLUTANTS:
        for lag in [0,1,2,5,23]: d[f'{p}_lag_{lag}']=d[p].shift(lag)
        # Ground truth ALWAYS comes from original observed raw values, not imputed values.
        d[f'{p}_target']=raw[p].shift(-horizon)
    d['target_timestamp']=d.index+pd.Timedelta(hours=horizon)
    # Gap reindexing guarantees row shift is actual elapsed time.
    assert ((d.target_timestamp-d.index)==pd.Timedelta(hours=horizon)).all()
    return d

def feats(p, groups):
    f=[]
    if 'H' in groups: f += [f'{p}_lag_{lag}' for lag in [0,1,2,5,23]]
    if 'C' in groups: f += TIME
    if 'W' in groups: f += WX
    return f

def mask_usable(d,p,groups):
    f=feats(p,groups)
    return d[f+[f'{p}_target']].notna().all(axis=1) if f else d[f'{p}_target'].notna()

def make_model(architecture, params, seed=42):
    if architecture=='rf':
        return RandomForestRegressor(**{**params,'random_state':seed})
    if architecture=='ridge':
        return make_pipeline(StandardScaler(),Ridge(alpha=10.0))
    if architecture=='hgb':
        return HistGradientBoostingRegressor(max_iter=200, max_leaf_nodes=15,
                                              l2_regularization=1.0,random_state=seed)
    raise ValueError(architecture)

def score_predictions(y,pred):
    return {'MAE':mean_absolute_error(y,pred),'RMSE':np.sqrt(mean_squared_error(y,pred)),
            'R2':r2_score(y,pred)}

def fit_predict(d,p,groups,train_start,train_end,test_start,test_end,architecture='rf',
                params=None,seed=42,strict_common=None):
    """Intervals are [start,end), UTC; enforce train TARGETS earlier than test origins."""
    params=params or {}
    tr=(d.index>=pd.Timestamp(train_start,tz='UTC')) & (d.target_timestamp<pd.Timestamp(train_end,tz='UTC'))
    te=(d.index>=pd.Timestamp(test_start,tz='UTC')) & (d.index<pd.Timestamp(test_end,tz='UTC'))
    te &= (d.target_timestamp<pd.Timestamp(test_end,tz='UTC'))
    valid=mask_usable(d,p,groups)
    tr &= valid;te &= valid
    if strict_common is not None: tr &= strict_common; te &= strict_common
    if not tr.any() or not te.any(): raise ValueError(f'Empty train/test {p} {groups}: {train_start} to {test_end}')
    feature_names=feats(p,groups)
    ytr=d.loc[tr,f'{p}_target'].to_numpy()
    yte=d.loc[te,f'{p}_target'].to_numpy()
    if not feature_names:
        # Zero-feature intercept-only baseline: training mean, never test mean.
        pred=np.full(len(yte),ytr.mean())
    else:
        model=make_model(architecture,params,seed)
        model.fit(d.loc[tr,feature_names],ytr)
        pred=model.predict(d.loc[te,feature_names])
    out=pd.DataFrame({'origin':d.index[te], 'target_time':d.loc[te,'target_timestamp'].to_numpy(),
                      'actual':yte,'prediction':pred})
    return out

def append_rows(path,frame):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    frame.to_csv(path,mode='a',header=not path.exists(),index=False)
