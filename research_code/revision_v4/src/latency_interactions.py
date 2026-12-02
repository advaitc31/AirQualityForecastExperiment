import sys
from pathlib import Path
import pandas as pd
sys.path.insert(0,str(Path(__file__).resolve().parent))
import analyze as a
rows=[]
for case in ['MY1_2024','KC1_2024','KC1_2025']:
    ds={}
    for h in [1,12]:
        d=pd.read_csv(a.OUT/f'latency_{case}_{h}.csv',parse_dates=['issue'])
        for setting,g in d.groupby('setting'):
            e,_,_=a.errors(g);ds[f'{setting}_{h}']=e.HC-e.HCW
    w=pd.DataFrame(ds).dropna()
    baseline=w['0_12']-w['0_1']
    for delay in [1,3]:
        delta=w[f'{delay}_12']-w[f'{delay}_1']-baseline
        rows.append(dict(case=case,delay=delay,reference_delay=0,**a.mean_ci(delta,family=6)))
pd.DataFrame(rows).to_csv(a.OUT/'latency_interactions.csv',index=False)
