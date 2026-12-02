from pathlib import Path
import sys
import pandas as pd
sys.path.insert(0,str(Path(__file__).resolve().parent))
import analyze as a
rows=[]
for pol in ['pm25','pm10','o3','no2']:
    d=pd.read_csv(a.OUT/f'interpolation_{pol}.csv',parse_dates=['issue'])
    es={}
    for setting,g in d.groupby('setting'):
        es[setting]=a.errors(g)[0]
    old=es['linear3'];new=es['no_fill']
    assert old.index.equals(new.index)
    delta=(old.B-old.C)-(new.B-new.C)
    r=a.mean_ci(delta,family=4)
    rows.append(dict(pollutant=pol,n=len(delta),raw_gain_no_fill=(new.B-new.C).mean(),raw_gain_linear3=(old.B-old.C).mean(),
       residual_gain_no_fill=(new.B-new.D).mean(),residual_gain_linear3=(old.B-old.D).mean(),difference=r['estimate'],low=r['low'],high=r['high']))
pd.DataFrame(rows).to_csv(a.OUT/'interpolation_effects.csv',index=False)
