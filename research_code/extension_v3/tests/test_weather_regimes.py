from importlib.util import spec_from_file_location,module_from_spec
from pathlib import Path
import numpy as np,pandas as pd
s=spec_from_file_location('regime',Path(__file__).parents[1]/'src/analyze_weather_regimes.py')
m=module_from_spec(s);s.loader.exec_module(m)

def test_labels_and_no_middle_quartiles():
    w=pd.DataFrame({'precipitation_mm_hour_ending_at_valid_time':[0,0.1,1],
        'solar_radiation_W_m2_hour_ending_at_valid_time':[0,200,20],
        'boundary_layer_height_m':[100,500,900], 'wind_change_m_s':[.1,1.,4.]})
    r=m.define_groups(w,dict(rain_mm=.1,solar_W_m2=150.,boundary_layer_q25_m=200.,
        boundary_layer_q75_m=800.,wind_change_q25_m_s=.2,wind_change_q75_m_s=3.))
    assert list(r.regime_rain)==['low','high','high']
    assert list(r.regime_boundary_layer)==['low','omit','high']

def test_matched_difference_uses_same_origin_horizons():
    rows=[]
    for h in (1,12):
      for model in ('HC','HC_ERA5_RICH'):
        rows.append(dict(site_code='KC1',pollutant='o3',horizon_h=h,model=model,
            assumed_retrospective_issue_utc='2025-02-01T00:00Z',actual=20.,prediction={
              (1,'HC'):17.,(1,'HC_ERA5_RICH'):19.,(12,'HC'):14.,(12,'HC_ERA5_RICH'):18.}[(h,model)]))
    out=m.matched_gain(pd.DataFrame(rows),'KC1','o3')
    assert len(out)==1
    assert out.contrast_12_minus_1.iloc[0]==2.0  # gain12=4, gain1=2

def test_bootstrap_returns_draws():
    t=pd.date_range('2025-01-01',periods=240,freq='h',tz='UTC')
    d=pd.DataFrame(dict(issue=t,contrast_12_minus_1=np.arange(240)%5))
    groups=np.array(['low' if i%3 else 'high' for i in range(240)])
    z=m.boots_for_groups(d,groups,n=100,seed=1)
    assert len(z)==100 and np.isfinite(z).all()
