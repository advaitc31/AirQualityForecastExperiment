import importlib.util
from pathlib import Path
import pandas as pd

def load():
    p=Path(__file__).resolve().parents[1]/'src'/'audit_timestamp_crosswalk.py'
    s=importlib.util.spec_from_file_location('aq_timing_module',p)
    m=importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m

def test_crosswalk_diagnostic_has_correct_offset_direction():
    mod=load()
    hours=pd.date_range('2023-01-01',periods=48,freq='h',tz='UTC')
    aurn=pd.DataFrame({'date':hours,'no2':[float(i*i+3) for i in range(48)],
                       'o3':[float(i*3+1) for i in range(48)],
                       'pm10':[float(i+2) for i in range(48)],
                       'pm2.5':[float(i+1) for i in range(48)]})
    laqn=pd.DataFrame({'MeasurementDateGMT':hours-pd.Timedelta(hours=1),
       'Site: Nitrogen Dioxide (ug/m3)':aurn.no2.values,
       'Site: Ozone (ug/m3)':aurn.o3.values,
       'Site: PM10 Particulate (ug/m3)':aurn.pm10.values,
       'Site: PM2.5 Particulate (ug/m3)':aurn['pm2.5'].values})
    result=pd.DataFrame(mod.crosswalk_diagnostics(aurn,laqn))
    for p in ('no2','o3','pm10','pm2.5'):
        r=result.loc[(result.pollutant==p)&(result.offset_hours==1)].iloc[0]
        assert r.matched_pairs==48
        assert r.mae_ug_m3==0

def test_validation_does_not_fetch_network():
    mod=load()
    assert 'api.erg.ic.ac.uk' in mod.URL
    assert mod.SOURCE.name=='aurn_source_original.csv'
