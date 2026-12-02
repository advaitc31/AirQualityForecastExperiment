from pathlib import Path
import pandas as pd, numpy as np, json, hashlib
P=Path(__file__).resolve().parents[1]
x=pd.read_csv(P/'data/raw/AURN_metadata.csv')
def distance(a,b):
    a,b=np.radians(a),np.radians(b); d=b-a
    return 6371*2*np.arcsin(np.sqrt(np.sin(d[0]/2)**2+np.cos(a[0])*np.cos(b[0])*np.sin(d[1]/2)**2))
x=x[(x.parameter=='O3')&(x.location_type=='Urban Background')&(x.start_date<='2021-01-01')&((x.end_date=='ongoing')|(x.end_date>='2025-12-31'))&(x.ratified_to>='2025-12-31')].copy()
x['distance_london_km']=[distance([51.5,-.125],[r.latitude,r.longitude]) for r in x.itertuples()]
x=x[x.distance_london_km>=100].sort_values(['latitude','site_id']).reset_index(drop=True)
chosen=[x.index[0]]
while len(chosen)<8:
    scores={i:min(distance(x.loc[i,['latitude','longitude']].astype(float).values,x.loc[j,['latitude','longitude']].astype(float).values) for j in chosen) for i in x.index if i not in chosen}
    chosen.append(sorted(scores,key=lambda i:(-scores[i],x.loc[i,'site_id']))[0])
x['candidate_rank']=[chosen.index(i)+1 if i in chosen else None for i in x.index]
x.to_csv(P/'data/eligible_metadata.csv',index=False)
x.loc[chosen].to_csv(P/'data/candidate_sites.csv',index=False)
files=[P/'docs/SELECTION_PROTOCOL.md',Path(__file__),P/'data/raw/AURN_metadata.RData',P/'data/candidate_sites.csv']
(P/'docs/selection_lock.json').write_text(json.dumps({str(f.relative_to(P)):hashlib.sha256(f.read_bytes()).hexdigest() for f in files},indent=2))
print(x.loc[chosen,['site_id','site_name','candidate_rank']].to_string(index=False))
