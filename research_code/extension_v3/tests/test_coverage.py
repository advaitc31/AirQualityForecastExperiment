from pathlib import Path
import sys
import numpy as np
import pandas as pd
sys.path.insert(0,str(Path(__file__).resolve().parents[1] / "src"))
from audit_station_coverage import load_and_check,longest_gap


def test_longest_gap():
    assert longest_gap([True,False,True,True,False,True])==2
    assert longest_gap([False,False])==0


def test_duplicate_nonconflicting(tmp_path):
    p=tmp_path/'site.csv'
    t=['2021-01-01T00:00:00Z','2021-01-01T00:00:00Z','2021-01-01T01:00:00Z']
    pd.DataFrame({'timestamp_utc':t,'site_requested':['CLL2']*3,'code':['CLL2']*3,
                  'pm2.5':[1.0,np.nan,2.0],'no2':[10.,10.,11.]}).to_csv(p,index=False)
    d,dupes=load_and_check(p,'CLL2')
    assert len(d)==2 and dupes==2
    assert d.iloc[0]['pm2.5']==1.0
    assert d.iloc[0]['no2']==10.


def test_conflicting_duplicate_rejected(tmp_path):
    p=tmp_path/'site.csv'
    pd.DataFrame({'timestamp_utc':['2021-01-01T00:00:00Z']*2,
                  'site_requested':['CLL2']*2,'pm10':[11.,18.]}).to_csv(p,index=False)
    import pytest
    with pytest.raises(ValueError,match='CONFLICTING'):
        load_and_check(p,'CLL2')
