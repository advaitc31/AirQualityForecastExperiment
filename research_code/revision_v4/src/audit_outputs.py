"""Independent direct-metric and cohort checks on every completed new forecast set."""
from pathlib import Path
import json
import numpy as np
import pandas as pd
ROOT=Path(__file__).resolve().parents[2];V=ROOT/'revision_v4';R=V/'results'
metrics=pd.read_csv(R/'new_model_metrics.csv');checked=0;total_rows=0
for stage,count in [('grid',24),('factorial',15),('latency',6),('interpolation',4)]:
    files=[p for p in R.glob(stage+'_*.csv') if p.stem.split('_')[1] in ['MY1','KC1','pm25','pm10','o3','no2']]
    assert len(files)==count,(stage,len(files))
    for path in files:
        d=pd.read_csv(path,parse_dates=['issue']);total_rows+=len(d)
        assert not d.duplicated(['case','horizon','setting','model','issue']).any()
        assert np.isfinite(d[['actual','prediction']].to_numpy()).all()
        for (case,h,setting,model),g in d.groupby(['case','horizon','setting','model']):
            match=metrics[(metrics.stage==stage)&(metrics.case==case)&(metrics.horizon==h)&(metrics.setting.astype(str)==str(setting))&(metrics.model==model)]
            assert len(match)==1,(case,h,setting,model)
            r=match.iloc[0];error=g.actual.to_numpy()-g.prediction.to_numpy()
            assert abs(np.mean(np.abs(error))-r.MAE)<1e-10
            assert abs(np.sqrt(np.mean(error**2))-r.RMSE)<1e-10
            assert len(g)==r.n
            checked+=1
        for (_,_,_),g in d.groupby(['case','horizon','setting']):
            counts=g.groupby('model').size();assert counts.nunique()==1
            assert g.groupby('issue').actual.nunique().max()==1
            assert g.n_train.nunique()==1
        if stage=='latency':
            assert d.groupby('setting').size().nunique()==1
            assert d.n_train.nunique()==1
            assert d.groupby('issue').setting.nunique().eq(3).all()
assert checked==284 and len(metrics)==284
parity=pd.read_csv(R/'baseline_parity.csv');assert len(parity)==6 and parity.max_absolute_prediction_difference.max()<1e-7
fc=pd.read_csv(R/'factorial_contributions.csv');assert len(fc)==45
li=pd.read_csv(R/'latency_interactions.csv');assert len(li)==6 and (li.family==6).all()
report={'status':'PASS','forecast_sets_checked':checked,'forecast_rows_checked':total_rows,'paired_baseline_checks':len(parity),
 'max_baseline_difference':float(parity.max_absolute_prediction_difference.max()),'all_delay_cohorts_identical':True,
 'metrics_recomputed_from_predictions':True,'factorial_contribution_rows':len(fc),'outcome_informed_delay_interactions':len(li)}
(V/'output_audit.json').write_text(json.dumps(report,indent=2))
print(json.dumps(report,indent=2))
