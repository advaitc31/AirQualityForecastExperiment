"""Post-hoc development-only seasonal and factorial comparisons; no model refits."""
import argparse
from pathlib import Path
import numpy as np
import pandas as pd
p=argparse.ArgumentParser()
p.add_argument('--stage',required=True,choices=['seasonal','crossover'])
a=p.parse_args()
if a.stage=='seasonal':
    d=pd.read_csv('results/development_predictions.csv',parse_dates=['origin'])
    d=d[d.model.isin(['HC','HCW'])].copy()
    d['season']=np.select([d.origin.dt.month.isin([12,1,2]),d.origin.dt.month.isin([3,4,5]),
                           d.origin.dt.month.isin([6,7,8])],['DJF','MAM','JJA'],default='SON')
    out=[]
    for key,g in d.groupby(['pollutant','horizon','scheme','test_start','season']):
        v=g.pivot(index='origin',columns='model',values='prediction')
        if not {'HC','HCW'}.issubset(v.columns) or len(v)<20:continue
        actual=g.drop_duplicates('origin').set_index('origin').actual.loc[v.index]
        b=abs(actual-v.HC).mean(); c=abs(actual-v.HCW).mean()
        out.append(dict(zip(['pollutant','horizon','scheme','test_start','season'],key))|
                   {'n':len(v),'MAE_B':b,'MAE_C':c,'MAE_reduction':b-c,
                    'pct_reduction':100*(b-c)/b})
    pd.DataFrame(out).to_csv('results/development_seasons.csv',index=False)
    print('Saved development_seasons.csv; test subset, NOT seasonal-specific training.')
else:
    d=pd.read_csv('results/factorial_predictions.csv',parse_dates=['origin'])
    rows=[]
    for key,g in d.groupby(['pollutant','horizon','scheme','test_start']):
        v=g.pivot(index='origin',columns='model',values='prediction')
        required=['HC','HCW','CW']
        if not set(required).issubset(v.columns):raise ValueError('Missing factorial groups')
        actual=g.drop_duplicates('origin').set_index('origin').actual.loc[v.index]
        mae={k:abs(actual-v[k]).mean() for k in required}
        # Positive = weather's conditional increment > history's conditional increment.
        w=mae['HC']-mae['HCW']
        history=mae['CW']-mae['HCW']
        rows.append(dict(zip(['pollutant','horizon','scheme','test_start'],key))|
                    {'weather_increment_MAE':w,'history_increment_MAE':history,
                     'weather_minus_history':w-history,
                     'weather_exceeds_history':bool(w>history)})
    pd.DataFrame(rows).to_csv('results/development_contributions.csv',index=False)
    print('Saved contrasts. No significance/CI here: crossover claims REQUIRE uncertainty.')
