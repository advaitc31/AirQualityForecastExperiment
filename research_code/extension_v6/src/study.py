"""Independent geographic ozone replication. Freeze before any fitting."""
from pathlib import Path
import json,hashlib,sys,time
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
P=Path(__file__).resolve().parents[1]
HORIZONS=[1,3,6,12,24]
H=[f'lag{k}' for k in [0,1,2,5,23]]
C=[f'{x}_{v}' for x in ['hour','dow','doy'] for v in (['sin','cos'] if x=='dow' else ['sin','cos','sin2','cos2'])]
W=['temperature_2m','relative_humidity_2m','surface_pressure','u','v','precipitation','shortwave_radiation']
GROUPS={'H':H,'C':C,'W':W}
CUT=pd.Timestamp('2025-01-01',tz='UTC'); END=pd.Timestamp('2026-01-01',tz='UTC')
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def sites():
 s=pd.read_csv(P/'data/site_selection.csv'); return s.loc[s.selected,'site_id'].tolist()
def base(s):
 a=pd.read_csv(P/f'data/{s}_air.csv',parse_dates=['time']).set_index('time'); a.index=pd.to_datetime(a.index,utc=True)
 assert not a.index.duplicated().any()
 a=a.reindex(pd.date_range('2021-01-01','2026-01-01',freq='h',inclusive='left',tz='UTC'))
 a.loc[~np.isfinite(a.o3)|a.o3.lt(0),'o3']=np.nan
 j=json.loads((P/f'data/raw/{s}_era5.json').read_text()); assert j['utc_offset_seconds']==0
 units=j['hourly_units']; expected={'temperature_2m':'°C','relative_humidity_2m':'%','surface_pressure':'hPa','wind_speed_10m':'m/s','wind_direction_10m':'°','precipitation':'mm','shortwave_radiation':'W/m²'}
 assert all(units[k]==v for k,v in expected.items()),units
 w=pd.DataFrame(j['hourly']);w.index=pd.to_datetime(w.pop('time'),utc=True); assert not w.index.duplicated().any()
 w['u']=-w.wind_speed_10m*np.sin(np.radians(w.wind_direction_10m));w['v']=-w.wind_speed_10m*np.cos(np.radians(w.wind_direction_10m))
 assert w[W].notna().all().all(); assert np.isfinite(w[W].values).all()
 a['issue']=a.index+pd.Timedelta(hours=1)
 # Timestamp alignment, never positional join; weather valid at assumed issue.
 a[W]=w[W].reindex(pd.DatetimeIndex(a.issue)).to_numpy()
 for lag,col in zip([0,1,2,5,23],H):a[col]=a.o3.shift(lag)
 for label,v,period in [('hour',a.issue.dt.hour,24),('dow',a.issue.dt.dayofweek,7),('doy',a.issue.dt.dayofyear,365.25)]:
  a[label+'_sin']=np.sin(2*np.pi*v/period);a[label+'_cos']=np.cos(2*np.pi*v/period)
  if label!='dow':a[label+'_sin2']=np.sin(4*np.pi*v/period);a[label+'_cos2']=np.cos(4*np.pi*v/period)
 return a

def frame(a,h):
 f=a.copy(); f['target']=a.o3.shift(-h); f['target_end']=a.issue+pd.Timedelta(hours=h); f['seasonal']=a.o3.shift(24-h)
 good=f[H+C+W+['target','seasonal']].notna().all(axis=1)
 tr=good&(f.target_end<=CUT)&(f.issue<CUT);te=good&(f.issue>=CUT)&(f.target_end<=END)
 assert (f.loc[tr,'target_end']<=CUT).all(); assert (f.loc[te,'target_end']>f.loc[te,'issue']).all()
 return f,tr,te

def audit():
 rows=[]
 for s in sites():
  a=base(s)
  for h in HORIZONS:
   f,tr,te=frame(a,h);assert tr.sum()>20000 and te.sum()>5000
   rows.append(dict(site=s,horizon=h,n_train=int(tr.sum()),n_test=int(te.sum()),last_training_target_end=str(f.loc[tr,'target_end'].max()),first_test_issue=str(f.loc[te,'issue'].min())))
 pd.DataFrame(rows).to_csv(P/'data/eligibility.csv',index=False);print(pd.DataFrame(rows).to_string(index=False))

def freeze():
 assert not list((P/'results').glob('pred_*.csv.gz'))
 fs=list((P/'src').glob('*.py'))+list((P/'src').glob('*.R'))+list((P/'data').rglob('*'))+[P/'docs/SELECTION_PROTOCOL.md']
 lock={'created_utc':str(pd.Timestamp.now(tz='UTC')),'files':{str(f.relative_to(P)):sha(f) for f in fs if f.is_file()},'sites':sites(),'weather':W,'models':['RF','Ridge'],'training':'2021-2024','test':'2025'}
 out=P/'docs/analysis_lock.json';assert not out.exists();out.write_text(json.dumps(lock,indent=2))
def verify():
 lock=json.loads((P/'docs/analysis_lock.json').read_text())
 for f,h in lock['files'].items():assert sha(P/f)==h,f

def run():
 verify()
 for s in sites():
  a=base(s)
  for h in HORIZONS:
   path=P/f'results/pred_{s}_{h}.csv.gz'
   if path.exists():continue
   f,tr,te=frame(a,h);out=f.loc[te,['issue','target','o3','seasonal']].copy();out['site']=s;out['horizon']=h;out['n_train']=tr.sum()
   for model in ['RF','Ridge']:
    for subset in ['C','HC','CW','HCW']:
     cols=sum([GROUPS[k] for k in subset],[])
     m=RandomForestRegressor(n_estimators=100,max_depth=12,min_samples_leaf=2,max_features=1.,random_state=42,n_jobs=4) if model=='RF' else make_pipeline(StandardScaler(),Ridge(alpha=1.))
     m.fit(f.loc[tr,cols].values,f.loc[tr,'target'].values);out[model+'_'+subset]=m.predict(f.loc[te,cols].values)
   out.to_csv(path,index=False);print('DONE',s,h,len(out),flush=True)
if __name__=='__main__':globals()[sys.argv[1]]()
