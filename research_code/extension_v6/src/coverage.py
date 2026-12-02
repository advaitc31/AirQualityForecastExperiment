import pandas as pd,numpy as np
from pathlib import Path
p=Path(__file__).resolve().parents[1]; rows=[]; sites=pd.read_csv(p/'data/candidate_sites.csv'); selected=[]
for r in sites.itertuples():
 x=pd.read_csv(p/f'data/{r.site_id}_air.csv'); x.time=pd.to_datetime(x.time,utc=True); assert not x.time.duplicated().any(); x=x.set_index('time').reindex(pd.date_range('2021-01-01','2026-01-01',freq='h',inclusive='left',tz='UTC')); good=x.o3.notna() & np.isfinite(x.o3)&x.o3.ge(0); q=good.groupby([x.index.year,x.index.quarter]).agg(['sum','size','mean']); valid=q['mean'].min()>=.8
 for (year,quarter),z in q.iterrows(): rows.append(dict(site=r.site_id,year=year,quarter=quarter,n_valid=z['sum'],n_expected=z['size'],coverage=z['mean']))
 print(r.site_id,'minimum quarterly coverage',round(q['mean'].min(),4),'PASS' if valid else 'EXCLUDED')
 if valid and len(selected)<4:selected.append(r.site_id)
pd.DataFrame(rows).to_csv(p/'data/quarterly_coverage.csv',index=False); sites['selected']=sites.site_id.isin(selected); sites.to_csv(p/'data/site_selection.csv',index=False); assert len(selected)>=2
print('Selected',selected)
